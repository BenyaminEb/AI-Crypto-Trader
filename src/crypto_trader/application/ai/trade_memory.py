"""Trade memory — records past trades for AI learning and performance analysis."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any


@dataclass(frozen=True)
class TradeMemoryEntry:
    """A single trade record for AI training/reference."""

    entry_time: datetime
    exit_time: datetime | None
    symbol: str
    side: str
    entry_price: Decimal
    exit_price: Decimal | None
    pnl: Decimal
    features: dict[str, Decimal] = field(default_factory=dict)
    ai_decision: str = ""
    ai_confidence: Decimal = Decimal("0")


class TradeMemory:
    """Ring-buffer of trade records for AI learning.

    Args:
        max_size: Max number of trades to retain.
    """

    def __init__(self, max_size: int = 10000) -> None:
        self._trades: deque[TradeMemoryEntry] = deque(maxlen=max_size)

    def record(self, entry: TradeMemoryEntry) -> None:
        """Record a completed trade."""
        self._trades.append(entry)

    def recent(self, n: int = 100) -> list[TradeMemoryEntry]:
        """Get the n most recent trades."""
        return list(self._trades)[-n:]

    def by_symbol(self, symbol: str) -> list[TradeMemoryEntry]:
        """Get all trades for a specific symbol."""
        return [t for t in self._trades if t.symbol == symbol]

    def win_rate(self) -> Decimal:
        """Calculate win rate from all recorded trades."""
        if not self._trades:
            return Decimal("0")
        wins = sum(1 for t in self._trades if t.pnl > 0)
        return Decimal(str(wins)) / Decimal(str(len(self._trades)))

    def size(self) -> int:
        """Number of trades in memory."""
        return len(self._trades)
