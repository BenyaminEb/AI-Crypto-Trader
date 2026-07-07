"""Exchange adapter execution clients — Phase 8.5.

Each adapter wraps a BaseExchangeAdapter (infrastructure layer)
behind the BaseExecutionClient interface (application layer).

Adapters: toobit, ourbit, bitunix, mexc, lbank, kcex.
"""
from __future__ import annotations

from crypto_trader.application.adapters.base import ExchangeExecutionClient
from crypto_trader.application.adapters.bitunix import BitunixExecutionClient
from crypto_trader.application.adapters.kcex import KcexExecutionClient
from crypto_trader.application.adapters.lbank import LbankExecutionClient
from crypto_trader.application.adapters.mexc import MexcExecutionClient
from crypto_trader.application.adapters.ourbit import OurbitExecutionClient
from crypto_trader.application.adapters.registry import (
    ExecutionAdapterFactory,
    ExecutionAdapterRegistry,
)
from crypto_trader.application.adapters.toobit import ToobitExecutionClient

__all__ = [
    "BitunixExecutionClient",
    "ExchangeExecutionClient",
    "ExecutionAdapterFactory",
    "ExecutionAdapterRegistry",
    "KcexExecutionClient",
    "LbankExecutionClient",
    "MexcExecutionClient",
    "OurbitExecutionClient",
    "ToobitExecutionClient",
]
