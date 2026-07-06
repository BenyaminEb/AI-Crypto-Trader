"""Scheduler entry point.

Runs background tasks using APScheduler with async support.
This is the entry point for the worker container.
"""

from __future__ import annotations

import asyncio
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from crypto_trader.config.settings import get_settings
from crypto_trader.infrastructure.database.engine import close_engine, create_engine
from crypto_trader.infrastructure.logging.logger import setup_logging

logger = logging.getLogger("crypto_trader.scheduler")


async def heartbeat_job() -> None:
    """Periodic heartbeat to verify scheduler is alive."""
    logger.debug("Scheduler heartbeat")


async def refresh_market_data_job() -> None:
    """Periodic market data refresh."""
    logger.debug("Market data refresh tick")


async def risk_assessment_job() -> None:
    """Periodic risk assessment."""
    logger.debug("Risk assessment tick")


def main() -> None:
    """Start the scheduler and run forever."""
    settings = get_settings()
    setup_logging(env=settings.APP_ENV, log_level=settings.log_level)

    if not settings.SCHEDULER_ENABLED:
        logger.info("Scheduler is disabled. Exiting.")
        return

    # Initialize database engine
    create_engine()

    scheduler = AsyncIOScheduler(timezone=settings.SCHEDULER_TIMEZONE)

    # Register jobs
    scheduler.add_job(
        heartbeat_job,
        IntervalTrigger(seconds=settings.SCHEDULER_HEARTBEAT_INTERVAL),
        id="heartbeat",
        name="Heartbeat",
        replace_existing=True,
    )

    scheduler.add_job(
        refresh_market_data_job,
        IntervalTrigger(seconds=settings.SCHEDULER_MARKET_DATA_INTERVAL),
        id="refresh_market_data",
        name="Refresh Market Data",
        replace_existing=True,
    )

    scheduler.add_job(
        risk_assessment_job,
        IntervalTrigger(seconds=300),  # Every 5 minutes
        id="risk_assessment",
        name="Risk Assessment",
        replace_existing=True,
    )

    logger.info(
        "Scheduler started with %d jobs",
        len(scheduler.get_jobs()),
    )

    try:
        scheduler.start()
        asyncio.get_event_loop().run_forever()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler shutting down...")
        scheduler.shutdown(wait=False)
    finally:
        asyncio.run(close_engine())
        logger.info("Scheduler stopped.")


if __name__ == "__main__":
    main()
