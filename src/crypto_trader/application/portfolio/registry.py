"""Portfolio Metric Registry + Factory."""
from __future__ import annotations

import logging
from typing import Any

from crypto_trader.application.portfolio.base import BasePortfolioMetric

logger = logging.getLogger("crypto_trader.portfolio.registry")


class PortfolioMetricRegistry:
    def __init__(self) -> None:
        self._metrics: dict[str, type[BasePortfolioMetric]] = {}

    def register(self, name: str, metric_cls: type[BasePortfolioMetric]) -> None:
        normalised = name.strip().lower()
        if normalised in self._metrics:
            logger.warning("Overwriting metric '%s'", normalised)
        self._metrics[normalised] = metric_cls

    def get(self, name: str) -> type[BasePortfolioMetric] | None:
        return self._metrics.get(name.strip().lower())

    def list(self) -> list[str]:
        return sorted(self._metrics.keys())

    def __contains__(self, name: str) -> bool:
        return name.strip().lower() in self._metrics

    def __len__(self) -> int:
        return len(self._metrics)


_registry: PortfolioMetricRegistry | None = None


def get_portfolio_metric_registry() -> PortfolioMetricRegistry:
    global _registry
    if _registry is None:
        _registry = PortfolioMetricRegistry()
    return _registry


class PortfolioMetricFactory:
    def __init__(self, registry: PortfolioMetricRegistry | None = None) -> None:
        self._registry = registry or get_portfolio_metric_registry()

    def create(self, name: str, **params: Any) -> BasePortfolioMetric:
        metric_cls = self._registry.get(name)
        if metric_cls is None:
            raise ValueError(
                f"Unknown metric '{name}'. "
                f"Registered: {', '.join(self._registry.list()) or '(none)'}"
            )
        return metric_cls(**params)

    def list_available(self) -> list[str]:
        return self._registry.list()
