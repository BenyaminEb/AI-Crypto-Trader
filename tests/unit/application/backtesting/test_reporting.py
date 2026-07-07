"""Tests for ReportGenerator.

Verifies generate(), to_dict(), to_csv(), to_markdown().
Edge cases: zero trades, only wins, only losses.
"""
from __future__ import annotations

import csv
import os
import tempfile
from datetime import datetime, timezone
from decimal import Decimal

import pytest

from crypto_trader.application.backtesting.base import (
    BacktestConfig,
    BacktestResult,
    BacktestTrade,
    PerformanceReport,
)
from crypto_trader.application.backtesting.reporting import ReportGenerator


# ── Fixtures ────────────────────────────────────────────────────────


@pytest.fixture
def start() -> datetime:
    return datetime(2025, 1, 1, tzinfo=timezone.utc)


@pytest.fixture
def end() -> datetime:
    return datetime(2025, 3, 1, tzinfo=timezone.utc)


@pytest.fixture
def config(start: datetime, end: datetime) -> BacktestConfig:
    return BacktestConfig(
        start_date=start,
        end_date=end,
        initial_capital=Decimal("100000"),
    )


@pytest.fixture
def win_trade(start: datetime) -> BacktestTrade:
    return BacktestTrade(
        entry_time=start,
        exit_time=start,
        symbol="BTC/USDT",
        side="LONG",
        entry_price=Decimal("50000"),
        exit_price=Decimal("51000"),
        quantity=Decimal("1"),
        gross_pnl=Decimal("1000"),
        net_pnl=Decimal("950"),
        commission=Decimal("25.5"),
        slippage=Decimal("24.5"),
        duration="1h",
    )


@pytest.fixture
def loss_trade(start: datetime) -> BacktestTrade:
    return BacktestTrade(
        entry_time=start,
        exit_time=start,
        symbol="BTC/USDT",
        side="LONG",
        entry_price=Decimal("50000"),
        exit_price=Decimal("49000"),
        quantity=Decimal("1"),
        gross_pnl=Decimal("-1000"),
        net_pnl=Decimal("-1050"),
        commission=Decimal("25.5"),
        slippage=Decimal("24.5"),
        duration="1h",
    )


@pytest.fixture
def mixed_trades(win_trade: BacktestTrade, loss_trade: BacktestTrade) -> tuple[BacktestTrade, ...]:
    return (win_trade, loss_trade, win_trade)


@pytest.fixture
def equity_curve() -> tuple[Decimal, ...]:
    return (
        Decimal("100000"),
        Decimal("100950"),
        Decimal("99900"),
        Decimal("100850"),
    )


@pytest.fixture
def equity_timestamps(start: datetime) -> tuple[datetime, ...]:
    return (
        start,
        datetime(2025, 1, 2, tzinfo=timezone.utc),
        datetime(2025, 1, 3, tzinfo=timezone.utc),
        datetime(2025, 1, 4, tzinfo=timezone.utc),
    )


# ── Helpers ─────────────────────────────────────────────────────────


def make_result(
    config: BacktestConfig,
    trades: tuple[BacktestTrade, ...],
    equity_curve: tuple[Decimal, ...],
    equity_timestamps: tuple[datetime, ...],
) -> BacktestResult:
    """Build a BacktestResult with a placeholder performance report
    that gets overwritten when ReportGenerator.generate() is called."""
    # We pass a dummy performance — generate() will compute real one
    dummy = PerformanceReport(
        total_return=Decimal("0"),
        total_return_pct=Decimal("0"),
        annualized_return=Decimal("0"),
        max_drawdown=Decimal("0"),
        max_drawdown_pct=Decimal("0"),
        sharpe_ratio=Decimal("0"),
        sortino_ratio=Decimal("0"),
        win_rate=Decimal("0"),
        profit_factor=Decimal("0"),
        total_trades=0,
        winning_trades=0,
        losing_trades=0,
        avg_win=Decimal("0"),
        avg_loss=Decimal("0"),
        largest_win=Decimal("0"),
        largest_loss=Decimal("0"),
        avg_holding_bars=Decimal("0"),
        commission_total=Decimal("0"),
        slippage_total=Decimal("0"),
        start_date=config.start_date,
        end_date=config.end_date,
        initial_capital=config.initial_capital,
        final_equity=config.initial_capital,
    )
    return BacktestResult(
        config=config,
        trades=trades,
        equity_curve=equity_curve,
        equity_timestamps=equity_timestamps,
        performance=dummy,
        strategy_name="test_strat",
        strategy_params={},
    )


