"""Exchange registry, factory, and plugin loader.

The ExchangeRegistry maintains a catalogue of all known exchange adapter
classes. The ExchangeFactory instantiates adapters with the correct
configuration. The PluginLoader discovers adapter classes dynamically
from the plugins/exchanges/ package.

Every exchange is loaded dynamically — no exchange is ever imported
directly by application code. New exchanges can be added by dropping
a package into plugins/exchanges/ that exports an adapter class.
"""

from __future__ import annotations

import importlib
import logging
import pkgutil
from typing import Any

from crypto_trader.config.settings import get_settings
from crypto_trader.infrastructure.exchange.base import BaseExchangeAdapter

logger = logging.getLogger("crypto_trader.exchange.registry")


# ────────────────────────────────────────────────────────────────
# ExchangeRegistry
# ────────────────────────────────────────────────────────────────


class ExchangeRegistry:
    """Catalogue of all known exchange adapter classes.

    Adapters register themselves here, either automatically via
    PluginLoader or manually for testing. The registry maps
    exchange names (lowercase) to adapter classes.
    """

    def __init__(self) -> None:
        self._adapters: dict[str, type[BaseExchangeAdapter]] = {}

    def register(self, name: str, adapter_cls: type[BaseExchangeAdapter]) -> None:
        """Register an adapter class under a normalised name."""
        normalised = name.strip().lower()
        if normalised in self._adapters:
            logger.warning(
                "Overwriting existing adapter '%s' (%s) with %s",
                normalised,
                self._adapters[normalised].__name__,
                adapter_cls.__name__,
            )
        self._adapters[normalised] = adapter_cls
        logger.debug("Registered exchange adapter: %s → %s", normalised, adapter_cls.__name__)

    def unregister(self, name: str) -> None:
        """Remove an adapter from the registry."""
        normalised = name.strip().lower()
        self._adapters.pop(normalised, None)

    def get(self, name: str) -> type[BaseExchangeAdapter] | None:
        """Look up an adapter class by exchange name."""
        return self._adapters.get(name.strip().lower())

    def list(self) -> list[str]:
        """Return a sorted list of all registered exchange names."""
        return sorted(self._adapters.keys())

    def __contains__(self, name: str) -> bool:
        return name.strip().lower() in self._adapters

    def __len__(self) -> int:
        return len(self._adapters)

    def __repr__(self) -> str:
        return f"ExchangeRegistry({len(self)} adapters: {', '.join(self.list())})"


# Singleton — shared across the application
_registry: ExchangeRegistry | None = None


def get_registry() -> ExchangeRegistry:
    """Get or create the global exchange registry singleton."""
    global _registry
    if _registry is None:
        _registry = ExchangeRegistry()
    return _registry


# ────────────────────────────────────────────────────────────────
# ExchangeFactory
# ────────────────────────────────────────────────────────────────


class ExchangeFactory:
    """Creates configured adapter instances from the registry.

    Reads settings from AppSettings to provide API keys, secrets,
    and testnet flags to each adapter instance.
    """

    def __init__(self, registry: ExchangeRegistry | None = None) -> None:
        self._registry = registry if registry is not None else get_registry()
        self._settings = get_settings()

    def create(self, name: str, **overrides: Any) -> BaseExchangeAdapter:
        """Instantiate an adapter by exchange name.

        Keyword arguments override the default configuration
        from settings (useful for testing).
        """
        adapter_cls = self._registry.get(name)
        if adapter_cls is None:
            raise ValueError(
                f"Unknown exchange '{name}'. "
                f"Registered exchanges: {', '.join(self._registry.list()) or '(none)'}"
            )

        # Build config from environment variables
        exchange_upper = name.upper()
        kwargs: dict[str, Any] = {
            "api_key": getattr(self._settings, f"{exchange_upper}_API_KEY", ""),
            "api_secret": getattr(self._settings, f"{exchange_upper}_API_SECRET", ""),
            "testnet": getattr(self._settings, f"{exchange_upper}_TESTNET", True),
        }
        kwargs.update(overrides)

        instance = adapter_cls(**kwargs)
        logger.debug("Created adapter instance: %s", instance)
        return instance

    def list_available(self) -> list[str]:
        """List all exchange names that can be instantiated."""
        return self._registry.list()


# ────────────────────────────────────────────────────────────────
# PluginLoader
# ────────────────────────────────────────────────────────────────


class PluginLoader:
    """Discovers and registers exchange adapter classes dynamically.

    Walks the plugins/exchanges/ package tree, imports each
    sub-package, and looks for a class that extends
    BaseExchangeAdapter. Every such class is registered in
    the ExchangeRegistry automatically.

    No exchange module is imported until the loader runs.
    New exchanges can be added at any time by dropping a
    package into plugins/exchanges/ and restarting (or
    calling load() again).
    """

    def __init__(self, registry: ExchangeRegistry | None = None) -> None:
        self._registry = registry if registry is not None else get_registry()

    def load(self, plugin_root: str = "plugins.exchanges") -> int:
        """Discover and register all exchange adapters.

        Args:
            plugin_root: Dotted package path to scan for adapters.

        Returns:
            Number of adapters registered.
        """
        count = 0
        try:
            package = importlib.import_module(plugin_root)
        except ImportError:
            logger.warning("Plugin root '%s' not found — no exchanges loaded.", plugin_root)
            return 0

        for importer, modname, is_pkg in pkgutil.walk_packages(
            path=package.__path__,
            prefix=package.__name__ + ".",
            onerror=lambda _: None,
        ):
            if not is_pkg:
                continue

            try:
                count += self._load_adapter_from_module(modname)
            except Exception:
                logger.exception("Failed to load exchange plugin: %s", modname)

        logger.info("PluginLoader registered %d exchange adapters.", count)
        return count

    def load_single(self, module_name: str) -> bool:
        """Load a single exchange adapter module by dotted name.

        Returns True if an adapter was registered.
        """
        return self._load_adapter_from_module(module_name) > 0

    def _load_adapter_from_module(self, module_name: str) -> int:
        """Import a module and register any exchange adapters found.

        If the module is a package (has a ``__path__``), also attempts to
        import a child ``.adapter`` module to pick up adapters that live
        in a separate file rather than ``__init__.py``.
        """
        module = importlib.import_module(module_name)

        # If this is a package with an ``adapter`` submodule, import that too.
        if getattr(module, "__path__", None):
            try:
                adapter_mod = importlib.import_module(f"{module_name}.adapter")
                # Merge adapter module attributes into the package namespace
                # so the scan below picks them up seamlessly.
                for key in dir(adapter_mod):
                    if not key.startswith("_"):
                        setattr(module, key, getattr(adapter_mod, key))
            except ImportError:
                logger.warning("Adapter module not found for exchange plugin: %s", module_name)

        count = 0
        for attr_name in dir(module):
            attr = getattr(module, attr_name)
            if (
                isinstance(attr, type)
                and issubclass(attr, BaseExchangeAdapter)
                and attr is not BaseExchangeAdapter
            ):
                # Instantiate once to get the name property
                try:
                    dummy = attr(api_key="", api_secret="", testnet=True)
                    exchange_name = dummy.name
                except Exception:
                    exchange_name = attr_name.lower().replace("adapter", "")

                self._registry.register(exchange_name, attr)
                count += 1

        return count


# Convenience loader that runs once on startup
def load_all_exchanges() -> int:
    """Discover and register all exchange adapters from the plugins directory.

    Returns the number of adapters registered.
    """
    loader = PluginLoader()
    return loader.load()
