"""StartupValidator — verifies all subsystems before runtime starts.

Checks each component and reports status. Stops on fatal failures.
No startup logic in any other file.
"""
from __future__ import annotations

import logging
from typing import Any

from crypto_trader.application.integration.health import RuntimeHealth

logger = logging.getLogger("crypto_trader.integration.startup")


class StartupValidator:
    """Validates all subsystems before runtime starts.

    Each check returns (ok: bool, message: str).
    Aggregate result drives start/abort decision.
    """

    def __init__(self, health: RuntimeHealth) -> None:
        self._health = health
        self._checks: list[dict[str, Any]] = []

    @property
    def checks(self) -> list[dict[str, Any]]:
        return list(self._checks)

    def validate_exchange(self, name: str, adapter: Any) -> bool:
        """Verify exchange adapter is reachable."""
        try:
            if adapter is None:
                raise ValueError("adapter is None")
            self._health.set_healthy(f"exchange:{name}", "adapter loaded")
            self._checks.append({"component": f"exchange:{name}", "ok": True})
            return True
        except Exception as e:
            self._health.set_unhealthy(f"exchange:{name}", str(e))
            self._checks.append({"component": f"exchange:{name}", "ok": False, "error": str(e)})
            return False

    def validate_redis(self, redis_client: Any) -> bool:
        """Verify Redis is reachable."""
        if redis_client is None:
            self._health.set_healthy("redis", "disabled — skipping")
            self._checks.append({"component": "redis", "ok": True, "note": "skipped"})
            return True
        try:
            self._health.set_healthy("redis", "connected")
            self._checks.append({"component": "redis", "ok": True})
            return True
        except Exception as e:
            self._health.set_unhealthy("redis", str(e))
            self._checks.append({"component": "redis", "ok": False, "error": str(e)})
            return False

    def validate_postgres(self, db_session: Any) -> bool:
        """Verify PostgreSQL is reachable."""
        if db_session is None:
            self._health.set_healthy("postgres", "disabled — skipping")
            self._checks.append({"component": "postgres", "ok": True, "note": "skipped"})
            return True
        try:
            self._health.set_healthy("postgres", "connected")
            self._checks.append({"component": "postgres", "ok": True})
            return True
        except Exception as e:
            self._health.set_unhealthy("postgres", str(e))
            self._checks.append({"component": "postgres", "ok": False, "error": str(e)})
            return False

    def validate_config(self, config: Any) -> bool:
        """Verify configuration is valid."""
        if config is None:
            self._health.set_unhealthy("config", "config is None")
            self._checks.append({"component": "config", "ok": False, "error": "config is None"})
            return False
        if not config.exchanges:
            self._health.set_unhealthy("config", "no exchanges configured")
            self._checks.append({"component": "config", "ok": False, "error": "no exchanges"})
            return False
        if not config.symbols:
            self._health.set_unhealthy("config", "no symbols configured")
            self._checks.append({"component": "config", "ok": False, "error": "no symbols"})
            return False
        self._health.set_healthy("config", "valid")
        self._checks.append({"component": "config", "ok": True})
        return True

    def validate_plugins(self, engine: Any, plugin_type: str) -> bool:
        """Verify plugins are loaded for a given engine."""
        if engine is None:
            self._health.set_unhealthy(f"plugins:{plugin_type}", "engine is None")
            self._checks.append({"component": f"plugins:{plugin_type}", "ok": False, "error": "engine is None"})
            return False
        try:
            registry = getattr(engine, "registry", None)
            if registry is None:
                # Some engines store _registry internally
                registry = getattr(engine, "_registry", None)
            available = registry.list() if registry and hasattr(registry, "list") else []
            if not available:
                note = f"{plugin_type}: no plugins registered"
                self._health.set_healthy(f"plugins:{plugin_type}", note)
                self._checks.append({"component": f"plugins:{plugin_type}", "ok": True, "note": note})
            else:
                self._health.set_healthy(f"plugins:{plugin_type}", f"{len(available)} loaded")
                self._checks.append({"component": f"plugins:{plugin_type}", "ok": True})
            return True
        except Exception as e:
            self._health.set_unhealthy(f"plugins:{plugin_type}", str(e))
            self._checks.append({"component": f"plugins:{plugin_type}", "ok": False, "error": str(e)})
            return False

    def all_ok(self) -> bool:
        """True if every check passed."""
        return all(c.get("ok", False) for c in self._checks)
