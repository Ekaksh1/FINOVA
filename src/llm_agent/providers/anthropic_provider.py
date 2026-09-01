"""Anthropic adapter — streams text, thinking blocks, and tool-use input."""
from __future__ import annotations

from typing import Optional

from anthropic import AsyncAnthropic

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


def _to_anthropic_tools(tools: list[LLMToolSchema]) -> list[dict]:
    return [
        {
            "type": "function",
            "function": {
                "name": t.name,
                "description": t.description,
                "input_schema": t.parameters,
            },
        }
        for t in tools
    ]


class AnthropicProvider(LLMProvider):
    """Anthropic streaming provider.

    Thought channel: when extended thinking is enabled the model emits
    ``thinking_delta`` blocks (delta.type == "thinking_delta") whose ``.thinking``
    field is forwarded as ``EventKind.THOUGHT``. If extended thinking is off no
    THOUGHT events are produced.
    """

    def __init__(
        self,
        api_key: str,
        model: str,
        thinking_budget_tokens: Optional[int] = None,
        **kwargs,
    ):
        self._client = AsyncAnthropic(api_key=api_key, **kwargs)
        self._model = model
        self._thinking_budget = thinking_budget_tokens

    @property
    def model_info(self) -> LLMModelInfo:
        return LLMModelInfo(
            provider="anthropic",
            model=self._model,
            streaming=True,
            supports_thoughts=self._thinking_budget is not None,
        )

    async def stream(self, messages, tools, system=None, **kwargs):
        kwargs.setdefault("max_tokens", 4096)
        thinking = None
        if self._thinking_budget is not None:
            thinking = {"type": "enabled", "budget_tokens": self._thinking_budget}

        system_text, chat_messages = LLMProvider._to_anthropic_messages(
            [LLMMessage(role="system", content=system or "")] + messages
        )

        async with self._client.messages.stream(
            model=self._model,
            system=system_text,
            messages=chat_messages,
            tools=_to_anthropic_tools(tools) if tools else [],
            thinking=thinking,
            **kwargs,
        ) as stream:
            async for event in stream:
                etype = getattr(event, "type", None)
                if etype == "content_block_delta":
                    delta = event.delta
                    dtype = getattr(delta, "type", None)
                    idx = getattr(event, "content_block_index", 0)
                    if dtype == "thinking_delta":
                        text = getattr(delta, "thinking", "")
                        if text:
                            yield StreamEvent(
                                kind=EventKind.THOUGHT,
                                content=text,
                                provider="anthropic",
                                model=self._model,
                            )
                    elif dtype == "text_delta":
                        text = getattr(delta, "text", "")
                        if text:
                            yield StreamEvent(
                                kind=EventKind.CONTENT,
                                content=text,
                                provider="anthropic",
                                model=self._model,
                            )
                    elif dtype == "input_json_delta":
                        partial = getattr(delta, "partial_json", "")
                        if partial:
                            yield StreamEvent(
                                kind=EventKind.TOOL_CALL_DELTA,
                                tool_call_delta=ToolCallDelta(
                                    index=idx, arguments=partial
                                ),
                                provider="anthropic",
                                model=self._model,
                            )
                elif etype == "content_block_start":
                    cb = getattr(event, "content_block", None)
                    idx = getattr(event, "content_block_index", 0)
                    if cb is None:
                        continue
                    cb_type = getattr(cb, "type", None)
                    if cb_type == "tool_use":
                        tu = getattr(cb, "tool_use", None)
                        name = getattr(tu, "name", None) or ""
                        cid = getattr(tu, "id", None) or ""
                        if name:
                            yield StreamEvent(
                                kind=EventKind.TOOL_CALL_DELTA,
                                tool_call_delta=ToolCallDelta(
                                    index=idx, id=cid, name=name
                                ),
                                provider="anthropic",
                                model=self._model,
                            )
                    elif cb_type == "thinking":
                        yield StreamEvent(
                            kind=EventKind.THOUGHT,
                            content="",
                            provider="anthropic",
                            model=self._model,
                        )
                elif etype == "message_stop":
                    yield StreamEvent(
                        kind=EventKind.FINISHED,
                        finish_reason="stop",
                        provider="anthropic",
                        model=self._model,
                    )
                elif etype == "message_delta":
                    delta = getattr(event, "delta", None)
                    fr = getattr(delta, "stop_reason", None)
                    yield StreamEvent(
                        kind=EventKind.FINISHED,
                        finish_reason=fr or "stop",
                        provider="anthropic",
                        model=self._model,
                        usage=getattr(event, "usage", None),
                    )

    async def complete(self, messages, tools, system=None, **kwargs):
        kwargs.setdefault("max_tokens", 4096)
        thinking = None
        if self._thinking_budget is not None:
            thinking = {"type": "enabled", "budget_tokens": self._thinking_budget}
        system_text, chat_messages = LLMProvider._to_anthropic_messages(
            [LLMMessage(role="system", content=system or "")] + messages
        )
        resp = await self._client.messages.create(
            model=self._model,
            system=system_text,
            messages=chat_messages,
            tools=_to_anthropic_tools(tools) if tools else [],
            thinking=thinking,
            **kwargs,
        )
        content_parts: list[str] = []
        thought_parts: list[str] = []
        calls: list[ToolCall] = []
        for block in getattr(resp, "content", []):
            btype = getattr(block, "type", None)
            if btype == "text":
                content_parts.append(block.text or "")
            elif btype == "thinking":
                thought_parts.append(getattr(block, "thinking", "") or "")
            elif btype == "tool_use":
                tu = getattr(block, "tool_use", None)
                calls.append(
                    ToolCall(
                        id=getattr(tu, "id", ""),
                        name=getattr(tu, "name", ""),
                        arguments="",
                    )
                )
        return StreamEvent(
            kind=EventKind.FINISHED,
            content="".join(content_parts),
            tool_call=calls[0] if calls else None,
            provider="anthropic",
            model=self._model,
        )
