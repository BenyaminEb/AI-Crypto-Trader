"""Client registry and factory.

``ClientRegistry`` maps exchange names to client classes.
``ExchangeClientFactory`` instantiates clients with configuration
from ``AppSettings``.

The factory is the **only** way to create exchange client instances.
Application code never instantiates a client directly.
"""

from __future__ import annotations

from typing import Any

from crypto_trader.infrastructure.exchange.clients.base import BaseExchangeClient
from crypto_trader.infrastructure.exchange.clients.bitunix import BitunixClient
from crypto_trader.infrastructure.exchange.clients.config import ExchangeClientConfig
from crypto_trader.infrastructure.exchange.clients.kcex import KcexClient
from crypto_trader.infrastructure.exchange.clients.lbank import LbankClient
from crypto_trader.infrastructure.exchange.clients.mexc import MexcClient
from crypto_trader.infrastructure.exchange.clients.ourbit import OurbitClient
from crypto_trader.infrastructure.exchange.clients.toobit import ToobitClient

# ────────────────────────────────────────────────────────────────
# ClientRegistry
# ────────────────────────────────────────────────────────────────


class ClientRegistry:
    """Maps exchange names to client classes.

    Every exchange client class is registered here so that the
    factory can look them up by name.
    """

    def __init__(self) -> None:
        self._clients: dict[str, type[BaseExchangeClient]] = {}

    def register(self, name: str, client_cls: type[BaseExchangeClient]) -> None:
        """Register a client class under a normalised name."""
        self._clients[name.strip().lower()] = client_cls

    def get(self, name: str) -> type[BaseExchangeClient] | None:
        """Look up a client class by exchange name."""
        return self._clients.get(name.strip().lower())

    def list(self) -> list[str]:
        """Return sorted list of registered exchange names."""
        return sorted(self._clients.keys())

    def __contains__(self, name: str) -> bool:
        return name.strip().lower() in self._clients

    def __len__(self) -> int:
        return len(self._clients)


# ────────────────────────────────────────────────────────────────
# Default registry — populated with all known exchange clients
# ────────────────────────────────────────────────────────────────

_default_registry: ClientRegistry | None = None


def get_client_registry() -> ClientRegistry:
    """Get or create the default client registry singleton."""
    global _default_registry
    if _default_registry is None:
        _default_registry = ClientRegistry()
        _default_registry.register("toobit", ToobitClient)
        _default_registry.register("mexc", MexcClient)
        _default_registry.register("bitunix", BitunixClient)
        _default_registry.register("lbank", LbankClient)
        _default_registry.register("kcex", KcexClient)
        _default_registry.register("ourbit", OurbitClient)
    return _default_registry


# ────────────────────────────────────────────────────────────────
# ExchangeClientFactory
# ────────────────────────────────────────────────────────────────


class ExchangeClientFactory:
    """Creates configured exchange client instances.

    Reads API keys, secrets, and testnet flags from ``AppSettings``
    and passes them into ``ExchangeClientConfig`` for each exchange.
    """

    def __init__(self, registry: ClientRegistry | None = None) -> None:
        self._registry = registry or get_client_registry()
        from crypto_trader.config.settings import get_settings
        self._settings = get_settings()

    def create(self, name: str, **overrides: Any) -> BaseExchangeClient:
        """Create a configured client for the named exchange.

        Args:
            name: Exchange name (``"toobit"``, ``"mexc"``, etc.).
            **overrides: Override any ``ExchangeClientConfig`` field.

        Returns:
            A ready-to-use exchange client instance.

        Raises:
            ValueError: If the exchange is not registered.
        """
        client_cls = self._registry.get(name)
        if client_cls is None:
            raise ValueError(
                f"Unknown exchange client '{name}'. "
                f"Available: {', '.join(self._registry.list()) or '(none)'}"
            )

        exchange_upper = name.upper()
        api_key: str = getattr(self._settings, f"{exchange_upper}_API_KEY", "")
        api_secret: str = getattr(self._settings, f"{exchange_upper}_API_SECRET", "")
        testnet: bool = getattr(self._settings, f"{exchange_upper}_TESTNET", True)

        config_kwargs: dict[str, Any] = {
            "api_key": api_key,
            "api_secret": api_secret,
            "testnet": testnet,
        }
        config_kwargs.update(overrides)

        config = ExchangeClientConfig.for_exchange(name, **config_kwargs)
        return client_cls(config)

    def list_available(self) -> list[str]:
        """List all exchange names that can be created."""
        return self._registry.list()
