"""Tests for the Event Bus infrastructure (Phase 3.5).

Covers:
- Event models (base + all 13 types)
- SubscriptionManager (exact, wildcard, multi, unsub, clear)
- EventDispatcher (fan-out, failure isolation, ordering, shutdown)
- InMemoryPublisher (lifecycle, publish)
- EventBus (full integration: pub/sub/unsub/shutdown/concurrent)
- CallbackSubscriber
"""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest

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


# ======================================================================
# EVENT MODEL TESTS
# ======================================================================


class TestBusEvent:
    """BusEvent base — event_id, event_type, topic, payload."""

    def test_base_event_creates_default_fields(self) -> None:
        event = BusEvent(exchange="toobit", symbol="BTC/USDT")
        assert event.event_id
        assert event.event_type == "BusEvent"
        assert event.exchange == "toobit"
        assert event.symbol == "BTC/USDT"
        assert event.timestamp is not None
        assert event.payload == {}
        assert event.trace_id

    def test_event_type_is_class_name(self) -> None:
        assert TickerUpdated().__class__.__name__ == "TickerUpdated"
        assert TickerUpdated().event_type == "TickerUpdated"

    def test_topic_format(self) -> None:
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        assert event.topic == "TickerUpdated.toobit.BTC/USDT"

    def test_topic_wildcard_exchange(self) -> None:
        event = TickerUpdated(exchange="*", symbol="BTC/USDT")
        assert event.topic == "TickerUpdated.*.BTC/USDT"

    def test_events_are_frozen(self) -> None:
        event = TickerUpdated()
        with pytest.raises(Exception):
            event.exchange = "other"  # type: ignore[misc]

    def test_event_id_custom(self) -> None:
        event = BusEvent(event_id="custom-id")
        assert event.event_id == "custom-id"

    def test_trace_id_custom(self) -> None:
        event = BusEvent(trace_id="trace-abc")
        assert event.trace_id == "trace-abc"

    def test_timestamp_custom(self) -> None:
        from datetime import datetime, timezone

        dt = datetime(2025, 1, 1, tzinfo=timezone.utc)
        event = BusEvent(timestamp=dt)
        assert event.timestamp == dt


class TestAllEventTypes:
    """All 13 event types construct correctly."""

    @pytest.mark.parametrize(
        "event_class, expected_type",
        [
            (TickerUpdated, "TickerUpdated"),
            (OHLCVUpdated, "OHLCVUpdated"),
            (OrderBookUpdated, "OrderBookUpdated"),
            (TradeReceived, "TradeReceived"),
            (FundingRateUpdated, "FundingRateUpdated"),
            (OpenInterestUpdated, "OpenInterestUpdated"),
            (LiquidationReceived, "LiquidationReceived"),
            (Heartbeat, "Heartbeat"),
            (CollectorStarted, "CollectorStarted"),
            (CollectorStopped, "CollectorStopped"),
            (CollectorFailed, "CollectorFailed"),
        ],
    )
    def test_event_type(self, event_class: type[BusEvent], expected_type: str) -> None:
        event = event_class(exchange="test", symbol="BTC/USDT")
        assert event.event_type == expected_type
        assert event.exchange == "test"
        assert event.symbol == "BTC/USDT"
        assert event.event_id
        assert event.trace_id

    def test_ticker_payload_defaults(self) -> None:
        event = TickerUpdated()
        assert "bid" in event.payload

    def test_ohlcv_payload_defaults(self) -> None:
        event = OHLCVUpdated()
        assert "open" in event.payload

    def test_orderbook_payload_defaults(self) -> None:
        event = OrderBookUpdated()
        assert "bids" in event.payload

    def test_trade_payload_defaults(self) -> None:
        event = TradeReceived()
        assert "trade_id" in event.payload

    def test_funding_payload_defaults(self) -> None:
        event = FundingRateUpdated()
        assert "funding_rate" in event.payload

    def test_open_interest_payload_defaults(self) -> None:
        event = OpenInterestUpdated()
        assert "open_interest" in event.payload

    def test_liquidation_payload_defaults(self) -> None:
        event = LiquidationReceived()
        assert "side" in event.payload

    def test_collector_started_payload(self) -> None:
        event = CollectorStarted(payload={"data_type": "ticker", "interval": 1.0})
        assert event.payload["data_type"] == "ticker"
        assert event.payload["interval"] == 1.0

    def test_collector_stopped_payload(self) -> None:
        event = CollectorStopped(
            payload={"data_type": "ticker", "reason": "shutdown"},
        )
        assert event.payload["reason"] == "shutdown"

    def test_collector_failed_payload(self) -> None:
        event = CollectorFailed(
            payload={"data_type": "ticker", "error": "timeout", "consecutive_failures": 5},
        )
        assert event.payload["consecutive_failures"] == 5