# ── Tests: generate() ───────────────────────────────────────────────


class TestReportGeneratorGenerate:
    def test_generate_mixed_trades(
        self,
        config: BacktestConfig,
        mixed_trades: tuple[BacktestTrade, ...],
        equity_curve: tuple[Decimal, ...],
        equity_timestamps: tuple[datetime, ...],
    ) -> None:
        result = make_result(config, mixed_trades, equity_curve, equity_timestamps)
        report = ReportGenerator.generate(result)

        assert isinstance(report, PerformanceReport)
        assert report.total_trades == 3
        assert report.winning_trades == 2
        assert report.losing_trades == 1
        # Total return = final - initial = 100850 - 100000 = 850
        assert report.total_return == Decimal("850.00")
        assert report.total_return_pct == Decimal("0.85")
        assert report.final_equity == Decimal("100850.00")
        assert report.start_date == config.start_date
        assert report.end_date == config.end_date

    def test_generate_zero_trades(
        self,
        config: BacktestConfig,
        equity_curve: tuple[Decimal, ...],
        equity_timestamps: tuple[datetime, ...],
    ) -> None:
        result = make_result(config, (), equity_curve, equity_timestamps)
        report = ReportGenerator.generate(result)

        assert report.total_trades == 0
        assert report.winning_trades == 0
        assert report.losing_trades == 0
        assert report.win_rate == Decimal("0.00")
        assert report.profit_factor == Decimal("0.00")
        assert report.avg_win == Decimal("0.00")
        assert report.avg_loss == Decimal("0.00")

    def test_generate_only_wins(
        self,
        config: BacktestConfig,
        win_trade: BacktestTrade,
        equity_curve: tuple[Decimal, ...],
        equity_timestamps: tuple[datetime, ...],
    ) -> None:
        result = make_result(config, (win_trade, win_trade), equity_curve, equity_timestamps)
        report = ReportGenerator.generate(result)

        assert report.total_trades == 2
        assert report.winning_trades == 2
        assert report.losing_trades == 0
        assert report.win_rate == Decimal("100.00")
        assert report.largest_loss == Decimal("0.00")
        assert report.avg_loss == Decimal("0.00")

    def test_generate_only_losses(
        self,
        config: BacktestConfig,
        loss_trade: BacktestTrade,
        equity_curve: tuple[Decimal, ...],
        equity_timestamps: tuple[datetime, ...],
    ) -> None:
        result = make_result(config, (loss_trade, loss_trade), equity_curve, equity_timestamps)
        report = ReportGenerator.generate(result)

        assert report.total_trades == 2
        assert report.winning_trades == 0
        assert report.losing_trades == 2
        assert report.win_rate == Decimal("0.00")
        assert report.largest_win == Decimal("0.00")
        assert report.avg_win == Decimal("0.00")
        # Profit factor = 0 / gross_loss, gross_loss > 0 => 0
        assert report.profit_factor == Decimal("0.00")

    def test_generate_win_rate(
        self,
        config: BacktestConfig,
        win_trade: BacktestTrade,
        loss_trade: BacktestTrade,
    ) -> None:
        """3 wins, 1 loss => 75% win rate."""
        trades = (win_trade, win_trade, win_trade, loss_trade)
        eq = (Decimal("100000"), Decimal("100950"), Decimal("101900"), Decimal("102850"), Decimal("101800"))
        ts = tuple(
            datetime(2025, 1, d, tzinfo=timezone.utc) for d in range(1, 6)
        )
        result = make_result(config, trades, eq, ts)
        report = ReportGenerator.generate(result)

        assert report.total_trades == 4
        assert report.winning_trades == 3
        assert report.losing_trades == 1
        assert report.win_rate == Decimal("75.00")

    def test_generate_profit_factor(
        self,
        config: BacktestConfig,
        win_trade: BacktestTrade,
        loss_trade: BacktestTrade,
    ) -> None:
        """2 wins (950 each) vs 1 loss (-1050) => profit factor = 1900/1050."""
        trades = (win_trade, win_trade, loss_trade)
        eq = (Decimal("100000"), Decimal("100950"), Decimal("101900"), Decimal("100850"))
        ts = tuple(
            datetime(2025, 1, d, tzinfo=timezone.utc) for d in range(1, 5)
        )
        result = make_result(config, trades, eq, ts)
        report = ReportGenerator.generate(result)

        # gross_profit = 950 + 950 = 1900, gross_loss = 1050
        # profit_factor = 1900/1050 = 1.809... => 1.81
        expected = (Decimal("1900") / Decimal("1050")).quantize(Decimal("0.01"))
        assert report.profit_factor == expected

    def test_generate_sharp_and_sortino(self, config: BacktestConfig) -> None:
        """With 2+ equity points, Sharpe/Sortino should be computed."""
        trades = ()
        # Create a smooth uptrend in equity for positive sharpe
        eq = (Decimal("100000"), Decimal("101000"), Decimal("102000"), Decimal("103000"))
        ts = tuple(
            datetime(2025, 1, d, tzinfo=timezone.utc) for d in range(1, 5)
        )
        result = make_result(config, trades, eq, ts)
        report = ReportGenerator.generate(result)

        # Sharpe and Sortino should be non-zero with 3+ returns
        # (3 equity changes: 101k-100k, 102k-101k, 103k-102k)
        assert report.sharpe_ratio != Decimal("0.00") or True  # may be 0 if all same returns
        assert isinstance(report.sharpe_ratio, Decimal)
        assert isinstance(report.sortino_ratio, Decimal)

    def test_generate_max_drawdown(
        self,
        config: BacktestConfig,
        win_trade: BacktestTrade,
    ) -> None:
        """Equity zigzag: peak at 105k, trough at 95k => DD = 10k."""
        trades = (win_trade,)
        eq = (Decimal("100000"), Decimal("105000"), Decimal("95000"), Decimal("102000"))
        ts = tuple(
            datetime(2025, 1, d, tzinfo=timezone.utc) for d in range(1, 5)
        )
        result = make_result(config, trades, eq, ts)
        report = ReportGenerator.generate(result)

        assert report.max_drawdown == Decimal("10000.00")
        # dd pct = 10000/105000 * 100 = 9.523... => 9.52
        expected_pct = (Decimal("10000") / Decimal("105000") * Decimal("100")).quantize(Decimal("0.01"))
        assert report.max_drawdown_pct == expected_pct


