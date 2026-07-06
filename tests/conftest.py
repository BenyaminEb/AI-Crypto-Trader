"""Shared test fixtures and configuration.

Provides pytest fixtures for:
- Unit of Work (in-memory or SQLite)
- Repository instances
- Domain entity factories
- Event publisher mock
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio

from crypto_trader.infrastructure.cache.redis_client import check_redis


@pytest.fixture(scope="session")
def event_loop() -> Any:
    """Create a single event loop for the test session."""
    import asyncio
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def mock_event_publisher() -> AsyncMock:
    """Create a mock event publisher for unit tests."""
    publisher = AsyncMock()
    publisher.publish = AsyncMock()
    return publisher


@pytest.fixture
def mock_uow() -> AsyncMock:
    """Create a mock Unit of Work for unit tests."""
    uow = AsyncMock()
    uow.commit = AsyncMock()
    uow.rollback = AsyncMock()
    uow.__aenter__ = AsyncMock(return_value=uow)
    uow.__aexit__ = AsyncMock(return_value=None)
    return uow


# ── Domain entity factories ──────────────────────────────────

@pytest.fixture
def sample_symbol_code() -> Any:
    """Create a sample symbol code."""
    from crypto_trader.domain.market.value_objects import SymbolCode
    return SymbolCode(base="BTC", quote="USDT")


@pytest.fixture
def sample_order() -> Any:
    """Create a sample order for testing."""
    from crypto_trader.domain.trading.entities import Order
    from crypto_trader.domain.trading.value_objects import OrderSide, OrderType
    return Order(
        symbol="BTC/USDT",
        exchange="BINANCE",
        side=OrderSide.BUY,
        order_type=OrderType.LIMIT,
        quantity=0.01,
        price=50000.0,
    )


@pytest.fixture
def sample_portfolio() -> Any:
    """Create a sample portfolio for testing."""
    from crypto_trader.domain.portfolio.entities import Portfolio
    return Portfolio(
        name="Test Portfolio",
        owner_id="test-owner-1",
    )


@pytest.fixture
def sample_user() -> Any:
    """Create a sample user for testing."""
    from crypto_trader.domain.account.entities import User
    return User(
        username="testuser",
        email="test@example.com",
    )


@pytest.fixture
def sample_strategy() -> Any:
    """Create a sample strategy for testing."""
    from crypto_trader.domain.trading.entities import Strategy
    from crypto_trader.domain.trading.value_objects import StrategyType
    return Strategy(
        name="Momentum Strategy",
        strategy_type=StrategyType.MOMENTUM,
        symbols=["BTC/USDT", "ETH/USDT"],
        exchange="BINANCE",
    )


# ── Integration test helpers ─────────────────────────────────

@pytest.fixture
async def redis_available() -> bool:
    """Check if Redis is available for integration tests."""
    try:
        return await check_redis()
    except Exception:
        return False
