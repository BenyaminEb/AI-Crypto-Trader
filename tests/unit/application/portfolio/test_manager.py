"""Tests for PortfolioManager."""
from __future__ import annotations

from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, PropertyMock

import pytest

from crypto_trader.application.portfolio.base import PortfolioSnapshot
from crypto_trader.application.portfolio.manager import PortfolioManager


@pytest.fixture
def mock_engine() -> AsyncMock:
    engine = AsyncMock()

    # Mock account
    account = MagicMock()
    account.total_equity = Decimal("100000")
    account.free_balance = MagicMock(return_value=Decimal("50000"))

    # Mock position_manager
    pm = MagicMock()
    pm.open_positions = []
    pm.closed_positions = []
    pm.total_realized_pnl = MagicMock(return_value=Decimal("5000"))
    pm.total_unrealized_pnl = MagicMock(return_value=Decimal("1000"))
    pm.total_pnl = MagicMock(return_value=Decimal("6000"))

    engine.account = account
    engine.position_manager = pm

    return engine


@pytest.fixture
def manager(mock_engine: AsyncMock) -> PortfolioManager:
    return PortfolioManager(mock_engine)


class TestPortfolioManager:
    async def test_snapshot_empty_portfolio(self, manager: PortfolioManager) -> None:
        snap = await manager.snapshot()
        assert isinstance(snap, PortfolioSnapshot)
        assert snap.total_equity == Decimal("100000")
        assert snap.cash_balance == Decimal("50000")
        assert snap.open_position_count == 0
        assert snap.open_positions == ()
        assert snap.realized_pnl == Decimal("5000")
        assert snap.unrealized_pnl == Decimal("1000")
        assert snap.total_pnl == Decimal("6000")

    async def test_snapshot_with_positions(self, mock_engine: AsyncMock) -> None:
        pm = mock_engine.position_manager

        pos1 = MagicMock()
        pos1.to_dict = MagicMock(return_value={"symbol": "BTC/USDT", "quantity": "1.0"})
        pos2 = MagicMock()
        pos2.to_dict = MagicMock(return_value={"symbol": "ETH/USDT", "quantity": "10.0"})
        pm.open_positions = [pos1, pos2]

        closed = MagicMock()
        closed.to_dict = MagicMock(return_value={"symbol": "SOL/USDT", "pnl": "500"})
        pm.closed_positions = [closed]

        manager = PortfolioManager(mock_engine)
        snap = await manager.snapshot()
        assert snap.open_position_count == 2
        assert len(snap.open_positions) == 2
        assert len(snap.closed_positions) == 1
        assert snap.open_positions[0]["symbol"] == "BTC/USDT"

    async def test_snapshot_zero_values(self, mock_engine: AsyncMock) -> None:
        mock_engine.account.total_equity = Decimal("0")
        mock_engine.account.free_balance = MagicMock(return_value=Decimal("0"))
        mock_engine.position_manager.total_realized_pnl = MagicMock(return_value=Decimal("0"))
        mock_engine.position_manager.total_unrealized_pnl = MagicMock(return_value=Decimal("0"))
        mock_engine.position_manager.total_pnl = MagicMock(return_value=Decimal("0"))

        manager = PortfolioManager(mock_engine)
        snap = await manager.snapshot()
        assert snap.total_equity == Decimal("0")
        assert snap.total_pnl == Decimal("0")

    async def test_engine_property(self, mock_engine: AsyncMock, manager: PortfolioManager) -> None:
        assert manager.engine is mock_engine
