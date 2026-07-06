"""Tests for portfolio domain entities."""

from __future__ import annotations

from decimal import Decimal

from crypto_trader.domain.portfolio.entities import Balance, Portfolio, PortfolioId
from crypto_trader.domain.portfolio.value_objects import Money, RiskTier


class TestPortfolio:
    """Tests for Portfolio aggregate root."""

    def test_creation(self) -> None:
        portfolio = Portfolio(
            name="Test Portfolio",
            owner_id="owner-1",
        )
        assert portfolio.name == "Test Portfolio"
        assert portfolio.owner_id == "owner-1"
        assert portfolio.total_equity == Decimal("0")

    def test_update_balance(self) -> None:
        portfolio = Portfolio(
            name="Test Portfolio",
            owner_id="owner-1",
        )
        balance = Balance(
            asset="BTC",
            free=Decimal("1.0"),
            locked=Decimal("0.5"),
            total=Decimal("1.5"),
            usd_value=Decimal("75000"),
        )
        portfolio.update_balance(balance)
        assert "BTC" in portfolio.balances
        assert portfolio.balances["BTC"].free == Decimal("1.0")

    def test_initial_risk_profile(self) -> None:
        portfolio = Portfolio(
            name="Test Portfolio",
            owner_id="owner-1",
        )
        assert portfolio.risk_profile.risk_tier == RiskTier.MODERATE


class TestBalance:
    """Tests for Balance data object."""

    def test_creation(self) -> None:
        balance = Balance(
            asset="ETH",
            free=Decimal("10"),
            locked=Decimal("2"),
            total=Decimal("12"),
        )
        assert balance.available == Decimal("10")
        assert balance.in_use == Decimal("2")


class TestMoney:
    """Tests for Money value object."""

    def test_addition_same_currency(self) -> None:
        a = Money(amount=Decimal("100"), currency="USDT")
        b = Money(amount=Decimal("50"), currency="USDT")
        c = a + b
        assert c.amount == Decimal("150")

    def test_multiplication(self) -> None:
        money = Money(amount=Decimal("100"), currency="USDT")
        doubled = money * 2
        assert doubled.amount == Decimal("200")
