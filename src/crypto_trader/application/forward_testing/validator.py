"""ForwardValidator — validates forward test setup and execution.

Config validation, signal-to-trade comparison, and
statistical aggregation for forward test sessions.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from crypto_trader.application.forward_testing.base import (
    ForwardTestConfig,
    ForwardTradeComparison,
)
from crypto_trader.application.paper_trading.models import PaperExecutionReport
from crypto_trader.application.strategy.base import Signal


class ForwardValidator:
    """Validates forward test setup and execution.

    Static methods only — no state.
    """

    @staticmethod
    def validate_config(config: ForwardTestConfig) -> list[str]:
        """Validate config, return list of issues (empty = valid).

        Checks strategy name, symbols, capital, and basic
        parameter sanity.
        """
        errors: list[str] = []

        if not config.strategy_name:
            errors.append("Strategy name required")

        if not config.symbols:
            errors.append("At least one symbol required")
        elif any(not s for s in config.symbols):
            errors.append("Symbols cannot be empty strings")

        if not config.timeframes:
            errors.append("At least one timeframe required")

        if not config.exchange:
            errors.append("Exchange required")

        if config.initial_capital <= Decimal("0"):
            errors.append("Initial capital must be positive")

        if config.duration_hours < 1:
            errors.append("Duration must be at least 1 hour")

        if config.max_trades < 1:
            errors.append("Max trades must be at least 1")

        return errors

    @staticmethod
    def compare_signals(
        expected_signals: list[Signal],
        executed_trades: list[PaperExecutionReport],
    ) -> tuple[list[ForwardTradeComparison], Decimal]:
        """Compare expected vs executed trade outcomes.

        Matches signals to execution reports by symbol +
        direction. Produces ForwardTradeComparison for each
        matched pair. Returns (comparisons, total_slippage).
        """
        comparisons: list[ForwardTradeComparison] = []
        total_slippage = Decimal("0")

        executed_by_sym: dict[str, list[PaperExecutionReport]] = {}
        for r in executed_trades:
            sym = r.symbol
            if sym not in executed_by_sym:
                executed_by_sym[sym] = []
            executed_by_sym[sym].append(r)

        for signal in expected_signals:
            if signal.decision.value in ("HOLD",):
                continue

            side = signal.decision.value
            expected_price = signal.price or Decimal("0")
            expected_qty = signal.quantity or Decimal("0")
            symbol = signal.symbol

            executed = executed_by_sym.get(symbol, [])
            matched: PaperExecutionReport | None = None
            for ex in executed:
                ex_side = "ENTRY_LONG" if ex.side.value == "BUY" else \
                    "ENTRY_SHORT" if ex.side.value == "SELL" else side
                if ex_side == side:
                    matched = ex
                    break

            if matched is None:
                continue

            exec_price = matched.last_filled_price or Decimal("0")
            exec_qty = matched.filled_quantity
            slippage = abs(exec_price - expected_price)

            expected_pnl = _estimate_pnl(side, expected_price, expected_qty)
            executed_pnl = _estimate_pnl(side, exec_price, exec_qty)

            comparison = ForwardTradeComparison(
                symbol=symbol,
                side=side,
                expected_price=expected_price,
                executed_price=exec_price,
                expected_quantity=expected_qty,
                executed_quantity=exec_qty,
                expected_pnl=expected_pnl,
                executed_pnl=executed_pnl,
                slippage=slippage,
                timestamp=signal.timestamp,
            )
            comparisons.append(comparison)
            total_slippage += slippage

        return comparisons, total_slippage


def _estimate_pnl(side: str, price: Decimal, quantity: Decimal) -> Decimal:
    """Rough PnL estimate for comparison purposes."""
    if "LONG" in side:
        return price * quantity
    if "SHORT" in side:
        return -(price * quantity)
    return Decimal("0")
