"""Normalizer protocol (strategy interface).

Each exchange produces raw payloads with different field names,
types, and formats. A normalizer converts one exchange-specific
raw payload into the canonical domain model for that data type.

Collectors depend on this interface — they do not know which
exchange or normalizer they are working with.

Implementations live in ``application/market/normalizers/``
(separate module, to be implemented in a future phase).
"""

from __future__ import annotations

import abc
from typing import Any

from crypto_trader.domain.market.models import (
    FundingRate,
    OHLCV,
    OpenInterest,
    OrderBook,
    Ticker,
    Trade,
)


class DataNormalizer(abc.ABC):
    """Abstract normalizer from raw exchange payload to canonical model.

    One instance per exchange per data type.
    """

    @abc.abstractmethod
    async def normalize_ticker(self, raw: dict[str, Any], exchange: str, symbol: str) -> Ticker:
        """Convert a raw ticker payload into a canonical ``Ticker``."""

    @abc.abstractmethod
    async def normalize_ohlcv(
        self, raw: list[list[Any]], exchange: str, symbol: str, timeframe: str
    ) -> list[OHLCV]:
        """Convert raw OHLCV klines into canonical ``OHLCV`` models."""

    @abc.abstractmethod
    async def normalize_orderbook(self, raw: dict[str, Any], exchange: str, symbol: str) -> OrderBook:
        """Convert a raw order book payload into a canonical ``OrderBook``."""

    @abc.abstractmethod
    async def normalize_trades(
        self, raw: list[dict[str, Any]], exchange: str, symbol: str
    ) -> list[Trade]:
        """Convert raw trade payloads into canonical ``Trade`` models."""

    @abc.abstractmethod
    async def normalize_funding_rate(
        self, raw: dict[str, Any], exchange: str, symbol: str
    ) -> FundingRate:
        """Convert a raw funding rate payload into a canonical ``FundingRate``."""

    @abc.abstractmethod
    async def normalize_open_interest(
        self, raw: dict[str, Any], exchange: str, symbol: str
    ) -> OpenInterest:
        """Convert a raw open interest payload into a canonical ``OpenInterest``."""
