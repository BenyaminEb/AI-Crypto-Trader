"""Integration layer — wires all engines into one end-to-end pipeline.

Reuses every existing class. No duplicated business logic.
"""
from __future__ import annotations

from crypto_trader.application.integration.bootstrap import Bootstrapper
from crypto_trader.application.integration.config import RuntimeConfig
from crypto_trader.application.integration.context import RuntimeContext
from crypto_trader.application.integration.health import RuntimeHealth
from crypto_trader.application.integration.pipeline import TradingPipeline
from crypto_trader.application.integration.report import RuntimeReport
from crypto_trader.application.integration.runtime import TradingRuntime
from crypto_trader.application.integration.scheduler import RuntimeScheduler
from crypto_trader.application.integration.shutdown import GracefulShutdown
from crypto_trader.application.integration.startup import StartupValidator

__all__ = [
    "Bootstrapper",
    "GracefulShutdown",
    "RuntimeConfig",
    "RuntimeContext",
    "RuntimeHealth",
    "RuntimeReport",
    "RuntimeScheduler",
    "StartupValidator",
    "TradingPipeline",
    "TradingRuntime",
]
