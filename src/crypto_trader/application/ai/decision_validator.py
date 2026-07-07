"""Decision validator — validates AI decision responses for safety and consistency."""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from crypto_trader.application.ai.base import DecisionResponse


class DecisionValidator:
    """Validates AI provider responses before execution."""

    VALID_DECISIONS: frozenset[str] = frozenset({"BUY", "SELL", "HOLD"})

    @staticmethod
    def validate_response(response: DecisionResponse) -> list[str]:
        """Validate a decision response and return a list of issues.

        Returns:
            Empty list if valid. List of error messages if invalid.
        """
        errors: list[str] = []

        if response.decision not in DecisionValidator.VALID_DECISIONS:
            errors.append(
                f"Invalid decision '{response.decision}'. "
                f"Must be one of {sorted(DecisionValidator.VALID_DECISIONS)}"
            )

        if not (Decimal("0") <= response.confidence <= Decimal("1")):
            errors.append(
                f"Confidence {response.confidence} outside [0, 1] range"
            )

        if not response.reason.strip():
            errors.append("Decision reason is empty")

        return errors

    @staticmethod
    def validate_confidence(
        response: DecisionResponse,
        min_confidence: Decimal = Decimal("0.6"),
    ) -> bool:
        """Check if response confidence meets minimum threshold.

        Args:
            response: AI decision response.
            min_confidence: Minimum acceptable confidence (default 0.6).

        Returns:
            True if confidence >= min_confidence.
        """
        return response.confidence >= min_confidence
