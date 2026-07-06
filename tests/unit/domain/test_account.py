"""Tests for account domain entities."""

from __future__ import annotations

from crypto_trader.domain.account.entities import (
    ApiCredential,
    ExchangeConnection,
    User,
    UserSettings,
)
from crypto_trader.domain.account.value_objects import (
    ApiKeyPermissions,
    ConnectionStatus,
    CredentialPermission,
)


class TestUser:
    """Tests for User aggregate root."""

    def test_creation(self) -> None:
        user = User(username="testuser", email="test@example.com")
        assert user.username == "testuser"
        assert user.email == "test@example.com"
        assert user.is_active

    def test_deactivation(self) -> None:
        user = User(username="testuser", email="test@example.com")
        user.deactivate()
        assert not user.is_active

    def test_update_settings(self) -> None:
        user = User(username="testuser", email="test@example.com")
        new_settings = UserSettings(
            notifications_enabled=False,
            dark_mode=True,
        )
        user.update_settings(new_settings)
        assert not user.settings.notifications_enabled
        assert user.settings.dark_mode


class TestApiCredential:
    """Tests for ApiCredential entity."""

    def test_creation(self) -> None:
        credential = ApiCredential(
            user_id="user-1",
            exchange="BINANCE",
            api_key_encrypted="encrypted-key",
            api_secret_encrypted="encrypted-secret",
            label="My Trading Key",
        )
        assert credential.exchange == "BINANCE"
        assert credential.is_active
        assert credential.label == "My Trading Key"

    def test_revoke(self) -> None:
        credential = ApiCredential(
            user_id="user-1",
            exchange="BINANCE",
            api_key_encrypted="encrypted-key",
            api_secret_encrypted="encrypted-secret",
        )
        credential.revoke()
        assert not credential.is_active


class TestExchangeConnection:
    """Tests for ExchangeConnection entity."""

    def test_creation(self) -> None:
        conn = ExchangeConnection(
            credential_id="cred-1",
            exchange="BINANCE",
            is_testnet=True,
        )
        assert conn.status == ConnectionStatus.DISCONNECTED
        assert not conn.is_connected

    def test_connect(self) -> None:
        conn = ExchangeConnection(
            credential_id="cred-1",
            exchange="BINANCE",
        )
        conn.connect()
        assert conn.is_connected
        assert conn.status == ConnectionStatus.CONNECTED

    def test_disconnect(self) -> None:
        conn = ExchangeConnection(
            credential_id="cred-1",
            exchange="BINANCE",
        )
        conn.connect()
        conn.disconnect()
        assert conn.status == ConnectionStatus.DISCONNECTED

    def test_set_error(self) -> None:
        conn = ExchangeConnection(
            credential_id="cred-1",
            exchange="BINANCE",
        )
        conn.set_error("Rate limit exceeded")
        assert conn.status == ConnectionStatus.ERROR
