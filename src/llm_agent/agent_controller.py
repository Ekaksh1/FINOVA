"""TrueLLMAgentController — the unified agent orchestrator.

This is the top-level class that ties together:

* A **provider** (OpenAI / Anthropic / Ollama) — selected via factory.
* A **ToolRegistry** — wrapping the existing ``ControllerTool``.
* A **ReasoningLoop** — running the ReAct cycle with streaming thoughts.
* An **audit trail** — persisting every action to Supabase.

The controller exposes a clean ``investigate(query)`` API that replaces the
old ``AIFinanceController.investigate()`` but now with a *real* LLM doing the
reasoning, streaming its thoughts, and calling tools dynamically.
"""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from config.settings import settings
from src.engine.controller_tool import ControllerTool
from src.models.results import AuditAction, AuditEntry

from .models import LLMMessage
from .reasoning_loop import ReasoningCallbacks, ReasoningLoop, ReasoningTurnResult
from .tool_registry import ToolRegistry

logger = logging.getLogger(__name__)

DEFAULT_SYSTEM_PROMPT = """You are FINOVA's True LLM Agent Controller — an AI financial \
investigation assistant. You reason step-by-step, call tools to gather evidence, \
and produce a final assessment.

Guidelines:
1. Think carefully about what information you need before calling tools.
2. Use one tool at a time when the output of one informs the next.
3. When you have enough evidence, provide a final written assessment.
4. Be concise and factual in your reasoning.
5. If a tool returns an error, adapt your approach."""


class TrueLLMAgentController:
    """High-level agent controller with streaming thought transparency.

    Usage::

        controller = TrueLLMAgentController.for_provider("ollama", model="llama3.2")
        controller.bind_tool_controller(my_controller_tool)

        # Non-streaming
        result = await controller.investigate("What are the high-risk transactions?")
        print(result.thought)   # full chain-of-thought
        print(result.content)  # final answer

        # Streaming (for live UI)
        async for event in controller.stream_investigate("..."):
            print(event.kind, event.content)
    """

    def __init__(
        self,
        reasoning_loop: ReasoningLoop,
        system_prompt: str = DEFAULT_SYSTEM_PROMPT,
    ):
        self._loop = reasoning_loop
        self._system_prompt = system_prompt
        self._history: list[LLMMessage] = []
        self._audit_entries: list[AuditEntry] = []
        self._repository = None
        self._callbacks = ReasoningCallbacks()
        self._repository = None
        self._pending_audit_entries: list[AuditEntry] = []

    @classmethod
    def for_provider(
        cls,
        provider_name: str,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        system_prompt: str = DEFAULT_SYSTEM_PROMPT,
        **provider_kwargs,
    ) -> "TrueLLMAgentController":
        """Factory: build a controller for the named provider.

        Args:
            provider_name: ``"openai"``, ``"anthropic"``, or ``"ollama"``.
            model: Override model name. Defaults come from ``Settings``.
            api_key: Override API key. Defaults come from ``Settings``.
            system_prompt: System prompt for the agent.
            **provider_kwargs: Extra args passed to the provider constructor
                (e.g. ``base_url`` for Ollama, ``thinking_budget_tokens`` for
                Anthropic).
        """
        from .providers import AnthropicProvider, OllamaProvider, OpenAIProvider

        provider_name = provider_name.lower()
        if provider_name == "openai":
            provider = OpenAIProvider(
                api_key=api_key or settings.LLM_API_KEY or "",
                model=model or settings.LLM_MODEL,
                **provider_kwargs,
            )
        elif provider_name == "anthropic":
            provider = AnthropicProvider(
                api_key=api_key or settings.LLM_API_KEY or "",
                model=model or settings.LLM_MODEL,
                **provider_kwargs,
            )
        elif provider_name == "ollama":
            provider = OllamaProvider(
                model=model or "llama3.2",
                base_url=provider_kwargs.pop("base_url", settings.OLLAMA_BASE_URL),
                **provider_kwargs,
            )
        else:
            raise ValueError(f"Unknown provider: {provider_name}")

        registry = ToolRegistry()
        loop = ReasoningLoop(provider=provider, tool_registry=registry)
        return cls(reasoning_loop=loop, system_prompt=system_prompt)

    def bind_tool_controller(self, tool_controller: ControllerTool) -> None:
        """Register all public methods of a ControllerTool as callable tools."""
        self._loop._registry.register_object(tool_controller)
        self._repository = getattr(tool_controller, "repository", None)

    def set_callbacks(self, callbacks: ReasoningCallbacks) -> None:
        """Set streaming callbacks for live UI updates."""
        self._callbacks = callbacks
        self._loop._callbacks = callbacks

    @property
    def model_info(self):
        return self._loop.model_info

    async def investigate(self, query: str) -> ReasoningTurnResult:
        """Run a full investigation and return the complete result."""
        self._log_audit(AuditAction.INVESTIGATE, None, query)

        result = await self._loop.run(
            query=query,
            system=self._system_prompt,
            history=self._history,
        )

        self._history.append(LLMMessage(role="user", content=query))
        self._history.append(
            LLMMessage(
                role="assistant",
                content=result.content,
                thought=result.thought or None,
            )
        )

        summary = (
            f"Thought {len(result.thought)} chars, "
            f"answered in {result.turns_taken} turns, "
            f"executed {len(result.tool_calls_executed)} tools"
        )
        self._log_audit(
            AuditAction.INVESTIGATE,
            None,
            query,
            analysis=result.thought[:500] if result.thought else "",
            recommendation=summary,
        )
        self.flush_audit_entries()
        return result

    async def stream_investigate(self, query: str):
        """Stream every event from the reasoning loop for live rendering."""
        self._log_audit(AuditAction.INVESTIGATE, None, query)

        thought_parts: list[str] = []
        content_parts: list[str] = []

        async for event in self._loop.stream_events(
            query=query,
            system=self._system_prompt,
            history=self._history,
        ):
            if event.kind.value == "thought":
                thought_parts.append(event.content)
            elif event.kind.value == "content":
                content_parts.append(event.content)
            yield event

        self._history.append(LLMMessage(role="user", content=query))
        self._history.append(
            LLMMessage(
                role="assistant",
                content="".join(content_parts),
                thought="".join(thought_parts) or None,
            )
        )
        self.flush_audit_entries()

    async def chat(self, message: str) -> str:
        """Simple chat interface — returns the final answer text."""
        result = await self.investigate(message)
        return result.content

    def get_history(self) -> list[LLMMessage]:
        """Return the conversation history."""
        return list(self._history)

    def get_audit_entries(self) -> list[AuditEntry]:
        """Return all audit entries."""
        return list(self._audit_entries)

    def clear_history(self) -> None:
        """Reset conversation history."""
        self._history.clear()

    def _log_audit(
        self,
        action: AuditAction,
        transaction_id: Optional[str],
        event: str,
        analysis: str = "",
        recommendation: str = "",
    ) -> None:
        entry = AuditEntry(
            audit_id=f"AUD_{uuid.uuid4().hex[:8]}",
            transaction_id=transaction_id,
            action=action,
            event=event,
            analysis=analysis,
            recommendation=recommendation,
            created_at=datetime.now(timezone.utc),
            created_by="true_llm_agent",
        )
        self._audit_entries.append(entry)
        self._pending_audit_entries.append(entry)

    def flush_audit_entries(self) -> None:
        if self._repository and self._repository.available and self._pending_audit_entries:
            try:
                self._repository.save_audit_entries(self._pending_audit_entries)
            except Exception:
                logger.debug("Failed to persist audit entries", exc_info=True)
            self._pending_audit_entries.clear()
