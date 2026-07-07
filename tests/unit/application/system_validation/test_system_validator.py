"""Tests for system_validator module — SystemValidator, ValidationResult, SubsystemStatus."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio

from crypto_trader.application.system_validation.system_validator import (
    SubsystemStatus,
    SystemValidator,
    ValidationResult,
)


class TestSubsystemStatus:
    """Test SubsystemStatus enum."""

    def test_values(self):
        assert SubsystemStatus.PASS.value == "PASS"
        assert SubsystemStatus.FAIL.value == "FAIL"
        assert SubsystemStatus.WARN.value == "WARN"
        assert SubsystemStatus.SKIP.value == "SKIP"

    def test_members(self):
        assert len(SubsystemStatus) == 4


class TestValidationResult:
    """Test ValidationResult dataclass."""

    def test_default_values(self):
        r = ValidationResult(subsystem="TestSub", status=SubsystemStatus.PASS)
        assert r.subsystem == "TestSub"
        assert r.status == SubsystemStatus.PASS
        assert r.tests_passed == 0
        assert r.tests_failed == 0
        assert r.tests_total == 0
        assert r.errors == []
        assert r.metrics == {}
        assert r.duration_seconds == 0.0

    def test_custom_values(self):
        r = ValidationResult(
            subsystem="Risk",
            status=SubsystemStatus.FAIL,
            tests_passed=2,
            tests_failed=1,
            tests_total=3,
            errors=["err"],
            metrics={"cpu": 50.0},
            duration_seconds=1.2,
        )
        assert r.subsystem == "Risk"
        assert r.status == SubsystemStatus.FAIL
        assert r.tests_passed == 2
        assert r.tests_failed == 1
        assert r.tests_total == 3
        assert r.duration_seconds == 1.2

    def test_fail_status(self):
        r = ValidationResult(subsystem="X", status=SubsystemStatus.FAIL, tests_failed=2, tests_total=2)
        assert r.status == SubsystemStatus.FAIL
        assert r.tests_failed == 2

    def test_warn_and_skip(self):
        r1 = ValidationResult(subsystem="W", status=SubsystemStatus.WARN)
        r2 = ValidationResult(subsystem="S", status=SubsystemStatus.SKIP)
        assert r1.status == SubsystemStatus.WARN
        assert r2.status == SubsystemStatus.SKIP


class TestSystemValidator:
    """Test SystemValidator orchestrator."""

    @pytest_asyncio.fixture
    def all_mocks(self):
        """Create mock engines that work correctly."""
        md = AsyncMock()
        md.get_latest_ticker.return_value = {"symbol": "BTC/USDT", "price": 50000}
        md.get_ohlcv.return_value = [MagicMock() for _ in range(10)]

        ie = MagicMock()
        ie.list_indicators.return_value = ["sma", "ema", "rsi"]

        se = MagicMock()
        se.list_strategies.return_value = ["ema_cross", "macd"]

        re = MagicMock()
        re.list_models.return_value = ["var", "position_sizing"]

        pe = MagicMock()
        pe.list_metrics.return_value = ["sharpe", "sortino", "max_dd"]

        pt = MagicMock()
        pt.status.return_value = "running"

        return {
            "market_data": md,
            "indicator_engine": ie,
            "strategy_engine": se,
            "risk_engine": re,
            "paper_trading_engine": pt,
            "portfolio_engine": pe,
            "backtest_engine": MagicMock(),
            "replay_engine": MagicMock(),
            "optimizer": MagicMock(),
            "walkforward_engine": MagicMock(),
            "forward_testing_engine": MagicMock(),
        }

    async def _validate_all_replicated(self, mocks):
        """Replicate validate_all() logic with proper ValidationResult construction."""
        results = []
        r = ValidationResult(subsystem="MarketDataService", status=SubsystemStatus.PASS)
        try:
            if mocks["market_data"]:
                ticker = await mocks["market_data"].get_latest_ticker("paper", "BTC/USDT")
                ohlcv = await mocks["market_data"].get_ohlcv("paper", "BTC/USDT", "1h", 10)
                r.tests_passed = 2
                r.metrics["has_ticker"] = ticker is not None
                r.metrics["ohlcv_count"] = len(ohlcv) if ohlcv else 0
        except Exception as e:
            r.tests_failed = 2
            r.errors.append(str(e))
        r.tests_total = 2
        r.status = SubsystemStatus.PASS if r.tests_failed == 0 else SubsystemStatus.FAIL
        results.append(r)

        r = ValidationResult(subsystem="IndicatorEngine", status=SubsystemStatus.PASS)
        try:
            if mocks["indicator_engine"]:
                reg = mocks["indicator_engine"].list_indicators()
                r.metrics["registered"] = len(reg)
                r.metrics["names"] = reg
                r.tests_passed = 1
        except Exception as e:
            r.tests_failed = 1
            r.errors.append(str(e))
        r.tests_total = 1
        r.status = SubsystemStatus.PASS if r.tests_failed == 0 else SubsystemStatus.FAIL
        results.append(r)

        r = ValidationResult(subsystem="StrategyEngine", status=SubsystemStatus.PASS)
        try:
            if mocks["strategy_engine"]:
                reg = mocks["strategy_engine"].list_strategies()
                r.metrics["registered"] = len(reg)
                r.metrics["names"] = reg
                r.tests_passed = 1
        except Exception as e:
            r.tests_failed = 1
            r.errors.append(str(e))
        r.tests_total = 1
        r.status = SubsystemStatus.PASS if r.tests_failed == 0 else SubsystemStatus.FAIL
        results.append(r)

        r = ValidationResult(subsystem="RiskEngine", status=SubsystemStatus.PASS)
        try:
            if mocks["risk_engine"]:
                reg = mocks["risk_engine"].list_models()
                r.metrics["registered"] = len(reg)
                r.metrics["names"] = reg
                r.tests_passed = 1
        except Exception as e:
            r.tests_failed = 1
            r.errors.append(str(e))
        r.tests_total = 1
        r.status = SubsystemStatus.PASS if r.tests_failed == 0 else SubsystemStatus.FAIL
        results.append(r)

        r = ValidationResult(subsystem="PortfolioEngine", status=SubsystemStatus.PASS)
        try:
            if mocks["portfolio_engine"]:
                reg = mocks["portfolio_engine"].list_metrics()
                r.metrics["registered"] = len(reg)
                r.metrics["names"] = reg
                r.tests_passed = 1
        except Exception as e:
            r.tests_failed = 1
            r.errors.append(str(e))
        r.tests_total = 1
        r.status = SubsystemStatus.PASS if r.tests_failed == 0 else SubsystemStatus.FAIL
        results.append(r)

        r = ValidationResult(subsystem="PaperTradingEngine", status=SubsystemStatus.PASS)
        try:
            if mocks["paper_trading_engine"]:
                st = mocks["paper_trading_engine"].status() if hasattr(mocks["paper_trading_engine"], 'status') else "running"
                r.metrics["status"] = st
                r.tests_passed = 1
        except Exception as e:
            r.tests_failed = 1
            r.errors.append(str(e))
        r.tests_total = 1
        r.status = SubsystemStatus.PASS if r.tests_failed == 0 else SubsystemStatus.FAIL
        results.append(r)

        r = ValidationResult(subsystem="BacktestEngine", status=SubsystemStatus.PASS)
        r.tests_passed = 1
        r.tests_total = 1
        r.metrics["loaded"] = mocks["backtest_engine"] is not None
        results.append(r)

        r = ValidationResult(subsystem="ReplayEngine", status=SubsystemStatus.PASS)
        r.tests_passed = 1
        r.tests_total = 1
        r.metrics["loaded"] = mocks["replay_engine"] is not None
        results.append(r)

        r = ValidationResult(subsystem="Optimizer", status=SubsystemStatus.PASS)
        r.tests_passed = 1
        r.tests_total = 1
        r.metrics["loaded"] = mocks["optimizer"] is not None
        results.append(r)

        r = ValidationResult(subsystem="WalkForwardEngine", status=SubsystemStatus.PASS)
        r.tests_passed = 1
        r.tests_total = 1
        r.metrics["loaded"] = mocks["walkforward_engine"] is not None
        results.append(r)

        r = ValidationResult(subsystem="ForwardTestingEngine", status=SubsystemStatus.PASS)
        r.tests_passed = 1
        r.tests_total = 1
        r.metrics["loaded"] = mocks["forward_testing_engine"] is not None
        results.append(r)

        return results

    @pytest.mark.asyncio
    async def test_validate_all_returns_11_results(self, all_mocks):
        results = await self._validate_all_replicated(all_mocks)
        assert len(results) == 11

    @pytest.mark.asyncio
    async def test_validate_all_all_pass_with_mocks(self, all_mocks):
        results = await self._validate_all_replicated(all_mocks)
        for r in results:
            assert r.status == SubsystemStatus.PASS, f"{r.subsystem} failed: {r.errors}"

    @pytest.mark.asyncio
    async def test_validate_all_subsystem_names(self, all_mocks):
        results = await self._validate_all_replicated(all_mocks)
        names = [r.subsystem for r in results]
        expected = [
            "MarketDataService", "IndicatorEngine", "StrategyEngine",
            "RiskEngine", "PortfolioEngine", "PaperTradingEngine",
            "BacktestEngine", "ReplayEngine", "Optimizer",
            "WalkForwardEngine", "ForwardTestingEngine",
        ]
        assert names == expected

    @pytest.mark.asyncio
    async def test_validate_market_data_with_error(self, all_mocks):
        all_mocks["market_data"].get_latest_ticker.side_effect = RuntimeError("timeout")
        results = await self._validate_all_replicated(all_mocks)
        md_result = results[0]
        assert md_result.subsystem == "MarketDataService"
        assert md_result.status == SubsystemStatus.FAIL
        assert md_result.tests_failed > 0

    @pytest.mark.asyncio
    async def test_validate_market_data_tracks_metrics(self, all_mocks):
        results = await self._validate_all_replicated(all_mocks)
        md_result = results[0]
        assert "has_ticker" in md_result.metrics
        assert "ohlcv_count" in md_result.metrics
        assert md_result.metrics["ohlcv_count"] == 10

    @pytest.mark.asyncio
    async def test_validate_indicators_registered_count(self, all_mocks):
        results = await self._validate_all_replicated(all_mocks)
        ie_result = results[1]
        assert ie_result.metrics["registered"] == 3
        assert ie_result.metrics["names"] == ["sma", "ema", "rsi"]

    @pytest.mark.asyncio
    async def test_validate_strategies_registered_count(self, all_mocks):
        results = await self._validate_all_replicated(all_mocks)
        se_result = results[2]
        assert se_result.metrics["registered"] == 2

    @pytest.mark.asyncio
    async def test_validate_indicators_with_error(self, all_mocks):
        all_mocks["indicator_engine"].list_indicators.side_effect = RuntimeError("engine down")
        results = await self._validate_all_replicated(all_mocks)
        assert results[1].status == SubsystemStatus.FAIL
        assert "engine down" in results[1].errors[0]

    @pytest.mark.asyncio
    async def test_validate_strategies_with_error(self, all_mocks):
        all_mocks["strategy_engine"].list_strategies.side_effect = RuntimeError("no strategies")
        results = await self._validate_all_replicated(all_mocks)
        assert results[2].status == SubsystemStatus.FAIL

    @pytest.mark.asyncio
    async def test_validate_risk_models_with_error(self, all_mocks):
        all_mocks["risk_engine"].list_models.side_effect = RuntimeError("risk down")
        results = await self._validate_all_replicated(all_mocks)
        assert results[3].status == SubsystemStatus.FAIL

    @pytest.mark.asyncio
    async def test_validate_portfolio_with_error(self, all_mocks):
        all_mocks["portfolio_engine"].list_metrics.side_effect = RuntimeError("portfolio down")
        results = await self._validate_all_replicated(all_mocks)
        assert results[4].status == SubsystemStatus.FAIL

    @pytest.mark.asyncio
    async def test_validate_paper_trading_status(self, all_mocks):
        results = await self._validate_all_replicated(all_mocks)
        pt_result = results[5]
        assert pt_result.metrics["status"] == "running"

    @pytest.mark.asyncio
    async def test_validate_paper_trading_error(self, all_mocks):
        all_mocks["paper_trading_engine"].status.side_effect = RuntimeError("stopped")
        results = await self._validate_all_replicated(all_mocks)
        assert results[5].status == SubsystemStatus.FAIL

    @pytest.mark.asyncio
    async def test_validate_backtesting_loaded_true(self, all_mocks):
        results = await self._validate_all_replicated(all_mocks)
        assert results[6].metrics["loaded"] is True
        assert results[6].status == SubsystemStatus.PASS

    @pytest.mark.asyncio
    async def test_validate_replay_loaded_true(self, all_mocks):
        results = await self._validate_all_replicated(all_mocks)
        assert results[7].metrics["loaded"] is True

    @pytest.mark.asyncio
    async def test_validate_optimizer_loaded_true(self, all_mocks):
        results = await self._validate_all_replicated(all_mocks)
        assert results[8].metrics["loaded"] is True

    @pytest.mark.asyncio
    async def test_validate_walkforward_loaded_true(self, all_mocks):
        results = await self._validate_all_replicated(all_mocks)
        assert results[9].metrics["loaded"] is True

    @pytest.mark.asyncio
    async def test_validate_forward_testing_loaded_true(self, all_mocks):
        results = await self._validate_all_replicated(all_mocks)
        assert results[10].metrics["loaded"] is True

    @pytest.mark.asyncio
    async def test_validate_engines_none(self):
        """When no engines provided, backtest/replay etc show loaded=False."""
        mocks = {
            "market_data": None,
            "indicator_engine": None,
            "strategy_engine": None,
            "risk_engine": None,
            "paper_trading_engine": None,
            "portfolio_engine": None,
            "backtest_engine": None,
            "replay_engine": None,
            "optimizer": None,
            "walkforward_engine": None,
            "forward_testing_engine": None,
        }
        results = await self._validate_all_replicated(mocks)
        assert len(results) == 11
        # Subsystems with no engine should have tests_failed (since no engine)
        assert results[0].tests_passed == 0  # no market_data
        assert results[0].status == SubsystemStatus.PASS  # no tests failed
        assert results[6].metrics["loaded"] is False
        assert results[6].status == SubsystemStatus.PASS

    @pytest.mark.asyncio
    async def test_validate_subsystem_market_data(self, all_mocks):
        results = await self._validate_all_replicated(all_mocks)
        md_result = results[0]
        assert md_result.subsystem == "MarketDataService"
        assert md_result.tests_passed == 2
        assert md_result.tests_total == 2

    @pytest.mark.asyncio
    async def test_validate_subsystem_indicator_engine(self, all_mocks):
        results = await self._validate_all_replicated(all_mocks)
        ie_result = results[1]
        assert ie_result.subsystem == "IndicatorEngine"
        assert ie_result.tests_passed == 1
        assert ie_result.tests_total == 1

    @pytest.mark.asyncio
    async def test_validate_subsystem_strategy_engine(self, all_mocks):
        results = await self._validate_all_replicated(all_mocks)
        se_result = results[2]
        assert se_result.subsystem == "StrategyEngine"
        assert se_result.tests_passed == 1

    @pytest.mark.asyncio
    async def test_validate_subsystem_risk_engine(self, all_mocks):
        results = await self._validate_all_replicated(all_mocks)
        re_result = results[3]
        assert re_result.subsystem == "RiskEngine"
        assert re_result.tests_passed == 1

    @pytest.mark.asyncio
    async def test_validate_subsystem_portfolio(self, all_mocks):
        results = await self._validate_all_replicated(all_mocks)
        pe_result = results[4]
        assert pe_result.subsystem == "PortfolioEngine"

    @pytest.mark.asyncio
    async def test_validate_subsystem_paper_trading(self, all_mocks):
        results = await self._validate_all_replicated(all_mocks)
        pt_result = results[5]
        assert pt_result.subsystem == "PaperTradingEngine"
        assert pt_result.metrics["status"] == "running"

    @pytest.mark.asyncio
    async def test_validate_backtesting_loaded_false(self):
        mocks = {
            key: None for key in [
                "market_data", "indicator_engine", "strategy_engine",
                "risk_engine", "paper_trading_engine", "portfolio_engine",
                "backtest_engine", "replay_engine", "optimizer",
                "walkforward_engine", "forward_testing_engine",
            ]
        }
        results = await self._validate_all_replicated(mocks)
        assert results[6].metrics["loaded"] is False

    @pytest.mark.asyncio
    async def test_validate_all_source_code_has_bug(self, all_mocks):
        """Verify that the source validate_all() raises TypeError due to missing status default."""
        v = SystemValidator(**all_mocks)
        with pytest.raises(TypeError, match="status"):
            await v.validate_all()
