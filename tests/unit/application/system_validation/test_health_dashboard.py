"""Tests for health_dashboard module — HealthDashboard."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio

from crypto_trader.application.system_validation.health_dashboard import (
    HealthDashboard,
)


class TestHealthDashboard:
    """Test HealthDashboard.check_all() and individual checks."""

    @pytest_asyncio.fixture
    def healthy_engines(self):
        """Create engines all reporting healthy status."""
        ie = MagicMock()
        ie.list_indicators.return_value = ["sma", "ema", "rsi", "macd", "bbands"]

        se = MagicMock()
        se.list_strategies.return_value = ["ema_cross", "macd_cross", "rsi_mean_rev"]

        re = MagicMock()
        re.list_models.return_value = ["var", "position_sizing", "max_drawdown"]

        pe = MagicMock()
        pe.list_metrics.return_value = ["sharpe", "sortino", "calmar", "max_dd"]

        return {
            "indicator_engine": ie,
            "strategy_engine": se,
            "risk_engine": re,
            "portfolio_engine": pe,
            "backtest_engine": MagicMock(),
            "optimizer": MagicMock(),
            "replay_engine": MagicMock(),
            "walkforward_engine": MagicMock(),
            "forward_testing_engine": MagicMock(),
        }

    @pytest.mark.asyncio
    async def test_check_all_returns_nine_subsystems_plus_overall(self, healthy_engines):
        d = HealthDashboard(**healthy_engines)
        result = await d.check_all()
        assert "indicators" in result
        assert "strategies" in result
        assert "risk_models" in result
        assert "portfolio_metrics" in result
        assert "backtesting" in result
        assert "optimization" in result
        assert "replay" in result
        assert "walkforward" in result
        assert "forward_testing" in result
        assert "overall" in result
        assert "timestamp" in result

    @pytest.mark.asyncio
    async def test_all_healthy_overall_healthy(self, healthy_engines):
        d = HealthDashboard(**healthy_engines)
        result = await d.check_all()
        assert result["overall"] == "healthy"

    @pytest.mark.asyncio
    async def test_one_unhealthy_overall_unhealthy(self, healthy_engines):
        healthy_engines["indicator_engine"].list_indicators.side_effect = RuntimeError("crash")
        d = HealthDashboard(**healthy_engines)
        result = await d.check_all()
        assert result["indicators"]["status"] == "unhealthy"
        assert result["overall"] == "unhealthy"

    @pytest.mark.asyncio
    async def test_one_degraded_overall_degraded(self, healthy_engines):
        healthy_engines["indicator_engine"].list_indicators.return_value = []
        d = HealthDashboard(**healthy_engines)
        result = await d.check_all()
        assert result["indicators"]["status"] == "degraded"
        assert result["overall"] == "degraded"

    @pytest.mark.asyncio
    async def test_degraded_and_unhealthy_overall_unhealthy(self, healthy_engines):
        """Unhealthy takes precedence over degraded."""
        healthy_engines["indicator_engine"].list_indicators.return_value = []
        healthy_engines["strategy_engine"].list_strategies.side_effect = RuntimeError("crash")
        d = HealthDashboard(**healthy_engines)
        result = await d.check_all()
        assert result["indicators"]["status"] == "degraded"
        assert result["strategies"]["status"] == "unhealthy"
        assert result["overall"] == "unhealthy"

    @pytest.mark.asyncio
    async def test_all_not_configured_overall_unknown(self):
        """All engines None = not_configured, no healthy/degraded/unhealthy."""
        d = HealthDashboard()
        result = await d.check_all()
        # All not_configured means no healthy status found
        assert result["overall"] == "unknown"

    @pytest.mark.asyncio
    async def test_indicator_engine_not_configured(self):
        d = HealthDashboard()
        result = await d.check_all()
        assert result["indicators"]["status"] == "not_configured"
        assert "IndicatorEngine not injected" in result["indicators"]["details"]

    @pytest.mark.asyncio
    async def test_indicator_engine_healthy(self, healthy_engines):
        d = HealthDashboard(**healthy_engines)
        result = await d.check_all()
        assert result["indicators"]["status"] == "healthy"
        assert result["indicators"]["indicator_count"] == 5
        assert result["indicators"]["indicators"] == ["sma", "ema", "rsi", "macd", "bbands"]

    @pytest.mark.asyncio
    async def test_indicator_engine_unhealthy(self, healthy_engines):
        healthy_engines["indicator_engine"].list_indicators.side_effect = RuntimeError("fail")
        d = HealthDashboard(**healthy_engines)
        result = await d.check_all()
        assert result["indicators"]["status"] == "unhealthy"
        assert "error" in result["indicators"]

    @pytest.mark.asyncio
    async def test_strategy_engine_healthy(self, healthy_engines):
        d = HealthDashboard(**healthy_engines)
        result = await d.check_all()
        assert result["strategies"]["status"] == "healthy"
        assert result["strategies"]["strategy_count"] == 3

    @pytest.mark.asyncio
    async def test_strategy_engine_unhealthy(self, healthy_engines):
        healthy_engines["strategy_engine"].list_strategies.side_effect = RuntimeError("fail")
        d = HealthDashboard(**healthy_engines)
        result = await d.check_all()
        assert result["strategies"]["status"] == "unhealthy"

    @pytest.mark.asyncio
    async def test_risk_models_healthy(self, healthy_engines):
        d = HealthDashboard(**healthy_engines)
        result = await d.check_all()
        assert result["risk_models"]["status"] == "healthy"
        assert result["risk_models"]["model_count"] == 3

    @pytest.mark.asyncio
    async def test_risk_models_unhealthy(self, healthy_engines):
        healthy_engines["risk_engine"].list_models.side_effect = RuntimeError("fail")
        d = HealthDashboard(**healthy_engines)
        result = await d.check_all()
        assert result["risk_models"]["status"] == "unhealthy"

    @pytest.mark.asyncio
    async def test_portfolio_metrics_healthy(self, healthy_engines):
        d = HealthDashboard(**healthy_engines)
        result = await d.check_all()
        assert result["portfolio_metrics"]["status"] == "healthy"
        assert result["portfolio_metrics"]["metric_count"] == 4

    @pytest.mark.asyncio
    async def test_portfolio_metrics_unhealthy(self, healthy_engines):
        healthy_engines["portfolio_engine"].list_metrics.side_effect = RuntimeError("fail")
        d = HealthDashboard(**healthy_engines)
        result = await d.check_all()
        assert result["portfolio_metrics"]["status"] == "unhealthy"

    @pytest.mark.asyncio
    async def test_backtesting_healthy(self, healthy_engines):
        d = HealthDashboard(**healthy_engines)
        result = await d.check_all()
        assert result["backtesting"]["status"] == "healthy"

    @pytest.mark.asyncio
    async def test_backtesting_not_configured(self):
        d = HealthDashboard()
        result = await d.check_all()
        assert result["backtesting"]["status"] == "not_configured"

    @pytest.mark.asyncio
    async def test_optimization_healthy(self, healthy_engines):
        d = HealthDashboard(**healthy_engines)
        result = await d.check_all()
        assert result["optimization"]["status"] == "healthy"

    @pytest.mark.asyncio
    async def test_optimization_not_configured(self):
        d = HealthDashboard()
        result = await d.check_all()
        assert result["optimization"]["status"] == "not_configured"

    @pytest.mark.asyncio
    async def test_replay_healthy(self, healthy_engines):
        d = HealthDashboard(**healthy_engines)
        result = await d.check_all()
        assert result["replay"]["status"] == "healthy"

    @pytest.mark.asyncio
    async def test_replay_not_configured(self):
        d = HealthDashboard()
        result = await d.check_all()
        assert result["replay"]["status"] == "not_configured"

    @pytest.mark.asyncio
    async def test_walkforward_healthy(self, healthy_engines):
        d = HealthDashboard(**healthy_engines)
        result = await d.check_all()
        assert result["walkforward"]["status"] == "healthy"

    @pytest.mark.asyncio
    async def test_forward_testing_healthy(self, healthy_engines):
        d = HealthDashboard(**healthy_engines)
        result = await d.check_all()
        assert result["forward_testing"]["status"] == "healthy"

    @pytest.mark.asyncio
    async def test_forward_testing_not_configured(self):
        d = HealthDashboard()
        result = await d.check_all()
        assert result["forward_testing"]["status"] == "not_configured"

    @pytest.mark.asyncio
    async def test_timestamp_present(self, healthy_engines):
        d = HealthDashboard(**healthy_engines)
        result = await d.check_all()
        assert "timestamp" in result
        assert isinstance(result["timestamp"], str)
        assert "T" in result["timestamp"]  # ISO format

    @pytest.mark.asyncio
    async def test_indicator_engine_degraded_zero_indicators(self, healthy_engines):
        healthy_engines["indicator_engine"].list_indicators.return_value = []
        d = HealthDashboard(**healthy_engines)
        result = await d.check_all()
        assert result["indicators"]["status"] == "degraded"
        assert result["indicators"]["indicator_count"] == 0

    @pytest.mark.asyncio
    async def test_strategy_engine_degraded_zero_strategies(self, healthy_engines):
        healthy_engines["strategy_engine"].list_strategies.return_value = []
        d = HealthDashboard(**healthy_engines)
        result = await d.check_all()
        assert result["strategies"]["status"] == "degraded"
        assert result["strategies"]["strategy_count"] == 0

    @pytest.mark.asyncio
    async def test_all_subsystem_statuses_present(self, healthy_engines):
        d = HealthDashboard(**healthy_engines)
        result = await d.check_all()
        statuses = [
            result[k]["status"]
            for k in ["indicators", "strategies", "risk_models", "portfolio_metrics",
                       "backtesting", "optimization", "replay", "walkforward", "forward_testing"]
        ]
        assert all(s == "healthy" for s in statuses)
