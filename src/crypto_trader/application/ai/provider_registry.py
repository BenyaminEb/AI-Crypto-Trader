"""Registry and factory for AI providers.

Same Registry/Factory pattern as ExchangeRegistry.
"""
from __future__ import annotations

from typing import Any

from crypto_trader.application.ai.base import BaseAIProvider


class AIProviderRegistry:
    """Registry of AI provider classes.

    Maps provider names (lowercase) to BaseAIProvider subclasses.
    """

    def __init__(self) -> None:
        self._providers: dict[str, type[BaseAIProvider]] = {}

    def register(
        self, name: str, provider_cls: type[BaseAIProvider]
    ) -> None:
        """Register an AI provider class."""
        normalized = name.strip().lower()
        self._providers[normalized] = provider_cls

    def get(self, name: str) -> type[BaseAIProvider] | None:
        """Look up a provider class by name."""
        return self._providers.get(name.strip().lower())

    def list(self) -> list[str]:
        """Return sorted list of registered provider names."""
        return sorted(self._providers.keys())

    def __contains__(self, name: str) -> bool:
        return name.strip().lower() in self._providers

    def __len__(self) -> int:
        return len(self._providers)


class AIProviderFactory:
    """Creates AI provider instances from registry."""

    def __init__(self, registry: AIProviderRegistry) -> None:
        self._registry = registry

    def create(self, name: str, **kwargs: Any) -> BaseAIProvider:
        """Instantiate an AI provider by name.

        Args:
            name: Provider name (lowercase).
            **kwargs: Arguments passed to the provider constructor.

        Returns:
            Configured BaseAIProvider instance.
        """
        provider_cls = self._registry.get(name)
        if provider_cls is None:
            raise ValueError(
                f"Unknown AI provider '{name}'. "
                f"Registered: {', '.join(self._registry.list()) or '(none)'}"
            )
        return provider_cls(**kwargs)
