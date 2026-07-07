"""Strategy Registry + Factory.

Mirrors exchange plugin architecture.
Strategies self-register; factory creates instances.
"""
from __future__ import annotations

import logging
from typing import Any

from crypto_trader.application.strategy.base import BaseStrategy

logger = logging.getLogger("crypto_trader.strategy.registry")


class StrategyRegistry:
    """Catalogue of all known strategy classes."""

    def __init__(self) -> None:
        self._strategies: dict[str, type[BaseStrategy]] = {}

    def register(self, name: str, strategy_cls: type[BaseStrategy]) -> None:
        normalised = name.strip().lower()
        if normalised in self._strategies:
            logger.warning(
                "Overwriting strategy '%s' (%s) with %s",
                normalised,
                self._strategies[normalised].__name__,
                strategy_cls.__name__,
            )
        self._strategies[normalised] = strategy_cls

    def unregister(self, name: str) -> None:
        self._strategies.pop(name.strip().lower(), None)

    def get(self, name: str) -> type[BaseStrategy] | None:
        return self._strategies.get(name.strip().lower())

    def list(self) -> list[str]:
        return sorted(self._strategies.keys())

    def __contains__(self, name: str) -> bool:
        return name.strip().lower() in self._strategies

    def __len__(self) -> int:
        return len(self._strategies)


_registry: StrategyRegistry | None = None


def get_strategy_registry() -> StrategyRegistry:
    global _registry
    if _registry is None:
        _registry = StrategyRegistry()
    return _registry


class StrategyFactory:
    """Creates configured strategy instances from the registry."""

    def __init__(self, registry: StrategyRegistry | None = None) -> None:
        self._registry = registry or get_strategy_registry()

    def create(self, name: str, **params: Any) -> BaseStrategy:
        strategy_cls = self._registry.get(name)
        if strategy_cls is None:
            raise ValueError(
                f"Unknown strategy '{name}'. "
                f"Registered: {', '.join(self._registry.list()) or '(none)'}"
            )
        return strategy_cls(**params)

    def list_available(self) -> list[str]:
        return self._registry.list()
