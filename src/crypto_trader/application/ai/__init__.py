"""AI integration interfaces — Phase 10.

Provider abstraction, prompt building, feature extraction,
trade memory, datasets, and decision validation.
"""
from __future__ import annotations

from crypto_trader.application.ai.base import (
    BaseAIProvider,
    DecisionContext,
    DecisionRequest,
    DecisionResponse,
)
from crypto_trader.application.ai.decision_validator import (
    DecisionValidator,
)
from crypto_trader.application.ai.feature_extractor import FeatureExtractor
from crypto_trader.application.ai.inference_engine import InferenceEngine
from crypto_trader.application.ai.prompt_builder import PromptBuilder
from crypto_trader.application.ai.provider_registry import (
    AIProviderFactory,
    AIProviderRegistry,
)
from crypto_trader.application.ai.providers import (
    AnthropicProvider,
    DeepSeekProvider,
    LocalLLMProvider,
    OpenAIProvider,
)
from crypto_trader.application.ai.trade_memory import (
    TradeMemory,
    TradeMemoryEntry,
)
from crypto_trader.application.ai.dataset import (
    TradeDataset,
    LearningDataset,
)

__all__ = [
    "AIProviderFactory",
    "AIProviderRegistry",
    "AnthropicProvider",
    "BaseAIProvider",
    "DecisionContext",
    "DecisionRequest",
    "DecisionResponse",
    "DecisionValidator",
    "DeepSeekProvider",
    "FeatureExtractor",
    "InferenceEngine",
    "LocalLLMProvider",
    "OpenAIProvider",
    "PromptBuilder",
    "TradeDataset",
    "LearningDataset",
    "TradeMemory",
    "TradeMemoryEntry",
]
