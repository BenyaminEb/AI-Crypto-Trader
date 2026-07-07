"""Tests for IndicatorHealth and IndicatorStats."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from crypto_trader.application.indicators.health import IndicatorHealth, IndicatorStats


class TestIndicatorStats:
    def test_default_values(self) -> None:
        stats = IndicatorStats(name="sma")
        assert stats.name == "sma"
        assert stats.call_count == 0
        assert stats.error_count == 0
        assert stats.total_time_ms == 0.0
        assert stats.last_error is None
        assert stats.last_called_at is None
        assert stats.last_error_at is None

    def test_avg_time_zero_calls(self) -> None:
        stats = IndicatorStats(name="sma")
        assert stats.avg_time_ms == 0.0

    def test_avg_time(self) -> None:
        stats = IndicatorStats(name="sma", call_count=3, total_time_ms=150.0)
        assert stats.avg_time_ms == 50.0

    def test_avg_time_precision(self) -> None:
        stats = IndicatorStats(name="sma", call_count=3, total_time_ms=100.0)
        assert stats.avg_time_ms == pytest.approx(33.333, rel=1e-3)

    def test_error_rate_zero_all(self) -> None:
        stats = IndicatorStats(name="sma")
        assert stats.error_rate == 0.0

    def test_error_rate_success_only(self) -> None:
        stats = IndicatorStats(name="sma", call_count=10, error_count=0)
        assert stats.error_rate == 0.0

    def test_error_rate_mixed(self) -> None:
        stats = IndicatorStats(name="sma", call_count=8, error_count=2)
        assert stats.error_rate == 0.2

    def test_error_rate_all_errors(self) -> None:
        stats = IndicatorStats(name="sma", call_count=0, error_count=5)
        assert stats.error_rate == 1.0

    def test_to_dict(self) -> None:
        stats = IndicatorStats(
            name="sma",
            call_count=10,
            error_count=1,
            total_time_ms=500.0,
            last_error="timeout",
        )
        d = stats.to_dict()
        assert d["name"] == "sma"
        assert d["call_count"] == 10
        assert d["error_count"] == 1
        assert d["avg_time_ms"] == 50.0
        assert d["error_rate"] == 0.0909  # 1/11 ≈ 0.0909
        assert d["last_error"] == "timeout"

    def test_to_dict_rounding(self) -> None:
        stats = IndicatorStats(
            name="sma",
            call_count=3,
            total_time_ms=100.0,
            error_count=0,
        )
        d = stats.to_dict()
        assert d["avg_time_ms"] == 33.333
        assert d["error_rate"] == 0.0


class TestIndicatorHealth:
    def test_empty_health(self) -> None:
        health = IndicatorHealth()
        assert health.all_stats() == []
        assert health.to_dict() == {"indicators": [], "total_indicators": 0}

    def test_get_stats_creates_on_demand(self) -> None:
        health = IndicatorHealth()
        stats = health.get_stats("sma")
        assert stats.name == "sma"
        assert stats.call_count == 0

    def test_get_stats_is_idempotent(self) -> None:
        health = IndicatorHealth()
        s1 = health.get_stats("sma")
        s2 = health.get_stats("sma")
        assert s1 is s2

    def test_record_success(self) -> None:
        health = IndicatorHealth()
        health.record_success("sma", 50.0)
        stats = health.get_stats("sma")
        assert stats.call_count == 1
        assert stats.total_time_ms == 50.0
        assert stats.last_called_at is not None
        assert isinstance(stats.last_called_at, datetime)

    def test_record_success_multiple(self) -> None:
        health = IndicatorHealth()
        health.record_success("sma", 10.0)
        health.record_success("sma", 20.0)
        health.record_success("sma", 30.0)
        stats = health.get_stats("sma")
        assert stats.call_count == 3
        assert stats.total_time_ms == 60.0
        assert stats.avg_time_ms == 20.0

    def test_record_error(self) -> None:
        health = IndicatorHealth()
        health.record_error("sma", "division by zero")
        stats = health.get_stats("sma")
        assert stats.error_count == 1
        assert stats.last_error == "division by zero"
        assert stats.last_error_at is not None
        assert isinstance(stats.last_error_at, datetime)

    def test_record_error_multiple(self) -> None:
        health = IndicatorHealth()
        health.record_error("sma", "err1")
        health.record_error("sma", "err2")
        stats = health.get_stats("sma")
        assert stats.error_count == 2
        assert stats.last_error == "err2"  # last one

    def test_record_success_and_error(self) -> None:
        health = IndicatorHealth()
        health.record_success("sma", 30.0)
        health.record_error("sma", "timeout")
        stats = health.get_stats("sma")
        assert stats.call_count == 1
        assert stats.error_count == 1
        assert stats.error_rate == 0.5

    def test_all_stats_multiple_indicators(self) -> None:
        health = IndicatorHealth()
        health.record_success("sma", 10.0)
        health.record_success("ema", 20.0)
        health.record_error("rsi", "bad value")

        all_stats = health.all_stats()
        assert len(all_stats) == 3
        names = {s.name for s in all_stats}
        assert names == {"sma", "ema", "rsi"}

    def test_to_dict(self) -> None:
        health = IndicatorHealth()
        health.record_success("sma", 50.0)
        health.record_error("sma", "timeout")
        health.record_success("ema", 30.0)

        d = health.to_dict()
        assert d["total_indicators"] == 2
        assert len(d["indicators"]) == 2

        sma_entry = next(i for i in d["indicators"] if i["name"] == "sma")
        assert sma_entry["call_count"] == 1
        assert sma_entry["error_count"] == 1

        ema_entry = next(i for i in d["indicators"] if i["name"] == "ema")
        assert ema_entry["call_count"] == 1
        assert ema_entry["error_count"] == 0

    def test_reset(self) -> None:
        health = IndicatorHealth()
        health.record_success("sma", 10.0)
        health.record_error("ema", "error")
        assert len(health.all_stats()) == 2
        health.reset()
        assert health.all_stats() == []
        assert health.to_dict()["total_indicators"] == 0

    def test_multiple_indicators_independent(self) -> None:
        """Stats for different indicators should not interfere."""
        health = IndicatorHealth()
        health.record_success("sma", 100.0)
        health.record_error("rsi", "err")
        health.record_success("sma", 50.0)

        sma_stats = health.get_stats("sma")
        rsi_stats = health.get_stats("rsi")

        assert sma_stats.call_count == 2
        assert sma_stats.total_time_ms == 150.0
        assert sma_stats.error_count == 0

        assert rsi_stats.call_count == 0
        assert rsi_stats.error_count == 1
        assert rsi_stats.last_error == "err"