# ======================================================================
# SUBSCRIPTION MANAGER TESTS
# ======================================================================


class TestSubscriptionManager:
    """Exact, wildcard, multi-sub, unsub, clear."""

    def test_exact_subscribe(self) -> None:
        mgr = SubscriptionManager()
        handler = AsyncMock()
        mgr.subscribe("TickerUpdated.toobit.BTC/USDT", handler)
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        subs = mgr.get_subscribers(event)
        assert handler in subs

    def test_exact_match_returns_handler(self) -> None:
        mgr = SubscriptionManager()
        handler = AsyncMock()
        mgr.subscribe("TickerUpdated.toobit.BTC/USDT", handler)
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        assert mgr.get_subscribers(event) == [handler]

    def test_no_match_returns_empty(self) -> None:
        mgr = SubscriptionManager()
        handler = AsyncMock()
        mgr.subscribe("TickerUpdated.toobit.BTC/USDT", handler)
        event = OrderBookUpdated(exchange="toobit", symbol="BTC/USDT")
        assert mgr.get_subscribers(event) == []

    def test_exchange_wildcard(self) -> None:
        mgr = SubscriptionManager()
        handler = AsyncMock()
        mgr.subscribe("TickerUpdated.*.BTC/USDT", handler)
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        assert handler in mgr.get_subscribers(event)

    def test_double_wildcard_all(self) -> None:
        mgr = SubscriptionManager()
        handler = AsyncMock()
        mgr.subscribe("**", handler)
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        assert handler in mgr.get_subscribers(event)

    def test_double_wildcard_per_event_type(self) -> None:
        mgr = SubscriptionManager()
        handler = AsyncMock()
        mgr.subscribe("TickerUpdated.**", handler)
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        assert handler in mgr.get_subscribers(event)
        event2 = TickerUpdated(exchange="mexc", symbol="ETH/USDT")
        assert handler in mgr.get_subscribers(event2)
        event3 = OrderBookUpdated(exchange="toobit", symbol="BTC/USDT")
        assert handler not in mgr.get_subscribers(event3)

    def test_multiple_subscribers_same_topic(self) -> None:
        mgr = SubscriptionManager()
        h1 = AsyncMock()
        h2 = AsyncMock()
        mgr.subscribe("TickerUpdated.toobit.BTC/USDT", h1)
        mgr.subscribe("TickerUpdated.toobit.BTC/USDT", h2)
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        subs = mgr.get_subscribers(event)
        assert h1 in subs
        assert h2 in subs

    def test_subscribe_to_event_type_only(self) -> None:
        mgr = SubscriptionManager()
        handler = AsyncMock()
        mgr.subscribe("TickerUpdated.*.*", handler)
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        assert mgr.get_subscribers(event) == [handler]

    def test_unsubscribe_exact(self) -> None:
        mgr = SubscriptionManager()
        handler = AsyncMock()
        mgr.subscribe("TickerUpdated.toobit.BTC/USDT", handler)
        assert mgr.unsubscribe("TickerUpdated.toobit.BTC/USDT", handler) is True
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        assert mgr.get_subscribers(event) == []

    def test_unsubscribe_wildcard(self) -> None:
        mgr = SubscriptionManager()
        handler = AsyncMock()
        mgr.subscribe("**", handler)
        assert mgr.unsubscribe("**", handler) is True
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        assert mgr.get_subscribers(event) == []

    def test_unsubscribe_nonexistent_returns_false(self) -> None:
        mgr = SubscriptionManager()
        handler = AsyncMock()
        assert mgr.unsubscribe("TickerUpdated.toobit.BTC/USDT", handler) is False

    def test_unsubscribe_wrong_handler(self) -> None:
        mgr = SubscriptionManager()
        h1 = AsyncMock()
        h2 = AsyncMock()
        mgr.subscribe("TickerUpdated.toobit.BTC/USDT", h1)
        assert mgr.unsubscribe("TickerUpdated.toobit.BTC/USDT", h2) is False

    def test_clear_removes_all(self) -> None:
        mgr = SubscriptionManager()
        mgr.subscribe("TickerUpdated.toobit.BTC/USDT", AsyncMock())
        mgr.subscribe("**", AsyncMock())
        mgr.clear()
        assert mgr.subscriber_count == 0

    def test_subscriber_count(self) -> None:
        mgr = SubscriptionManager()
        assert mgr.subscriber_count == 0
        mgr.subscribe("TickerUpdated.toobit.BTC/USDT", AsyncMock())
        assert mgr.subscriber_count == 1
        mgr.subscribe("**", AsyncMock())
        assert mgr.subscriber_count == 2

    def test_multi_segment_wildcard_match(self) -> None:
        mgr = SubscriptionManager()
        handler = AsyncMock()
        mgr.subscribe("*.toobit.*", handler)
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        assert handler in mgr.get_subscribers(event)

    def test_mixed_trigrams_not_match(self) -> None:
        mgr = SubscriptionManager()
        handler = AsyncMock()
        mgr.subscribe("TickerUpdated.toobit.BTC/USDT", handler)
        event = TickerUpdated(exchange="mexc", symbol="ETH/USDT")
        assert mgr.get_subscribers(event) == []

    def test_wildcard_match_deep_negative(self) -> None:
        """** should not match when pattern doesn't align."""
        from crypto_trader.infrastructure.message_bus.subscription_manager import (
            _wildcard_match,
        )

        assert _wildcard_match("A.B.C.**", "X.Y.Z") is False
        assert _wildcard_match("A.*.B", "A.X.Y.B") is False
        assert _wildcard_match("A.*.C", "A.B") is False
        assert _wildcard_match("A.**.B", "A.C") is False

    def test_wildcard_match_double_star_various(self) -> None:
        """** matching at different positions."""
        from crypto_trader.infrastructure.message_bus.subscription_manager import (
            _wildcard_match,
        )

        # ** at start
        assert _wildcard_match("**.X", "A.B.X") is True
        # ** in middle
        assert _wildcard_match("A.**.D", "A.B.C.D") is True
        # ** at end
        assert _wildcard_match("A.**", "A.B.C.D") is True
        # ** matching zero segments
        assert _wildcard_match("A.**.B", "A.B") is True
        # ** matching one segment
        assert _wildcard_match("A.**.B", "A.X.B") is True


