"""StrategyContext — input data for strategy evaluation.

Bundles market data, indicator results, and position state.
All immutable.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from crypto_trader.application.indicators.base import IndicatorResult
from crypto_trader.domain.market.models.models import OHLCV, Ticker


@dataclass(frozen=True)
class StrategyContext:
    """Complete context for strategy evaluation.

    Every strategy receives one of these per call.
    """

    exchange: str
    symbol: str
    timeframe: str
    ohlcv: tuple[OHLCV, ...] = ()
    ticker: Ticker | None = None
    indicators: dict[str, IndicatorResult] = field(default_factory=dict)
    current_position_qty: Decimal = Decimal("0")
    current_position_side: str | None = None  # "LONG", "SHORT", None
    unrealized_pnl: Decimal = Decimal("0")
    decision_history: tuple[str, ...] = ()  # last N decisions
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def close_prices(self) -> tuple[Decimal, ...]:
        return tuple(c.close.value for c in self.ohlcv)

    @property
    def has_position(self) -> bool:
        return self.current_position_qty > Decimal("0")
