"""Canonical market data enums.

All enums used by the canonical market data models live here.
Every exchange adapter must normalise exchange-specific values
into these enum members before constructing canonical model instances.
"""

from __future__ import annotations

from enum import Enum


class OrderSide(str, Enum):
    """Side of an order or trade.

    Uses uppercase string values for serialisation friendliness.
    """

    BUY = "BUY"
    SELL = "SELL"


class MarketType(str, Enum):
    """Type of market/trading pair.

    - SPOT:       Spot trading (physical settlement)
    - FUTURES:    Futures / perpetual contracts
    - MARGIN:     Margin trading
    - OPTIONS:    Options contracts
    """

    SPOT = "SPOT"
    FUTURES = "FUTURES"
    MARGIN = "MARGIN"
    OPTIONS = "OPTIONS"


class AssetType(str, Enum):
    """Classification of a traded asset.

    - CRYPTO:        Cryptocurrency
    - FIAT:          Government-issued currency
    - TOKEN:         Tokenized asset
    - STABLE_COIN:   Stablecoin (pegged value)
    """

    CRYPTO = "CRYPTO"
    FIAT = "FIAT"
    TOKEN = "TOKEN"
    STABLE_COIN = "STABLE_COIN"