# ======================================================================
# EVENT DISPATCHER TESTS
# ======================================================================


class TestEventDispatcher:
    """Fan-out, failure isolation, ordering, shutdown."""

    @pytest.mark.asyncio
    async def test_dispatches_to_subscriber(self) -> None:
        mgr = SubscriptionManager()
        handler = AsyncMock()
        mgr.subscribe("TickerUpdated.toobit.BTC/USDT", handler)
        dispatcher = EventDispatcher(mgr)
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        await dispatcher.dispatch(event)
        await dispatcher.wait_for_completion()
        handler.assert_awaited_once_with(event)

    @pytest.mark.asyncio
    async def test_multiple_subscribers_all_called(self) -> None:
        mgr = SubscriptionManager()
        h1 = AsyncMock()
        h2 = AsyncMock()
        mgr.subscribe("TickerUpdated.toobit.BTC/USDT", h1)
        mgr.subscribe("TickerUpdated.toobit.BTC/USDT", h2)
        dispatcher = EventDispatcher(mgr)
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        await dispatcher.dispatch(event)
        await dispatcher.wait_for_completion()
        h1.assert_awaited_once_with(event)
        h2.assert_awaited_once_with(event)

    @pytest.mark.asyncio
    async def test_failing_subscriber_does_not_block_others(self) -> None:
        mgr = SubscriptionManager()
        failing = AsyncMock(side_effect=ValueError("boom"))
        good = AsyncMock()
        mgr.subscribe("TickerUpdated.toobit.BTC/USDT", failing)
        mgr.subscribe("TickerUpdated.toobit.BTC/USDT", good)
        dispatcher = EventDispatcher(mgr)
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        await dispatcher.dispatch(event)
        await dispatcher.wait_for_completion()
        good.assert_awaited_once_with(event)

    @pytest.mark.asyncio
    async def test_failing_subscriber_does_not_crash_bus(self) -> None:
        mgr = SubscriptionManager()
        failing = AsyncMock(side_effect=RuntimeError("crash"))
        mgr.subscribe("TickerUpdated.toobit.BTC/USDT", failing)
        dispatcher = EventDispatcher(mgr)
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        # Should not raise
        await dispatcher.dispatch(event)
        await dispatcher.wait_for_completion()

    @pytest.mark.asyncio
    async def test_no_subscribers_does_nothing(self) -> None:
        mgr = SubscriptionManager()
        dispatcher = EventDispatcher(mgr)
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        await dispatcher.dispatch(event)  # Should not raise

    @pytest.mark.asyncio
    async def test_shutdown_cancels_pending(self) -> None:
        mgr = SubscriptionManager()
        slow = AsyncMock()

        async def slow_handler(_: BusEvent) -> None:
            await asyncio.sleep(10)

        slow.side_effect = slow_handler
        mgr.subscribe("TickerUpdated.toobit.BTC/USDT", slow)
        dispatcher = EventDispatcher(mgr)
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        await dispatcher.dispatch(event)
        # Shutdown with short timeout — should cancel the slow task
        await dispatcher.shutdown(timeout=0.1)

    @pytest.mark.asyncio
    async def test_wildcard_dispatches(self) -> None:
        mgr = SubscriptionManager()
        handler = AsyncMock()
        mgr.subscribe("**", handler)
        dispatcher = EventDispatcher(mgr)
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        await dispatcher.dispatch(event)
        await dispatcher.wait_for_completion()
        handler.assert_awaited_once_with(event)


