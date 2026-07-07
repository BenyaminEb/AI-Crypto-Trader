"""Indicator Engine — Phase 4.1.

Pure function indicators with composable pipelines.
Registry + Factory + Plugin pattern matching exchange plugin architecture.
"""
from __future__ import annotations

from crypto_trader.application.indicators.base import (
    BaseIndicator,
    IndicatorContext,
    IndicatorMeta,
    IndicatorResult,
)
from crypto_trader.application.indicators.engine import (
    IndicatorEngine,
    IndicatorPipeline,
)
from crypto_trader.application.indicators.registry import (
    IndicatorFactory,
    IndicatorRegistry,
    get_indicator_registry,
)
from crypto_trader.application.indicators.cache import IndicatorCache
from crypto_trader.application.indicators.health import IndicatorHealth
from crypto_trader.application.indicators.builtins.sma import SMAIndicator
from crypto_trader.application.indicators.builtins.ema import EMAIndicator
from crypto_trader.application.indicators.builtins.wma import WMAIndicator
from crypto_trader.application.indicators.builtins.vwma import VWMAIndicator
from crypto_trader.application.indicators.builtins.rsi import RSIIndicator
from crypto_trader.application.indicators.builtins.macd import MACDIndicator
from crypto_trader.application.indicators.builtins.atr import ATRIndicator
from crypto_trader.application.indicators.builtins.adx import ADXIndicator
from crypto_trader.application.indicators.builtins.cci import CCIIndicator
from crypto_trader.application.indicators.builtins.vwap import VWAPIndicator
from crypto_trader.application.indicators.builtins.obv import OBVIndicator
from crypto_trader.application.indicators.builtins.mfi import MFIIndicator
from crypto_trader.application.indicators.builtins.bollinger import BollingerBandsIndicator
from crypto_trader.application.indicators.builtins.donchian import DonchianChannelIndicator
from crypto_trader.application.indicators.builtins.stoch_rsi import StochasticRSIIndicator
from crypto_trader.application.indicators.builtins.ichimoku import IchimokuIndicator
from crypto_trader.application.indicators.builtins.supertrend import SuperTrendIndicator

__all__ = [
    "BaseIndicator",
    "IndicatorContext",
    "IndicatorMeta",
    "IndicatorResult",
    "IndicatorEngine",
    "IndicatorPipeline",
    "IndicatorRegistry",
    "IndicatorFactory",
    "get_indicator_registry",
    "IndicatorCache",
    "IndicatorHealth",
    # Builtins
    "SMAIndicator",
    "EMAIndicator",
    "WMAIndicator",
    "VWMAIndicator",
    "RSIIndicator",
    "MACDIndicator",
    "ATRIndicator",
    "ADXIndicator",
    "CCIIndicator",
    "VWAPIndicator",
    "OBVIndicator",
    "MFIIndicator",
    "BollingerBandsIndicator",
    "DonchianChannelIndicator",
    "StochasticRSIIndicator",
    "IchimokuIndicator",
    "SuperTrendIndicator",
]
