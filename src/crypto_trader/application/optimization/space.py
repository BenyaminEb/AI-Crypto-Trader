"""Parameter space value generation for search methods.

ParameterGenerator — grid, random, and combinatorial expansion.
"""
from __future__ import annotations

import random
from decimal import Decimal
from typing import Any

from crypto_trader.application.optimization.base import ParameterSpace


class ParameterGenerator:
    """Generate parameter value combinations for optimization."""

    @staticmethod
    def generate_grid(space: ParameterSpace) -> list[Any]:
        """Generate all values in a parameter space for grid search."""
        return space.generate_values()

    @staticmethod
    def generate_random(space: ParameterSpace, count: int) -> list[Any]:
        """Generate random values from a parameter space."""
        if space.param_type == "categorical":
            cats = list(space.categories)
            return [random.choice(cats) for _ in range(count)]

        if space.min_value is None or space.max_value is None:
            return []

        if space.param_type == "int":
            lo = int(space.min_value)
            hi = int(space.max_value)
            step = int(space.step) if space.step is not None else 1
            candidates = list(range(lo, hi + 1, step))
            return [random.choice(candidates) for _ in range(count)] if candidates else []

        if space.param_type == "decimal":
            lo = Decimal(str(space.min_value))
            hi = Decimal(str(space.max_value))
            step = Decimal(str(space.step)) if space.step is not None else Decimal("0.1")
            candidates: list[Decimal] = []
            cur = lo
            while cur <= hi:
                candidates.append(cur)
                cur += step
            return [random.choice(candidates) for _ in range(count)] if candidates else []

        return []

    @staticmethod
    def expand_grid(spaces: tuple[ParameterSpace, ...]) -> list[dict[str, Any]]:
        """Cartesian product of all parameter spaces (grid search)."""
        if not spaces:
            return [{}]

        result: list[dict[str, Any]] = [{}]
        for space in spaces:
            values = ParameterGenerator.generate_grid(space)
            new_result: list[dict[str, Any]] = []
            for combo in result:
                for val in values:
                    entry = dict(combo)
                    entry[space.param_name] = val
                    new_result.append(entry)
            result = new_result

        return result

    @staticmethod
    def expand_random(
        spaces: tuple[ParameterSpace, ...], count: int
    ) -> list[dict[str, Any]]:
        """Generate random parameter combinations."""
        if not spaces or count <= 0:
            return [{}]

        result: list[dict[str, Any]] = []
        for _ in range(count):
            combo: dict[str, Any] = {}
            for space in spaces:
                vals = ParameterGenerator.generate_random(space, 1)
                combo[space.param_name] = vals[0] if vals else None
            result.append(combo)

        return result
