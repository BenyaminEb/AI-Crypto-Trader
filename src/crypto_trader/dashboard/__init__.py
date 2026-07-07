"""Live Monitoring Dashboard — read-only visualization of the trading runtime.

Reuses existing services. No business logic duplicated.
Uses FastAPI + Jinja2 + HTMX + WebSocket + Chart.js.
"""
from __future__ import annotations

from crypto_trader.dashboard.config import DashboardConfig
from crypto_trader.dashboard.app import create_app
from crypto_trader.dashboard.services import DashboardService

__all__ = [
    "create_app",
    "DashboardConfig",
    "DashboardService",
]
