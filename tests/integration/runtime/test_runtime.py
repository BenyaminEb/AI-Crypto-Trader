"""Integration tests for runtime lifecycle — startup, shutdown, pause/resume.

Tests bootstrapper, RuntimeConfig, RuntimeContext, RuntimeHealth,
GracefulShutdown, and TradingRuntime lifecycle.
"""
from __future__ import annotations

import asyncio
from decimal import Decimal

import pytest

from crypto_trader.application.integration import (
    Bootstrapper,
    GracefulShutdown,
    RuntimeConfig,
    RuntimeContext,
    RuntimeHealth,
    RuntimeScheduler,
    StartupValidator,
    TradingPipeline,
    TradingRuntime,
)

from unittest.mock import AsyncMock, MagicMock


def _make_mock_market_data() -> MagicMock:
    """Create a mock MarketDataService for testing."""
    from crypto_trader.domain.market.models.models import Ticker
    md = MagicMock()
    md.get_latest_ticker = AsyncMock(return_value=None)
    md.get_ohlcv = AsyncMock(return_value=[])
    return md


class TestRuntimeConfig:
    def test_defaults(self) -> None:
        cfg = RuntimeConfig()
        assert cfg.node_id == "trading-node-1"
        assert cfg.environment == "paper"
        assert "BTC/USDT" in cfg.symbols
        assert cfg.initial_capital == Decimal("100000")
        assert cfg.tick_interval_seconds == 60.0

    def test_frozen(self) -> None:
        cfg = RuntimeConfig()
        with pytest.raises(AttributeError):
            cfg.node_id = "other"  # type: ignore[misc]

    def test_custom_values(self) -> None:
        cfg = RuntimeConfig(
            node_id="custom-node",
            environment="sandbox",
            symbols=("ETH/USDT",),
            exchanges=("mexc",),
        )
        assert cfg.node_id == "custom-node"
        assert cfg.environment == "sandbox"
        assert cfg.symbols == ("ETH/USDT",)
        assert cfg.exchanges == ("mexc",)


class TestRuntimeContext:
    def test_defaults(self) -> None:
        ctx = RuntimeContext()
        assert ctx.total_ticks == 0
        assert ctx.total_errors == 0
        assert ctx.uptime_seconds == 0.0

    def test_mutable(self) -> None:
        ctx = RuntimeContext()
        ctx.total_ticks = 42
        ctx.uptime_seconds = 120.0
        assert ctx.total_ticks == 42
        assert ctx.uptime_seconds == 120.0

    def test_to_dict(self) -> None:
        ctx = RuntimeContext(node_id="test", environment="paper")
        ctx.total_ticks = 5
        d = ctx.to_dict()
        assert d["node_id"] == "test"
        assert d["total_ticks"] == 5


class TestRuntimeHealth:
    def test_empty_is_unhealthy(self) -> None:
        h = RuntimeHealth()
        assert not h.is_healthy()

    def test_set_healthy(self) -> None:
        h = RuntimeHealth()
        h.set_healthy("engine")
        assert h.is_healthy()

    def test_unhealthy_component(self) -> None:
        h = RuntimeHealth()
        h.set_healthy("engine")
        h.set_unhealthy("exchange", "connection lost")
        assert not h.is_healthy()
        assert "exchange" in h.unhealthy_components()

    def test_snapshot(self) -> None:
        h = RuntimeHealth()
        h.set_healthy("engine")
        s = h.snapshot()
        assert s["healthy"] is True
        assert "engine" in s["components"]


class TestStartupValidator:
    def test_config_valid(self) -> None:
        h = RuntimeHealth()
        v = StartupValidator(h)
        cfg = RuntimeConfig()
        assert v.validate_config(cfg)

    def test_config_no_exchanges(self) -> None:
        h = RuntimeHealth()
        v = StartupValidator(h)
        cfg = RuntimeConfig(exchanges=())
        assert not v.validate_config(cfg)

    def test_config_no_symbols(self) -> None:
        h = RuntimeHealth()
        v = StartupValidator(h)
        cfg = RuntimeConfig(symbols=())
        assert not v.validate_config(cfg)

    def test_all_ok(self) -> None:
        h = RuntimeHealth()
        v = StartupValidator(h)
        cfg = RuntimeConfig()
        v.validate_config(cfg)
        assert v.all_ok()

    def test_exchange_validation(self) -> None:
        h = RuntimeHealth()
        v = StartupValidator(h)
        assert v.validate_exchange("toobit", object())
        assert not v.validate_exchange("bad", None)


