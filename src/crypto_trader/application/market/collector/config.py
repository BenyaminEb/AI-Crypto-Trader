"""Collector configuration.

Defines what data to collect, from which exchanges, and how often.
All intervals are in seconds.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar


@dataclass(frozen=True)
class CollectorConfig:
    """Configuration for a single collector data type.

    Attributes:
        data_type: Type of data being collected (``"ticker"``, ``"orderbook"``, etc.).
        interval: Polling interval in seconds.
        symbols: Symbols to poll (e.g. ``["BTC/USDT", "ETH/USDT"]``).
        max_retries: Max retries per poll cycle before skipping.
        retry_delay: Delay between retries in seconds.
        timeout: Per-request timeout in seconds.
    """

    data_type: str = ""
    interval: float = 1.0
    symbols: tuple[str, ...] = ()
    max_retries: int = 3
    retry_delay: float = 0.5
    timeout: float = 30.0

    # Default intervals for each data type
    TICKER_INTERVAL: ClassVar[float] = 1.0
    ORDERBOOK_INTERVAL: ClassVar[float] = 2.0
    TRADES_INTERVAL: ClassVar[float] = 2.0
    OHLCV_INTERVAL: ClassVar[float] = 60.0
    FUNDING_INTERVAL: ClassVar[float] = 300.0
    OPEN_INTEREST_INTERVAL: ClassVar[float] = 300.0


@dataclass(frozen=True)
class CollectorManagerConfig:
    """Top-level configuration for the entire collector system.

    Attributes:
        enabled_exchanges: Exchanges to collect from (empty = all).
        enabled_symbols: Symbols to collect (empty = all from exchange).
        ticker_interval: Ticker polling interval in seconds.
        orderbook_interval: Order book polling interval in seconds.
        trades_interval: Recent trades polling interval in seconds.
        ohlcv_interval: OHLCV polling interval in seconds.
        funding_interval: Funding rate polling interval in seconds.
        open_interest_interval: Open interest polling interval in seconds.
        max_retries: Max retries per poll.
        max_concurrent: Max concurrent poll tasks per collector.
        enabled_data_types: Which data types to collect (empty = all).
    """

    enabled_exchanges: tuple[str, ...] = ()
    enabled_symbols: tuple[str, ...] = ()
    ticker_interval: float = 1.0
    orderbook_interval: float = 2.0
    trades_interval: float = 2.0
    ohlcv_interval: float = 60.0
    funding_interval: float = 300.0
    open_interest_interval: float = 300.0
    max_retries: int = 3
    max_concurrent: int = 5

    enabled_data_types: tuple[str, ...] = (
        "ticker",
        "orderbook",
        "trades",
        "ohlcv",
        "funding_rate",
        "open_interest",
    )
