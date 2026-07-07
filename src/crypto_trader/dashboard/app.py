"""FastAPI application factory for the live monitoring dashboard."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.templating import Jinja2Templates

from crypto_trader.application.integration.runtime import TradingRuntime
from crypto_trader.dashboard.config import DashboardConfig
from crypto_trader.dashboard.health import DashboardHealth
from crypto_trader.dashboard.routes import register_routes
from crypto_trader.dashboard.services import DashboardService
from crypto_trader.dashboard.websocket import WebSocketManager

logger = logging.getLogger("crypto_trader.dashboard.app")

_HERE = Path(__file__).resolve().parent


def create_app(
    runtime: TradingRuntime | None = None,
    config: DashboardConfig | None = None,
) -> FastAPI:
    """Create and configure the FastAPI dashboard application.

    Args:
        runtime: DEPRECATED — kept for backward compat.
        config: Optional dashboard configuration. Set config.data_dir
                to a runtime_output/ path to read historical data.

    Returns:
        Configured FastAPI application.
    """
    cfg = config or DashboardConfig()
    data_dir = getattr(cfg, "data_dir", "runtime_output")

    app = FastAPI(
        title="AI Crypto Trader — Dashboard",
        description="Live monitoring dashboard for the trading runtime.",
        version="1.0.0",
    )

    # ── Templates ──────────────────────────────────────────────────
    template_dir = cfg.template_dir or str(_HERE / "templates")
    templates = Jinja2Templates(directory=template_dir)

    # ── Static files ───────────────────────────────────────────────
    static_dir = cfg.static_dir or str(_HERE / "static")
    if Path(static_dir).exists():
        app.mount(
            "/static",
            StaticFiles(directory=static_dir),
            name="dashboard_static",
        )

    # ── Dashboard state (shared across routes) ─────────────────────
    dashboard_config = cfg
    dashboard_service = DashboardService(data_dir=data_dir)
    dashboard_health = DashboardHealth()
    ws_manager = WebSocketManager()

    # Store in app.state for access in routes
    app.state.dashboard_service = dashboard_service
    app.state.dashboard_health = dashboard_health
    app.state.ws_manager = ws_manager
    app.state.templates = templates
    app.state.config = cfg

    # ── Routes ─────────────────────────────────────────────────────
    register_routes(
        app=app,
        service=dashboard_service,
        ws_manager=ws_manager,
        health=dashboard_health,
        templates=templates,
    )

    # ── Lifespan ───────────────────────────────────────────────────
    @app.on_event("startup")
    async def on_startup() -> None:
        logger.info("Dashboard starting on %s:%d", cfg.host, cfg.port)

    @app.on_event("shutdown")
    async def on_shutdown() -> None:
        await ws_manager.stop_broadcast()
        logger.info("Dashboard stopped")

    return app
