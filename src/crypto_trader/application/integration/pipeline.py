"""TradingPipeline — end-to-end orchestration.

Reuses every existing engine class. Only calls existing methods.
No trading logic — only wiring.
"""
from __future__ import annotations

import logging
import time
from typing import Any

from crypto_trader.application.execution.base import ExecutionMode
from crypto_trader.application.execution.engine import ExecutionEngine
from crypto_trader.application.indicators.engine import IndicatorEngine
from crypto_trader.application.indicators.base import IndicatorContext
from crypto_trader.application.market.service.market_data_service import (
    MarketDataService,
)
from crypto_trader.application.paper_trading.engine import PaperTradingEngine
from crypto_trader.application.portfolio.engine import PortfolioEngine
from crypto_trader.application.risk.engine import RiskEngine
from crypto_trader.application.strategy.base import Signal
from crypto_trader.application.strategy.context import StrategyContext
from crypto_trader.application.strategy.engine import StrategyEngine

logger = logging.getLogger("crypto_trader.integration.pipeline")


class TradingPipeline:
    """End-to-end pipeline orchestrator.

    Calls existing engine methods in order.
    No business logic — only orchestration.
    """

    def __init__(
        self,
        market_data: MarketDataService,
        indicator_engine: IndicatorEngine,
        strategy_engine: StrategyEngine,
        risk_engine: RiskEngine,
        execution_engine: ExecutionEngine,
        paper_engine: PaperTradingEngine,
        portfolio_engine: PortfolioEngine,
        mode: ExecutionMode = ExecutionMode.PAPER,
    ) -> None:
        self._market_data = market_data
        self._indicator_engine = indicator_engine
        self._strategy_engine = strategy_engine
        self._risk_engine = risk_engine
        self._execution_engine = execution_engine
        self._paper_engine = paper_engine
        self._portfolio_engine = portfolio_engine
        self._mode = mode
        self._on_pipeline_complete: list[Any] = []

    def on_complete(self, callback: Any) -> None:
        """Register a callback after each pipeline cycle."""
        self._on_pipeline_complete.append(callback)

    async def run_tick(
        self,
        exchange: str,
        symbol: str,
        timeframe: str,
    ) -> dict[str, Any]:
        """Run one full pipeline cycle for a symbol.

        Returns a dict with each stage result for reporting.
        """
        start = time.monotonic()
        result: dict[str, Any] = {
            "exchange": exchange,
            "symbol": symbol,
            "timeframe": timeframe,
            "stages": {},
        }

        # 1. Market data
        ticker = await self._market_data.get_latest_ticker(exchange, symbol)
        ohlcv = await self._market_data.get_ohlcv(
            exchange, symbol, timeframe, limit=100
        )
        result["stages"]["market_data"] = {
            "ticker": ticker is not None,
            "ohlcv_count": len(ohlcv) if ohlcv else 0,
        }

        if not ohlcv:
            logger.warning("No OHLCV data for %s/%s", exchange, symbol)
            result["skipped"] = True
            return result

        # 2. Indicators
        ctx = IndicatorContext(
            symbol=symbol,
            exchange=exchange,
            timeframe=timeframe,
            ohlcv=ohlcv,
        )
        indicator_results = await self._indicator_engine.calculate_many(
            names=list(
                self._indicator_engine.registry.list()
                if hasattr(self._indicator_engine, "registry")
                else []
            ),
            ctx=ctx,
        )
        result["stages"]["indicators"] = {
            "count": len(indicator_results),
        }

        # 3. Build StrategyContext
        strat_ctx = StrategyContext(
            exchange=exchange,
            symbol=symbol,
            timeframe=timeframe,
            ohlcv=tuple(ohlcv),
            indicators=indicator_results,
        )

        # 4. Strategy
        from crypto_trader.application.strategy.validator import StrategyValidationError

        signals: list[Signal] = []
        for strategy_name in (
            self._strategy_engine.registry.list()
            if hasattr(self._strategy_engine, "registry")
            else []
        ):
            try:
                signal = await self._strategy_engine.evaluate(
                    strategy_name=strategy_name,
                    ctx=strat_ctx,
                )
                if signal and signal.decision.value != "HOLD":
                    signals.append(signal)
            except StrategyValidationError as e:
                logger.debug("Strategy %s validation: %s", strategy_name, e)
            except Exception as e:
                logger.warning("Strategy %s error: %s", strategy_name, e)

        result["stages"]["strategy"] = {
            "signals": len(signals),
        }

        if not signals:
            result["skipped"] = True
            return result

        # 5. Risk
        from crypto_trader.application.risk.base import RiskDecision

        approved_signals: list[Signal] = []
        for signal in signals:
            decision, modified_signal, reason = await self._risk_engine.validate_signal(signal)
            if decision == RiskDecision.APPROVED:
                approved_signals.append(modified_signal or signal)
            else:
                logger.info("Risk rejected signal: %s", reason)

        result["stages"]["risk"] = {
            "approved": len(approved_signals),
            "rejected": len(signals) - len(approved_signals),
        }

        if not approved_signals:
            return result

        # 5. Apply position sizing + execute
        # Only execute one signal per symbol per tick to avoid conflicts
        from decimal import Decimal
        from crypto_trader.application.strategy.base import Signal

        executed_symbols: set[str] = set()
        execution_orders = []
        for signal in approved_signals:
            if signal.symbol in executed_symbols:
                continue
            executed_symbols.add(signal.symbol)

            qty = signal.quantity
            if qty is None or qty <= Decimal("0"):
                qty = Decimal("0.01")  # default paper size
            sized_signal = Signal(
                strategy=signal.strategy, strategy_version=signal.strategy_version,
                exchange=signal.exchange, symbol=signal.symbol, timeframe=signal.timeframe,
                decision=signal.decision, confidence=signal.confidence,
                price=signal.price, quantity=qty, reason=signal.reason,
                indicator_values=signal.indicator_values,
            )
            order = await self._execution_engine.execute_signal(
                sized_signal, mode=self._mode
            )
            execution_orders.append(order)

        result["stages"]["execution"] = {
            "orders": len(execution_orders),
        }

        # 6. Portfolio
        snapshot = await self._portfolio_engine.take_snapshot()
        result["stages"]["portfolio"] = {
            "total_equity": str(snapshot.total_equity) if hasattr(snapshot, "total_equity") else "N/A",
        }

        # 8. Latency
        elapsed = (time.monotonic() - start) * 1000
        result["latency_ms"] = elapsed

        for cb in self._on_pipeline_complete:
            try:
                if callable(cb):
                    cb(result)
            except Exception:
                logger.exception("Pipeline callback error")

        return result
