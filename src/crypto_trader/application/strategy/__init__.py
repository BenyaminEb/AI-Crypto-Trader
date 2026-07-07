"""Strategy Engine — Phase 4.2.

Strategies consume IndicatorEngine + MarketDataService.
Produce Signals — never place orders, never manage risk.
Registry + Factory + Plugin pattern.
"""
from __future__ import annotations

from crypto_trader.application.strategy.base import (
    BaseStrategy,
    Signal,
    SignalConfidence,
    StrategyMeta,
    TradingDecision,
)
from crypto_trader.application.strategy.engine import StrategyEngine
from crypto_trader.application.strategy.registry import (
    StrategyFactory,
    StrategyRegistry,
    get_strategy_registry,
)
from crypto_trader.application.strategy.executor import StrategyExecutor
from crypto_trader.application.strategy.validator import StrategyValidator
from crypto_trader.application.strategy.builtins.ema_cross import EmaCrossStrategy
from crypto_trader.application.strategy.builtins.rsi_reversal import RsiReversalStrategy
from crypto_trader.application.strategy.builtins.macd_trend import MacdTrendStrategy
from crypto_trader.application.strategy.builtins.bollinger_reversion import BollingerMeanReversionStrategy
from crypto_trader.application.strategy.builtins.breakout import BreakoutStrategy
from crypto_trader.application.strategy.builtins.donchian_breakout import DonchianBreakoutStrategy
from crypto_trader.application.strategy.builtins.supertrend_strategy import SuperTrendStrategy
from crypto_trader.application.strategy.builtins.multi_indicator import MultiIndicatorStrategy

__all__ = [
    "BaseStrategy",
    "Signal",
    "SignalConfidence",
    "StrategyMeta",
    "TradingDecision",
    "StrategyEngine",
    "StrategyRegistry",
    "StrategyFactory",
    "get_strategy_registry",
    "StrategyExecutor",
    "StrategyValidator",
    # Builtins
    "EmaCrossStrategy",
    "RsiReversalStrategy",
    "MacdTrendStrategy",
    "BollingerMeanReversionStrategy",
    "BreakoutStrategy",
    "DonchianBreakoutStrategy",
    "SuperTrendStrategy",
    "MultiIndicatorStrategy",
]
