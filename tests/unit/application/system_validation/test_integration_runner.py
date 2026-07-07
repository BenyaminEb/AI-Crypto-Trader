"""Tests for integration_runner module — IntegrationRunner, IntegrationReport."""
from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
import pytest_asyncio

from crypto_trader.application.system_validation.integration_runner import (
    IntegrationReport,
    IntegrationRunner,
)


class TestIntegrationReport:
    """Test IntegrationReport dataclass."""

    def test_default_values(self):
        r = IntegrationReport()
        assert r.total_tests == 0
        assert r.passed == 0
        assert r.failed == 0
        assert r.skipped == 0
        assert r.results == []
        assert r.duration_seconds == 0.0
        assert r.timestamp is not None

    def test_to_dict_empty(self):
        r = IntegrationReport()
        d = r.to_dict()
        assert d["total_tests"] == 0
        assert d["passed"] == 0
        assert d["failed"] == 0
        assert d["success_rate"] == 0.0

    def test_to_dict_with_results(self):
        r = IntegrationReport(total_tests=10, passed=8, failed=2)
        d = r.to_dict()
        assert d["total_tests"] == 10
        assert d["passed"] == 8
        assert d["failed"] == 2
        assert d["success_rate"] == 80.0

    def test_to_dict_keys(self):
        r = IntegrationReport()
        d = r.to_dict()
        expected = {"total_tests", "passed", "failed", "skipped", "success_rate", "duration_seconds"}
        assert set(d.keys()) == expected


class TestIntegrationRunner:
    """Test IntegrationRunner functionality."""

    @pytest.fixture
    def runner(self):
        return IntegrationRunner()

    def test_initial_test_count_zero(self, runner):
        assert runner.test_count == 0

    def test_add_test_increases_count(self, runner):
        runner.add_test("test1", AsyncMock(), "description1")
        assert runner.test_count == 1

    def test_add_multiple_tests(self, runner):
        runner.add_test("t1", AsyncMock())
        runner.add_test("t2", AsyncMock())
        runner.add_test("t3", AsyncMock())
        assert runner.test_count == 3

    @pytest.mark.asyncio
    async def test_run_all_no_tests(self, runner):
        report = await runner.run_all()
        assert isinstance(report, IntegrationReport)
        assert report.total_tests == 0
        assert report.passed == 0
        assert report.failed == 0

    @pytest.mark.asyncio
    async def test_run_all_single_pass(self, runner):
        async def pass_fn():
            return "ok"
        runner.add_test("pass_test", pass_fn, "a passing test")
        report = await runner.run_all()
        assert report.total_tests == 1
        assert report.passed == 1
        assert report.failed == 0
        assert report.results[0]["status"] == "PASS"
        assert report.results[0]["name"] == "pass_test"

    @pytest.mark.asyncio
    async def test_run_all_single_fail(self, runner):
        async def fail_fn():
            raise RuntimeError("test failure")
        runner.add_test("fail_test", fail_fn, "a failing test")
        report = await runner.run_all()
        assert report.total_tests == 1
        assert report.passed == 0
        assert report.failed == 1
        assert report.results[0]["status"] == "FAIL"
        assert "test failure" in report.results[0]["detail"]

    @pytest.mark.asyncio
    async def test_run_all_mixed_results(self, runner):
        async def pass_fn():
            return "ok"

        async def fail_fn():
            raise ValueError("bad data")

        runner.add_test("pass1", pass_fn)
        runner.add_test("fail", fail_fn)
        runner.add_test("pass2", pass_fn)

        report = await runner.run_all()
        assert report.total_tests == 3
        assert report.passed == 2
        assert report.failed == 1
        assert len(report.results) == 3

    @pytest.mark.asyncio
    async def test_run_all_returns_results_in_order(self, runner):
        async def a():
            return "a"

        async def b():
            return "b"

        runner.add_test("first", a)
        runner.add_test("second", b)

        report = await runner.run_all()
        assert report.results[0]["name"] == "first"
        assert report.results[1]["name"] == "second"

    @pytest.mark.asyncio
    async def test_success_rate_calculation(self, runner):
        for i in range(8):
            async def p():
                return "ok"
            runner.add_test(f"pass_{i}", p)

        for i in range(2):
            async def f():
                raise Exception("fail")
            runner.add_test(f"fail_{i}", f)

        report = await runner.run_all()
        expected_rate = round(8 / 10 * 100, 2)
        assert report.to_dict()["success_rate"] == expected_rate

    @pytest.mark.asyncio
    async def test_detail_from_result_string(self, runner):
        async def pass_fn():
            return "integration successful"
        runner.add_test("detail_test", pass_fn)
        report = await runner.run_all()
        assert report.results[0]["detail"] == "integration successful"

    @pytest.mark.asyncio
    async def test_detail_from_exception(self, runner):
        async def fail_fn():
            raise ValueError("invalid config")
        runner.add_test("fail_test", fail_fn)
        report = await runner.run_all()
        assert "invalid config" in report.results[0]["detail"]

    @pytest.mark.asyncio
    async def test_sync_function_wrapped_fails(self, runner):
        """Sync functions are not awaitable — they fail at runtime."""
        def sync_fn():
            return "sync ok"

        runner.add_test("sync_test", sync_fn)
        report = await runner.run_all()
        assert report.passed == 0
        assert report.failed == 1
        assert "await" in report.results[0]["detail"]
