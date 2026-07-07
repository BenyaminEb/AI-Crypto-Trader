"""StrategyValidator — validates signals before emission.

Checks signal integrity, confidence thresholds, basic sanity.
"""
from __future__ import annotations

from decimal import Decimal

from crypto_trader.application.strategy.base import (
    BaseStrategy,
    Signal,
    SignalConfidence,
    StrategyMeta,
    TradingDecision,
)


class StrategyValidationError(Exception):
    """Raised when a signal fails validation."""
    pass


class StrategyValidator:
    """Validates signals produced by strategies.

    Pure logic — no side effects.
    """

    def __init__(
        self,
        min_confidence: SignalConfidence = SignalConfidence.LOW,
    ) -> None:
        self._min_confidence = min_confidence

    def validate_signal(self, signal: Signal) -> Signal:
        """Validate a signal. Returns approved signal or raises."""
        if not signal.strategy:
            raise StrategyValidationError("Signal missing strategy name")
        if not signal.symbol:
            raise StrategyValidationError("Signal missing symbol")
        if not signal.exchange:
            raise StrategyValidationError("Signal missing exchange")

        if signal.decision not in TradingDecision:
            raise StrategyValidationError(f"Invalid decision: {signal.decision}")

        # Check confidence threshold
        conf_levels = {
            SignalConfidence.HIGH: 4,
            SignalConfidence.MEDIUM: 3,
            SignalConfidence.LOW: 2,
            SignalConfidence.NEUTRAL: 1,
        }
        min_level = conf_levels.get(self._min_confidence, 2)
        sig_level = conf_levels.get(signal.confidence, 1)
        if sig_level < min_level:
            raise StrategyValidationError(
                f"Signal confidence {signal.confidence} below "
                f"minimum {self._min_confidence}"
            )

        return signal

    def validate_strategy_meta(self, meta: StrategyMeta) -> None:
        """Validate strategy metadata."""
        if not meta.name:
            raise StrategyValidationError("Strategy must have a name")
