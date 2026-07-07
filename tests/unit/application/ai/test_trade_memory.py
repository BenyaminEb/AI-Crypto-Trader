"""Tests for TradeMemory."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from crypto_trader.application.ai.trade_memory import (
    TradeMemory,
    TradeMemoryEntry,
)


class TestTradeMemoryEntry:
    def test_frozen_dataclass(self) -> None:
        entry = TradeMemoryEntry(
            entry_time=datetime.now(timezone.utc),
            exit_time=None,
            symbol="BTC/USDT",
            side="LONG",
            entry_price=Decimal("50000"),
            exit_price=None,
            pnl=Decimal("0"),
        )
        assert entry.symbol == "BTC/USDT"


class TestTradeMemory:
    def test_record_stores_entry(self) -> None:
        tm = TradeMemory(max_size=100)
        entry = TradeMemoryEntry(
            entry_time=datetime.now(timezone.utc),
            exit_time=None,
            symbol="BTC/USDT",
            side="LONG",
            entry_price=Decimal("50000"),
            exit_price=None,
            pnl=Decimal("0"),
        )
        tm.record(entry)
        assert tm.size() == 1

    def test_recent_returns_last_n(self) -> None:
        tm = TradeMemory(max_size=100)
        for i in range(10):
            tm.record(
                TradeMemoryEntry(
                    entry_time=datetime.now(timezone.utc),
                    exit_time=None,
                    symbol="BTC/USDT",
                    side="LONG",
                    entry_price=Decimal(str(i)),
                    exit_price=None,
                    pnl=Decimal("0"),
                )
            )
        recent = tm.recent(3)
        assert len(recent) == 3

    def test_by_symbol_filters(self) -> None:
        tm = TradeMemory(max_size=100)
        tm.record(
            TradeMemoryEntry(
                entry_time=datetime.now(timezone.utc),
                exit_time=None,
                symbol="BTC/USDT",
                side="LONG",
                entry_price=Decimal("50000"),
                exit_price=None,
                pnl=Decimal("100"),
            )
        )
        tm.record(
            TradeMemoryEntry(
                entry_time=datetime.now(timezone.utc),
                exit_time=None,
                symbol="ETH/USDT",
                side="SHORT",
                entry_price=Decimal("3000"),
                exit_price=None,
                pnl=Decimal("50"),
            )
        )
        btc_trades = tm.by_symbol("BTC/USDT")
        assert len(btc_trades) == 1

    def test_win_rate(self) -> None:
        tm = TradeMemory(max_size=100)
        # 3 wins, 1 loss -> 75%
        for _ in range(3):
            tm.record(
                TradeMemoryEntry(
                    entry_time=datetime.now(timezone.utc),
                    exit_time=None,
                    symbol="BTC/USDT",
                    side="LONG",
                    entry_price=Decimal("50000"),
                    exit_price=Decimal("51000"),
                    pnl=Decimal("100"),
                )
            )
        tm.record(
            TradeMemoryEntry(
                entry_time=datetime.now(timezone.utc),
                exit_time=None,
                symbol="BTC/USDT",
                side="SHORT",
                entry_price=Decimal("50000"),
                exit_price=Decimal("51000"),
                pnl=Decimal("-100"),
            )
        )
        wr = tm.win_rate()
        assert wr == Decimal("0.75")

    def test_win_rate_empty(self) -> None:
        tm = TradeMemory(max_size=100)
        assert tm.win_rate() == Decimal("0")

    def test_size_tracking(self) -> None:
        tm = TradeMemory(max_size=100)
        assert tm.size() == 0
        tm.record(
            TradeMemoryEntry(
                entry_time=datetime.now(timezone.utc),
                exit_time=None,
                symbol="BTC/USDT",
                side="LONG",
                entry_price=Decimal("50000"),
                exit_price=None,
                pnl=Decimal("0"),
            )
        )
        assert tm.size() == 1