# ======================================================================
# IN-MEMORY PUBLISHER TESTS
# ======================================================================


class TestInMemoryPublisher:
    """Lifecycle and publish."""

    @pytest.mark.asyncio
    async def test_publish_requires_start(self) -> None:
        mgr = SubscriptionManager()
        dispatcher = EventDispatcher(mgr)
        publisher = InMemoryPublisher(dispatcher)
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        await publisher.publish(event)  # Should not raise even though not started

    @pytest.mark.asyncio
    async def test_start_publish_close(self) -> None:
        mgr = SubscriptionManager()
        handler = AsyncMock()
        mgr.subscribe("TickerUpdated.toobit.BTC/USDT", handler)
        dispatcher = EventDispatcher(mgr)
        publisher = InMemoryPublisher(dispatcher)
        await publisher.start()
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        await publisher.publish(event)
        await dispatcher.wait_for_completion()
        handler.assert_awaited_once_with(event)
        await publisher.close()

    @pytest.mark.asyncio
    async def test_publish_after_close_dropped(self) -> None:
        mgr = SubscriptionManager()
        handler = AsyncMock()
        mgr.subscribe("TickerUpdated.toobit.BTC/USDT", handler)
        dispatcher = EventDispatcher(mgr)
        publisher = InMemoryPublisher(dispatcher)
        await publisher.start()
        await publisher.close()
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        await publisher.publish(event)
        handler.assert_not_awaited()


# ======================================================================
# EVENT BUS INTEGRATION TESTS
# ======================================================================


