"""Portfolio repository port (interface).
"""

from __future__ import annotations

import abc
from collections.abc import Sequence

from crypto_trader.domain.common.repository import Repository
from crypto_trader.domain.portfolio.entities import Portfolio, PortfolioId


class PortfolioRepository(Repository[Portfolio, PortfolioId]):
    """Repository interface for portfolio operations."""

    @abc.abstractmethod
    async def get_by_owner(self, owner_id: str) -> Portfolio | None: ...

    @abc.abstractmethod
    async def get_active_portfolios(self) -> Sequence[Portfolio]: ...

    @abc.abstractmethod
    async def update_balance(
        self,
        portfolio_id: str,
        asset: str,
        free: float,
        locked: float,
    ) -> None: ...

    @abc.abstractmethod
    async def get_total_equity(self, portfolio_id: str) -> float: ...
