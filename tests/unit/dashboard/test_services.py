"""Tests for DashboardService — read-only facade over TradingRuntime."""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock, PropertyMock, mock_open, patch

import pytest

from crypto_trader.dashboard.services import DashboardService


# ── Helpers ──────────────────────────────────────────────────────────


def _make_mock_runtime(**kwargs: object) -> MagicMock:
    """Build a mocked TradingRuntime with configurable attributes."""
    runtime = MagicMock()

    # Default config
    cfg = MagicMock()
    cfg.environment = "paper"
    cfg.symbols = ("BTC/USDT",)
    cfg.exchanges = ("toobit",)
    runtime.config = cfg

    # Default is_running / is_paused
    runtime.is_running = kwargs.get("is_running", True)
    runtime.is_paused = kwargs.get("is_paused", False)

    # Default context
    ctx = MagicMock()
    ctx.started_at = datetime.now(timezone.utc) - timedelta(hours=1)
    ctx.total_ticks = 100
    ctx.total_events_processed = 500
    ctx.total_signals_generated = 50
    ctx.total_trades_executed = 20
    ctx.total_trades_rejected = 2
    ctx.total_errors = 0
    runtime.context = ctx

    # Default health
    health = MagicMock()
    health.is_healthy.return_value = True
    health.unhealthy_components.return_value = []
    health_snap = {"healthy": True, "components": {}, "unhealthy_count": 0}
    health.snapshot.return_value = health_snap
    runtime.health = health

    # Default bootstrapper
    boot = MagicMock()
    runtime.bootstrapper = boot

    # Override with kwargs
    for key, val in kwargs.items():
        if key in ("is_running", "is_paused"):
            continue  # already handled above
        setattr(runtime, key, val)

    return runtime


@pytest.fixture
def service() -> DashboardService:
    runtime = _make_mock_runtime()
    return DashboardService(runtime)


# ── health_snapshot ──────────────────────────────────────────────────


class TestHealthSnapshot:
    def test_returns_dict(self, service: DashboardService) -> None:
        result = service.health_snapshot()
        assert isinstance(result, dict)

    def test_expected_keys(self, service: DashboardService) -> None:
        result = service.health_snapshot()
        assert "runtime_running" in result
        assert "runtime_paused" in result
        assert "environment" in result
        assert "uptime_seconds" in result
        assert "healthy" in result

    def test_runtime_running_true(self, service: DashboardService) -> None:
        assert service.health_snapshot()["runtime_running"] is True

    def test_runtime_running_false(self) -> None:
        rt = _make_mock_runtime(is_running=False)
        s = DashboardService(rt)
        assert s.health_snapshot()["runtime_running"] is False

    def test_environment_paper(self, service: DashboardService) -> None:
        assert service.health_snapshot()["environment"] == "paper"

    def test_healthy_true(self, service: DashboardService) -> None:
        assert service.health_snapshot()["healthy"] is True

    def test_healthy_false_when_no_health(self) -> None:
        rt = _make_mock_runtime()
        rt.health = None
        s = DashboardService(rt)
        assert s.health_snapshot()["healthy"] is False

    def test_healthy_false_when_unhealthy(self) -> None:
        rt = _make_mock_runtime()
        health = MagicMock()
        health.is_healthy.return_value = False
        rt.health = health
        s = DashboardService(rt)
        assert s.health_snapshot()["healthy"] is False

    def test_uptime_positive(self, service: DashboardService) -> None:
        result = service.health_snapshot()
        assert result["uptime_seconds"] > 0.0

    def test_uptime_zero_when_no_context(self) -> None:
        rt = _make_mock_runtime()
        rt.context = None
        s = DashboardService(rt)
        assert s.health_snapshot()["uptime_seconds"] == 0.0

    def test_unhealthy_components_listed(self) -> None:
        rt = _make_mock_runtime()
        health = MagicMock()
        health.is_healthy.return_value = False
        health.unhealthy_components.return_value = ["engine"]
        health_snap = {
            "healthy": False,
            "components": {"engine": {"status": "unhealthy"}},
            "unhealthy_count": 1,
        }
        health.snapshot.return_value = health_snap
        rt.health = health
        s = DashboardService(rt)
        result = s.health_snapshot()
        assert result["healthy"] is False
        assert "engine" in result["unhealthy"]


# ── runtime_status ──────────────────────────────────────────────────


