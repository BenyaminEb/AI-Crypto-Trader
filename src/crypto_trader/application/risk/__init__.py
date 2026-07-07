"""Risk Engine — Phase 4.3.

Validates signals against risk limits before execution.
Input: Signals, Portfolio, Account.
Output: Approved / Rejected / Modified decisions.
Registry + Factory + Plugin pattern.
"""
from __future__ import annotations

from crypto_trader.application.risk.base import (
    BaseRiskModel,
    RiskDecision,
    RiskLimits,
    RiskProfile,
)
from crypto_trader.application.risk.engine import RiskEngine
from crypto_trader.application.risk.registry import (
    RiskFactory,
    RiskRegistry,
    get_risk_registry,
)
from crypto_trader.application.risk.validator import RiskValidator
from crypto_trader.application.risk.calculator import RiskCalculator
from crypto_trader.application.risk.exposure import ExposureManager
from crypto_trader.application.risk.position_sizer import PositionSizer
from crypto_trader.application.risk.drawdown import DrawdownMonitor
from crypto_trader.application.risk.builtins.max_position_size import MaxPositionSizeRisk
from crypto_trader.application.risk.builtins.max_daily_loss import MaxDailyLossRisk
from crypto_trader.application.risk.builtins.max_drawdown import MaxDrawdownRisk
from crypto_trader.application.risk.builtins.max_exposure import MaxExposureRisk
from crypto_trader.application.risk.builtins.max_open_positions import MaxOpenPositionsRisk
from crypto_trader.application.risk.builtins.per_symbol_risk import PerSymbolRisk
from crypto_trader.application.risk.builtins.per_exchange_risk import PerExchangeRisk
from crypto_trader.application.risk.builtins.leverage_limits import LeverageLimitsRisk
from crypto_trader.application.risk.builtins.atr_sizing import AtrPositionSizing
from crypto_trader.application.risk.builtins.kelly_sizing import KellyPositionSizing
from crypto_trader.application.risk.builtins.fixed_fractional import FixedFractionalSizing
from crypto_trader.application.risk.builtins.risk_reward import RiskRewardValidator

__all__ = [
    "BaseRiskModel",
    "RiskDecision",
    "RiskLimits",
    "RiskProfile",
    "RiskEngine",
    "RiskRegistry",
    "RiskFactory",
    "get_risk_registry",
    "RiskValidator",
    "RiskCalculator",
    "ExposureManager",
    "PositionSizer",
    "DrawdownMonitor",
    # Builtins
    "MaxPositionSizeRisk",
    "MaxDailyLossRisk",
    "MaxDrawdownRisk",
    "MaxExposureRisk",
    "MaxOpenPositionsRisk",
    "PerSymbolRisk",
    "PerExchangeRisk",
    "LeverageLimitsRisk",
    "AtrPositionSizing",
    "KellyPositionSizing",
    "FixedFractionalSizing",
    "RiskRewardValidator",
]
