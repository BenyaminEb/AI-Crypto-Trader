"""End-of-run report generator.

Creates runtime_summary.md and performance.json.
"""
from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any


class RuntimeReporter:
    """Generates post-run reports."""

    def __init__(self, report_dir: Path) -> None:
        self._dir = report_dir
        self._dir.mkdir(parents=True, exist_ok=True)
        self._start_time: float = 0.0
        self._end_time: float = 0.0

    def set_start(self, t: float) -> None:
        self._start_time = t

    def set_end(self, t: float) -> None:
        self._end_time = t

    def generate_summary_md(self, data: dict[str, Any]) -> str:
        """Write runtime_summary.md. Returns file path."""
        path = self._dir / "runtime_summary.md"
        duration = self._end_time - self._start_time if self._start_time and self._end_time else 0

        lines = [
            "# Runtime Demonstration Summary",
            "",
            f"**Run duration:** {duration:.1f}s ({duration/60:.1f} min)",
            f"**Mode:** Paper Trading",
            "",
            "## Pipeline Activity",
            f"| Metric | Value |",
            f"|--------|-------|",
            f"| Total candles processed | {data.get('total_candles', 0)} |",
            f"| Signals generated | {data.get('total_signals', 0)} |",
            f"| Trades executed | {data.get('total_trades', 0)} |",
            f"| Trades rejected | {data.get('rejected_trades', 0)} |",
            f"| Open positions | {data.get('open_positions', 0)} |",
            f"| Closed positions | {data.get('closed_positions', 0)} |",
            "",
            "## Performance",
            f"| Metric | Value |",
            f"|--------|-------|",
            f"| Total PnL | {data.get('total_pnl', '0')} USDT |",
            f"| Win rate | {data.get('win_rate', '0')}% |",
            f"| Profit factor | {data.get('profit_factor', '0')} |",
            f"| Max drawdown | {data.get('max_drawdown', '0')}% |",
            f"| Sharpe ratio | {data.get('sharpe', '0')} |",
            f"| Sortino ratio | {data.get('sortino', '0')} |",
            f"| Largest winner | {data.get('largest_winner', '0')} USDT |",
            f"| Largest loser | {data.get('largest_loser', '0')} USDT |",
            f"| Avg holding time | {data.get('avg_holding_bars', '0')} candles |",
            "",
            "## Signals by Strategy",
        ]

        by_strategy = data.get("signals_by_strategy", {})
        if by_strategy:
            lines.append("| Strategy | Signals |")
            lines.append("|----------|---------|")
            for name, count in sorted(by_strategy.items()):
                lines.append(f"| {name} | {count} |")
        else:
            lines.append("(none)")

        lines.extend([
            "",
            "## Charts Generated",
        ])
        for c in data.get("charts", []):
            lines.append(f"- {c}")

        lines.extend([
            "",
            "## CSV Exports",
        ])
        for c in data.get("csv_exports", []):
            lines.append(f"- {c}")

        lines.append("")
        text = "\n".join(lines)
        with open(path, "w") as f:
            f.write(text)
        return str(path)

    def generate_performance_json(self, data: dict[str, Any]) -> str:
        """Write performance.json. Returns file path."""
        path = self._dir / "performance.json"
        with open(path, "w") as f:
            json.dump(data, f, indent=2, default=str)
        return str(path)
