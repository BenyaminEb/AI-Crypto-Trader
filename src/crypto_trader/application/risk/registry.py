"""Risk Registry + Factory."""
from __future__ import annotations

import logging
from typing import Any

from crypto_trader.application.risk.base import BaseRiskModel

logger = logging.getLogger("crypto_trader.risk.registry")


class RiskRegistry:
    def __init__(self) -> None:
        self._models: dict[str, type[BaseRiskModel]] = {}

    def register(self, name: str, model_cls: type[BaseRiskModel]) -> None:
        normalised = name.strip().lower()
        if normalised in self._models:
            logger.warning("Overwriting risk model '%s'", normalised)
        self._models[normalised] = model_cls

    def get(self, name: str) -> type[BaseRiskModel] | None:
        return self._models.get(name.strip().lower())

    def list(self) -> list[str]:
        return sorted(self._models.keys())

    def __contains__(self, name: str) -> bool:
        return name.strip().lower() in self._models

    def __len__(self) -> int:
        return len(self._models)


_registry: RiskRegistry | None = None


def get_risk_registry() -> RiskRegistry:
    global _registry
    if _registry is None:
        _registry = RiskRegistry()
    return _registry


class RiskFactory:
    def __init__(self, registry: RiskRegistry | None = None) -> None:
        self._registry = registry or get_risk_registry()

    def create(self, name: str, **params: Any) -> BaseRiskModel:
        model_cls = self._registry.get(name)
        if model_cls is None:
            raise ValueError(
                f"Unknown risk model '{name}'. "
                f"Registered: {', '.join(self._registry.list()) or '(none)'}"
            )
        return model_cls(**params)

    def list_available(self) -> list[str]:
        return self._registry.list()
