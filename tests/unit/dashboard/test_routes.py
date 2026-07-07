"""Integration tests for dashboard FastAPI routes."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from crypto_trader.dashboard.config import DashboardConfig
from crypto_trader.dashboard.services import DashboardService


# ── Fixtures ─────────────────────────────────────────────────────────


@pytest.fixture
def mock_runtime() -> MagicMock:
    """Build a fully mocked TradingRuntime for route testing."""
    rt = MagicMock()

    # config
    cfg = MagicMock()
    cfg.environment = "paper"
    cfg.symbols = ("BTC/USDT", "ETH/USDT")
    cfg.exchanges = ("toobit",)
    rt.config = cfg

    # running state
    rt.is_running = True
    rt.is_paused = False

    # context
    ctx = MagicMock()
    ctx.started_at = datetime.now(timezone.utc) - timedelta(hours=2)
    ctx.total_ticks = 500
    ctx.total_events_processed = 2000
    ctx.total_signals_generated = 150
    ctx.total_trades_executed = 45
    ctx.total_trades_rejected = 5
    ctx.total_errors = 2
    rt.context = ctx

    # health
    health = MagicMock()
    health.is_healthy.return_value = True
    health.unhealthy_components.return_value = []
    health.snapshot.return_value = {
        "healthy": True,
        "components": {},
        "unhealthy_count": 0,
    }
    rt.health = health

    # bootstrapper
    boot = MagicMock()
    rt.bootstrapper = boot

    # execution engine
    ee = MagicMock()
    ee.status.return_value = {
        "order_count": 10,
        "fill_count": 8,
        "open_positions": 2,
        "session_count": 1,
        "metrics": {"win_rate": 0.75},
    }

    # position manager
    pm = MagicMock()
    pm.get_all_positions.return_value = []
    ee.position_manager = pm

    # order manager
    om = MagicMock()
    om.get_all_orders.return_value = []
    ee.order_manager = om

    boot.execution_engine = ee

    # strategy engine
    se = MagicMock()
    reg = MagicMock()
    reg.list.return_value = ["ema_cross"]
    se.registry = reg
    boot.strategy_engine = se

    # indicator engine
    ie = MagicMock()
    ireg = MagicMock()
    ireg.list.return_value = ["rsi", "macd"]
    ie.registry = ireg
    boot.indicator_engine = ie

    # risk engine
    re = MagicMock()
    re.get_total_exposure.return_value = Decimal("2500")
    re.current_drawdown.return_value = Decimal("1.5")
    limits = MagicMock()
    limits.max_position_size_pct = Decimal("5.0")
    re._limits = limits
    boot.risk_engine = re

    # portfolio engine
    pe = MagicMock()
    snap = MagicMock()
    snap.total_equity = Decimal("105000")
    snap.free_balance = Decimal("80000")
    snap.used_margin = Decimal("25000")
    snap.unrealized_pnl = Decimal("3000")
    snap.realized_pnl = Decimal("2000")
    snap.daily_return = Decimal("0.015")
    pe.take_snapshot.return_value = snap
    boot.portfolio_engine = pe

    return rt


@pytest.fixture
def client(mock_runtime: MagicMock) -> TestClient:
    """Create TestClient with properly mocked runtime and DashboardConfig."""
    from importlib import reload
    import crypto_trader.dashboard.routes as routes_mod
    from crypto_trader.dashboard.app import create_app

    app = create_app(runtime=mock_runtime, config=DashboardConfig())
    return TestClient(app)


# ── Static pages ─────────────────────────────────────────────────────


class TestStaticPages:
    def test_home_returns_200(self, client: TestClient) -> None:
        resp = client.get("/")
        assert resp.status_code == 200
        assert "text/html" in resp.headers["content-type"]

    def test_health_page_returns_200(self, client: TestClient) -> None:
        resp = client.get("/health")
        assert resp.status_code == 200

    def test_portfolio_page_returns_200(self, client: TestClient) -> None:
        resp = client.get("/portfolio")
        assert resp.status_code == 200

    def test_strategies_page_returns_200(self, client: TestClient) -> None:
        resp = client.get("/strategies")
        assert resp.status_code == 200

    def test_indicators_page_returns_200(self, client: TestClient) -> None:
        resp = client.get("/indicators")
        assert resp.status_code == 200

    def test_risk_page_returns_200(self, client: TestClient) -> None:
        resp = client.get("/risk")
        assert resp.status_code == 200

    def test_execution_page_returns_200(self, client: TestClient) -> None:
        resp = client.get("/execution")
        assert resp.status_code == 200

    def test_orders_page_returns_200(self, client: TestClient) -> None:
        resp = client.get("/orders")
        assert resp.status_code == 200

    def test_positions_page_returns_200(self, client: TestClient) -> None:
        resp = client.get("/positions")
        assert resp.status_code == 200

    def test_trades_page_returns_200(self, client: TestClient) -> None:
        resp = client.get("/trades")
        assert resp.status_code == 200

    def test_market_page_returns_200(self, client: TestClient) -> None:
        resp = client.get("/market")
        assert resp.status_code == 200

    def test_logs_page_returns_200(self, client: TestClient) -> None:
        resp = client.get("/logs")
        assert resp.status_code == 200

    def test_metrics_page_returns_200(self, client: TestClient) -> None:
        resp = client.get("/metrics")
        assert resp.status_code == 200

    def test_config_page_returns_200(self, client: TestClient) -> None:
        resp = client.get("/config")
        assert resp.status_code == 200


# ── API endpoints (JSON) ────────────────────────────────────────────


class TestApiEndpoints:
    def test_api_health_returns_json(self, client: TestClient) -> None:
        resp = client.get("/api/health")
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("application/json")
        data = resp.json()
        assert "runtime_running" in data
        assert data["runtime_running"] is True
        assert data["environment"] == "paper"

    def test_api_status_returns_json(self, client: TestClient) -> None:
        resp = client.get("/api/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["running"] is True
        assert data["environment"] == "paper"
        assert data["total_ticks"] == 500

    def test_api_execution_returns_json(self, client: TestClient) -> None:
        resp = client.get("/api/execution")
        assert resp.status_code == 200
        data = resp.json()
        assert data["order_count"] == 10
        assert data["fill_count"] == 8

    def test_api_portfolio_returns_json(self, client: TestClient) -> None:
        resp = client.get("/api/portfolio")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_equity"] == "105000"
        assert data["free_balance"] == "80000"

    def test_api_strategies_returns_json(self, client: TestClient) -> None:
        resp = client.get("/api/strategies")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        assert len(data) == 1
        assert data[0]["name"] == "ema_cross"

    def test_api_indicators_returns_json(self, client: TestClient) -> None:
        resp = client.get("/api/indicators")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        assert len(data) == 2

    def test_api_risk_returns_json(self, client: TestClient) -> None:
        resp = client.get("/api/risk")
        assert resp.status_code == 200
        data = resp.json()
        assert "exposure" in data
        assert "drawdown" in data

    def test_api_positions_returns_json(self, client: TestClient) -> None:
        resp = client.get("/api/positions")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    def test_api_orders_returns_json(self, client: TestClient) -> None:
        resp = client.get("/api/orders")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    def test_api_logs_returns_json(self, client: TestClient) -> None:
        resp = client.get("/api/logs")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    def test_api_metrics_returns_json(self, client: TestClient) -> None:
        resp = client.get("/api/metrics")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    def test_api_dashboard_returns_aggregate(self, client: TestClient) -> None:
        resp = client.get("/api/dashboard")
        assert resp.status_code == 200
        data = resp.json()
        assert "health" in data
        assert "status" in data
        assert "portfolio" in data
        assert "execution" in data
        assert "positions" in data
        assert "orders" in data
        assert "strategies" in data


# ── Healthcheck ──────────────────────────────────────────────────────


class TestHealthcheck:
    def test_healthcheck_returns_ok(self, client: TestClient) -> None:
        resp = client.get("/healthcheck")
        assert resp.status_code == 200
        data = resp.json()
        assert data == {"status": "ok", "service": "dashboard"}


# ── CSV export ───────────────────────────────────────────────────────


class TestCsvExport:
    def test_export_orders_csv_returns_csv(self, client: TestClient) -> None:
        resp = client.get("/export/orders/csv")
        assert resp.status_code == 200
        assert "text/csv" in resp.headers["content-type"]
        assert "attachment" in resp.headers["content-disposition"]
        assert "orders.csv" in resp.headers["content-disposition"]

    def test_export_positions_csv_returns_csv(self, client: TestClient) -> None:
        resp = client.get("/export/positions/csv")
        assert resp.status_code == 200
        assert "text/csv" in resp.headers["content-type"]
        assert "positions.csv" in resp.headers["content-disposition"]

    def test_export_logs_returns_text(self, client: TestClient) -> None:
        resp = client.get("/export/logs")
        assert resp.status_code == 200
        assert "text/plain" in resp.headers["content-type"]
        assert "runtime.log" in resp.headers["content-disposition"]

    def test_export_orders_csv_with_data(self) -> None:
        """Orders CSV endpoint returns actual content when orders exist."""
        rt = MagicMock()
        cfg = MagicMock()
        cfg.environment = "paper"
        cfg.symbols = ()
        cfg.exchanges = ()
        rt.config = cfg
        rt.is_running = False
        rt.is_paused = False

        ctx = MagicMock()
        ctx.started_at = None
        ctx.total_ticks = 0
        ctx.total_events_processed = 0
        ctx.total_signals_generated = 0
        ctx.total_trades_executed = 0
        ctx.total_trades_rejected = 0
        ctx.total_errors = 0
        rt.context = ctx
        rt.health = None

        boot = MagicMock()
        ee = MagicMock()
        om = MagicMock()

        class FakeOrder:
            order_id = "ord-001"
            symbol = "BTC/USDT"
            side = "buy"
            quantity = Decimal("0.1")
            price = Decimal("50000")
            state = "filled"
            filled_quantity = Decimal("0.1")
            created_at = "2024-01-01T00:00:00"

        om.get_all_orders.return_value = [FakeOrder()]
        ee.order_manager = om
        boot.execution_engine = ee
        rt.bootstrapper = boot

        from crypto_trader.dashboard.app import create_app
        app = create_app(runtime=rt, config=DashboardConfig())
        c = TestClient(app)

        resp = c.get("/export/orders/csv")
        assert resp.status_code == 200
        content = resp.text
        assert "order_id" in content
        assert "ord-001" in content
        assert "BTC/USDT" in content

    def test_export_positions_csv_with_data(self) -> None:
        """Positions CSV endpoint returns actual content when positions exist."""
        rt = MagicMock()
        cfg = MagicMock()
        cfg.environment = "paper"
        cfg.symbols = ()
        cfg.exchanges = ()
        rt.config = cfg
        rt.is_running = False
        rt.is_paused = False

        ctx = MagicMock()
        ctx.started_at = None
        ctx.total_ticks = 0
        ctx.total_events_processed = 0
        ctx.total_signals_generated = 0
        ctx.total_trades_executed = 0
        ctx.total_trades_rejected = 0
        ctx.total_errors = 0
        rt.context = ctx
        rt.health = None

        boot = MagicMock()
        ee = MagicMock()
        pm = MagicMock()

        class FakePos:
            symbol = "ETH/USDT"
            exchange = "toobit"
            side = "long"
            quantity = Decimal("2")
            average_price = Decimal("3000")
            realized_pnl = Decimal("100")
            unrealized_pnl = Decimal("50")
            open_time = "2024-01-01T00:00:00"

        pm.get_all_positions.return_value = [FakePos()]
        ee.position_manager = pm
        boot.execution_engine = ee
        rt.bootstrapper = boot

        from crypto_trader.dashboard.app import create_app
        app = create_app(runtime=rt, config=DashboardConfig())
        c = TestClient(app)

        resp = c.get("/export/positions/csv")
        assert resp.status_code == 200
        content = resp.text
        assert "symbol" in content
        assert "ETH/USDT" in content
        assert "long" in content


# ── WebSocket ────────────────────────────────────────────────────────


class TestWebSocket:
    def test_websocket_connects(self, client: TestClient) -> None:
        """WebSocket endpoint accepts connections and responds to subscribe."""
        with client.websocket_connect("/ws/dashboard") as ws:
            ws.send_json({"subscribe": "all"})
            data = ws.receive_json()
            assert data["event"] == "connected"
            assert "status" in data["data"]
            assert "portfolio" in data["data"]

    def test_websocket_rejects_invalid_json(self, client: TestClient) -> None:
        """Invalid JSON messages are silently ignored (no disconnect)."""
        with client.websocket_connect("/ws/dashboard") as ws:
            ws.send_text("not-json")
            # Still connected — send another valid message
            ws.send_json({"subscribe": "all"})
            data = ws.receive_json()
            assert data["event"] == "connected"
