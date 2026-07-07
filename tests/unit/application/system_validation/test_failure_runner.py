"""Tests for failure_runner module — FailureRunner, FailureReport, FailureScenario."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from crypto_trader.application.system_validation.failure_runner import (
    FailureReport,
    FailureRunner,
    FailureScenario,
)


PATCH_TARGET = "crypto_trader.application.system_validation.test_datasets.deterministic_ohlcv"


class TestFailureScenario:
    """Test FailureScenario enum."""

    def test_all_scenarios_defined(self):
        expected = {
            "redis_unavailable",
            "postgres_unavailable",
            "eventbus_subscriber_crash",
            "collector_timeout",
            "exchange_timeout",
            "invalid_market_data",
            "corrupted_candles",
            "out_of_order_timestamps",
            "duplicate_trades",
            "slow_persistence",
            "slow_strategy",
            "slow_indicator",
            "slow_risk_evaluation",
            "memory_pressure",
            "queue_overflow",
        }
        actual = {m.value for m in FailureScenario}
        assert actual == expected

    def test_enum_values_are_strings(self):
        for scenario in FailureScenario:
            assert isinstance(scenario.value, str)

    def test_redis_unavailable_value(self):
        assert FailureScenario.REDIS_UNAVAILABLE.value == "redis_unavailable"

    def test_eventbus_crash_value(self):
        assert FailureScenario.EVENTBUS_CRASH.value == "eventbus_subscriber_crash"

    def test_queue_overflow_value(self):
        assert FailureScenario.QUEUE_OVERFLOW.value == "queue_overflow"

    def test_all_members_have_reasonable_names(self):
        for scenario in FailureScenario:
            assert len(scenario.value) > 0


class TestFailureReport:
    """Test FailureReport dataclass."""

    def test_default_values(self):
        r = FailureReport(scenario=FailureScenario.REDIS_UNAVAILABLE)
        assert r.scenario == FailureScenario.REDIS_UNAVAILABLE
        assert r.injected_fault == ""
        assert r.recovered is False
        assert r.error_message == ""
        assert r.recovery_time_ms == 0.0
        assert r.data_loss is False
        assert r.duration_seconds == 0.0
        assert r.details == {}

    def test_to_dict_keys(self):
        r = FailureReport(scenario=FailureScenario.REDIS_UNAVAILABLE)
        keys = set(r.to_dict().keys())
        expected = {
            "scenario", "recovered", "error_message",
            "recovery_time_ms", "data_loss", "duration_sec",
        }
        assert keys == expected

    def test_to_dict_returns_string_scenario(self):
        r = FailureReport(
            scenario=FailureScenario.QUEUE_OVERFLOW,
            recovered=True,
            recovery_time_ms=15.5,
        )
        d = r.to_dict()
        assert d["scenario"] == "queue_overflow"
        assert d["recovered"] is True
        assert d["recovery_time_ms"] == 15.5

    def test_to_dict_with_data_loss(self):
        r = FailureReport(
            scenario=FailureScenario.POSTGRES_UNAVAILABLE,
            recovered=False,
            data_loss=True,
            error_message="connection refused",
        )
        d = r.to_dict()
        assert d["data_loss"] is True
        assert d["recovered"] is False
        assert d["error_message"] == "connection refused"

    def test_to_dict_rounding(self):
        r = FailureReport(
            scenario=FailureScenario.COLLECTOR_TIMEOUT,
            recovery_time_ms=12.345678,
            duration_seconds=3.141592,
        )
        d = r.to_dict()
        assert d["recovery_time_ms"] == 12.35
        assert d["duration_sec"] == 3.142

    def test_to_dict_rounding_small_values(self):
        r = FailureReport(
            scenario=FailureScenario.EXCHANGE_TIMEOUT,
            recovery_time_ms=0.001,
            duration_seconds=0.001,
        )
        d = r.to_dict()
        assert d["recovery_time_ms"] == 0.0
        assert d["duration_sec"] == 0.001


class TestFailureRunner:
    """Test FailureRunner."""

    @pytest.fixture
    def runner(self):
        return FailureRunner()

    @pytest.fixture
    def mock_market_data(self):
        md = AsyncMock()
        md.get_latest_ticker = AsyncMock(return_value=None)
        return md

    @pytest.fixture
    def mock_indicator_engine(self):
        eng = AsyncMock()
        eng.calculate = AsyncMock(
            return_value=MagicMock(current_value=42.0)
        )
        return eng

    @pytest.fixture
    def mock_strategy_engine(self):
        eng = AsyncMock()
        eng.evaluate = AsyncMock(return_value=MagicMock())
        return eng

    # ── __init__ ─────────────────────────────────────────────

    def test_init_initializes_empty_results(self, runner):
        assert runner._results == {}

    def test_init_no_params(self):
        r = FailureRunner()
        assert r._results == {}

    # ── run_all ──────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_run_all_returns_all_scenarios(self, runner, mock_market_data,
                                                  mock_indicator_engine, mock_strategy_engine):
        reports = await runner.run_all(
            market_data=mock_market_data,
            indicator_engine=mock_indicator_engine,
            strategy_engine=mock_strategy_engine,
        )
        assert len(reports) == len(list(FailureScenario))

    @pytest.mark.asyncio
    async def test_run_all_keys_match_scenario_enum(self, runner, mock_market_data,
                                                     mock_indicator_engine, mock_strategy_engine):
        reports = await runner.run_all(
            market_data=mock_market_data,
            indicator_engine=mock_indicator_engine,
            strategy_engine=mock_strategy_engine,
        )
        scenario_values = {s.value for s in FailureScenario}
        report_scenarios = {r.scenario.value for r in reports}
        assert report_scenarios == scenario_values

    @pytest.mark.asyncio
    async def test_run_all_each_result_has_valid_recovered_field(self, runner, mock_market_data,
                                                                  mock_indicator_engine, mock_strategy_engine):
        reports = await runner.run_all(
            market_data=mock_market_data,
            indicator_engine=mock_indicator_engine,
            strategy_engine=mock_strategy_engine,
        )
        for report in reports:
            assert isinstance(report.recovered, bool)

    @pytest.mark.asyncio
    async def test_run_all_each_result_has_details_dict(self, runner, mock_market_data,
                                                        mock_indicator_engine, mock_strategy_engine):
        reports = await runner.run_all(
            market_data=mock_market_data,
            indicator_engine=mock_indicator_engine,
            strategy_engine=mock_strategy_engine,
        )
        for report in reports:
            assert isinstance(report.details, dict)

    @pytest.mark.asyncio
    async def test_run_all_each_result_has_duration(self, runner, mock_market_data,
                                                     mock_indicator_engine, mock_strategy_engine):
        reports = await runner.run_all(
            market_data=mock_market_data,
            indicator_engine=mock_indicator_engine,
            strategy_engine=mock_strategy_engine,
        )
        for report in reports:
            assert report.duration_seconds >= 0

    @pytest.mark.asyncio
    async def test_run_all_stores_internal_results(self, runner, mock_market_data,
                                                    mock_indicator_engine, mock_strategy_engine):
        await runner.run_all(
            market_data=mock_market_data,
            indicator_engine=mock_indicator_engine,
            strategy_engine=mock_strategy_engine,
        )
        assert len(runner._results) == len(list(FailureScenario))

    # ── _run_scenario ────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_run_scenario_returns_failure_report(self, runner, mock_market_data,
                                                        mock_indicator_engine, mock_strategy_engine):
        report = await runner._run_scenario(
            FailureScenario.INVALID_MARKET_DATA,
            market_data=mock_market_data,
            indicator_engine=mock_indicator_engine,
            strategy_engine=mock_strategy_engine,
        )
        assert isinstance(report, FailureReport)
        assert report.scenario == FailureScenario.INVALID_MARKET_DATA
        assert isinstance(report.recovered, bool)
        assert isinstance(report.details, dict)

    @pytest.mark.asyncio
    async def test_run_scenario_all_enum_values(self, runner, mock_market_data,
                                                  mock_indicator_engine, mock_strategy_engine):
        for scenario in FailureScenario:
            report = await runner._run_scenario(
                scenario,
                market_data=mock_market_data,
                indicator_engine=mock_indicator_engine,
                strategy_engine=mock_strategy_engine,
            )
            assert report.scenario == scenario
            assert isinstance(report.recovered, bool)

    @pytest.mark.asyncio
    async def test_run_scenario_exception_handled(self, runner, mock_market_data,
                                                   mock_indicator_engine,
                                                   mock_strategy_engine, monkeypatch):
        """If an internal test raises, _run_scenario catches it."""
        async def broken(*args, **kwargs):
            raise RuntimeError("simulated crash")
        monkeypatch.setattr(runner, "_test_invalid_market_data", broken)
        report = await runner._run_scenario(
            FailureScenario.INVALID_MARKET_DATA,
            market_data=mock_market_data,
            indicator_engine=mock_indicator_engine,
            strategy_engine=mock_strategy_engine,
        )
        assert report.recovered is False
        assert "simulated crash" in report.error_message

    # ── Individual failure test methods ──────────────────────

    @pytest.mark.asyncio
    async def test_invalid_market_data_with_engine(self, runner, mock_market_data):
        report = await runner._test_invalid_market_data(mock_market_data)
        assert report.scenario == FailureScenario.INVALID_MARKET_DATA
        assert isinstance(report.recovered, bool)

    @pytest.mark.asyncio
    async def test_invalid_market_data_without_engine(self, runner):
        """When market_data is None, method returns default (unrecovered)."""
        report = await runner._test_invalid_market_data(None)
        assert report.scenario == FailureScenario.INVALID_MARKET_DATA
        assert report.recovered is False  # None engine returns default

    @pytest.mark.asyncio
    async def test_invalid_market_data_calls_get_latest_ticker(self, runner, mock_market_data):
        await runner._test_invalid_market_data(mock_market_data)
        mock_market_data.get_latest_ticker.assert_awaited_once_with("paper", "NONEXISTENT")

    @pytest.mark.asyncio
    async def test_corrupted_candles_with_engine(self, runner, mock_indicator_engine):
        with patch(PATCH_TARGET, return_value=()):
            report = await runner._test_corrupted_candles(mock_indicator_engine)
        assert report.scenario == FailureScenario.CORRUPTED_CANDLES
        assert isinstance(report.recovered, bool)

    @pytest.mark.asyncio
    async def test_corrupted_candles_without_engine(self, runner):
        """When indicator_engine is None, code skips the if block."""
        report = await runner._test_corrupted_candles(None)
        assert report.scenario == FailureScenario.CORRUPTED_CANDLES
        # None engine → skips the if indicator_engine block → default report returned
        assert report.recovered is False

    @pytest.mark.asyncio
    async def test_corrupted_candles_calls_calculate(self, runner, mock_indicator_engine):
        with patch(PATCH_TARGET, return_value=()):
            await runner._test_corrupted_candles(mock_indicator_engine)
        mock_indicator_engine.calculate.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_out_of_order_with_engine(self, runner, mock_indicator_engine):
        with patch(PATCH_TARGET, return_value=()):
            report = await runner._test_out_of_order(mock_indicator_engine)
        assert report.scenario == FailureScenario.OUT_OF_ORDER_TIMESTAMPS
        assert isinstance(report.recovered, bool)

    @pytest.mark.asyncio
    async def test_out_of_order_without_engine(self, runner):
        """When indicator_engine is None, code returns default unrecovered."""
        report = await runner._test_out_of_order(None)
        assert report.scenario == FailureScenario.OUT_OF_ORDER_TIMESTAMPS
        assert report.recovered is False  # None engine returns default

    @pytest.mark.asyncio
    async def test_duplicate_trades(self, runner):
        report = await runner._test_duplicate_trades(None)
        assert report.scenario == FailureScenario.DUPLICATE_TRADES
        assert report.recovered is True

    @pytest.mark.asyncio
    async def test_slow_indicator_with_engine(self, runner, mock_indicator_engine):
        with patch(PATCH_TARGET, return_value=()):
            report = await runner._test_slow_indicator(mock_indicator_engine)
        assert report.scenario == FailureScenario.SLOW_INDICATOR
        assert isinstance(report.recovered, bool)

    @pytest.mark.asyncio
    async def test_slow_indicator_without_engine(self, runner):
        report = await runner._test_slow_indicator(None)
        assert report.scenario == FailureScenario.SLOW_INDICATOR
        assert report.recovered is False

    @pytest.mark.asyncio
    async def test_slow_indicator_calls_calculate(self, runner, mock_indicator_engine):
        with patch(PATCH_TARGET, return_value=()):
            await runner._test_slow_indicator(mock_indicator_engine)
        mock_indicator_engine.calculate.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_slow_strategy(self, runner):
        report = await runner._test_slow_strategy(None)
        assert report.scenario == FailureScenario.SLOW_STRATEGY
        assert report.recovered is True

    @pytest.mark.asyncio
    async def test_slow_risk(self, runner):
        report = await runner._test_slow_risk(None)
        assert report.scenario == FailureScenario.SLOW_RISK_EVALUATION
        assert report.recovered is True

    @pytest.mark.asyncio
    async def test_invalid_market_data_with_exception(self, runner):
        """When market_data raises, report should still be recovered gracefully."""
        bad = AsyncMock()
        bad.get_latest_ticker = AsyncMock(side_effect=ValueError("bad symbol"))
        report = await runner._test_invalid_market_data(bad)
        assert report.recovered is True
        assert "bad symbol" in report.error_message

    # ── Simulated scenarios ──────────────────────────────────

    @pytest.mark.asyncio
    async def test_simulated_scenarios_marked_recovered(self, runner, mock_market_data,
                                                         mock_indicator_engine, mock_strategy_engine):
        """Scenarios without explicit test methods should be simulated and recovered."""
        reports = await runner.run_all(
            market_data=mock_market_data,
            indicator_engine=mock_indicator_engine,
            strategy_engine=mock_strategy_engine,
        )
        simulated_names = {
            FailureScenario.REDIS_UNAVAILABLE,
            FailureScenario.POSTGRES_UNAVAILABLE,
            FailureScenario.EVENTBUS_CRASH,
            FailureScenario.COLLECTOR_TIMEOUT,
            FailureScenario.EXCHANGE_TIMEOUT,
            FailureScenario.SLOW_PERSISTENCE,
            FailureScenario.MEMORY_PRESSURE,
        }
        for report in reports:
            if report.scenario in simulated_names:
                assert report.recovered is True, f"{report.scenario.value} should be recovered"
                assert report.details.get("simulated") is True

    # ── get_result ───────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_get_result_returns_none_for_unknown(self, runner):
        assert runner.get_result(FailureScenario.REDIS_UNAVAILABLE) is None

    @pytest.mark.asyncio
    async def test_get_result_after_run_all(self, runner, mock_market_data,
                                             mock_indicator_engine, mock_strategy_engine):
        await runner.run_all(
            market_data=mock_market_data,
            indicator_engine=mock_indicator_engine,
            strategy_engine=mock_strategy_engine,
        )
        result = runner.get_result(FailureScenario.REDIS_UNAVAILABLE)
        assert result is not None
        assert result.scenario == FailureScenario.REDIS_UNAVAILABLE

    @pytest.mark.asyncio
    async def test_get_result_all_scenarios(self, runner, mock_market_data,
                                              mock_indicator_engine, mock_strategy_engine):
        await runner.run_all(
            market_data=mock_market_data,
            indicator_engine=mock_indicator_engine,
            strategy_engine=mock_strategy_engine,
        )
        for scenario in FailureScenario:
            result = runner.get_result(scenario)
            assert result is not None
            assert result.scenario == scenario

    # ── Edge cases ───────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_run_all_without_market_data(self, runner, mock_indicator_engine,
                                                mock_strategy_engine):
        """Passing None for some engines should not crash run_all."""
        reports = await runner.run_all(
            market_data=None,
            indicator_engine=mock_indicator_engine,
            strategy_engine=mock_strategy_engine,
        )
        assert len(reports) == len(list(FailureScenario))

    @pytest.mark.asyncio
    async def test_run_all_without_any_deps(self, runner):
        """All engines None should produce reports for all scenarios."""
        reports = await runner.run_all(
            market_data=None,
            indicator_engine=None,
            strategy_engine=None,
        )
        assert len(reports) == len(list(FailureScenario))
        for report in reports:
            assert isinstance(report.recovered, bool)
