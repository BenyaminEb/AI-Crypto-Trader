"""PostgreSQL repository for persisting historical market data.

Stores time-series market data: OHLCV, trades, funding history,
open interest history, liquidation history, and market events.

Uses batch inserts where possible for throughput.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text as sa_text
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger("crypto_trader.persistence")


# ── Table names (in the crypto_trader schema) ────────────────────

OHLCV_TABLE = "crypto_trader.ohlcv"
TRADES_TABLE = "crypto_trader.market_trades"
FUNDING_HISTORY_TABLE = "crypto_trader.funding_history"
OPEN_INTEREST_HISTORY_TABLE = "crypto_trader.open_interest_history"
LIQUIDATION_HISTORY_TABLE = "crypto_trader.liquidation_history"
MARKET_EVENTS_TABLE = "crypto_trader.market_events"


class PostgresRepository:
    """Persists historical market data to PostgreSQL.

    All writes use batch inserts for performance.
    Failed batches are logged but never raised — caller decides policy.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def insert_ohlcv(
        self,
        rows: list[dict[str, Any]],
    ) -> int:
        """Batch insert OHLCV records.

        Each row should contain:
            exchange, symbol, interval, open_time, close_time,
            open, high, low, close, volume, trade_count
        """
        if not rows:
            return 0
        return await self._batch_insert(OHLCV_TABLE, rows)

    async def insert_trades(
        self,
        rows: list[dict[str, Any]],
    ) -> int:
        """Batch insert trade records.

        Each row should contain:
            exchange, symbol, trade_id, side, price, quantity,
            trade_time, is_buyer_maker
        """
        if not rows:
            return 0
        return await self._batch_insert(TRADES_TABLE, rows)

    async def insert_funding_history(
        self,
        rows: list[dict[str, Any]],
    ) -> int:
        """Batch insert funding rate history.

        Each row should contain:
            exchange, symbol, funding_rate, funding_time, mark_price
        """
        if not rows:
            return 0
        return await self._batch_insert(FUNDING_HISTORY_TABLE, rows)

    async def insert_open_interest_history(
        self,
        rows: list[dict[str, Any]],
    ) -> int:
        """Batch insert open interest history.

        Each row should contain:
            exchange, symbol, open_interest, value, timestamp
        """
        if not rows:
            return 0
        return await self._batch_insert(OPEN_INTEREST_HISTORY_TABLE, rows)

    async def insert_liquidation_history(
        self,
        rows: list[dict[str, Any]],
    ) -> int:
        """Batch insert liquidation history.

        Each row should contain:
            exchange, symbol, side, price, quantity, position_side, timestamp
        """
        if not rows:
            return 0
        return await self._batch_insert(LIQUIDATION_HISTORY_TABLE, rows)

    async def insert_market_event(
        self,
        row: dict[str, Any],
    ) -> int:
        """Insert a single market event record.

        row should contain:
            event_type, exchange, symbol, event_data, occurred_at
        """
        return await self._batch_insert(MARKET_EVENTS_TABLE, [row])

    async def _batch_insert(
        self,
        table: str,
        rows: list[dict[str, Any]],
    ) -> int:
        """Execute a batch INSERT.

        Builds INSERT statement dynamically from the first row's keys.
        Returns count of inserted rows.
        """
        if not rows:
            return 0

        columns = list(rows[0].keys())
        col_names = ", ".join(columns)
        param_prefix = ", ".join(f":{c}" for c in columns)

        # Build multi-row VALUES clause
        value_rows: list[str] = []
        params: dict[str, Any] = {}
        for i, row in enumerate(rows):
            row_params = ", ".join(f":p{i}_{c}" for c in columns)
            value_rows.append(f"({row_params})")
            for c in columns:
                params[f"p{i}_{c}"] = row.get(c)

        stmt = sa_text(
            f"INSERT INTO {table} ({col_names}) VALUES {', '.join(value_rows)}"
        )

        try:
            await self._session.execute(stmt, params)
            await self._session.commit()
            return len(rows)
        except Exception:
            await self._session.rollback()
            logger.exception(
                "Batch insert failed for table=%s (%d rows)",
                table,
                len(rows),
            )
            return 0

    async def health(self) -> bool:
        """Check database connectivity."""
        try:
            await self._session.execute(sa_text("SELECT 1"))
            return True
        except Exception:
            return False
