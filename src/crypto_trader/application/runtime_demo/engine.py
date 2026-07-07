"""RuntimeDemoEngine — 1-hour paper trading demonstration.

Runs the full pipeline for each symbol at configured intervals.
Auto-shutdown after duration_minutes. Generates reports + charts + CSVs.
"""
from __future__ import annotations

import asyncio
import time
from decimal import Decimal
from typing import Any

from crypto_trader.application.indicators.loader import load_all_indicators
from crypto_trader.application.strategy.loader import load_all_strategies
from crypto_trader.application.integration import (
    RuntimeConfig,
    TradingRuntime,
)
from crypto_trader.application.runtime_demo.config import RuntimeDemoConfig
from crypto_trader.application.runtime_demo.logger import setup_demo_logger
from crypto_trader.application.runtime_demo.monitor import RuntimeMonitor
from crypto_trader.application.runtime_demo.exporter import CsvExporter
from crypto_trader.application.runtime_demo.charts import ChartGenerator
from crypto_trader.application.runtime_demo.reporter import RuntimeReporter


class RuntimeDemoEngine:
    """One-hour paper trading verification.

    NOT live trading. NOT production deployment.
    """

    def __init__(self, config: RuntimeDemoConfig | None = None) -> None:
        self._cfg = config or RuntimeDemoConfig.load()
        self._cfg.ensure_dirs()

        self._log = setup_demo_logger(self._cfg.log_dir)
        self._monitor = RuntimeMonitor(self._cfg.metrics_dir)
        self._exporter = CsvExporter(self._cfg.trade_dir)
        self._charts = ChartGenerator(self._cfg.chart_dir)
        self._reporter = RuntimeReporter(self._cfg.report_dir)

        self._runtime: TradingRuntime | None = None
        self._running = False

        # Internal state
        self._total_candles = 0
        self._total_signals = 0
        self._total_trades = 0
        self._rejected_trades = 0
        self._signals_by_strategy: dict[str, int] = {}
        self._trade_pnls: list[Decimal] = []
        self._equity_points: list[Decimal] = []
        self._portfolio_points: list[dict[str, Any]] = []
        self._signal_log: list[dict[str, Any]] = []
        self._buy_indices: dict[str, list[int]] = {}
        self._sell_indices: dict[str, list[int]] = {}
        self._trade_count = 0

    # ── Properties ──────────────────────────────────────────────

    @property
    def is_running(self) -> bool:
        return self._running

    # ── Lifecycle ───────────────────────────────────────────────

    async def run(self) -> dict[str, Any]:
        """Run the full demo. Returns summary data."""
        duration_seconds = self._cfg.duration_minutes * 60
        self._log.info("=" * 55)
        self._log.info("RUNTIME DEMO STARTING")
        self._log.info("  Duration: %d min (%d sec)", self._cfg.duration_minutes, duration_seconds)
        self._log.info("  Exchange: %s", self._cfg.exchange)
        self._log.info("  Symbols:  %s", ", ".join(self._cfg.symbols))
        self._log.info("  Timeframe: %s", self._cfg.timeframe)
        self._log.info("=" * 55)

        self._reporter.set_start(time.time())
        self._running = True

        # Load plugins
        self._log.info("Loading plugins...")
        ni = load_all_indicators()
        ns = load_all_strategies()
        self._log.info("  Indicators: %d", ni)
        self._log.info("  Strategies:  %d", ns)

        from crypto_trader.application.indicators.registry import get_indicator_registry
        from crypto_trader.application.strategy.registry import get_strategy_registry
        indicator_names = get_indicator_registry().list()
        strategy_names = get_strategy_registry().list()
        self._log.info("  Indicator list: %s", indicator_names)
        self._log.info("  Strategy list:  %s", strategy_names)

        # Build runtime with very short tick interval for active demo
        rt_cfg = RuntimeConfig(
            environment="paper",
            exchanges=(self._cfg.exchange,),
            symbols=self._cfg.symbols,
            timeframes=(self._cfg.timeframe,),
            tick_interval_seconds=999.0,  # manual ticks
        )
        rt = TradingRuntime(rt_cfg)
        self._runtime = rt

        # Start — without market_data, let pipeline handle None gracefully
        await rt.start(market_data=None)
        self._log.info("Runtime started")

        if rt.pipeline:
            rt.pipeline.on_complete(self._on_pipeline_complete)

        # Main loop — run pipeline every refresh interval
        start_wall = time.monotonic()
        tick = 0

        try:
            while self._running:
                elapsed = time.monotonic() - start_wall
                if elapsed >= duration_seconds:
                    self._log.info("Duration reached — shutting down")
                    break

                tick += 1
                self._log.info("[Tick %d] %.1fs elapsed", tick, elapsed)

                for symbol in self._cfg.symbols:
                    try:
                        result = await rt.pipeline.run_tick(
                            self._cfg.exchange, symbol, self._cfg.timeframe,
                        )
                        self._on_tick_result(symbol, result)
                    except Exception as e:
                        self._log.warning("Tick error %s: %s", symbol, e)

                # Performance sample
                sample = self._monitor.sample({
                    "tick": tick,
                    "open_positions": len(rt.bootstrapper.execution_engine.position_manager.get_all_positions()) if rt.bootstrapper else 0,
                })
                if tick % 5 == 0:
                    self._log.info(
                        "  CPU: %.1f%% | RAM: %.1f MB | Positions: %d",
                        sample.get("cpu_percent", 0),
                        sample.get("memory_mb", 0),
                        sample.get("open_positions", 0),
                    )

                # Sleep for indicator_refresh interval
                await asyncio.sleep(self._cfg.indicator_refresh)

        except asyncio.CancelledError:
            self._log.info("Runtime cancelled")
        finally:
            await self._shutdown()

        return self._build_summary()

    async def _shutdown(self) -> None:
        """Graceful shutdown — save everything."""
        self._log.info("Shutting down...")
        self._running = False

        if self._runtime:
            await self._runtime.stop()

        # Save data
        self._exporter.flush_all()
        self._monitor.save_csv()

        self._reporter.set_end(time.time())
        self._log.info("Runtime stopped. Generating reports...")

    # ── Pipeline hooks ──────────────────────────────────────────

    def _on_pipeline_complete(self, result: dict[str, Any]) -> None:
        """Called after each pipeline cycle."""
        pass  # handled in _on_tick_result

    def _on_tick_result(self, symbol: str, result: dict[str, Any]) -> None:
        """Process one pipeline tick result."""
        stages = result.get("stages", {})

        # Market data
        md = stages.get("market_data", {})
        self._total_candles += md.get("ohlcv_count", 0)

        # Signals
        strat = stages.get("strategy", {})
        n_signals = strat.get("signals", 0)
        if n_signals > 0:
            self._total_signals += n_signals

        # Risk
        risk = stages.get("risk", {})
        n_approved = risk.get("approved", 0)
        n_rejected = risk.get("rejected", 0)
        self._rejected_trades += n_rejected

        if n_approved > 0:
            self._log.info(
                "  %s: %d signals, %d approved, %d rejected",
                symbol, n_signals, n_approved, n_rejected,
            )

        # Execution
        exec_stage = stages.get("execution", {})
        n_orders = exec_stage.get("orders", 0)
        self._total_trades += n_orders

        # Track signal direction for charts
        if n_signals > 0:
            for sname in self._signals_by_strategy:
                pass  # strategies may not log individual signals here

        # Portfolio snapshot
        pf = stages.get("portfolio", {})
        eq_str = pf.get("total_equity", "0")
        try:
            eq = Decimal(str(eq_str)) if eq_str != "N/A" else Decimal("0")
            self._equity_points.append(eq)
            self._portfolio_points.append({
                "symbol": symbol,
                "total_equity": eq_str,
                "tick": len(self._equity_points),
            })
            self._exporter.record_equity({
                "tick": len(self._equity_points),
                "total_equity": eq_str,
            })
            self._exporter.record_portfolio({
                "tick": len(self._portfolio_points),
                "symbol": symbol,
                "total_equity": eq_str,
            })
        except Exception:
            pass

    # ── Report building ─────────────────────────────────────────

    def _build_summary(self) -> dict[str, Any]:
        """Aggregate all data into summary."""
        data: dict[str, Any] = {
            "duration_minutes": self._cfg.duration_minutes,
            "mode": "paper",
            "exchange": self._cfg.exchange,
            "symbols": list(self._cfg.symbols),
            "timeframe": self._cfg.timeframe,
            "total_candles": self._total_candles,
            "total_signals": self._total_signals,
            "total_trades": self._total_trades,
            "rejected_trades": self._rejected_trades,
            "signals_by_strategy": dict(self._signals_by_strategy),
            "trade_pnls": [str(p) for p in self._trade_pnls],
            "open_positions": 0,
            "closed_positions": 0,
            "total_pnl": "0",
            "win_rate": "0",
            "profit_factor": "0",
            "max_drawdown": "0",
            "sharpe": "0",
            "sortino": "0",
            "largest_winner": "0",
            "largest_loser": "0",
            "avg_holding_bars": "0",
            "charts": [],
            "csv_exports": [],
        }

        # Position info
        if self._runtime and self._runtime.bootstrapper:
            pm = self._runtime.bootstrapper.execution_engine.position_manager
            all_pos = pm.get_all_positions()
            data["open_positions"] = len([p for p in all_pos if p.close_time is None])
            data["closed_positions"] = len([p for p in all_pos if p.close_time is not None])

        # Performance metrics from monitor
        perf = self._monitor.summary()
        data["performance"] = {
            "avg_cpu_pct": perf.get("avg_cpu_pct", 0),
            "peak_cpu_pct": perf.get("peak_cpu_pct", 0),
            "peak_memory_mb": perf.get("peak_memory_mb", 0),
        }

        # Generate charts
        if self._cfg.save_charts:
            chart_files = self._charts.generate_all(
                equity_curve=self._equity_points,
                drawdowns=[],
                trade_results=self._trade_pnls,
                signal_timeline=self._signal_log,
                portfolio_values=self._portfolio_points,
            )
            data["charts"] = chart_files
            self._log.info("Charts generated: %d", len(chart_files))

            # Per-symbol trading charts
            for symbol in self._cfg.symbols:
                f = self._charts.generate_trading_chart(
                    symbol=symbol,
                    candles=[],
                    buys=self._buy_indices.get(symbol, []),
                    sells=self._sell_indices.get(symbol, []),
                )
                if f:
                    data["charts"].append(f)

        # CSV exports
        if self._cfg.csv_export:
            csv_files = [
                "signals.csv", "orders.csv", "fills.csv",
                "positions.csv", "equity_curve.csv",
                "portfolio_history.csv", "risk_events.csv",
                "indicator_values.csv",
            ]
            csv_paths = []
            for name in csv_files:
                p = self._cfg.trade_dir / name
                if p.exists():
                    csv_paths.append(str(p))
            data["csv_exports"] = csv_paths
            self._log.info("CSV exports: %d", len(csv_paths))

        # Generate report files
        if self._cfg.save_reports:
            md_path = self._reporter.generate_summary_md(data)
            json_path = self._reporter.generate_performance_json(data)
            self._log.info("Reports: %s , %s", md_path, json_path)
            data["summary_md"] = md_path
            data["performance_json"] = json_path

        self._log.info("=" * 55)
        self._log.info("RUNTIME DEMO COMPLETE")
        self._log.info("  Signals: %d | Trades: %d | Rejected: %d",
                       self._total_signals, self._total_trades, self._rejected_trades)
        self._log.info("=" * 55)

        return data
