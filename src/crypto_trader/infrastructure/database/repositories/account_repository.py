"""SQLAlchemy implementation of AccountRepository."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from crypto_trader.domain.account.entities import (
    ApiCredential,
    ApiCredentialId,
    ExchangeConnection,
    ExchangeConnectionId,
    User,
    UserId,
    UserSettings,
)
from crypto_trader.domain.account.repository import AccountRepository

logger = logging.getLogger("crypto_trader.account.repository")
from crypto_trader.domain.account.value_objects import (
    ApiKeyPermissions,
    ConnectionStatus,
    CredentialPermission,
)
from crypto_trader.infrastructure.database.repositories.base import SqlAlchemyRepository
from crypto_trader.infrastructure.database.tables import (
    api_credential_table,
    exchange_connection_table,
    user_table,
)


class SqlAlchemyAccountRepository(
    SqlAlchemyRepository[User, UserId],
    AccountRepository,
):
    """Account repository backed by SQLAlchemy + PostgreSQL."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, user_table)
        self._session = session

    async def get_user_by_email(self, email: str) -> User | None:
        stmt = select(user_table).where(user_table.c.email == email)
        result = await self._session.execute(stmt)
        row = result.mappings().first()
        return self._row_to_user(row) if row else None

    async def get_user_by_username(self, username: str) -> User | None:
        stmt = select(user_table).where(user_table.c.username == username)
        result = await self._session.execute(stmt)
        row = result.mappings().first()
        return self._row_to_user(row) if row else None

    # ── API Credentials ──────────────────────────────────────────

    async def get_api_credential(
        self, credential_id: str
    ) -> ApiCredential | None:
        stmt = select(api_credential_table).where(
            api_credential_table.c.id == credential_id
        )
        result = await self._session.execute(stmt)
        row = result.mappings().first()
        return self._row_to_api_credential(row) if row else None

    async def get_api_credentials_for_user(
        self, user_id: str
    ) -> Sequence[ApiCredential]:
        stmt = select(api_credential_table).where(
            api_credential_table.c.user_id == user_id
        )
        result = await self._session.execute(stmt)
        return [
            self._row_to_api_credential(row)
            for row in result.mappings().all()
        ]

    async def get_api_credentials_for_exchange(
        self, user_id: str, exchange: str
    ) -> Sequence[ApiCredential]:
        stmt = select(api_credential_table).where(
            api_credential_table.c.user_id == user_id,
            api_credential_table.c.exchange == exchange,
        )
        result = await self._session.execute(stmt)
        return [
            self._row_to_api_credential(row)
            for row in result.mappings().all()
        ]

    async def add_api_credential(self, credential: ApiCredential) -> None:
        stmt = api_credential_table.insert().values(
            id=str(credential.id),
            user_id=credential.user_id,
            exchange=credential.exchange,
            api_key_encrypted=credential._ApiCredential__api_key_encrypted,  # type: ignore[attr-defined]
            api_secret_encrypted=credential._ApiCredential__api_secret_encrypted,  # type: ignore[attr-defined]
            label=credential.label,
            permissions=list(credential.permissions.permissions),
        )
        await self._session.execute(stmt)

    async def update_api_credential(self, credential: ApiCredential) -> None:
        stmt = (
            api_credential_table.update()
            .where(api_credential_table.c.id == str(credential.id))
            .values(
                is_active=credential.is_active,
            )
        )
        await self._session.execute(stmt)

    async def delete_api_credential(self, credential_id: str) -> None:
        stmt = api_credential_table.delete().where(
            api_credential_table.c.id == credential_id
        )
        await self._session.execute(stmt)

    # ── Exchange Connections ─────────────────────────────────────

    async def get_connection(
        self, connection_id: str
    ) -> ExchangeConnection | None:
        stmt = select(exchange_connection_table).where(
            exchange_connection_table.c.id == connection_id
        )
        result = await self._session.execute(stmt)
        row = result.mappings().first()
        return self._row_to_connection(row) if row else None

    async def get_connections_for_user(
        self, user_id: str
    ) -> Sequence[ExchangeConnection]:
        # Join through credentials to find connections for a user
        stmt = (
            select(exchange_connection_table)
            .join(
                api_credential_table,
                exchange_connection_table.c.credential_id
                == api_credential_table.c.id,
            )
            .where(api_credential_table.c.user_id == user_id)
        )
        result = await self._session.execute(stmt)
        return [
            self._row_to_connection(row)
            for row in result.mappings().all()
        ]

    async def add_connection(self, connection: ExchangeConnection) -> None:
        stmt = exchange_connection_table.insert().values(
            id=str(connection.id),
            credential_id=connection.credential_id,
            exchange=connection.exchange,
            status=connection.status.value,
            is_testnet=connection.is_testnet,
        )
        await self._session.execute(stmt)

    async def update_connection(self, connection: ExchangeConnection) -> None:
        stmt = (
            exchange_connection_table.update()
            .where(exchange_connection_table.c.id == str(connection.id))
            .values(
                status=connection.status.value,
            )
        )
        await self._session.execute(stmt)

    # ── Row → Entity helpers ─────────────────────────────────────

    def _entity_to_dict(self, entity: User) -> dict:
        return {
            "id": str(entity.id),
            "username": entity.username,
            "email": entity.email,
            "is_active": entity.is_active,
            "settings": {},
        }

    def _row_to_user(self, row: dict[str, Any]) -> User:
        return User(
            username=row["username"],
            email=row["email"],
            user_id=str(row["id"]),
        )

    def _row_to_api_credential(
        self, row: dict[str, Any]
    ) -> ApiCredential:
        permissions_list = row.get("permissions", [])
        permissions = ApiKeyPermissions(
            permissions=frozenset(
                CredentialPermission[p.upper()] if isinstance(p, str) else p
                for p in permissions_list
            )
        )
        return ApiCredential(
            user_id=str(row["user_id"]),
            exchange=row["exchange"],
            api_key_encrypted=row["api_key_encrypted"],
            api_secret_encrypted=row["api_secret_encrypted"],
            label=row.get("label", ""),
            permissions=permissions,
            credential_id=str(row["id"]),
        )

    def _row_to_connection(
        self, row: dict[str, Any]
    ) -> ExchangeConnection:
        conn = ExchangeConnection(
            credential_id=str(row["credential_id"]),
            exchange=row["exchange"],
            is_testnet=row.get("is_testnet", True),
            connection_id=str(row["id"]),
        )
        if row.get("status"):
            try:
                conn._ExchangeConnection__status = ConnectionStatus(row["status"])  # type: ignore[attr-defined]
            except ValueError:
                logger.warning("Unknown connection status: %s", row["status"])
        return conn
