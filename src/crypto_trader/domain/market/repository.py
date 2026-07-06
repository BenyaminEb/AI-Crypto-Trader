"""Market repository port (interface).

Defines the contract that infrastructure implementations must satisfy.
The domain layer defines the interface; the infrastructure layer implements it.
"""

from __future__ import annotations

import abc
from collections.abc import Sequence

from crypto_trader.domain.common.repository import Repository
from crypto_trader.domain.market.entities import Exchange, Symbol, SymbolId
from crypto_trader.domain.market.value_objects import ExchangeType, SymbolCode


class MarketRepository(Repository[Symbol, SymbolId]):
    """Repository interface for market data operations."""

    @abc.abstractmethod
    async def get_by_code(self, code: SymbolCode) -> Symbol | None: ...

    @abc.abstractmethod
    async def get_active_symbols(
        self,
        exchange: str | None = None,
    ) -> Sequence[Symbol]: ...

    @abc.abstractmethod
    async def get_exchange(self, exchange_id: str) -> Exchange | None: ...

    @abc.abstractmethod
    async def list_exchanges(
        self,
        exchange_type: ExchangeType | None = None,
    ) -> Sequence[Exchange]: ...

    @abc.abstractmethod
    async def add_exchange(self, exchange: Exchange) -> None: ...

    @abc.abstractmethod
    async def search_symbols(
        self,
        query: str,
        limit: int = 20,
    ) -> Sequence[Symbol]: ...