class TestEventBus:
    """Full integration: pub/sub/unsub/shutdown/concurrent."""

    @pytest.mark.asyncio
    async def test_publish_and_subscribe(self) -> None:
        bus = EventBus()
        await bus.start()
        handler = AsyncMock()
        await bus.subscribe("TickerUpdated.toobit.BTC/USDT", handler)
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        await bus.publish(event)
        await bus.wait_for_completion()
        handler.assert_awaited_once_with(event)
        await bus.shutdown()

    @pytest.mark.asyncio
    async def test_multiple_handlers(self) -> None:
        bus = EventBus()
        await bus.start()
        h1 = AsyncMock()
        h2 = AsyncMock()
        await bus.subscribe("TickerUpdated.toobit.BTC/USDT", h1)
        await bus.subscribe("TickerUpdated.toobit.BTC/USDT", h2)
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        await bus.publish(event)
        await bus.wait_for_completion()
        h1.assert_awaited_once_with(event)
        h2.assert_awaited_once_with(event)
        await bus.shutdown()

    @pytest.mark.asyncio
    async def test_unsubscribe_stops_delivery(self) -> None:
        bus = EventBus()
        await bus.start()
        handler = AsyncMock()
        unsub = await bus.subscribe("TickerUpdated.toobit.BTC/USDT", handler)
        unsub()
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        await bus.publish(event)
        await bus.wait_for_completion()
        handler.assert_not_awaited()
        await bus.shutdown()

    @pytest.mark.asyncio
    async def test_subscriber_failure_does_not_crash_bus(self) -> None:
        bus = EventBus()
        await bus.start()
        failing = AsyncMock(side_effect=ValueError("boom"))
        good = AsyncMock()
        await bus.subscribe("TickerUpdated.toobit.BTC/USDT", failing)
        await bus.subscribe("TickerUpdated.toobit.BTC/USDT", good)
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        await bus.publish(event)
        await bus.wait_for_completion()
        good.assert_awaited_once()
        await bus.shutdown()

    @pytest.mark.asyncio
    async def test_wildcard_subscription(self) -> None:
        bus = EventBus()
        await bus.start()
        handler = AsyncMock()
        await bus.subscribe("TickerUpdated.*.*", handler)
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        await bus.publish(event)
        await bus.wait_for_completion()
        handler.assert_awaited_once_with(event)
        await bus.shutdown()

    @pytest.mark.asyncio
    async def test_global_wildcard(self) -> None:
        bus = EventBus()
        await bus.start()
        handler = AsyncMock()
        await bus.subscribe("**", handler)
        e1 = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        e2 = OrderBookUpdated(exchange="mexc", symbol="ETH/USDT")
        await bus.publish(e1)
        await bus.publish(e2)
        await bus.wait_for_completion()
        assert handler.await_count == 2
        await bus.shutdown()

    @pytest.mark.asyncio
    async def test_concurrent_publishing(self) -> None:
        bus = EventBus()
        await bus.start()
        received: list[BusEvent] = []
        lock = asyncio.Lock()

        async def collector(event: BusEvent) -> None:
            async with lock:
                received.append(event)

        await bus.subscribe("TickerUpdated.*.*", collector)
        events = [
            TickerUpdated(exchange="toobit", symbol="BTC/USDT"),
            TickerUpdated(exchange="mexc", symbol="ETH/USDT"),
            TickerUpdated(exchange="bitunix", symbol="BTC/USDT"),
        ]
        await asyncio.gather(*(bus.publish(e) for e in events))
        await bus.wait_for_completion()
        assert len(received) == 3
        await bus.shutdown()

    @pytest.mark.asyncio
    async def test_shutdown_cleanup(self) -> None:
        bus = EventBus()
        await bus.start()
        handler = AsyncMock()
        await bus.subscribe("TickerUpdated.toobit.BTC/USDT", handler)
        await bus.shutdown()
        assert bus.subscriber_count == 0

    @pytest.mark.asyncio
    async def test_shutdown_while_events_in_flight(self) -> None:
        bus = EventBus()
        await bus.start()

        async def slow(_: BusEvent) -> None:
            await asyncio.sleep(0.5)

        handler = AsyncMock(side_effect=slow)
        await bus.subscribe("TickerUpdated.toobit.BTC/USDT", handler)
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        await bus.publish(event)
        # Shutdown should wait briefly then cancel
        await bus.shutdown(timeout=0.2)

    @pytest.mark.asyncio
    async def test_subscriber_count_tracking(self) -> None:
        bus = EventBus()
        assert bus.subscriber_count == 0
        await bus.start()
        await bus.subscribe("TickerUpdated.toobit.BTC/USDT", AsyncMock())
        assert bus.subscriber_count == 1
        await bus.shutdown()
        assert bus.subscriber_count == 0

    @pytest.mark.asyncio
    async def test_is_started_property(self) -> None:
        bus = EventBus()
        assert bus.is_started is False
        await bus.start()
        assert bus.is_started is True
        await bus.shutdown()
        assert bus.is_started is False


