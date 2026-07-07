"""Trading Node — top-level orchestration layer.

Coordinates the full trading lifecycle: market data -> indicators ->
strategy -> risk -> execution -> portfolio.
"""

from __future__ import annotations

from crypto_trader.application.node.base import (
    EnvironmentMode,
    NodeConfiguration,
    NodeContext,
    NodeState,
)
from crypto_trader.application.node.engine import TradingNode
from crypto_trader.application.node.health_monitor import HealthMonitor
from crypto_trader.application.node.heartbeat import HeartbeatMonitor
from crypto_trader.application.node.kernel import TradingKernel
from crypto_trader.application.node.node_lifecycle import NodeLifecycle
from crypto_trader.application.node.node_state import (
    NodeStateMachine,
)
from crypto_trader.application.node.node_supervisor import NodeSupervisor
from crypto_trader.application.node.recovery_manager import RecoveryManager
from crypto_trader.application.node.session_manager import SessionManager

__all__ = [
    "EnvironmentMode",
    "HealthMonitor",
    "HeartbeatMonitor",
    "NodeConfiguration",
    "NodeContext",
    "NodeLifecycle",
    "NodeState",
    "NodeStateMachine",
    "NodeSupervisor",
    "RecoveryManager",
    "SessionManager",
    "TradingKernel",
    "TradingNode",
]
