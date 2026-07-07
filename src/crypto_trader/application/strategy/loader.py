"""Strategy plugin loader.

Auto-discovers and registers all built-in strategy classes.
Delegates to shared plugin_loader infrastructure.
"""
from __future__ import annotations

from crypto_trader.application.strategy.base import BaseStrategy
from crypto_trader.application.strategy.registry import (
    get_strategy_registry,
)
from crypto_trader.infrastructure.plugin_loader import load_plugins


def load_all_strategies() -> int:
    """Discover and register all built-in strategies.

    Returns number of strategies registered.
    """
    return load_plugins(
        plugin_root="crypto_trader.application.strategy.builtins",
        base_class=BaseStrategy,
        register_fn=lambda name, cls: get_strategy_registry().register(name, cls),
    )
