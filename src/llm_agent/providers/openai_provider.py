"""OpenAI adapter — streams content, tool-call deltas and reasoning tokens."""
from __future__ import annotations

from typing import Optional

from openai import AsyncOpenAI

from ..models import (
    EventKind,
    LLMMessage,
    LLMModelInfo,
    LLMToolSchema,
    StreamEvent,
    ToolCall,
    ToolCallDelta,
)
from .base import LLMProvider


def _to_openai_tools(tools: list[LLMToolSchema]) -> Optional[list[dict]]:
    if not tools:
        return None
    result = []
    for t in tools:
        result.append(
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.parameters,
                    "strict": True,
                },
            }
        )
    return result


class OpenAIProvider(LLMProvider):
    """OpenAI chat-completions streaming provider.

    Thought channel: ``delta.reasoning_content`` is emitted when using a
    reasoning model (o1 / o3). For non-reasoning models this channel is simply
    never populated and the agent proceeds with normal content + tool calls.
    """

    def __init__(self, api_key: str, model: str, base_url: Optional[str] = None, **kwargs):
        self._client = AsyncOpenAI(api_key=api_key, base_url=base_url, **kwargs)
        self._model = model
        self._supports_thoughts = model.startswith(("o1", "o3"))

    @property
    def model_info(self) -> LLMModelInfo:
        return LLMModelInfo(
            provider="openai",
            model=self._model,
            streaming=True,
            supports_thoughts=self._supports_thoughts,
        )

    async def stream(self, messages, tools, system=None, **kwargs):
        kwargs.setdefault("max_tokens", 4096)
        kwargs.setdefault("stream_options", {"include_usage": True})
        response = await self._client.chat.completions.create(
            model=self._model,
            messages=LLMProvider._to_openai_format(
                [LLMMessage(role="system", content=system or "")] + messages
            )
            if system
            else LLMProvider._to_openai_format(messages),
            tools=_to_openai_tools(tools),
            stream=True,
            **kwargs,
        )
        async for chunk in response:
            choice = chunk.choices[0] if chunk.choices else None
            delta = choice.delta if choice else None
            if delta is None:
                continue

            reasoning = getattr(delta, "reasoning_content", None)
            if reasoning:
                yield StreamEvent(
                    kind=EventKind.THOUGHT,
                    content=reasoning,
                    provider="openai",
                    model=self._model,
                )

            if delta.content:
                yield StreamEvent(
                    kind=EventKind.CONTENT,
                    content=delta.content,
                    provider="openai",
                    model=self._model,
                )

            if delta.tool_calls:
                for tc in delta.tool_calls:
                    fn = getattr(tc, "function", None)
                    yield StreamEvent(
                        kind=EventKind.TOOL_CALL_DELTA,
                        tool_call_delta=ToolCallDelta(
                            index=tc.index,
                            id=getattr(tc, "id", None),
                            name=fn.name if fn else None,
                            arguments=fn.arguments if fn else None,
                        ),
                        provider="openai",
                        model=self._model,
                    )

            if choice.finish_reason:
                yield StreamEvent(
                    kind=EventKind.FINISHED,
                    finish_reason=choice.finish_reason,
                    provider="openai",
                    model=self._model,
                    usage=getattr(chunk, "usage", None),
                )

    async def complete(self, messages, tools, system=None, **kwargs):
        kwargs.setdefault("max_tokens", 4096)
        resp = await self._client.chat.completions.create(
            model=self._model,
            messages=LLMProvider._to_openai_format(
                [LLMMessage(role="system", content=system or "")] + messages
            )
            if system
            else LLMProvider._to_openai_format(messages),
            tools=_to_openai_tools(tools),
            stream=False,
            **kwargs,
        )
        msg = resp.choices[0].message
        content = msg.content or ""
        thought = getattr(msg, "reasoning_content", "") or ""
        calls = [
            ToolCall(
                id=tc.id,
                name=tc.function.name,
                arguments=tc.function.arguments or "",
            )
            for tc in (msg.tool_calls or [])
        ]
        return StreamEvent(
            kind=EventKind.FINISHED,
            content=content,
            tool_call=calls[0] if calls else None,
            provider="openai",
            model=self._model,
            usage=resp.usage,
        )
