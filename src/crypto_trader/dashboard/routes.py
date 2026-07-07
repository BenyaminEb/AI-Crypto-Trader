"""Dashboard routes — all 14 pages + API + WebSocket + export endpoints."""

from __future__ import annotations

import csv
import io
import json
import logging
from typing import Any

from fastapi import APIRouter, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, PlainTextResponse, Response
from starlette.templating import Jinja2Templates

from crypto_trader.dashboard.health import DashboardHealth
from crypto_trader.dashboard.services import DashboardService
from crypto_trader.dashboard.websocket import WebSocketManager

logger = logging.getLogger("crypto_trader.dashboard.routes")

router = APIRouter(prefix="")


def register_routes(
    app: Any,
    service: DashboardService,
    ws_manager: WebSocketManager,
    health: DashboardHealth,
    templates: Jinja2Templates,
) -> None:
    """Register all dashboard routes on the FastAPI app."""

    # ── Helper: render template ────────────────────────────────────

    def _render(name: str, request: Request, **extra: Any) -> HTMLResponse:
        return templates.TemplateResponse(
            name, {"request": request, "service": service, **extra}
        )

    # ── Static pages ───────────────────────────────────────────────

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    async def home(request: Request) -> HTMLResponse:
        return _render("dashboard/home.html", request, active="home")

    @app.get("/health", response_class=HTMLResponse, include_in_schema=False)
    async def health_page(request: Request) -> HTMLResponse:
        return _render("dashboard/health.html", request, active="health")

    @app.get("/portfolio", response_class=HTMLResponse, include_in_schema=False)
    async def portfolio_page(request: Request) -> HTMLResponse:
        return _render("dashboard/portfolio.html", request, active="portfolio")

    @app.get("/strategies", response_class=HTMLResponse, include_in_schema=False)
    async def strategies_page(request: Request) -> HTMLResponse:
        return _render("dashboard/strategies.html", request, active="strategies")

    @app.get("/indicators", response_class=HTMLResponse, include_in_schema=False)
    async def indicators_page(request: Request) -> HTMLResponse:
        return _render("dashboard/indicators.html", request, active="indicators")

    @app.get("/risk", response_class=HTMLResponse, include_in_schema=False)
    async def risk_page(request: Request) -> HTMLResponse:
        return _render("dashboard/risk.html", request, active="risk")

    @app.get("/execution", response_class=HTMLResponse, include_in_schema=False)
    async def execution_page(request: Request) -> HTMLResponse:
        return _render("dashboard/execution.html", request, active="execution")

    @app.get("/orders", response_class=HTMLResponse, include_in_schema=False)
    async def orders_page(request: Request) -> HTMLResponse:
        return _render("dashboard/orders.html", request, active="orders")

    @app.get("/positions", response_class=HTMLResponse, include_in_schema=False)
    async def positions_page(request: Request) -> HTMLResponse:
        return _render("dashboard/positions.html", request, active="positions")

    @app.get("/trades", response_class=HTMLResponse, include_in_schema=False)
    async def trades_page(request: Request) -> HTMLResponse:
        return _render("dashboard/trades.html", request, active="trades")

    @app.get("/market", response_class=HTMLResponse, include_in_schema=False)
    async def market_page(request: Request) -> HTMLResponse:
        return _render("dashboard/market.html", request, active="market")

    @app.get("/logs", response_class=HTMLResponse, include_in_schema=False)
    async def logs_page(
        request: Request,
        level: str | None = Query(None),
        search: str | None = Query(None),
    ) -> HTMLResponse:
        entries = service.recent_logs(level=level, search=search)
        return _render("dashboard/logs.html", request, active="logs", entries=entries)

    @app.get("/metrics", response_class=HTMLResponse, include_in_schema=False)
    async def metrics_page(request: Request) -> HTMLResponse:
        return _render("dashboard/metrics.html", request, active="metrics")

    @app.get("/config", response_class=HTMLResponse, include_in_schema=False)
    async def config_page(request: Request) -> HTMLResponse:
        cfg = service.config_info()
        return _render("dashboard/config.html", request, active="config", config=cfg)

    # ── API endpoints (JSON) ───────────────────────────────────────

    @app.get("/api/health")
    async def api_health() -> dict[str, Any]:
        return service.health_snapshot()

    @app.get("/api/status")
    async def api_status() -> dict[str, Any]:
        return service.runtime_status()

    @app.get("/api/execution")
    async def api_execution() -> dict[str, Any]:
        return service.execution_status()

    @app.get("/api/portfolio")
    async def api_portfolio() -> dict[str, Any]:
        return service.portfolio_snapshot()

    @app.get("/api/strategies")
    async def api_strategies() -> list[dict[str, Any]]:
        return service.strategy_info()

    @app.get("/api/indicators")
    async def api_indicators() -> list[dict[str, Any]]:
        return service.indicator_info()

    @app.get("/api/config")
    async def api_config() -> dict[str, Any]:
        return service.config_info()

    @app.get("/api/risk")
    async def api_risk() -> dict[str, Any]:
        return service.risk_status()

    @app.get("/api/positions")
    async def api_positions() -> list[dict[str, Any]]:
        return service.positions_list()

    @app.get("/api/orders")
    async def api_orders() -> list[dict[str, Any]]:
        return service.orders_list()

    @app.get("/api/logs")
    async def api_logs(
        level: str | None = Query(None),
        search: str | None = Query(None),
        limit: int = Query(100),
    ) -> list[dict[str, str]]:
        return service.recent_logs(level=level, search=search, limit=limit)

    @app.get("/api/metrics")
    async def api_metrics() -> list[dict[str, Any]]:
        return service.metrics_history()

    @app.get("/api/trades")
    async def api_trades() -> list[dict[str, Any]]:
        return service.orders_list()

    @app.get("/api/fills")
    async def api_fills() -> list[dict[str, Any]]:
        return service.fills_list()

    @app.get("/api/signals")
    async def api_signals() -> list[dict[str, Any]]:
        return service.signals_list()

    @app.get("/api/equity-history")
    async def api_equity_history() -> list[dict[str, Any]]:
        return service.equity_history()

    @app.get("/api/market")
    async def api_market() -> dict[str, Any]:
        return {"symbols": ["BTC/USDT", "ETH/USDT", "SOL/USDT"], "prices": {}}

    @app.get("/api/dashboard")
    async def api_dashboard() -> dict[str, Any]:
        """Aggregate all data for single WebSocket push."""
        return service.dashboard_data()

    # ── WebSocket ──────────────────────────────────────────────────

    @app.websocket("/ws/dashboard")
    async def websocket_endpoint(ws: WebSocket) -> None:
        await ws_manager.connect(ws)
        try:
            while True:
                # Client sends: {"subscribe": "all"}
                msg = await ws.receive_text()
                try:
                    data = json.loads(msg)
                    if data.get("subscribe") == "all":
                        # Push full state on connect
                        full = service.health_snapshot()
                        full["status"] = service.runtime_status()
                        full["portfolio"] = service.portfolio_snapshot()
                        await ws.send_text(
                            json.dumps({"event": "connected", "data": full}, default=str)
                        )
                except json.JSONDecodeError:
                    pass
        except WebSocketDisconnect:
            await ws_manager.disconnect(ws)

    # ── CSV export ─────────────────────────────────────────────────

    @app.get("/export/orders/csv")
    async def export_orders_csv() -> Response:
        orders = service.orders_list()
        output = io.StringIO()
        if orders:
            writer = csv.DictWriter(output, fieldnames=orders[0].keys())
            writer.writeheader()
            writer.writerows(orders)
        return Response(
            content=output.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=orders.csv"},
        )

    @app.get("/export/positions/csv")
    async def export_positions_csv() -> Response:
        positions = service.positions_list()
        output = io.StringIO()
        if positions:
            writer = csv.DictWriter(output, fieldnames=positions[0].keys())
            writer.writeheader()
            writer.writerows(positions)
        return Response(
            content=output.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=positions.csv"},
        )

    @app.get("/export/logs")
    async def export_logs(
        level: str | None = Query(None),
        search: str | None = Query(None),
    ) -> PlainTextResponse:
        entries = service.recent_logs(level=level, search=search, limit=1000)
        text = "\n".join(
            f"{e['timestamp']} | {e['level']} | {e['message']}" for e in entries
        )
        return PlainTextResponse(
            content=text,
            headers={"Content-Disposition": "attachment; filename=runtime.log"},
        )

    @app.get("/healthcheck")
    async def healthcheck() -> dict[str, Any]:
        """Simple health check for monitoring systems."""
        return {"status": "ok", "service": "dashboard"}
