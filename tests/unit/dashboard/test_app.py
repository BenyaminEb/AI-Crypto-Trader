"""Tests for create_app — dashboard FastAPI application factory."""
from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

from crypto_trader.dashboard.config import DashboardConfig


class TestCreateApp:
    def test_returns_fastapi_instance(self) -> None:
        from crypto_trader.dashboard.app import create_app
        app = create_app(config=DashboardConfig())
        from fastapi import FastAPI
        assert isinstance(app, FastAPI)

    def test_has_correct_title(self) -> None:
        from crypto_trader.dashboard.app import create_app
        app = create_app(config=DashboardConfig())
        assert app.title == "AI Crypto Trader — Dashboard"

    def test_has_correct_description(self) -> None:
        from crypto_trader.dashboard.app import create_app
        app = create_app(config=DashboardConfig())
        assert "Live monitoring dashboard" in app.description

    def test_has_correct_version(self) -> None:
        from crypto_trader.dashboard.app import create_app
        app = create_app(config=DashboardConfig())
        assert app.version == "1.0.0"

    def test_template_directory_exists(self) -> None:
        """Verify the default template directory exists."""
        here = Path(__file__).resolve().parent.parent.parent.parent
        template_dir = here / "src" / "crypto_trader" / "dashboard" / "templates"
        assert template_dir.exists(), f"Templates dir not found: {template_dir}"

    def test_creates_without_runtime(self) -> None:
        """App can be created without a runtime (disconnected mode)."""
        from crypto_trader.dashboard.app import create_app
        app = create_app(runtime=None, config=DashboardConfig())
        assert app is not None
        assert hasattr(app.state, "dashboard_service")
        assert hasattr(app.state, "dashboard_health")
        assert hasattr(app.state, "ws_manager")

    def test_creates_with_runtime(self) -> None:
        """App can be created with a provided runtime."""
        from crypto_trader.dashboard.app import create_app
        runtime = MagicMock()
        app = create_app(runtime=runtime, config=DashboardConfig())
        assert app.state.dashboard_service._runtime is runtime

    def test_app_state_attrs(self) -> None:
        """App state holds all expected references."""
        from crypto_trader.dashboard.app import create_app
        app = create_app(config=DashboardConfig())
        assert hasattr(app.state, "dashboard_service")
        assert hasattr(app.state, "dashboard_health")
        assert hasattr(app.state, "ws_manager")
        assert hasattr(app.state, "templates")
        assert hasattr(app.state, "config")

    def test_static_files_mounted_when_static_dir_exists(self) -> None:
        """Static files mount added when static directory exists."""
        from crypto_trader.dashboard.app import create_app

        with patch("pathlib.Path.exists", return_value=True):
            app = create_app(config=DashboardConfig())
        routes = [r for r in app.routes if hasattr(r, "name") and r.name == "dashboard_static"]
        assert len(routes) == 1

    def test_static_files_not_mounted_when_missing(self) -> None:
        """Static files mount not added when directory doesn't exist."""
        from crypto_trader.dashboard.app import create_app

        with patch("pathlib.Path.exists", return_value=False):
            app = create_app(config=DashboardConfig())
        routes = [r for r in app.routes if hasattr(r, "name") and r.name == "dashboard_static"]
        assert len(routes) == 0

    def test_startup_event_registered(self) -> None:
        """Startup event handler is registered."""
        from crypto_trader.dashboard.app import create_app
        app = create_app(config=DashboardConfig())
        assert len(app.router.on_startup) >= 1

    def test_shutdown_event_registered(self) -> None:
        """Shutdown event handler is registered."""
        from crypto_trader.dashboard.app import create_app
        app = create_app(config=DashboardConfig())
        assert len(app.router.on_shutdown) >= 1
