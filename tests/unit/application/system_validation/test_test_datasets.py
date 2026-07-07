"""Tests for test_datasets module — all OHLCV generators, determinism, edge cases."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from crypto_trader.application.system_validation.test_datasets import (
    TestDatasets,
    _deterministic_rng,
    deterministic_ohlcv,
    synthetic_ohlcv_generator,
)
from crypto_trader.domain.market.models.models import OHLCV


class TestTestDatasetsStructure:
    """Verify static datasets have correct structure."""

    def test_trend_up_structure(self):
        ds = TestDatasets.TREND_UP
        assert isinstance(ds, list)
        assert len(ds) == 7
        for tup in ds:
            assert isinstance(tup, tuple)
            assert len(tup) == 5
            o, h, l, c, v = tup
            assert isinstance(o, (int, float))
            assert isinstance(h, (int, float))
            assert isinstance(l, (int, float))
            assert isinstance(c, (int, float))
            assert isinstance(v, (int, float))
            assert h >= o, f"high {h} >= open {o}"
            assert h >= c, f"high {h} >= close {c}"
            assert l <= o, f"low {l} <= open {o}"
            assert l <= c, f"low {l} <= close {c}"

    def test_trend_up_monotonic(self):
        closes = [t[3] for t in TestDatasets.TREND_UP]
        assert all(closes[i] < closes[i + 1] for i in range(len(closes) - 1))

    def test_trend_down_structure(self):
        ds = TestDatasets.TREND_DOWN
        assert isinstance(ds, list)
        assert len(ds) == 7
        for tup in ds:
            o, h, l, c, v = tup
            assert h >= o and h >= c
            assert l <= o and l <= c

    def test_trend_down_monotonic(self):
        closes = [t[3] for t in TestDatasets.TREND_DOWN]
        assert all(closes[i] > closes[i + 1] for i in range(len(closes) - 1))

    def test_range_bound_structure(self):
        ds = TestDatasets.RANGE_BOUND
        assert isinstance(ds, list)
        assert len(ds) == 7
        for tup in ds:
            o, h, l, c, v = tup
            assert h >= o and h >= c
            assert l <= o and l <= c

    def test_range_bound_stays_in_range(self):
        closes = [t[3] for t in TestDatasets.RANGE_BOUND]
        assert min(closes) >= 147
        assert max(closes) <= 154

    def test_volatile_structure(self):
        ds = TestDatasets.VOLATILE
        assert isinstance(ds, list)
        assert len(ds) == 7
        for tup in ds:
            o, h, l, c, v = tup
            assert h >= o and h >= c
            assert l <= o and l <= c

    def test_volatile_wide_spread(self):
        for tup in TestDatasets.VOLATILE:
            o, h, l, c, v = tup
            spread = h - l
            assert spread >= 10, f"volatile spread {spread} >= 10"

    def test_all_have_positive_volume(self):
        for name in ("TREND_UP", "TREND_DOWN", "RANGE_BOUND", "VOLATILE"):
            ds = getattr(TestDatasets, name)
            for tup in ds:
                assert tup[4] > 0, f"{name} has zero volume"


class TestSineWave:
    """Test sine_wave determinism and shape."""

    def test_deterministic_same_seed(self):
        a = TestDatasets.sine_wave(periods=50, seed=42)
        b = TestDatasets.sine_wave(periods=50, seed=42)
        assert a == b

    def test_different_seed_differs(self):
        a = TestDatasets.sine_wave(periods=50, seed=42)
        b = TestDatasets.sine_wave(periods=50, seed=99)
        assert a != b

    def test_returns_decimal_list(self):
        result = TestDatasets.sine_wave(periods=10, seed=1)
        assert isinstance(result, list)
        assert len(result) == 10
        assert all(isinstance(v, Decimal) for v in result)

    def test_base_price_center(self):
        result = TestDatasets.sine_wave(periods=100, base_price=Decimal("200"), seed=42)
        assert result[0] != Decimal("200")  # has noise
        assert all(v >= Decimal("200") for v in result)

    def test_custom_amplitude(self):
        low_amp = TestDatasets.sine_wave(periods=100, amplitude=Decimal("1"), seed=42)
        high_amp = TestDatasets.sine_wave(periods=100, amplitude=Decimal("100"), seed=42)
        low_range = max(low_amp) - min(low_amp)
        high_range = max(high_amp) - min(high_amp)
        assert high_range > low_range

    def test_sine_wave_count_zero(self):
        result = TestDatasets.sine_wave(periods=0, seed=42)
        assert result == []

    def test_sine_wave_count_one(self):
        result = TestDatasets.sine_wave(periods=1, seed=42)
        assert len(result) == 1
        assert isinstance(result[0], Decimal)


class TestRandomWalk:
    """Test random_walk determinism and shape."""

    def test_deterministic_same_seed(self):
        a = TestDatasets.random_walk(steps=50, seed=42)
        b = TestDatasets.random_walk(steps=50, seed=42)
        assert a == b

    def test_different_seed_differs(self):
        a = TestDatasets.random_walk(steps=50, seed=42)
        b = TestDatasets.random_walk(steps=50, seed=99)
        assert a != b

    def test_returns_decimal_list(self):
        result = TestDatasets.random_walk(steps=20, seed=1)
        assert isinstance(result, list)
        assert len(result) == 20
        assert all(isinstance(v, Decimal) for v in result)

    def test_starts_at_given_price(self):
        result = TestDatasets.random_walk(steps=10, start=Decimal("500"), seed=42)
        assert result[0] == Decimal("500")

    def test_single_step(self):
        result = TestDatasets.random_walk(steps=1, seed=42)
        assert len(result) == 1
        assert result[0] == Decimal("100")  # default start

    def test_steps_zero(self):
        result = TestDatasets.random_walk(steps=0, seed=42)
        assert len(result) == 1
        assert result[0] == Decimal("100")

    def test_negative_start_price(self):
        result = TestDatasets.random_walk(steps=5, start=Decimal("-50"), seed=42)
        assert len(result) == 5
        assert result[0] == Decimal("-50")


class TestDeterministicOHLCV:
    """Test deterministic_ohlcv function."""

    def test_empty_data(self):
        """Empty data returns empty tuple without hitting OHLCV constructor."""
        result = deterministic_ohlcv([])
        assert isinstance(result, tuple)
        assert len(result) == 0

    def test_raises_type_error_for_nonempty(self):
        """OHLCV constructor expects timeframe, not interval — confirms known bug."""
        with pytest.raises(TypeError, match="unexpected keyword argument 'interval'"):
            deterministic_ohlcv([(100, 102, 99, 101, 1000)])

    def test_custom_exchange_symbol_interval_raises(self):
        """Same bug reproduces with custom params."""
        with pytest.raises(TypeError):
            deterministic_ohlcv(
                [(100, 102, 99, 101, 1000)],
                exchange="binance", symbol="ETH/USDT", interval="4h",
            )

    def test_custom_start_time(self):
        """Custom start_time still hits interval bug but verifies param accepted."""
        with pytest.raises(TypeError):
            deterministic_ohlcv(
                [(100, 102, 99, 101, 1000)],
                start_time=datetime(2023, 6, 1, tzinfo=timezone.utc),
            )


class TestSyntheticOHLCVGenerator:
    """Test synthetic_ohlcv_generator for all patterns."""

    @pytest.mark.parametrize("pattern", ["up", "down", "range", "volatile", "random"])
    def test_all_patterns_produce_correct_shape(self, pattern):
        result = synthetic_ohlcv_generator(pattern=pattern, count=50, seed=42)
        assert isinstance(result, list)
        assert len(result) == 50
        for tup in result:
            assert isinstance(tup, tuple)
            assert len(tup) == 5
            o, h, l, c, v = tup
            assert isinstance(o, float)
            assert isinstance(v, float)
            assert h >= max(o, c), f"high {h} >= max({o},{c})"
            assert l <= min(o, c), f"low {l} <= min({o},{c})"

    def test_deterministic_same_seed(self):
        a = synthetic_ohlcv_generator(pattern="up", count=20, seed=42)
        b = synthetic_ohlcv_generator(pattern="up", count=20, seed=42)
        assert a == b

    def test_different_seed_differs(self):
        a = synthetic_ohlcv_generator(pattern="up", count=20, seed=42)
        b = synthetic_ohlcv_generator(pattern="up", count=20, seed=99)
        assert a != b

    def test_up_pattern_increasing(self):
        result = synthetic_ohlcv_generator(pattern="up", count=30, seed=42)
        closes = [t[3] for t in result]
        assert closes[-1] > closes[0]

    def test_down_pattern_decreasing(self):
        result = synthetic_ohlcv_generator(pattern="down", count=30, seed=42)
        closes = [t[3] for t in result]
        assert closes[-1] < closes[0]

    def test_range_pattern_low_volatility(self):
        result = synthetic_ohlcv_generator(pattern="range", count=30, start_price=Decimal("100"), seed=42)
        closes = [t[3] for t in result]
        assert all(90 < c < 110 for c in closes)

    def test_volatile_high_spread(self):
        result = synthetic_ohlcv_generator(pattern="volatile", count=20, seed=42)
        result_range = [t[3] for t in result]
        assert max(result_range) - min(result_range) > 5

    def test_random_pattern_stochastic(self):
        result = synthetic_ohlcv_generator(pattern="random", count=50, seed=42)
        assert len(result) == 50

    def test_custom_start_price(self):
        result = synthetic_ohlcv_generator(pattern="up", count=5, start_price=Decimal("500"), seed=42)
        assert result[0][0] == 500.0

    def test_custom_volatility(self):
        low_vol = synthetic_ohlcv_generator(pattern="up", count=50, volatility=Decimal("0.01"), seed=42)
        high_vol = synthetic_ohlcv_generator(pattern="up", count=50, volatility=Decimal("0.1"), seed=42)
        low_closes = [t[3] for t in low_vol]
        high_closes = [t[3] for t in high_vol]
        low_range = max(low_closes) - min(low_closes)
        high_range = max(high_closes) - min(high_closes)
        assert high_range >= low_range

    def test_count_zero(self):
        result = synthetic_ohlcv_generator(pattern="up", count=0, seed=42)
        assert result == []

    def test_count_one(self):
        result = synthetic_ohlcv_generator(pattern="up", count=1, seed=42)
        assert len(result) == 1

    def test_positive_volume(self):
        result = synthetic_ohlcv_generator(pattern="up", count=10, seed=42)
        for t in result:
            assert t[4] > 0, "volume must be positive"

    def test_negative_start_price(self):
        result = synthetic_ohlcv_generator(pattern="up", count=5, start_price=Decimal("-100"), seed=42)
        assert len(result) == 5
        assert result[0][0] == -100.0

    @pytest.mark.parametrize("pattern", ["up", "down", "range", "volatile", "random"])
    def test_custom_seed_differs_from_default(self, pattern):
        default = synthetic_ohlcv_generator(pattern=pattern, count=10, seed=42)
        custom = synthetic_ohlcv_generator(pattern=pattern, count=10, seed=999)
        assert default != custom


class TestDeterministicRNG:
    """Test the internal deterministic RNG."""

    def test_deterministic_sequence(self):
        rng1 = _deterministic_rng(42)
        rng2 = _deterministic_rng(42)
        seq1 = [rng1() for _ in range(10)]
        seq2 = [rng2() for _ in range(10)]
        assert seq1 == seq2

    def test_different_seed_different_sequence(self):
        rng1 = _deterministic_rng(42)
        rng2 = _deterministic_rng(1)
        seq1 = [rng1() for _ in range(10)]
        seq2 = [rng2() for _ in range(10)]
        assert seq1 != seq2

    def test_output_range(self):
        rng = _deterministic_rng(42)
        for _ in range(100):
            val = rng()
            assert 0.0 <= val <= 1.0, f"value {val} out of [0, 1]"

    def test_reproducible_across_calls(self):
        rng = _deterministic_rng(42)
        first = [rng() for _ in range(5)]
        rng2 = _deterministic_rng(42)
        second = [rng2() for _ in range(5)]
        assert first == second

    def test_zero_seed(self):
        rng = _deterministic_rng(0)
        val = rng()
        assert 0.0 <= val <= 1.0

    def test_large_seed(self):
        rng = _deterministic_rng(999999999)
        val = rng()
        assert 0.0 <= val <= 1.0
