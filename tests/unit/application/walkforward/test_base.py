"""Tests for walk-forward DTOs — WalkForwardWindow, WalkForwardResult, WalkForwardReport."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from crypto_trader.application.walkforward.base import (
    WalkForwardResult,
    WalkForwardReport,
    WalkForwardWindow,
)


class TestWalkForwardWindow:
    """Frozen dataclass with defaults."""

    def test_frozen(self) -> None:
        now = datetime.now(timezone.utc)
        w = WalkForwardWindow(
            train_start=now, train_end=now, test_start=now, test_end=now,
            window_index=0,
        )
        assert w.window_index == 0
        assert w.train_bars == 0
        assert w.test_bars == 0
        with pytest.raises(AttributeError):
            w.window_index = 1  # type: ignore[misc]

    def test_fields(self) -> None:
        t1 = datetime(2024, 1, 1, tzinfo=timezone.utc)
        t2 = datetime(2024, 4, 1, tzinfo=timezone.utc)
        t3 = datetime(2024, 4, 1, tzinfo=timezone.utc)
        t4 = datetime(2024, 5, 1, tzinfo=timezone.utc)
        w = WalkForwardWindow(
            train_start=t1, train_end=t2, test_start=t3, test_end=t4,
            window_index=1, train_bars=500, test_bars=150,
        )
        assert w.train_start == t1
        assert w.train_end == t2
        assert w.test_start == t3
        assert w.test_end == t4
        assert w.train_bars == 500
        assert w.test_bars == 150


class TestWalkForwardResult:
    """Frozen dataclass with factory defaults."""

    def test_frozen(self) -> None:
        window = MagicMock(spec=WalkForwardWindow)
        r = WalkForwardResult(window=window, train_result=None, test_result=None)
        assert r.optimal_params == {}
        assert r.train_performance == {}
        assert r.test_performance == {}
        assert r.parameter_stability == {}
        with pytest.raises(AttributeError):
            r.optimal_params = {"p": 10}  # type: ignore[misc]

    def test_fields(self) -> None:
        window = MagicMock(spec=WalkForwardWindow)
        r = WalkForwardResult(
            window=window,
            train_result=MagicMock(),
            test_result=MagicMock(),
            optimal_params={"period": 10},
            train_performance={"sharpe_ratio": "1.5"},
            test_performance={"sharpe_ratio": "1.2"},
            parameter_stability={"period": "0.0"},
        )
        assert r.optimal_params == {"period": 10}
        assert r.train_performance == {"sharpe_ratio": "1.5"}
        assert r.test_performance["sharpe_ratio"] == "1.2"


class TestWalkForwardReport:
    """Frozen dataclass with aggregated stats."""

    def test_frozen(self) -> None:
        report = WalkForwardReport(
            strategy_name="test",
            windows=(),
            train_windows=(),
            test_windows=(),
        )
        assert report.strategy_name == "test"
        assert report.avg_train_metric == Decimal("0")
        assert report.overfitting_score == Decimal("0")
        assert report.parameter_stability == {}
        assert isinstance(report.created_at, datetime)
        with pytest.raises(AttributeError):
            report.strategy_name = "x"  # type: ignore[misc]

    def test_fields(self) -> None:
        w = MagicMock(spec=WalkForwardWindow)
        r = MagicMock(spec=WalkForwardResult)
        report = WalkForwardReport(
            strategy_name="ma_cross",
            windows=(r,),
            train_windows=(w,),
            test_windows=(w,),
            avg_train_metric=Decimal("1.5"),
            avg_test_metric=Decimal("1.2"),
            overfitting_score=Decimal("15.0"),
            parameter_stability={"period": Decimal("2.5")},
            total_duration_seconds=3.14,
        )
        assert report.avg_train_metric == Decimal("1.5")
        assert report.avg_test_metric == Decimal("1.2")
        assert report.overfitting_score == Decimal("15.0")
        assert report.parameter_stability["period"] == Decimal("2.5")
        assert report.total_duration_seconds == 3.14

    def test_empty_windows(self) -> None:
        report = WalkForwardReport(
            strategy_name="empty",
            windows=(),
            train_windows=(),
            test_windows=(),
        )
        assert len(report.windows) == 0
        assert len(report.train_windows) == 0
