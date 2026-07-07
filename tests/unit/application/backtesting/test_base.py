"""Tests for BacktestConfig, BacktestTrade, PerformanceReport, BacktestResult.

Verifies frozen dataclass invariants, field types, defaults, and to_dict.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

import pytest

from crypto_trader.application.backtesting.base import (
    BacktestConfig,
    BacktestResult,
    BacktestTrade,
    PerformanceReport,
)


# ── Fixtures ────────────────────────────────────────────────────────


@pytest.fixture
def sample_start() -> datetime:
    return datetime(2025, 1, 1, tzinfo=timezone.utc)


@pytest.fixture
def sample_end() -> datetime:
    return datetime(2025, 3, 1, tzinfo=timezone.utc)


@pytest.fixture
def sample_config(sample_start: datetime, sample_end: datetime) -> BacktestConfig:
    return BacktestConfig(start_date=sample_start, end_date=sample_end)


@pytest.fixture
def sample_trade(sample_start: datetime) -> BacktestTrade:
    return BacktestTrade(
        entry_time=sample_start,
        exit_time=sample_start,
        symbol="BTC/USDT",
        side="LONG",
        entry_price=Decimal("50000"),
        exit_price=Decimal("51000"),
        quantity=Decimal("1"),
        gross_pnl=Decimal("1000"),
        net_pnl=Decimal("900"),
        commission=Decimal("50"),
        slippage=Decimal("50"),
        duration="1h",
    )


@pytest.fixture
def sample_report(sample_start: datetime, sample_end: datetime) -> PerformanceReport:
    return PerformanceReport(
        total_return=Decimal("5000.00"),
        total_return_pct=Decimal("5.00"),
        annualized_return=Decimal("20.00"),
        max_drawdown=Decimal("1000.00"),
        max_drawdown_pct=Decimal("1.00"),
        sharpe_ratio=Decimal("1.50"),
        sortino_ratio=Decimal("2.00"),
        win_rate=Decimal("60.00"),
        profit_factor=Decimal("2.50"),
        total_trades=100,
        winning_trades=60,
        losing_trades=40,
        avg_win=Decimal("150.00"),
        avg_loss=Decimal("-75.00"),
        largest_win=Decimal("500.00"),
        largest_loss=Decimal("-300.00"),
        avg_holding_bars=Decimal("12.00"),
        commission_total=Decimal("200.00"),
        slippage_total=Decimal("100.00"),
        start_date=sample_start,
        end_date=sample_end,
        initial_capital=Decimal("100000"),
        final_equity=Decimal("105000.00"),
    )


# ── BacktestConfig tests ────────────────────────────────────────────


class TestBacktestConfig:
    def test_frozen(self, sample_config: BacktestConfig) -> None:
        with pytest.raises(AttributeError):
            sample_config.start_date = datetime.now(timezone.utc)  # type: ignore[misc]

    def test_defaults(self, sample_start: datetime, sample_end: datetime) -> None:
        c = BacktestConfig(start_date=sample_start, end_date=sample_end)
        assert c.initial_capital == Decimal("100000")
        assert c.commission_pct == Decimal("0.001")
        assert c.slippage_pct == Decimal("0.001")
        assert c.latency_ms == 100
        assert c.partial_fill_probability == Decimal("0.0")
        assert c.symbols == ()
        assert c.timeframes == ()
        assert c.exchange == "paper"

    def test_required_fields(self, sample_start: datetime, sample_end: datetime) -> None:
        c = BacktestConfig(start_date=sample_start, end_date=sample_end)
        assert c.start_date == sample_start
        assert c.end_date == sample_end

    def test_custom_values(self, sample_start: datetime, sample_end: datetime) -> None:
        c = BacktestConfig(
            start_date=sample_start,
            end_date=sample_end,
            initial_capital=Decimal("50000"),
            commission_pct=Decimal("0.0005"),
            slippage_pct=Decimal("0.0002"),
            latency_ms=50,
            partial_fill_probability=Decimal("0.1"),
            symbols=("BTC/USDT", "ETH/USDT"),
            timeframes=("1h", "4h"),
            exchange="binance",
        )
        assert c.initial_capital == Decimal("50000")
        assert c.commission_pct == Decimal("0.0005")
        assert c.slippage_pct == Decimal("0.0002")
        assert c.latency_ms == 50
        assert c.partial_fill_probability == Decimal("0.1")
        assert c.symbols == ("BTC/USDT", "ETH/USDT")
        assert c.timeframes == ("1h", "4h")
        assert c.exchange == "binance"

    def test_decimal_types(self, sample_start: datetime, sample_end: datetime) -> None:
        c = BacktestConfig(start_date=sample_start, end_date=sample_end)
        assert isinstance(c.initial_capital, Decimal)
        assert isinstance(c.commission_pct, Decimal)
        assert isinstance(c.slippage_pct, Decimal)
        assert isinstance(c.partial_fill_probability, Decimal)
        assert isinstance(c.latency_ms, int)


# ── BacktestTrade tests ─────────────────────────────────────────────


class TestBacktestTrade:
    def test_frozen(self, sample_trade: BacktestTrade) -> None:
        with pytest.raises(AttributeError):
            sample_trade.symbol = "ETH/USDT"  # type: ignore[misc]

    def test_fields(self, sample_trade: BacktestTrade) -> None:
        assert sample_trade.side == "LONG"
        assert sample_trade.entry_price == Decimal("50000")
        assert sample_trade.exit_price == Decimal("51000")
        assert sample_trade.quantity == Decimal("1")
        assert sample_trade.gross_pnl == Decimal("1000")
        assert sample_trade.net_pnl == Decimal("900")

    def test_default_exit_reason(self, sample_start: datetime) -> None:
        t = BacktestTrade(
            entry_time=sample_start,
            exit_time=sample_start,
            symbol="BTC/USDT",
            side="SHORT",
            entry_price=Decimal("50000"),
            exit_price=Decimal("49000"),
            quantity=Decimal("0.5"),
            gross_pnl=Decimal("500"),
            net_pnl=Decimal("450"),
            commission=Decimal("25"),
            slippage=Decimal("25"),
            duration="2h",
        )
        assert t.exit_reason == "signal"

    def test_custom_exit_reason(self, sample_start: datetime) -> None:
        t = BacktestTrade(
            entry_time=sample_start,
            exit_time=sample_start,
            symbol="BTC/USDT",
            side="LONG",
            entry_price=Decimal("50000"),
            exit_price=Decimal("51000"),
            quantity=Decimal("1"),
            gross_pnl=Decimal("1000"),
            net_pnl=Decimal("900"),
            commission=Decimal("50"),
            slippage=Decimal("50"),
            duration="1h",
            exit_reason="stop_loss",
        )
        assert t.exit_reason == "stop_loss"

    def test_decimal_types(self, sample_trade: BacktestTrade) -> None:
        assert isinstance(sample_trade.entry_price, Decimal)
        assert isinstance(sample_trade.exit_price, Decimal)
        assert isinstance(sample_trade.quantity, Decimal)
        assert isinstance(sample_trade.gross_pnl, Decimal)
        assert isinstance(sample_trade.net_pnl, Decimal)
        assert isinstance(sample_trade.commission, Decimal)
        assert isinstance(sample_trade.slippage, Decimal)
        assert isinstance(sample_trade.duration, str)


# ── PerformanceReport tests ─────────────────────────────────────────


class TestPerformanceReport:
    def test_frozen(self, sample_report: PerformanceReport) -> None:
        with pytest.raises(AttributeError):
            sample_report.total_return = Decimal("0")  # type: ignore[misc]

    def test_fields(self, sample_report: PerformanceReport) -> None:
        assert sample_report.total_return == Decimal("5000.00")
        assert sample_report.total_return_pct == Decimal("5.00")
        assert sample_report.total_trades == 100
        assert sample_report.winning_trades == 60
        assert sample_report.losing_trades == 40
        assert sample_report.sharpe_ratio == Decimal("1.50")
        assert sample_report.sortino_ratio == Decimal("2.00")
        assert sample_report.final_equity == Decimal("105000.00")

    def test_decimal_types(self, sample_report: PerformanceReport) -> None:
        for field_name in (
            "total_return",
            "total_return_pct",
            "annualized_return",
            "max_drawdown",
            "max_drawdown_pct",
            "sharpe_ratio",
            "sortino_ratio",
            "win_rate",
            "profit_factor",
            "avg_win",
            "avg_loss",
            "largest_win",
            "largest_loss",
            "avg_holding_bars",
            "commission_total",
            "slippage_total",
            "initial_capital",
            "final_equity",
        ):
            assert isinstance(getattr(sample_report, field_name), Decimal), (
                f"{field_name} is not Decimal"
            )

    def test_int_types(self, sample_report: PerformanceReport) -> None:
        assert isinstance(sample_report.total_trades, int)
        assert isinstance(sample_report.winning_trades, int)
        assert isinstance(sample_report.losing_trades, int)

    def test_datetime_types(self, sample_report: PerformanceReport) -> None:
        assert isinstance(sample_report.start_date, datetime)
        assert isinstance(sample_report.end_date, datetime)


# ── BacktestResult tests ────────────────────────────────────────────


class TestBacktestResult:
    def test_frozen(self, sample_config: BacktestConfig, sample_report: PerformanceReport) -> None:
        r = BacktestResult(
            config=sample_config,
            trades=(),
            equity_curve=(),
            equity_timestamps=(),
            performance=sample_report,
            strategy_name="test",
            strategy_params={},
        )
        with pytest.raises(AttributeError):
            r.strategy_name = "other"  # type: ignore[misc]

    def test_fields(self, sample_config: BacktestConfig, sample_report: PerformanceReport) -> None:
        ts = datetime(2025, 1, 15, tzinfo=timezone.utc)
        r = BacktestResult(
            config=sample_config,
            trades=(),
            equity_curve=(Decimal("100000"), Decimal("101000")),
            equity_timestamps=(ts, ts),
            performance=sample_report,
            strategy_name="sma_crossover",
            strategy_params={"fast": 10, "slow": 30},
        )
        assert r.config == sample_config
        assert r.trades == ()
        assert r.equity_curve == (Decimal("100000"), Decimal("101000"))
        assert r.equity_timestamps == (ts, ts)
        assert r.performance == sample_report
        assert r.strategy_name == "sma_crossover"
        assert r.strategy_params == {"fast": 10, "slow": 30}

    def test_default_total_bars(self, sample_config: BacktestConfig, sample_report: PerformanceReport) -> None:
        r = BacktestResult(
            config=sample_config,
            trades=(),
            equity_curve=(),
            equity_timestamps=(),
            performance=sample_report,
            strategy_name="test",
            strategy_params={},
        )
        assert r.total_bars == 0

    def test_custom_total_bars(self, sample_config: BacktestConfig, sample_report: PerformanceReport) -> None:
        r = BacktestResult(
            config=sample_config,
            trades=(),
            equity_curve=(),
            equity_timestamps=(),
            performance=sample_report,
            strategy_name="test",
            strategy_params={},
            total_bars=500,
        )
        assert r.total_bars == 500

    def test_trades_tuple_of_trades(
        self, sample_config: BacktestConfig, sample_trade: BacktestTrade, sample_report: PerformanceReport
    ) -> None:
        r = BacktestResult(
            config=sample_config,
            trades=(sample_trade,),
            equity_curve=(),
            equity_timestamps=(),
            performance=sample_report,
            strategy_name="test",
            strategy_params={},
        )
        assert len(r.trades) == 1
        assert r.trades[0] == sample_trade