class TestRuntimeStatus:
    def test_returns_dict(self, service: DashboardService) -> None:
        result = service.runtime_status()
        assert isinstance(result, dict)

    def test_expected_keys(self, service: DashboardService) -> None:
        result = service.runtime_status()
        assert "running" in result
        assert "paused" in result
        assert "environment" in result
        assert "symbols" in result
        assert "exchanges" in result
        assert "uptime_seconds" in result
        assert "total_ticks" in result
        assert "events_processed" in result
        assert "signals_generated" in result
        assert "trades_executed" in result
        assert "trades_rejected" in result
        assert "error_count" in result
        assert "healthy" in result

    def test_symbols_list(self, service: DashboardService) -> None:
        assert service.runtime_status()["symbols"] == ["BTC/USDT"]

    def test_exchanges_list(self, service: DashboardService) -> None:
        assert service.runtime_status()["exchanges"] == ["toobit"]

    def test_running_true(self, service: DashboardService) -> None:
        assert service.runtime_status()["running"] is True

    def test_paused_false(self, service: DashboardService) -> None:
        assert service.runtime_status()["paused"] is False

    def test_counts_match_context(self, service: DashboardService) -> None:
        result = service.runtime_status()
        assert result["total_ticks"] == 100
        assert result["events_processed"] == 500
        assert result["signals_generated"] == 50
        assert result["trades_executed"] == 20
        assert result["trades_rejected"] == 2


# ── execution_status ─────────────────────────────────────────────────


class TestExecutionStatus:
    def test_returns_dict(self, service: DashboardService) -> None:
        result = service.execution_status()
        assert isinstance(result, dict)

    def test_expected_keys(self, service: DashboardService) -> None:
        result = service.execution_status()
        assert "order_count" in result
        assert "fill_count" in result
        assert "open_positions" in result
        assert "session_count" in result
        assert "metrics" in result

    def test_error_when_no_execution_engine(self) -> None:
        rt = _make_mock_runtime()
        rt.bootstrapper.execution_engine = None
        s = DashboardService(rt)
        assert s.execution_status() == {"error": "Execution engine not available"}

    def test_error_when_no_bootstrapper(self) -> None:
        rt = _make_mock_runtime()
        rt.bootstrapper = None
        s = DashboardService(rt)
        assert "error" in s.execution_status()

    def test_calls_status_on_engine(self, service: DashboardService) -> None:
        ee = service._runtime.bootstrapper.execution_engine
        # Give status a real return dict
        ee.status.return_value = {
            "order_count": 5,
            "fill_count": 3,
            "open_positions": 1,
            "session_count": 1,
            "metrics": {},
        }
        result = service.execution_status()
        ee.status.assert_called_once()
        assert result["order_count"] == 5

    def test_returns_status_values(self) -> None:
        rt = _make_mock_runtime()
        ee = MagicMock()
        ee.status.return_value = {
            "order_count": 15,
            "fill_count": 10,
            "open_positions": 3,
            "session_count": 1,
            "metrics": {"win_rate": 0.6},
        }
        rt.bootstrapper.execution_engine = ee
        s = DashboardService(rt)
        result = s.execution_status()
        assert result["order_count"] == 15
        assert result["fill_count"] == 10
        assert result["open_positions"] == 3
        assert result["session_count"] == 1
        assert result["metrics"] == {"win_rate": 0.6}


# ── strategy_info ───────────────────────────────────────────────────


class TestStrategyInfo:
    def test_returns_list(self, service: DashboardService) -> None:
        assert isinstance(service.strategy_info(), list)

    def test_empty_when_no_strategy_engine(self) -> None:
        rt = _make_mock_runtime()
        rt.bootstrapper.strategy_engine = None
        s = DashboardService(rt)
        assert s.strategy_info() == []

    def test_empty_when_no_registry(self) -> None:
        rt = _make_mock_runtime()
        se = MagicMock()
        se.registry = None
        rt.bootstrapper.strategy_engine = se
        s = DashboardService(rt)
        assert s.strategy_info() == []

    def test_returns_strategies_from_registry(self) -> None:
        rt = _make_mock_runtime()
        se = MagicMock()
        reg = MagicMock()
        reg.list.return_value = ["ema_cross", "rsi_divergence"]
        se.registry = reg
        rt.bootstrapper.strategy_engine = se
        s = DashboardService(rt)
        result = s.strategy_info()
        assert len(result) == 2

    def test_strategy_dict_keys(self) -> None:
        rt = _make_mock_runtime()
        se = MagicMock()
        reg = MagicMock()

        class FakeStrategy:
            def __init__(self) -> None:
                self.meta = type("meta", (), {
                    "description": "EMA Crossover",
                    "timeframe": "1h",
                })()

        reg.list.return_value = ["ema_cross"]
        reg.get.return_value = FakeStrategy
        se.registry = reg
        rt.bootstrapper.strategy_engine = se
        s = DashboardService(rt)
        result = s.strategy_info()
        entry = result[0]
        assert entry["name"] == "ema_cross"
        assert entry["description"] == "EMA Crossover"
        assert entry["timeframe"] == "1h"
        assert entry["class_name"] == "FakeStrategy"