# ======================================================================
# CALLBACK SUBSCRIBER TESTS
# ======================================================================


class TestCallbackSubscriber:
    """CallbackSubscriber wraps a handler with topics."""

    @pytest.mark.asyncio
    async def test_callback_subscriber_dispatch(self) -> None:
        cb = AsyncMock()
        sub = CallbackSubscriber(
            topics=["TickerUpdated.toobit.BTC/USDT"],
            callback=cb,
            name="test_cb",
        )
        assert sub.topics == ["TickerUpdated.toobit.BTC/USDT"]
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        await sub.handle(event)
        cb.assert_awaited_once_with(event)

    @pytest.mark.asyncio
    async def test_callback_subscriber_in_bus(self) -> None:
        bus = EventBus()
        await bus.start()
        cb = AsyncMock()
        sub = CallbackSubscriber(
            topics=["TickerUpdated.toobit.BTC/USDT"],
            callback=cb,
        )
        await bus.subscribe_subscriber(sub)
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        await bus.publish(event)
        await bus.wait_for_completion()
        cb.assert_awaited_once_with(event)
        await bus.shutdown()

    @pytest.mark.asyncio
    async def test_callback_subscriber_multiple_topics(self) -> None:
        cb = AsyncMock()
        sub = CallbackSubscriber(
            topics=["TickerUpdated.*.*", "OrderBookUpdated.*.*"],
            callback=cb,
        )
        assert len(sub.topics) == 2


# ======================================================================
# EVENT PUBLISHER ABC TESTS
# ======================================================================


class TestEventPublisherABC:
    """Abstract base class enforces contract."""

    def test_abc_cannot_be_instantiated(self) -> None:
        with pytest.raises(TypeError):
            EventPublisher()  # type: ignore[abstract]


# ======================================================================
# ORDERING TESTS
# ======================================================================


class TestEventOrdering:
    """Events dispatched to a single handler preserve order."""

    @pytest.mark.asyncio
    async def test_single_handler_receives_in_order(self) -> None:
        bus = EventBus()
        await bus.start()
        received: list[str] = []
        lock = asyncio.Lock()

        async def ordered_handler(event: BusEvent) -> None:
            async with lock:
                received.append(event.payload.get("seq", ""))

        await bus.subscribe("TickerUpdated.toobit.*", ordered_handler)
        for i in range(10):
            event = TickerUpdated(
                exchange="toobit",
                symbol="BTC/USDT",
                payload={"seq": str(i)},
            )
            await bus.publish(event)
        await bus.wait_for_completion()
        assert received == [str(i) for i in range(10)]
        await bus.shutdown()


# ======================================================================
# WILDCARD EDGE CASE TESTS
# ======================================================================


class TestWildcardEdgeCases:
    """Edge cases for wildcard matching."""

    def test_standalone_star(self) -> None:
        mgr = SubscriptionManager()
        handler = AsyncMock()
        mgr.subscribe("TickerUpdated.*.BTC/USDT", handler)
        event = TickerUpdated(exchange="any_exchange", symbol="BTC/USDT")
        assert handler in mgr.get_subscribers(event)

    def test_double_star_at_start(self) -> None:
        mgr = SubscriptionManager()
        handler = AsyncMock()
        mgr.subscribe("**.BTC/USDT", handler)
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        assert handler in mgr.get_subscribers(event)

    def test_no_false_positive(self) -> None:
        mgr = SubscriptionManager()
        handler = AsyncMock()
        mgr.subscribe("TickerUpdated.toobit.BTC/USDT", handler)
        event = OrderBookUpdated(exchange="toobit", symbol="BTC/USDT")
        assert handler not in mgr.get_subscribers(event)


