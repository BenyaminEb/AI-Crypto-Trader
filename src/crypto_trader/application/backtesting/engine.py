"""BacktestEngine — orchestrates a full backtest run.

Walks forward through historical OHLCV data candle-by-candle,
evaluating indicators → strategy → risk → fill simulation.
Produces BacktestResult with performance metrics.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from crypto_trader.application.backtesting.base import (
    BacktestConfig,
    BacktestResult,
    BacktestTrade,
)
from crypto_trader.application.backtesting.equity_curve import EquityCurve
from crypto_trader.application.backtesting.reporting import ReportGenerator
from crypto_trader.application.backtesting.simulator import MarketSimulator
from crypto_trader.application.indicators.base import IndicatorContext, IndicatorResult
from crypto_trader.application.indicators.engine import IndicatorEngine
from crypto_trader.application.market.service.market_data_service import (
    MarketDataService,
)
from crypto_trader.application.portfolio.engine import PortfolioEngine
from crypto_trader.application.risk.engine import RiskEngine
from crypto_trader.application.strategy.base import Signal, TradingDecision
from crypto_trader.application.strategy.context import StrategyContext
from crypto_trader.application.strategy.engine import StrategyEngine
from crypto_trader.domain.market.models.models import OHLCV


class BacktestEngine:
    """Orchestrates a full backtest run.

    Dependencies injected via constructor. Single ``run`` call
    executes the entire backtest loop.
    """

    def __init__(
        self,
        indicator_engine: IndicatorEngine,
        strategy_engine: StrategyEngine,
        risk_engine: RiskEngine,
        portfolio_engine: PortfolioEngine,
        market_data: MarketDataService,
    ) -> None:
        self._indicator_engine = indicator_engine
        self._strategy_engine = strategy_engine
        self._risk_engine = risk_engine
        self._portfolio_engine = portfolio_engine
        self._market_data = market_data

    async def run(
        self,
        config: BacktestConfig,
        strategy_name: str,
        params: dict[str, Any] | None = None,
    ) -> BacktestResult:
        """Execute a single backtest run.

        1. Fetch historical OHLCV for all configured symbols/timeframes.
        2. Walk forward candle by candle.
        3. Each candle: update indicators → evaluate strategy → validate risk → simulate fill.
        4. Track trades, equity curve.
        5. Build and return PerformanceReport.
        """
        if params is None:
            params = {}

        sim = MarketSimulator(config)
        equity = EquityCurve(config.initial_capital)

        trades: list[BacktestTrade] = []
        open_trades: dict[str, BacktestTrade] = {}
        current_equity = config.initial_capital

        # 1. Fetch historical data
        candles_by_symbol: dict[str, list[OHLCV]] = {}
        symbols = config.symbols or ("BTC/USDT",)
        timeframes = config.timeframes or ("1h",)
        exchange = config.exchange

        candles = await self._market_data.get_ohlcv(
            exchange=exchange,
            symbol=symbols[0],
            interval=timeframes[0],
            limit=5000,
        )
        # API returns newest-first; reverse to chronological
        candles = list(reversed(candles))
        candles_by_symbol[symbols[0]] = candles

        # 2. Walk forward
        total_bars = len(candles)
        for bar_idx, candle in enumerate(candles):
            ts = candle.open_time
            if isinstance(ts, datetime) and ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)

            # Build indicator context from history up to this candle
            history = tuple(candles[: bar_idx + 1])
            ind_ctx = IndicatorContext(
                exchange=str(candle.exchange),
                symbol=str(candle.symbol),
                timeframe=str(candle.timeframe),
                ohlcv=history,
                timestamp=ts,
            )

            # 3a. Calculate indicators
            indicator_results: dict[str, IndicatorResult] = {}
            if params.get("indicators"):
                for ind_name in params["indicators"]:
                    try:
                        result = await self._indicator_engine.calculate(ind_name, ind_ctx)
                        indicator_results[ind_name] = result
                    except Exception:
                        pass

            # 3b. Evaluate strategy
            strat_ctx = StrategyContext(
                exchange=str(candle.exchange),
                symbol=str(candle.symbol),
                timeframe=str(candle.timeframe),
                ohlcv=history,
                indicators=indicator_results,
                current_position_qty=Decimal("0"),
                current_position_side=None,
                timestamp=ts,
            )

            signal = await self._strategy_engine.evaluate(strategy_name, strat_ctx)

            # 3c. Validate through risk engine
            if signal.decision != TradingDecision.HOLD:
                decision, sized_signal, reason = await self._risk_engine.validate_signal(signal)

                if sized_signal is not None and decision.value == "APPROVED":
                    # 3d. Simulate fill
                    fill_price = sized_signal.price or candle.close.value
                    qty = sized_signal.quantity or Decimal("1")
                    side = "LONG" if sized_signal.decision in (
                        TradingDecision.ENTRY_LONG,
                    ) else "SHORT"

                    trade = await sim.simulate_order(
                        symbol=str(candle.symbol),
                        side=side,
                        qty=qty,
                        price=fill_price,
                        timestamp=ts,
                    )

                    trades.append(trade)
                    current_equity += trade.net_pnl

            # Record equity snapshot every bar
            equity.record(current_equity, ts)

        # 5. Build report
        result = BacktestResult(
            config=config,
            trades=tuple(trades),
            equity_curve=equity.values,
            equity_timestamps=equity.timestamps,
            performance=ReportGenerator.generate_from_data(
                trades=tuple(trades),
                equity_curve=equity.values,
                equity_timestamps=equity.timestamps,
                config=config,
                strategy_name=strategy_name,
            ),
            strategy_name=strategy_name,
            strategy_params=params,
            total_bars=total_bars,
        )

        return result
