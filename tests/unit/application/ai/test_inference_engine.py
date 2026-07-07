"""Tests for InferenceEngine ABC."""
from __future__ import annotations

import pytest

from crypto_trader.application.ai.base import DecisionContext
from crypto_trader.application.ai.inference_engine import InferenceEngine


class TestInferenceEngine:
    def test_cannot_instantiate_abc(self) -> None:
        with pytest.raises(TypeError):
            InferenceEngine()  # type: ignore[abstract]

    def test_abstract_methods_exist(self) -> None:
        assert "infer" in InferenceEngine.__abstractmethods__
        assert "batch_infer" in InferenceEngine.__abstractmethods__
