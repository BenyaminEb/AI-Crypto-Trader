"""Tests for ForwardTestingEngine — session lifecycle, run_forward_test, compare_expected_vs_executed."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, PropertyMock, patch

import pytest

from crypto_trader.application.forward_testing.base import (
    ForwardSession,
    ForwardTestConfig,
    ForwardTestResult,
    ForwardTradeComparison,
)
from crypto_trader.application.forward_testing.engine import (
    ForwardTestingEngine,
    _TickData,
)
from crypto_trader.application.forward_testing.validator import ForwardValidator
from crypto_trader.application.indicators.base import IndicatorContext, IndicatorResult
from crypto_trader.application.indicators.engine import IndicatorEngine
from crypto_trader.application.market.service.market_data_service import (
    MarketDataService,
)
from crypto_trader.application.market.service.market_snapshot import (
    MarketSnapshot,
)
from crypto_trader.application.paper_trading.engine import PaperTradingEngine
from crypto_trader.application.paper_trading.models import (
    PaperAccount,
    PaperExecutionReport,
    PaperOrder,
)
from crypto_trader.application.risk.engine import RiskEngine
from crypto_trader.application.strategy.base import Signal, SignalConfidence, TradingDecision
from crypto_trader.application.strategy.context import StrategyContext
from crypto_trader.application.strategy.engine import StrategyEngine
from crypto_trader.domain.trading.value_objects import OrderSide, OrderStatus, OrderType


# ── Fixtures ───────────────────────────────────────────────────


@pytest.fixture
def mock_strategy_engine() -> AsyncMock:
    engine = AsyncMock(spec=StrategyEngine)
    engine.evaluate = AsyncMock()
    return engine


@pytest.fixture
def mock_indicator_engine() -> AsyncMock:
    engine = AsyncMock(spec=IndicatorEngine)
    engine.calculate = AsyncMock()
    engine.calculate.return_value = MagicMock(spec=IndicatorResult)
    return engine


@pytest.fixture
def mock_risk_engine() -> AsyncMock:
    engine = AsyncMock(spec=RiskEngine)
    engine.validate_signal = AsyncMock()
    return engine


@pytest.fixture
def mock_paper_trading() -> AsyncMock:
    pt = AsyncMock(spec=PaperTradingEngine)
    pt.place_order = AsyncMock()
    pt.account = MagicMock(spec=PaperAccount)
    pt.account.balances = {}
    return pt


@pytest.fixture
def mock_market_data() -> AsyncMock:
    md = AsyncMock(spec=MarketDataService)
    md.get_market_snapshot = AsyncMock()
    return md


@pytest.fixture
def forward_engine(
    mock_strategy_engine: AsyncMock,
    mock_indicator_engine: AsyncMock,
    mock_risk_engine: AsyncMock,
    mock_paper_trading: AsyncMock,
    mock_market_data: AsyncMock,
) -> ForwardTestingEngine:
    return ForwardTestingEngine(
        strategy_engine=mock_strategy_engine,
        indicator_engine=mock_indicator_engine,
        risk_engine=mock_risk_engine,
        paper_trading=mock_paper_trading,
        market_data=mock_market_data,
    )


@pytest.fixture
def valid_config() -> ForwardTestConfig:
    return ForwardTestConfig(
        strategy_name="ma_cross",
        strategy_params={"fast": 10, "slow": 30},
        exchange="toobit",
        symbols=("BTC/USDT",),
        timeframes=("1h",),
        duration_hours=1,
        initial_capital=Decimal("100000"),
        max_trades=10,
    )


# ── Session Management ─────────────────────────────────────────


class TestStartSession:
    async def test_creates_session(self, forward_engine: ForwardTestingEngine, valid_config: ForwardTestConfig) -> None:
        session = await forward_engine.start_session(valid_config)
        assert isinstance(session, ForwardSession)
        assert session.config is valid_config
        assert session.status == "created"
        assert session.session_id is not None

    async def test_invalid_config_raises(self, forward_engine: ForwardTestingEngine) -> None:
        bad_config = ForwardTestConfig(
            strategy_name="",
            strategy_params={},
            exchange="",
            symbols=(),
            timeframes=(),
        )
        with pytest.raises(ValueError, match="Invalid forward test config"):
            await forward_engine.start_session(bad_config)

    async def test_session_stored(self, forward_engine: ForwardTestingEngine, valid_config: ForwardTestConfig) -> None:
        session = await forward_engine.start_session(valid_config)
        retrieved = forward_engine.get_session(session.session_id)
        assert retrieved is session


class TestGetSession:
    async def test_returns_none_for_missing(self, forward_engine: ForwardTestingEngine) -> None:
        assert forward_engine.get_session("nonexistent") is None

    async def test_returns_session(self, forward_engine: ForwardTestingEngine, valid_config: ForwardTestConfig) -> None:
        session = await forward_engine.start_session(valid_config)
        assert forward_engine.get_session(session.session_id) is session


class TestStopSession:
    async def test_stop_nonexistent_no_error(self, forward_engine: ForwardTestingEngine) -> None:
        await forward_engine.stop_session("ghost")  # should not raise

    async def test_stop_running_session(self, forward_engine: ForwardTestingEngine, valid_config: ForwardTestConfig) -> None:
        session = await forward_engine.start_session(valid_config)
        # Mark as running
        forward_engine._sessions[session.session_id] = ForwardSession(
            session_id=session.session_id, config=session.config,
            status="running", created_at=session.created_at,
            started_at=datetime.now(timezone.utc),
        )
        await forward_engine.stop_session(session.session_id)
        stopped = forward_engine.get_session(session.session_id)
        assert stopped is not None
        assert stopped.status == "cancelled"


# ── Run Forward Test ───────────────────────────────────────────


class TestRunForwardTest:
    async def test_invalid_config_raises(self, forward_engine: ForwardTestingEngine) -> None:
        bad = ForwardTestConfig(
            strategy_name="", strategy_params={}, exchange="",
            symbols=(), timeframes=(),
        )
        with pytest.raises(ValueError, match="Invalid config"):
            await forward_engine.run_forward_test(bad)

    async def test_no_signals_generated(
        self, forward_engine: ForwardTestingEngine, valid_config: ForwardTestConfig,
        mock_strategy_engine: AsyncMock, mock_paper_trading: AsyncMock,
        mock_market_data: AsyncMock,
    ) -> None:
        """All signals are HOLD → no trades compared."""
        mock_strategy_engine.evaluate.return_value = Signal(
            strategy="ma_cross", strategy_version="1.0",
            exchange="toobit", symbol="BTC/USDT", timeframe="1h",
            decision=TradingDecision.HOLD,
        )
        mock_paper_trading.account.balances = {"toobit": Decimal("100000")}

        # Market snapshot returns tick data quickly then ends
        snapshot = _make_snapshot()
        mock_market_data.get_market_snapshot.return_value = snapshot

        with patch.object(forward_engine, "_market_tick_stream") as mock_stream:
            # Yield one tick then stop
            async def gen():
                yield _TickData(
                    exchange="toobit", symbol="BTC/USDT", timeframe="1h",
                    ohlcv=(), ticker=None, orderbook=None,
                )
            mock_stream.return_value = gen()

            result = await forward_engine.run_forward_test(valid_config)

        assert isinstance(result, ForwardTestResult)
        assert result.total_signals >= 1
        assert result.executed_signals == 0
        assert len(result.trades) == 0

    async def test_signal_executed(
        self, forward_engine: ForwardTestingEngine, valid_config: ForwardTestConfig,
        mock_strategy_engine: AsyncMock, mock_indicator_engine: AsyncMock,
        mock_risk_engine: AsyncMock, mock_paper_trading: AsyncMock,
        mock_market_data: AsyncMock,
    ) -> None:
        """Signal generates trade → comparison recorded."""
        # Strategy produces a LONG signal
        signal = Signal(
            strategy="ma_cross", strategy_version="1.0",
            exchange="toobit", symbol="BTC/USDT", timeframe="1h",
            decision=TradingDecision.ENTRY_LONG,
            price=Decimal("50000"), quantity=Decimal("0.1"),
            timestamp=datetime.now(timezone.utc),
        )
        mock_strategy_engine.evaluate.return_value = signal

        # Risk validates
        mock_risk_engine.validate_signal.return_value = (
            MagicMock(value="APPROVED"),
            signal,
            "ok",
        )

        # Paper trading fills
        exec_report = PaperExecutionReport(
            order_id="ord-1", symbol="BTC/USDT", exchange="toobit",
            side=OrderSide.BUY, order_type=OrderType.MARKET,
            status=OrderStatus.FILLED, filled_quantity=Decimal("0.1"),
            remaining_quantity=Decimal("0"), last_filled_price=Decimal("50010"),
            execution_time=datetime.now(timezone.utc),
        )
        mock_paper_trading.place_order.return_value = exec_report
        mock_paper_trading.account.balances = {"toobit": Decimal("100000")}

        mock_market_data.get_market_snapshot.return_value = _make_snapshot()

        with patch.object(forward_engine, "_market_tick_stream") as mock_stream:
            async def gen():
                yield _TickData(
                    exchange="toobit", symbol="BTC/USDT", timeframe="1h",
                    ohlcv=(), ticker=None, orderbook=None,
                )
            mock_stream.return_value = gen()

            result = await forward_engine.run_forward_test(valid_config)

        assert isinstance(result, ForwardTestResult)
        assert result.total_signals >= 1
        assert result.executed_signals == 1
        assert len(result.trades) == 1
        assert result.trades[0].symbol == "BTC/USDT"
        assert result.trades[0].slippage == Decimal("10")

    async def test_max_trades_enforced(
        self, forward_engine: ForwardTestingEngine, valid_config: ForwardTestConfig,
        mock_strategy_engine: AsyncMock, mock_risk_engine: AsyncMock,
        mock_paper_trading: AsyncMock, mock_market_data: AsyncMock,
    ) -> None:
        """Max trades limit stops execution."""
        valid_config = ForwardTestConfig(
            strategy_name="ma_cross", strategy_params={},
            exchange="toobit", symbols=("BTC/USDT",),
            timeframes=("1h",), duration_hours=1,
            initial_capital=Decimal("100000"), max_trades=3,
        )

        signal = Signal(
            strategy="ma_cross", strategy_version="1.0",
            exchange="toobit", symbol="BTC/USDT", timeframe="1h",
            decision=TradingDecision.ENTRY_LONG,
            price=Decimal("50000"), quantity=Decimal("0.1"),
            timestamp=datetime.now(timezone.utc),
        )
        mock_strategy_engine.evaluate.return_value = signal
        mock_risk_engine.validate_signal.return_value = (
            MagicMock(value="APPROVED"), signal, "ok",
        )
        exec_report = PaperExecutionReport(
            order_id="ord-1", symbol="BTC/USDT", exchange="toobit",
            side=OrderSide.BUY, order_type=OrderType.MARKET,
            status=OrderStatus.FILLED, filled_quantity=Decimal("0.1"),
            remaining_quantity=Decimal("0"), last_filled_price=Decimal("50000"),
            execution_time=datetime.now(timezone.utc),
        )
        mock_paper_trading.place_order.return_value = exec_report
        mock_paper_trading.account.balances = {"toobit": Decimal("100000")}
        mock_market_data.get_market_snapshot.return_value = _make_snapshot()

        with patch.object(forward_engine, "_market_tick_stream") as mock_stream:
            # Yield more ticks than max_trades
            async def gen():
                for _ in range(10):
                    yield _TickData(
                        exchange="toobit", symbol="BTC/USDT", timeframe="1h",
                        ohlcv=(), ticker=None, orderbook=None,
                    )
            mock_stream.return_value = gen()

            result = await forward_engine.run_forward_test(valid_config)
            assert len(result.trades) == 3

    async def test_risk_rejected_signal(
        self, forward_engine: ForwardTestingEngine, valid_config: ForwardTestConfig,
        mock_strategy_engine: AsyncMock, mock_risk_engine: AsyncMock,
        mock_paper_trading: AsyncMock, mock_market_data: AsyncMock,
    ) -> None:
        """Risk rejection → signal not executed."""
        signal = Signal(
            strategy="ma_cross", strategy_version="1.0",
            exchange="toobit", symbol="BTC/USDT", timeframe="1h",
            decision=TradingDecision.ENTRY_LONG,
            price=Decimal("50000"), quantity=Decimal("10"),
        )
        mock_strategy_engine.evaluate.return_value = signal
        # Risk rejects
        mock_risk_engine.validate_signal.return_value = (
            MagicMock(value="REJECTED"), None, "risk limit exceeded",
        )
        mock_paper_trading.account.balances = {"toobit": Decimal("100000")}
        mock_market_data.get_market_snapshot.return_value = _make_snapshot()

        with patch.object(forward_engine, "_market_tick_stream") as mock_stream:
            async def gen():
                yield _TickData(
                    exchange="toobit", symbol="BTC/USDT", timeframe="1h",
                    ohlcv=(), ticker=None, orderbook=None,
                )
            mock_stream.return_value = gen()

            result = await forward_engine.run_forward_test(valid_config)
            assert result.executed_signals == 0
            assert len(result.trades) == 0

    async def test_market_data_error_continues(
        self, forward_engine: ForwardTestingEngine, valid_config: ForwardTestConfig,
        mock_strategy_engine: AsyncMock, mock_market_data: AsyncMock,
    ) -> None:
        """Market data error yields None tick → skips."""
        mock_strategy_engine.evaluate.return_value = Signal(
            strategy="ma_cross", strategy_version="1.0",
            exchange="toobit", symbol="BTC/USDT", timeframe="1h",
            decision=TradingDecision.HOLD,
        )
        mock_market_data.get_market_snapshot.side_effect = Exception("market down")

        with patch.object(forward_engine, "_market_tick_stream") as mock_stream:
            async def gen():
                yield None  # tick_data is None
            mock_stream.return_value = gen()

            # Should not raise
            result = await forward_engine.run_forward_test(valid_config)
            assert result.total_signals == 0


# ── compare_expected_vs_executed ───────────────────────────────


class TestCompareExpectedVsExecuted:
    @pytest.mark.asyncio
    async def test_long_signal(
        self, forward_engine: ForwardTestingEngine,
    ) -> None:
        signal = Signal(
            strategy="t", strategy_version="1.0",
            exchange="e", symbol="BTC/USDT", timeframe="1h",
            decision=TradingDecision.ENTRY_LONG,
            price=Decimal("50000"), quantity=Decimal("0.1"),
            timestamp=datetime.now(timezone.utc),
        )
        report = PaperExecutionReport(
            order_id="o1", symbol="BTC/USDT", exchange="e",
            side=OrderSide.BUY, order_type=OrderType.MARKET,
            status=OrderStatus.FILLED, filled_quantity=Decimal("0.1"),
            remaining_quantity=Decimal("0"),
            last_filled_price=Decimal("50010"),
            execution_time=signal.timestamp + timedelta(milliseconds=50),
        )
        comp = await forward_engine.compare_expected_vs_executed(signal, report)
        assert isinstance(comp, ForwardTradeComparison)
        assert comp.slippage == Decimal("10")
        assert comp.latency_ms == 50

    @pytest.mark.asyncio
    async def test_negative_latency_clamped(
        self, forward_engine: ForwardTestingEngine,
    ) -> None:
        """If execution time < signal timestamp, clamp latency to 0."""
        now = datetime.now(timezone.utc)
        signal = Signal(
            strategy="t", strategy_version="1.0",
            exchange="e", symbol="BTC/USDT", timeframe="1h",
            decision=TradingDecision.ENTRY_LONG,
            price=Decimal("50000"), quantity=Decimal("0.1"),
            timestamp=now,
        )
        report = PaperExecutionReport(
            order_id="o1", symbol="BTC/USDT", exchange="e",
            side=OrderSide.BUY, order_type=OrderType.MARKET,
            status=OrderStatus.FILLED, filled_quantity=Decimal("0.1"),
            remaining_quantity=Decimal("0"),
            last_filled_price=Decimal("50000"),
            execution_time=now - timedelta(seconds=1),
        )
        comp = await forward_engine.compare_expected_vs_executed(signal, report)
        assert comp.latency_ms == 0

    @pytest.mark.asyncio
    async def test_pnl_estimates(
        self, forward_engine: ForwardTestingEngine,
    ) -> None:
        signal = Signal(
            strategy="t", strategy_version="1.0",
            exchange="e", symbol="BTC/USDT", timeframe="1h",
            decision=TradingDecision.ENTRY_LONG,
            price=Decimal("100"), quantity=Decimal("2"),
        )
        report = PaperExecutionReport(
            order_id="o1", symbol="BTC/USDT", exchange="e",
            side=OrderSide.BUY, order_type=OrderType.MARKET,
            status=OrderStatus.FILLED, filled_quantity=Decimal("2"),
            remaining_quantity=Decimal("0"),
            last_filled_price=Decimal("110"),
        )
        comp = await forward_engine.compare_expected_vs_executed(signal, report)
        assert comp.expected_pnl == Decimal("200")
        assert comp.executed_pnl == Decimal("220")


# ── _estimate_pnl ──────────────────────────────────────────────


class TestEstimatePnl:
    def test_long(self, forward_engine: ForwardTestingEngine) -> None:
        assert forward_engine._estimate_pnl("ENTRY_LONG", Decimal("100"), Decimal("2")) == Decimal("200")

    def test_short(self, forward_engine: ForwardTestingEngine) -> None:
        assert forward_engine._estimate_pnl("ENTRY_SHORT", Decimal("100"), Decimal("2")) == Decimal("-200")

    def test_exit_long(self, forward_engine: ForwardTestingEngine) -> None:
        assert forward_engine._estimate_pnl("EXIT_LONG", Decimal("100"), Decimal("2")) == Decimal("200")

    def test_exit_short(self, forward_engine: ForwardTestingEngine) -> None:
        assert forward_engine._estimate_pnl("EXIT_SHORT", Decimal("100"), Decimal("2")) == Decimal("-200")

    def test_unknown_side(self, forward_engine: ForwardTestingEngine) -> None:
        assert forward_engine._estimate_pnl("HOLD", Decimal("100"), Decimal("2")) == Decimal("0")


# ── Helpers ────────────────────────────────────────────────────


def _make_snapshot() -> MagicMock:
    snap = MagicMock(spec=MarketSnapshot)
    snap.ohlcv = ()
    snap.ticker = None
    snap.orderbook = None
    return snap
