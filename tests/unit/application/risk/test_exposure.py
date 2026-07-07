"""Tests for ExposureManager."""
from __future__ import annotations

from decimal import Decimal

import pytest

from crypto_trader.application.risk.exposure import ExposureManager


@pytest.fixture
def manager() -> ExposureManager:
    return ExposureManager()


class TestExposureManager:
    def test_initial_state(self, manager: ExposureManager) -> None:
        assert manager.symbol_exposure == {}
        assert manager.exchange_exposure == {}
        assert manager.total_exposure == Decimal("0")
        assert manager.daily_loss == Decimal("0")

    def test_add_exposure(self, manager: ExposureManager) -> None:
        manager.add_exposure("BTC/USDT", "toobit", Decimal("1.5"))
        assert manager.symbol_exposure["BTC/USDT"] == Decimal("1.5")
        assert manager.exchange_exposure["toobit"] == Decimal("1.5")
        assert manager.total_exposure == Decimal("1.5")

    def test_add_multiple_symbols(self, manager: ExposureManager) -> None:
        manager.add_exposure("BTC/USDT", "toobit", Decimal("1.0"))
        manager.add_exposure("ETH/USDT", "toobit", Decimal("10.0"))
        assert manager.symbol_exposure["BTC/USDT"] == Decimal("1.0")
        assert manager.symbol_exposure["ETH/USDT"] == Decimal("10.0")
        assert manager.total_exposure == Decimal("11.0")

    def test_add_multiple_exchanges(self, manager: ExposureManager) -> None:
        manager.add_exposure("BTC/USDT", "toobit", Decimal("1.0"))
        manager.add_exposure("BTC/USDT", "binance", Decimal("2.0"))
        assert manager.exchange_exposure["toobit"] == Decimal("1.0")
        assert manager.exchange_exposure["binance"] == Decimal("2.0")

    def test_add_exposure_incremental(self, manager: ExposureManager) -> None:
        manager.add_exposure("BTC/USDT", "toobit", Decimal("1.0"))
        manager.add_exposure("BTC/USDT", "toobit", Decimal("0.5"))
        assert manager.symbol_exposure["BTC/USDT"] == Decimal("1.5")
        assert manager.total_exposure == Decimal("1.5")

    def test_remove_exposure(self, manager: ExposureManager) -> None:
        manager.add_exposure("BTC/USDT", "toobit", Decimal("2.0"))
        manager.remove_exposure("BTC/USDT", "toobit", Decimal("1.0"))
        assert manager.symbol_exposure["BTC/USDT"] == Decimal("1.0")
        assert manager.total_exposure == Decimal("1.0")

    def test_remove_exposure_below_zero(self, manager: ExposureManager) -> None:
        """Removing more than exists should floor at 0."""
        manager.add_exposure("BTC/USDT", "toobit", Decimal("1.0"))
        manager.remove_exposure("BTC/USDT", "toobit", Decimal("5.0"))
        assert manager.symbol_exposure["BTC/USDT"] == Decimal("0")
        assert manager.total_exposure == Decimal("0")

    def test_remove_nonexistent_symbol(self, manager: ExposureManager) -> None:
        manager.remove_exposure("NONEXISTENT", "toobit", Decimal("1.0"))
        assert manager.total_exposure == Decimal("0")  # Should not go negative

    def test_remove_nonexistent_exchange(self, manager: ExposureManager) -> None:
        manager.remove_exposure("BTC/USDT", "nonexistent", Decimal("1.0"))
        assert manager.total_exposure == Decimal("0")

    def test_record_loss(self, manager: ExposureManager) -> None:
        manager.record_loss(Decimal("500"))
        assert manager.daily_loss == Decimal("500")
        manager.record_loss(Decimal("250"))
        assert manager.daily_loss == Decimal("750")

    def test_reset_daily(self, manager: ExposureManager) -> None:
        manager.record_loss(Decimal("500"))
        manager.reset_daily()
        assert manager.daily_loss == Decimal("0")
        # Exposure should remain
        manager.add_exposure("BTC/USDT", "toobit", Decimal("1.0"))
        assert manager.total_exposure == Decimal("1.0")

    def test_reset_all(self, manager: ExposureManager) -> None:
        manager.add_exposure("BTC/USDT", "toobit", Decimal("1.0"))
        manager.record_loss(Decimal("500"))
        manager.reset()
        assert manager.total_exposure == Decimal("0")
        assert manager.daily_loss == Decimal("0")
        assert manager.symbol_exposure == {}
        assert manager.exchange_exposure == {}

    def test_symbol_exposure_returns_copy(self, manager: ExposureManager) -> None:
        manager.add_exposure("BTC/USDT", "toobit", Decimal("1.0"))
        exposure = manager.symbol_exposure
        exposure["BTC/USDT"] = Decimal("999")  # Modify copy
        assert manager.symbol_exposure["BTC/USDT"] == Decimal("1.0")  # Original unchanged

    def test_to_profile(self, manager: ExposureManager) -> None:
        manager.add_exposure("BTC/USDT", "toobit", Decimal("1.0"))
        manager.record_loss(Decimal("200"))
        profile = manager.to_profile()
        assert profile["total_exposure"] == Decimal("1.0")
        assert profile["daily_loss"] == Decimal("200")
