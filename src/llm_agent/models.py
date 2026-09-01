"""
Core domain types for the True LLM Agent Controller.

These dataclasses form the *provider-agnostic contract* that every adapter
(OpenAI / Anthropic / Ollama / mock) must emit. By normalising vendor-specific
streaming payloads into a single ``StreamEvent`` vocabulary we decouple the
*reasoning loop* from the *model provider* and, crucially, decouple *thought
tokens* from *tool-call execution*.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Awaitable, Callable, Optional, Protocol


class EventKind(str, Enum):
    """Normalised streaming event categories.

    THOUGHT and CONTENT are token-level and arrive live. TOOL_CALL_DELTA
    streams incrementally during a turn. TOOL_CALL is emitted once a complete
    call has been assembled — only *these* events can trigger function
    execution, which is why the reasoning loop can stream thoughts in real time
    while tool execution stays decoupled.
    """
    THOUGHT = "thought"
    CONTENT = "content"
    TOOL_CALL_DELTA = "tool_call_delta"
    TOOL_CALL = "tool_call"
    TOOL_RESULT = "tool_result"
    ERROR = "error"
    FINISHED = "finished"


@dataclass
class ToolCall:
    """A fully-assembled function tool call ready for execution."""
    id: str
    name: str
    arguments: str = ""
    _parsed: Optional[dict] = field(default=None, repr=False)

    def parse_arguments(self) -> dict:
        """Lazily parse the accumulated argument string into a dict.

        LLM providers stream argument fragments as raw JSON substrings; the
        loop concatenates them and we parse once, at execution time.
        """
        if self._parsed is not None:
            return self._parsed
        raw = self.arguments or ""
        if not raw.strip():
            self._parsed = {}
            return self._parsed
        import json
        try:
            parsed = json.loads(raw)
            self._parsed = parsed if isinstance(parsed, dict) else {"value": parsed}
        except json.JSONDecodeError:
            self._parsed = {"_raw": raw, "_error": "invalid json"}
        return self._parsed


@dataclass
class ToolCallDelta:
    """An incremental fragment emitted during a turn (streaming only)."""
    index: int
    id: Optional[str] = None
    name: Optional[str] = None
    arguments: Optional[str] = None


@dataclass
class StreamEvent:
    """A single normalised event yielded by a provider's async stream."""
    kind: EventKind
    content: str = ""
    tool_call_delta: Optional[ToolCallDelta] = None
    tool_call: Optional[ToolCall] = None
    tool_result: Optional[dict] = None
    error: Optional[str] = None
    provider: Optional[str] = None
    model: Optional[str] = None
    usage: Optional[dict] = None
    finish_reason: Optional[str] = None


@dataclass
class LLMMessage:
    """A chat message in the provider-agnostic transcript."""
    role: str
    content: str = ""
    tool_calls: Optional[list[ToolCall]] = None
    tool_call_id: Optional[str] = None
    tool_name: Optional[str] = None
    thought: Optional[str] = None


@dataclass
class LLMToolSchema:
    """JSON-Schema-style description of a callable tool."""
    name: str
    description: str
    parameters: dict


@dataclass
class ToolSpec:
    """A registered tool: schema + executable handler."""
    name: str
    description: str
    parameters: dict
    handler: Callable[[dict], Any]
    strict: bool = True

    def to_schema(self) -> LLMToolSchema:
        return LLMToolSchema(
            name=self.name,
            description=self.description,
            parameters=self.parameters,
        )


class ToolHandler(Protocol):
    def __call__(self, arguments: dict) -> Any: ...


@dataclass
class LLMModelInfo:
    provider: str
    model: str
    streaming: bool = True
    supports_thoughts: bool = True
    max_tokens: Optional[int] = None
