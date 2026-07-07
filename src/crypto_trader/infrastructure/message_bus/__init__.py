"""Message / Event Bus infrastructure.

Provides both in-process event dispatching and
Redis pub/sub for cross-process communication.

Components
----------
- BusEvent / 13 market event types — ``events.py``
- EventBus — central hub combining pub/sub/dispatch — ``bus.py``
- EventPublisher (ABC) + InMemoryPublisher — ``publisher.py``
- EventSubscriber (ABC) + CallbackSubscriber — ``subscriber.py``
- SubscriptionManager — topic routing + wildcard matching — ``subscription_manager.py``
- EventDispatcher — concurrent fan-out with failure isolation — ``dispatcher.py``
"""
from __future__ import annotations

from crypto_trader.infrastructure.message_bus.bus import EventBus
from crypto_trader.infrastructure.message_bus.dispatcher import EventDispatcher
from crypto_trader.infrastructure.message_bus.events import (
    BusEvent,
    CollectorFailed,
    CollectorStarted,
    CollectorStopped,
    FundingRateUpdated,
    Heartbeat,
    LiquidationReceived,
    OHLCVUpdated,
    OpenInterestUpdated,
    OrderBookUpdated,
    TickerUpdated,
    TradeReceived,
)
from crypto_trader.infrastructure.message_bus.publisher import (
    EventPublisher,
    InMemoryPublisher,
)
from crypto_trader.infrastructure.message_bus.subscriber import (
    CallbackSubscriber,
    EventSubscriber,
)
from crypto_trader.infrastructure.message_bus.subscription_manager import (
    EventHandler,
    SubscriptionManager,
)

__all__ = [
    # Bus
    "EventBus",
    # Events
    "BusEvent",
    "TickerUpdated",
    "OHLCVUpdated",
    "OrderBookUpdated",
    "TradeReceived",
    "FundingRateUpdated",
    "OpenInterestUpdated",
    "LiquidationReceived",
    "Heartbeat",
    "CollectorStarted",
    "CollectorStopped",
    "CollectorFailed",
    # Publisher
    "EventPublisher",
    "InMemoryPublisher",
    # Subscriber
    "EventSubscriber",
    "CallbackSubscriber",
    # Subscription
    "SubscriptionManager",
    "EventHandler",
    # Dispatcher
    "EventDispatcher",
]
