"""Feature extractor — converts market context into numeric features for ML models."""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from crypto_trader.application.ai.base import DecisionContext


class FeatureExtractor:
    """Extracts numerical features from decision contexts.

    Features are Decimal values suitable as ML model inputs.
    """

    @staticmethod
    def extract_technical_features(
        context: DecisionContext,
    ) -> dict[str, Decimal]:
        """Extract numerical features from technical indicators."""
        features: dict[str, Decimal] = {}
        for key, val in context.indicators.items():
            try:
                features[key] = Decimal(str(val))
            except Exception:
                # Skip non-numeric values
                pass
        return features

    @staticmethod
    def extract_market_features(
        context: DecisionContext,
    ) -> dict[str, Decimal]:
        """Extract numerical features from market data."""
        features: dict[str, Decimal] = {}
        for key, val in context.market_data.items():
            try:
                features[key] = Decimal(str(val))
            except Exception:
                pass
        return features
