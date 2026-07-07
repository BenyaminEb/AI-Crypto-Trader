"""Base indicator protocol and shared DTOs.

Every indicator is a pure function plugin.
Immutable inputs, immutable outputs, no side effects.
"""
from __future__ import annotations

import abc
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Generic, TypeVar

from crypto_trader.domain.market.models.models import OHLCV, Ticker, Trade

T = TypeVar("T")


@dataclass(frozen=True)
class IndicatorMeta:
    """Metadata describing an indicator's identity."""

    name: str
    version: str = "1.0.0"
    description: str = ""
    category: str = "trend"  # trend, momentum, volatility, volume, other
    min_periods: int = 1
    timeout_ms: int = 1000
    tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class IndicatorContext:
    """Context passed to every indicator calculation.

    Immutable — never modified by indicators.
    """

    exchange: str
    symbol: str
    timeframe: str
    ohlcv: tuple[OHLCV, ...] = ()
    ticker: Ticker | None = None
    trades: tuple[Trade, ...] = ()
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def close_prices(self) -> tuple[Decimal, ...]:
        return tuple(c.close.value for c in self.ohlcv)

    @property
    def high_prices(self) -> tuple[Decimal, ...]:
        return tuple(c.high.value for c in self.ohlcv)

    @property
    def low_prices(self) -> tuple[Decimal, ...]:
        return tuple(c.low.value for c in self.ohlcv)

    @property
    def open_prices(self) -> tuple[Decimal, ...]:
        return tuple(c.open.value for c in self.ohlcv)

    @property
    def volumes(self) -> tuple[Decimal, ...]:
        return tuple(c.volume.value for c in self.ohlcv)

    @property
    def ohlcv_count(self) -> int:
        return len(self.ohlcv)


@dataclass(frozen=True)
class IndicatorResult:
    """Immutable output from an indicator calculation.

    ``values`` holds the primary output series.
    ``extra`` holds secondary lines (upper/lower bands, histograms).
    """

    indicator: str
    exchange: str
    symbol: str
    timeframe: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    values: tuple[Decimal, ...] = ()
    extra: dict[str, tuple[Decimal, ...]] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)
    cached: bool = False

    @property
    def current_value(self) -> Decimal | None:
        return self.values[-1] if self.values else None

    def to_dict(self) -> dict[str, Any]:
        return {
            "indicator": self.indicator,
            "exchange": self.exchange,
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "timestamp": self.timestamp.isoformat(),
            "current_value": str(self.current_value) if self.current_value is not None else None,
            "cached": self.cached,
        }


class BaseIndicator(abc.ABC):
    """Abstract base for all indicator plugins.

    Every built-in and third-party indicator extends this.
    Indicators self-register via ``IndicatorRegistry``.
    """

    @property
    @abc.abstractmethod
    def meta(self) -> IndicatorMeta:
        """Return indicator metadata (name, version, category)."""
        ...

    @abc.abstractmethod
    async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
        """Pure calculation — no side effects, no I/O.

        Args:
            ctx: Input data (OHLCV, ticker, trades).

        Returns:
            Immutable IndicatorResult.
        """
        ...

    def __repr__(self) -> str:
        return f"{self.meta.name}(v{self.meta.version})"
