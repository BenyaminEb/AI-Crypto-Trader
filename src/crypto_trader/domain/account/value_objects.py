"""Account domain value objects."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto


class CredentialPermission(Enum):
    """Permissions for API credentials."""

    READ = "READ"
    TRADE = "TRADE"
    WITHDRAW = "WITHDRAW"
    MARGIN = "MARGIN"
    FUTURES = "FUTURES"
    OPTIONS = "OPTIONS"


class ConnectionStatus(Enum):
    """Status of an exchange connection."""

    CONNECTED = "CONNECTED"
    DISCONNECTED = "DISCONNECTED"
    ERROR = "ERROR"
    RATE_LIMITED = "RATE_LIMITED"
    UNAUTHORIZED = "UNAUTHORIZED"


@dataclass(frozen=True)
class ApiKeyPermissions:
    """Set of permissions granted to an API credential."""

    permissions: frozenset[CredentialPermission]

    @classmethod
    def default(cls) -> ApiKeyPermissions:
        return cls(
            permissions=frozenset({
                CredentialPermission.READ,
                CredentialPermission.TRADE,
            })
        )

    @classmethod
    def read_only(cls) -> ApiKeyPermissions:
        return cls(permissions=frozenset({CredentialPermission.READ}))

    @classmethod
    def full_access(cls) -> ApiKeyPermissions:
        return cls(permissions=frozenset(CredentialPermission))

    def can_trade(self) -> bool:
        return CredentialPermission.TRADE in self.permissions

    def can_read(self) -> bool:
        return CredentialPermission.READ in self.permissions

    def can_withdraw(self) -> bool:
        return CredentialPermission.WITHDRAW in self.permissions
