"""CSV export engine — writes signals, orders, fills, equity as CSV.

Each export file goes to runtime_output/trades/.
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Any


class CsvExporter:
    """Writes runtime data to CSV files."""

    def __init__(self, trade_dir: Path) -> None:
        self._dir = trade_dir
        self._dir.mkdir(parents=True, exist_ok=True)
        self._signals: list[dict[str, Any]] = []
        self._orders: list[dict[str, Any]] = []
        self._fills: list[dict[str, Any]] = []
        self._positions: list[dict[str, Any]] = []
        self._equity: list[dict[str, Any]] = []
        self._portfolio: list[dict[str, Any]] = []
        self._risk_events: list[dict[str, Any]] = []
        self._indicators: list[dict[str, Any]] = []

    def record_signal(self, data: dict[str, Any]) -> None:
        self._signals.append(data)

    def record_order(self, data: dict[str, Any]) -> None:
        self._orders.append(data)

    def record_fill(self, data: dict[str, Any]) -> None:
        self._fills.append(data)

    def record_position(self, data: dict[str, Any]) -> None:
        self._positions.append(data)

    def record_equity(self, data: dict[str, Any]) -> None:
        self._equity.append(data)

    def record_portfolio(self, data: dict[str, Any]) -> None:
        self._portfolio.append(data)

    def record_risk_event(self, data: dict[str, Any]) -> None:
        self._risk_events.append(data)

    def record_indicators(self, data: dict[str, Any]) -> None:
        self._indicators.append(data)

    def flush_all(self) -> None:
        """Write all CSV files."""
        self._write("signals.csv", self._signals)
        self._write("orders.csv", self._orders)
        self._write("fills.csv", self._fills)
        self._write("positions.csv", self._positions)
        self._write("equity_curve.csv", self._equity)
        self._write("portfolio_history.csv", self._portfolio)
        self._write("risk_events.csv", self._risk_events)
        self._write("indicator_values.csv", self._indicators)

    def _write(self, name: str, rows: list[dict]) -> None:
        if not rows:
            return
        path = self._dir / name
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=rows[0].keys())
            w.writeheader()
            w.writerows(rows)
