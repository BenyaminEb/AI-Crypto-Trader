"""Tests for AI base DTOs and abstract provider."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from crypto_trader.application.ai.base import (
    BaseAIProvider,
    DecisionContext,
    DecisionRequest,
    DecisionResponse,
)


class TestDecisionContext:
    def test_frozen_dataclass(self) -> None:
        ctx = DecisionContext(
            exchange="binance",
            symbol="BTC/USDT",
            timeframe="1h",
            indicators={"rsi": 50},
            market_data={"close": 50000},
            positions=[{"side": "LONG", "size": 0.5}],
            portfolio={"total_equity": 10000},
        )
        assert ctx.exchange == "binance"
        assert ctx.indicators["rsi"] == 50

    def test_defaults(self) -> None:
        ctx = DecisionContext(
            exchange="binance",
            symbol="BTC/USDT",
            timeframe="1h",
        )
        assert ctx.indicators == {}
        assert ctx.market_data == {}
        assert ctx.positions == []
        assert ctx.portfolio == {}
        assert isinstance(ctx.timestamp, datetime)

    def test_immutability(self) -> None:
        ctx = DecisionContext(exchange="a", symbol="b", timeframe="c")
        with pytest.raises(AttributeError):
            ctx.exchange = "other"  # type: ignore[misc]


class TestDecisionRequest:
    def test_frozen_dataclass(self) -> None:
        ctx = DecisionContext(exchange="a", symbol="b", timeframe="c")
        req = DecisionRequest(
            request_id="req-1",
            context=ctx,
            prompt="Should I buy?",
            symbols=("BTC/USDT",),
        )
        assert req.request_id == "req-1"
        assert req.prompt == "Should I buy?"

    def test_defaults(self) -> None:
        ctx = DecisionContext(exchange="a", symbol="b", timeframe="c")
        req = DecisionRequest(request_id="req-1", context=ctx)
        assert req.prompt == ""
        assert req.symbols == ()
        assert isinstance(req.timestamp, datetime)


class TestDecisionResponse:
    def test_frozen_dataclass(self) -> None:
        resp = DecisionResponse(
            request_id="req-1",
            provider="openai",
            decision="BUY",
            confidence=Decimal("0.85"),
            reason="Strong trend",
            metadata={"model": "gpt-4"},
            latency_ms=150.0,
        )
        assert resp.decision == "BUY"
        assert resp.confidence == Decimal("0.85")
        assert resp.latency_ms == 150.0

    def test_defaults(self) -> None:
        resp = DecisionResponse(
            request_id="req-1",
            provider="test",
            decision="HOLD",
            confidence=Decimal("0.5"),
            reason="No clear signal",
        )
        assert resp.metadata == {}
        assert resp.latency_ms == 0.0
        assert isinstance(resp.timestamp, datetime)


class TestBaseAIProvider:
    def test_cannot_instantiate_abc(self) -> None:
        with pytest.raises(TypeError):
            BaseAIProvider()  # type: ignore[abstract]
