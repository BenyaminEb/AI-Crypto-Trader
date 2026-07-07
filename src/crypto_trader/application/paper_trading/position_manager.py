"""Simulated position management for paper trading.

Tracks open positions, calculates P&L,
handles position opening and closing.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from crypto_trader.application.paper_trading.events import (
    PaperPositionClosed,
    PaperPositionOpened,
)
from crypto_trader.application.paper_trading.models import PaperTrade
from crypto_trader.domain.trading.value_objects import (
    OrderSide,
    PositionSide,
    PositionStatus,
)

from ulid import ULID


@dataclass
class PaperPosition:
    """An open simulated position."""

    position_id: str
    symbol: str
    exchange: str
    side: PositionSide
    quantity: Decimal
    entry_price: Decimal
    current_price: Decimal
    unrealized_pnl: Decimal = Decimal("0")
    realized_pnl: Decimal = Decimal("0")
    opened_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    closed_at: datetime | None = None
    status: PositionStatus = PositionStatus.OPEN

    @property
    def is_open(self) -> bool:
        return self.status == PositionStatus.OPEN

    @property
    def pnl_percent(self) -> Decimal:
        if self.entry_price == Decimal("0"):
            return Decimal("0")
        if self.side == PositionSide.LONG:
            return ((self.current_price - self.entry_price) / self.entry_price) * Decimal("100")
        else:
            return ((self.entry_price - self.current_price) / self.entry_price) * Decimal("100")

    def update_mark_price(self, mark_price: Decimal) -> None:
        """Recalculate unrealized P&L from mark price."""
        self.current_price = mark_price
        if self.side == PositionSide.LONG:
            self.unrealized_pnl = (mark_price - self.entry_price) * self.quantity
        else:
            self.unrealized_pnl = (self.entry_price - mark_price) * self.quantity

    def to_dict(self) -> dict[str, Any]:
        return {
            "position_id": self.position_id,
            "symbol": self.symbol,
            "exchange": self.exchange,
            "side": self.side.value,
            "quantity": str(self.quantity),
            "entry_price": str(self.entry_price),
            "current_price": str(self.current_price),
            "unrealized_pnl": str(self.unrealized_pnl),
            "realized_pnl": str(self.realized_pnl),
            "pnl_percent": str(self.pnl_percent),
            "status": self.status.value,
        }


class PaperPositionManager:
    """Manages open and historical positions.

    Tracks position lifecycle:
    - Open position on buy (long) or sell (short)
    - Increase position on same-direction fills
    - Reduce on opposite-direction fills
    - Close when quantity reaches zero
    """

    def __init__(self) -> None:
        self._positions: dict[str, PaperPosition] = {}
        self._closed_positions: list[PaperPosition] = []
        self._events: list[PaperPositionOpened | PaperPositionClosed] = []

    @property
    def positions(self) -> dict[str, PaperPosition]:
        return dict(self._positions)

    @property
    def open_positions(self) -> list[PaperPosition]:
        return [p for p in self._positions.values() if p.is_open]

    @property
    def closed_positions(self) -> list[PaperPosition]:
        return list(self._closed_positions)

    @property
    def events(self) -> list[PaperPositionOpened | PaperPositionClosed]:
        events = list(self._events)
        self._events.clear()
        return events

    def apply_trade(
        self,
        trade: PaperTrade,
        strategy_id: str | None = None,
    ) -> None:
        """Update positions based on a filled trade."""
        position_side = (
            PositionSide.LONG if trade.side == OrderSide.BUY
            else PositionSide.SHORT
        )
        key = f"{trade.exchange}:{trade.symbol}:{position_side.value}"
        opposite_side = (
            PositionSide.SHORT if position_side == PositionSide.LONG
            else PositionSide.LONG
        )
        opposite_key = (
            f"{trade.exchange}:{trade.symbol}:{opposite_side.value}"
        )

        existing = self._positions.get(key)
        opposite = self._positions.get(opposite_key)

        if opposite and opposite.is_open:
            # Opposite position exists — reduce or close it
            self._reduce_position(opposite, trade, opposite_key)
        elif existing and existing.is_open:
            # Accumulate same-direction
            total_qty = existing.quantity + trade.quantity
            existing.entry_price = (
                (existing.entry_price * existing.quantity)
                + (trade.price * trade.quantity)
            ) / total_qty
            existing.quantity = total_qty
            existing.update_mark_price(trade.price)
        else:
            # New position
            pos = PaperPosition(
                position_id=str(ULID()),
                symbol=trade.symbol,
                exchange=trade.exchange,
                side=position_side,
                quantity=trade.quantity,
                entry_price=trade.price,
                current_price=trade.price,
            )
            self._positions[key] = pos
            self._events.append(
                PaperPositionOpened(
                    position_id=pos.position_id,
                    symbol=pos.symbol,
                    exchange=pos.exchange,
                    side=pos.side,
                    quantity=pos.quantity,
                    entry_price=pos.entry_price,
                    strategy_id=strategy_id,
                )
            )

    def _reduce_position(
        self,
        position: PaperPosition,
        trade: PaperTrade,
        key: str,
    ) -> None:
        """Reduce or close a position with an opposite-side trade."""
        reduce_qty = min(trade.quantity, position.quantity)

        if position.side == PositionSide.LONG:
            pnl = (trade.price - position.entry_price) * reduce_qty
        else:
            pnl = (position.entry_price - trade.price) * reduce_qty

        position.realized_pnl += pnl
        position.quantity -= reduce_qty
        position.update_mark_price(trade.price)

        if position.quantity <= Decimal("0"):
            position.status = PositionStatus.CLOSED
            position.closed_at = datetime.now(timezone.utc)
            self._closed_positions.append(position)
            del self._positions[key]
            self._events.append(
                PaperPositionClosed(
                    position_id=position.position_id,
                    symbol=position.symbol,
                    exchange=position.exchange,
                    side=position.side,
                    close_price=trade.price,
                    realized_pnl=position.realized_pnl,
                    strategy_id=None,
                )
            )

    def get_position(
        self,
        exchange: str,
        symbol: str,
        side: PositionSide,
    ) -> PaperPosition | None:
        """Get open position for exchange/symbol/side."""
        key = f"{exchange}:{symbol}:{side.value}"
        return self._positions.get(key)

    def update_mark_prices(
        self,
        exchange: str,
        symbol: str,
        mark_price: Decimal,
    ) -> None:
        """Update mark price for all open positions on this symbol."""
        for position in self._positions.values():
            if position.exchange == exchange and position.symbol == symbol:
                position.update_mark_price(mark_price)

    def total_unrealized_pnl(self) -> Decimal:
        return sum(p.unrealized_pnl for p in self._positions.values())

    def total_realized_pnl(self) -> Decimal:
        return sum(p.realized_pnl for p in self._positions.values())

    def total_pnl(self) -> Decimal:
        return self.total_unrealized_pnl() + self.total_realized_pnl()

    def clear(self) -> None:
        """Reset all positions."""
        self._positions.clear()
        self._closed_positions.clear()
        self._events.clear()
