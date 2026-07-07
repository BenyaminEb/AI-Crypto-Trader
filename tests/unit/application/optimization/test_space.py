"""Tests for ParameterGenerator — grid, random, expand_grid, expand_random."""
from __future__ import annotations

from decimal import Decimal

import pytest

from crypto_trader.application.optimization.base import ParameterSpace
from crypto_trader.application.optimization.space import ParameterGenerator


class TestGenerateGrid:
    def test_int_values(self) -> None:
        space = ParameterSpace("period", "int", 5, 10, 1)
        assert ParameterGenerator.generate_grid(space) == [5, 6, 7, 8, 9, 10]

    def test_int_custom_step(self) -> None:
        space = ParameterSpace("period", "int", 2, 10, 2)
        assert ParameterGenerator.generate_grid(space) == [2, 4, 6, 8, 10]

    def test_decimal_values(self) -> None:
        space = ParameterSpace("ratio", "decimal", "0.0", "0.5", "0.1")
        vals = ParameterGenerator.generate_grid(space)
        assert vals == [Decimal("0.0"), Decimal("0.1"), Decimal("0.2"), Decimal("0.3"), Decimal("0.4"), Decimal("0.5")]

    def test_categorical(self) -> None:
        space = ParameterSpace("method", "categorical", categories=("sma", "ema"))
        assert ParameterGenerator.generate_grid(space) == ["sma", "ema"]

    def test_single_value(self) -> None:
        space = ParameterSpace("p", "int", 7, 7)
        assert ParameterGenerator.generate_grid(space) == [7]

    def test_empty_categories(self) -> None:
        space = ParameterSpace("x", "categorical", categories=())
        assert ParameterGenerator.generate_grid(space) == []

    def test_none_min_max(self) -> None:
        space = ParameterSpace("x", "int")
        assert ParameterGenerator.generate_grid(space) == []


class TestGenerateRandom:
    def test_int_values(self) -> None:
        space = ParameterSpace("period", "int", 1, 5)
        vals = ParameterGenerator.generate_random(space, 20)
        assert len(vals) == 20
        for v in vals:
            assert 1 <= v <= 5

    def test_categorical(self) -> None:
        space = ParameterSpace("method", "categorical", categories=("sma", "ema", "wma"))
        vals = ParameterGenerator.generate_random(space, 10)
        assert len(vals) == 10
        for v in vals:
            assert v in ("sma", "ema", "wma")

    def test_decimal(self) -> None:
        space = ParameterSpace("ratio", "decimal", "0.0", "1.0", "0.5")
        vals = ParameterGenerator.generate_random(space, 5)
        assert len(vals) == 5
        for v in vals:
            assert v in (Decimal("0.0"), Decimal("0.5"), Decimal("1.0"))

    def test_none_min_max_returns_empty(self) -> None:
        space = ParameterSpace("x", "int")
        assert ParameterGenerator.generate_random(space, 10) == []

    def test_empty_categories_raises(self) -> None:
        space = ParameterSpace("x", "categorical", categories=())
        with pytest.raises(IndexError):
            ParameterGenerator.generate_random(space, 5)


class TestExpandGrid:
    def test_single_param(self) -> None:
        spaces = (ParameterSpace("period", "int", 1, 2),)
        result = ParameterGenerator.expand_grid(spaces)
        assert result == [{"period": 1}, {"period": 2}]

    def test_two_params_cartesian(self) -> None:
        spaces = (
            ParameterSpace("fast", "int", 5, 10, 5),
            ParameterSpace("slow", "int", 20, 30, 10),
        )
        result = ParameterGenerator.expand_grid(spaces)
        assert len(result) == 4
        # Cartesian: fast=5,10 × slow=20,30
        assert {"fast": 5, "slow": 20} in result
        assert {"fast": 5, "slow": 30} in result
        assert {"fast": 10, "slow": 20} in result
        assert {"fast": 10, "slow": 30} in result

    def test_three_params(self) -> None:
        spaces = (
            ParameterSpace("a", "int", 1, 2),
            ParameterSpace("b", "int", 3, 4),
            ParameterSpace("c", "int", 5, 6),
        )
        result = ParameterGenerator.expand_grid(spaces)
        assert len(result) == 8

    def test_empty_spaces(self) -> None:
        assert ParameterGenerator.expand_grid(()) == [{}]

    def test_empty_categories_produces_no_combos(self) -> None:
        spaces = (ParameterSpace("x", "categorical", categories=()),)
        result = ParameterGenerator.expand_grid(spaces)
        assert result == []

    def test_mixed_types(self) -> None:
        spaces = (
            ParameterSpace("method", "categorical", categories=("sma",)),
            ParameterSpace("period", "int", 10, 20, 10),
        )
        result = ParameterGenerator.expand_grid(spaces)
        assert len(result) == 2
        assert {"method": "sma", "period": 10} in result
        assert {"method": "sma", "period": 20} in result


class TestExpandRandom:
    def test_single_param(self) -> None:
        spaces = (ParameterSpace("period", "int", 1, 10),)
        result = ParameterGenerator.expand_random(spaces, 5)
        assert len(result) == 5
        for combo in result:
            assert "period" in combo
            assert 1 <= combo["period"] <= 10

    def test_two_params(self) -> None:
        spaces = (
            ParameterSpace("fast", "int", 5, 50),
            ParameterSpace("slow", "int", 20, 200),
        )
        result = ParameterGenerator.expand_random(spaces, 10)
        assert len(result) == 10
        for combo in result:
            assert "fast" in combo
            assert "slow" in combo

    def test_count_zero(self) -> None:
        spaces = (ParameterSpace("p", "int", 1, 10),)
        assert ParameterGenerator.expand_random(spaces, 0) == [{}]

    def test_empty_spaces(self) -> None:
        assert ParameterGenerator.expand_random((), 10) == [{}]

    def test_negative_count(self) -> None:
        spaces = (ParameterSpace("p", "int", 1, 10),)
        assert ParameterGenerator.expand_random(spaces, -1) == [{}]
