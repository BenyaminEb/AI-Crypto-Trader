"""Bootstrapper — instantiates all engines and wires dependencies.

Creates every subsystem with constructor injection.
No business logic — pure wiring.
"""
from __future__ import annotations

import logging
from typing import Any, cast

from crypto_trader.application.execution.base import ExecutionMode
from crypto_trader.application.execution.engine import ExecutionEngine
from crypto_trader.application.execution.execution_client import (
    ExecutionClientFactory,
    ExecutionClientRegistry,
    PaperExecutionClient,
    SandboxExecutionClient,
)
from crypto_trader.application.execution.execution_health import ExecutionHealth
from crypto_trader.application.execution.execution_metrics import ExecutionMetrics
from crypto_trader.application.execution.execution_state import ExecutionStateMachine
from crypto_trader.application.execution.execution_validator import ExecutionValidator
from crypto_trader.application.execution.order_manager import OrderManager
from crypto_trader.application.execution.position_manager import PositionManager
from crypto_trader.application.execution.router import ExecutionRouter
from crypto_trader.application.indicators.cache import IndicatorCache
from crypto_trader.application.indicators.engine import IndicatorEngine
from crypto_trader.application.indicators.health import IndicatorHealth
from crypto_trader.application.indicators.registry import (
    IndicatorFactory,
    IndicatorRegistry,
    get_indicator_registry,
)
from crypto_trader.application.market.service.market_data_service import (
    MarketDataService,
)
from crypto_trader.application.paper_trading.engine import PaperTradingEngine
from crypto_trader.application.paper_trading.models import PaperAccount
from crypto_trader.application.portfolio.engine import PortfolioEngine
from crypto_trader.application.risk.engine import RiskEngine
from crypto_trader.application.strategy.engine import StrategyEngine
from crypto_trader.application.strategy.registry import (
    StrategyFactory,
    StrategyRegistry,
    get_strategy_registry,
)
from crypto_trader.application.integration.config import RuntimeConfig
from crypto_trader.application.integration.context import RuntimeContext
from crypto_trader.application.integration.health import RuntimeHealth
from crypto_trader.application.integration.pipeline import TradingPipeline
from crypto_trader.application.integration.startup import StartupValidator
from crypto_trader.application.integration.shutdown import GracefulShutdown
from crypto_trader.application.integration.report import RuntimeReport
from crypto_trader.application.integration.scheduler import RuntimeScheduler

logger = logging.getLogger("crypto_trader.integration.bootstrap")


