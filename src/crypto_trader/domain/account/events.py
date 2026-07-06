"""Account domain events."""

from __future__ import annotations

from datetime import datetime, timezone

from crypto_trader.domain.common.base import DomainEvent
from crypto_trader.domain.account.value_objects import (
    ConnectionStatus,
    CredentialPermission,
)


class ApiKeyCreated(DomainEvent):
    """Emitted when new API credentials are stored."""

    def __init__(
        self,
        credential_id: str,
        user_id: str,
        exchange: str,
        label: str,
        permissions: set[CredentialPermission],
        aggregate_id: str | None = None,
    ) -> None:
        super().__init__(aggregate_id=aggregate_id)
        self.credential_id = credential_id
        self.user_id = user_id
        self.exchange = exchange
        self.label = label
        self.permissions = permissions


class ApiKeyRevoked(DomainEvent):
    """Emitted when API credentials are revoked."""

    def __init__(
        self,
        credential_id: str,
        user_id: str,
        exchange: str,
        aggregate_id: str | None = None,
    ) -> None:
        super().__init__(aggregate_id=aggregate_id)
        self.credential_id = credential_id
        self.user_id = user_id
        self.exchange = exchange


class ConnectionEstablished(DomainEvent):
    """Emitted when an exchange connection is established."""

    def __init__(
        self,
        connection_id: str,
        exchange: str,
        is_testnet: bool,
        aggregate_id: str | None = None,
    ) -> None:
        super().__init__(aggregate_id=aggregate_id)
        self.connection_id = connection_id
        self.exchange = exchange
        self.is_testnet = is_testnet


class ConnectionLost(DomainEvent):
    """Emitted when an exchange connection is lost."""

    def __init__(
        self,
        connection_id: str,
        exchange: str,
        error: str,
        aggregate_id: str | None = None,
    ) -> None:
        super().__init__(aggregate_id=aggregate_id)
        self.connection_id = connection_id
        self.exchange = exchange
        self.error = error


class UserSettingsUpdated(DomainEvent):
    """Emitted when user settings are changed."""

    def __init__(
        self,
        user_id: str,
        changed_fields: list[str],
        aggregate_id: str | None = None,
    ) -> None:
        super().__init__(aggregate_id=aggregate_id)
        self.user_id = user_id
        self.changed_fields = changed_fields
