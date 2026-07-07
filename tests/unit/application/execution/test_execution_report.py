"""Tests for ExecutionReport."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from crypto_trader.application.execution.base import (
    ExecutionFill,
    ExecutionOrder,
    ExecutionState,
    PositionRecord,
)
from crypto_trader.application.execution.execution_report import (
    ExecutionReport,
)


def _make_order(
    order_id: str = "o1",
    state: ExecutionState = ExecutionState.PENDING,
    side: str = "BUY",
    quantity: Decimal = Decimal("1.0"),
    filled: Decimal = Decimal("0"),
    avg_price: Decimal | None = None,
) -> ExecutionOrder:
    ts = datetime.now(timezone.utc)
    return ExecutionOrder(
        order_id=order_id,
        exchange_order_id=None,
        exchange="binance",
        symbol="BTC/USDT",
        side=side,
        order_type="MARKET",
        quantity=quantity,
        price=None,
        stop_price=None,
        time_in_force="GTC",
        state=state,
        filled_quantity=filled,
        remaining_quantity=quantity - filled,
        average_fill_price=avg_price,
        cumulative_commission=Decimal("0"),
        realized_pnl=Decimal("0"),
        unrealized_pnl=Decimal("0"),
        fills=(),
        client_order_id=None,
        strategy_id=None,
        parent_order_id=None,
        child_order_ids=(),
        created_at=ts,
        updated_at=ts,
        execution_latency_ms=0.0,
    )


class TestExecutionReport:
    def test_order_report_aggregates_by_state(self) -> None:
        orders = [
            _make_order("o1", ExecutionState.FILLED, "BUY"),
            _make_order("o2", ExecutionState.FILLED, "SELL"),
            _make_order("o3", ExecutionState.PENDING, "BUY"),
        ]
        report = ExecutionReport.order_report(orders)
        assert report["total_orders"] == 3
        assert report["by_state"]["FILLED"] == 2
        assert report["by_state"]["PENDING"] == 1

    def test_order_report_aggregates_by_side(self) -> None:
        orders = [
            _make_order("o1", ExecutionState.FILLED, "BUY"),
            _make_order("o2", ExecutionState.FILLED, "SELL"),
            _make_order("o3", ExecutionState.PENDING, "BUY"),
        ]
        report = ExecutionReport.order_report(orders)
        assert report["by_side"]["BUY"] == 2
        assert report["by_side"]["SELL"] == 1

    def test_order_report_with_fills(self) -> None:
        orders = [
            _make_order(
                "o1",
                ExecutionState.FILLED,
                "BUY",
                quantity=Decimal("1.0"),
                filled=Decimal("1.0"),
                avg_price=Decimal("50000"),
            ),
        ]
        report = ExecutionReport.order_report(orders)
        assert report["total_quantity"] == "1.0"
        assert report["total_filled"] == "1.0"
        assert report["average_fill_price"] == "50000"

    def test_order_report_no_fills(self) -> None:
        orders = [_make_order("o1", ExecutionState.PENDING)]
        report = ExecutionReport.order_report(orders)
        assert report["average_fill_price"] is None

    def test_fill_report_aggregates(self) -> None:
        fills = [
            ExecutionFill(
                fill_id="f1", order_id="o1", exchange_order_id="ex1",
                symbol="BTC/USDT", side="BUY",
                price=Decimal("50000"), quantity=Decimal("1.0"),
                commission=Decimal("10"), realized_pnl=Decimal("100"),
            ),
            ExecutionFill(
                fill_id="f2", order_id="o2", exchange_order_id="ex2",
                symbol="ETH/USDT", side="SELL",
                price=Decimal("3000"), quantity=Decimal("10"),
                commission=Decimal("5"), realized_pnl=Decimal("200"),
            ),
        ]
        report = ExecutionReport.fill_report(fills)
        assert report["total_fills"] == 2
        # str(Decimal("80000")) can be "80000" or "80000.0" depending on Python version
        assert Decimal(report["total_volume"]) == Decimal("80000")
        assert report["total_commission"] == "15"
        assert report["total_realized_pnl"] == "300"

    def test_position_report_groups_open_closed(self) -> None:
        ts = datetime.now(timezone.utc)
        open_pos = PositionRecord(
            position_id="p1", symbol="BTC/USDT", exchange="binance",
            side="LONG", quantity=Decimal("0.5"),
            average_price=Decimal("50000"),
            realized_pnl=Decimal("0"), unrealized_pnl=Decimal("100"),
            open_time=ts,
        )
        closed_pos = PositionRecord(
            position_id="p2", symbol="ETH/USDT", exchange="binance",
            side="SHORT", quantity=Decimal("0"),
            average_price=Decimal("3000"),
            realized_pnl=Decimal("500"), unrealized_pnl=Decimal("0"),
            open_time=ts, close_time=ts, status="CLOSED",
        )
        report = ExecutionReport.position_report([open_pos, closed_pos])
        assert report["total_positions"] == 2
        assert report["open_positions"] == 1
        assert report["closed_positions"] == 1
        assert report["total_realized_pnl"] == "500"

    def test_empty_orders(self) -> None:
        report = ExecutionReport.order_report([])
        assert report["total_orders"] == 0
        assert report["total_quantity"] == "0"
        assert report["by_state"] == {}

    def test_empty_fills(self) -> None:
        report = ExecutionReport.fill_report([])
        assert report["total_fills"] == 0
        assert report["total_volume"] == "0"

    def test_empty_positions(self) -> None:
        report = ExecutionReport.position_report([])
        assert report["total_positions"] == 0
        assert report["open_positions"] == 0
        assert report["closed_positions"] == 0
