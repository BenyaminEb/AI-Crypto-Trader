"""Indicator plugin loader.

Auto-discovers and registers all built-in indicator classes.
Delegates to shared plugin_loader infrastructure.
"""
from __future__ import annotations

from crypto_trader.application.indicators.base import BaseIndicator
from crypto_trader.application.indicators.registry import (
    get_indicator_registry,
)
from crypto_trader.infrastructure.plugin_loader import load_plugins


def load_all_indicators() -> int:
    """Discover and register all built-in indicators.

    Returns number of indicators registered.
    """
    return load_plugins(
        plugin_root="crypto_trader.application.indicators.builtins",
        base_class=BaseIndicator,
        register_fn=lambda name, cls: get_indicator_registry().register(name, cls),
    )
