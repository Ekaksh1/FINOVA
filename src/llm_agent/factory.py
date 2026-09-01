"""Provider factory — model-agnostic instantiation.

This module provides the single entry point for creating LLM providers
without the caller needing to know which class to import. Switching from
OpenAI to Ollama is a single string change.
"""
from __future__ import annotations

from typing import Optional

from config.settings import settings

from .providers.base import LLMProvider


def create_provider(
    provider: Optional[str] = None,
    model: Optional[str] = None,
    api_key: Optional[str] = None,
    **kwargs,
) -> LLMProvider:
    """Create an LLM provider from a provider name string.

    This is the main factory function. It reads defaults from
    ``config/settings.py`` so callers only need to specify what differs.

    Args:
        provider: ``"openai"``, ``"anthropic"``, or ``"ollama"``.
            Defaults to ``Settings.LLM_PROVIDER``.
        model: Model name. Defaults to ``Settings.LLM_MODEL`` (or provider default).
        api_key: API key. Defaults to ``Settings.LLM_API_KEY``.
        **kwargs: Forwarded to the provider constructor.

    Returns:
        An initialised ``LLMProvider`` instance.

    Example::

        # Use Ollama (free, local)
        provider = create_provider("ollama", model="llama3.2")

        # Use OpenAI (requires API key)
        provider = create_provider("openai", model="gpt-4o-mini", api_key="sk-...")

        # Use Anthropic with extended thinking
        provider = create_provider("anthropic", model="claude-sonnet-4-20250514",
                                   thinking_budget_tokens=10000)
    """
    provider = (provider or settings.LLM_PROVIDER).lower()

    if provider == "openai":
        from .providers import OpenAIProvider
        return OpenAIProvider(
            api_key=api_key or settings.LLM_API_KEY or "",
            model=model or settings.LLM_MODEL,
            **kwargs,
        )
    elif provider == "anthropic":
        from .providers import AnthropicProvider
        return AnthropicProvider(
            api_key=api_key or settings.LLM_API_KEY or "",
            model=model or settings.LLM_MODEL,
            **kwargs,
        )
    elif provider == "ollama":
        from .providers import OllamaProvider
        return OllamaProvider(
            model=model or "llama3.2",
            base_url=kwargs.pop("base_url", settings.OLLAMA_BASE_URL),
            **kwargs,
        )
    else:
        raise ValueError(
            f"Unknown provider '{provider}'. Choose from: openai, anthropic, ollama"
        )


def list_providers() -> list[dict]:
    """Return a summary of all available providers and their default models."""
    return [
        {
            "name": "openai",
            "default_model": "gpt-4o-mini",
            "requires_api_key": True,
            "supports_thoughts": "o1/o3 models",
            "streaming": True,
        },
        {
            "name": "anthropic",
            "default_model": "claude-sonnet-4-20250514",
            "requires_api_key": True,
            "supports_thoughts": "extended thinking",
            "streaming": True,
        },
        {
            "name": "ollama",
            "default_model": "llama3.2",
            "requires_api_key": False,
            "supports_thoughts": "<think> tags (DeepSeek-R1, etc.)",
            "streaming": True,
        },
    ]
