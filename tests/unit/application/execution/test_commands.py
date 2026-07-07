"""Tests for CommandFactory."""
from __future__ import annotations

from decimal import Decimal

import pytest

from crypto_trader.application.execution.base import (
    ExecutionCommand,
    OrderCommandType,
)
from crypto_trader.application.execution.commands import CommandFactory
from crypto_trader.application.strategy.base import (
    Signal,
    TradingDecision,
    SignalConfidence,
)
from crypto_trader.domain.trading.value_objects import OrderSide


class TestCommandFactory:
    def test_entry_long_creates_buy_create(self) -> None:
        signal = Signal(
            strategy="test",
            strategy_version="1.0",
            exchange="binance",
            symbol="BTC/USDT",
            timeframe="1h",
            decision=TradingDecision.ENTRY_LONG,
            confidence=SignalConfidence.HIGH,
            quantity=Decimal("0.1"),
            price=Decimal("50000"),
        )
        cmd = CommandFactory.from_signal(signal)
        assert cmd.command_type == OrderCommandType.CREATE
        assert cmd.side == OrderSide.BUY
        assert cmd.quantity == Decimal("0.1")
        assert cmd.symbol == "BTC/USDT"

    def test_entry_short_creates_sell_create(self) -> None:
        signal = Signal(
            strategy="test",
            strategy_version="1.0",
            exchange="binance",
            symbol="BTC/USDT",
            timeframe="1h",
            decision=TradingDecision.ENTRY_SHORT,
            confidence=SignalConfidence.HIGH,
            quantity=Decimal("0.1"),
        )
        cmd = CommandFactory.from_signal(signal)
        assert cmd.command_type == OrderCommandType.CREATE
        assert cmd.side == OrderSide.SELL

    def test_exit_long_creates_sell_close_position(self) -> None:
        signal = Signal(
            strategy="test",
            strategy_version="1.0",
            exchange="binance",
            symbol="BTC/USDT",
            timeframe="1h",
            decision=TradingDecision.EXIT_LONG,
            confidence=SignalConfidence.HIGH,
        )
        cmd = CommandFactory.from_signal(signal)
        assert cmd.command_type == OrderCommandType.CLOSE_POSITION
        assert cmd.side == OrderSide.SELL

    def test_exit_short_creates_buy_close_position(self) -> None:
        signal = Signal(
            strategy="test",
            strategy_version="1.0",
            exchange="binance",
            symbol="BTC/USDT",
            timeframe="1h",
            decision=TradingDecision.EXIT_SHORT,
            confidence=SignalConfidence.HIGH,
        )
        cmd = CommandFactory.from_signal(signal)
        assert cmd.command_type == OrderCommandType.CLOSE_POSITION
        assert cmd.side == OrderSide.BUY

    def test_hold_raises_value_error(self) -> None:
        signal = Signal(
            strategy="test",
            strategy_version="1.0",
            exchange="binance",
            symbol="BTC/USDT",
            timeframe="1h",
            decision=TradingDecision.HOLD,
            confidence=SignalConfidence.NEUTRAL,
        )
        with pytest.raises(ValueError, match="Cannot create command"):
            CommandFactory.from_signal(signal)

    def test_command_id_generation(self) -> None:
        signal = Signal(
            strategy="test",
            strategy_version="1.0",
            exchange="binance",
            symbol="BTC/USDT",
            timeframe="1h",
            decision=TradingDecision.ENTRY_LONG,
            confidence=SignalConfidence.HIGH,
        )
        cmd1 = CommandFactory.from_signal(signal)
        cmd2 = CommandFactory.from_signal(signal)
        assert cmd1.command_id != cmd2.command_id

    def test_create_cancel(self) -> None:
        cmd = CommandFactory.create_cancel(
            command_id="cmd-1",
            exchange="binance",
            symbol="BTC/USDT",
            parent_command_id="parent-1",
        )
        assert cmd.command_type == OrderCommandType.CANCEL
        assert cmd.parent_command_id == "parent-1"

    def test_create_modify(self) -> None:
        cmd = CommandFactory.create_modify(
            command_id="cmd-1",
            exchange="binance",
            symbol="BTC/USDT",
            side=OrderSide.BUY,
            quantity=Decimal("0.2"),
            price=Decimal("51000"),
            parent_command_id="parent-1",
        )
        assert cmd.command_type == OrderCommandType.MODIFY
        assert cmd.quantity == Decimal("0.2")

    def test_override_quantity(self) -> None:
        signal = Signal(
            strategy="test",
            strategy_version="1.0",
            exchange="binance",
            symbol="BTC/USDT",
            timeframe="1h",
            decision=TradingDecision.ENTRY_LONG,
            confidence=SignalConfidence.HIGH,
            quantity=Decimal("0.1"),
        )
        cmd = CommandFactory.from_signal(signal, quantity=Decimal("0.5"))
        assert cmd.quantity == Decimal("0.5")
