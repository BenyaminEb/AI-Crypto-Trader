"""Runtime demo configuration loader.

Reads configs/runtime_demo.yaml and provides typed access.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

DEMO_CONFIG_PATH = Path("configs/runtime_demo.yaml")
OUTPUT_ROOT = Path("runtime_output")


@dataclass
class RuntimeDemoConfig:
    """Typed config loaded from YAML."""

    # ── Timing ──────────────────────────────────────────────────
    duration_minutes: int = 60
    paper_trading: bool = True
    live_trading: bool = False

    # ── Market ──────────────────────────────────────────────────
    exchange: str = "toobit"
    symbols: tuple[str, ...] = ("BTC/USDT", "ETH/USDT", "SOL/USDT")
    timeframe: str = "1m"

    # ── Refresh ─────────────────────────────────────────────────
    indicator_refresh: int = 5
    strategy_refresh: int = 5
    portfolio_refresh: int = 10

    # ── Output ──────────────────────────────────────────────────
    save_charts: bool = True
    save_reports: bool = True
    csv_export: bool = True

    # ── Monitoring ──────────────────────────────────────────────
    monitor_cpu: bool = True
    monitor_ram: bool = True
    monitor_latency: bool = True

    # ── Paths ───────────────────────────────────────────────────
    log_dir: Path = field(default_factory=lambda: OUTPUT_ROOT / "logs")
    chart_dir: Path = field(default_factory=lambda: OUTPUT_ROOT / "charts")
    report_dir: Path = field(default_factory=lambda: OUTPUT_ROOT / "reports")
    trade_dir: Path = field(default_factory=lambda: OUTPUT_ROOT / "trades")
    metrics_dir: Path = field(default_factory=lambda: OUTPUT_ROOT / "metrics")

    @classmethod
    def load(cls, path: str | Path | None = None) -> RuntimeDemoConfig:
        """Load from YAML file or return defaults."""
        p = Path(path) if path else DEMO_CONFIG_PATH
        if not p.exists():
            return cls()

        with open(p) as f:
            raw = yaml.safe_load(f)

        rt = raw.get("runtime", {})
        return cls(
            duration_minutes=rt.get("duration_minutes", 60),
            paper_trading=rt.get("paper_trading", True),
            live_trading=rt.get("live_trading", False),
            exchange=rt.get("exchange", "toobit"),
            symbols=tuple(rt.get("symbols", ["BTC/USDT", "ETH/USDT", "SOL/USDT"])),
            timeframe=rt.get("timeframe", "1m"),
            indicator_refresh=rt.get("indicator_refresh", 5),
            strategy_refresh=rt.get("strategy_refresh", 5),
            portfolio_refresh=rt.get("portfolio_refresh", 10),
            save_charts=rt.get("save_charts", True),
            save_reports=rt.get("save_reports", True),
            csv_export=rt.get("csv_export", True),
            monitor_cpu=rt.get("monitor_cpu", True),
            monitor_ram=rt.get("monitor_ram", True),
            monitor_latency=rt.get("monitor_latency", True),
        )

    def ensure_dirs(self) -> None:
        """Create output directories."""
        for d in [self.log_dir, self.chart_dir, self.report_dir,
                  self.trade_dir, self.metrics_dir]:
            d.mkdir(parents=True, exist_ok=True)