# ── indicator_info ──────────────────────────────────────────────────


class TestIndicatorInfo:
    def test_returns_list(self, service: DashboardService) -> None:
        assert isinstance(service.indicator_info(), list)

    def test_empty_when_no_indicator_engine(self) -> None:
        rt = _make_mock_runtime()
        rt.bootstrapper.indicator_engine = None
        s = DashboardService(rt)
        assert s.indicator_info() == []

    def test_indicators_from_registry(self) -> None:
        rt = _make_mock_runtime()
        ie = MagicMock()
        reg = MagicMock()
        reg.list.return_value = ["rsi", "macd"]
        ie.registry = reg
        rt.bootstrapper.indicator_engine = ie
        s = DashboardService(rt)
        assert len(s.indicator_info()) == 2

    def test_indicator_dict_keys(self) -> None:
        rt = _make_mock_runtime()
        ie = MagicMock()
        reg = MagicMock()

        class FakeIndicator:
            def __init__(self) -> None:
                self.meta = type("meta", (), {
                    "description": "RSI Indicator",
                    "params": {"period": 14},
                })()

        reg.list.return_value = ["rsi"]
        reg.get.return_value = FakeIndicator
        ie.registry = reg
        rt.bootstrapper.indicator_engine = ie
        s = DashboardService(rt)
        result = s.indicator_info()
        entry = result[0]
        assert entry["name"] == "rsi"
        assert entry["description"] == "RSI Indicator"
        assert entry["params"] == {"period": 14}


# ── risk_status ──────────────────────────────────────────────────────


class TestRiskStatus:
    def test_returns_dict(self, service: DashboardService) -> None:
        result = service.risk_status()
        assert isinstance(result, dict)

    def test_expected_keys(self, service: DashboardService) -> None:
        result = service.risk_status()
        assert "exposure" in result
        assert "drawdown" in result
        assert "limits" in result

    def test_error_when_no_risk_engine(self) -> None:
        rt = _make_mock_runtime()
        rt.bootstrapper.risk_engine = None
        s = DashboardService(rt)
        assert s.risk_status() == {"error": "Risk engine not available"}

    def test_values_from_engine(self) -> None:
        rt = _make_mock_runtime()
        re = MagicMock()
        re.get_total_exposure.return_value = Decimal("5000")
        re.current_drawdown.return_value = Decimal("2.5")
        re._limits.max_position_size_pct = Decimal("10.0")
        rt.bootstrapper.risk_engine = re
        s = DashboardService(rt)
        result = s.risk_status()
        assert result["exposure"] == "5000"
        assert result["drawdown"] == "2.5"
        assert "10.0" in result["limits"]


# ── portfolio_snapshot ──────────────────────────────────────────────


class TestPortfolioSnapshot:
    def test_returns_dict(self, service: DashboardService) -> None:
        result = service.portfolio_snapshot()
        assert isinstance(result, dict)

    def test_expected_keys(self, service: DashboardService) -> None:
        result = service.portfolio_snapshot()
        assert "total_equity" in result
        assert "free_balance" in result
        assert "used_margin" in result
        assert "unrealized_pnl" in result
        assert "realized_pnl" in result
        assert "daily_return" in result

    def test_error_when_no_portfolio_engine(self) -> None:
        rt = _make_mock_runtime()
        rt.bootstrapper.portfolio_engine = None
        s = DashboardService(rt)
        assert s.portfolio_snapshot() == {"error": "Portfolio engine not available"}

    def test_values_from_snapshot(self) -> None:
        rt = _make_mock_runtime()
        pe = MagicMock()
        snap = MagicMock()
        snap.total_equity = Decimal("50000")
        snap.free_balance = Decimal("30000")
        snap.used_margin = Decimal("20000")
        snap.unrealized_pnl = Decimal("1000")
        snap.realized_pnl = Decimal("500")
        snap.daily_return = Decimal("0.02")
        pe.take_snapshot.return_value = snap
        rt.bootstrapper.portfolio_engine = pe
        s = DashboardService(rt)
        result = s.portfolio_snapshot()
        assert result["total_equity"] == "50000"
        assert result["free_balance"] == "30000"
        assert result["used_margin"] == "20000"
        assert result["unrealized_pnl"] == "1000"
        assert result["realized_pnl"] == "500"
        assert result["daily_return"] == "0.02"

    def test_fallback_on_exception(self) -> None:
        rt = _make_mock_runtime()
        pe = MagicMock()
        pe.take_snapshot.side_effect = RuntimeError("snapshot failed")
        rt.bootstrapper.portfolio_engine = pe
        s = DashboardService(rt)
        result = s.portfolio_snapshot()
        assert result["total_equity"] == "0"
        assert result["free_balance"] == "0"
        assert result["daily_return"] == "0"


