"""PortfolioManager — aggregates state from PaperTradingEngine."""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from crypto_trader.application.paper_trading.engine import (
    PaperTradingEngine,
)
from crypto_trader.application.portfolio.base import PortfolioSnapshot


class PortfolioManager:
    """Reads portfolio state from PaperTradingEngine.

    Pure reader — never mutates state.
    """

    def __init__(self, engine: PaperTradingEngine) -> None:
        self._engine = engine

    async def snapshot(self) -> PortfolioSnapshot:
        """Build a portfolio snapshot from current engine state."""
        account = self._engine.account
        pm = self._engine.position_manager
        portfolio = self._engine.portfolio

        open_positions = tuple(
            p.to_dict() for p in pm.open_positions
        )
        closed_positions = tuple(
            p.to_dict() for p in pm.closed_positions
        )

        return PortfolioSnapshot(
            total_equity=account.total_equity,
            cash_balance=account.free_balance(),
            open_position_count=len(pm.open_positions),
            open_positions=open_positions,
            closed_positions=closed_positions,
            realized_pnl=pm.total_realized_pnl(),
            unrealized_pnl=pm.total_unrealized_pnl(),
            total_pnl=pm.total_pnl(),
        )

    @property
    def engine(self) -> PaperTradingEngine:
        return self._engine
