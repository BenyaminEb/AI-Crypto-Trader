"""ReplayEngine — replays historical data tick by tick."""

from __future__ import annotations

from datetime import datetime
from typing import Any, AsyncGenerator

from crypto_trader.application.indicators.engine import IndicatorEngine
from crypto_trader.application.market.service.market_data_service import (
    MarketDataService,
)
from crypto_trader.application.replay.base import ReplayConfig, ReplayTick
from crypto_trader.application.replay.clock import ReplayClock
from crypto_trader.application.risk.engine import RiskEngine
from crypto_trader.application.strategy.engine import StrategyEngine


class ReplayEngine:
    """Replays historical data tick by tick at controlled speed.

    Fetches OHLCV candles from MarketDataService and yields
    ReplayTick instances, respecting speed multiplier and
    step mode via ReplayClock.
    """

    def __init__(
        self,
        market_data: MarketDataService,
        scheduler: ReplayScheduler | None = None,
    ) -> None:
        self._market_data = market_data
        self._scheduler = scheduler

    async def replay(
        self,
        config: ReplayConfig,
    ) -> AsyncGenerator[ReplayTick, None]:
        """Fetch historical OHLCV data and yield ticks at controlled speed.

        1. Fetch candles from MarketDataService.get_ohlcv()
        2. For each candle in order:
           - Create ReplayTick
           - Wait according to speed (via ReplayClock)
           - Yield the tick
        """
        candles = await self._fetch_candles(config)
        clock = ReplayClock(config)

        for idx, candle in enumerate(candles):
            tick = self._build_tick(candle, idx, config)

            if idx > 0:
                prev_time = candles[idx - 1].open_time
                curr_time = candle.open_time
                interval = (curr_time - prev_time).total_seconds()
            else:
                interval = _timeframe_seconds(config.timeframe)

            await clock.tick(interval)
            yield tick

    async def replay_with_strategy(
        self,
        config: ReplayConfig,
        strategy_engine: StrategyEngine,
        indicator_engine: IndicatorEngine,
        risk_engine: RiskEngine,
    ) -> AsyncGenerator[tuple[ReplayTick, Any], None]:
        """Replay with strategy evaluation on each tick.

        For each tick:
        1. Update indicators with new candle
        2. Evaluate strategy
        3. Check risk rules
        4. Yield (tick, strategy_result) tuple
        """
        clock = ReplayClock(config)
        candles = await self._fetch_candles(config)

        for idx, candle in enumerate(candles):
            tick = self._build_tick(candle, idx, config)

            if idx > 0:
                prev_time = candles[idx - 1].open_time
                curr_time = candle.open_time
                interval = (curr_time - prev_time).total_seconds()
            else:
                interval = _timeframe_seconds(config.timeframe)

            await clock.tick(interval)

            # Strategy evaluation pipeline
            indicator_engine.update(candle)
            signal = strategy_engine.evaluate(tick.symbol, indicator_engine)
            risk_result = risk_engine.check(signal)

            yield tick, risk_result

    async def _fetch_candles(self, config: ReplayConfig) -> list[Any]:
        """Fetch candles from market data service."""
        all_candles: list[Any] = []
        for symbol in config.symbols:
            candles = await self._market_data.get_ohlcv(
                exchange=config.exchange,
                symbol=symbol,
                interval=config.timeframe,
                limit=1000,
            )
            # Filter by date range
            filtered = [
                c
                for c in candles
                if config.start_date <= _candle_time(c) <= config.end_date
            ]
            all_candles.extend(filtered)

        # Sort by open_time across symbols
        all_candles.sort(key=_candle_time)
        return all_candles

    def _build_tick(
        self,
        candle: Any,
        idx: int,
        config: ReplayConfig,
    ) -> ReplayTick:
        """Build a ReplayTick from a candle."""
        return ReplayTick(
            timestamp=_candle_time(candle),
            symbol=str(candle.symbol) if hasattr(candle, "symbol") else "",
            ohlcv=candle,
            tick_index=idx,
        )


def _candle_time(candle: Any) -> datetime:
    """Extract timestamp from a candle."""
    if hasattr(candle, "open_time"):
        return candle.open_time
    return datetime.min


def _timeframe_seconds(timeframe: str) -> float:
    """Parse timeframe string to seconds."""
    unit = timeframe[-1]
    value = int(timeframe[:-1])
    if unit == "m":
        return value * 60.0
    elif unit == "h":
        return value * 3600.0
    elif unit == "d":
        return value * 86400.0
    elif unit == "w":
        return value * 604800.0
    return 60.0