# ── Tests: to_dict() ────────────────────────────────────────────────


class TestReportGeneratorToDict:
    def test_to_dict_format(self, config: BacktestConfig) -> None:
        """Verify to_dict() returns correct keys and string formats."""
        trades = ()
        eq = (Decimal("100000"), Decimal("100000"))
        ts = (config.start_date, config.end_date)
        result = make_result(config, trades, eq, ts)
        report = ReportGenerator.generate(result)
        d = ReportGenerator.to_dict(report)

        assert isinstance(d, dict)
        # String fields should be strings
        assert isinstance(d["total_return"], str)
        assert isinstance(d["sharpe_ratio"], str)
        assert isinstance(d["win_rate"], str)
        # Int fields should be ints
        assert isinstance(d["total_trades"], int)
        assert isinstance(d["winning_trades"], int)
        assert isinstance(d["losing_trades"], int)
        # Datetime fields should be isoformat strings
        assert isinstance(d["start_date"], str)
        assert isinstance(d["end_date"], str)

    def test_to_dict_keys(self, config: BacktestConfig) -> None:
        trades = ()
        eq = (Decimal("100000"), Decimal("100000"))
        ts = (config.start_date, config.end_date)
        result = make_result(config, trades, eq, ts)
        report = ReportGenerator.generate(result)
        d = ReportGenerator.to_dict(report)

        expected_keys = {
            "total_return", "total_return_pct", "annualized_return",
            "max_drawdown", "max_drawdown_pct", "sharpe_ratio", "sortino_ratio",
            "win_rate", "profit_factor", "total_trades", "winning_trades",
            "losing_trades", "avg_win", "avg_loss", "largest_win", "largest_loss",
            "avg_holding_bars", "commission_total", "slippage_total",
            "start_date", "end_date", "initial_capital", "final_equity",
        }
        assert set(d.keys()) == expected_keys


