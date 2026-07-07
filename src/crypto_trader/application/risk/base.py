"""Base risk protocol and shared DTOs.

Risk models validate signals against limits.
Output: Approved, Rejected, or Modified (with adjusted quantity).
"""
from __future__ import annotations

import abc
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any


class RiskDecision(str, Enum):
    """Outcome of a risk check."""

    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    MODIFIED = "MODIFIED"


@dataclass(frozen=True)
class RiskLimits:
    """Configurable risk limits applied by the engine."""

    max_position_size: Decimal = Decimal("100000")
    max_daily_loss: Decimal = Decimal("5000")
    max_drawdown_percent: Decimal = Decimal("20")
    max_exposure_percent: Decimal = Decimal("80")
    max_open_positions: int = 10
    max_leverage: int = 5
    max_position_per_symbol: Decimal = Decimal("50000")
    max_position_per_exchange: Decimal = Decimal("200000")
    min_risk_reward_ratio: Decimal = Decimal("1.5")


@dataclass
class RiskProfile:
    """Current risk state of the portfolio/account."""

    total_equity: Decimal = Decimal("0")
    daily_loss: Decimal = Decimal("0")
    current_drawdown_percent: Decimal = Decimal("0")
    current_exposure_percent: Decimal = Decimal("0")
    open_position_count: int = 0
    current_leverage: int = 1
    symbol_exposure: dict[str, Decimal] = field(default_factory=dict)
    exchange_exposure: dict[str, Decimal] = field(default_factory=dict)
    peak_equity: Decimal = Decimal("0")


class BaseRiskModel(abc.ABC):
    """Abstract base for all risk model plugins.

    Each model checks ONE aspect of risk.
    Returns RiskDecision.APPROVED, REJECTED, or MODIFIED.
    """

    @property
    @abc.abstractmethod
    def name(self) -> str:
        ...

    @abc.abstractmethod
    async def evaluate(
        self,
        signal: Any,
        profile: RiskProfile,
        limits: RiskLimits,
    ) -> tuple[RiskDecision, str | None, dict[str, Any]]:
        """Evaluate a signal against risk limits.

        Returns:
            Tuple of (decision, reason_or_none, metadata).
        """
        ...

    def __repr__(self) -> str:
        return f"RiskModel({self.name})"
