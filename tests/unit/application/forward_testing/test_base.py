"""Tests for forward-testing DTOs — ForwardTestConfig, ForwardTradeComparison, ForwardTestResult, ForwardSession."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from crypto_trader.application.forward_testing.base import (
    ForwardSession,
    ForwardTestConfig,
    ForwardTestResult,
    ForwardTradeComparison,
)


class TestForwardTestConfig:
    """Frozen dataclass with defaults."""

    def test_frozen(self) -> None:
        cfg = ForwardTestConfig(
            strategy_name="ma_cross",
            strategy_params={"fast": 10},
            exchange="toobit",
            symbols=("BTC/USDT",),
            timeframes=("1h",),
        )
        assert cfg.duration_hours == 24
        assert cfg.initial_capital == Decimal("100000")
        assert cfg.max_trades == 100
        with pytest.raises(AttributeError):
            cfg.strategy_name = "other"  # type: ignore[misc]

    def test_fields(self) -> None:
        cfg = ForwardTestConfig(
            strategy_name="rsi_reversal",
            strategy_params={"period": 14},
            exchange="binance",
            symbols=("ETH/USDT", "BTC/USDT"),
            timeframes=("15m", "1h"),
            duration_hours=48,
            initial_capital=Decimal("50000"),
            max_trades=50,
        )
        assert cfg.strategy_name == "rsi_reversal"
        assert cfg.exchange == "binance"
        assert cfg.symbols == ("ETH/USDT", "BTC/USDT")
        assert cfg.timeframes == ("15m", "1h")
        assert cfg.duration_hours == 48
        assert cfg.initial_capital == Decimal("50000")
        assert cfg.max_trades == 50

    def test_single_symbol(self) -> None:
        cfg = ForwardTestConfig(
            strategy_name="test",
            strategy_params={},
            exchange="test",
            symbols=("BTC/USDT",),
            timeframes=("1h",),
        )
        assert len(cfg.symbols) == 1


class TestForwardTradeComparison:
    """Frozen dataclass with timestamp default."""

    def test_frozen(self) -> None:
        now = datetime.now(timezone.utc)
        comp = ForwardTradeComparison(
            symbol="BTC/USDT",
            side="ENTRY_LONG",
            expected_price=Decimal("50000"),
            executed_price=Decimal("50010"),
            expected_quantity=Decimal("0.1"),
            executed_quantity=Decimal("0.1"),
            expected_pnl=Decimal("5000"),
            executed_pnl=Decimal("5001"),
            slippage=Decimal("10"),
            latency_ms=50,
            timestamp=now,
        )
        assert comp.symbol == "BTC/USDT"
        assert comp.slippage == Decimal("10")
        assert comp.latency_ms == 50
        assert comp.timestamp == now
        with pytest.raises(AttributeError):
            comp.slippage = Decimal("5")  # type: ignore[misc]

    def test_default_latency_and_timestamp(self) -> None:
        comp = ForwardTradeComparison(
            symbol="ETH/USDT",
            side="ENTRY_SHORT",
            expected_price=Decimal("3000"),
            executed_price=Decimal("2995"),
            expected_quantity=Decimal("1"),
            executed_quantity=Decimal("1"),
            expected_pnl=Decimal("-3000"),
            executed_pnl=Decimal("-2995"),
            slippage=Decimal("5"),
        )
        assert comp.latency_ms == 0
        assert isinstance(comp.timestamp, datetime)


class TestForwardTestResult:
    """Aggregate result dataclass."""

    def test_frozen(self) -> None:
        cfg = MagicMockForwardTestConfig()
        now = datetime.now(timezone.utc)
        result = ForwardTestResult(
            config=cfg,
            trades=(),
            total_expected_pnl=Decimal("5000"),
            total_executed_pnl=Decimal("4900"),
            total_slippage=Decimal("100"),
            avg_slippage_bps=Decimal("20"),
            avg_latency_ms=Decimal("50"),
            win_rate=Decimal("0.6"),
            total_signals=100,
            executed_signals=80,
            signal_match_rate=Decimal("0.8"),
            started_at=now,
            completed_at=now,
        )
        assert result.total_expected_pnl == Decimal("5000")
        assert result.signal_match_rate == Decimal("0.8")
        assert result.status == "completed"
        with pytest.raises(AttributeError):
            result.status = "failed"  # type: ignore[misc]

    def test_with_trades(self) -> None:
        cfg = MagicMockForwardTestConfig()
        comp = ForwardTradeComparison(
            symbol="BTC/USDT", side="LONG",
            expected_price=Decimal("50000"), executed_price=Decimal("50010"),
            expected_quantity=Decimal("0.1"), executed_quantity=Decimal("0.1"),
            expected_pnl=Decimal("5000"), executed_pnl=Decimal("5001"),
            slippage=Decimal("10"),
        )
        result = ForwardTestResult(
            config=cfg, trades=(comp,),
            total_expected_pnl=Decimal("5000"), total_executed_pnl=Decimal("5001"),
            total_slippage=Decimal("10"), avg_slippage_bps=Decimal("2"),
            avg_latency_ms=Decimal("0"), win_rate=Decimal("1.0"),
            total_signals=1, executed_signals=1, signal_match_rate=Decimal("1.0"),
            started_at=datetime.now(timezone.utc), completed_at=datetime.now(timezone.utc),
        )
        assert len(result.trades) == 1
        assert result.trades[0].symbol == "BTC/USDT"

    def test_zero_trades(self) -> None:
        cfg = MagicMockForwardTestConfig()
        now = datetime.now(timezone.utc)
        result = ForwardTestResult(
            config=cfg, trades=(),
            total_expected_pnl=Decimal("0"), total_executed_pnl=Decimal("0"),
            total_slippage=Decimal("0"), avg_slippage_bps=Decimal("0"),
            avg_latency_ms=Decimal("0"), win_rate=Decimal("0"),
            total_signals=0, executed_signals=0, signal_match_rate=Decimal("0"),
            started_at=now, completed_at=now,
        )
        assert result.win_rate == Decimal("0")


class TestForwardSession:
    """Lifecycle record dataclass."""

    def test_frozen(self) -> None:
        cfg = MagicMockForwardTestConfig()
        session = ForwardSession(session_id="sess-1", config=cfg)
        assert session.status == "created"
        assert session.started_at is None
        assert session.completed_at is None
        assert session.result is None
        assert isinstance(session.created_at, datetime)
        with pytest.raises(AttributeError):
            session.status = "running"  # type: ignore[misc]

    def test_full_session(self) -> None:
        cfg = MagicMockForwardTestConfig()
        result = MagicMockForwardTestResult()
        started = datetime.now(timezone.utc)
        completed = datetime.now(timezone.utc)
        session = ForwardSession(
            session_id="sess-2",
            config=cfg,
            status="completed",
            started_at=started,
            completed_at=completed,
            result=result,
        )
        assert session.session_id == "sess-2"
        assert session.status == "completed"
        assert session.result is result


# ── Helpers (avoid circular/import complexity) ─────────────────


def MagicMockForwardTestConfig() -> ForwardTestConfig:
    return ForwardTestConfig(
        strategy_name="test",
        strategy_params={},
        exchange="test",
        symbols=("BTC/USDT",),
        timeframes=("1h",),
    )


def MagicMockForwardTestResult() -> ForwardTestResult:
    cfg = MagicMockForwardTestConfig()
    now = datetime.now(timezone.utc)
    return ForwardTestResult(
        config=cfg, trades=(),
        total_expected_pnl=Decimal("0"), total_executed_pnl=Decimal("0"),
        total_slippage=Decimal("0"), avg_slippage_bps=Decimal("0"),
        avg_latency_ms=Decimal("0"), win_rate=Decimal("0"),
        total_signals=0, executed_signals=0, signal_match_rate=Decimal("0"),
        started_at=now, completed_at=now,
    )
