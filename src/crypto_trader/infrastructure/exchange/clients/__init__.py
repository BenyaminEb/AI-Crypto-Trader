"""Exchange HTTP clients.

The Exchange Client Layer is responsible **only** for communicating
with exchange APIs. It contains:

- No business logic
- No normalisation
- No persistence
- No event bus

Every method returns **raw exchange payloads** (dicts and lists).
Normalisation happens in the adapter layer above.

See ``docs/exchanges/`` for endpoint documentation per exchange.
"""

from __future__ import annotations

from crypto_trader.infrastructure.exchange.clients.base import BaseExchangeClient
from crypto_trader.infrastructure.exchange.clients.bitunix import BitunixClient
from crypto_trader.infrastructure.exchange.clients.config import ExchangeClientConfig
from crypto_trader.infrastructure.exchange.clients.errors import (
    AuthenticationError,
    ExchangeClientError,
    ExchangeError,
    ExchangeUnavailableError,
    InvalidResponseError,
    NetworkError,
    RateLimitError,
    TimeoutError,
)
from crypto_trader.infrastructure.exchange.clients.kcex import KcexClient
from crypto_trader.infrastructure.exchange.clients.lbank import LbankClient
from crypto_trader.infrastructure.exchange.clients.mexc import MexcClient
from crypto_trader.infrastructure.exchange.clients.ourbit import OurbitClient
from crypto_trader.infrastructure.exchange.clients.registry import (
    ClientRegistry,
    ExchangeClientFactory,
    get_client_registry,
)
from crypto_trader.infrastructure.exchange.clients.toobit import ToobitClient

__all__ = [
    # Base
    "BaseExchangeClient",
    # Config
    "ExchangeClientConfig",
    # Errors
    "AuthenticationError",
    "ExchangeClientError",
    "ExchangeError",
    "ExchangeUnavailableError",
    "InvalidResponseError",
    "NetworkError",
    "RateLimitError",
    "TimeoutError",
    # Registry / Factory
    "ClientRegistry",
    "ExchangeClientFactory",
    "get_client_registry",
    # Concrete clients
    "BitunixClient",
    "KcexClient",
    "LbankClient",
    "MexcClient",
    "OurbitClient",
    "ToobitClient",
]
