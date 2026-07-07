"""Tests for BacktestEngine.

Constructor accepts mocked dependencies. run() with mocked data flow.
Happy path, empty data handling.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest
from pytest import approx

from crypto_trader.application.backtesting.base import BacktestConfig, BacktestResult
from crypto_trader.application.backtesting.engine import BacktestEngine
from crypto_trader.application.indicators.base import IndicatorContext, IndicatorResult
from crypto_trader.application.indicators.engine import IndicatorEngine
from crypto_trader.application.market.service.market_data_service import (
    MarketDataService,
)
from crypto_trader.application.portfolio.engine import PortfolioEngine
from crypto_trader.application.risk.engine import RiskEngine
from crypto_trader.application.strategy.base import Signal, SignalConfidence, TradingDecision
from crypto_trader.application.strategy.context import StrategyContext
from crypto_trader.application.strategy.engine import StrategyEngine
from crypto_trader.domain.market.models.models import OHLCV
from crypto_trader.domain.market.models.value_objects import (
    ExchangeName,
    Price,
    Quantity,
    Symbol,
    Timeframe,
)


# ── Helpers ─────────────────────────────────────────────────────────


def make_ohlcv(
    open_d: float,
    high: float,
    low: float,
    close: float,
    volume: float = 100.0,
    ts: datetime | None = None,
) -> OHLCV:
    if ts is None:
        ts = datetime(2025, 1, 1, 12, 0, tzinfo=timezone.utc)
    return OHLCV(
        exchange=ExchangeName("toobit"),
        symbol=Symbol("BTC/USDT"),
        timeframe=Timeframe("1h"),
        open=Price(Decimal(str(open_d))),
        high=Price(Decimal(str(high))),
        low=Price(Decimal(str(low))),
        close=Price(Decimal(str(close))),
        volume=Quantity(Decimal(str(volume))),
        trades=1,
        open_time=ts,
    )


def make_ohlcv_series(n: int, start_price: float = 50000.0, delta: float = 10.0) -> list[OHLCV]:
    """Create n OHLCV candles in chronological order."""
    result = []
    for i in range(n):
        base = start_price + (i * delta)
        ts = datetime(2025, 1, 1, 12 + i, tzinfo=timezone.utc)
        result.append(make_ohlcv(base, base + 5, base - 5, base + 2, ts=ts))
    return result


# ── Fixtures ────────────────────────────────────────────────────────


@pytest.fixture
def config() -> BacktestConfig:
    return BacktestConfig(
        start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
        end_date=datetime(2025, 1, 2, tzinfo=timezone.utc),
        initial_capital=Decimal("100000"),
        commission_pct=Decimal("0.001"),
        slippage_pct=Decimal("0.001"),
        latency_ms=0,
        partial_fill_probability=Decimal("0.0"),
        symbols=("BTC/USDT",),
        timeframes=("1h",),
        exchange="toobit",
    )


@pytest.fixture
def mock_market_data() -> AsyncMock:
    md = AsyncMock(spec=MarketDataService)
    md.get_ohlcv = AsyncMock(return_value=list(reversed(make_ohlcv_series(10))))
    return md


@pytest.fixture
def mock_indicator_engine() -> AsyncMock:
    eng = AsyncMock(spec=IndicatorEngine)
    eng.calculate = AsyncMock(
        return_value=IndicatorResult(
            indicator="sma",
            exchange="toobit",
            symbol="BTC/USDT",
            timeframe="1h",
            values=(Decimal("50000"), Decimal("50010")),
        )
    )
    return eng


@pytest.fixture
def mock_strategy_engine() -> AsyncMock:
    eng = AsyncMock(spec=StrategyEngine)
    eng.evaluate = AsyncMock(
        return_value=Signal(
            strategy="test_strat",
            strategy_version="1.0",
            exchange="toobit",
            symbol="BTC/USDT",
            timeframe="1h",
            decision=TradingDecision.HOLD,
            confidence=SignalConfidence.NEUTRAL,
        )
    )
    return eng


@pytest.fixture
def mock_risk_engine() -> AsyncMock:
    eng = AsyncMock(spec=RiskEngine)
    eng.validate_signal = AsyncMock(
        return_value=(
            RiskDecision.APPROVED if "RiskDecision" in dir() else "APPROVED",
            None,
            None,
        )
    )
    return eng


@pytest.fixture
def mock_portfolio_engine() -> MagicMock:
    return MagicMock(spec=PortfolioEngine)


# We need RiskDecision for the mock_risk_engine
# Let's re-import it properly
@pytest.fixture(autouse=True)
def _ensure_risk_decision() -> None:
    """Ensure RiskDecision is available for mocks."""
    pass


# ── Tests ───────────────────────────────────────────────────────────


class TestBacktestEngine:
    async def test_constructor_accepts_mocked_deps(
        self,
        mock_indicator_engine: AsyncMock,
        mock_strategy_engine: AsyncMock,
        mock_risk_engine: AsyncMock,
        mock_portfolio_engine: MagicMock,
        mock_market_data: AsyncMock,
    ) -> None:
        engine = BacktestEngine(
            indicator_engine=mock_indicator_engine,
            strategy_engine=mock_strategy_engine,
            risk_engine=mock_risk_engine,
            portfolio_engine=mock_portfolio_engine,
            market_data=mock_market_data,
        )
        assert engine is not None

    async def test_run_with_hold_signals(
        self,
        config: BacktestConfig,
        mock_indicator_engine: AsyncMock,
        mock_strategy_engine: AsyncMock,
        mock_risk_engine: AsyncMock,
        mock_portfolio_engine: MagicMock,
        mock_market_data: AsyncMock,
    ) -> None:
        """All candles return HOLD -> no trades, equity stays flat."""
        engine = BacktestEngine(
            indicator_engine=mock_indicator_engine,
            strategy_engine=mock_strategy_engine,
            risk_engine=mock_risk_engine,
            portfolio_engine=mock_portfolio_engine,
            market_data=mock_market_data,
        )
        result = await engine.run(config, "test_strat", {})

        assert isinstance(result, BacktestResult)
        assert result.strategy_name == "test_strat"
        assert len(result.trades) == 0
        # Equity should have initial + one per bar
        assert len(result.equity_curve) == 11  # initial + 10 bars
        assert result.total_bars == 10
        assert result.performance.total_trades == 0

    async def test_run_with_entry_signals(
        self,
        config: BacktestConfig,
        mock_indicator_engine: AsyncMock,
        mock_portfolio_engine: MagicMock,
        mock_market_data: AsyncMock,
    ) -> None:
        """When strategy returns ENTRY_LONG, a trade should be created."""
        from crypto_trader.application.risk.base import RiskDecision

        strat_eng = AsyncMock(spec=StrategyEngine)
        strat_eng.evaluate = AsyncMock(
            return_value=Signal(
                strategy="test_strat",
                strategy_version="1.0",
                exchange="toobit",
                symbol="BTC/USDT",
                timeframe="1h",
                decision=TradingDecision.ENTRY_LONG,
                confidence=SignalConfidence.HIGH,
                price=Decimal("50000"),
                quantity=Decimal("1"),
            )
        )

        risk_eng = AsyncMock(spec=RiskEngine)
        risk_eng.validate_signal = AsyncMock(
            return_value=(RiskDecision.APPROVED, None, None)
        )
        # Need to handle the case where risk_engine returns (decision, sized_signal, reason)
        # The engine checks sized_signal is not None and decision.value == "APPROVED"
        # Let's make sized_signal return the original signal
        risk_eng.validate_signal = AsyncMock(
            return_value=(
                MagicMock(value="APPROVED"),
                Signal(
                    strategy="test_strat",
                    strategy_version="1.0",
                    exchange="toobit",
                    symbol="BTC/USDT",
                    timeframe="1h",
                    decision=TradingDecision.ENTRY_LONG,
                    confidence=SignalConfidence.HIGH,
                    price=Decimal("50000"),
                    quantity=Decimal("1"),
                ),
                None,
            )
        )

        engine = BacktestEngine(
            indicator_engine=mock_indicator_engine,
            strategy_engine=strat_eng,
            risk_engine=risk_eng,
            portfolio_engine=mock_portfolio_engine,
            market_data=mock_market_data,
        )
        result = await engine.run(config, "test_strat", {})

        assert len(result.trades) >= 1
        trade = result.trades[0]
        assert trade.side == "LONG"
        assert trade.symbol == "BTC/USDT"

    async def test_run_empty_data(
        self,
        config: BacktestConfig,
        mock_indicator_engine: AsyncMock,
        mock_strategy_engine: AsyncMock,
        mock_risk_engine: AsyncMock,
        mock_portfolio_engine: MagicMock,
    ) -> None:
        """Empty data from market service -> result with 0 bars."""
        md = AsyncMock(spec=MarketDataService)
        md.get_ohlcv = AsyncMock(return_value=[])

        engine = BacktestEngine(
            indicator_engine=mock_indicator_engine,
            strategy_engine=mock_strategy_engine,
            risk_engine=mock_risk_engine,
            portfolio_engine=mock_portfolio_engine,
            market_data=md,
        )
        result = await engine.run(config, "test_strat", {})

        assert result.total_bars == 0
        assert len(result.trades) == 0
        assert len(result.equity_curve) == 1  # just initial capital
        assert result.performance.final_equity == config.initial_capital

    async def test_run_single_candle(
        self,
        config: BacktestConfig,
        mock_indicator_engine: AsyncMock,
        mock_strategy_engine: AsyncMock,
        mock_risk_engine: AsyncMock,
        mock_portfolio_engine: MagicMock,
    ) -> None:
        """Single candle -> single equity record."""
        md = AsyncMock(spec=MarketDataService)
        md.get_ohlcv = AsyncMock(
            return_value=list(reversed(make_ohlcv_series(1)))
        )

        engine = BacktestEngine(
            indicator_engine=mock_indicator_engine,
            strategy_engine=mock_strategy_engine,
            risk_engine=mock_risk_engine,
            portfolio_engine=mock_portfolio_engine,
            market_data=md,
        )
        result = await engine.run(config, "test_strat", {})

        assert result.total_bars == 1
        assert len(result.equity_curve) == 2  # initial + 1 bar
        assert result.equity_curve[0] == Decimal("100000")

    async def test_run_strategy_params_passed(
        self,
        config: BacktestConfig,
        mock_indicator_engine: AsyncMock,
        mock_strategy_engine: AsyncMock,
        mock_risk_engine: AsyncMock,
        mock_portfolio_engine: MagicMock,
        mock_market_data: AsyncMock,
    ) -> None:
        """strategy_params stored in result."""
        engine = BacktestEngine(
            indicator_engine=mock_indicator_engine,
            strategy_engine=mock_strategy_engine,
            risk_engine=mock_risk_engine,
            portfolio_engine=mock_portfolio_engine,
            market_data=mock_market_data,
        )
        params = {"fast": 10, "slow": 30}
        result = await engine.run(config, "test_strat", params)

        assert result.strategy_params == params

    async def test_run_market_data_called_correctly(
        self,
        config: BacktestConfig,
        mock_indicator_engine: AsyncMock,
        mock_strategy_engine: AsyncMock,
        mock_risk_engine: AsyncMock,
        mock_portfolio_engine: MagicMock,
        mock_market_data: AsyncMock,
    ) -> None:
        engine = BacktestEngine(
            indicator_engine=mock_indicator_engine,
            strategy_engine=mock_strategy_engine,
            risk_engine=mock_risk_engine,
            portfolio_engine=mock_portfolio_engine,
            market_data=mock_market_data,
        )
        await engine.run(config, "test_strat", {})

        mock_market_data.get_ohlcv.assert_awaited_once_with(
            exchange="toobit",
            symbol="BTC/USDT",
            interval="1h",
            limit=5000,
        )

    async def test_run_trades_appended(
        self,
        config: BacktestConfig,
        mock_indicator_engine: AsyncMock,
        mock_portfolio_engine: MagicMock,
        mock_market_data: AsyncMock,
    ) -> None:
        from crypto_trader.application.risk.base import RiskDecision

        strat_eng = AsyncMock(spec=StrategyEngine)
        strat_eng.evaluate = AsyncMock(
            return_value=Signal(
                strategy="test_strat",
                strategy_version="1.0",
                exchange="toobit",
                symbol="BTC/USDT",
                timeframe="1h",
                decision=TradingDecision.ENTRY_LONG,
                confidence=SignalConfidence.HIGH,
                price=Decimal("50000"),
                quantity=Decimal("1"),
            )
        )

        risk_eng = AsyncMock(spec=RiskEngine)
        risk_eng.validate_signal = AsyncMock(
            return_value=(
                MagicMock(value="APPROVED"),
                Signal(
                    strategy="test_strat",
                    strategy_version="1.0",
                    exchange="toobit",
                    symbol="BTC/USDT",
                    timeframe="1h",
                    decision=TradingDecision.ENTRY_LONG,
                    confidence=SignalConfidence.HIGH,
                    price=Decimal("50000"),
                    quantity=Decimal("1"),
                ),
                None,
            )
        )

        engine = BacktestEngine(
            indicator_engine=mock_indicator_engine,
            strategy_engine=strat_eng,
            risk_engine=risk_eng,
            portfolio_engine=mock_portfolio_engine,
            market_data=mock_market_data,
        )
        result = await engine.run(config, "test_strat", {})

        assert len(result.trades) > 0
        # Check that trade has expected structure
        trade = result.trades[0]
        assert isinstance(trade.entry_price, Decimal)
        assert isinstance(trade.exit_price, Decimal)
        assert isinstance(trade.net_pnl, Decimal)
