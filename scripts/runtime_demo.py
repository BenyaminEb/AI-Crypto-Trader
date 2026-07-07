#!/usr/bin/env python3
"""Runtime demo — 1-hour paper trading pipeline with auto-shutdown.

Usage:
    python3 scripts/runtime_demo.py
    python3 scripts/runtime_demo.py --config configs/runtime_demo.yaml --duration 5

Runs full pipeline with synthetic data, exports CSV/charts/reports.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import signal
import sys
import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

# Ensure src is on the path
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "src"))

# ── Imports ──────────────────────────────────────────────────────

from crypto_trader.application.integration import RuntimeConfig, TradingRuntime
from crypto_trader.application.indicators.loader import load_all_indicators
from crypto_trader.application.strategy.loader import load_all_strategies
from crypto_trader.domain.market.models.models import OHLCV
from crypto_trader.domain.market.models.value_objects import (
    ExchangeName,
    Price,
    Quantity,
    Symbol,
    Timeframe,
)

_LOG = logging.getLogger("crypto_trader.runtime_demo")


# ═══════════════════════════════════════════════════════════════════
# Synthetic Market Data Service
# ═══════════════════════════════════════════════════════════════════


class SyntheticMarketDataService:
    """Fake MarketDataService — generates synthetic OHLCV on the fly.

    Every call to get_ohlcv returns a fresh set of candles built from
    a deterministic random walk.  No exchange connection required.
    """

    def __init__(
        self,
        base_prices: dict[str, Decimal] | None = None,
        seed: int = 42,
    ) -> None:
        self._base_prices = base_prices or {
            "BTC/USDT": Decimal("65432"),
            "ETH/USDT": Decimal("3456"),
            "SOL/USDT": Decimal("145"),
        }
        self._seed = seed
        self._call_count: dict[str, int] = {}

    async def get_ohlcv(
        self,
        exchange: str,
        symbol: str,
        interval: str = "1m",
        limit: int = 100,
    ) -> list[OHLCV]:
        key = f"{exchange}:{symbol}"
        self._call_count[key] = self._call_count.get(key, 0) + 1

        base = self._base_prices.get(symbol, Decimal("100"))
        vol = base / Decimal("20")
        call_seed = self._seed + hash(key) + self._call_count[key] * 7

        rng = __import__("random").Random(call_seed & 0x7FFFFFFF)
        tf = Timeframe(interval)
        ex = ExchangeName(exchange)
        sym = Symbol(symbol)
        now = datetime.now(timezone.utc)

        candles = []
        price = base
        for i in range(limit):
            change = price * Decimal(str(rng.gauss(0, 0.02)))
            price += change
            if price < Decimal("1"):
                price = base
            hi = price * (Decimal("1") + Decimal(str(rng.random() * 0.01)))
            lo = price * (Decimal("1") - Decimal(str(rng.random() * 0.01)))
            op = price - (hi - price) * Decimal(str(rng.random()))
            cl = price + (price - lo) * Decimal(str(rng.random()))
            if op < lo:
                op, lo = lo, op
            if cl > hi:
                cl, hi = hi, cl

            candles.append(OHLCV(
                exchange=ex, symbol=sym, timeframe=tf,
                open=Price(op), high=Price(hi), low=Price(lo), close=Price(cl),
                volume=Quantity(Decimal(str(rng.randint(50, 500)))),
                quote_volume=Quantity(price * Decimal(str(rng.randint(50, 500)))),
                trades=rng.randint(10, 500),
                open_time=now, close_time=now,
            ))

        return candles

    async def get_latest_ticker(
        self, exchange: str, symbol: str
    ) -> Any:
        from crypto_trader.domain.market.models.models import Ticker

        price = self._base_prices.get(symbol, Decimal("100"))
        # Add small random noise each call
        rng = __import__("random").Random(
            self._seed + hash(f"{exchange}:{symbol}")
        )
        noise = price * Decimal(str(rng.gauss(0, 0.005)))
        current = price + noise
        if current < Decimal("1"):
            current = price
        return Ticker(
            exchange=ExchangeName(exchange),
            symbol=Symbol(symbol),
            base_asset=symbol.split("/")[0],
            quote_asset=symbol.split("/")[1],
            last_price=Price(current),
            bid_price=Price(current * Decimal("0.999")),
            ask_price=Price(current * Decimal("1.001")),
        )

    @property
    def call_count(self) -> dict[str, int]:
        return dict(self._call_count)


# ═══════════════════════════════════════════════════════════════════
# CSV Exporter
# ═══════════════════════════════════════════════════════════════════


class CsvExporter:
    """Writes runtime data to CSV files under csv/."""

    def __init__(self, csv_dir: Path) -> None:
        self._dir = csv_dir
        self._dir.mkdir(parents=True, exist_ok=True)
        self._signal_rows: list[dict[str, Any]] = []
        self._order_rows: list[dict[str, Any]] = []
        self._fill_rows: list[dict[str, Any]] = []
        self._position_rows: list[dict[str, Any]] = []
        self._equity_rows: list[dict[str, Any]] = []
        self._portfolio_rows: list[dict[str, Any]] = []
        self._risk_rows: list[dict[str, Any]] = []
        self._indicator_rows: list[dict[str, Any]] = []

    def add_signal(self, **kw: Any) -> None:
        self._signal_rows.append(kw)

    def add_order(self, **kw: Any) -> None:
        self._order_rows.append(kw)

    def add_fill(self, **kw: Any) -> None:
        self._fill_rows.append(kw)

    def add_position(self, **kw: Any) -> None:
        self._position_rows.append(kw)

    def add_equity(self, **kw: Any) -> None:
        self._equity_rows.append(kw)

    def add_portfolio(self, **kw: Any) -> None:
        self._portfolio_rows.append(kw)

    def add_risk_event(self, **kw: Any) -> None:
        self._risk_rows.append(kw)

    def add_indicator(self, **kw: Any) -> None:
        self._indicator_rows.append(kw)

    def flush_all(self) -> list[str]:
        """Write all CSV files. Returns list of written paths."""
        import csv

        created: list[str] = []
        mappings = [
            ("signals.csv", self._signal_rows),
            ("orders.csv", self._order_rows),
            ("fills.csv", self._fill_rows),
            ("positions.csv", self._position_rows),
            ("equity_curve.csv", self._equity_rows),
            ("portfolio_history.csv", self._portfolio_rows),
            ("risk_events.csv", self._risk_rows),
            ("indicator_values.csv", self._indicator_rows),
        ]
        for name, rows in mappings:
            if not rows:
                continue
            path = self._dir / name
            with open(path, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
                w.writeheader()
                w.writerows(rows)
            created.append(str(path))
            _LOG.info("Exported %s (%d rows)", path, len(rows))
        return created


# ═══════════════════════════════════════════════════════════════════
# Chart Generator
# ═══════════════════════════════════════════════════════════════════


class ChartGenerator:
    """Generates PNG charts using matplotlib."""

    def __init__(self, chart_dir: Path) -> None:
        self._dir = chart_dir
        self._dir.mkdir(parents=True, exist_ok=True)

    def generate_all(
        self,
        equity_curve: list[dict[str, Any]],
        signals: list[dict[str, Any]],
        orders: list[dict[str, Any]],
        positions: list[dict[str, Any]],
        portfolio_history: list[dict[str, Any]],
        indicator_values: list[dict[str, Any]],
    ) -> list[str]:
        """Generate all standard charts. Returns list of paths."""
        created: list[str] = []
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt

            created.extend(self._equity_curve(plt, equity_curve))
            created.extend(self._drawdown(plt, equity_curve))
            created.extend(self._strategy_performance(plt, signals))
            created.extend(self._trade_distribution(plt, orders))
            created.extend(self._symbol_exposure(plt, positions))
            plt.close("all")
        except ImportError as exc:
            _LOG.warning("matplotlib not available — skipping charts (%s)", exc)
        return created

    def generate_symbol_chart(
        self,
        symbol: str,
        candles: list[OHLCV],
        orders: list[dict[str, Any]],
    ) -> str | None:
        """Per-symbol candlestick chart with trade markers."""
        fname = symbol.replace("/", "_").upper() + ".png"
        path = self._dir / fname
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            import matplotlib.dates as mdates
        except ImportError:
            return None

        if not candles:
            return None

        # Date axis
        dates = [c.open_time for c in candles]
        closes = [float(c.close.value) for c in candles]
        opens = [float(c.open.value) for c in candles]
        highs = [float(c.high.value) for c in candles]
        lows = [float(c.low.value) for c in candles]

        # EMA approximations (simple moving for chart only)
        ema9 = _ema(closes, 9)
        ema21 = _ema(closes, 21)
        ema200 = _ema(closes, 200)

        fig, ax = plt.subplots(figsize=(14, 7))

        # OHLC bars (manual — no mplfinance dep needed)
        width = 0.6
        for i in range(len(candles)):
            color = "green" if closes[i] >= opens[i] else "red"
            ax.plot([dates[i], dates[i]], [lows[i], highs[i]],
                    color=color, linewidth=0.8)
            ax.bar(dates[i], closes[i] - opens[i], width,
                   bottom=opens[i], color=color, alpha=0.7)

        # EMAs
        ax.plot(dates, ema9, label="EMA 9", color="blue", alpha=0.7, linewidth=1)
        ax.plot(dates, ema21, label="EMA 21", color="orange", alpha=0.7, linewidth=1)
        if len(ema200) == len(dates):
            ax.plot(dates, ema200, label="EMA 200", color="purple", alpha=0.7, linewidth=1)

        # Order markers
        for o in orders:
            if o.get("symbol") != symbol:
                continue
            idx = o.get("candle_index")
            if idx is None or idx >= len(dates):
                continue
            side = o.get("side", "").upper()
            price = float(o.get("price", 0) or 0)
            marker = "^" if side in ("BUY", "LONG") else "v"
            color = "green" if side in ("BUY", "LONG") else "red"
            ax.scatter(dates[idx], price, marker=marker,
                       color=color, s=120, zorder=5, label=side if idx == 0 else "")

            # SL/TP markers
            sl = o.get("stop_loss")
            tp = o.get("take_profit")
            if sl:
                ax.axhline(y=float(sl), xmin=idx / len(dates),
                           xmax=(idx + 1) / len(dates),
                           color="red", linestyle="--", alpha=0.5, linewidth=1)
            if tp:
                ax.axhline(y=float(tp), xmin=idx / len(dates),
                           xmax=(idx + 1) / len(dates),
                           color="green", linestyle="--", alpha=0.5, linewidth=1)

        ax.set_title(f"{symbol} — Paper Trading Demo")
        ax.set_xlabel("Time")
        ax.set_ylabel("Price (USDT)")
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
        fig.autofmt_xdate()
        ax.grid(True, alpha=0.3)
        ax.legend(loc="best")

        fig.tight_layout()
        fig.savefig(path, dpi=120)
        plt.close(fig)
        _LOG.info("Saved chart: %s", path)
        return str(path)

    def _equity_curve(
        self, plt: Any, equity: list[dict[str, Any]]
    ) -> list[str]:
        path = self._dir / "equity_curve.png"
        if not equity:
            return []
        vals = [float(r.get("total_equity", 0)) for r in equity]
        fig, ax = plt.subplots(figsize=(10, 5))
        ax.plot(vals, color="blue", linewidth=1.5)
        ax.fill_between(range(len(vals)), vals, alpha=0.15)
        ax.set_title("Equity Curve")
        ax.set_xlabel("Tick")
        ax.set_ylabel("Equity (USDT)")
        ax.grid(True, alpha=0.3)
        fig.tight_layout()
        fig.savefig(path, dpi=100)
        plt.close(fig)
        return [str(path)]

    def _drawdown(
        self, plt: Any, equity: list[dict[str, Any]]
    ) -> list[str]:
        path = self._dir / "drawdown.png"
        if not equity:
            return []
        vals = [float(r.get("total_equity", 0)) for r in equity]
        peak = vals[0]
        dd_pct: list[float] = []
        for v in vals:
            if v > peak:
                peak = v
            dd_pct.append((peak - v) / peak * 100 if peak else 0)

        fig, ax = plt.subplots(figsize=(10, 5))
        ax.fill_between(range(len(dd_pct)), dd_pct, alpha=0.3, color="red")
        ax.set_title("Drawdown")
        ax.set_xlabel("Tick")
        ax.set_ylabel("Drawdown (%)")
        ax.grid(True, alpha=0.3)
        fig.tight_layout()
        fig.savefig(path, dpi=100)
        plt.close(fig)
        return [str(path)]

    def _strategy_performance(
        self, plt: Any, signals: list[dict[str, Any]]
    ) -> list[str]:
        path = self._dir / "strategy_performance.png"
        if not signals:
            return []
        from collections import Counter
        counts = Counter(s.get("strategy", "unknown") for s in signals)
        names = list(counts.keys())
        values = list(counts.values())
        fig, ax = plt.subplots(figsize=(10, 5))
        colors = plt.cm.Set3([i / len(names) for i in range(len(names))])
        ax.bar(names, values, color=colors, alpha=0.7)
        ax.set_title("Signals per Strategy")
        ax.set_xlabel("Strategy")
        ax.set_ylabel("Signal Count")
        ax.tick_params(axis="x", rotation=45)
        ax.grid(True, alpha=0.3, axis="y")
        fig.tight_layout()
        fig.savefig(path, dpi=100)
        plt.close(fig)
        return [str(path)]

    def _trade_distribution(
        self, plt: Any, orders: list[dict[str, Any]]
    ) -> list[str]:
        path = self._dir / "trade_distribution.png"
        if not orders:
            return []
        # Use fill price if available, else price
        prices = [float(o.get("price", 0) or 0) for o in orders]
        if not prices:
            return []
        fig, ax = plt.subplots(figsize=(10, 5))
        # Simple bar of trade prices as proxy for distribution
        colors = ["green" if p >= sum(prices) / len(prices) else "red"
                  for p in prices]
        ax.bar(range(len(prices)), prices, color=colors, alpha=0.6)
        ax.set_title("Trade Price Distribution")
        ax.set_xlabel("Trade #")
        ax.set_ylabel("Price (USDT)")
        ax.grid(True, alpha=0.3)
        fig.tight_layout()
        fig.savefig(path, dpi=100)
        plt.close(fig)
        return [str(path)]

    def _symbol_exposure(
        self, plt: Any, positions: list[dict[str, Any]]
    ) -> list[str]:
        path = self._dir / "symbol_exposure.png"
        if not positions:
            return []
        from collections import Counter
        syms = Counter(p.get("symbol", "unknown") for p in positions)
        labels = list(syms.keys())
        sizes = list(syms.values())
        fig, ax = plt.subplots(figsize=(8, 8))
        ax.pie(sizes, labels=labels, autopct="%1.1f%%", startangle=90)
        ax.set_title("Symbol Exposure")
        fig.tight_layout()
        fig.savefig(path, dpi=100)
        plt.close(fig)
        return [str(path)]


def _ema(values: list[float], period: int) -> list[float]:
    """Simple EMA calculation for chart display."""
    if not values or period <= 0:
        return values[:]
    multiplier = 2 / (period + 1)
    result: list[float] = [values[0]]  # seed
    for i in range(1, len(values)):
        if i < period:
            # SMA for first period values
            sma = sum(values[: i + 1]) / (i + 1)
            result.append(sma)
        else:
            ema = (values[i] - result[-1]) * multiplier + result[-1]
            result.append(ema)
    return result


# ═══════════════════════════════════════════════════════════════════
# Report Generator
# ═══════════════════════════════════════════════════════════════════


class ReportGenerator:
    """Generates runtime_summary.md and performance.json."""

    def __init__(self, report_dir: Path) -> None:
        self._dir = report_dir
        self._dir.mkdir(parents=True, exist_ok=True)
        self._start_time: float = 0.0
        self._end_time: float = 0.0

    def set_start(self, t: float) -> None:
        self._start_time = t

    def set_end(self, t: float) -> None:
        self._end_time = t

    def generate_summary(
        self,
        stats: dict[str, Any],
        csv_files: list[str],
        chart_files: list[str],
    ) -> str:
        """Write runtime_summary.md. Returns path."""
        path = self._dir / "runtime_summary.md"
        dur_min = stats.get("duration_minutes", 0)
        start_str = datetime.fromtimestamp(
            self._start_time, tz=timezone.utc
        ).strftime("%Y-%m-%d %H:%M:%S UTC")
        end_str = datetime.fromtimestamp(
            self._end_time, tz=timezone.utc
        ).strftime("%Y-%m-%d %H:%M:%S UTC")

        lines = [
            "# Runtime Demo Summary",
            "",
            "| Metric | Value |",
            "|--------|-------|",
            f"| Start Time | {start_str} |",
            f"| End Time | {end_str} |",
            f"| Duration | {dur_min} min |",
            f"| Candles Processed | {stats.get('total_candles', 0)} |",
            f"| Strategies Active | {stats.get('strategies_active', 0)} |",
            f"| Signals Generated | {stats.get('total_signals', 0)} |",
            f"| Trades Executed | {stats.get('total_trades', 0)} |",
            f"| Trades Rejected | {stats.get('rejected_trades', 0)} |",
            f"| Open Positions | {stats.get('open_positions', 0)} |",
            f"| Closed Positions | {stats.get('closed_positions', 0)} |",
            f"| Win Rate | {stats.get('win_rate', '—')}% |",
            f"| Profit Factor | {stats.get('profit_factor', '—')} |",
            f"| Max Drawdown | {stats.get('max_drawdown', '—')}% |",
            f"| Largest Winner | {stats.get('largest_winner', '—')} USDT |",
            f"| Largest Loser | {stats.get('largest_loser', '—')} USDT |",
            f"| Avg Holding Time | {stats.get('avg_holding_time', '—')} |",
            f"| Portfolio Value | {stats.get('portfolio_value', '—')} USDT |",
            f"| PnL | {stats.get('total_pnl', '—')} USDT |",
            f"| Avg Latency | {stats.get('avg_latency_ms', '—')}ms |",
            f"| Peak Latency | {stats.get('peak_latency_ms', '—')}ms |",
            "",
            "## Charts Generated",
        ]
        if chart_files:
            for c in chart_files:
                lines.append(f"- {c}")
        else:
            lines.append("(none)")

        lines.extend(["", "## CSV Exports"])
        if csv_files:
            for c in csv_files:
                lines.append(f"- {c}")
        else:
            lines.append("(none)")

        lines.append("")
        text = "\n".join(lines)
        with open(path, "w") as f:
            f.write(text)
        _LOG.info("Summary report: %s", path)
        return str(path)

    def generate_performance_json(self, stats: dict[str, Any]) -> str:
        """Write performance.json. Returns path."""
        path = self._dir / "performance.json"
        payload = {
            "avg_latency_ms": stats.get("avg_latency_ms", 0),
            "p95_latency_ms": stats.get("p95_latency_ms", 0),
            "p99_latency_ms": stats.get("p99_latency_ms", 0),
            "peak_memory_mb": stats.get("peak_memory_mb", 0),
            "avg_cpu_pct": stats.get("avg_cpu_pct", 0),
            "trades_per_sec": stats.get("trades_per_sec", 0),
            "signals_per_sec": stats.get("signals_per_sec", 0),
            "events_per_sec": stats.get("events_per_sec", 0),
        }
        with open(path, "w") as f:
            json.dump(payload, f, indent=2)
        _LOG.info("Performance JSON: %s", path)
        return str(path)


# ═══════════════════════════════════════════════════════════════════
# Metrics Monitor
# ═══════════════════════════════════════════════════════════════════


class MetricsMonitor:
    """Captures CPU/RAM/latency/throughput snapshots every 60s."""

    def __init__(self, metrics_dir: Path) -> None:
        self._dir = metrics_dir
        self._dir.mkdir(parents=True, exist_ok=True)
        self._snapshots: list[dict[str, Any]] = []
        self._start = time.monotonic()
        self._has_psutil = False
        self._cpu_warned = False
        try:
            import psutil
            self._has_psutil = True
        except ImportError:
            pass

    def snapshot(
        self,
        pipeline_latency_ms: float = 0.0,
        bus_backlog: int = 0,
        indicator_ms: float = 0.0,
        strategy_ms: float = 0.0,
        risk_ms: float = 0.0,
        cache_hit_rate: float = 0.0,
    ) -> dict[str, Any]:
        """Record a performance snapshot."""
        cpu = 0.0
        ram_mb = 0.0
        if self._has_psutil:
            try:
                import psutil
                proc = psutil.Process()
                cpu = proc.cpu_percent(interval=0)
                ram_mb = proc.memory_info().rss / (1024 * 1024)
            except Exception:
                if not self._cpu_warned:
                    _LOG.warning("psutil failed to sample — skipping CPU/RAM")
                    self._cpu_warned = True
        elif not self._cpu_warned:
            _LOG.warning("psutil not installed — skipping CPU/RAM monitoring")
            self._cpu_warned = True

        snap = {
            "elapsed_seconds": round(time.monotonic() - self._start, 1),
            "cpu_percent": round(cpu, 1),
            "memory_mb": round(ram_mb, 1),
            "pipeline_latency_ms": round(pipeline_latency_ms, 2),
            "bus_backlog": bus_backlog,
            "indicator_ms": round(indicator_ms, 2),
            "strategy_ms": round(strategy_ms, 2),
            "risk_ms": round(risk_ms, 2),
            "cache_hit_rate": round(cache_hit_rate, 4),
        }
        self._snapshots.append(snap)
        return snap

    def flush_json(self) -> str | None:
        """Write all snapshots to metrics.json. Returns path or None."""
        if not self._snapshots:
            return None
        path = self._dir / "metrics.json"
        with open(path, "w") as f:
            json.dump(self._snapshots, f, indent=2)
        _LOG.info("Metrics saved: %s (%d snapshots)", path, len(self._snapshots))
        return str(path)

    @property
    def snapshots(self) -> list[dict[str, Any]]:
        return list(self._snapshots)


# ═══════════════════════════════════════════════════════════════════
# Runtime Logger Setup
# ═══════════════════════════════════════════════════════════════════


def setup_runtime_logger(log_dir: Path, verbose: bool = False) -> logging.Logger:
    """Configure runtime logger — file + console."""
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "runtime.log"

    logger = logging.getLogger("crypto_trader.runtime_demo")
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)
    logger.handlers.clear()

    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    fh = logging.FileHandler(log_file, mode="w")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.DEBUG if verbose else logging.INFO)
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    return logger


# ═══════════════════════════════════════════════════════════════════
# Demo Runtime
# ═══════════════════════════════════════════════════════════════════


class DemoRuntime:
    """Main demo controller — runs pipeline, tracks data, exports."""

    def __init__(
        self,
        config_path: str | None = None,
        duration_minutes: int = 60,
        verbose: bool = False,
        output_dir: str | None = None,
        tick_interval: int = 5,
    ) -> None:
        self._duration_minutes = duration_minutes
        self._verbose = verbose
        self._tick_interval = tick_interval

        # Load YAML config if available
        self._raw_config = self._load_config(config_path) or {}

        # Output dirs
        root = Path(output_dir) if output_dir else _REPO_ROOT / "runtime_output"
        self._csv_dir = root / "csv"
        self._chart_dir = root / "charts"
        self._report_dir = root / "reports"
        self._metrics_dir = root / "metrics"
        self._log_dir = root / "logs"
        for d in [self._csv_dir, self._chart_dir, self._report_dir,
                  self._metrics_dir, self._log_dir]:
            d.mkdir(parents=True, exist_ok=True)

        # Logger
        global _LOG
        _LOG = setup_runtime_logger(self._log_dir, verbose)
        self._log = _LOG

        # Components
        self._exporter = CsvExporter(self._csv_dir)
        self._chart_gen = ChartGenerator(self._chart_dir)
        self._report_gen = ReportGenerator(self._report_dir)
        self._monitor = MetricsMonitor(self._metrics_dir)

        # Runtime
        self._runtime: TradingRuntime | None = None
        self._market_data: SyntheticMarketDataService | None = None
        self._running = False

        # Tracking state
        self._total_candles = 0
        self._total_signals = 0
        self._total_trades = 0
        self._rejected_trades = 0
        self._latencies: list[float] = []
        self._candles_by_symbol: dict[str, list[OHLCV]] = {}
        self._orders_for_charts: list[dict[str, Any]] = []
        self._signals_for_charts: list[dict[str, Any]] = []
        self._positions_for_charts: list[dict[str, Any]] = []
        self._portfolio_history: list[dict[str, Any]] = []
        self._equity_curve: list[dict[str, Any]] = []

    # ── Config ────────────────────────────────────────────────────

    @staticmethod
    def _load_config(path: str | None) -> dict[str, Any]:
        if not path:
            path = str(_REPO_ROOT / "configs" / "runtime_demo.yaml")
        try:
            import yaml
            with open(path) as f:
                return yaml.safe_load(f) or {}
        except FileNotFoundError:
            _LOG.warning("Config %s not found — using defaults", path)
            return {}
        except ImportError:
            _LOG.warning("yaml not available — using defaults")
            return {}
        except Exception as exc:
            _LOG.warning("Error loading config %s: %s — using defaults", path, exc)
            return {}

    # ── Properties ────────────────────────────────────────────────

    @property
    def is_running(self) -> bool:
        return self._running

    def stop(self) -> None:
        """Signal the run loop to stop."""
        self._running = False

    # ── Run ───────────────────────────────────────────────────────

    async def run(self) -> int:
        """Run the full demo. Returns exit code."""
        self._report_gen.set_start(time.time())
        self._running = True

        symbols = self._get_symbols()
        exchange = self._get_exchange()
        timeframe = self._get_timeframe()
        tick_interval = self._get_refresh_seconds()

        self._log.info("=" * 55)
        self._log.info("RUNTIME DEMO STARTING")
        self._log.info("  Duration:  %d min", self._duration_minutes)
        self._log.info("  Exchange:  %s", exchange)
        self._log.info("  Symbols:   %s", ", ".join(symbols))
        self._log.info("  Timeframe: %s", timeframe)
        self._log.info("  Tick:      %ds", tick_interval)
        self._log.info("=" * 55)

        # 1. Load plugins
        self._log.info("Loading plugins...")
        n_indicators = load_all_indicators()
        n_strategies = load_all_strategies()
        self._log.info("  Registered indicators: %d", n_indicators)
        self._log.info("  Registered strategies: %d", n_strategies)

        # Log plugin names
        from crypto_trader.application.indicators.registry import get_indicator_registry
        from crypto_trader.application.strategy.registry import get_strategy_registry
        ind_names = get_indicator_registry().list()
        strat_names = get_strategy_registry().list()
        self._log.info("  Indicator list: %s", ind_names)
        self._log.info("  Strategy list:  %s", strat_names)

        # 2. Create synthetic market data
        self._market_data = SyntheticMarketDataService(seed=42)
        self._candles_by_symbol = {s: [] for s in symbols}

        # 3. Build runtime config
        rt_cfg = RuntimeConfig(
            environment="paper",
            exchanges=(exchange,),
            symbols=symbols,
            timeframes=(timeframe,),
            tick_interval_seconds=999.0,  # manual ticks
        )

        # 4. Start runtime
        self._log.info("Starting TradingRuntime...")
        rt = TradingRuntime(rt_cfg)
        self._runtime = rt
        await rt.start(market_data=self._market_data)
        self._log.info("Runtime started")

        # 5. Main tick loop
        start_wall = time.monotonic()
        duration_seconds = self._duration_minutes * 60
        tick = 0
        last_monitor_ts = 0.0
        pipeline_latencies: list[float] = []

        try:
            while self._running:
                elapsed = time.monotonic() - start_wall
                if elapsed >= duration_seconds:
                    self._log.info("Duration reached — auto-shutdown")
                    break

                tick += 1
                self._log.info("[Tick %d] %.1fs / %ds", tick, elapsed, duration_seconds)

                for symbol in symbols:
                    tick_start = time.monotonic()
                    try:
                        if rt.pipeline is None:
                            self._log.warning("Pipeline not ready — skipping tick")
                            continue

                        result = await rt.pipeline.run_tick(
                            exchange, symbol, timeframe,
                        )
                        await self._process_tick_result(
                            symbol, result, tick, tick_start,
                        )
                    except Exception as exc:
                        self._log.warning("Tick error %s: %s", symbol, exc)

                # Monitoring tick — every 60s
                now = time.monotonic()
                if now - last_monitor_ts >= 60.0:
                    self._run_monitor_tick(
                        pipeline_latencies=pipeline_latencies,
                    )
                    last_monitor_ts = now

                # Check for cancellation
                if not self._running:
                    break

                # Sleep between ticks
                await asyncio.sleep(tick_interval)

        except asyncio.CancelledError:
            self._log.info("Runtime cancelled")
        except KeyboardInterrupt:
            self._log.info("KeyboardInterrupt — shutting down gracefully")
        finally:
            result = await self._shutdown()
            return result

        return {"exit_code": 0, "total_candles": self._total_candles, "total_signals": self._total_signals, "total_trades": self._total_trades}

    # ── Tick processing ───────────────────────────────────────────

    async def _process_tick_result(
        self,
        symbol: str,
        result: dict[str, Any],
        tick: int,
        tick_start: float,
    ) -> None:
        """Process a single pipeline tick result."""
        stages = result.get("stages", {})

        # Latency
        latency = result.get("latency_ms", 0)
        self._latencies.append(float(latency))
        self._log.info("  %s latency: %.1fms", symbol, latency)

        # Market data stage
        md = stages.get("market_data", {})
        candle_count = md.get("ohlcv_count", 0)
        self._total_candles += candle_count

        # Indicator values
        ind = stages.get("indicators", {})
        ind_count = ind.get("count", 0)

        # Strategy stage
        strat = stages.get("strategy", {})
        n_signals = strat.get("signals", 0)
        if n_signals > 0:
            self._total_signals += n_signals
            self._log.info("  %s: %d signal(s)", symbol, n_signals)

        # Risk stage
        risk = stages.get("risk", {})
        n_approved = risk.get("approved", 0)
        n_rejected = risk.get("rejected", 0)
        self._rejected_trades += n_rejected
        if n_rejected > 0:
            self._log.info("  %s: %d rejected by risk", symbol, n_rejected)

        # Execution stage
        exec_st = stages.get("execution", {})
        n_orders = exec_st.get("orders", 0)
        self._total_trades += n_orders
        if n_orders > 0:
            self._log.info("  %s: %d order(s) placed", symbol, n_orders)

        # Portfolio stage
        pf = stages.get("portfolio", {})
        eq_str = pf.get("total_equity", "N/A")
        try:
            eq_val = float(eq_str) if eq_str != "N/A" else 0.0
        except (ValueError, TypeError):
            eq_val = 0.0

        # Store candle data for charting
        try:
            ohlcv = self._market_data and (
                await self._market_data.get_ohlcv(
                    result.get("exchange", ""),
                    symbol,
                    result.get("timeframe", "1m"),
                    limit=100,
                )
            )
            if ohlcv:
                self._candles_by_symbol[symbol] = list(ohlcv)
        except Exception:
            pass

        # Track for CSV
        now_str = datetime.now(timezone.utc).isoformat()
        self._equity_curve.append({
            "timestamp": now_str,
            "total_equity": eq_val,
            "free_balance": eq_val,
            "used_margin": 0.0,
            "unrealized_pnl": 0.0,
        })
        self._portfolio_history.append({
            "timestamp": now_str,
            "symbol": symbol,
            "side": "",
            "quantity": 0.0,
            "entry_price": 0.0,
            "current_price": 0.0,
            "unrealized_pnl": 0.0,
            "realized_pnl": 0.0,
        })

        # Record indicator values
        if ind_count > 0:
            self._exporter.add_indicator(
                timestamp=now_str,
                symbol=symbol,
                indicator_name="all",
                value=ind_count,
            )

        # Log summary every 10 ticks
        if tick % 10 == 0:
            self._log.info(
                "  Summary — candles: %d, signals: %d, trades: %d, rejected: %d",
                self._total_candles, self._total_signals,
                self._total_trades, self._rejected_trades,
            )

    # ── Monitoring ────────────────────────────────────────────────

    def _run_monitor_tick(
        self,
        pipeline_latencies: list[float] | None = None,
    ) -> None:
        """Capture and log performance metrics."""
        avg_lat = (
            sum(self._latencies) / len(self._latencies)
            if self._latencies else 0.0
        )
        snap = self._monitor.snapshot(
            pipeline_latency_ms=avg_lat,
        )
        self._log.info(
            "[MONITOR] CPU: %.1f%% | RAM: %.1f MB | Latency: %.1fms | "
            "Signals: %d | Trades: %d",
            snap.get("cpu_percent", 0),
            snap.get("memory_mb", 0),
            snap.get("pipeline_latency_ms", 0),
            self._total_signals,
            self._total_trades,
        )

    # ── Shutdown ──────────────────────────────────────────────────

    async def _shutdown(self) -> int:
        """Graceful shutdown — save everything, generate reports."""
        self._log.info("=" * 55)
        self._log.info("SHUTTING DOWN")
        self._running = False
        self._report_gen.set_end(time.time())

        try:
            # 1. Stop runtime
            if self._runtime:
                try:
                    await self._runtime.stop()
                    self._log.info("Runtime stopped")
                except Exception as exc:
                    self._log.warning("Runtime stop error: %s", exc)

            # 2. Flush persistence
            if self._runtime and self._runtime.bootstrapper:
                try:
                    pm = self._runtime.bootstrapper.execution_engine.position_manager
                    positions = pm.get_all_positions()
                    self._log.info("Open positions: %d", len(positions))
                except Exception:
                    pass

            # 3. Export CSVs
            self._log.info("Exporting CSV data...")
            self._flush_csv_data()
            csv_files = self._exporter.flush_all()

            # 4. Generate charts
            chart_files: list[str] = []
            try:
                chart_files = self._chart_gen.generate_all(
                    equity_curve=self._equity_curve,
                    signals=self._signals_for_charts,
                    orders=self._orders_for_charts,
                    positions=self._positions_for_charts,
                    portfolio_history=self._portfolio_history,
                    indicator_values=[],
                )
                # Per-symbol charts
                for symbol, candles in self._candles_by_symbol.items():
                    cf = self._chart_gen.generate_symbol_chart(
                        symbol, candles, self._orders_for_charts,
                    )
                    if cf:
                        chart_files.append(cf)
                self._log.info("Charts generated: %d", len(chart_files))
            except Exception as exc:
                self._log.warning("Chart generation error: %s", exc)

            # 5. Save metrics
            metrics_path = self._monitor.flush_json()

            # 6. Build stats and generate reports
            stats = self._build_stats()

            md_path = self._report_gen.generate_summary(
                stats, csv_files, chart_files,
            )
            json_path = self._report_gen.generate_performance_json(stats)

            self._log.info("Reports: %s, %s", md_path, json_path)

            # 7. Close all connections
            self._log.info("All connections closed")

        except Exception as exc:
            self._log.error("Shutdown error: %s", exc)
            return 1

        self._log.info("=" * 55)
        self._log.info("RUNTIME DEMO COMPLETE")
        self._log.info("  Signals: %d | Trades: %d | Rejected: %d",
                       self._total_signals, self._total_trades,
                       self._rejected_trades)
        self._log.info("=" * 55)

        # Print summary to stdout
        elapsed = (self._report_gen._end_time - self._report_gen._start_time) / 60
        print(f"\n{'=' * 55}")
        print(f"  RUNTIME DEMO FINISHED — {elapsed:.1f} min")
        print(f"  Signals: {self._total_signals}")
        print(f"  Trades:  {self._total_trades}")
        print(f"  Rejected: {self._rejected_trades}")
        print(f"  Reports: {md_path}")
        print(f"{'=' * 55}\n")

        return {"exit_code": 0, "total_candles": self._total_candles, "total_signals": self._total_signals, "total_trades": self._total_trades}

    # ── CSV flush ─────────────────────────────────────────────────

    def _flush_csv_data(self) -> None:
        """Write all tracked data to CSV exporter rows."""
        for row in self._equity_curve:
            self._exporter.add_equity(**row)
        for row in self._portfolio_history:
            self._exporter.add_portfolio(**row)
        for row in self._signals_for_charts:
            self._exporter.add_signal(**row)
        for row in self._orders_for_charts:
            self._exporter.add_order(**row)
        for row in self._positions_for_charts:
            self._exporter.add_position(**row)

    # ── Stats ─────────────────────────────────────────────────────

    def _build_stats(self) -> dict[str, Any]:
        """Aggregate run statistics."""
        avg_lat = (
            sum(self._latencies) / len(self._latencies)
            if self._latencies else 0.0
        )
        sorted_lats = sorted(self._latencies)
        n = len(sorted_lats)
        p95 = sorted_lats[int(n * 0.95)] if n > 0 else 0.0
        p99 = sorted_lats[int(n * 0.99)] if n > 0 else 0.0

        # Strategies active count from registry
        try:
            from crypto_trader.application.strategy.registry import get_strategy_registry
            strategies_active = len(get_strategy_registry().list())
        except Exception:
            strategies_active = 0

        # Portfolio value from latest equity
        portfolio_value = (
            self._equity_curve[-1].get("total_equity", 0)
            if self._equity_curve else 0
        )

        # PnL from first to last equity
        initial = (
            self._equity_curve[0].get("total_equity", 0)
            if self._equity_curve else 0
        )
        pnl = portfolio_value - initial

        # Rates
        duration_s = (
            self._report_gen._end_time - self._report_gen._start_time
        ) or 1.0
        trades_per_sec = self._total_trades / duration_s
        signals_per_sec = self._total_signals / duration_s
        events_per_sec = (self._total_signals + self._total_trades) / duration_s

        # Peak memory
        peak_mem = max(
            (s.get("memory_mb", 0) for s in self._monitor.snapshots),
            default=0.0,
        )
        avg_cpu = (
            sum(s.get("cpu_percent", 0) for s in self._monitor.snapshots)
            / max(len(self._monitor.snapshots), 1)
        )

        return {
            "duration_minutes": self._duration_minutes,
            "total_candles": self._total_candles,
            "strategies_active": strategies_active,
            "total_signals": self._total_signals,
            "total_trades": self._total_trades,
            "rejected_trades": self._rejected_trades,
            "open_positions": 0,
            "closed_positions": 0,
            "win_rate": "—",
            "profit_factor": "—",
            "max_drawdown": "—",
            "largest_winner": "—",
            "largest_loser": "—",
            "avg_holding_time": "—",
            "portfolio_value": round(portfolio_value, 2),
            "total_pnl": round(pnl, 2),
            "avg_latency_ms": round(avg_lat, 2),
            "peak_latency_ms": round(max(self._latencies), 2) if self._latencies else 0,
            "p95_latency_ms": round(p95, 2),
            "p99_latency_ms": round(p99, 2),
            "peak_memory_mb": round(peak_mem, 1),
            "avg_cpu_pct": round(avg_cpu, 1),
            "trades_per_sec": round(trades_per_sec, 4),
            "signals_per_sec": round(signals_per_sec, 4),
            "events_per_sec": round(events_per_sec, 4),
        }

    # ── Helpers ───────────────────────────────────────────────────

    def _get_symbols(self) -> tuple[str, ...]:
        rt = self._raw_config.get("runtime", {})
        syms = rt.get("symbols")
        if syms:
            return tuple(syms)
        return ("BTC/USDT", "ETH/USDT", "SOL/USDT")

    def _get_exchange(self) -> str:
        rt = self._raw_config.get("runtime", {})
        return rt.get("exchange", "toobit")

    def _get_timeframe(self) -> str:
        rt = self._raw_config.get("runtime", {})
        return rt.get("timeframe", "1m")

    def _get_refresh_seconds(self) -> int:
        rt = self._raw_config.get("runtime", {}) if self._raw_config else {}
        return rt.get("indicator_refresh", self._tick_interval)


# ═══════════════════════════════════════════════════════════════════
# CLI Entry Point
# ═══════════════════════════════════════════════════════════════════


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(
        description="Runtime Demo — 1-hour paper trading pipeline",
    )
    p.add_argument(
        "--config", "-c",
        default=None,
        help="Path to YAML config file (default: configs/runtime_demo.yaml)",
    )
    p.add_argument(
        "--duration", "-d",
        type=int,
        default=None,
        help="Duration in minutes (overrides config)",
    )
    p.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable DEBUG logging",
    )
    return p.parse_args(argv)


async def main(argv: list[str] | None = None) -> int:
    """Async entry point."""
    args = parse_args(argv)

    duration = args.duration
    if duration is None:
        # Try from config
        try:
            import yaml
            config_path = args.config or str(_REPO_ROOT / "configs" / "runtime_demo.yaml")
            with open(config_path) as f:
                raw = yaml.safe_load(f) or {}
            duration = raw.get("runtime", {}).get("duration_minutes", 60)
        except Exception:
            duration = 60

    demo = DemoRuntime(
        config_path=args.config,
        duration_minutes=duration,
        verbose=args.verbose,
    )
    return await demo.run()


def entry_point() -> int:
    """Synchronous entry point for CLI."""
    asyncio.run(main())


if __name__ == "__main__":
    sys.exit(entry_point())