class Bootstrapper:
    """Creates and wires every subsystem.

    Usage:
        bootstrapper = Bootstrapper()
        bootstrapper.create_all(config)
        bootstrapper.validate()
        runtime = bootstrapper.build_runtime()
    """

    def __init__(self) -> None:
        self.config: RuntimeConfig | None = None
        self.context: RuntimeContext | None = None
        self.health: RuntimeHealth | None = None
        self.startup: StartupValidator | None = None
        self.shutdown: GracefulShutdown | None = None
        self.report: RuntimeReport | None = None

        # Subsystems
        self.market_data: MarketDataService | None = None
        self.indicator_engine: IndicatorEngine | None = None
        self.strategy_engine: StrategyEngine | None = None
        self.risk_engine: RiskEngine | None = None
        self.execution_engine: ExecutionEngine | None = None
        self.paper_engine: PaperTradingEngine | None = None
        self.portfolio_engine: PortfolioEngine | None = None
        self.pipeline: TradingPipeline | None = None
        self.scheduler: RuntimeScheduler | None = None

        # Extra references
        self.execution_router: ExecutionRouter | None = None
        self.order_manager: OrderManager | None = None
        self.position_manager: PositionManager | None = None
        self.execution_metrics: ExecutionMetrics | None = None
        self.execution_health: ExecutionHealth | None = None
        self.client_registry: ExecutionClientRegistry | None = None
        self.client_factory: ExecutionClientFactory | None = None

    def create_all(
        self,
        config: RuntimeConfig,
        market_data: MarketDataService | None = None,
    ) -> None:
        """Create all subsystems from config.

        Args:
            config: Runtime configuration.
            market_data: Optional pre-built MarketDataService.
                         If None, creates a minimal instance (tests provide this).
        """
        self.config = config
        self.context = RuntimeContext(
            node_id=config.node_id,
            environment=config.environment,
        )
        self.health = RuntimeHealth()
        self.startup = StartupValidator(self.health)
        self.shutdown = GracefulShutdown()
        self.report = RuntimeReport()

        # ── Market Data ──────────────────────────────────────────
        if market_data is not None:
            self.market_data = market_data
        else:
            # Minimal MarketDataService — callers inject via parameter
            self.market_data = cast(MarketDataService, None)

        # ── Indicators ───────────────────────────────────────────
        registry = get_indicator_registry()
        factory = IndicatorFactory(registry)
        cache = IndicatorCache()
        indicator_health = IndicatorHealth()
        self.indicator_engine = IndicatorEngine(
            registry=registry,
            factory=factory,
            cache=cache,
            health=indicator_health,
        )

        # ── Strategy ─────────────────────────────────────────────
        strategy_registry = get_strategy_registry()
        strategy_factory = StrategyFactory(strategy_registry)
        self.strategy_engine = StrategyEngine(
            indicator_engine=self.indicator_engine,
            market_data=self.market_data,
            registry=strategy_registry,
            factory=strategy_factory,
        )

        # ── Risk ─────────────────────────────────────────────────
        self.risk_engine = RiskEngine()

        # ── Execution ────────────────────────────────────────────
        self.client_registry = ExecutionClientRegistry()
        self.client_factory = ExecutionClientFactory(self.client_registry)
        self.execution_router = ExecutionRouter(self.client_factory)
        self.order_manager = OrderManager()
        self.position_manager = PositionManager()
        self.execution_metrics = ExecutionMetrics()
        self.execution_health = ExecutionHealth()

        self.execution_engine = ExecutionEngine(
            router=self.execution_router,
            order_manager=self.order_manager,
            position_manager=self.position_manager,
            validator=ExecutionValidator(),
            metrics=self.execution_metrics,
            health=self.execution_health,
            state_machine=ExecutionStateMachine,
        )

        # ── Paper Trading ────────────────────────────────────────
        account = PaperAccount(
            account_id="paper-1",
            exchange=config.exchanges[0] if config.exchanges else "test",
            initial_capital=config.initial_capital,
        )
        self.paper_engine = PaperTradingEngine(
            market_data=self.market_data,
            account=account,
        )

        # ── Register PAPER route (needs paper_engine) ─────────────
        paper_client = PaperExecutionClient(
            paper_engine=self.paper_engine,
            order_manager=self.order_manager,
        )
        self.client_registry.register("paper", lambda **kw: paper_client)
        self.execution_router.set_route(ExecutionMode.PAPER, "paper")

        # ── Portfolio ────────────────────────────────────────────
        self.portfolio_engine = PortfolioEngine(
            trading_engine=self.paper_engine,
            market_data=self.market_data,
        )

        # ── Pipeline ─────────────────────────────────────────────
        mode = ExecutionMode.PAPER
        if config.environment == "sandbox":
            mode = ExecutionMode.SANDBOX

        self.pipeline = TradingPipeline(
            market_data=self.market_data,
            indicator_engine=self.indicator_engine,
            strategy_engine=self.strategy_engine,
            risk_engine=self.risk_engine,
            execution_engine=self.execution_engine,
            paper_engine=self.paper_engine,
            portfolio_engine=self.portfolio_engine,
            mode=mode,
        )

        # ── Scheduler ────────────────────────────────────────────
        self.scheduler = RuntimeScheduler(
            tick_fn=self._scheduler_tick,
            interval_seconds=config.tick_interval_seconds,
        )

        # Register shutdown
        for name, obj in [
            ("scheduler", self.scheduler),
            ("execution_engine", self.execution_engine),
            ("paper_engine", self.paper_engine),
            ("indicator_engine", self.indicator_engine),
        ]:
            self.shutdown.register(name, obj)

    async def _scheduler_tick(self) -> None:
        """Called by scheduler each tick — runs pipeline per symbol."""
        if not self.pipeline or not self.config or not self.context:
            return

        for exchange in self.config.exchanges:
            for symbol in self.config.symbols:
                for timeframe in self.config.timeframes:
                    try:
                        result = await self.pipeline.run_tick(
                            exchange=exchange,
                            symbol=symbol,
                            timeframe=timeframe,
                        )
                        self.context.total_ticks += 1
                        self.context.last_tick_at = None  # updated by runtime
                    except Exception as e:
                        logger.exception(
                            "Tick error %s/%s: %s", exchange, symbol, e
                        )

    async def validate(self) -> list[dict[str, Any]]:
        """Run all startup validations."""
        if not self.startup or not self.config:
            return []

        self.startup.validate_config(self.config)
        self.startup.validate_plugins(self.indicator_engine, "indicators")
        self.startup.validate_plugins(self.strategy_engine, "strategies")
        self.startup.validate_plugins(self.risk_engine, "risk")
        self.startup.validate_redis(None)  # optional
        self.startup.validate_postgres(None)  # optional

        return self.startup.checks
