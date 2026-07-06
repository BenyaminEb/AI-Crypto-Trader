"""Account bounded context.

Responsible for:
- Exchange API key management
- User authentication and authorization
- Exchange connection management
- Account settings and preferences
"""

from crypto_trader.domain.account.entities import (
    ApiCredential,
    ApiCredentialId,
    ExchangeConnection,
    ExchangeConnectionId,
    User,
    UserId,
    UserSettings,
)
from crypto_trader.domain.account.value_objects import (
    CredentialPermission,
    ConnectionStatus,
    ApiKeyPermissions,
)
from crypto_trader.domain.account.events import (
    ApiKeyCreated,
    ApiKeyRevoked,
    ConnectionEstablished,
    ConnectionLost,
    UserSettingsUpdated,
)
from crypto_trader.domain.account.repository import AccountRepository

__all__ = [
    "ApiCredential",
    "ApiCredentialId",
    "ExchangeConnection",
    "ExchangeConnectionId",
    "User",
    "UserId",
    "UserSettings",
    "CredentialPermission",
    "ConnectionStatus",
    "ApiKeyPermissions",
    "ApiKeyCreated",
    "ApiKeyRevoked",
    "ConnectionEstablished",
    "ConnectionLost",
    "UserSettingsUpdated",
    "AccountRepository",
]
