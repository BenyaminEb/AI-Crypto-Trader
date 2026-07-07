"""Base strategy protocol and shared DTOs.

Strategies produce Signals. Pure logic — no I/O, no side effects.
"""
from __future__ import annotations

import abc
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any


class TradingDecision(str, Enum):
    """Directional decision produced by a strategy."""

    ENTRY_LONG = "ENTRY_LONG"
    ENTRY_SHORT = "ENTRY_SHORT"
    EXIT_LONG = "EXIT_LONG"
    EXIT_SHORT = "EXIT_SHORT"
    HOLD = "HOLD"


class SignalConfidence(str, Enum):
    """Confidence level of a signal."""

    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    NEUTRAL = "NEUTRAL"


@dataclass(frozen=True)
class StrategyMeta:
    """Metadata describing a strategy's identity and configuration."""

    name: str
    version: str = "1.0.0"
    description: str = ""
    category: str = "custom"
    min_data_periods: int = 0
    supports_long: bool = True
    supports_short: bool = True
    multi_timeframe: bool = False
    tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class Signal:
    """A trading signal — the only output of a strategy.

    Immutable. Strategies produce these; engines consume them.
    """

    strategy: str
    strategy_version: str
    exchange: str
    symbol: str
    timeframe: str
    decision: TradingDecision
    confidence: SignalConfidence = SignalConfidence.NEUTRAL
    price: Decimal | None = None
    quantity: Decimal | None = None
    reason: str = ""
    indicator_values: dict[str, Decimal] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "strategy": self.strategy,
            "exchange": self.exchange,
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "decision": self.decision.value,
            "confidence": self.confidence.value,
            "price": str(self.price) if self.price else None,
            "reason": self.reason,
        }


class BaseStrategy(abc.ABC):
    """Abstract base for all strategy plugins.

    Strategies self-register via StrategyRegistry.
    Only produce Signals — never execute orders.
    """

    @property
    @abc.abstractmethod
    def meta(self) -> StrategyMeta:
        ...

    @abc.abstractmethod
    async def evaluate(self, ctx: Any) -> Signal:
        """Evaluate market conditions and produce a signal.

        Args:
            ctx: StrategyContext with market data, indicators, state.

        Returns:
            Signal with decision and confidence.
        """
        ...

    def __repr__(self) -> str:
        return f"{self.meta.name}(v{self.meta.version})"
