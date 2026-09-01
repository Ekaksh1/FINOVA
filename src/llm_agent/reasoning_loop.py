"""ReAct reasoning loop — the core "True LLM Agent" engine.

The loop alternates between *reasoning* (streaming thought tokens from the LLM)
and *acting* (executing tool calls the LLM requests). This is the classic
ReAct pattern (Yao et al., 2022) augmented with a live Chain-of-Thought channel.

Architecture
============

.. code-block:: text

    ┌──────────────┐     stream()      ┌────────────────┐
    │ LLM Provider │ ────────────────► │ ReasoningLoop   │
    │ (OpenAI /    │                   │                │
    │  Anthropic / │ ◄─ tool results ─ │  1. assemble   │
    │  Ollama)     │                   │  2. stream     │
    └──────────────┘                   │  3. collect    │
                                       │  4. dispatch   │
                                       │  5. append     │
                                       └───────┬────────┘
                                               │
                                       ┌───────▼────────┐
                                       │ ToolRegistry   │
                                       │ .dispatch()    │
                                       └────────────────+

Thought vs Content decoupling
-----------------------------

The provider yields a normalised ``StreamEvent`` stream. Events with
``kind == THOUGHT`` are the LLM's *Chain-of-Thought* (or reasoning tokens).
Events with ``kind == CONTENT`` are the final answer tokens. Only
``kind == TOOL_CALL`` (a fully assembled function call) triggers execution.

This means the UI/observer can render thoughts live in a separate panel while
tool calls are queued and executed asynchronously. The loop buffers thought
text per turn and stores it in ``LLMMessage.thought`` so multi-turn context
preserves the reasoning chain.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any, AsyncGenerator, Callable, Optional

from .models import (
    EventKind,
    LLMMessage,
    LLMModelInfo,
    StreamEvent,
    ToolCall,
    ToolCallDelta,
)
from .tool_registry import ToolRegistry

logger = logging.getLogger(__name__)


@dataclass
class ReasoningTurnResult:
    """The complete result of a single reasoning turn."""
    thought: str = ""
    content: str = ""
    tool_calls_executed: list[dict] = field(default_factory=list)
    tool_results: list[dict] = field(default_factory=list)
    finished: bool = False
    error: Optional[str] = None
    usage: Optional[dict] = None
    turns_taken: int = 0


@dataclass
class ReasoningCallbacks:
    """Optional callbacks for live streaming of thoughts and events.

    Each callback is ``async`` and receives the raw ``StreamEvent``. This lets
    the caller render thought tokens in real time (e.g. in a Streamlit or
    WebSocket UI) without coupling the reasoning loop to any particular
    front-end.
    """
    on_thought: Optional[Callable[[str], Any]] = None
    on_content: Optional[Callable[[str], Any]] = None
    on_tool_call: Optional[Callable[[ToolCall], Any]] = None
    on_tool_result: Optional[Callable[[dict], Any]] = None
    on_finished: Optional[Callable[[ReasoningTurnResult], Any]] = None


class ReasoningLoop:
    """Implements the ReAct (Reason + Act) loop with streaming thought tokens.

    The loop runs until the model emits ``finish_reason == "stop"`` *and* has no
    more tool calls to make, or until ``max_turns`` is reached. Each turn:

    1. Assembles the conversation history.
    2. Calls ``provider.stream(messages, tools, system)``.
    3. **Streams** thought tokens to ``callbacks.on_thought`` in real time.
    4. **Collects** ``TOOL_CALL_DELTA`` fragments into complete ``ToolCall`` objects.
    5. **Dispatches** complete tool calls via ``ToolRegistry.dispatch``.
    6. Appends the assistant message (with thought + tool calls) and tool results.
    7. Repeats if the model requested tool calls; otherwise finishes.
    """

    def __init__(
        self,
        provider: Any,
        tool_registry: ToolRegistry,
        max_turns: int = 10,
        callbacks: Optional[ReasoningCallbacks] = None,
    ):
        self._provider = provider
        self._registry = tool_registry
        self._max_turns = max_turns
        self._callbacks = callbacks or ReasoningCallbacks()

    @property
    def model_info(self) -> LLMModelInfo:
        return self._provider.model_info

    async def run(
        self,
        query: str,
        system: Optional[str] = None,
        history: Optional[list[LLMMessage]] = None,
    ) -> ReasoningTurnResult:
        """Run the full reasoning loop for a single user query."""
        messages: list[LLMMessage] = list(history or [])
        messages.append(LLMMessage(role="user", content=query))

        result = ReasoningTurnResult()

        for turn in range(self._max_turns):
            turn_result = await self._single_turn(messages, system)
            result.turns_taken = turn + 1
            result.thought += turn_result.thought
            result.content += turn_result.content
            result.tool_calls_executed.extend(turn_result.tool_calls_executed)
            result.tool_results.extend(turn_result.tool_results)
            result.usage = turn_result.usage or result.usage

            if turn_result.error:
                result.error = turn_result.error
                break

            if turn_result.finished:
                result.finished = True
                break

        if self._callbacks.on_finished:
            await self._invoke(self._callbacks.on_finished, result)

        return result

    async def stream_events(
        self,
        query: str,
        system: Optional[str] = None,
        history: Optional[list[LLMMessage]] = None,
    ) -> AsyncGenerator[StreamEvent, None]:
        """Yield every StreamEvent from the loop for custom consumption.

        This is the most granular interface — the caller sees every thought
        token, content token, and tool call as it happens.
        """
        messages: list[LLMMessage] = list(history or [])
        messages.append(LLMMessage(role="user", content=query))

        for turn in range(self._max_turns):
            pending_calls: dict[int, ToolCall] = {}
            thought_text: list[str] = []
            content_text: list[str] = []
            finished = False
            error_msg: Optional[str] = None

            async for event in self._provider.stream(
                messages,
                [t.spec.to_schema() for t in self._registry.tools.values()],
                system=system,
            ):
                yield event

                if event.kind == EventKind.THOUGHT:
                    thought_text.append(event.content)
                    if self._callbacks.on_thought:
                        await self._invoke(self._callbacks.on_thought, event.content)
                    continue

                if event.kind == EventKind.CONTENT:
                    content_text.append(event.content)
                    if self._callbacks.on_content:
                        await self._invoke(self._callbacks.on_content, event.content)
                    continue

                if event.kind == EventKind.TOOL_CALL_DELTA and event.tool_call_delta:
                    delta = event.tool_call_delta
                    idx = delta.index
                    if idx not in pending_calls:
                        pending_calls[idx] = ToolCall(
                            id=delta.id or f"call_{idx}",
                            name=delta.name or "",
                            arguments=delta.arguments or "",
                        )
                    else:
                        tc = pending_calls[idx]
                        if delta.id:
                            tc.id = delta.id
                        if delta.name:
                            tc.name = delta.name
                        if delta.arguments:
                            tc.arguments += delta.arguments
                    continue

                if event.kind == EventKind.FINISHED:
                    finished = True
                    continue

                if event.kind == EventKind.ERROR:
                    error_msg = event.error
                    continue

            if pending_calls:
                assistant_msg = LLMMessage(
                    role="assistant",
                    content="".join(content_text),
                    thought="".join(thought_text) or None,
                    tool_calls=list(pending_calls.values()),
                )
                messages.append(assistant_msg)

                for tc in pending_calls.values():
                    if self._callbacks.on_tool_call:
                        await self._invoke(self._callbacks.on_tool_call, tc)
                    tool_result = await self._registry.dispatch(tc)
                    yield StreamEvent(
                        kind=EventKind.TOOL_RESULT,
                        tool_result=tool_result,
                        provider=self.model_info.provider,
                        model=self.model_info.model,
                    )
                    if self._callbacks.on_tool_result:
                        await self._invoke(self._callbacks.on_tool_result, tool_result)
                    messages.append(
                        LLMMessage(
                            role="tool",
                            content=json.dumps(tool_result, default=str),
                            tool_call_id=tc.id,
                            tool_name=tc.name,
                        )
                    )
            else:
                assistant_msg = LLMMessage(
                    role="assistant",
                    content="".join(content_text),
                    thought="".join(thought_text) or None,
                )
                messages.append(assistant_msg)

            if error_msg:
                yield StreamEvent(kind=EventKind.ERROR, error=error_msg)
                break

            if finished and not pending_calls:
                yield StreamEvent(kind=EventKind.FINISHED)
                break

    async def _single_turn(
        self,
        messages: list[LLMMessage],
        system: Optional[str],
    ) -> ReasoningTurnResult:
        """Execute one turn of the loop, mutating messages in place."""
        result = ReasoningTurnResult()
        pending_calls: dict[int, ToolCall] = {}
        thought_text: list[str] = []
        content_text: list[str] = []
        finished = False
        error_msg: Optional[str] = None

        async for event in self._provider.stream(
            messages,
            [t.spec.to_schema() for t in self._registry.tools.values()],
            system=system,
        ):
            if event.kind == EventKind.THOUGHT:
                thought_text.append(event.content)
                if self._callbacks.on_thought:
                    await self._invoke(self._callbacks.on_thought, event.content)
            elif event.kind == EventKind.CONTENT:
                content_text.append(event.content)
                if self._callbacks.on_content:
                    await self._invoke(self._callbacks.on_content, event.content)
            elif event.kind == EventKind.TOOL_CALL_DELTA and event.tool_call_delta:
                delta = event.tool_call_delta
                idx = delta.index
                if idx not in pending_calls:
                    pending_calls[idx] = ToolCall(
                        id=delta.id or f"call_{idx}",
                        name=delta.name or "",
                        arguments=delta.arguments or "",
                    )
                else:
                    tc = pending_calls[idx]
                    if delta.id:
                        tc.id = delta.id
                    if delta.name:
                        tc.name = delta.name
                    if delta.arguments:
                        tc.arguments += delta.arguments
            elif event.kind == EventKind.FINISHED:
                finished = True
                result.usage = event.usage
            elif event.kind == EventKind.ERROR:
                error_msg = event.error

        result.thought = "".join(thought_text)
        result.content = "".join(content_text)

        if error_msg:
            result.error = error_msg
            return result

        if pending_calls:
            assistant_msg = LLMMessage(
                role="assistant",
                content="".join(content_text),
                thought="".join(thought_text) or None,
                tool_calls=list(pending_calls.values()),
            )
            messages.append(assistant_msg)

            for tc in pending_calls.values():
                result.tool_calls_executed.append({"id": tc.id, "name": tc.name, "arguments": tc.parse_arguments()})
                if self._callbacks.on_tool_call:
                    await self._invoke(self._callbacks.on_tool_call, tc)
                tool_result = await self._registry.dispatch(tc)
                result.tool_results.append(tool_result)
                if self._callbacks.on_tool_result:
                    await self._invoke(self._callbacks.on_tool_result, tool_result)
                messages.append(
                    LLMMessage(
                        role="tool",
                        content=json.dumps(tool_result, default=str),
                        tool_call_id=tc.id,
                        tool_name=tc.name,
                    )
                )
            return result

        assistant_msg = LLMMessage(
            role="assistant",
            content="".join(content_text),
            thought="".join(thought_text) or None,
        )
        messages.append(assistant_msg)
        result.finished = True
        return result

    async def _invoke(self, callback: Callable, *args) -> None:
        """Invoke a callback, handling both sync and async callables."""
        import inspect
        if inspect.iscoroutinefunction(callback):
            await callback(*args)
        else:
            callback(*args)
