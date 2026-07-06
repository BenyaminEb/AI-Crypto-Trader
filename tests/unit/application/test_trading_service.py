"""Tests for trading application services."""

from __future__ import annotations

from decimal import Decimal
from unittest.mock import AsyncMock

import pytest

from crypto_trader.application.trading.services import (
    TradingCommandService,
    TradingQueryService,
)
from crypto_trader.domain.trading.entities import Order, Strategy
from crypto_trader.domain.trading.value_objects import (
    OrderSide,
    OrderType,
    StrategyType,
)


class TestTradingQueryService:
    """Tests for trading read operations."""

    @pytest.mark.asyncio
    async def test_list_open_orders_returns_data(self) -> None:
        """Should return a UseCaseResult with order data."""
        mock_repo = AsyncMock()
        mock_repo.get_open_orders.return_value = [
            AsyncMock(spec=Order, id=AsyncMock(), symbol="BTC/USDT"),
        ]

        service = TradingQueryService(trading_repository=mock_repo)
        result = await service.list_open_orders()

        assert result.success
        assert len(result.data) == 1


class TestTradingCommandService:
    """Tests for trading write operations."""

    @pytest.mark.asyncio
    async def test_place_order_success(self) -> None:
        """Should place an order successfully."""
        mock_uow = AsyncMock()
        mock_uow.commit = AsyncMock()
        mock_uow.__aenter__ = AsyncMock(return_value=mock_uow)
        mock_uow.__aexit__ = AsyncMock(return_value=None)

        mock_repo = AsyncMock()
        mock_repo.add = AsyncMock()

        service = TradingCommandService(
            uow=mock_uow,
            trading_repository=mock_repo,
        )
        result = await service.place_order(
            symbol="BTC/USDT",
            exchange="BINANCE",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=Decimal("0.01"),
            price=Decimal("50000"),
        )

        assert result.success
        assert result.data is not None
        mock_repo.add.assert_called_once()

    @pytest.mark.asyncio
    async def test_start_strategy(self) -> None:
        """Should create and start a strategy."""
        mock_uow = AsyncMock()
        mock_uow.commit = AsyncMock()
        mock_uow.__aenter__ = AsyncMock(return_value=mock_uow)
        mock_uow.__aexit__ = AsyncMock(return_value=None)

        mock_repo = AsyncMock()
        mock_repo.add_strategy = AsyncMock()

        service = TradingCommandService(
            uow=mock_uow,
            trading_repository=mock_repo,
        )
        result = await service.start_strategy(
            name="Test Strategy",
            strategy_type=StrategyType.MOMENTUM,
            symbols=["BTC/USDT"],
            exchange="BINANCE",
        )

        assert result.success
        assert result.data is not None
        assert result.data.name == "Test Strategy"
