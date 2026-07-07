"""Portfolio tracking for paper trading.

Tracks account balances, P&L, trade history,
and portfolio-level metrics.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from crypto_trader.application.paper_trading.models import (
    PaperAccount,
    PaperTrade,
)


@dataclass
class PnLSnapshot:
    """P&L snapshot at a point in time."""

    total_pnl: Decimal = Decimal("0")
    realized_pnl: Decimal = Decimal("0")
    unrealized_pnl: Decimal = Decimal("0")
    total_commission: Decimal = Decimal("0")
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_pnl": str(self.total_pnl),
            "realized_pnl": str(self.realized_pnl),
            "unrealized_pnl": str(self.unrealized_pnl),
            "total_commission": str(self.total_commission),
        }


class PortfolioTracker:
    """Tracks account state and trade history.

    Manages:
    - Account balances (debit/credit on fills)
    - Trade history
    - P&L aggregation
    """

    def __init__(self, account: PaperAccount) -> None:
        self._account = account
        self._trade_history: list[PaperTrade] = []
        self._total_commission: Decimal = Decimal("0")

    @property
    def account(self) -> PaperAccount:
        return self._account

    @property
    def trade_history(self) -> list[PaperTrade]:
        return list(self._trade_history)

    @property
    def total_commission(self) -> Decimal:
        return self._total_commission

    def apply_trade(self, trade: PaperTrade) -> None:
        """Update balances and record trade."""
        self._trade_history.append(trade)

        base, quote = trade.symbol.split("/")

        if trade.side.value == "BUY":
            # Spend quote, receive base
            cost = trade.price * trade.quantity
            self._account.debit(quote, cost)
            self._account.credit(base, trade.quantity)
        else:
            # Receive quote, spend base
            proceeds = trade.price * trade.quantity
            self._account.credit(quote, proceeds)
            self._account.debit(base, trade.quantity)

        # Commission deducted from quote currency
        if trade.commission > Decimal("0"):
            comm_asset = trade.commission_asset or quote
            self._account.debit(comm_asset, trade.commission)
            self._total_commission += trade.commission

    def apply_trades(self, trades: list[PaperTrade]) -> None:
        """Batch apply multiple trades."""
        for trade in trades:
            self.apply_trade(trade)

    def pnl_snapshot(
        self,
        unrealized_pnl: Decimal = Decimal("0"),
    ) -> PnLSnapshot:
        """Build a P&L snapshot from current state."""
        return PnLSnapshot(
            realized_pnl=self._realized_pnl_from_balance(),
            unrealized_pnl=unrealized_pnl,
            total_commission=self._total_commission,
        )

    def _realized_pnl_from_balance(self) -> Decimal:
        """Estimate realized P&L from initial capital vs equity."""
        initial = self._account.initial_capital
        current = self._account.total_equity
        return current - initial + self._total_commission

    def reset(self, account: PaperAccount | None = None) -> None:
        """Reset tracker state."""
        if account:
            self._account = account
        self._trade_history.clear()
        self._total_commission = Decimal("0")
