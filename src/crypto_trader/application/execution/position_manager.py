"""Position tracking for the execution layer.

Tracks open and closed positions. Integrates with the
OrderManager to reconcile fills → position adjustments.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from ulid import ULID

from crypto_trader.application.execution.base import PositionRecord
from crypto_trader.domain.trading.value_objects import (
    PositionSide,
    PositionStatus,
)


class PositionManager:
    """Tracks positions opened and closed through execution.

    Key format: ``{exchange}:{symbol}:{side.value}``.
    Only one position per key at a time.
    """

    def __init__(self) -> None:
        self._positions: dict[str, PositionRecord] = {}
        self._closed_positions: list[PositionRecord] = []

    def _key(self, exchange: str, symbol: str, side: Any) -> str:
        return f"{exchange}:{symbol}:{side.value if hasattr(side, 'value') else side}"

    # ── Position lifecycle ───────────────────────────────────────

    def open_position(
        self,
        symbol: str,
        exchange: str,
        side: Any,
        quantity: Decimal,
        price: Decimal,
    ) -> PositionRecord:
        """Open a new position. Replaces any existing open position for the key."""
        key = self._key(exchange, symbol, side)
        now = datetime.now(timezone.utc)

        record = PositionRecord(
            position_id=str(ULID()),
            symbol=symbol,
            exchange=exchange,
            side=side,
            quantity=quantity,
            average_price=price,
            realized_pnl=Decimal("0"),
            unrealized_pnl=Decimal("0"),
            open_time=now,
            close_time=None,
            status=PositionStatus.OPEN,
        )

        self._positions[key] = record
        return record

    def reduce_position(
        self,
        symbol: str,
        exchange: str,
        side: Any,
        reduce_qty: Decimal,
        price: Decimal,
    ) -> PositionRecord:
        """Reduce an existing position's size (partial close).

        Returns the updated PositionRecord. Raises KeyError if no
        open position exists for the key.
        """
        key = self._key(exchange, symbol, side)
        existing = self._positions.get(key)
        if existing is None:
            raise KeyError(
                f"No open position for {exchange}:{symbol}:{side}"
            )

        new_qty = existing.quantity - reduce_qty
        if new_qty < Decimal("0"):
            raise ValueError(
                f"Cannot reduce by {reduce_qty} — only {existing.quantity} available"
            )

        # Approximate realized PnL for the reduced portion
        realized = (price - existing.average_price) * reduce_qty
        if existing.side == PositionSide.SHORT:
            realized = -realized

        new_record = PositionRecord(
            position_id=existing.position_id,
            symbol=existing.symbol,
            exchange=existing.exchange,
            side=existing.side,
            quantity=new_qty,
            average_price=existing.average_price,
            realized_pnl=existing.realized_pnl + realized,
            unrealized_pnl=existing.unrealized_pnl,
            open_time=existing.open_time,
            close_time=None if new_qty > Decimal("0") else datetime.now(timezone.utc),
            status=PositionStatus.OPEN if new_qty > Decimal("0") else PositionStatus.CLOSED,
        )

        if new_qty <= Decimal("0"):
            self._positions.pop(key, None)
            self._closed_positions.append(new_record)
        else:
            self._positions[key] = new_record

        return new_record

    def close_position(
        self,
        symbol: str,
        exchange: str,
        side: Any,
        price: Decimal,
    ) -> PositionRecord:
        """Close an open position entirely."""
        key = self._key(exchange, symbol, side)
        existing = self._positions.get(key)
        if existing is None:
            raise KeyError(
                f"No open position for {exchange}:{symbol}:{side}"
            )

        pnl = (price - existing.average_price) * existing.quantity
        if existing.side == PositionSide.SHORT:
            pnl = -pnl

        closed = PositionRecord(
            position_id=existing.position_id,
            symbol=existing.symbol,
            exchange=existing.exchange,
            side=existing.side,
            quantity=Decimal("0"),
            average_price=existing.average_price,
            realized_pnl=existing.realized_pnl + pnl,
            unrealized_pnl=Decimal("0"),
            open_time=existing.open_time,
            close_time=datetime.now(timezone.utc),
            status=PositionStatus.CLOSED,
        )

        self._positions.pop(key, None)
        self._closed_positions.append(closed)
        return closed

    # ── Queries ───────────────────────────────────────────────────

    def get_position(
        self,
        symbol: str,
        exchange: str,
    ) -> PositionRecord | None:
        """Get the primary position for a symbol (LONG preferred, else SHORT)."""
        for side in (PositionSide.LONG, PositionSide.SHORT):
            key = self._key(exchange, symbol, side)
            pos = self._positions.get(key)
            if pos is not None:
                return pos
        return None

    def get_position_for_side(
        self,
        symbol: str,
        exchange: str,
        side: Any,
    ) -> PositionRecord | None:
        """Get position for a specific side."""
        key = self._key(exchange, symbol, side)
        return self._positions.get(key)

    def get_all_positions(self) -> tuple[PositionRecord, ...]:
        """All currently open positions."""
        return tuple(self._positions.values())

    def get_closed_positions(self) -> tuple[PositionRecord, ...]:
        """All historically closed positions."""
        return tuple(self._closed_positions)

    def get_position_count(self) -> int:
        """Number of open positions."""
        return len(self._positions)

    def clear(self) -> None:
        """Reset all state. Used for testing / engine reset."""
        self._positions.clear()
        self._closed_positions.clear()