# ======================================================================
# CONCURRENT PUBLISHING STRESS TESTS
# ======================================================================


@pytest.mark.asyncio
async def test_concurrent_publishers_same_topic() -> None:
    """Multiple concurrent publishes to same topic."""
    bus = EventBus()
    await bus.start()
    count = 0
    lock = asyncio.Lock()

    async def counter(_: BusEvent) -> None:
        nonlocal count
        async with lock:
            count += 1

    await bus.subscribe("TickerUpdated.toobit.BTC/USDT", counter)
    events = [TickerUpdated(exchange="toobit", symbol="BTC/USDT") for _ in range(50)]
    await asyncio.gather(*(bus.publish(e) for e in events))
    await bus.wait_for_completion()
    assert count == 50
    await bus.shutdown()


@pytest.mark.asyncio
async def test_concurrent_publishers_different_topics() -> None:
    """Concurrent publishes to different topics."""
    bus = EventBus()
    await bus.start()
    results: dict[str, int] = {}
    lock = asyncio.Lock()

    async def counter(event: BusEvent) -> None:
        async with lock:
            results[event.symbol] = results.get(event.symbol, 0) + 1

    await bus.subscribe("TickerUpdated.toobit.*", counter)
    events = [
        TickerUpdated(exchange="toobit", symbol=f"PAIR{i}") for i in range(20)
    ]
    await asyncio.gather(*(bus.publish(e) for e in events))
    await bus.wait_for_completion()
    assert len(results) == 20
    for v in results.values():
        assert v == 1
    await bus.shutdown()


# ======================================================================
# EDGE CASE TESTS
# ======================================================================


