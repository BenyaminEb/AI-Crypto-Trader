"""Account repository port (interface).
"""

from __future__ import annotations

import abc
from collections.abc import Sequence

from crypto_trader.domain.account.entities import (
    ApiCredential,
    ApiCredentialId,
    ExchangeConnection,
    ExchangeConnectionId,
    User,
    UserId,
)
from crypto_trader.domain.common.repository import Repository


class AccountRepository(Repository[User, UserId]):
    """Repository interface for account operations."""

    @abc.abstractmethod
    async def get_user_by_email(self, email: str) -> User | None: ...

    @abc.abstractmethod
    async def get_user_by_username(self, username: str) -> User | None: ...

    # ── API Credentials ────────────────────────────────────────────
    @abc.abstractmethod
    async def get_api_credential(
        self, credential_id: str
    ) -> ApiCredential | None: ...

    @abc.abstractmethod
    async def get_api_credentials_for_user(
        self, user_id: str
    ) -> Sequence[ApiCredential]: ...

    @abc.abstractmethod
    async def get_api_credentials_for_exchange(
        self, user_id: str, exchange: str
    ) -> Sequence[ApiCredential]: ...

    @abc.abstractmethod
    async def add_api_credential(self, credential: ApiCredential) -> None: ...

    @abc.abstractmethod
    async def update_api_credential(self, credential: ApiCredential) -> None: ...

    @abc.abstractmethod
    async def delete_api_credential(self, credential_id: str) -> None: ...

    # ── Exchange Connections ───────────────────────────────────────
    @abc.abstractmethod
    async def get_connection(self, connection_id: str) -> ExchangeConnection | None: ...

    @abc.abstractmethod
    async def get_connections_for_user(
        self, user_id: str
    ) -> Sequence[ExchangeConnection]: ...

    @abc.abstractmethod
    async def add_connection(self, connection: ExchangeConnection) -> None: ...

    @abc.abstractmethod
    async def update_connection(self, connection: ExchangeConnection) -> None: ...
