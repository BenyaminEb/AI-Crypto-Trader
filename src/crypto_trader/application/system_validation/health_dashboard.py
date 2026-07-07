"""HealthDashboard — system health status for all subsystems.

Generates health dashboard data for indicators, strategies, risk
models, portfolio metrics, backtesting, optimization, replay,
walkforward, and forward testing subsystems.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


class HealthDashboard:
    """Generates health dashboard data for all subsystems.

    Each check returns a dict with:
    - status: "healthy" | "degraded" | "unhealthy" | "not_configured"
    - details: subsystem-specific info
    - timestamp: check timestamp
    """

    def __init__(
        self,
        indicator_engine: Any = None,
        strategy_engine: Any = None,
        risk_engine: Any = None,
        portfolio_engine: Any = None,
        backtest_engine: Any = None,
        optimizer: Any = None,
        replay_engine: Any = None,
        walkforward_engine: Any = None,
        forward_testing_engine: Any = None,
    ) -> None:
        self._indicator_engine = indicator_engine
        self._strategy_engine = strategy_engine
        self._risk_engine = risk_engine
        self._portfolio_engine = portfolio_engine
        self._backtest_engine = backtest_engine
        self._optimizer = optimizer
        self._replay_engine = replay_engine
        self._walkforward_engine = walkforward_engine
        self._forward_testing_engine = forward_testing_engine

    async def check_all(self) -> dict[str, Any]:
        """Check health of all subsystems.

        Returns unified dashboard dict with per-subsystem status
        and overall health.
        """
        checks = {
            "indicators": await self._check_indicators(),
            "strategies": await self._check_strategies(),
            "risk_models": await self._check_risk_models(),
            "portfolio_metrics": await self._check_portfolio_metrics(),
            "backtesting": await self._check_backtesting(),
            "optimization": await self._check_optimization(),
            "replay": await self._check_replay(),
            "walkforward": await self._check_walkforward(),
            "forward_testing": await self._check_forward_testing(),
        }

        statuses = [v["status"] for v in checks.values()]
        if any(s == "unhealthy" for s in statuses):
            overall = "unhealthy"
        elif any(s == "degraded" for s in statuses):
            overall = "degraded"
        elif all(s == "healthy" for s in statuses):
            overall = "healthy"
        else:
            overall = "unknown"

        checks["overall"] = overall
        checks["timestamp"] = datetime.now(timezone.utc).isoformat()
        return checks

    async def _check_indicators(self) -> dict[str, Any]:
        """Check indicator engine health."""
        now = datetime.now(timezone.utc).isoformat()
        if self._indicator_engine is None:
            return {
                "status": "not_configured",
                "details": "IndicatorEngine not injected",
                "timestamp": now,
            }
        try:
            reg = self._indicator_engine.list_indicators()
            indicator_count = len(reg)
            status = "healthy" if indicator_count > 0 else "degraded"
            return {
                "status": status,
                "indicator_count": indicator_count,
                "indicators": list(reg) if reg else [],
                "details": f"{indicator_count} indicators registered",
                "timestamp": now,
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "details": str(e),
                "timestamp": now,
                "error": str(e),
            }

    async def _check_strategies(self) -> dict[str, Any]:
        """Check strategy engine health."""
        now = datetime.now(timezone.utc).isoformat()
        if self._strategy_engine is None:
            return {
                "status": "not_configured",
                "details": "StrategyEngine not injected",
                "timestamp": now,
            }
        try:
            reg = self._strategy_engine.list_strategies()
            count = len(reg)
            status = "healthy" if count > 0 else "degraded"
            return {
                "status": status,
                "strategy_count": count,
                "strategies": list(reg) if reg else [],
                "details": f"{count} strategies registered",
                "timestamp": now,
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "details": str(e),
                "timestamp": now,
                "error": str(e),
            }

    async def _check_risk_models(self) -> dict[str, Any]:
        """Check risk engine health."""
        now = datetime.now(timezone.utc).isoformat()
        if self._risk_engine is None:
            return {
                "status": "not_configured",
                "details": "RiskEngine not injected",
                "timestamp": now,
            }
        try:
            reg = self._risk_engine.list_models()
            count = len(reg)
            status = "healthy" if count > 0 else "degraded"
            return {
                "status": status,
                "model_count": count,
                "models": list(reg) if reg else [],
                "details": f"{count} risk models registered",
                "timestamp": now,
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "details": str(e),
                "timestamp": now,
                "error": str(e),
            }

    async def _check_portfolio_metrics(self) -> dict[str, Any]:
        """Check portfolio engine health."""
        now = datetime.now(timezone.utc).isoformat()
        if self._portfolio_engine is None:
            return {
                "status": "not_configured",
                "details": "PortfolioEngine not injected",
                "timestamp": now,
            }
        try:
            reg = self._portfolio_engine.list_metrics()
            count = len(reg)
            status = "healthy" if count > 0 else "degraded"
            return {
                "status": status,
                "metric_count": count,
                "metrics": list(reg) if reg else [],
                "details": f"{count} portfolio metrics registered",
                "timestamp": now,
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "details": str(e),
                "timestamp": now,
                "error": str(e),
            }

    async def _check_backtesting(self) -> dict[str, Any]:
        """Check backtesting engine health."""
        now = datetime.now(timezone.utc).isoformat()
        if self._backtest_engine is None:
            return {
                "status": "not_configured",
                "details": "BacktestEngine not injected",
                "timestamp": now,
            }
        try:
            status = "healthy"
            return {
                "status": status,
                "details": "BacktestEngine loaded",
                "timestamp": now,
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "details": str(e),
                "timestamp": now,
                "error": str(e),
            }

    async def _check_optimization(self) -> dict[str, Any]:
        """Check optimization engine health."""
        now = datetime.now(timezone.utc).isoformat()
        if self._optimizer is None:
            return {
                "status": "not_configured",
                "details": "Optimizer not injected",
                "timestamp": now,
            }
        try:
            return {
                "status": "healthy",
                "details": "Optimizer loaded",
                "timestamp": now,
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "details": str(e),
                "timestamp": now,
                "error": str(e),
            }

    async def _check_replay(self) -> dict[str, Any]:
        """Check replay engine health."""
        now = datetime.now(timezone.utc).isoformat()
        if self._replay_engine is None:
            return {
                "status": "not_configured",
                "details": "ReplayEngine not injected",
                "timestamp": now,
            }
        try:
            return {
                "status": "healthy",
                "details": "ReplayEngine loaded",
                "timestamp": now,
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "details": str(e),
                "timestamp": now,
                "error": str(e),
            }

    async def _check_walkforward(self) -> dict[str, Any]:
        """Check walkforward engine health."""
        now = datetime.now(timezone.utc).isoformat()
        if self._walkforward_engine is None:
            return {
                "status": "not_configured",
                "details": "WalkForwardEngine not injected",
                "timestamp": now,
            }
        try:
            return {
                "status": "healthy",
                "details": "WalkForwardEngine loaded",
                "timestamp": now,
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "details": str(e),
                "timestamp": now,
                "error": str(e),
            }

    async def _check_forward_testing(self) -> dict[str, Any]:
        """Check forward testing engine health."""
        now = datetime.now(timezone.utc).isoformat()
        if self._forward_testing_engine is None:
            return {
                "status": "not_configured",
                "details": "ForwardTestingEngine not injected",
                "timestamp": now,
            }
        try:
            return {
                "status": "healthy",
                "details": "ForwardTestingEngine loaded",
                "timestamp": now,
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "details": str(e),
                "timestamp": now,
                "error": str(e),
            }
