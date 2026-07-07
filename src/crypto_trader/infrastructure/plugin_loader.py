"""Shared plugin loader — reduces duplication across indicator/strategy/risk/portfolio loaders."""
from __future__ import annotations

import importlib
import logging
import pkgutil
from typing import Any, Callable

logger = logging.getLogger("crypto_trader.plugin_loader")


def _get_plugin_name(instance: Any) -> str:
    """Extract plugin name from instance.

    Tries .meta.name (indicator/strategy pattern) then .name (risk/portfolio pattern).
    """
    meta = getattr(instance, "meta", None)
    if meta is not None:
        return meta.name
    return instance.name


def load_plugins(
    plugin_root: str,
    base_class: type,
    register_fn: Callable[[str, type], None],
    create_instance: bool = True,
) -> int:
    """Discover and register all plugin classes under a package root.

    Args:
        plugin_root: Dotted path to package (e.g. "crypto_trader.application.indicators.builtins")
        base_class: Base class that plugins must subclass
        register_fn: Function to call with (name, class) for each plugin
        create_instance: Whether to create dummy instance for name extraction

    Returns:
        Number of plugins registered
    """
    count = 0
    try:
        package = importlib.import_module(plugin_root)
    except ImportError:
        logger.warning("Plugin root '%s' not found.", plugin_root)
        return 0

    for importer, modname, is_pkg in pkgutil.walk_packages(
        path=package.__path__,
        prefix=package.__name__ + ".",
        onerror=lambda _: None,
    ):
        if is_pkg:
            continue
        try:
            module = importlib.import_module(modname)
            count += _register_from_module(module, base_class, register_fn, create_instance)
        except Exception:
            logger.exception("Failed to load plugin module: %s", modname)

    logger.info("Loaded %d %s plugins.", count, base_class.__name__)
    return count


def _register_from_module(
    module: Any,
    base_class: type,
    register_fn: Callable[[str, type], None],
    create_instance: bool,
) -> int:
    count = 0
    for attr_name in dir(module):
        attr = getattr(module, attr_name)
        if (
            isinstance(attr, type)
            and issubclass(attr, base_class)
            and attr is not base_class
        ):
            try:
                name = getattr(attr, "_name", None)
                if name is None:
                    dummy = attr()
                    name = _get_plugin_name(dummy)
                register_fn(name, attr)
                count += 1
            except Exception:
                logger.exception("Failed to register plugin: %s", attr_name)
    return count
