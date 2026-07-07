"""ForwardTestingEngine — forward test orchestration.

Runs strategies on live market data through PaperTradingEngine,
compares expected vs executed trades, and produces ForwardTestResult.
"""
from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from crypto_trader.application.forward_testing.base import (
    ForwardSession,
    ForwardTestConfig,
    ForwardTestResult,
    ForwardTradeComparison,
)
from crypto_trader.application.forward_testing.validator import ForwardValidator
from crypto_trader.application.indicators.base import IndicatorContext, IndicatorResult
from crypto_trader.application.indicators.engine import IndicatorEngine
from crypto_trader.application.market.service.market_data_service import (
    MarketDataService,
)
from crypto_trader.application.paper_trading.engine import PaperTradingEngine
from crypto_trader.application.paper_trading.models import (
    PaperAccount,
    PaperExecutionReport,
    PaperOrder,
)
from crypto_trader.application.risk.engine import RiskEngine
from crypto_trader.application.strategy.base import Signal, SignalConfidence, TradingDecision
from crypto_trader.application.strategy.context import StrategyContext
from crypto_trader.application.strategy.engine import StrategyEngine
from crypto_trader.domain.trading.value_objects import OrderSide, OrderType, TimeInForce

from ulid import ULID


class ForwardTestingEngine:
    """Orchestrates forward test sessions.

    Flow per session:
    1. Validate config → create ForwardSession
    2. Start PaperTradingEngine with initial capital
    3. Stream market ticks → update indicators → evaluate strategy
    4. Compare expected signal vs executed trade
    5. Aggregate into ForwardTestResult
    """

    def __init__(
        self,
        strategy_engine: StrategyEngine,
        indicator_engine: IndicatorEngine,
        risk_engine: RiskEngine,
        paper_trading: PaperTradingEngine,
        market_data: MarketDataService,
    ) -> None:
        self._strategy_engine = strategy_engine
        self._indicator_engine = indicator_engine
        self._risk_engine = risk_engine
        self._paper_trading = paper_trading
        self._market_data = market_data
        self._sessions: dict[str, ForwardSession] = {}
        self._running_sessions: dict[str, asyncio.Task[None]] = {}

    # ── Session Management ───────────────────────────────────────

    async def start_session(self, config: ForwardTestConfig) -> ForwardSession:
        """Create and register a new forward test session.

        Validates config first. Raises ValueError on invalid config.
        """
        errors = ForwardValidator.validate_config(config)
        if errors:
            raise ValueError(f"Invalid forward test config: {'; '.join(errors)}")

        session = ForwardSession(
            session_id=str(ULID()),
            config=config,
        )
        self._sessions[session.session_id] = session
        return session

    async def run_session(self, session_id: str) -> ForwardTestResult:
        """Execute a session synchronously and return result.

        Starts a background task that runs the full forward test
        lifecycle, returns the result when complete.
        """
        session = self._sessions.get(session_id)
        if session is None:
            raise ValueError(f"Session not found: {session_id}")

        result = await self.run_forward_test(session.config)
        return result

    async def stop_session(self, session_id: str) -> None:
        """Stop a running session by cancelling its task."""
        task = self._running_sessions.pop(session_id, None)
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

        session = self._sessions.get(session_id)
        if session is not None and session.status == "running":
            self._sessions[session_id] = ForwardSession(
                session_id=session.session_id,
                config=session.config,
                status="cancelled",
                created_at=session.created_at,
                started_at=session.started_at,
                completed_at=datetime.now(timezone.utc),
                result=session.result,
            )

    def get_session(self, session_id: str) -> ForwardSession | None:
        """Get session by ID, or None if not found."""
        return self._sessions.get(session_id)

    # ── Run Forward Test ─────────────────────────────────────────

    async def run_forward_test(self, config: ForwardTestConfig) -> ForwardTestResult:
        """Run a complete forward test.

        1. Validate config
        2. Start PaperTradingEngine with initial capital
        3. Listen for incoming market data (simulated via ticks)
        4. For each tick:
           a. Update indicators
           b. Evaluate strategy → get expected signal
           c. Try to execute via PaperTradingEngine
           d. Compare expected vs executed (latency, slippage, price)
        5. Record all comparisons
        6. Generate ForwardTestResult
        """
        errors = ForwardValidator.validate_config(config)
        if errors:
            raise ValueError(f"Invalid config: {'; '.join(errors)}")

        started_at = datetime.now(timezone.utc)
        end_time = started_at + timedelta(hours=config.duration_hours)

        # Reset paper trading with initial capital
        self._paper_trading.reset()
        self._paper_trading.account.initial_capital = config.initial_capital
        self._paper_trading.account.balances[config.exchange] = config.initial_capital
        self._paper_trading.start()

        comparisons: list[ForwardTradeComparison] = []
        all_signals: list[Signal] = []
        executed_reports: list[PaperExecutionReport] = []
        total_signals = 0
        executed_signals = 0

        try:
            async for tick_data in self._market_tick_stream(config, end_time):
                if tick_data is None:
                    continue

                exchange, symbol, timeframe = tick_data.exchange, tick_data.symbol, tick_data.timeframe

                # Build indicator context
                ind_ctx = IndicatorContext(
                    exchange=exchange,
                    symbol=symbol,
                    timeframe=timeframe,
                    ohlcv=tick_data.ohlcv,
                    ticker=tick_data.ticker,
                )

                # Calculate required indicators
                indicators: dict[str, IndicatorResult] = {}
                if config.strategy_params:
                    ind_names = config.strategy_params.get("indicators", [])
                    for name in ind_names:
                        try:
                            result = await self._indicator_engine.calculate(name, ind_ctx)
                            indicators[name] = result
                        except Exception:
                            continue

                # Build strategy context
                ctx = StrategyContext(
                    exchange=exchange,
                    symbol=symbol,
                    timeframe=timeframe,
                    ohlcv=tick_data.ohlcv,
                    ticker=tick_data.ticker,
                    indicators=indicators,
                )

                # Evaluate strategy → expected signal
                try:
                    signal = await self._strategy_engine.evaluate(
                        config.strategy_name, ctx
                    )
                except Exception:
                    continue

                total_signals += 1
                all_signals.append(signal)

                if signal.decision == TradingDecision.HOLD:
                    continue

                # Validate through risk engine
                decision, sized_signal, reason = await self._risk_engine.validate_signal(signal)
                if decision.value == "REJECTED" or sized_signal is None:
                    continue

                # Execute via PaperTradingEngine
                executed_report = await self._execute_signal(sized_signal, exchange)
                if executed_report is None:
                    continue

                executed_reports.append(executed_report)
                executed_signals += 1

                # Compare expected vs executed
                comparison = await self.compare_expected_vs_executed(
                    sized_signal, executed_report
                )
                comparisons.append(comparison)

                # Enforce max trades
                if len(comparisons) >= config.max_trades:
                    break

        except asyncio.CancelledError:
            pass
        finally:
            self._paper_trading.stop()

        completed_at = datetime.now(timezone.utc)

        # Aggregate results
        result = self._aggregate_result(
            config=config,
            comparisons=comparisons,
            total_signals=total_signals,
            executed_signals=executed_signals,
            started_at=started_at,
            completed_at=completed_at,
        )

        return result

    async def compare_expected_vs_executed(
        self,
        expected_signal: Signal,
        executed_report: PaperExecutionReport,
    ) -> ForwardTradeComparison:
        """Compare what the strategy expected vs what actually executed.

        Computes price/quantity/PnL differences, slippage, and
        latency in milliseconds.
        """
        expected_price = expected_signal.price or Decimal("0")
        executed_price = executed_report.last_filled_price or Decimal("0")

        expected_qty = expected_signal.quantity or Decimal("0")
        executed_qty = executed_report.filled_quantity

        slippage = abs(executed_price - expected_price)

        # Rough per-trade PnL estimate
        side = expected_signal.decision.value
        expected_pnl = self._estimate_pnl(side, expected_price, expected_qty)
        executed_pnl = self._estimate_pnl(side, executed_price, executed_qty)

        # Latency: time between signal generation and execution
        latency_ms = int(
            (executed_report.execution_time - expected_signal.timestamp).total_seconds() * 1000
        )
        if latency_ms < 0:
            latency_ms = 0

        return ForwardTradeComparison(
            symbol=expected_signal.symbol,
            side=side,
            expected_price=expected_price,
            executed_price=executed_price,
            expected_quantity=expected_qty,
            executed_quantity=executed_qty,
            expected_pnl=expected_pnl,
            executed_pnl=executed_pnl,
            slippage=slippage,
            latency_ms=latency_ms,
            timestamp=expected_signal.timestamp,
        )

    # ── Helpers ───────────────────────────────────────────────────

    async def _execute_signal(
        self,
        signal: Signal,
        exchange: str,
    ) -> PaperExecutionReport | None:
        """Convert a Signal to a PaperOrder and execute it."""
        if signal.decision == TradingDecision.HOLD:
            return None

        side = (
            OrderSide.BUY
            if signal.decision in (TradingDecision.ENTRY_LONG,)
            else OrderSide.SELL
        )

        order = PaperOrder(
            order_id=str(ULID()),
            symbol=signal.symbol,
            exchange=exchange,
            side=side,
            order_type=OrderType.MARKET,
            quantity=signal.quantity or Decimal("0"),
            price=signal.price,
            strategy_id=signal.strategy,
        )

        if order.quantity <= Decimal("0"):
            return None

        try:
            report = await self._paper_trading.place_order(order)
            return report
        except Exception:
            return None

    async def _market_tick_stream(
        self,
        config: ForwardTestConfig,
        end_time: datetime,
    ) -> AsyncIterator[_TickData | None]:
        """Yield market data ticks until end_time or cancellation."""
        poll_interval = 1.0  # seconds between polls

        while datetime.now(timezone.utc) < end_time:
            for symbol in config.symbols:
                for tf in config.timeframes:
                    try:
                        snapshot = await self._market_data.get_market_snapshot(
                            config.exchange, symbol
                        )

                        ohlcv = ()
                        if snapshot.ohlcv:
                            ohlcv = snapshot.ohlcv[-50:]  # last 50 bars

                        yield _TickData(
                            exchange=config.exchange,
                            symbol=symbol,
                            timeframe=tf,
                            ohlcv=ohlcv,
                            ticker=snapshot.ticker,
                            orderbook=snapshot.orderbook,
                        )
                    except Exception:
                        yield None

            await asyncio.sleep(poll_interval)

    def _aggregate_result(
        self,
        config: ForwardTestConfig,
        comparisons: list[ForwardTradeComparison],
        total_signals: int,
        executed_signals: int,
        started_at: datetime,
        completed_at: datetime,
    ) -> ForwardTestResult:
        """Aggregate comparisons into a ForwardTestResult."""
        total_expected_pnl = sum((c.expected_pnl for c in comparisons), Decimal("0"))
        total_executed_pnl = sum((c.executed_pnl for c in comparisons), Decimal("0"))
        total_slippage = sum((c.slippage for c in comparisons), Decimal("0"))

        count = len(comparisons)
        avg_slippage_bps = Decimal("0")
        if count > 0 and total_expected_pnl != Decimal("0"):
            avg_slippage_bps = (total_slippage / total_expected_pnl) * Decimal("10000")
            if avg_slippage_bps < Decimal("0"):
                avg_slippage_bps = Decimal("0")

        avg_latency_ms = Decimal("0")
        if count > 0:
            avg_latency_ms = Decimal(str(sum(c.latency_ms for c in comparisons))) / Decimal(str(count))

        wins = sum(1 for c in comparisons if c.executed_pnl > Decimal("0"))
        win_rate = Decimal(str(wins)) / Decimal(str(count)) if count > 0 else Decimal("0")

        signal_match_rate = Decimal("0")
        if total_signals > 0:
            signal_match_rate = Decimal(str(executed_signals)) / Decimal(str(total_signals))

        return ForwardTestResult(
            config=config,
            trades=tuple(comparisons),
            total_expected_pnl=total_expected_pnl,
            total_executed_pnl=total_executed_pnl,
            total_slippage=total_slippage,
            avg_slippage_bps=avg_slippage_bps,
            avg_latency_ms=avg_latency_ms,
            win_rate=win_rate,
            total_signals=total_signals,
            executed_signals=executed_signals,
            signal_match_rate=signal_match_rate,
            started_at=started_at,
            completed_at=completed_at,
            status="completed",
        )

    @staticmethod
    def _estimate_pnl(side: str, price: Decimal, quantity: Decimal) -> Decimal:
        """Rough PnL estimate for comparison purposes."""
        if "LONG" in side:
            return price * quantity
        if "SHORT" in side:
            return -(price * quantity)
        return Decimal("0")


@dataclass(frozen=True)
class _TickData:
    """Internal tick data container for market data streaming."""
    exchange: str
    symbol: str
    timeframe: str
    ohlcv: tuple[Any, ...]
    ticker: Any | None
    orderbook: Any | None
