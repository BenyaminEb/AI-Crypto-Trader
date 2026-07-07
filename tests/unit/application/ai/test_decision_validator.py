"""Tests for DecisionValidator."""
from __future__ import annotations

from decimal import Decimal

from crypto_trader.application.ai.base import DecisionResponse
from crypto_trader.application.ai.decision_validator import (
    DecisionValidator,
)


class TestDecisionValidator:
    def test_validate_valid_response(self) -> None:
        resp = DecisionResponse(
            request_id="req-1",
            provider="test",
            decision="BUY",
            confidence=Decimal("0.85"),
            reason="Strong trend",
        )
        errors = DecisionValidator.validate_response(resp)
        assert errors == []

    def test_validate_invalid_decision(self) -> None:
        resp = DecisionResponse(
            request_id="req-1",
            provider="test",
            decision="INVALID",
            confidence=Decimal("0.5"),
            reason="test",
        )
        errors = DecisionValidator.validate_response(resp)
        assert any("Invalid decision" in e for e in errors)

    def test_validate_confidence_out_of_range_high(self) -> None:
        resp = DecisionResponse(
            request_id="req-1",
            provider="test",
            decision="BUY",
            confidence=Decimal("1.5"),
            reason="test",
        )
        errors = DecisionValidator.validate_response(resp)
        assert any("outside" in e for e in errors)

    def test_validate_confidence_out_of_range_low(self) -> None:
        resp = DecisionResponse(
            request_id="req-1",
            provider="test",
            decision="SELL",
            confidence=Decimal("-0.1"),
            reason="test",
        )
        errors = DecisionValidator.validate_response(resp)
        assert any("outside" in e for e in errors)

    def test_validate_empty_reason(self) -> None:
        resp = DecisionResponse(
            request_id="req-1",
            provider="test",
            decision="HOLD",
            confidence=Decimal("0.5"),
            reason="   ",
        )
        errors = DecisionValidator.validate_response(resp)
        assert any("empty" in e for e in errors)

    def test_validate_confidence_above_threshold(self) -> None:
        resp = DecisionResponse(
            request_id="req-1",
            provider="test",
            decision="BUY",
            confidence=Decimal("0.75"),
            reason="good",
        )
        assert DecisionValidator.validate_confidence(resp, min_confidence=Decimal("0.6"))

    def test_validate_confidence_below_threshold(self) -> None:
        resp = DecisionResponse(
            request_id="req-1",
            provider="test",
            decision="BUY",
            confidence=Decimal("0.5"),
            reason="ok",
        )
        assert not DecisionValidator.validate_confidence(resp, min_confidence=Decimal("0.6"))
