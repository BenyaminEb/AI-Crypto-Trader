"""Sample exchange API payloads for use in tests.

These are representative payloads based on official exchange API
documentation. They are used in mocked HTTP responses so that tests
never contact real exchanges.

Each exchange has its own section. Payloads are kept separate from
test logic so they can be reused across test modules.
"""

from __future__ import annotations

from typing import Any

# ═══════════════════════════════════════════════════════════════
# Shared / common payloads
# ═══════════════════════════════════════════════════════════════

PING_OK: dict[str, Any] = {}

SERVER_TIME_OK: dict[str, Any] = {
    "serverTime": 1620990789123,
}


def ticker_payload(
    symbol: str = "BTCUSDT",
    bid: str = "67200.00",
    ask: str = "67210.00",
    last: str = "67205.00",
    high: str = "68000.00",
    low: str = "66500.00",
    volume: str = "15234.5",
    quote_volume: str = "1023456789",
    change: str = "345.00",
    change_pct: str = "0.52",
) -> dict[str, Any]:
    """Create a standard 24hr ticker payload."""
    return {
        "symbol": symbol,
        "bidPrice": bid,
        "askPrice": ask,
        "lastPrice": last,
        "highPrice": high,
        "lowPrice": low,
        "volume": volume,
        "quoteVolume": quote_volume,
        "priceChange": change,
        "priceChangePercent": change_pct,
    }


def klines_payload(count: int = 5) -> list[list[Any]]:
    """Create a standard OHLCV klines payload."""
    base = 1620990000000
    interval = 60000
    candles: list[list[Any]] = []
    for i in range(count):
        t = base + i * interval
        candles.append([
            t,                            # open time
            "67100.00",                   # open
            "67200.00",                   # high
            "67050.00",                   # low
            "67180.00",                   # close
            "123.4",                      # volume
            t + interval - 1,             # close time
            "8283824.6",                  # quote volume
            50,                           # trades
            "61.2",                       # taker buy base volume
            "4100000.0",                  # taker buy quote volume
            "0",                          # unused
        ])
    return candles


def depth_payload(
    symbol: str = "BTCUSDT",
) -> dict[str, Any]:
    """Create a standard order book depth payload."""
    return {
        "lastUpdateId": 1027024,
        "bids": [
            ["67200.00", "1.5"],
            ["67190.00", "2.3"],
        ],
        "asks": [
            ["67210.00", "0.8"],
            ["67220.00", "1.2"],
        ],
    }


def trades_payload(count: int = 2) -> list[dict[str, Any]]:
    """Create a standard recent trades payload."""
    return [
        {
            "id": 28457,
            "price": "67200.00",
            "qty": "0.5",
            "quoteQty": "33600.00",
            "time": 1620990789123,
            "isBuyerMaker": True,
            "isBestMatch": True,
        },
        {
            "id": 28458,
            "price": "67205.00",
            "qty": "0.3",
            "quoteQty": "33602.50",
            "time": 1620990789124,
            "isBuyerMaker": False,
            "isBestMatch": True,
        },
    ]


def exchange_info_payload() -> dict[str, Any]:
    """Create a standard exchange info payload."""
    return {
        "timezone": "UTC",
        "serverTime": 1620990789123,
        "symbols": [
            {
                "symbol": "BTCUSDT",
                "status": "TRADING",
                "baseAsset": "BTC",
                "baseAssetPrecision": 8,
                "quoteAsset": "USDT",
                "quotePrecision": 8,
                "orderTypes": ["LIMIT", "MARKET"],
                "filters": [],
            },
            {
                "symbol": "ETHUSDT",
                "status": "TRADING",
                "baseAsset": "ETH",
                "baseAssetPrecision": 8,
                "quoteAsset": "USDT",
                "quotePrecision": 8,
                "orderTypes": ["LIMIT", "MARKET"],
                "filters": [],
            },
        ],
    }


def funding_rate_payload(
    symbol: str = "BTCUSDT",
) -> dict[str, Any]:
    """Create a standard funding rate payload."""
    return {
        "symbol": symbol,
        "fundingRate": "0.0001",
        "fundingTime": 1620990789123,
    }


def open_interest_payload(
    symbol: str = "BTCUSDT",
) -> dict[str, Any]:
    """Create a standard open interest payload."""
    return {
        "symbol": symbol,
        "openInterest": "15423.7",
        "time": 1620990789123,
    }


# ═══════════════════════════════════════════════════════════════
# Error payloads
# ═══════════════════════════════════════════════════════════════

ERROR_429: dict[str, Any] = {"code": -1015, "msg": "Too many requests"}
ERROR_401: dict[str, Any] = {"code": -2015, "msg": "Invalid API-key, IP, or permissions"}
ERROR_403: dict[str, Any] = {"code": -2015, "msg": "Access denied"}
ERROR_500: dict[str, Any] = {"code": -1000, "msg": "Internal error"}
ERROR_MALFORMED: str = "{bad json"
EMPTY_LIST: list[Any] = []
EMPTY_DICT: dict[str, Any] = {}
