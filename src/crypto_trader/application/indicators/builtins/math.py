"""Shared math utilities for indicator calculations.

Pure functions. No state. No side effects.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Sequence


def sum_decimal(values: Sequence[Decimal]) -> Decimal:
    return sum(values, Decimal("0"))


def mean(values: Sequence[Decimal]) -> Decimal:
    n = len(values)
    if n == 0:
        return Decimal("0")
    return sum_decimal(values) / Decimal(str(n))


def stddev(values: Sequence[Decimal], ddof: int = 1) -> Decimal:
    n = len(values)
    if n < 2:
        return Decimal("0")
    avg = mean(values)
    variance = sum_decimal((v - avg) ** 2 for v in values) / Decimal(str(n - ddof))
    return variance.sqrt()


def sma(values: Sequence[Decimal], period: int) -> list[Decimal]:
    """Simple Moving Average. Returns len(values) - period + 1 values."""
    result: list[Decimal] = []
    for i in range(len(values) - period + 1):
        window = values[i : i + period]
        result.append(mean(window))
    return result


def emma(values: Sequence[Decimal], period: int) -> list[Decimal]:
    """Exponential Moving Average (generic EMA engine)."""
    if len(values) < period:
        return []
    multiplier = Decimal("2") / Decimal(str(period + 1))
    result: list[Decimal] = []
    current = mean(values[:period])
    result.append(current)
    for v in values[period:]:
        current = (v - current) * multiplier + current
        result.append(current)
    return result


def highest(values: Sequence[Decimal], period: int) -> list[Decimal]:
    """Rolling highest value."""
    result: list[Decimal] = []
    for i in range(len(values) - period + 1):
        result.append(max(values[i : i + period]))
    return result


def lowest(values: Sequence[Decimal], period: int) -> list[Decimal]:
    """Rolling lowest value."""
    result: list[Decimal] = []
    for i in range(len(values) - period + 1):
        result.append(min(values[i : i + period]))
    return result


def crossover(a: Sequence[Decimal], b: Sequence[Decimal]) -> bool:
    """True if series a crossed above series b on the last bar."""
    if len(a) < 2 or len(b) < 2:
        return False
    return a[-2] <= b[-2] and a[-1] > b[-1]


def crossunder(a: Sequence[Decimal], b: Sequence[Decimal]) -> bool:
    """True if series a crossed below series b on the last bar."""
    if len(a) < 2 or len(b) < 2:
        return False
    return a[-2] >= b[-2] and a[-1] < b[-1]
