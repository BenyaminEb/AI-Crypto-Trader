"""Account application services.

Coordinates user management, API credential lifecycle,
and exchange connection operations.
"""

from __future__ import annotations

from collections.abc import Sequence

from crypto_trader.application.common import ApplicationService, UseCaseResult
from crypto_trader.domain.account.entities import (
    ApiCredential,
    ExchangeConnection,
    User,
    UserId,
    UserSettings,
)
from crypto_trader.domain.account.events import (
    ApiKeyCreated,
    ApiKeyRevoked,
    ConnectionEstablished,
    ConnectionLost,
)
from crypto_trader.domain.account.repository import AccountRepository
from crypto_trader.domain.account.value_objects import (
    ApiKeyPermissions,
    ConnectionStatus,
    CredentialPermission,
)
from crypto_trader.domain.common.repository import UnitOfWork


class AccountQueryService:
    """Query service for account data."""

    def __init__(self, account_repository: AccountRepository) -> None:
        self._account_repo = account_repository

    async def get_user(self, user_id: str) -> UseCaseResult[User | None]:
        """Get a user by their ID."""
        user = await self._account_repo.get_or_none(UserId(user_id))
        return UseCaseResult(data=user)

    async def get_user_by_email(self, email: str) -> UseCaseResult[User | None]:
        """Get a user by email."""
        user = await self._account_repo.get_user_by_email(email)
        return UseCaseResult(data=user)

    async def get_api_credentials(
        self, user_id: str
    ) -> UseCaseResult[Sequence[ApiCredential]]:
        """Get all API credentials for a user."""
        credentials = await self._account_repo.get_api_credentials_for_user(user_id)
        return UseCaseResult(data=credentials)

    async def get_connections(
        self, user_id: str
    ) -> UseCaseResult[Sequence[ExchangeConnection]]:
        """Get all exchange connections for a user."""
        connections = await self._account_repo.get_connections_for_user(user_id)
        return UseCaseResult(data=connections)


class AccountCommandService(ApplicationService):
    """Command service for account operations."""

    def __init__(
        self,
        uow: UnitOfWork,
        account_repository: AccountRepository,
    ) -> None:
        super().__init__(uow)
        self._account_repo = account_repository

    async def create_user(
        self,
        username: str,
        email: str,
    ) -> UseCaseResult[User]:
        """Create a new user account."""
        try:
            existing = await self._account_repo.get_user_by_email(email)
            if existing:
                return UseCaseResult(
                    success=False,
                    error=f"User with email {email} already exists",
                    error_code="DUPLICATE_USER",
                )

            user = User(
                username=username,
                email=email,
                settings=UserSettings(),
            )
            await self._account_repo.add(user)
            await self.uow.commit()
            return UseCaseResult(data=user)
        except Exception as e:
            return UseCaseResult(
                success=False,
                error=str(e),
                error_code="USER_CREATE_FAILED",
            )

    async def store_api_credential(
        self,
        user_id: str,
        exchange: str,
        api_key_encrypted: str,
        api_secret_encrypted: str,
        label: str = "",
        permissions: ApiKeyPermissions | None = None,
    ) -> UseCaseResult[ApiCredential]:
        """Store encrypted API credentials for an exchange."""
        try:
            credential = ApiCredential(
                user_id=user_id,
                exchange=exchange,
                api_key_encrypted=api_key_encrypted,
                api_secret_encrypted=api_secret_encrypted,
                label=label,
                permissions=permissions or ApiKeyPermissions.default(),
            )
            credential.record_event(
                ApiKeyCreated(
                    credential_id=str(credential.id),
                    user_id=user_id,
                    exchange=exchange,
                    label=label,
                    permissions=set(credential.permissions.permissions),
                )
            )
            await self._account_repo.add_api_credential(credential)
            await self.uow.commit()
            return UseCaseResult(data=credential)
        except Exception as e:
            return UseCaseResult(
                success=False,
                error=str(e),
                error_code="CREDENTIAL_STORE_FAILED",
            )

    async def revoke_api_credential(
        self,
        credential_id: str,
    ) -> UseCaseResult[ApiCredential]:
        """Revoke an API credential."""
        try:
            credential = await self._account_repo.get_api_credential(credential_id)
            if credential is None:
                return UseCaseResult(
                    success=False,
                    error=f"Credential {credential_id} not found",
                    error_code="NOT_FOUND",
                )
            credential.revoke()
            credential.record_event(
                ApiKeyRevoked(
                    credential_id=str(credential.id),
                    user_id=credential.user_id,
                    exchange=credential.exchange,
                )
            )
            await self._account_repo.update_api_credential(credential)
            await self.uow.commit()
            return UseCaseResult(data=credential)
        except Exception as e:
            return UseCaseResult(
                success=False,
                error=str(e),
                error_code="CREDENTIAL_REVOKE_FAILED",
            )

    async def establish_connection(
        self,
        credential_id: str,
        exchange: str,
        is_testnet: bool = True,
    ) -> UseCaseResult[ExchangeConnection]:
        """Establish a new exchange connection."""
        try:
            connection = ExchangeConnection(
                credential_id=credential_id,
                exchange=exchange,
                is_testnet=is_testnet,
            )
            connection.connect()
            connection.record_event(
                ConnectionEstablished(
                    connection_id=str(connection.id),
                    exchange=exchange,
                    is_testnet=is_testnet,
                )
            )
            await self._account_repo.add_connection(connection)
            await self.uow.commit()
            return UseCaseResult(data=connection)
        except Exception as e:
            return UseCaseResult(
                success=False,
                error=str(e),
                error_code="CONNECTION_FAILED",
            )
