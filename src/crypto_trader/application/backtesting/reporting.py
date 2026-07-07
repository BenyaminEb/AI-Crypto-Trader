"""ReportGenerator — builds performance reports from backtest results.

Pure computation — no I/O. Produces PerformanceReport DTOs and
serialises them to dict, CSV, or markdown.
"""
from __future__ import annotations

import csv
import math
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from crypto_trader.application.backtesting.base import (
    BacktestConfig,
    BacktestResult,
    BacktestTrade,
    PerformanceReport,
)


class ReportGenerator:
    """Generates performance reports from backtest results.

    All methods are static. Pure calculation, no side effects.
    """

    @staticmethod
    def generate(result: BacktestResult) -> PerformanceReport:
        """Build a PerformanceReport from a completed BacktestResult."""
        return ReportGenerator.generate_from_data(
            trades=result.trades,
            equity_curve=result.equity_curve,
            equity_timestamps=result.equity_timestamps,
            config=result.config,
            strategy_name=result.strategy_name,
        )

    @staticmethod
    def generate_from_data(
        trades: tuple[BacktestTrade, ...],
        equity_curve: tuple[Decimal, ...],
        equity_timestamps: tuple[datetime, ...],
        config: BacktestConfig,
        strategy_name: str,
    ) -> PerformanceReport:
        """Compute all performance metrics from raw backtest data."""
        # --- Basic return ---
        final_equity = equity_curve[-1] if equity_curve else config.initial_capital
        total_return = final_equity - config.initial_capital
        total_return_pct = (
            (total_return / config.initial_capital) * Decimal("100")
            if config.initial_capital > Decimal("0") else Decimal("0")
        )

        # --- Annualised return ---
        days = (config.end_date - config.start_date).days
        years = Decimal(str(max(days, 1))) / Decimal("365")
        if years > Decimal("0") and config.initial_capital > Decimal("0"):
            ratio = float(final_equity / config.initial_capital)
            annualized_return = Decimal(str(ratio ** (1.0 / float(years)) - 1.0)) * Decimal("100")
        else:
            annualized_return = Decimal("0")

        # --- Trade stats ---
        total_trades = len(trades)
        winning = [t for t in trades if t.net_pnl > Decimal("0")]
        losing = [t for t in trades if t.net_pnl < Decimal("0")]
        winning_trades = len(winning)
        losing_trades = len(losing)

        win_rate = (
            Decimal(str(winning_trades / total_trades)) * Decimal("100")
            if total_trades > 0 else Decimal("0")
        )

        avg_win = (
            sum((t.net_pnl for t in winning), Decimal("0")) / Decimal(str(winning_trades))
            if winning_trades > 0 else Decimal("0")
        )
        avg_loss = (
            sum((t.net_pnl for t in losing), Decimal("0")) / Decimal(str(losing_trades))
            if losing_trades > 0 else Decimal("0")
        )
        largest_win = max((t.net_pnl for t in winning), default=Decimal("0"))
        largest_loss = min((t.net_pnl for t in losing), default=Decimal("0"))

        # --- Profit factor ---
        gross_profit = sum((t.net_pnl for t in winning), Decimal("0"))
        gross_loss = abs(sum((t.net_pnl for t in losing), Decimal("0")))
        profit_factor = (
            (gross_profit / gross_loss).quantize(Decimal("0.00"))
            if gross_loss > Decimal("0") else Decimal("0")
        )

        # --- Commission & slippage totals ---
        commission_total = sum((t.commission for t in trades), Decimal("0"))
        slippage_total = sum((t.slippage for t in trades), Decimal("0"))

        # --- Holding bars ---
        avg_holding_bars = Decimal(str(len(equity_curve))) if total_trades > 0 else Decimal("0")
        if total_trades > 0:
            avg_holding_bars = Decimal(str(len(equity_curve) // max(total_trades, 1)))

        # --- Max drawdown ---
        max_dd = Decimal("0")
        max_dd_pct = Decimal("0")
        peak = equity_curve[0] if equity_curve else config.initial_capital
        for v in equity_curve:
            if v > peak:
                peak = v
            dd = peak - v
            if dd > max_dd:
                max_dd = dd
            if peak > Decimal("0"):
                dd_pct = (peak - v) / peak * Decimal("100")
                if dd_pct > max_dd_pct:
                    max_dd_pct = dd_pct

        # --- Sharpe & Sortino ---
        returns = [
            float((equity_curve[i] - equity_curve[i - 1]) / equity_curve[i - 1])
            for i in range(1, len(equity_curve))
            if equity_curve[i - 1] > Decimal("0")
        ]
        sharpe_ratio = ReportGenerator._calc_sharpe(returns)
        sortino_ratio = ReportGenerator._calc_sortino(returns)

        return PerformanceReport(
            total_return=total_return.quantize(Decimal("0.01")),
            total_return_pct=total_return_pct.quantize(Decimal("0.01")),
            annualized_return=annualized_return.quantize(Decimal("0.01")),
            max_drawdown=max_dd.quantize(Decimal("0.01")),
            max_drawdown_pct=max_dd_pct.quantize(Decimal("0.01")),
            sharpe_ratio=sharpe_ratio.quantize(Decimal("0.01")),
            sortino_ratio=sortino_ratio.quantize(Decimal("0.01")),
            win_rate=win_rate.quantize(Decimal("0.01")),
            profit_factor=profit_factor.quantize(Decimal("0.01")),
            total_trades=total_trades,
            winning_trades=winning_trades,
            losing_trades=losing_trades,
            avg_win=avg_win.quantize(Decimal("0.01")),
            avg_loss=avg_loss.quantize(Decimal("0.01")),
            largest_win=largest_win.quantize(Decimal("0.01")),
            largest_loss=largest_loss.quantize(Decimal("0.01")),
            avg_holding_bars=avg_holding_bars.quantize(Decimal("0.01")),
            commission_total=commission_total.quantize(Decimal("0.01")),
            slippage_total=slippage_total.quantize(Decimal("0.01")),
            start_date=config.start_date,
            end_date=config.end_date,
            initial_capital=config.initial_capital,
            final_equity=final_equity.quantize(Decimal("0.01")),
        )

    @staticmethod
    def to_dict(report: PerformanceReport) -> dict[str, Any]:
        """Serialise PerformanceReport to a plain dict."""
        return {
            "total_return": str(report.total_return),
            "total_return_pct": str(report.total_return_pct),
            "annualized_return": str(report.annualized_return),
            "max_drawdown": str(report.max_drawdown),
            "max_drawdown_pct": str(report.max_drawdown_pct),
            "sharpe_ratio": str(report.sharpe_ratio),
            "sortino_ratio": str(report.sortino_ratio),
            "win_rate": str(report.win_rate),
            "profit_factor": str(report.profit_factor),
            "total_trades": report.total_trades,
            "winning_trades": report.winning_trades,
            "losing_trades": report.losing_trades,
            "avg_win": str(report.avg_win),
            "avg_loss": str(report.avg_loss),
            "largest_win": str(report.largest_win),
            "largest_loss": str(report.largest_loss),
            "avg_holding_bars": str(report.avg_holding_bars),
            "commission_total": str(report.commission_total),
            "slippage_total": str(report.slippage_total),
            "start_date": report.start_date.isoformat(),
            "end_date": report.end_date.isoformat(),
            "initial_capital": str(report.initial_capital),
            "final_equity": str(report.final_equity),
        }

    @staticmethod
    def to_csv(report: PerformanceReport, path: str) -> None:
        """Write PerformanceReport to a CSV file at *path*."""
        data = ReportGenerator.to_dict(report)
        with open(path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["metric", "value"])
            for key, value in data.items():
                writer.writerow([key, value])

    @staticmethod
    def to_markdown(report: PerformanceReport) -> str:
        """Format PerformanceReport as a markdown table."""
        lines = [
            "| Metric | Value |",
            "|--------|-------|",
            f"| Total Return | {report.total_return} ({report.total_return_pct}%) |",
            f"| Annualised Return | {report.annualized_return}% |",
            f"| Max Drawdown | {report.max_drawdown} ({report.max_drawdown_pct}%) |",
            f"| Sharpe Ratio | {report.sharpe_ratio} |",
            f"| Sortino Ratio | {report.sortino_ratio} |",
            f"| Win Rate | {report.win_rate}% |",
            f"| Profit Factor | {report.profit_factor} |",
            f"| Total Trades | {report.total_trades} |",
            f"| Winning Trades | {report.winning_trades} |",
            f"| Losing Trades | {report.losing_trades} |",
            f"| Avg Win | {report.avg_win} |",
            f"| Avg Loss | {report.avg_loss} |",
            f"| Largest Win | {report.largest_win} |",
            f"| Largest Loss | {report.largest_loss} |",
            f"| Avg Holding (bars) | {report.avg_holding_bars} |",
            f"| Commission Total | {report.commission_total} |",
            f"| Slippage Total | {report.slippage_total} |",
            f"| Initial Capital | {report.initial_capital} |",
            f"| Final Equity | {report.final_equity} |",
        ]
        return "\n".join(lines)

    # ── Internal helpers ──────────────────────────────────────────

    @staticmethod
    def _calc_sharpe(returns: list[float]) -> Decimal:
        """Annualised Sharpe ratio (risk-free = 0)."""
        if len(returns) < 2:
            return Decimal("0")
        mean_r = sum(returns) / len(returns)
        var_r = sum((r - mean_r) ** 2 for r in returns) / (len(returns) - 1)
        if var_r <= 0:
            return Decimal("0")
        std = math.sqrt(var_r)
        # Annualise assuming hourly bars (252*6.5 trading hours)
        # For daily we'd use sqrt(252); for hourly ~ sqrt(1638)
        # Use sqrt(252) as default daily assumption
        annualised = (mean_r / std) * math.sqrt(252) if std > 0 else 0.0
        return Decimal(str(annualised))

    @staticmethod
    def _calc_sortino(returns: list[float]) -> Decimal:
        """Annualised Sortino ratio (downside deviation only)."""
        if len(returns) < 2:
            return Decimal("0")
        mean_r = sum(returns) / len(returns)
        downside = [(r - mean_r) ** 2 for r in returns if r < mean_r]
        if not downside:
            return Decimal("0")
        dd_var = sum(downside) / len(returns)
        if dd_var <= 0:
            return Decimal("0")
        downside_std = math.sqrt(dd_var)
        annualised = (mean_r / downside_std) * math.sqrt(252) if downside_std > 0 else 0.0
        return Decimal(str(annualised))
