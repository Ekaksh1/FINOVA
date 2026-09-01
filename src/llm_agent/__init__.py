"""True LLM Agent Controller — provider-agnostic reasoning with streaming thoughts.

This package implements a complete agent architecture:

* **models** — Normalised ``StreamEvent`` vocabulary (``THOUGHT``, ``CONTENT``,
  ``TOOL_CALL``, ``TOOL_RESULT``, ...).
* **providers** — Adapters for OpenAI, Anthropic, and Ollama that all emit the
  same normalised stream.
* **streaming** — ``StreamingThinkExtractor`` for splitting inline
  ``<think>…</think>`` tags (used by local models).
* **tool_registry** — Dynamic function-calling dispatch.
* **reasoning_loop** — The ReAct (Reason + Act) loop with live thought streaming.
* **agent_controller** — High-level orchestrator with audit trail.
* **factory** — ``create_provider()`` for model-agnostic instantiation.

Quick start::

    from src.llm_agent import TrueLLMAgentController

    agent = TrueLLMAgentController.for_provider("ollama", model="llama3.2")
    agent.bind_tool_controller(my_controller_tool)
    result = await agent.investigate("Analyze high-risk transactions")
    print(result.thought)   # Chain-of-Thought
    print(result.content)  # Final answer
"""
from __future__ import annotations

from .agent_controller import TrueLLMAgentController
from .factory import create_provider, list_providers
from .models import (
    EventKind,
    LLMMessage,
    LLMModelInfo,
    LLMToolSchema,
    StreamEvent,
    ToolCall,
    ToolCallDelta,
    ToolSpec,
)
from .reasoning_loop import ReasoningCallbacks, ReasoningLoop, ReasoningTurnResult
from .tool_registry import ToolRegistry

__all__ = [
    "TrueLLMAgentController",
    "create_provider",
    "list_providers",
    "ReasoningLoop",
    "ReasoningTurnResult",
    "ReasoningCallbacks",
    "ToolRegistry",
    "EventKind",
    "LLMMessage",
    "LLMModelInfo",
    "LLMToolSchema",
    "StreamEvent",
    "ToolCall",
    "ToolCallDelta",
    "ToolSpec",
]