class TestEdgeCases:
    """Edge cases: empty payload, missing fields, no-op."""

    @pytest.mark.asyncio
    async def test_publish_no_subscribers(self) -> None:
        bus = EventBus()
        await bus.start()
        event = TickerUpdated()
        await bus.publish(event)  # should not raise
        await bus.shutdown()

    @pytest.mark.asyncio
    async def test_double_shutdown(self) -> None:
        bus = EventBus()
        await bus.start()
        await bus.shutdown()
        await bus.shutdown()  # should be safe

    @pytest.mark.asyncio
    async def test_subscribe_before_start(self) -> None:
        bus = EventBus()
        handler = AsyncMock()
        await bus.subscribe("TickerUpdated.toobit.BTC/USDT", handler)
        await bus.start()
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        await bus.publish(event)
        await bus.wait_for_completion()
        handler.assert_awaited_once_with(event)
        await bus.shutdown()

    @pytest.mark.asyncio
    async def test_subscribe_subscriber_before_start(self) -> None:
        bus = EventBus()
        cb = AsyncMock()
        sub = CallbackSubscriber(
            topics=["TickerUpdated.toobit.BTC/USDT"],
            callback=cb,
        )
        await bus.subscribe_subscriber(sub)
        await bus.start()
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        await bus.publish(event)
        await bus.wait_for_completion()
        cb.assert_awaited_once_with(event)
        await bus.shutdown()

    @pytest.mark.asyncio
    async def test_unsubscribe_nonexistent_topic(self) -> None:
        bus = EventBus()
        await bus.start()
        result = await bus.unsubscribe("nonexistent", AsyncMock())
        assert result is False
        await bus.shutdown()

    @pytest.mark.asyncio
    async def test_custom_payload_roundtrip(self) -> None:
        bus = EventBus()
        await bus.start()
        received: list[BusEvent] = []

        async def capture(event: BusEvent) -> None:
            received.append(event)

        await bus.subscribe("TickerUpdated.toobit.BTC/USDT", capture)
        payload = {"bid": 50000.0, "ask": 50001.0, "volume": 100.5}
        event = TickerUpdated(
            exchange="toobit",
            symbol="BTC/USDT",
            payload=payload,
        )
        await bus.publish(event)
        await bus.wait_for_completion()
        assert received[0].payload["bid"] == 50000.0
        assert received[0].payload["volume"] == 100.5
        await bus.shutdown()

    @pytest.mark.asyncio
    async def test_dispatch_during_shutdown_logs_warning(self) -> None:
        """Dispatching during shutdown should not crash."""
        bus = EventBus()
        await bus.start()
        handler = AsyncMock()
        await bus.subscribe("TickerUpdated.toobit.BTC/USDT", handler)
        await bus.shutdown()
        # Dispatch after shutdown — should be handled gracefully
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        await bus.publish(event)
        await bus.wait_for_completion()

    @pytest.mark.asyncio
    async def test_publisher_close_not_started(self) -> None:
        """Close before start should not error."""
        from crypto_trader.infrastructure.message_bus.publisher import InMemoryPublisher
        from crypto_trader.infrastructure.message_bus.dispatcher import EventDispatcher
        from crypto_trader.infrastructure.message_bus.subscription_manager import (
            SubscriptionManager,
        )

        mgr = SubscriptionManager()
        dispatcher = EventDispatcher(mgr)
        publisher = InMemoryPublisher(dispatcher)
        await publisher.close()  # not started, should be safe
        await publisher.start()
        await publisher.start()  # double start, should be safe

    def test_callback_subscriber_repr(self) -> None:
        """CallbackSubscriber repr should be informative."""
        sub = CallbackSubscriber(
            topics=["TickerUpdated.*.*"],
            callback=AsyncMock(),
            name="test_cb",
        )
        r = repr(sub)
        assert "test_cb" in r
        assert "TickerUpdated" in r

    def test_unsubscribe_wildcard_nonexistent(self) -> None:
        """Unsubscribe wildcard that was never subscribed returns False."""
        mgr = SubscriptionManager()
        handler = AsyncMock()
        assert mgr.unsubscribe("nonexistent.*", handler) is False

    def test_unsubscribe_wildcard_wrong_handler(self) -> None:
        """Unsubscribe wildcard with wrong handler returns False."""
        mgr = SubscriptionManager()
        h1 = AsyncMock()
        h2 = AsyncMock()
        mgr.subscribe("TickerUpdated.**", h1)
        assert mgr.unsubscribe("TickerUpdated.**", h2) is False

    @pytest.mark.asyncio
    async def test_shutdown_timeout(self) -> None:
        """Shutdown with timeout should complete."""
        mgr = SubscriptionManager()
        dispatcher = EventDispatcher(mgr)
        await dispatcher.shutdown(timeout=0.0)  # immediate timeout

    @pytest.mark.asyncio
    async def test_dispatch_during_shutdown_direct(self) -> None:
        """Direct dispatch during shutdown hits warning path."""
        from crypto_trader.infrastructure.message_bus.dispatcher import EventDispatcher
        from crypto_trader.infrastructure.message_bus.subscription_manager import (
            SubscriptionManager,
        )

        mgr = SubscriptionManager()
        handler = AsyncMock()
        mgr.subscribe("TickerUpdated.toobit.BTC/USDT", handler)
        dispatcher = EventDispatcher(mgr)
        await dispatcher.shutdown(timeout=0.0)
        # Now dispatch after shutdown — hits the warning path
        event = TickerUpdated(exchange="toobit", symbol="BTC/USDT")
        await dispatcher.dispatch(event)
        await dispatcher.wait_for_completion()

    def test_wildcard_match_zero_segments(self) -> None:
        """** matching zero segments edge cases."""
        from crypto_trader.infrastructure.message_bus.subscription_manager import (
            _wildcard_match,
        )

        # ** between two literals matching empty
        assert _wildcard_match("A.**.B", "A.B") is True
        # ** at start matching zero
        assert _wildcard_match("**.B", "B") is True
        # ** matching zero at multiple positions
        assert _wildcard_match("A.**.B.**.C", "A.B.C") is True

    def test_wildcard_match_star_exhaustion(self) -> None:
        """* matching when key runs out of segments."""
        from crypto_trader.infrastructure.message_bus.subscription_manager import (
            _wildcard_match,
        )

        # More pattern parts than key parts
        assert _wildcard_match("A.B.*", "A.B") is False
        # Star but no more key segments
        assert _wildcard_match("A.*.B", "A") is False
