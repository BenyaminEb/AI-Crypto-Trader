"""Monitoring subsystem — Phase 9.

Health checks, metrics collection, alerting, circuit breakers,
kill switch, watchdog, resource monitors, and recovery supervision.
"""
from __future__ import annotations

from crypto_trader.application.monitoring.alert_manager import AlertManager
from crypto_trader.application.monitoring.base import (
    Alert,
    HealthStatus,
    PerformanceSnapshot,
)
from crypto_trader.application.monitoring.circuit_breaker import (
    CircuitBreaker,
    CircuitState,
)
from crypto_trader.application.monitoring.dashboard_backend import (
    SystemDashboardBackend,
)
from crypto_trader.application.monitoring.health_collector import (
    HealthCollector,
)
from crypto_trader.application.monitoring.kill_switch import KillSwitch
from crypto_trader.application.monitoring.metrics_collector import (
    MetricsCollector,
)
from crypto_trader.application.monitoring.monitors import (
    CPUMonitor,
    EventMonitor,
    LatencyMonitor,
    MemoryMonitor,
    QueueMonitor,
)
from crypto_trader.application.monitoring.recovery_supervisor import (
    RecoverySupervisor,
)
from crypto_trader.application.monitoring.watchdog import Watchdog

__all__ = [
    "Alert",
    "AlertManager",
    "CircuitBreaker",
    "CircuitState",
    "CPUMonitor",
    "EventMonitor",
    "HealthCollector",
    "HealthStatus",
    "KillSwitch",
    "LatencyMonitor",
    "MemoryMonitor",
    "MetricsCollector",
    "PerformanceSnapshot",
    "QueueMonitor",
    "RecoverySupervisor",
    "SystemDashboardBackend",
    "Watchdog",
]
