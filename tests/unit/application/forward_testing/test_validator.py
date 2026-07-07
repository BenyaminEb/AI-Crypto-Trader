"""Tests for ForwardValidator — validate_config, compare_signals."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from crypto_trader.application.forward_testing.base import (
    ForwardTestConfig,
    ForwardTradeComparison,
)
from crypto_trader.application.forward_testing.validator import ForwardValidator
from crypto_trader.application.paper_trading.models import PaperExecutionReport
from crypto_trader.application.strategy.base import Signal, SignalConfidence, TradingDecision
from crypto_trader.domain.trading.value_objects import OrderSide, OrderStatus, OrderType


# ── Config Validation ──────────────────────────────────────────


class TestValidateConfig:
    def test_valid_config(self) -> None:
        cfg = ForwardTestConfig(
            strategy_name="ma_cross",
            strategy_params={},
            exchange="toobit",
            symbols=("BTC/USDT",),
            timeframes=("1h",),
        )
        errors = ForwardValidator.validate_config(cfg)
        assert errors == []

    def test_empty_strategy_name(self) -> None:
        cfg = ForwardTestConfig(
            strategy_name="",
            strategy_params={},
            exchange="toobit",
            symbols=("BTC/USDT",),
            timeframes=("1h",),
        )
        errors = ForwardValidator.validate_config(cfg)
        assert "Strategy name required" in errors

    def test_no_symbols(self) -> None:
        cfg = ForwardTestConfig(
            strategy_name="test",
            strategy_params={},
            exchange="toobit",
            symbols=(),
            timeframes=("1h",),
        )
        errors = ForwardValidator.validate_config(cfg)
        assert "At least one symbol required" in errors

    def test_empty_symbol_string(self) -> None:
        cfg = ForwardTestConfig(
            strategy_name="test",
            strategy_params={},
            exchange="toobit",
            symbols=("",),
            timeframes=("1h",),
        )
        errors = ForwardValidator.validate_config(cfg)
        assert "Symbols cannot be empty strings" in errors

    def test_no_timeframes(self) -> None:
        cfg = ForwardTestConfig(
            strategy_name="test",
            strategy_params={},
            exchange="toobit",
            symbols=("BTC/USDT",),
            timeframes=(),
        )
        errors = ForwardValidator.validate_config(cfg)
        assert "At least one timeframe required" in errors

    def test_empty_exchange(self) -> None:
        cfg = ForwardTestConfig(
            strategy_name="test",
            strategy_params={},
            exchange="",
            symbols=("BTC/USDT",),
            timeframes=("1h",),
        )
        errors = ForwardValidator.validate_config(cfg)
        assert "Exchange required" in errors

    def test_zero_capital(self) -> None:
        cfg = ForwardTestConfig(
            strategy_name="test",
            strategy_params={},
            exchange="toobit",
            symbols=("BTC/USDT",),
            timeframes=("1h",),
            initial_capital=Decimal("0"),
        )
        errors = ForwardValidator.validate_config(cfg)
        assert "Initial capital must be positive" in errors

    def test_negative_capital(self) -> None:
        cfg = ForwardTestConfig(
            strategy_name="test",
            strategy_params={},
            exchange="toobit",
            symbols=("BTC/USDT",),
            timeframes=("1h",),
            initial_capital=Decimal("-100"),
        )
        errors = ForwardValidator.validate_config(cfg)
        assert "Initial capital must be positive" in errors

    def test_duration_zero(self) -> None:
        cfg = ForwardTestConfig(
            strategy_name="test",
            strategy_params={},
            exchange="toobit",
            symbols=("BTC/USDT",),
            timeframes=("1h",),
            duration_hours=0,
        )
        errors = ForwardValidator.validate_config(cfg)
        assert "Duration must be at least 1 hour" in errors

    def test_duration_negative(self) -> None:
        cfg = ForwardTestConfig(
            strategy_name="test",
            strategy_params={},
            exchange="toobit",
            symbols=("BTC/USDT",),
            timeframes=("1h",),
            duration_hours=-5,
        )
        errors = ForwardValidator.validate_config(cfg)
        assert "Duration must be at least 1 hour" in errors

    def test_zero_max_trades(self) -> None:
        cfg = ForwardTestConfig(
            strategy_name="test",
            strategy_params={},
            exchange="toobit",
            symbols=("BTC/USDT",),
            timeframes=("1h",),
            max_trades=0,
        )
        errors = ForwardValidator.validate_config(cfg)
        assert "Max trades must be at least 1" in errors

    def test_negative_max_trades(self) -> None:
        cfg = ForwardTestConfig(
            strategy_name="test",
            strategy_params={},
            exchange="toobit",
            symbols=("BTC/USDT",),
            timeframes=("1h",),
            max_trades=-1,
        )
        errors = ForwardValidator.validate_config(cfg)
        assert "Max trades must be at least 1" in errors

    def test_multiple_errors(self) -> None:
        cfg = ForwardTestConfig(
            strategy_name="",
            strategy_params={},
            exchange="",
            symbols=(),
            timeframes=(),
            initial_capital=Decimal("0"),
            duration_hours=0,
            max_trades=0,
        )
        errors = ForwardValidator.validate_config(cfg)
        assert len(errors) >= 5  # multiple validation failures


# ── Signal Comparison ──────────────────────────────────────────


@pytest.fixture
def sample_signal() -> Signal:
    return Signal(
        strategy="test",
        strategy_version="1.0",
        exchange="toobit",
        symbol="BTC/USDT",
        timeframe="1h",
        decision=TradingDecision.ENTRY_LONG,
        price=Decimal("50000"),
        quantity=Decimal("0.1"),
        timestamp=datetime.now(timezone.utc),
    )


@pytest.fixture
def hold_signal() -> Signal:
    return Signal(
        strategy="test",
        strategy_version="1.0",
        exchange="toobit",
        symbol="BTC/USDT",
        timeframe="1h",
        decision=TradingDecision.HOLD,
    )


@pytest.fixture
def executed_report() -> PaperExecutionReport:
    return PaperExecutionReport(
        order_id="ord-1",
        symbol="BTC/USDT",
        exchange="toobit",
        side=OrderSide.BUY,
        order_type=OrderType.MARKET,
        status=OrderStatus.FILLED,
        filled_quantity=Decimal("0.1"),
        remaining_quantity=Decimal("0"),
        last_filled_price=Decimal("50010"),
        last_filled_quantity=Decimal("0.1"),
    )


class TestCompareSignals:
    def test_match_long_signal(self, sample_signal: Signal, executed_report: PaperExecutionReport) -> None:
        """Long signal matched to BUY execution."""
        comparisons, total_slippage = ForwardValidator.compare_signals(
            [sample_signal], [executed_report],
        )
        assert len(comparisons) == 1
        comp = comparisons[0]
        assert comp.symbol == "BTC/USDT"
        assert comp.side == "ENTRY_LONG"
        assert comp.expected_price == Decimal("50000")
        assert comp.executed_price == Decimal("50010")
        assert comp.slippage == Decimal("10")
        assert total_slippage == Decimal("10")

    def test_hold_signal_skipped(self, hold_signal: Signal) -> None:
        """HOLD signals are skipped during comparison."""
        comparisons, total_slippage = ForwardValidator.compare_signals(
            [hold_signal], [],
        )
        assert comparisons == []
        assert total_slippage == Decimal("0")

    def test_no_matching_trade(self, sample_signal: Signal) -> None:
        """No execution report → no comparison."""
        comparisons, total_slippage = ForwardValidator.compare_signals(
            [sample_signal], [],
        )
        assert comparisons == []

    def test_multiple_signals(self) -> None:
        """Multiple signals produce multiple comparisons."""
        signals = [
            Signal(
                strategy="t", strategy_version="1.0", exchange="e",
                symbol="BTC/USDT", timeframe="1h",
                decision=TradingDecision.ENTRY_LONG,
                price=Decimal("50000"), quantity=Decimal("0.1"),
                timestamp=datetime.now(timezone.utc),
            ),
            Signal(
                strategy="t", strategy_version="1.0", exchange="e",
                symbol="ETH/USDT", timeframe="1h",
                decision=TradingDecision.ENTRY_SHORT,
                price=Decimal("3000"), quantity=Decimal("1"),
                timestamp=datetime.now(timezone.utc),
            ),
        ]
        reports = [
            PaperExecutionReport(
                order_id="o1", symbol="BTC/USDT", exchange="e",
                side=OrderSide.BUY, order_type=OrderType.MARKET,
                status=OrderStatus.FILLED, filled_quantity=Decimal("0.1"),
                remaining_quantity=Decimal("0"), last_filled_price=Decimal("50010"),
            ),
            PaperExecutionReport(
                order_id="o2", symbol="ETH/USDT", exchange="e",
                side=OrderSide.SELL, order_type=OrderType.MARKET,
                status=OrderStatus.FILLED, filled_quantity=Decimal("1"),
                remaining_quantity=Decimal("0"), last_filled_price=Decimal("2995"),
            ),
        ]
        comparisons, total_slippage = ForwardValidator.compare_signals(signals, reports)
        assert len(comparisons) == 2
        assert total_slippage == Decimal("15")  # 10 + 5

    def test_slippage_accumulation(self) -> None:
        """Total slippage sums individual slippages per match."""
        signals = [
            Signal(
                strategy="t", strategy_version="1.0", exchange="e",
                symbol="BTC/USDT", timeframe="1h",
                decision=TradingDecision.ENTRY_LONG,
                price=Decimal("100"), quantity=Decimal("1"),
                timestamp=datetime.now(timezone.utc),
            ),
            Signal(
                strategy="t", strategy_version="1.0", exchange="e",
                symbol="BTC/USDT", timeframe="1h",
                decision=TradingDecision.ENTRY_LONG,
                price=Decimal("200"), quantity=Decimal("1"),
                timestamp=datetime.now(timezone.utc),
            ),
        ]
        reports = [
            PaperExecutionReport(
                order_id="o1", symbol="BTC/USDT", exchange="e",
                side=OrderSide.BUY, order_type=OrderType.MARKET,
                status=OrderStatus.FILLED, filled_quantity=Decimal("1"),
                remaining_quantity=Decimal("0"), last_filled_price=Decimal("105"),
            ),
            PaperExecutionReport(
                order_id="o2", symbol="BTC/USDT", exchange="e",
                side=OrderSide.BUY, order_type=OrderType.MARKET,
                status=OrderStatus.FILLED, filled_quantity=Decimal("1"),
                remaining_quantity=Decimal("0"), last_filled_price=Decimal("190"),
            ),
        ]
        comparisons, total_slippage = ForwardValidator.compare_signals(signals, reports)
        # Both signals same symbol + side, both match first report (o1)
        # Signal 1: |105 - 100| = 5
        # Signal 2: |105 - 200| = 95
        assert total_slippage == Decimal("100")  # 5 + 95

    def test_pnl_estimate_long(self) -> None:
        """Long PnL estimate = price * quantity."""
        signal = Signal(
            strategy="t", strategy_version="1.0", exchange="e",
            symbol="BTC/USDT", timeframe="1h",
            decision=TradingDecision.ENTRY_LONG,
            price=Decimal("100"), quantity=Decimal("2"),
            timestamp=datetime.now(timezone.utc),
        )
        report = PaperExecutionReport(
            order_id="o1", symbol="BTC/USDT", exchange="e",
            side=OrderSide.BUY, order_type=OrderType.MARKET,
            status=OrderStatus.FILLED, filled_quantity=Decimal("2"),
            remaining_quantity=Decimal("0"), last_filled_price=Decimal("110"),
        )
        comparisons, _ = ForwardValidator.compare_signals([signal], [report])
        assert comparisons[0].expected_pnl == Decimal("200")  # 100 * 2
        assert comparisons[0].executed_pnl == Decimal("220")  # 110 * 2

    def test_pnl_estimate_short(self) -> None:
        """Short PnL estimate = -(price * quantity)."""
        signal = Signal(
            strategy="t", strategy_version="1.0", exchange="e",
            symbol="BTC/USDT", timeframe="1h",
            decision=TradingDecision.ENTRY_SHORT,
            price=Decimal("100"), quantity=Decimal("2"),
            timestamp=datetime.now(timezone.utc),
        )
        report = PaperExecutionReport(
            order_id="o1", symbol="BTC/USDT", exchange="e",
            side=OrderSide.SELL, order_type=OrderType.MARKET,
            status=OrderStatus.FILLED, filled_quantity=Decimal("2"),
            remaining_quantity=Decimal("0"), last_filled_price=Decimal("90"),
        )
        comparisons, _ = ForwardValidator.compare_signals([signal], [report])
        assert comparisons[0].expected_pnl == Decimal("-200")
        assert comparisons[0].executed_pnl == Decimal("-180")

    def test_signal_matched_by_side(self) -> None:
        """Signals match reports by symbol + side (BUY↔ENTRY_LONG, SELL↔ENTRY_SHORT)."""
        long_signal = Signal(
            strategy="t", strategy_version="1.0", exchange="e",
            symbol="BTC/USDT", timeframe="1h",
            decision=TradingDecision.ENTRY_LONG,
            price=Decimal("50000"), quantity=Decimal("0.1"),
            timestamp=datetime.now(timezone.utc),
        )
        wrong_side_report = PaperExecutionReport(
            order_id="o1", symbol="BTC/USDT", exchange="e",
            side=OrderSide.SELL, order_type=OrderType.MARKET,
            status=OrderStatus.FILLED, filled_quantity=Decimal("0.1"),
            remaining_quantity=Decimal("0"), last_filled_price=Decimal("50000"),
        )
        # No match because side differs
        comparisons, _ = ForwardValidator.compare_signals([long_signal], [wrong_side_report])
        assert comparisons == []