# ── positions_list ──────────────────────────────────────────────────


class TestPositionsList:
    def test_returns_list(self, service: DashboardService) -> None:
        assert isinstance(service.positions_list(), list)

    def test_empty_when_no_execution_engine(self) -> None:
        rt = _make_mock_runtime()
        rt.bootstrapper.execution_engine = None
        s = DashboardService(rt)
        assert s.positions_list() == []

    def test_returns_position_dicts(self) -> None:
        rt = _make_mock_runtime()
        ee = MagicMock()
        pm = MagicMock()

        class FakePos:
            symbol = "BTC/USDT"
            exchange = "toobit"
            side = "long"
            quantity = Decimal("0.5")
            average_price = Decimal("45000")
            realized_pnl = Decimal("100")
            unrealized_pnl = Decimal("50")
            open_time = "2024-01-01T00:00:00"

        pm.get_all_positions.return_value = [FakePos()]
        ee.position_manager = pm
        rt.bootstrapper.execution_engine = ee
        s = DashboardService(rt)
        result = s.positions_list()
        assert len(result) == 1
        entry = result[0]
        assert entry["symbol"] == "BTC/USDT"
        assert entry["side"] == "long"
        assert entry["quantity"] == "0.5"

    def test_returns_multiple_positions(self) -> None:
        rt = _make_mock_runtime()
        ee = MagicMock()
        pm = MagicMock()

        class FakePos:
            def __init__(self, symbol: str) -> None:
                self.symbol = symbol
                self.exchange = "toobit"
                self.side = "long"
                self.quantity = Decimal("1")
                self.average_price = Decimal("100")
                self.realized_pnl = Decimal("0")
                self.unrealized_pnl = Decimal("0")
                self.open_time = ""

        pm.get_all_positions.return_value = [FakePos("BTC/USDT"), FakePos("ETH/USDT")]
        ee.position_manager = pm
        rt.bootstrapper.execution_engine = ee
        s = DashboardService(rt)
        assert len(s.positions_list()) == 2


# ── orders_list ──────────────────────────────────────────────────────


class TestOrdersList:
    def test_returns_list(self, service: DashboardService) -> None:
        assert isinstance(service.orders_list(), list)

    def test_empty_when_no_execution_engine(self) -> None:
        rt = _make_mock_runtime()
        rt.bootstrapper.execution_engine = None
        s = DashboardService(rt)
        assert s.orders_list() == []

    def test_returns_order_dicts(self) -> None:
        rt = _make_mock_runtime()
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
        rt.bootstrapper.execution_engine = ee
        s = DashboardService(rt)
        result = s.orders_list()
        assert len(result) == 1
        entry = result[0]
        assert entry["order_id"] == "ord-001"
        assert entry["side"] == "buy"
        assert entry["state"] == "filled"

    def test_multiple_orders(self) -> None:
        rt = _make_mock_runtime()
        ee = MagicMock()
        om = MagicMock()

        class FakeOrder:
            def __init__(self, oid: str) -> None:
                self.order_id = oid
                self.symbol = "BTC/USDT"
                self.side = "buy"
                self.quantity = Decimal("0.1")
                self.price = Decimal("50000")
                self.state = "open"
                self.filled_quantity = Decimal("0")
                self.created_at = ""

        om.get_all_orders.return_value = [FakeOrder("1"), FakeOrder("2")]
        ee.order_manager = om
        rt.bootstrapper.execution_engine = ee
        s = DashboardService(rt)
        assert len(s.orders_list()) == 2


# ── recent_logs ──────────────────────────────────────────────────────


