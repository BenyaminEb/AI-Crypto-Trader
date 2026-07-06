"""Account domain entities and aggregates.

Manages user accounts, exchange API credentials,
and exchange connection lifecycle.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from crypto_trader.domain.account.value_objects import (
    ApiKeyPermissions,
    ConnectionStatus,
    CredentialPermission,
)
from crypto_trader.domain.common.base import AggregateRoot, DomainEntity, EntityId


class UserId(EntityId):
    """Identifier for a user."""
    pass


class ApiCredentialId(EntityId):
    """Identifier for API credentials."""
    pass


class ExchangeConnectionId(EntityId):
    """Identifier for an exchange connection."""
    pass


@dataclass
class UserSettings:
    """User preferences and application settings."""

    notifications_enabled: bool = True
    email_notifications: bool = True
    push_notifications: bool = False
    dark_mode: bool = True
    default_leverage: int = 1
    default_slippage_tolerance: float = 0.001
    risk_warnings_enabled: bool = True
    language: str = "en"
    timezone: str = "UTC"


class User(AggregateRoot):
    """A platform user (aggregate root).

    Represents a user account with authentication
    and preference management.
    """

    __slots__ = (
        "_id",
        "_username",
        "_email",
        "_is_active",
        "_settings",
        "_created_at",
        "_updated_at",
        "_last_login_at",
    )

    def __init__(
        self,
        username: str,
        email: str,
        settings: UserSettings | None = None,
        user_id: str | None = None,
    ) -> None:
        super().__init__()
        self._id = UserId(user_id)
        self._username = username
        self._email = email
        self._is_active = True
        self._settings = settings or UserSettings()
        self._created_at = datetime.now(timezone.utc)
        self._updated_at = datetime.now(timezone.utc)
        self._last_login_at = None

    @property
    def id(self) -> UserId:
        return self._id

    @property
    def username(self) -> str:
        return self._username

    @property
    def email(self) -> str:
        return self._email

    @property
    def is_active(self) -> bool:
        return self._is_active

    @property
    def settings(self) -> UserSettings:
        return self._settings

    def update_settings(self, settings: UserSettings) -> None:
        """Update user settings."""
        self._settings = settings
        self._updated_at = datetime.now(timezone.utc)

    def record_login(self) -> None:
        """Record a successful login."""
        self._last_login_at = datetime.now(timezone.utc)
        self._updated_at = datetime.now(timezone.utc)

    def deactivate(self) -> None:
        """Deactivate the user account."""
        self._is_active = False
        self._updated_at = datetime.now(timezone.utc)


class ApiCredential(AggregateRoot):
    """API credentials for an exchange connection.

    Stores encrypted API key and secret with permission
    scoping for security.
    """

    __slots__ = (
        "_id",
        "_user_id",
        "_exchange",
        "_api_key_encrypted",
        "_api_secret_encrypted",
        "_passphrase_encrypted",
        "_permissions",
        "_label",
        "_is_active",
        "_last_used_at",
        "_created_at",
        "_updated_at",
    )

    def __init__(
        self,
        user_id: str,
        exchange: str,
        api_key_encrypted: str,
        api_secret_encrypted: str,
        passphrase_encrypted: str | None = None,
        permissions: ApiKeyPermissions | None = None,
        label: str = "",
        credential_id: str | None = None,
    ) -> None:
        super().__init__()
        self._id = ApiCredentialId(credential_id)
        self._user_id = user_id
        self._exchange = exchange
        self._api_key_encrypted = api_key_encrypted
        self._api_secret_encrypted = api_secret_encrypted
        self._passphrase_encrypted = passphrase_encrypted
        self._permissions = permissions or ApiKeyPermissions.default()
        self._label = label
        self._is_active = True
        self._last_used_at = None
        self._created_at = datetime.now(timezone.utc)
        self._updated_at = datetime.now(timezone.utc)

    @property
    def id(self) -> ApiCredentialId:
        return self._id

    @property
    def user_id(self) -> str:
        return self._user_id

    @property
    def exchange(self) -> str:
        return self._exchange

    @property
    def permissions(self) -> ApiKeyPermissions:
        return self._permissions

    @property
    def is_active(self) -> bool:
        return self._is_active

    @property
    def label(self) -> str:
        return self._label

    def mark_used(self) -> None:
        """Record that this credential was recently used."""
        self._last_used_at = datetime.now(timezone.utc)
        self._updated_at = datetime.now(timezone.utc)

    def revoke(self) -> None:
        """Revoke this API credential."""
        self._is_active = False
        self._updated_at = datetime.now(timezone.utc)

    def rotate(
        self,
        new_key_encrypted: str,
        new_secret_encrypted: str,
    ) -> None:
        """Rotate API key and secret."""
        self._api_key_encrypted = new_key_encrypted
        self._api_secret_encrypted = new_secret_encrypted
        self._updated_at = datetime.now(timezone.utc)


class ExchangeConnection(AggregateRoot):
    """An active connection to a cryptocurrency exchange.

    Tracks connection health, rate limits, and
    current session state.
    """

    __slots__ = (
        "_id",
        "_credential_id",
        "_exchange",
        "_status",
        "_is_testnet",
        "_last_heartbeat",
        "_error_message",
        "_rate_limit_remaining",
        "_rate_limit_reset_at",
        "_connected_at",
        "_created_at",
        "_updated_at",
    )

    def __init__(
        self,
        credential_id: str,
        exchange: str,
        is_testnet: bool = True,
        connection_id: str | None = None,
    ) -> None:
        super().__init__()
        self._id = ExchangeConnectionId(connection_id)
        self._credential_id = credential_id
        self._exchange = exchange
        self._status = ConnectionStatus.DISCONNECTED
        self._is_testnet = is_testnet
        self._last_heartbeat = None
        self._error_message = None
        self._rate_limit_remaining = 1200
        self._rate_limit_reset_at = None
        self._connected_at = None
        self._created_at = datetime.now(timezone.utc)
        self._updated_at = datetime.now(timezone.utc)

    @property
    def id(self) -> ExchangeConnectionId:
        return self._id

    @property
    def credential_id(self) -> str:
        return self._credential_id

    @property
    def exchange(self) -> str:
        return self._exchange

    @property
    def status(self) -> ConnectionStatus:
        return self._status

    @property
    def is_testnet(self) -> bool:
        return self._is_testnet

    @property
    def is_connected(self) -> bool:
        return self._status == ConnectionStatus.CONNECTED

    def connect(self) -> None:
        """Mark the connection as established."""
        self._status = ConnectionStatus.CONNECTED
        self._connected_at = datetime.now(timezone.utc)
        self._last_heartbeat = datetime.now(timezone.utc)
        self._error_message = None
        self._updated_at = datetime.now(timezone.utc)

    def disconnect(self) -> None:
        """Mark the connection as disconnected."""
        self._status = ConnectionStatus.DISCONNECTED
        self._updated_at = datetime.now(timezone.utc)

    def heartbeat(self) -> None:
        """Record a successful heartbeat."""
        self._last_heartbeat = datetime.now(timezone.utc)
        self._updated_at = datetime.now(timezone.utc)

    def set_error(self, error_message: str) -> None:
        """Record a connection error."""
        self._status = ConnectionStatus.ERROR
        self._error_message = error_message
        self._updated_at = datetime.now(timezone.utc)

    def update_rate_limit(self, remaining: int, reset_at: datetime) -> None:
        """Update rate limit tracking."""
        self._rate_limit_remaining = remaining
        self._rate_limit_reset_at = reset_at
        self._updated_at = datetime.now(timezone.utc)
