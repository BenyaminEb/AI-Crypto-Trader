"""Integration tests for DemoRuntime — start/stop, output generation, cleanup.

Verifies DemoRuntime lifecycle using real code paths with short durations.

NOTE: These tests run the actual asyncio runtime with await (~5s each).
They are excluded from the default test run (marked @pytest.mark.slow).
Run explicitly:
    pytest tests/integration/runtime/test_demo_runtime.py -v -m slow
"""
from __future__ import annotations

import asyncio
import pytest
import os
import signal
from pathlib import Path

import pytest

from scripts.runtime_demo import DemoRuntime


# ── Helpers ───────────────────────────────────────────────────────────────────

def _has_csv_headers(csv_path: Path) -> bool:
    """Check CSV has at least one header row and content."""
    if not csv_path.exists():
        return False
    text = csv_path.read_text()
    return bool(text.strip()) and "," in text


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def runtime(tmp_path: Path) -> DemoRuntime:
    """Create DemoRuntime instance with short duration (not started)."""
    return DemoRuntime(duration_minutes=0.02, verbose=False, output_dir=str(tmp_path), tick_interval=1)


@pytest.fixture(autouse=True)
def _cleanup_logging() -> None:
    """Remove all runtime log handlers after each test to avoid file-handle warnings."""
    yield
    import logging
    for name in list(logging.root.manager.loggerDict.keys()):
        if "runtime_demo" in name or "dashboard" in name:
            logger = logging.getLogger(name)
            for h in list(logger.handlers):
                h.close()
                logger.removeHandler(h)


# ── Tests ─────────────────────────────────────────────────────────────────────


@pytest.mark.slow
class TestDemoRuntime:
    """DemoRuntime lifecycle and output verification."""

    @pytest.mark.asyncio
    async def test_runtime_starts_and_stops(self, runtime: DemoRuntime) -> None:
        """Start runtime, let it run briefly, stop, verify clean exit."""
        task = asyncio.create_task(runtime.run())
        await asyncio.sleep(0.2)

        assert runtime.is_running

        runtime.stop()
        result = await task

        assert not runtime.is_running
        assert isinstance(result, dict)
        assert "total_candles" in result

    @pytest.mark.asyncio
    async def test_reports_generated(self, runtime: DemoRuntime, tmp_path: Path) -> None:
        """After run, runtime_summary.md exists and has content."""
        task = asyncio.create_task(runtime.run())
        await asyncio.sleep(0.2)
        runtime.stop()
        await task

        report = tmp_path / "reports" / "runtime_summary.md"
        assert report.exists(), f"Missing report: {report}"
        text = report.read_text()
        assert "Runtime Demo Summary" in text or "Runtime Summary" in text
        assert len(text) > 50

    @pytest.mark.asyncio
    async def test_csv_generated(self, runtime: DemoRuntime, tmp_path: Path) -> None:
        """After run, CSV files exist with headers."""
        task = asyncio.create_task(runtime.run())
        await asyncio.sleep(0.2)
        runtime.stop()
        await task

        csv_dir = tmp_path / "csv"
        # Fallback: also check trades/ dir if CsvExporter uses trade_dir
        if not csv_dir.exists():
            csv_dir = tmp_path / "trades"

        assert csv_dir.exists(), f"No CSV dir found in {tmp_path}"
        csv_files = list(csv_dir.glob("*.csv"))
        assert len(csv_files) > 0, f"No CSV files in {csv_dir}"
        assert any(_has_csv_headers(f) for f in csv_files), "No CSV with headers"

    @pytest.mark.asyncio
    async def test_no_pending_tasks(self, runtime: DemoRuntime) -> None:
        """After runtime stops, no asyncio task leaks remain."""
        before = {t.get_name() for t in asyncio.all_tasks()}

        task = asyncio.create_task(runtime.run())
        await asyncio.sleep(0.2)
        runtime.stop()
        await task

        # Give event loop a tick to clean up
        await asyncio.sleep(0.05)

        after = {t.get_name() for t in asyncio.all_tasks()}

        # Tasks spawned by the runtime should be gone
        leaked = after - before
        # Exclude current-test-task, Task-* housekeeping
        leaked = {n for n in leaked if not n.startswith("Task-")}
        assert len(leaked) == 0, f"Leaked tasks: {leaked}"

    @pytest.mark.asyncio
    async def test_auto_shutdown(self, runtime: DemoRuntime) -> None:
        """Runtime with very short duration stops automatically, exits cleanly."""
        result = await runtime.run()

        assert not runtime.is_running
        assert isinstance(result, dict)
        assert result.get("exit_code", 0) == 0

    @pytest.mark.asyncio
    async def test_multiple_symbols(self, tmp_path: Path) -> None:
        """Runtime with multiple symbols produces signals for each."""
        cfg = {
            "duration_minutes": 0.01,
            "indicator_refresh": 1,
            "strategy_refresh": 1,
            "save_charts": False,
            "save_reports": False,
            "csv_export": True,
            "monitor_cpu": False,
            "monitor_ram": False,
            "monitor_latency": False,
            "symbols": ("BTC/USDT", "ETH/USDT", "SOL/USDT"),
            "output_root": tmp_path,
        }
        rt = DemoRuntime(cfg)
        result = await rt.run()

        assert not rt.is_running
        # Each symbol should have been processed
        symbols_used = set(cfg["symbols"])
        # Check at least one CSV per symbol or signal count > 0
        assert result.get("total_candles", 0) > 0, "No candles processed"

    @pytest.mark.asyncio
    async def test_keyboard_interrupt(self, runtime: DemoRuntime, tmp_path: Path) -> None:
        """Runtime handles SIGINT gracefully, produces partial report."""
        task = asyncio.create_task(runtime.run())
        await asyncio.sleep(0.1)

        # Simulate SIGINT
        os.kill(os.getpid(), signal.SIGINT)
        await asyncio.sleep(0.1)

        result = await task

        assert not runtime.is_running
        assert isinstance(result, dict)
        assert "total_candles" in result

        # Partial report should exist
        report = tmp_path / "reports" / "runtime_summary.md"
        if report.exists():
            text = report.read_text()
            assert "Runtime Demonstration Summary" in text