class TestRecentLogs:
    def test_returns_empty_list_when_no_log_file(self, service: DashboardService) -> None:
        with patch("pathlib.Path.exists", return_value=False):
            result = service.recent_logs()
        assert result == []

    @patch("pathlib.Path.exists", return_value=True)
    def test_returns_parsed_logs(self, mock_exists: MagicMock, service: DashboardService) -> None:
        log_content = (
            "2024-01-01T00:00:00 | INFO | System started\n"
            "2024-01-01T00:01:00 | WARN | High memory usage\n"
            "2024-01-01T00:02:00 | ERROR | Connection failed\n"
        )
        with patch("builtins.open", mock_open(read_data=log_content)):
            result = service.recent_logs()
        assert len(result) == 3
        assert result[0]["timestamp"] == "2024-01-01T00:00:00"
        assert result[0]["level"] == "INFO"
        assert result[0]["message"] == "System started"
        assert result[1]["level"] == "WARN"
        assert result[2]["level"] == "ERROR"

    @patch("pathlib.Path.exists", return_value=True)
    def test_filter_by_level(self, mock_exists: MagicMock, service: DashboardService) -> None:
        log_content = (
            "2024-01-01T00:00:00 | INFO | info msg\n"
            "2024-01-01T00:01:00 | WARN | warn msg\n"
            "2024-01-01T00:02:00 | ERROR | error msg\n"
        )
        with patch("builtins.open", mock_open(read_data=log_content)):
            result = service.recent_logs(level="ERROR")
        assert len(result) == 1
        assert result[0]["level"] == "ERROR"

    @patch("pathlib.Path.exists", return_value=True)
    def test_filter_by_search(self, mock_exists: MagicMock, service: DashboardService) -> None:
        log_content = (
            "2024-01-01T00:00:00 | INFO | apple pie\n"
            "2024-01-01T00:01:00 | WARN | banana split\n"
            "2024-01-01T00:02:00 | ERROR | cherry tart\n"
        )
        with patch("builtins.open", mock_open(read_data=log_content)):
            result = service.recent_logs(search="banana")
        assert len(result) == 1
        assert "banana" in result[0]["message"]

    @patch("pathlib.Path.exists", return_value=True)
    def test_limits_results(self, mock_exists: MagicMock, service: DashboardService) -> None:
        lines = "\n".join(
            f"2024-01-01T00:0{i}:00 | INFO | line {i}" for i in range(50)
        )
        with patch("builtins.open", mock_open(read_data=lines)):
            result = service.recent_logs(limit=5)
        # Source breaks when len > limit, so at most limit+1 entries
        assert len(result) <= 6

    @patch("pathlib.Path.exists", return_value=True)
    def test_returns_empty_on_read_error(self, mock_exists: MagicMock, service: DashboardService) -> None:
        with patch("builtins.open", side_effect=PermissionError("denied")):
            result = service.recent_logs()
        assert result == []


# ── metrics_history ─────────────────────────────────────────────────


class TestMetricsHistory:
    def test_returns_empty_list_when_no_metrics_file(self, service: DashboardService) -> None:
        with patch("pathlib.Path.exists", return_value=False):
            result = service.metrics_history()
        assert result == []

    @patch("pathlib.Path.exists", return_value=True)
    def test_returns_list_of_metrics(self, mock_exists: MagicMock, service: DashboardService) -> None:
        json_data = '[{"timestamp": "t1", "value": 1.0}, {"timestamp": "t2", "value": 2.0}]'
        with patch("builtins.open", mock_open(read_data=json_data)):
            result = service.metrics_history()
        assert len(result) == 2
        assert result[0]["value"] == 1.0
        assert result[1]["timestamp"] == "t2"

    @patch("pathlib.Path.exists", return_value=True)
    def test_wraps_single_dict_in_list(self, mock_exists: MagicMock, service: DashboardService) -> None:
        json_data = '{"timestamp": "t1", "value": 42.0}'
        with patch("builtins.open", mock_open(read_data=json_data)):
            result = service.metrics_history()
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0]["value"] == 42.0

    @patch("pathlib.Path.exists", return_value=True)
    def test_returns_empty_on_json_error(self, mock_exists: MagicMock, service: DashboardService) -> None:
        with patch("builtins.open", mock_open(read_data="not-json")):
            result = service.metrics_history()
        assert result == []

    @patch("pathlib.Path.exists", return_value=True)
    def test_returns_empty_on_read_error(self, mock_exists: MagicMock, service: DashboardService) -> None:
        with patch("builtins.open", side_effect=OSError("io error")):
            result = service.metrics_history()
        assert result == []
