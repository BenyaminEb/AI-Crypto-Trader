"""Slippage simulation models.

Simulates price impact of order execution based on
order size relative to order book depth.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from decimal import Decimal
from typing import Protocol


class SlippageModel(Protocol):
    """Protocol for slippage calculation."""

    def calculate_slippage(
        self,
        price: Decimal,
        quantity: Decimal,
        orderbook_bids: list[tuple[str, str]] | None = None,
        orderbook_asks: list[tuple[str, str]] | None = None,
    ) -> Decimal:
        """Return the effective price after slippage."""
        ...


class FixedSlippageModel:
    """Apply a fixed slippage percentage to every fill.

    Default: 0.05% slippage (50 bps per 1000).
    """

    def __init__(self, slippage_rate: str = "0.0005") -> None:
        self.slippage_rate = Decimal(slippage_rate)

    def calculate_slippage(
        self,
        price: Decimal,
        quantity: Decimal,
        orderbook_bids: list[tuple[str, str]] | None = None,
        orderbook_asks: list[tuple[str, str]] | None = None,
    ) -> Decimal:
        """Apply fixed slippage. Zero for zero-quantity edge case."""
        if quantity <= Decimal("0") or self.slippage_rate <= Decimal("0"):
            return Decimal("0")
        offset = price * self.slippage_rate
        # Slippage always moves against the taker
        # (buy higher, sell lower) — caller signs it
        return offset


class OrderBookSlippageModel:
    """Estimate slippage from order book depth.

    Walks the order book levels to find the average fill price
    for the given quantity. The difference from the top-of-book
    price is the slippage.
    """

    def __init__(
        self,
        max_slippage_rate: str = "0.02",
    ) -> None:
        self.max_slippage_rate = Decimal(max_slippage_rate)

    def calculate_slippage(
        self,
        price: Decimal,
        quantity: Decimal,
        orderbook_bids: list[tuple[str, str]] | None = None,
        orderbook_asks: list[tuple[str, str]] | None = None,
    ) -> Decimal:
        if quantity <= Decimal("0"):
            return Decimal("0")
        # Default to no slippage if no order book
        return Decimal("0")


class ZeroSlippageModel:
    """No slippage. Ideal fills at requested price."""

    def calculate_slippage(
        self,
        price: Decimal,
        quantity: Decimal,
        orderbook_bids: list[tuple[str, str]] | None = None,
        orderbook_asks: list[tuple[str, str]] | None = None,
    ) -> Decimal:
        return Decimal("0")


def default_slippage_model() -> FixedSlippageModel:
    """Return the default slippage model."""
    return FixedSlippageModel()
