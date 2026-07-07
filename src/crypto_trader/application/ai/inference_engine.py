"""Inference engine — orchestrates AI decision requests.

Provides single and batch inference against AI providers.
"""
from __future__ import annotations

import abc
from typing import Any

from crypto_trader.application.ai.base import (
    DecisionContext,
    DecisionResponse,
)


class InferenceEngine(abc.ABC):
    """Abstract interface for AI inference engines.

    Orchestrates the flow of decision requests through AI providers.
    """

    @abc.abstractmethod
    async def infer(
        self, context: DecisionContext
    ) -> DecisionResponse:
        """Run inference on a single decision context.

        Args:
            context: Market context for the decision.

        Returns:
            AI decision response.
        """
        ...

    @abc.abstractmethod
    async def batch_infer(
        self, contexts: list[DecisionContext]
    ) -> list[DecisionResponse]:
        """Run inference on multiple contexts.

        Args:
            contexts: List of market contexts.

        Returns:
            List of AI decision responses (same order as input).
        """
        ...
