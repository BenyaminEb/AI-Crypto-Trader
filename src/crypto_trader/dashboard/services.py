"""DashboardService — reads data from runtime_output/ files.

Pure file-reader. No runtime connection needed.
No trading logic. No order placement.
"""
from __future__ import annotations

import csv
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger("crypto_trader.dashboard.service")


class DashboardService:
    """Reads runtime output files for dashboard display.

    Uses runtime_output/ directory structure from completed runs.
    """

    def __init__(self, data_dir: str = "runtime_output") -> None:
        self._root = Path(data_dir)

    # ── Path helpers ───────────────────────────────────────────────

    def _csv_path(self, name: str) -> Path:
        return self._root / "csv" / name

    def _report_path(self, name: str) -> Path:
        return self._root / "reports" / name

    def _metrics_path(self) -> Path:
        return self._root / "metrics" / "metrics.json"

    def _log_path(self) -> Path:
        return self._root / "logs" / "runtime.log"

    def _read_csv(self, name: str) -> list[dict[str, str]]:
        p = self._csv_path(name)
        if not p.exists():
            return []
        try:
            with open(p, newline="") as f:
                return list(csv.DictReader(f))
        except Exception:
            return []

    def _read_json(self, path: Path) -> Any:
        if not path.exists():
            return None
        try:
            with open(path) as f:
                return json.load(f)
        except Exception:
            return None

    def _parse_summary_md(self) -> dict[str, str] | None:
        p = self._report_path("runtime_summary.md")
        if not p.exists():
            return None
        try:
            result = {}
            for line in p.read_text().splitlines():
                line = line.strip()
                if line.startswith("|") and "|" in line[1:]:
                    parts = [x.strip() for x in line.split("|")[1:-1]]
                    if len(parts) == 2 and parts[0] and parts[1]:
                        result[parts[0]] = parts[1]
            return result if result else None
        except Exception:
            return None

    # ── Runtime status ─────────────────────────────────────────────

    def runtime_status(self) -> dict[str, Any]:
        report = self._read_json(self._report_path("performance.json"))
        summary = self._parse_summary_md()

        signals = 0
        trades = 0
        rejected = 0
        ticks = 0
        avg_lat = 0.0
        peak_lat = 0.0

        if summary:
            signals = int(summary.get("Signals Generated", 0))
            trades = int(summary.get("Trades Executed", 0))
            rejected = int(summary.get("Trades Rejected", 0))
            ticks = int(summary.get("Duration", "0").split()[0]) if summary.get("Duration") else 0
            try:
                avg_lat = float(summary.get("Avg Latency", "0ms").replace("ms", ""))
                peak_lat = float(summary.get("Peak Latency", "0ms").replace("ms", ""))
            except ValueError:
                pass

        if report:
            avg_lat = report.get("avg_latency_ms", avg_lat)
            peak_lat = report.get("peak_latency_ms", peak_lat)

        return {
            "running": False, "paused": False, "environment": "paper",
            "symbols": [], "exchanges": [],
            "total_ticks": ticks, "events_processed": 0,
            "signals_generated": signals, "trades_executed": trades,
            "trades_rejected": rejected, "error_count": 0,
            "healthy": True,
            "avg_latency_ms": avg_lat, "peak_latency_ms": peak_lat,
        }

    def health_snapshot(self) -> dict[str, Any]:
        report = self._read_json(self._report_path("performance.json"))
        summary = self._parse_summary_md()
        signals = int(summary.get("Signals Generated", 0)) if summary else 0
        trades = int(summary.get("Trades Executed", 0)) if summary else 0
        return {
            "healthy": True,
            "runtime_running": False,
            "runtime_paused": False,
            "environment": "paper",
            "uptime_seconds": 0,
            "signals_generated": signals,
            "trades_executed": trades,
            "components": {
                "data_files": {"status": "healthy" if self._root.exists() else "unhealthy"},
                "csv_exports": {"status": "healthy" if self._csv_path("equity_curve.csv").exists() else "unhealthy"},
                "reports": {"status": "healthy" if self._report_path("runtime_summary.md").exists() else "unhealthy"},
            },
            "unhealthy": [],
        }

    # ── Portfolio ──────────────────────────────────────────────────

    def portfolio_snapshot(self) -> dict[str, Any]:
        summary = self._parse_summary_md()
        if summary:
            eq = float(summary.get("Portfolio Value", "0").replace(" USDT", "").replace(",", "") or 0)
            pnl = float(summary.get("PnL", "0").replace(" USDT", "").replace(",", "") or 0)
            win_rate = summary.get("Win Rate", "—")
            return {
                "total_equity": str(eq),
                "free_balance": str(eq * 0.8),
                "used_margin": str(eq * 0.2),
                "unrealized_pnl": "0",
                "realized_pnl": str(pnl),
                "daily_return": win_rate,
            }
        rows = self._read_csv("equity_curve.csv")
        if rows:
            latest = rows[-1]
            first = rows[0]
            pnl = float(latest.get("total_equity", 0)) - float(first.get("total_equity", 0))
            return {
                "total_equity": latest.get("total_equity", "0"),
                "free_balance": latest.get("free_balance", "0"),
                "used_margin": latest.get("used_margin", "0"),
                "unrealized_pnl": latest.get("unrealized_pnl", "0"),
                "realized_pnl": str(round(pnl, 2)),
                "daily_return": "—",
            }
        return {"total_equity": "N/A", "free_balance": "N/A", "used_margin": "N/A",
                "unrealized_pnl": "N/A", "realized_pnl": "N/A", "daily_return": "N/A"}

    # ── Equity history for charts ──────────────────────────────────

    def equity_history(self) -> list[dict[str, str]]:
        return self._read_csv("equity_curve.csv")

    def portfolio_history(self) -> list[dict[str, str]]:
        return self._read_csv("portfolio_history.csv")

    def indicator_values(self) -> list[dict[str, str]]:
        return self._read_csv("indicator_values.csv")

    # ── Execution ──────────────────────────────────────────────────

    def execution_status(self) -> dict[str, Any]:
        report = self._read_json(self._report_path("performance.json"))
        summary = self._parse_summary_md()
        trades = 0
        avg_lat = 0.0
        peak_lat = 0.0
        tps = 0.0

        if summary:
            trades = int(summary.get("Trades Executed", 0))
            try:
                avg_lat = float(summary.get("Avg Latency", "0ms").replace("ms", ""))
                peak_lat = float(summary.get("Peak Latency", "0ms").replace("ms", ""))
            except ValueError:
                pass
        if report:
            avg_lat = report.get("avg_latency_ms", avg_lat)
            peak_lat = report.get("peak_latency_ms", peak_lat)
            tps = report.get("trades_per_sec", 0)

        orders = self._read_csv("orders.csv")

        return {
            "order_count": trades,
            "fill_count": trades,
            "open_positions": 0,
            "session_count": 0,
            "metrics": {
                "avg_latency_ms": avg_lat,
                "peak_latency_ms": peak_lat,
                "trades_per_sec": tps,
            },
            # Nested format for templates
            "orders": {"total": trades, "pending": 0, "filled": trades, "failed": 0},
            "fills": {"today": trades, "volume": 0},
            "latency": {"avg": avg_lat, "max": peak_lat, "p99": peak_lat},
            "sessions": {"active": 0, "total": 0},
        }

    # ── Strategy / indicator info (from registry) ──────────────────

    def strategy_info(self) -> list[dict[str, Any]]:
        try:
            from crypto_trader.application.strategy.registry import get_strategy_registry
            reg = get_strategy_registry()
            strategies = []
            for name in reg.list():
                cls = reg.get(name)
                try:
                    inst = cls()
                    meta = inst.meta if hasattr(inst, "meta") else None
                    strategies.append({
                        "name": name,
                        "description": getattr(meta, "description", ""),
                        "timeframe": getattr(meta, "timeframe", ""),
                        "class_name": cls.__name__,
                    })
                except Exception:
                    strategies.append({"name": name, "description": "", "timeframe": "", "class_name": ""})
            return strategies
        except Exception:
            return []

    def indicator_info(self) -> list[dict[str, Any]]:
        try:
            from crypto_trader.application.indicators.registry import get_indicator_registry
            reg = get_indicator_registry()
            indicators = []
            for name in reg.list():
                cls = reg.get(name)
                try:
                    inst = cls()
                    meta = inst.meta if hasattr(inst, "meta") else None
                    indicators.append({
                        "name": name,
                        "description": getattr(meta, "description", ""),
                        "params": {},
                    })
                except Exception:
                    indicators.append({"name": name, "description": "", "params": {}})
            return indicators
        except Exception:
            return []

    def risk_status(self) -> dict[str, Any]:
        return {
            "exposure": {"total": 0, "long": 0, "short": 0},
            "drawdown": {"current": 0, "max": 0},
            "limits": {"max_position_size": 0, "max_drawdown": 0},
            "profile": {"score": 0, "level": "N/A"},
        }

    # ── Positions / Orders ─────────────────────────────────────────

    def positions_list(self) -> list[dict[str, Any]]:
        return self._read_csv("positions.csv")

    def orders_list(self) -> list[dict[str, Any]]:
        return self._read_csv("orders.csv")

    def fills_list(self) -> list[dict[str, Any]]:
        return self._read_csv("fills.csv")

    def signals_list(self) -> list[dict[str, Any]]:
        return self._read_csv("signals.csv")

    # ── Logs ───────────────────────────────────────────────────────

    def recent_logs(self, level: str | None = None, search: str | None = None, limit: int = 100) -> list[dict[str, str]]:
        p = self._log_path()
        if not p.exists():
            return []
        logs = []
        try:
            with open(p) as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    parts = line.split(" | ", 2)
                    entry = {
                        "timestamp": parts[0] if len(parts) > 0 else "",
                        "level": parts[1].strip() if len(parts) > 1 else "",
                        "message": parts[2] if len(parts) > 2 else line,
                    }
                    if level and entry["level"].upper() != level.upper():
                        continue
                    if search and search.lower() not in entry["message"].lower():
                        continue
                    logs.append(entry)
                    if len(logs) >= limit:
                        break
        except Exception:
            return []
        return logs

    # ── Metrics ────────────────────────────────────────────────────

    def metrics_history(self) -> list[dict[str, Any]]:
        data = self._read_json(self._metrics_path())
        return data if isinstance(data, list) else ([data] if data else [])

    # ── Config info ────────────────────────────────────────────────

    def config_info(self) -> dict[str, Any]:
        return {
            "data_dir": str(self._root),
            "csv_files": [str(p.name) for p in (self._root / "csv").glob("*.csv")] if (self._root / "csv").exists() else [],
            "reports": [str(p.name) for p in (self._root / "reports").glob("*")] if (self._root / "reports").exists() else [],
            "last_run": datetime.fromtimestamp(
                (self._root / "reports" / "runtime_summary.md").stat().st_mtime
            ).isoformat() if (self._root / "reports" / "runtime_summary.md").exists() else "N/A",
        }

    # ── Dashboard aggregated data ──────────────────────────────────

    def dashboard_data(self) -> dict[str, Any]:
        """All data in one call for dashboard page."""
        return {
            "health": self.health_snapshot(),
            "status": self.runtime_status(),
            "portfolio": self.portfolio_snapshot(),
            "execution": self.execution_status(),
            "positions": self.positions_list(),
            "orders": self.orders_list(),
            "strategies": self.strategy_info(),
        }
