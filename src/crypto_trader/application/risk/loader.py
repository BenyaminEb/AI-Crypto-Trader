"""Risk model plugin loader.

Auto-discovers and registers all built-in risk model classes.
Delegates to shared plugin_loader infrastructure.
"""
from __future__ import annotations

from crypto_trader.application.risk.base import BaseRiskModel
from crypto_trader.application.risk.registry import get_risk_registry
from crypto_trader.infrastructure.plugin_loader import load_plugins


def load_all_risk_models() -> int:
    """Discover and register all built-in risk models.

    Returns number of risk models registered.
    """
    return load_plugins(
        plugin_root="crypto_trader.application.risk.builtins",
        base_class=BaseRiskModel,
        register_fn=lambda name, cls: get_risk_registry().register(name, cls),
    )
