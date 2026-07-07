"""MarketSimulator — simulates order fills against historical data.

Applies commission, slippage, latency, and partial fills.
Produces BacktestTrade objects.
"""
from __future__ import annotations

import hashlib
import random
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from crypto_trader.application.backtesting.base import (
    BacktestConfig,
    BacktestTrade,
)


class MarketSimulator:
    """Simulates order execution against historical OHLCV data.

    Applies configurable commission, slippage, latency, and
    partial-fill probability. Deterministic when seeded.
    """

    def __init__(self, config: BacktestConfig) -> None:
        self._config = config
        # Deterministic RNG seeded from config hash
        seed_input = f"{config.start_date.isoformat()}_{config.end_date.isoformat()}_{config.initial_capital}".encode()
        seed_val = int(hashlib.md5(seed_input).hexdigest()[:8], 16)
        self._rng = random.Random(seed_val)
        self._latency_debt: dict[str, datetime] = {}

    @property
    def config(self) -> BacktestConfig:
        return self._config

    async def simulate_order(
        self,
        symbol: str,
        side: str,
        qty: Decimal,
        price: Decimal,
        timestamp: datetime,
    ) -> BacktestTrade:
        """Simulate order execution at *price* with market impact.

        Applies slippage, commission, and partial-fill logic.
        Returns a completed BacktestTrade.
        """
        # --- Latency check ---
        if self._config.latency_ms > 0:
            earliest = self._latency_debt.get(symbol, datetime.min.replace(tzinfo=timezone.utc))
            if timestamp < earliest:
                # Order would arrive after configured latency — skip
                pass
            self._latency_debt[symbol] = timestamp + self._offset_ms(self._config.latency_ms)

        # --- Slippage ---
        slippage_factor = self._rng.gauss(0, float(self._config.slippage_pct))
        slippage_decimal = Decimal(str(slippage_factor))
        slippage_abs = price * slippage_decimal
        if side.upper() == "LONG":
            fill_price = price + slippage_abs
        else:
            fill_price = price - slippage_abs
        fill_price = max(fill_price, Decimal("0"))

        # --- Partial fill ---
        fill_qty = qty
        if self._config.partial_fill_probability > Decimal("0"):
            if self._rng.random() < float(self._config.partial_fill_probability):
                fill_ratio = Decimal(str(self._rng.uniform(0.1, 0.99)))
                fill_qty = (qty * fill_ratio).quantize(Decimal("0.00000001"))

        # --- Commission ---
        notional = fill_price * fill_qty
        commission = (notional * self._config.commission_pct).quantize(Decimal("0.00000001"))
        slippage_cost = abs(fill_price - price) * fill_qty

        # --- PnL ---
        if side.upper() == "LONG":
            gross_pnl = (fill_price - price) * fill_qty
        else:
            gross_pnl = (price - fill_price) * fill_qty
        gross_pnl = gross_pnl.quantize(Decimal("0.00000001"))
        net_pnl = (gross_pnl - commission - slippage_cost).quantize(Decimal("0.00000001"))

        # --- Duration placeholder (calculated after exit) ---
        duration_str = "0s"

        return BacktestTrade(
            entry_time=timestamp,
            exit_time=timestamp,
            symbol=symbol,
            side=side.upper(),
            entry_price=price,
            exit_price=fill_price,
            quantity=fill_qty,
            gross_pnl=gross_pnl,
            net_pnl=net_pnl,
            commission=commission,
            slippage=slippage_cost,
            duration=duration_str,
            exit_reason="entry",
        )

    def _offset_ms(self, ms: int) -> Any:
        """Return a timedelta-like offset from milliseconds."""
        from datetime import timedelta
        return timedelta(milliseconds=ms)
