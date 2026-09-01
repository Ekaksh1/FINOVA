from __future__ import annotations

from abc import ABC, abstractmethod
from typing import AsyncGenerator, Optional

from ..models import LLMMessage, LLMToolSchema, LLMModelInfo, StreamEvent


class LLMProvider(ABC):
    """Abstract base for model providers.

    Every provider exposes two methods:

    * ``stream``  — yields normalised ``StreamEvent`` objects token by token.
      This is the primary interface used by the reasoning loop because it lets
      THOUGHT tokens be surfaced live while a turn is still in progress.
    * ``complete`` — non-streaming convenience fallback used only when a caller
      explicitly opts out of streaming (e.g. for cheap batch evaluation).

    Providers MUST normalise their vendor payloads so that the three
    *thought-bearing* mechanisms collapse into a single ``EventKind.THOUGHT``
    channel:

    | Provider      | Thought source                                       |
    |---------------|------------------------------------------------------|
    | OpenAI        | ``delta.reasoning_content`` (o1/o3 family)          |
    | Anthropic     | ``thinking_delta.thinking`` (extended thinking)     |
    | Ollama        | inline ``<think> … </think>`` tags (DeepSeek-R1)    |

    Content tokens (the final visible answer) become ``EventKind.CONTENT`` and
    partially-assembled function calls become ``EventKind.TOOL_CALL_DELTA``.
    """

    @property
    @abstractmethod
    def model_info(self) -> LLMModelInfo:
        ...

    @abstractmethod
    async def stream(
        self,
        messages: list[LLMMessage],
        tools: list[LLMToolSchema],
        system: Optional[str] = None,
        **kwargs,
    ) -> AsyncGenerator[StreamEvent, None]:
        ...

    @abstractmethod
    async def complete(
        self,
        messages: list[LLMMessage],
        tools: list[LLMToolSchema],
        system: Optional[str] = None,
        **kwargs,
    ) -> StreamEvent:
        ...

    @staticmethod
    def _to_openai_format(messages: list[LLMMessage]) -> list[dict]:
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
                            "function": {"name": tc.name, "arguments": tc.arguments},
                        }
                        for tc in m.tool_calls
                    ]
                if m.thought:
                    entry["reasoning_content"] = m.thought
                out.append(entry)
            elif m.role == "tool":
                out.append(
                    {"role": "tool", "tool_call_id": m.tool_call_id, "content": m.content}
                )
        return out

    @staticmethod
    def _to_anthropic_messages(messages: list[LLMMessage]) -> tuple[str, list[dict]]:
        system_parts: list[str] = []
        chat: list[dict] = []
        for m in messages:
            if m.role == "system":
                system_parts.append(m.content)
            elif m.role == "user":
                chat.append({"role": "user", "content": m.content})
            elif m.role == "assistant":
                content: list[dict] = []
                if m.thought:
                    content.append({"type": "thinking", "thinking": m.thought})
                if m.content:
                    content.append({"type": "text", "text": m.content})
                for tc in m.tool_calls or []:
                    content.append(
                        {
                            "type": "tool_use",
                            "id": tc.id,
                            "name": tc.name,
                            "input": tc.parse_arguments(),
                        }
                    )
                chat.append({"role": "assistant", "content": content})
            elif m.role == "tool":
                chat.append(
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "tool_result",
                                "tool_use_id": m.tool_call_id,
                                "content": m.content,
                            }
                        ],
                    }
                )
        system = "\n".join(system_parts)
        return system, chat


__all__ = ["LLMProvider"]
