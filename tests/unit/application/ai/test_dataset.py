"""Tests for TradeDataset and LearningDataset."""
from __future__ import annotations

from datetime import datetime, timezone

from crypto_trader.application.ai.dataset import (
    LearningDataset,
    TradeDataset,
)


class TestTradeDataset:
    def test_add_sample_and_get_samples(self) -> None:
        ds = TradeDataset()
        ds.add_sample({"rsi": 55}, "BUY", weight=1.0)
        ds.add_sample({"rsi": 30}, "SELL", weight=0.8)
        samples = ds.get_samples()
        assert len(samples) == 2
        assert samples[0][0] == {"rsi": 55}
        assert samples[0][1] == "BUY"

    def test_size(self) -> None:
        ds = TradeDataset()
        assert ds.size() == 0
        ds.add_sample({"a": 1}, "HOLD")
        assert ds.size() == 1

    def test_clear(self) -> None:
        ds = TradeDataset()
        ds.add_sample({"a": 1}, "HOLD")
        ds.clear()
        assert ds.size() == 0

    def test_get_samples_limit(self) -> None:
        ds = TradeDataset()
        for i in range(10):
            ds.add_sample({"i": i}, "HOLD")
        samples = ds.get_samples(limit=3)
        assert len(samples) == 3


class TestLearningDataset:
    def test_add_observation_and_get_training_data(self) -> None:
        ds = LearningDataset(max_size=100)
        for i in range(10):
            ds.add_observation(
                features={"rsi": float(i)},
                label="BUY" if i % 2 == 0 else "SELL",
                timestamp=datetime.now(timezone.utc),
            )
        train_f, train_l, test_f, test_l = ds.get_training_data(split=0.8)
        assert len(train_f) == 8
        assert len(test_f) == 2

    def test_empty_dataset(self) -> None:
        ds = LearningDataset()
        train_f, train_l, test_f, test_l = ds.get_training_data()
        assert train_f == []
        assert train_l == []
        assert test_f == []
        assert test_l == []

    def test_size(self) -> None:
        ds = LearningDataset(max_size=100)
        assert ds.size() == 0
        ds.add_observation({"a": 1}, "HOLD", datetime.now(timezone.utc))
        assert ds.size() == 1
