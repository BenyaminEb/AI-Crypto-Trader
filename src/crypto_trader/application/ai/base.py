"""Core AI interfaces — base provider, DTOs for decision contexts.

Defines the contract every AI provider (OpenAI, DeepSeek, Anthropic,
local LLM) must implement.
"""
from __future__ import annotations

import abc
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any


@dataclass(frozen=True)
class DecisionContext:
    """Full context snapshot for an AI trading decision."""

    exchange: str
    symbol: str
    timeframe: str
    indicators: dict[str, Any] = field(default_factory=dict)
    market_data: dict[str, Any] = field(default_factory=dict)
    positions: list[dict[str, Any]] = field(default_factory=list)
    portfolio: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


@dataclass(frozen=True)
class DecisionRequest:
    """Request payload sent to an AI provider for a trading decision."""

    request_id: str
    context: DecisionContext
    prompt: str = ""
    symbols: tuple[str, ...] = ()
    timestamp: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


@dataclass(frozen=True)
class DecisionResponse:
    """Response from an AI provider with trading decision."""

    request_id: str
    provider: str
    decision: str  # "BUY", "SELL", "HOLD"
    confidence: Decimal
    reason: str
    metadata: dict[str, Any] = field(default_factory=dict)
    latency_ms: float = 0.0
    timestamp: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


class BaseAIProvider(abc.ABC):
    """Abstract base for all AI decision providers.

    Subclasses must implement name, decide(), and health().
    """

    @property
    @abc.abstractmethod
    def name(self) -> str:
        """Provider name, e.g. 'openai', 'deepseek'."""
        ...

    @abc.abstractmethod
    async def decide(self, request: DecisionRequest) -> DecisionResponse:
        """Submit a trading decision request and return the response."""
        ...

    @abc.abstractmethod
    async def health(self) -> dict[str, Any]:
        """Return health status of the AI provider."""
        ...
