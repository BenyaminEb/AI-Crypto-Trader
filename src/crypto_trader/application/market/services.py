"""Market application services.

Coordinates market data operations across the domain.
"""

from __future__ import annotations

from collections.abc import Sequence

from crypto_trader.application.common import ApplicationService, UseCaseResult
from crypto_trader.domain.market.entities import Exchange, Symbol
from crypto_trader.domain.market.repository import MarketRepository
from crypto_trader.domain.market.value_objects import ExchangeType, SymbolCode


class MarketQueryService(ApplicationService):
    """Query service for market data (read operations)."""

    def __init__(self, market_repository: MarketRepository) -> None:
        self._market_repo = market_repository

    async def get_symbol(self, symbol_code: str) -> UseCaseResult[Symbol | None]:
        """Get a trading symbol by its code."""
        try:
            code = SymbolCode.from_string(symbol_code)
            symbol = await self._market_repo.get_by_code(code)
            return UseCaseResult(data=symbol)
        except ValueError as e:
            return UseCaseResult(success=False, error=str(e), error_code="INVALID_SYMBOL")

    async def list_active_symbols(
        self,
        exchange: str | None = None,
    ) -> UseCaseResult[Sequence[Symbol]]:
        """List all active trading symbols."""
        symbols = await self._market_repo.get_active_symbols(exchange=exchange)
        return UseCaseResult(data=symbols)

    async def search_symbols(
        self,
        query: str,
        limit: int = 20,
    ) -> UseCaseResult[Sequence[Symbol]]:
        """Search for symbols by query string."""
        symbols = await self._market_repo.search_symbols(query, limit=limit)
        return UseCaseResult(data=symbols)

    async def list_exchanges(
        self,
        exchange_type: ExchangeType | None = None,
    ) -> UseCaseResult[Sequence[Exchange]]:
        """List available exchanges."""
        exchanges = await self._market_repo.list_exchanges(
            exchange_type=exchange_type
        )
        return UseCaseResult(data=exchanges)


class MarketCommandService(ApplicationService):
    """Command service for market data (write operations)."""

    def __init__(self, market_repository: MarketRepository) -> None:
        self._market_repo = market_repository

    async def register_symbol(self, symbol: Symbol) -> UseCaseResult[Symbol]:
        """Register a new trading symbol."""
        try:
            existing = await self._market_repo.get_by_code(symbol.code)
            if existing:
                return UseCaseResult(
                    success=False,
                    error=f"Symbol {symbol.code.code} already exists",
                    error_code="DUPLICATE_SYMBOL",
                )
            await self._market_repo.add(symbol)
            return UseCaseResult(data=symbol)
        except Exception as e:
            return UseCaseResult(success=False, error=str(e), error_code="REGISTRATION_FAILED")

    async def register_exchange(self, exchange: Exchange) -> UseCaseResult[Exchange]:
        """Register a new exchange."""
        try:
            await self._market_repo.add_exchange(exchange)
            return UseCaseResult(data=exchange)
        except Exception as e:
            return UseCaseResult(success=False, error=str(e), error_code="REGISTRATION_FAILED")
