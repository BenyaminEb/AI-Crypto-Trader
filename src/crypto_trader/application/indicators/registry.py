"""Indicator Registry + Factory.

Mirrors ExchangeRegistry/ExchangeFactory from the exchange plugin architecture.
Indicators self-register by class. Factory creates instances.
"""
from __future__ import annotations

import logging
from typing import Any

from crypto_trader.application.indicators.base import BaseIndicator

logger = logging.getLogger("crypto_trader.indicators.registry")


class IndicatorRegistry:
    """Catalogue of all known indicator classes.

    Indicators register themselves here, either automatically
    or manually for testing.
    """

    def __init__(self) -> None:
        self._indicators: dict[str, type[BaseIndicator]] = {}

    def register(
        self,
        name: str,
        indicator_cls: type[BaseIndicator],
    ) -> None:
        """Register an indicator class under its name."""
        normalised = name.strip().lower()
        if normalised in self._indicators:
            logger.warning(
                "Overwriting existing indicator '%s' (%s) with %s",
                normalised,
                self._indicators[normalised].__name__,
                indicator_cls.__name__,
            )
        self._indicators[normalised] = indicator_cls
        logger.debug("Registered indicator: %s → %s", normalised, indicator_cls.__name__)

    def unregister(self, name: str) -> None:
        """Remove an indicator from the registry."""
        self._indicators.pop(name.strip().lower(), None)

    def get(self, name: str) -> type[BaseIndicator] | None:
        """Look up an indicator class by name."""
        return self._indicators.get(name.strip().lower())

    def list(self) -> list[str]:
        """Return sorted list of all registered indicator names."""
        return sorted(self._indicators.keys())

    def __contains__(self, name: str) -> bool:
        return name.strip().lower() in self._indicators

    def __len__(self) -> int:
        return len(self._indicators)


_registry: IndicatorRegistry | None = None


def get_indicator_registry() -> IndicatorRegistry:
    """Get or create the global indicator registry singleton."""
    global _registry
    if _registry is None:
        _registry = IndicatorRegistry()
    return _registry


class IndicatorFactory:
    """Creates configured indicator instances from the registry."""

    def __init__(self, registry: IndicatorRegistry | None = None) -> None:
        self._registry = registry or get_indicator_registry()

    def create(self, name: str, **params: Any) -> BaseIndicator:
        """Instantiate an indicator by name with optional params."""
        indicator_cls = self._registry.get(name)
        if indicator_cls is None:
            raise ValueError(
                f"Unknown indicator '{name}'. "
                f"Registered: {', '.join(self._registry.list()) or '(none)'}"
            )
        return indicator_cls(**params)

    def list_available(self) -> list[str]:
        return self._registry.list()
