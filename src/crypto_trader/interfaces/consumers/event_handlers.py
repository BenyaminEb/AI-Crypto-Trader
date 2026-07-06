"""Domain event handlers.

Contains the event handler registrations that react to
domain events across bounded contexts.
"""

from __future__ import annotations

import logging

from crypto_trader.domain.common.base import DomainEvent
from crypto_trader.domain.market.events import PriceUpdated
from crypto_trader.domain.trading.events import OrderPlaced, OrderFilled
from crypto_trader.infrastructure.message_bus.event_publisher import EventPublisher

logger = logging.getLogger("crypto_trader.handlers")


async def on_price_updated(event: PriceUpdated) -> None:
    """Handle a price update event."""
    logger.debug(
        "Price updated: %s @ %s = %s",
        event.symbol,
        event.exchange,
        event.price,
    )
    # Future: revalue positions, check triggers, etc.


async def on_order_placed(event: OrderPlaced) -> None:
    """Handle an order placed event."""
    logger.info(
        "Order placed: %s %s %s @ %s",
        event.symbol,
        event.side,
        event.quantity,
        event.price or "MARKET",
    )
    # Future: update portfolio, notify user, etc.


async def on_order_filled(event: OrderFilled) -> None:
    """Handle an order filled event."""
    logger.info(
        "Order filled: %s %s %f/%f @ %s",
        event.symbol,
        event.side,
        event.filled_quantity,
        event.total_filled,
        event.fill_price,
    )
    # Future: update position, calculate P&L, etc.


def register_all_handlers(publisher: EventPublisher) -> None:
    """Register all domain event handlers with the publisher."""
    publisher.register("PriceUpdated", on_price_updated)
    publisher.register("OrderPlaced", on_order_placed)
    publisher.register("OrderFilled", on_order_filled)

    logger.info("Registered %d event handlers", 3)
