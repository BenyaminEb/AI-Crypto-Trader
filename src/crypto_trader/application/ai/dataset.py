"""Training datasets for ML model training.

TradeDataset holds simple (features, label, weight) samples.
LearningDataset holds time-series observations for supervised learning.
"""
from __future__ import annotations

from collections import deque
from datetime import datetime
from typing import Any


class TradeDataset:
    """Simple dataset of (features, label, weight) triples."""

    def __init__(self) -> None:
        self._samples: list[tuple[dict[str, Any], str, float]] = []

    def add_sample(
        self,
        features: dict[str, Any],
        label: str,
        weight: float = 1.0,
    ) -> None:
        """Add a training sample."""
        self._samples.append((features, label, weight))

    def get_samples(
        self, limit: int = 1000
    ) -> list[tuple[dict[str, Any], str, float]]:
        """Get samples up to limit."""
        return list(self._samples[-limit:])

    def size(self) -> int:
        return len(self._samples)

    def clear(self) -> None:
        self._samples.clear()


class LearningDataset:
    """Ring-buffer dataset of time-series observations.

    Supports train/test splitting for supervised learning.
    """

    def __init__(self, max_size: int = 50000) -> None:
        self._observations: deque[dict[str, Any]] = deque(maxlen=max_size)

    def add_observation(
        self,
        features: dict[str, Any],
        label: Any,
        timestamp: datetime,
    ) -> None:
        """Add a timestamped observation."""
        self._observations.append(
            {
                "features": features,
                "label": label,
                "timestamp": timestamp,
            }
        )

    def get_training_data(
        self, split: float = 0.8
    ) -> tuple[list[Any], list[Any], list[Any], list[Any]]:
        """Split data into train/test sets.

        Returns:
            (train_features, train_labels, test_features, test_labels)
        """
        obs = list(self._observations)
        if not obs:
            return [], [], [], []

        split_idx = int(len(obs) * split)
        train = obs[:split_idx]
        test = obs[split_idx:]

        train_features = [o["features"] for o in train]
        train_labels = [o["label"] for o in train]
        test_features = [o["features"] for o in test]
        test_labels = [o["label"] for o in test]

        return train_features, train_labels, test_features, test_labels

    def size(self) -> int:
        return len(self._observations)
