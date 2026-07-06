"""Integration tests for database connectivity.

These tests require a running PostgreSQL instance.
Marked with @pytest.mark.integration.
"""

from __future__ import annotations

import pytest


@pytest.mark.integration
@pytest.mark.asyncio
async def test_database_connection() -> None:
    """Should be able to connect to the database."""
    from crypto_trader.infrastructure.database.engine import check_connection

    is_healthy = await check_connection()
    assert is_healthy, "Database should be reachable"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_create_and_query_tables() -> None:
    """Should be able to create and query tables."""
        from crypto_trader.infrastructure.database.engine import create_session
    import sqlalchemy as sa

    session = await create_session()
    try:
        result = await session.execute(
            sa.text(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'crypto_trader'"
            )
        )
        tables = result.fetchall()
        assert len(tables) > 0, "Should have at least one table"
    finally:
        await session.close()
