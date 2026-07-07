"""Portfolio metric plugin loader.

Auto-discovers and registers all built-in portfolio metric classes.
Delegates to shared plugin_loader infrastructure.
"""
from __future__ import annotations

from crypto_trader.application.portfolio.base import BasePortfolioMetric
from crypto_trader.application.portfolio.registry import (
    get_portfolio_metric_registry,
)
from crypto_trader.infrastructure.plugin_loader import load_plugins


def load_all_portfolio_metrics() -> int:
    """Discover and register all built-in portfolio metrics.

    Returns number of metrics registered.
    """
    return load_plugins(
        plugin_root="crypto_trader.application.portfolio.builtins",
        base_class=BasePortfolioMetric,
        register_fn=lambda name, cls: get_portfolio_metric_registry().register(name, cls),
    )
