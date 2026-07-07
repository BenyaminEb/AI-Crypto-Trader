"""TradingRuntime — top-level asyncio runtime.

Runs the full system: start → loop → stop.
Supports pause/resume. Composes all subsystems.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from crypto_trader.application.integration.bootstrap import Bootstrapper
from crypto_trader.application.integration.config import RuntimeConfig
from crypto_trader.application.integration.context import RuntimeContext
from crypto_trader.application.integration.health import RuntimeHealth
from crypto_trader.application.integration.pipeline import TradingPipeline
from crypto_trader.application.integration.report import RuntimeReport
from crypto_trader.application.integration.scheduler import RuntimeScheduler
from crypto_trader.application.integration.shutdown import GracefulShutdown

logger = logging.getLogger("crypto_trader.integration.runtime")


class TradingRuntime:
    """Top-level runtime — owns lifecycle of the whole trading system.

    Usage:
        runtime = TradingRuntime(config)
        await runtime.start()
        # ... runs until stop() or signal
        await runtime.stop()
        report = runtime.report()
    """

    def __init__(self, config: RuntimeConfig | None = None) -> None:
        self._config = config or RuntimeConfig()
        self._bootstrapper: Bootstrapper | None = None
        self._running = False
        self._paused = False

    # ── Properties ──────────────────────────────────────────────

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def is_paused(self) -> bool:
        return self._paused

    @property
    def config(self) -> RuntimeConfig:
        return self._config

    @property
    def bootstrapper(self) -> Bootstrapper | None:
        return self._bootstrapper

    @property
    def context(self) -> RuntimeContext | None:
        if self._bootstrapper:
            return self._bootstrapper.context
        return None

    @property
    def health(self) -> RuntimeHealth | None:
        if self._bootstrapper:
            return self._bootstrapper.health
        return None

    @property
    def pipeline(self) -> TradingPipeline | None:
        if self._bootstrapper:
            return self._bootstrapper.pipeline
        return None

    @property
    def scheduler(self) -> RuntimeScheduler | None:
        if self._bootstrapper:
            return self._bootstrapper.scheduler
        return None

    # ── Lifecycle ───────────────────────────────────────────────

    async def start(
        self,
        market_data: Any = None,
    ) -> dict[str, Any]:
        """Start the runtime — bootstrap, validate, run scheduler.

        Args:
            market_data: Optional pre-built MarketDataService.
        """
        logger.info(
            "Starting runtime (env=%s)", self._config.environment
        )

        # 1. Bootstrap
        boot = Bootstrapper()
        boot.create_all(self._config, market_data=market_data)
        self._bootstrapper = boot

        # 2. Validate
        checks = await boot.validate()
        failed = [c for c in checks if not c.get("ok")]
        if failed:
            for c in failed:
                logger.error("Startup check failed: %s", c)
            raise RuntimeError(
                f"Startup validation failed: {len(failed)} check(s)"
            )

        # 3. Set context
        if boot.context:
            boot.context.started_at = datetime.now(timezone.utc)

        if boot.report:
            boot.report.start()

        # 4. Start scheduler
        if boot.scheduler:
            await boot.scheduler.start()

        self._running = True
        self._paused = False

        logger.info("Runtime started successfully")
        return {
            "status": "started",
            "environment": self._config.environment,
            "symbols": list(self._config.symbols),
            "exchanges": list(self._config.exchanges),
        }

    async def stop(self) -> dict[str, Any]:
        """Stop the runtime gracefully."""
        logger.info("Stopping runtime...")
        self._running = False

        # 1. Stop scheduler
        if self._bootstrapper and self._bootstrapper.scheduler:
            await self._bootstrapper.scheduler.stop()

        # 2. Graceful shutdown
        if self._bootstrapper and self._bootstrapper.shutdown:
            results = await self._bootstrapper.shutdown.shutdown()

        # 3. Final report
        if self._bootstrapper and self._bootstrapper.report:
            self._bootstrapper.report.finish()

        # 4. Update context
        if self._bootstrapper and self._bootstrapper.context:
            ctx = self._bootstrapper.context
            ctx.last_tick_at = datetime.now(timezone.utc)
            if ctx.started_at:
                ctx.uptime_seconds = (
                    datetime.now(timezone.utc) - ctx.started_at
                ).total_seconds()

        report_data = self.generate_report()
        logger.info("Runtime stopped")

        return {
            "status": "stopped",
            "uptime_seconds": report_data.get("runtime_seconds", 0),
            "total_ticks": report_data.get("total_ticks", 0),
        }

    async def pause(self) -> None:
        """Pause the scheduler — market data continues."""
        if self._paused:
            return
        self._paused = True
        if self._bootstrapper and self._bootstrapper.scheduler:
            await self._bootstrapper.scheduler.stop()
        logger.info("Runtime paused")

    async def resume(self) -> None:
        """Resume the scheduler."""
        if not self._paused:
            return
        self._paused = False
        if self._bootstrapper and self._bootstrapper.scheduler:
            await self._bootstrapper.scheduler.start()
        logger.info("Runtime resumed")

    # ── Reporting ───────────────────────────────────────────────

    def generate_report(self) -> dict[str, Any]:
        """Generate runtime report."""
        if self._bootstrapper and self._bootstrapper.report:
            ctx = self._bootstrapper.context or RuntimeContext()
            return self._bootstrapper.report.generate(ctx)
        return {}

    def status(self) -> dict[str, Any]:
        """Current runtime status snapshot."""
        return {
            "running": self._running,
            "paused": self._paused,
            "environment": self._config.environment,
            "health": self.health.snapshot() if self.health else {},
            "context": self.context.to_dict() if self.context else {},
        }
