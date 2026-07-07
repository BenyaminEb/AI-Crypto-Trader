"""Deterministic test datasets for all validation pipelines.

Every dataset is deterministic — same seed = same data.
No external dependencies beyond domain models.
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from crypto_trader.domain.market.models.models import OHLCV, Ticker, Trade
from crypto_trader.domain.market.models.value_objects import (
    ExchangeName,
    Price,
    Quantity,
    Symbol,
    Timeframe,
)


class TestDatasets:
    """Factory for deterministic test datasets."""

    TREND_UP = [
        (100, 102, 99, 101, 1000),
        (101, 104, 100, 103, 1200),
        (103, 106, 102, 105, 1100),
        (105, 108, 104, 107, 1300),
        (107, 110, 106, 109, 1250),
        (109, 112, 108, 111, 1400),
        (111, 114, 110, 113, 1350),
    ]

    TREND_DOWN = [
        (200, 201, 197, 198, 1000),
        (198, 199, 195, 196, 1200),
        (196, 197, 193, 194, 1100),
        (194, 195, 191, 192, 1300),
        (192, 193, 189, 190, 1250),
        (190, 191, 187, 188, 1400),
        (188, 189, 185, 186, 1350),
    ]

    RANGE_BOUND = [
        (150, 153, 148, 151, 1000),
        (151, 154, 149, 152, 1200),
        (149, 152, 147, 150, 1100),
        (150, 153, 148, 151, 1300),
        (151, 154, 149, 152, 1250),
        (149, 152, 147, 150, 1400),
        (150, 153, 148, 151, 1350),
    ]

    VOLATILE = [
        (100, 110, 90, 105, 5000),
        (105, 115, 95, 110, 6000),
        (95, 105, 85, 100, 5500),
        (100, 120, 80, 115, 7000),
        (110, 130, 100, 125, 6500),
        (120, 140, 110, 130, 8000),
        (130, 150, 120, 145, 7500),
    ]

    @staticmethod
    def sine_wave(
        periods: int = 100,
        amplitude: Decimal = Decimal("10"),
        base_price: Decimal = Decimal("100"),
        seed: int = 42,
    ) -> list[Decimal]:
        """Generate deterministic sine wave prices."""
        rng = _deterministic_rng(seed)
        prices: list[Decimal] = []
        for i in range(periods):
            angle = (i / periods) * 6.28318
            offset = amplitude * Decimal(str(round(angle, 4)))
            noise = Decimal(str(round(rng() * 2 - 1, 4)))
            prices.append(base_price + offset + noise)
        return prices

    @staticmethod
    def random_walk(
        steps: int = 100,
        start: Decimal = Decimal("100"),
        sigma: Decimal = Decimal("2"),
        seed: int = 42,
    ) -> list[Decimal]:
        """Generate deterministic random walk prices."""
        rng = _deterministic_rng(seed)
        prices: list[Decimal] = [start]
        for _ in range(steps - 1):
            step = sigma * Decimal(str(round(rng(), 4)))
            prices.append(prices[-1] + step)
        return prices


def deterministic_ohlcv(
    data: list[tuple[float, float, float, float, float]],
    exchange: str = "paper",
    symbol: str = "BTC/USDT",
    interval: str = "1h",
    start_time: datetime | None = None,
) -> tuple[OHLCV, ...]:
    """Create deterministic OHLCV candles from price data tuples.

    Each tuple: (open, high, low, close, volume)
    Returns tuple of OHLCV objects with sequential timestamps.
    """
    base = start_time or datetime(2024, 1, 1, tzinfo=timezone.utc)
    candles: list[OHLCV] = []
    for i, (o, h, l, c, v) in enumerate(data):
        candle = OHLCV(
            exchange=ExchangeName(exchange),
            symbol=Symbol(symbol),
            interval=Timeframe(interval),
            open=Price(Decimal(str(o))),
            high=Price(Decimal(str(h))),
            low=Price(Decimal(str(l))),
            close=Price(Decimal(str(c))),
            volume=Decimal(str(v)),
            trade_count=100,
            open_time=base + timedelta(hours=i),
            close_time=base + timedelta(hours=i + 1),
        )
        candles.append(candle)
    return tuple(candles)


def synthetic_ohlcv_generator(
    pattern: str = "up",
    count: int = 100,
    start_price: Decimal = Decimal("100"),
    volatility: Decimal = Decimal("0.02"),
    seed: int = 42,
) -> list[tuple[float, float, float, float, float]]:
    """Generate synthetic OHLCV tuples for testing.

    Patterns: 'up', 'down', 'range', 'volatile', 'random'
    """
    rng = _deterministic_rng(seed)
    result: list[tuple[float, float, float, float, float]] = []
    price = float(start_price)
    vol = float(volatility)

    for i in range(count):
        if pattern == "up":
            trend = 0.5 * vol * price
        elif pattern == "down":
            trend = -0.5 * vol * price
        elif pattern == "range":
            trend = 0.0
        elif pattern == "volatile":
            trend = 0.0
            vol = float(volatility) * 3
        else:  # random
            trend = (rng() - 0.5) * vol * price

        change = trend + (rng() - 0.5) * vol * price
        close = price + change
        high = max(price, close) * (1 + rng() * vol)
        low = min(price, close) * (1 - rng() * vol)
        volume = price * (500 + rng() * 1500)
        open_p = price

        result.append((round(open_p, 2), round(high, 2), round(low, 2), round(close, 2), round(volume, 2)))
        price = close

    return result


def _deterministic_rng(seed: int = 42):
    """Create a deterministic pseudo-RNG using hashlib."""
    state = seed

    def next_float() -> float:
        nonlocal state
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        return state / 0x7FFFFFFF

    return next_float
