"""Execution layer — order management, position tracking, client routing.

Coordinates the full lifecycle of orders from signal → command →
validation → routing → execution → tracking → reporting.
"""

from __future__ import annotations

from crypto_trader.application.execution.base import (
    AccountBalance,
    AccountState,
    ExecutionCommand,
    ExecutionFill,
    ExecutionMode,
    ExecutionOrder,
    ExecutionState,
    OrderCommandType,
    PositionRecord,
)
from crypto_trader.application.execution.commands import CommandFactory
from crypto_trader.application.execution.engine import ExecutionEngine
from crypto_trader.application.execution.events import (
    EVENT_EXECUTION_FAILED,
    EVENT_EXECUTION_FINISHED,
    EVENT_EXECUTION_RECOVERED,
    EVENT_EXECUTION_STARTED,
    EVENT_ORDER_ACCEPTED,
    EVENT_ORDER_CANCELLED,
    EVENT_ORDER_FILLED,
    EVENT_ORDER_REJECTED,
    EVENT_ORDER_SUBMITTED,
    EVENT_POSITION_CLOSED,
    EVENT_POSITION_OPENED,
    ExecutionEvent,
)
from crypto_trader.application.execution.execution_client import (
    BaseExecutionClient,
    ExecutionClientFactory,
    ExecutionClientRegistry,
    LiveExecutionClient,
    PaperExecutionClient,
    SandboxExecutionClient,
)
from crypto_trader.application.execution.execution_health import ExecutionHealth
from crypto_trader.application.execution.execution_metrics import ExecutionMetrics
from crypto_trader.application.execution.execution_pipeline import ExecutionPipeline
from crypto_trader.application.execution.execution_report import ExecutionReport
from crypto_trader.application.execution.execution_scheduler import ExecutionScheduler
from crypto_trader.application.execution.execution_session import (
    ExecutionContext,
    ExecutionSession,
)
from crypto_trader.application.execution.execution_state import (
    ExecutionStateMachine,
    IllegalStateTransition,
)
from crypto_trader.application.execution.execution_validator import ExecutionValidator
from crypto_trader.application.execution.models import (
    AccountBalance as AccountBalanceModel,
    AccountState as AccountStateModel,
    ExecutionCommand as ExecutionCommandModel,
    ExecutionFill as ExecutionFillModel,
    ExecutionOrder as ExecutionOrderModel,
    PositionRecord as PositionRecordModel,
)
from crypto_trader.application.execution.order_manager import OrderManager
from crypto_trader.application.execution.position_manager import PositionManager
from crypto_trader.application.execution.router import ExecutionRouter

__all__ = [
    "AccountBalance",
    "AccountState",
    "BaseExecutionClient",
    "CommandFactory",
    "EVENT_EXECUTION_FAILED",
    "EVENT_EXECUTION_FINISHED",
    "EVENT_EXECUTION_RECOVERED",
    "EVENT_EXECUTION_STARTED",
    "EVENT_ORDER_ACCEPTED",
    "EVENT_ORDER_CANCELLED",
    "EVENT_ORDER_FILLED",
    "EVENT_ORDER_REJECTED",
    "EVENT_ORDER_SUBMITTED",
    "EVENT_POSITION_CLOSED",
    "EVENT_POSITION_OPENED",
    "ExecutionCommand",
    "ExecutionContext",
    "ExecutionEvent",
    "ExecutionClientFactory",
    "ExecutionClientRegistry",
    "ExecutionEngine",
    "ExecutionFill",
    "ExecutionHealth",
    "ExecutionMetrics",
    "ExecutionMode",
    "ExecutionOrder",
    "ExecutionPipeline",
    "ExecutionReport",
    "ExecutionRouter",
    "ExecutionScheduler",
    "ExecutionSession",
    "ExecutionState",
    "ExecutionStateMachine",
    "ExecutionValidator",
    "IllegalStateTransition",
    "LiveExecutionClient",
    "OrderCommandType",
    "OrderManager",
    "PaperExecutionClient",
    "PositionManager",
    "PositionRecord",
    "SandboxExecutionClient",
]
