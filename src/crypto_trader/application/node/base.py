"""Node domain — configuration, context, enums.

Defines the core types for the trading node: environment modes,
node states, configuration, and runtime context.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum


class EnvironmentMode(str, Enum):
    """Which environment the node operates in."""

    BACKTEST = "backtest"
    PAPER = "paper"
    SANDBOX = "sandbox"
    LIVE = "live"


class NodeState(str, Enum):
    """Lifecycle states for the trading node."""

    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    ERROR = "error"
    RECOVERING = "recovering"


@dataclass(frozen=True)
class NodeConfiguration:
    """Immutable configuration for a trading node instance."""

    node_id: str
    environment: EnvironmentMode
    exchange: str
    symbols: tuple[str, ...]
    timeframes: tuple[str, ...]
    strategies: tuple[str, ...]
    initial_capital: Decimal = Decimal("100000")
    max_concurrent_tasks: int = 10
    heartbeat_interval_seconds: float = 5.0
    health_check_interval_seconds: float = 30.0
    reconciliation_interval_seconds: float = 60.0
    max_order_retries: int = 3


@dataclass
class NodeContext:
    """Mutable runtime context for the trading node.

    Updated as the node processes signals, submits orders,
    and encounters errors.
    """

    node_id: str
    environment: EnvironmentMode
    state: NodeState = NodeState.STOPPED
    started_at: datetime | None = None
    stopped_at: datetime | None = None
    total_signals_processed: int = 0
    total_orders_submitted: int = 0
    total_errors: int = 0
    uptime_seconds: float = 0.0