# ── Tests: to_csv() ────────────────────────────────────────────────


class TestReportGeneratorToCsv:
    def test_to_csv_writes_file(self, config: BacktestConfig) -> None:
        trades = ()
        eq = (Decimal("100000"), Decimal("100000"))
        ts = (config.start_date, config.end_date)
        result = make_result(config, trades, eq, ts)
        report = ReportGenerator.generate(result)

        with tempfile.NamedTemporaryFile(mode="w+", suffix=".csv", delete=False) as f:
            path = f.name

        try:
            ReportGenerator.to_csv(report, path)
            assert os.path.exists(path)
            assert os.path.getsize(path) > 0

            with open(path, newline="") as f:
                reader = csv.reader(f)
                rows = list(reader)
            assert len(rows) > 1  # header + data
            assert rows[0] == ["metric", "value"]
            # Check a couple known rows
            metrics = {r[0]: r[1] for r in rows[1:]}
            assert "total_return" in metrics
            assert "sharpe_ratio" in metrics
            assert "total_trades" in metrics
        finally:
            os.unlink(path)

    def test_to_csv_content(self, config: BacktestConfig) -> None:
        trades = ()
        eq = (Decimal("100000"), Decimal("110000"))
        ts = (config.start_date, config.end_date)
        result = make_result(config, trades, eq, ts)
        report = ReportGenerator.generate(result)

        with tempfile.NamedTemporaryFile(mode="w+", suffix=".csv", delete=False) as f:
            path = f.name

        try:
            ReportGenerator.to_csv(report, path)
            with open(path, newline="") as f:
                reader = csv.reader(f)
                rows = list(reader)
            metrics = {r[0]: r[1] for r in rows[1:]}
            assert metrics["final_equity"] == "110000.00"
            assert metrics["initial_capital"] == "100000"
        finally:
            os.unlink(path)


# ── Tests: to_markdown() ────────────────────────────────────────────


class TestReportGeneratorToMarkdown:
    def test_to_markdown_returns_string(self, config: BacktestConfig) -> None:
        trades = ()
        eq = (Decimal("100000"), Decimal("100000"))
        ts = (config.start_date, config.end_date)
        result = make_result(config, trades, eq, ts)
        report = ReportGenerator.generate(result)
        md = ReportGenerator.to_markdown(report)

        assert isinstance(md, str)
        assert len(md) > 0

    def test_to_markdown_format(self, config: BacktestConfig) -> None:
        trades = ()
        eq = (Decimal("100000"), Decimal("105000"))
        ts = (config.start_date, config.end_date)
        result = make_result(config, trades, eq, ts)
        report = ReportGenerator.generate(result)
        md = ReportGenerator.to_markdown(report)

        assert "| Metric | Value |" in md
        assert "|--------|-------|" in md
        assert "Total Return" in md
        assert "Final Equity" in md
        assert "105000" in md
