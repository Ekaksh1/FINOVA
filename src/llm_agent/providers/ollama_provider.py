"""Ollama provider — local LLM inference with streaming and think-tag extraction."""
from __future__ import annotations

import json
from typing import Optional

import httpx

from ..models import (
    EventKind,
    LLMMessage,
    LLMModelInfo,
    LLMToolSchema,
    StreamEvent,
    ToolCall,
    ToolCallDelta,
)
from ..streaming import StreamingThinkExtractor
from .base import LLMProvider


def _to_ollama_tools(tools: list[LLMToolSchema]) -> Optional[list[dict]]:
    if not tools:
        return None
    return [
        {
            "type": "function",
            "function": {
                "name": t.name,
                "description": t.description,
                "parameters": t.parameters,
            },
        }
        for t in tools
    ]


def _to_ollama_messages(messages: list[LLMMessage]) -> list[dict]:
    out: list[dict] = []
    for m in messages:
        if m.role == "system":
            out.append({"role": "system", "content": m.content})
        elif m.role == "user":
            out.append({"role": "user", "content": m.content})
        elif m.role == "assistant":
            entry: dict = {"role": "assistant", "content": m.content or ""}
            if m.tool_calls:
                entry["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.name, "arguments": json.loads(tc.arguments) if tc.arguments else {}},
                    }
                    for tc in m.tool_calls
                ]
            out.append(entry)
        elif m.role == "tool":
            out.append(
                {"role": "tool", "tool_call_id": m.tool_call_id, "content": m.content}
            )
    return out


class OllamaProvider(LLMProvider):
    """Ollama local streaming provider.

    Thought channel: local models (DeepSeek-R1, etc.) emit reasoning inside
    ``<think> … </think>`` tags. ``StreamingThinkExtractor`` splits these into
    ``EventKind.THOUGHT`` vs ``EventKind.CONTENT`` so the reasoning loop sees
    the same normalised stream as it would from OpenAI or Anthropic.
    """

    def __init__(
        self,
        model: str = "llama3.2",
        base_url: str = "http://localhost:11434",
        timeout: float = 120.0,
        **kwargs,
    ):
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._client = httpx.AsyncClient(timeout=timeout)
        self._think_extractor = StreamingThinkExtractor()

    @property
    def model_info(self) -> LLMModelInfo:
        return LLMModelInfo(
            provider="ollama",
            model=self._model,
            streaming=True,
            supports_thoughts=True,
        )

    async def stream(self, messages, tools, system=None, **kwargs):
        ollama_messages = _to_ollama_messages(
            [LLMMessage(role="system", content=system or "")] + messages
            if system
            else messages
        )

        payload: dict = {
            "model": self._model,
            "messages": ollama_messages,
            "stream": True,
            "options": {
                "temperature": kwargs.get("temperature", 0.1),
                "num_predict": kwargs.get("max_tokens", 4096),
            },
        }
        tools_payload = _to_ollama_tools(tools)
        if tools_payload:
            payload["tools"] = tools_payload

        async with self._client.stream(
            "POST",
            f"{self._base_url}/api/chat",
            json=payload,
        ) as response:
            async for line in response.aiter_lines():
                if not line.strip():
                    continue
                try:
                    chunk = json.loads(line)
                except json.JSONDecodeError:
                    continue

                if chunk.get("error"):
                    yield StreamEvent(
                        kind=EventKind.ERROR,
                        error=str(chunk["error"]),
                        provider="ollama",
                        model=self._model,
                    )
                    continue

                msg = chunk.get("message", {})
                delta_content = msg.get("content", "")

                if delta_content:
                    for is_thought, text in self._think_extractor.feed(delta_content):
                        kind = EventKind.THOUGHT if is_thought else EventKind.CONTENT
                        yield StreamEvent(
                            kind=kind,
                            content=text,
                            provider="ollama",
                            model=self._model,
                        )

                raw_tool_calls = msg.get("tool_calls")
                if raw_tool_calls:
                    for tc in raw_tool_calls:
                        fn = tc.get("function", {})
                        args_raw = fn.get("arguments", {})
                        args_str = json.dumps(args_raw) if isinstance(args_raw, dict) else str(args_raw)
                        yield StreamEvent(
                            kind=EventKind.TOOL_CALL_DELTA,
                            tool_call_delta=ToolCallDelta(
                                index=0,
                                id=tc.get("id", f"call_{id(tc)}"),
                                name=fn.get("name"),
                                arguments=args_str,
                            ),
                            provider="ollama",
                            model=self._model,
                        )

                if chunk.get("done"):
                    for is_thought, text in self._think_extractor.flush():
                        kind = EventKind.THOUGHT if is_thought else EventKind.CONTENT
                        yield StreamEvent(
                            kind=kind,
                            content=text,
                            provider="ollama",
                            model=self._model,
                        )
                    yield StreamEvent(
                        kind=EventKind.FINISHED,
                        finish_reason="stop",
                        provider="ollama",
                        model=self._model,
                        usage=chunk.get("usage"),
                    )

    async def complete(self, messages, tools, system=None, **kwargs):
        ollama_messages = _to_ollama_messages(
            [LLMMessage(role="system", content=system or "")] + messages
            if system
            else messages
        )
        payload: dict = {
            "model": self._model,
            "messages": ollama_messages,
            "stream": False,
            "options": {
                "temperature": kwargs.get("temperature", 0.1),
                "num_predict": kwargs.get("max_tokens", 4096),
            },
        }
        tools_payload = _to_ollama_tools(tools)
        if tools_payload:
            payload["tools"] = tools_payload

        resp = await self._client.post(f"{self._base_url}/api/chat", json=payload)
        resp.raise_for_status()
        data = resp.json()

        msg = data.get("message", {})
        raw_content = msg.get("content", "")

        thought_parts: list[str] = []
        content_parts: list[str] = []
        extractor = StreamingThinkExtractor()
        for is_thought, text in extractor.feed(raw_content):
            if is_thought:
                thought_parts.append(text)
            else:
                content_parts.append(text)
        for is_thought, text in extractor.flush():
            if is_thought:
                thought_parts.append(text)
            else:
                content_parts.append(text)

        calls: list[ToolCall] = []
        for tc in msg.get("tool_calls", []):
            fn = tc.get("function", {})
            args = fn.get("arguments", {})
            calls.append(
                ToolCall(
                    id=tc.get("id", f"call_{id(tc)}"),
                    name=fn.get("name", ""),
                    arguments=json.dumps(args) if isinstance(args, dict) else str(args),
                )
            )

        return StreamEvent(
            kind=EventKind.FINISHED,
            content="".join(content_parts),
            tool_call=calls[0] if calls else None,
            provider="ollama",
            model=self._model,
        )

    async def close(self):
        await self._client.aclose()
