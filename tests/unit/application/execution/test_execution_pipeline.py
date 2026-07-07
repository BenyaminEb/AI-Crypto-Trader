"""Tests for ExecutionPipeline."""
from __future__ import annotations

from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio

from crypto_trader.application.execution.base import (
    ExecutionMode,
    ExecutionOrder,
    ExecutionState,
)
from crypto_trader.application.execution.execution_pipeline import (
    ExecutionPipeline,
)
from crypto_trader.application.strategy.base import (
    Signal,
    TradingDecision,
    SignalConfidence,
)


def _mock_order() -> MagicMock:
    order = MagicMock(spec=ExecutionOrder)
    order.order_id = "ord-1"
    order.state = ExecutionState.PENDING
    order.filled_quantity = Decimal("0")
    order.strategy = "test_strat"
    return order


class TestExecutionPipeline:
    @pytest_asyncio.fixture
    async def pipeline(self) -> ExecutionPipeline:
        risk = AsyncMock()
        risk.validate_signal.return_value = True

        exec_engine = AsyncMock()
        exec_engine.execute_signal.return_value = _mock_order()

        return ExecutionPipeline(
            risk_engine=risk,
            execution_engine=exec_engine,
        )

    @pytest.mark.asyncio
    async def test_pipeline_connects_signal_to_execution(
        self, pipeline: ExecutionPipeline
    ) -> None:
        signal = Signal(
            strategy="test_strat",
            strategy_version="1.0",
            exchange="binance",
            symbol="BTC/USDT",
            timeframe="1h",
            decision=TradingDecision.ENTRY_LONG,
            confidence=SignalConfidence.HIGH,
            quantity=Decimal("0.1"),
        )
        result = await pipeline.process(signal)
        assert result.order_id == "ord-1"

    @pytest.mark.asyncio
    async def test_risk_rejection_raises(self) -> None:
        risk = AsyncMock()
        risk.validate_signal.return_value = False
        risk.last_rejection_reason = "Max drawdown exceeded"

        exec_engine = AsyncMock()

        pipeline = ExecutionPipeline(
            risk_engine=risk,
            execution_engine=exec_engine,
        )

        signal = Signal(
            strategy="test_strat",
            strategy_version="1.0",
            exchange="binance",
            symbol="BTC/USDT",
            timeframe="1h",
            decision=TradingDecision.ENTRY_LONG,
            confidence=SignalConfidence.HIGH,
        )
        with pytest.raises(ValueError, match="Risk rejection"):
            await pipeline.process(signal)

        exec_engine.execute_signal.assert_not_called()

    @pytest.mark.asyncio
    async def test_risk_rejection_no_reason(self) -> None:
        risk = MagicMock()
        risk.validate_signal = AsyncMock(return_value=False)
        # Ensure no last_rejection_reason by restricting spec
        risk_mock = MagicMock(spec=[])
        risk_mock.validate_signal = AsyncMock(return_value=False)

        exec_engine = AsyncMock()
        pipeline = ExecutionPipeline(
            risk_engine=risk_mock,
            execution_engine=exec_engine,
        )

        signal = Signal(
            strategy="test_strat",
            strategy_version="1.0",
            exchange="binance",
            symbol="BTC/USDT",
            timeframe="1h",
            decision=TradingDecision.ENTRY_LONG,
            confidence=SignalConfidence.HIGH,
        )
        with pytest.raises(ValueError, match="Risk check failed"):
            await pipeline.process(signal)

    @pytest.mark.asyncio
    async def test_risk_adjust_signal(self) -> None:
        risk = AsyncMock()
        risk.validate_signal.return_value = True
        risk.adjust_signal = AsyncMock()
        risk.adjust_signal.return_value = MagicMock(
            strategy="adjusted",
            decision=TradingDecision.ENTRY_LONG,
        )

        exec_engine = AsyncMock()
        exec_engine.execute_signal.return_value = _mock_order()

        pipeline = ExecutionPipeline(
            risk_engine=risk,
            execution_engine=exec_engine,
        )

        signal = Signal(
            strategy="test_strat",
            strategy_version="1.0",
            exchange="binance",
            symbol="BTC/USDT",
            timeframe="1h",
            decision=TradingDecision.ENTRY_LONG,
            confidence=SignalConfidence.HIGH,
        )
        result = await pipeline.process(signal)
        risk.adjust_signal.assert_called_once_with(signal)
        assert result.order_id == "ord-1"

    @pytest.mark.asyncio
    async def test_returns_execution_order_on_success(
        self, pipeline: ExecutionPipeline
    ) -> None:
        signal = Signal(
            strategy="test_strat",
            strategy_version="1.0",
            exchange="binance",
            symbol="BTC/USDT",
            timeframe="1h",
            decision=TradingDecision.ENTRY_LONG,
            confidence=SignalConfidence.HIGH,
        )
        result = await pipeline.process(signal)
        assert result.order_id == "ord-1"
