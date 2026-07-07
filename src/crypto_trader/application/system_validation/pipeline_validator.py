"""Pipeline validators — end-to-end pipeline tests.

Pipeline A: Collector → Normalizer → Persistence → MarketDataService → IndicatorEngine → StrategyEngine → RiskEngine → PaperTradingEngine → PortfolioEngine → EventBus

Pipeline B: Historical Data → Backtesting → Optimization → Walk Forward → Forward Testing → Performance Report
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any


@dataclass
class PipelineResult:
    """Result of a pipeline validation run."""

    pipeline_name: str
    success: bool
    stages_passed: int = 0
    stages_total: int = 0
    errors: list[str] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)
    duration_seconds: float = 0.0
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class PipelineAValidator:
    """Validates Pipeline A — live market data → trading execution.

    Tests the complete flow without real exchange connections.
    Uses deterministic mock data.
    """

    def __init__(
        self,
        market_data: Any = None,
        indicator_engine: Any = None,
        strategy_engine: Any = None,
        risk_engine: Any = None,
        paper_trading_engine: Any = None,
        portfolio_engine: Any = None,
        event_bus: Any = None,
    ) -> None:
        self._market_data = market_data
        self._indicator_engine = indicator_engine
        self._strategy_engine = strategy_engine
        self._risk_engine = risk_engine
        self._paper_trading = paper_trading_engine
        self._portfolio_engine = portfolio_engine
        self._event_bus = event_bus

    async def validate(self) -> PipelineResult:
        """Run Pipeline A validation.

        Stages:
        1. MarketDataService get_ohlcv
        2. IndicatorEngine calculate
        3. StrategyEngine evaluate
        4. RiskEngine validate_signal
        5. PaperTradingEngine place_order
        6. PortfolioEngine take_snapshot
        """
        result = PipelineResult(pipeline_name="Pipeline A")
        result.stages_total = 6
        errors: list[str] = []

        # Stage 1: MarketDataService
        try:
            if self._market_data:
                candles = await self._market_data.get_ohlcv("paper", "BTC/USDT", "1h", 100)
                result.metrics["candles_fetched"] = len(candles) if candles else 0
                result.stages_passed += 1
        except Exception as e:
            errors.append(f"MarketDataService: {e}")

        # Stage 2: IndicatorEngine
        try:
            if self._indicator_engine and candles:
                from crypto_trader.application.indicators.base import IndicatorContext
                ctx = IndicatorContext(
                    exchange="paper",
                    symbol="BTC/USDT",
                    timeframe="1h",
                    ohlcv=tuple(candles) if candles else (),
                )
                sma = await self._indicator_engine.calculate("sma", ctx)
                result.metrics["sma_value"] = str(sma.current_value) if sma.current_value else "none"
                result.stages_passed += 1
        except Exception as e:
            errors.append(f"IndicatorEngine: {e}")

        # Stage 3: StrategyEngine
        try:
            if self._strategy_engine and candles:
                from crypto_trader.application.strategy.context import StrategyContext
                sctx = StrategyContext(
                    exchange="paper",
                    symbol="BTC/USDT",
                    timeframe="1h",
                    ohlcv=tuple(candles),
                )
                signal = await self._strategy_engine.evaluate("ema_cross", sctx)
                result.metrics["signal_decision"] = signal.decision.value if hasattr(signal, 'decision') else "none"
                result.stages_passed += 1
        except Exception as e:
            errors.append(f"StrategyEngine: {e}")

        # Stage 4: RiskEngine
        try:
            if self._risk_engine and signal:
                decision, modified, reason = await self._risk_engine.validate_signal(signal)
                result.metrics["risk_decision"] = decision.value if hasattr(decision, 'value') else str(decision)
                result.stages_passed += 1
        except Exception as e:
            errors.append(f"RiskEngine: {e}")

        # Stage 5: PaperTradingEngine
        try:
            if self._paper_trading and signal:
                placed = await self._paper_trading.place_order(
                    symbol=signal.symbol,
                    side=signal.decision.value if hasattr(signal.decision, 'value') else str(signal.decision),
                    quantity=signal.quantity or Decimal("1"),
                    order_type="MARKET",
                )
                result.metrics["order_filled"] = str(placed) if placed else "none"
                result.stages_passed += 1
        except Exception as e:
            errors.append(f"PaperTradingEngine: {e}")

        # Stage 6: PortfolioEngine
        try:
            if self._portfolio_engine:
                metrics = await self._portfolio_engine.aggregate_metrics()
                result.metrics["portfolio_equity"] = str(metrics.total_equity) if hasattr(metrics, 'total_equity') else "none"
                result.stages_passed += 1
        except Exception as e:
            errors.append(f"PortfolioEngine: {e}")

        result.success = result.stages_passed == result.stages_total
        result.errors = errors
        return result


class PipelineBValidator:
    """Validates Pipeline B — historical data → optimization → report.

    Tests backtesting, optimization, walk forward, and forward testing
    end-to-end with deterministic historical data.
    """

    def __init__(
        self,
        backtest_engine: Any = None,
        optimizer: Any = None,
        walkforward_engine: Any = None,
        forward_testing_engine: Any = None,
    ) -> None:
        self._backtest = backtest_engine
        self._optimizer = optimizer
        self._walkforward = walkforward_engine
        self._forward_testing = forward_testing_engine

    async def validate(self) -> PipelineResult:
        """Run Pipeline B validation.

        Stages:
        1. BacktestEngine run
        2. OptimizationEngine grid_search
        3. WalkForwardEngine analyze
        4. ForwardTestingEngine run_forward_test
        """
        result = PipelineResult(pipeline_name="Pipeline B")
        result.stages_total = 4
        errors: list[str] = []

        from crypto_trader.application.backtesting.base import BacktestConfig

        config = BacktestConfig(
            start_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
            end_date=datetime(2024, 3, 31, tzinfo=timezone.utc),
            initial_capital=Decimal("100000"),
            symbols=("BTC/USDT",),
            timeframes=("1h",),
        )

        # Stage 1: Backtesting
        try:
            if self._backtest:
                bt_result = await self._backtest.run(config, "ema_cross")
                result.metrics["backtest_trades"] = len(bt_result.trades) if hasattr(bt_result, 'trades') else 0
                result.metrics["backtest_return"] = str(bt_result.performance.total_return_pct) if hasattr(bt_result, 'performance') else "none"
                result.stages_passed += 1
        except Exception as e:
            errors.append(f"BacktestEngine: {e}")

        # Stage 2: Optimization
        try:
            if self._optimizer:
                from crypto_trader.application.optimization.base import (
                    OptimizationJob,
                    ParameterSpace,
                )
                job = OptimizationJob(
                    job_id="test_job",
                    strategy_name="ema_cross",
                    parameters=(ParameterSpace("fast_period", "int", 5, 15, 5),),
                    backtest_config=config,
                    objective="sharpe",
                    method="grid",
                )
                opt_result = await self._optimizer.run(job)
                result.metrics["optimization_trials"] = len(opt_result.results) if hasattr(opt_result, 'results') else 0
                result.metrics["best_objective"] = str(opt_result.best_result.objective_value) if (hasattr(opt_result, 'best_result') and opt_result.best_result) else "none"
                result.stages_passed += 1
        except Exception as e:
            errors.append(f"Optimizer: {e}")

        # Stage 3: Walk Forward
        try:
            if self._walkforward:
                wf_result = await self._walkforward.analyze(
                    strategy_name="ema_cross",
                    base_params={},
                    parameter_spaces=(),
                    config=config,
                    objective="sharpe",
                    train_duration_days=30,
                    test_duration_days=7,
                    step_days=7,
                )
                result.metrics["walkforward_windows"] = len(wf_result.windows) if hasattr(wf_result, 'windows') else 0
                result.metrics["overfitting_score"] = str(wf_result.overfitting_score) if hasattr(wf_result, 'overfitting_score') else "none"
                result.stages_passed += 1
        except Exception as e:
            errors.append(f"WalkForwardEngine: {e}")

        # Stage 4: Forward Testing
        try:
            if self._forward_testing:
                from crypto_trader.application.forward_testing.base import (
                    ForwardTestConfig,
                )
                ft_config = ForwardTestConfig(
                    strategy_name="ema_cross",
                    strategy_params={},
                    exchange="paper",
                    symbols=("BTC/USDT",),
                    timeframes=("1h",),
                    duration_hours=1,
                    initial_capital=Decimal("100000"),
                    max_trades=5,
                )
                ft_result = await self._forward_testing.run_forward_test(ft_config)
                result.metrics["forward_trades"] = len(ft_result.trades) if hasattr(ft_result, 'trades') else 0
                result.stages_passed += 1
        except Exception as e:
            errors.append(f"ForwardTestingEngine: {e}")

        result.success = result.stages_passed == result.stages_total
        result.errors = errors
        return result
