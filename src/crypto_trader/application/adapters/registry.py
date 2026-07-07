"""Registry and factory for exchange execution clients.

Same Registry/Factory pattern as ExchangeRegistry / ExchangeFactory.
"""
from __future__ import annotations

from typing import Any

from crypto_trader.application.adapters.base import ExchangeExecutionClient
# Bridge import — adapters connect application to infrastructure
from crypto_trader.infrastructure.exchange.base import BaseExchangeAdapter


class ExecutionAdapterRegistry:
    """Registry for exchange execution client classes.

    Maps exchange name (lowercase) to ExchangeExecutionClient subclass.
    """

    def __init__(self) -> None:
        self._adapters: dict[str, type[ExchangeExecutionClient]] = {}

    def register(
        self, name: str, adapter_cls: type[ExchangeExecutionClient]
    ) -> None:
        """Register an execution client class."""
        normalized = name.strip().lower()
        self._adapters[normalized] = adapter_cls

    def get(self, name: str) -> type[ExchangeExecutionClient] | None:
        """Look up an execution client class by exchange name."""
        return self._adapters.get(name.strip().lower())

    def list(self) -> list[str]:
        """Return sorted list of registered exchange names."""
        return sorted(self._adapters.keys())

    def __contains__(self, name: str) -> bool:
        return name.strip().lower() in self._adapters

    def __len__(self) -> int:
        return len(self._adapters)

    def __repr__(self) -> str:
        return (
            f"ExecutionAdapterRegistry({len(self)} adapters: "
            f"{', '.join(self.list())})"
        )


class ExecutionAdapterFactory:
    """Creates configured ExchangeExecutionClient instances.

    Uses an exchange adapter (infrastructure) to construct
    the execution client.
    """

    def __init__(self, registry: ExecutionAdapterRegistry) -> None:
        self._registry = registry

    def create(
        self, name: str, exchange_adapter: BaseExchangeAdapter
    ) -> ExchangeExecutionClient:
        """Instantiate an execution client for the given exchange.

        Args:
            name: Exchange name (lowercase).
            exchange_adapter: Already-configured exchange adapter instance.

        Returns:
            Configured ExchangeExecutionClient instance.
        """
        client_cls = self._registry.get(name)
        if client_cls is None:
            raise ValueError(
                f"Unknown execution adapter '{name}'. "
                f"Registered: {', '.join(self._registry.list()) or '(none)'}"
            )
        return client_cls(exchange_adapter=exchange_adapter)
