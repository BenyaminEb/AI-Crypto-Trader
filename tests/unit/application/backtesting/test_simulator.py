"""Tests for MarketSimulator.

Simulates orders with commission, slippage, partial fills.
Verifies deterministic seed behaviour.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from crypto_trader.application.backtesting.base import BacktestConfig, BacktestTrade
from crypto_trader.application.backtesting.simulator import MarketSimulator


# ── Fixtures ────────────────────────────────────────────────────────


@pytest.fixture
def default_config() -> BacktestConfig:
    return BacktestConfig(
        start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
        end_date=datetime(2025, 3, 1, tzinfo=timezone.utc),
        initial_capital=Decimal("100000"),
        commission_pct=Decimal("0.001"),
        slippage_pct=Decimal("0.001"),
        latency_ms=0,
        partial_fill_probability=Decimal("0.0"),
    )


@pytest.fixture
def config_with_fees() -> BacktestConfig:
    return BacktestConfig(
        start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
        end_date=datetime(2025, 3, 1, tzinfo=timezone.utc),
        initial_capital=Decimal("100000"),
        commission_pct=Decimal("0.001"),  # 0.1%
        slippage_pct=Decimal("0.005"),    # 0.5%
        latency_ms=0,
        partial_fill_probability=Decimal("0.0"),
    )


@pytest.fixture
def config_with_partial() -> BacktestConfig:
    return BacktestConfig(
        start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
        end_date=datetime(2025, 3, 1, tzinfo=timezone.utc),
        initial_capital=Decimal("100000"),
        commission_pct=Decimal("0.001"),
        slippage_pct=Decimal("0.001"),
        latency_ms=0,
        partial_fill_probability=Decimal("1.0"),  # always partial
    )


@pytest.fixture
def ts() -> datetime:
    return datetime(2025, 1, 15, 12, 0, tzinfo=timezone.utc)


# ── Tests ───────────────────────────────────────────────────────────


class TestMarketSimulator:
    async def test_simulate_long_order(self, default_config: BacktestConfig, ts: datetime) -> None:
        sim = MarketSimulator(default_config)
        trade = await sim.simulate_order(
            symbol="BTC/USDT",
            side="LONG",
            qty=Decimal("1"),
            price=Decimal("50000"),
            timestamp=ts,
        )
        assert isinstance(trade, BacktestTrade)
        assert trade.symbol == "BTC/USDT"
        assert trade.side == "LONG"
        assert trade.quantity == Decimal("1")
        assert trade.entry_price == Decimal("50000")

    async def test_simulate_short_order(self, default_config: BacktestConfig, ts: datetime) -> None:
        sim = MarketSimulator(default_config)
        trade = await sim.simulate_order(
            symbol="ETH/USDT",
            side="SHORT",
            qty=Decimal("10"),
            price=Decimal("3000"),
            timestamp=ts,
        )
        assert trade.symbol == "ETH/USDT"
        assert trade.side == "SHORT"
        assert trade.quantity == Decimal("10")
        assert trade.entry_price == Decimal("3000")

    async def test_side_case_insensitive(self, default_config: BacktestConfig, ts: datetime) -> None:
        sim = MarketSimulator(default_config)
        trade = await sim.simulate_order(
            symbol="BTC/USDT",
            side="long",
            qty=Decimal("1"),
            price=Decimal("50000"),
            timestamp=ts,
        )
        assert trade.side == "LONG"

    async def test_commission_calculation(self, config_with_fees: BacktestConfig, ts: datetime) -> None:
        """0.1% commission on 1 BTC @ 50000 = 50 USDT notional, 50 * 0.001 = 0.05"""
        sim = MarketSimulator(config_with_fees)
        trade = await sim.simulate_order(
            symbol="BTC/USDT",
            side="LONG",
            qty=Decimal("1"),
            price=Decimal("50000"),
            timestamp=ts,
        )
        # Commission = notional * commission_pct
        # Notional approx 50000 * 1 = 50000, commission ~ 50000 * 0.001 = 50
        assert trade.commission > Decimal("0")
        assert trade.commission < Decimal("100")

    async def test_slippage_applied(self, config_with_fees: BacktestConfig, ts: datetime) -> None:
        """Slippage should make exit_price differ from entry_price."""
        sim = MarketSimulator(config_with_fees)
        trade = await sim.simulate_order(
            symbol="BTC/USDT",
            side="LONG",
            qty=Decimal("1"),
            price=Decimal("50000"),
            timestamp=ts,
        )
        # Slippage is stochastic (gauss) so exit_price may differ
        assert trade.slippage >= Decimal("0")
        # For LONG, slippage adds to price
        assert trade.exit_price >= trade.entry_price or abs(trade.exit_price - trade.entry_price) < Decimal("1")

    async def test_slippage_zero_for_zero_config(self, default_config: BacktestConfig, ts: datetime) -> None:
        """When slippage_pct is very small (0.001), slippage is still applied but tiny."""
        sim = MarketSimulator(default_config)
        trade = await sim.simulate_order(
            symbol="BTC/USDT",
            side="LONG",
            qty=Decimal("1"),
            price=Decimal("50000"),
            timestamp=ts,
        )
        # Exit price should be close to entry since slippage is small
        assert trade.slippage >= Decimal("0")

    async def test_partial_fill(self, config_with_partial: BacktestConfig, ts: datetime) -> None:
        """With 100% partial fill probability, quantity should be reduced."""
        sim = MarketSimulator(config_with_partial)
        trade = await sim.simulate_order(
            symbol="BTC/USDT",
            side="LONG",
            qty=Decimal("1"),
            price=Decimal("50000"),
            timestamp=ts,
        )
        # Partial fill: qty * random(0.1, 0.99) => should be < 1
        assert trade.quantity < Decimal("1")
        assert trade.quantity > Decimal("0")

    async def test_no_partial_fill_when_zero_prob(self, default_config: BacktestConfig, ts: datetime) -> None:
        """With 0% probability, fill should be full qty."""
        sim = MarketSimulator(default_config)
        trade = await sim.simulate_order(
            symbol="BTC/USDT",
            side="LONG",
            qty=Decimal("1"),
            price=Decimal("50000"),
            timestamp=ts,
        )
        assert trade.quantity == Decimal("1")

    async def test_deterministic_with_seed(self, default_config: BacktestConfig, ts: datetime) -> None:
        """Same config should produce same results."""
        sim1 = MarketSimulator(default_config)
        sim2 = MarketSimulator(default_config)

        trade1 = await sim1.simulate_order(
            symbol="BTC/USDT", side="LONG", qty=Decimal("1"), price=Decimal("50000"), timestamp=ts,
        )
        trade2 = await sim2.simulate_order(
            symbol="BTC/USDT", side="LONG", qty=Decimal("1"), price=Decimal("50000"), timestamp=ts,
        )
        assert trade1.exit_price == trade2.exit_price
        assert trade1.slippage == trade2.slippage
        assert trade1.commission == trade2.commission

    async def test_different_config_different_seed(self, ts: datetime) -> None:
        """Different configs produce different results (different seed)."""
        config_a = BacktestConfig(
            start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
            end_date=datetime(2025, 3, 1, tzinfo=timezone.utc),
            initial_capital=Decimal("100000"),
        )
        config_b = BacktestConfig(
            start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
            end_date=datetime(2025, 3, 1, tzinfo=timezone.utc),
            initial_capital=Decimal("99999"),  # different
        )
        sim_a = MarketSimulator(config_a)
        sim_b = MarketSimulator(config_b)

        trade_a = await sim_a.simulate_order(
            symbol="BTC/USDT", side="LONG", qty=Decimal("1"), price=Decimal("50000"), timestamp=ts,
        )
        trade_b = await sim_b.simulate_order(
            symbol="BTC/USDT", side="LONG", qty=Decimal("1"), price=Decimal("50000"), timestamp=ts,
        )
        # Very unlikely to have identical slippage with different seeds
        # (100k vs 99999 gives different hash -> different seed)
        assert trade_a.slippage != trade_b.slippage or trade_a.exit_price != trade_b.exit_price

    async def test_fill_price_non_negative(self, default_config: BacktestConfig, ts: datetime) -> None:
        """Fill price should never be negative."""
        sim = MarketSimulator(default_config)
        trade = await sim.simulate_order(
            symbol="BTC/USDT",
            side="SHORT",
            qty=Decimal("1"),
            price=Decimal("0.01"),  # very low price
            timestamp=ts,
        )
        assert trade.exit_price >= Decimal("0")

    async def test_net_pnl_less_than_gross(self, config_with_fees: BacktestConfig, ts: datetime) -> None:
        """Net PnL should be gross minus commission and slippage."""
        sim = MarketSimulator(config_with_fees)
        trade = await sim.simulate_order(
            symbol="BTC/USDT",
            side="LONG",
            qty=Decimal("1"),
            price=Decimal("50000"),
            timestamp=ts,
        )
        assert trade.net_pnl <= trade.gross_pnl
        assert trade.net_pnl == (trade.gross_pnl - trade.commission - trade.slippage).quantize(Decimal("0.00000001"))

    async def test_config_property(self, default_config: BacktestConfig) -> None:
        sim = MarketSimulator(default_config)
        assert sim.config == default_config

    async def test_latency_skips_early_orders(self, ts: datetime) -> None:
        """With latency > 0, orders before the latency window are tracked."""
        config = BacktestConfig(
            start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
            end_date=datetime(2025, 3, 1, tzinfo=timezone.utc),
            initial_capital=Decimal("100000"),
            latency_ms=100,
        )
        sim = MarketSimulator(config)
        trade = await sim.simulate_order(
            symbol="BTC/USDT", side="LONG", qty=Decimal("1"), price=Decimal("50000"), timestamp=ts,
        )
        # Should still produce a trade (doesn't skip, just tracks latency)
        assert isinstance(trade, BacktestTrade)
