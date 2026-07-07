"""MarketSnapshot — aggregated market state for a symbol.

Combines latest ticker, order book, trades, funding rate,
and open interest into a single snapshot object.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from crypto_trader.domain.market.models.models import (
    FundingRate,
    Liquidation,
    OHLCV,
    OpenInterest,
    OrderBook,
    Ticker,
    Trade,
)


@dataclass(frozen=True)
class MarketSnapshot:
    """Aggregated market state for a single exchange + symbol at a point in time.

    This is the top-level read model returned by MarketDataService.
    Individual fields may be None if data is unavailable.
    """

    exchange: str
    symbol: str
    ticker: Ticker | None = None
    orderbook: OrderBook | None = None
    recent_trades: tuple[Trade, ...] = field(default_factory=tuple)
    funding_rate: FundingRate | None = None
    open_interest: OpenInterest | None = None
    latest_liquidation: Liquidation | None = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def has_ticker(self) -> bool:
        return self.ticker is not None

    @property
    def has_orderbook(self) -> bool:
        return self.orderbook is not None

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dict for API responses."""
        return {
            "exchange": self.exchange,
            "symbol": self.symbol,
            "ticker": str(self.ticker) if self.ticker else None,
            "has_orderbook": self.has_orderbook,
            "trade_count": len(self.recent_trades),
            "has_funding_rate": self.funding_rate is not None,
            "has_open_interest": self.open_interest is not None,
            "timestamp": self.timestamp.isoformat(),
        }
