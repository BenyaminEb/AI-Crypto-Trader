"""Tests for AllocationEngine."""
from __future__ import annotations

from decimal import Decimal

import pytest

from crypto_trader.application.portfolio.allocation import AllocationEngine


class TestAllocationEngine:
    def test_allocation_by_symbol_single(self) -> None:
        positions = [
            {"symbol": "BTC/USDT", "current_price": "50000", "quantity": "1.0"},
        ]
        result = AllocationEngine.allocation_by_symbol(positions, Decimal("100000"))
        assert result == {"BTC/USDT": Decimal("50.00")}

    def test_allocation_by_symbol_multiple(self) -> None:
        positions = [
            {"symbol": "BTC/USDT", "current_price": "50000", "quantity": "1.0"},
            {"symbol": "ETH/USDT", "current_price": "3000", "quantity": "10.0"},
        ]
        result = AllocationEngine.allocation_by_symbol(positions, Decimal("100000"))
        assert result["BTC/USDT"] == Decimal("50.00")
        assert result["ETH/USDT"] == Decimal("30.00")

    def test_allocation_by_symbol_zero_equity(self) -> None:
        positions = [
            {"symbol": "BTC/USDT", "current_price": "50000", "quantity": "1.0"},
        ]
        result = AllocationEngine.allocation_by_symbol(positions, Decimal("0"))
        assert result["BTC/USDT"] == Decimal("0")

    def test_allocation_by_symbol_empty_positions(self) -> None:
        result = AllocationEngine.allocation_by_symbol([], Decimal("100000"))
        assert result == {}

    def test_allocation_by_symbol_unknown_symbol(self) -> None:
        positions = [
            {"current_price": "100", "quantity": "1.0"},  # No 'symbol' key
        ]
        result = AllocationEngine.allocation_by_symbol(positions, Decimal("1000"))
        assert result == {"unknown": Decimal("10.00")}  # 100/1000 * 100 = 10%

    def test_allocation_by_side_all_long(self) -> None:
        positions = [
            {"symbol": "BTC/USDT", "current_price": "50000", "quantity": "1.0", "side": "LONG"},
        ]
        result = AllocationEngine.allocation_by_side(positions, Decimal("100000"))
        assert result["long"] == Decimal("50.00")
        assert result["short"] == Decimal("0.00")
        assert result["cash"] == Decimal("50.00")

    def test_allocation_by_side_all_short(self) -> None:
        positions = [
            {"symbol": "BTC/USDT", "current_price": "50000", "quantity": "1.0", "side": "SHORT"},
        ]
        result = AllocationEngine.allocation_by_side(positions, Decimal("100000"))
        assert result["long"] == Decimal("0.00")
        assert result["short"] == Decimal("50.00")

    def test_allocation_by_side_mixed(self) -> None:
        positions = [
            {"symbol": "BTC/USDT", "current_price": "50000", "quantity": "1.0", "side": "LONG"},
            {"symbol": "ETH/USDT", "current_price": "20000", "quantity": "1.0", "side": "SHORT"},
        ]
        result = AllocationEngine.allocation_by_side(positions, Decimal("100000"))
        assert result["long"] == Decimal("50.00")
        assert result["short"] == Decimal("20.00")
        assert result["cash"] == Decimal("30.00")

    def test_allocation_by_side_zero_equity(self) -> None:
        positions = [
            {"symbol": "BTC/USDT", "current_price": "50000", "quantity": "1.0", "side": "LONG"},
        ]
        result = AllocationEngine.allocation_by_side(positions, Decimal("0"))
        assert result == {}

    def test_allocation_by_side_empty(self) -> None:
        result = AllocationEngine.allocation_by_side([], Decimal("100000"))
        assert result == {"long": Decimal("0.00"), "short": Decimal("0.00"), "cash": Decimal("100.00")}

    def test_allocation_by_side_no_side_key(self) -> None:
        """Missing 'side' defaults to LONG."""
        positions = [
            {"symbol": "BTC/USDT", "current_price": "50000", "quantity": "1.0"},
        ]
        result = AllocationEngine.allocation_by_side(positions, Decimal("100000"))
        assert result["long"] == Decimal("50.00")
        assert result["short"] == Decimal("0.00")