class TestGracefulShutdown:
    def test_register_and_shutdown(self) -> None:
        gs = GracefulShutdown()
        results = asyncio.run(gs.shutdown())
        assert isinstance(results, dict)

    def test_shutdown_with_stop(self) -> None:
        gs = GracefulShutdown()
        class Stoppable:
            def stop(self) -> None:
                pass
        obj = Stoppable()
        gs.register("test", obj)
        results = asyncio.run(gs.shutdown())
        assert results["test"] == "stopped"

    def test_shutdown_with_close(self) -> None:
        gs = GracefulShutdown()
        class Closable:
            def close(self) -> None:
                pass
        obj = Closable()
        gs.register("test", obj)
        results = asyncio.run(gs.shutdown())
        assert results["test"] == "closed"


class TestRuntimeScheduler:
    @pytest.mark.asyncio
    async def test_start_stop(self) -> None:
        ticked = False
        async def tick() -> None:
            nonlocal ticked
            ticked = True

        sched = RuntimeScheduler(tick, interval_seconds=0.05)
        assert not sched.is_running

        await sched.start()
        assert sched.is_running

        await asyncio.sleep(0.1)
        await sched.stop()

        assert not sched.is_running
        assert ticked

    @pytest.mark.asyncio
    async def test_tick_count(self) -> None:
        count = 0
        async def tick() -> None:
            nonlocal count
            count += 1

        sched = RuntimeScheduler(tick, interval_seconds=0.05)
        await sched.start()
        await asyncio.sleep(0.12)
        await sched.stop()
        assert sched.tick_count >= 1

    @pytest.mark.asyncio
    async def test_error_handling(self) -> None:
        """Scheduler should keep running after tick error."""
        call_count = 0
        async def tick() -> None:
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise ValueError("tick error")

        sched = RuntimeScheduler(tick, interval_seconds=0.05)
        await sched.start()
        await asyncio.sleep(0.12)
        await sched.stop()
        assert sched.error_count >= 1


class TestBootstrapper:
    def test_create_all(self) -> None:
        boot = Bootstrapper()
        cfg = RuntimeConfig()
        boot.create_all(cfg, market_data=_make_mock_market_data())

        assert boot.config is not None
        assert boot.context is not None
        assert boot.health is not None
        assert boot.startup is not None
        assert boot.shutdown is not None
        assert boot.market_data is not None
        assert boot.indicator_engine is not None
        assert boot.strategy_engine is not None
        assert boot.risk_engine is not None
        assert boot.execution_engine is not None
        assert boot.paper_engine is not None
        assert boot.portfolio_engine is not None
        assert boot.pipeline is not None
        assert boot.scheduler is not None

    @pytest.mark.asyncio
    async def test_validate(self) -> None:
        boot = Bootstrapper()
        cfg = RuntimeConfig()
        boot.create_all(cfg, market_data=_make_mock_market_data())
        checks = await boot.validate()
        assert len(checks) > 0
        assert all(c.get("ok") for c in checks)


class TestTradingRuntime:
    @pytest.mark.asyncio
    async def test_start_stop(self) -> None:
        cfg = RuntimeConfig(
            tick_interval_seconds=999.0,  # prevent ticks during test
            symbols=("BTC/USDT",),
            exchanges=("toobit",),
        )
        rt = TradingRuntime(cfg)
        assert not rt.is_running

        result = await rt.start(market_data=_make_mock_market_data())
        assert result["status"] == "started"
        assert rt.is_running
        assert rt.bootstrapper is not None
        assert rt.context is not None

        stop_result = await rt.stop()
        assert stop_result["status"] == "stopped"
        assert not rt.is_running

    @pytest.mark.asyncio
    async def test_pause_resume(self) -> None:
        cfg = RuntimeConfig(tick_interval_seconds=999.0)
        rt = TradingRuntime(cfg)
        await rt.start(market_data=_make_mock_market_data())

        await rt.pause()
        assert rt.is_paused

        await rt.resume()
        assert not rt.is_paused

        await rt.stop()

    @pytest.mark.asyncio
    async def test_status(self) -> None:
        rt = TradingRuntime()
        await rt.start(market_data=_make_mock_market_data())
        status = rt.status()
        assert status["running"] is True
        assert "health" in status
        assert "context" in status
        await rt.stop()

    @pytest.mark.asyncio
    async def test_generate_report(self) -> None:
        rt = TradingRuntime()
        await rt.start(market_data=_make_mock_market_data())
        report = rt.generate_report()
        assert isinstance(report, dict)
        await rt.stop()
