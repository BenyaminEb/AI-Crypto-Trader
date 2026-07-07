"""Test fixtures — mock engines and helpers for validation tests.

Provides mock implementations of all engine interfaces
for deterministic, isolated integration testing.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from crypto_trader.application.indicators.base import (
    IndicatorContext,
    IndicatorResult,
)
from crypto_trader.application.indicators.engine import IndicatorEngine
from crypto_trader.application.indicators.registry import IndicatorRegistry
from crypto_trader.application.market.service.market_data_service import (
    MarketDataService,
)
from crypto_trader.application.paper_trading.engine import PaperTradingEngine
from crypto_trader.application.portfolio.engine import PortfolioEngine
from crypto_trader.application.risk.engine import RiskEngine
from crypto_trader.application.strategy.base import (
    Signal,
    SignalConfidence,
    TradingDecision,
)
from crypto_trader.application.strategy.engine import StrategyEngine
from crypto_trader.application.system_validation.test_datasets import (
    TestDatasets,
    deterministic_ohlcv,
)
from crypto_trader.domain.market.models.models import OHLCV


def create_mock_engines(
    market_data: MarketDataService | None = None,
    indicator_engine: IndicatorEngine | None = None,
    strategy_engine: StrategyEngine | None = None,
    risk_engine: RiskEngine | None = None,
    paper_trading: PaperTradingEngine | None = None,
    portfolio_engine: PortfolioEngine | None = None,
) -> dict[str, Any]:
    """Create or use provided mock engines.

    Returns dict of all engines for DI.
    """
    return {
        "market_data": market_data or MagicMock(spec=MarketDataService),
        "indicator_engine": indicator_engine or MagicMock(spec=IndicatorEngine),
        "strategy_engine": strategy_engine or MagicMock(spec=StrategyEngine),
        "risk_engine": risk_engine or MagicMock(spec=RiskEngine),
        "paper_trading": paper_trading or MagicMock(spec=PaperTradingEngine),
        "portfolio_engine": portfolio_engine or MagicMock(spec=PortfolioEngine),
    }


def make_mock_signal(
    decision: TradingDecision = TradingDecision.ENTRY_LONG,
    symbol: str = "BTC/USDT",
    exchange: str = "paper",
    price: Decimal = Decimal("50000"),
    quantity: Decimal = Decimal("1.0"),
    confidence: SignalConfidence = SignalConfidence.HIGH,
) -> Signal:
    """Create a deterministic Signal for testing."""
    return Signal(
        strategy="test_strategy",
        strategy_version="1.0.0",
        exchange=exchange,
        symbol=symbol,
        timeframe="1h",
        decision=decision,
        confidence=confidence,
        price=price,
        quantity=quantity,
        reason="test signal",
        indicator_values={},
    )


class MockMarketDataService:
    """Deterministic mock MarketDataService for integration tests.

    Returns fixed datasets on get_ohlcv calls.
    """

    def __init__(
        self,
        dataset: str = "up",
        default_candles: int = 100,
    ) -> None:
        self._dataset = dataset
        self._default_candles = default_candles
        self._ohlcv_calls: list[dict[str, Any]] = []
        self._ticker_calls: list[dict[str, Any]] = []

    async def get_ohlcv(
        self,
        exchange: str = "paper",
        symbol: str = "BTC/USDT",
        interval: str = "1h",
        limit: int = 100,
    ) -> list[OHLCV]:
        self._ohlcv_calls.append({
            "exchange": exchange,
            "symbol": symbol,
            "interval": interval,
            "limit": limit,
        })
        raw = TestDatasets.sine_wave(periods=limit, base_price=Decimal("100"), seed=42)
        data = [(float(raw[i]), float(raw[i]) * 1.01, float(raw[i]) * 0.99, float(raw[i]), 1000.0)
                for i in range(min(limit, len(raw)))]
        return list(deterministic_ohlcv(data, exchange, symbol, interval))

    async def get_latest_ticker(self, exchange: str, symbol: str) -> Any:
        self._ticker_calls.append({"exchange": exchange, "symbol": symbol})
        return None

    @property
    def ohlcv_calls(self) -> list[dict[str, Any]]:
        return list(self._ohlcv_calls)

    @property
    def ticker_calls(self) -> list[dict[str, Any]]:
        return list(self._ticker_calls)

    def reset(self) -> None:
        self._ohlcv_calls.clear()
        self._ticker_calls.clear()
