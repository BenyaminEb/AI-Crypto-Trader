"""Tests for latency_profiler module — StandaloneLatencyProfiler."""
from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio

from crypto_trader.application.system_validation.latency_profiler import (
    LatencyProfiler as StandaloneLatencyProfiler,
)


class TestStandaloneLatencyProfiler:
    """Test StandaloneLatencyProfiler profile/percentiles/summary."""

    @pytest.fixture
    def profiler(self):
        return StandaloneLatencyProfiler()

    @pytest.mark.asyncio
    async def test_profile_sync_function(self, profiler):
        def sync_fn(a, b):
            return a + b

        result = await profiler.profile("add", sync_fn, 2, 3)
        assert result == 5
        assert profiler.count("add") == 1

    @pytest.mark.asyncio
    async def test_profile_async_function(self, profiler):
        async def async_fn(x):
            await asyncio.sleep(0.001)
            return x * 2

        result = await profiler.profile("double", async_fn, 21)
        assert result == 42
        assert profiler.count("double") == 1

    @pytest.mark.asyncio
    async def test_profile_multiple_calls(self, profiler):
        def fn():
            return 1

        for _ in range(5):
            await profiler.profile("op", fn)

        assert profiler.count("op") == 5

    @pytest.mark.asyncio
    async def test_profile_different_names(self, profiler):
        def a():
            return "a"

        def b():
            return "b"

        await profiler.profile("op_a", a)
        await profiler.profile("op_b", b)
        await profiler.profile("op_a", a)

        assert profiler.count("op_a") == 2
        assert profiler.count("op_b") == 1

    def test_avg_empty(self, profiler):
        assert profiler.avg("nonexistent") == 0.0

    def test_avg_with_samples(self, profiler):
        profiler._latencies["op"] = [1.0, 2.0, 3.0]
        assert profiler.avg("op") == 2.0

    def test_p95_empty(self, profiler):
        assert profiler.p95("nonexistent") == 0.0

    def test_p95_with_samples(self, profiler):
        samples = list(range(1, 101))
        profiler._latencies["op"] = samples
        # idx = int(100 * 0.95) = 95 => sorted[95] = 96
        assert profiler.p95("op") == 96.0

    def test_p95_small_sample(self, profiler):
        profiler._latencies["op"] = [1.0, 2.0]
        # idx = int(2 * 0.95) = 1 => sorted[1] = 2.0
        assert profiler.p95("op") == 2.0

    def test_p99_empty(self, profiler):
        assert profiler.p99("nonexistent") == 0.0

    def test_p99_with_samples(self, profiler):
        samples = list(range(1, 101))
        profiler._latencies["op"] = samples
        # idx = int(100 * 0.99) = 99 => sorted[99] = 100
        assert profiler.p99("op") == 100.0

    def test_p99_small_sample(self, profiler):
        profiler._latencies["op"] = [5.0]
        # idx = int(1 * 0.99) = 0 => sorted[0] = 5.0
        assert profiler.p99("op") == 5.0

    def test_min_ms(self, profiler):
        profiler._latencies["op"] = [3.0, 1.0, 2.0]
        assert profiler.min_ms("op") == 1.0

    def test_min_ms_empty(self, profiler):
        assert profiler.min_ms("x") == 0.0

    def test_max_ms(self, profiler):
        profiler._latencies["op"] = [3.0, 1.0, 5.0]
        assert profiler.max_ms("op") == 5.0

    def test_max_ms_empty(self, profiler):
        assert profiler.max_ms("x") == 0.0

    def test_count_empty(self, profiler):
        assert profiler.count("x") == 0

    def test_count_with_samples(self, profiler):
        profiler._latencies["op"] = [1.0, 2.0, 3.0]
        assert profiler.count("op") == 3

    def test_summary_empty(self, profiler):
        s = profiler.summary()
        assert s == {}

    def test_summary_with_data(self, profiler):
        profiler._latencies["op"] = [1.0, 2.0, 3.0]
        s = profiler.summary()
        assert "op" in s
        stats = s["op"]
        assert stats["avg_ms"] == 2.0
        assert stats["p50_ms"] == 2.0
        assert stats["p95_ms"] == 3.0
        assert stats["p99_ms"] == 3.0
        assert stats["min_ms"] == 1.0
        assert stats["max_ms"] == 3.0
        assert stats["count"] == 3

    def test_summary_with_multiple_ops(self, profiler):
        profiler._latencies["fast"] = [1.0]
        profiler._latencies["slow"] = [10.0, 20.0]
        s = profiler.summary()
        assert set(s.keys()) == {"fast", "slow"}
        assert s["fast"]["count"] == 1
        assert s["slow"]["count"] == 2

    def test_to_markdown_empty(self, profiler):
        md = profiler.to_markdown()
        assert "No data recorded" in md

    def test_to_markdown_with_data(self, profiler):
        profiler._latencies["test_op"] = [1.0, 2.0, 3.0]
        md = profiler.to_markdown()
        assert "Latency Report" in md
        assert "test_op" in md
        assert "Avg (ms)" in md
        assert "P95 (ms)" in md
        assert "P99 (ms)" in md

    def test_to_markdown_format(self, profiler):
        profiler._latencies["op_a"] = [1.5, 2.5, 3.5]
        profiler._latencies["op_b"] = [10.0, 20.0]
        md = profiler.to_markdown()
        lines = md.strip().split("\n")
        assert lines[0] == "# Latency Report"
        assert lines[2].startswith("| Operation |")

    def test_reset(self, profiler):
        profiler._latencies["op"] = [1.0, 2.0]
        profiler.reset()
        assert profiler._latencies == {}
        assert profiler.count("op") == 0

    @pytest.mark.asyncio
    async def test_profile_with_kwargs(self, profiler):
        def fn(a, b=10):
            return a + b

        result = await profiler.profile("with_kwargs", fn, 5, b=15)
        assert result == 20

    @pytest.mark.asyncio
    async def test_single_profile_point(self, profiler):
        def fn():
            return 42

        await profiler.profile("single", fn)
        assert profiler.avg("single") > 0
        assert profiler.p95("single") == profiler.p99("single")
        assert profiler.min_ms("single") == profiler.max_ms("single")

    @pytest.mark.asyncio
    async def test_profile_records_latency(self, profiler):
        """Verify profile records positive latency values."""
        def fn():
            return 1

        await profiler.profile("measure", fn)
        samples = profiler._latencies["measure"]
        assert len(samples) == 1
        assert samples[0] >= 0

    @pytest.mark.asyncio
    async def test_summary_returns_rounded_values(self, profiler):
        profiler._latencies["op"] = [1.23456, 2.34567]
        s = profiler.summary()
        assert s["op"]["avg_ms"] == 1.79  # rounded to 3
