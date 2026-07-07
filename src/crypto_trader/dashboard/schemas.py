"""Pydantic schemas for dashboard API responses."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from pydantic import BaseModel


class HealthResponse(BaseModel):
    runtime_running: bool = False
    runtime_paused: bool = False
    environment: str = ""
    uptime_seconds: float = 0.0
    healthy: bool = False
    components: dict[str, Any] = {}
    unhealthy: list[str] = []


class RuntimeStatusResponse(BaseModel):
    running: bool = False
    paused: bool = False
    environment: str = ""
    symbols: list[str] = []
    exchanges: list[str] = []
    uptime_seconds: float = 0.0
    total_ticks: int = 0
    events_processed: int = 0
    signals_generated: int = 0
    trades_executed: int = 0
    trades_rejected: int = 0
    error_count: int = 0
    healthy: bool = False


class ExecutionStatusResponse(BaseModel):
    order_count: int = 0
    fill_count: int = 0
    open_positions: int = 0
    session_count: int = 0
    metrics: dict[str, Any] = {}


class StrategyItem(BaseModel):
    name: str = ""
    description: str = ""
    timeframe: str = ""
    class_name: str = ""


class PositionItem(BaseModel):
    symbol: str = ""
    exchange: str = ""
    side: str = ""
    quantity: str = "0"
    average_price: str = "0"
    realized_pnl: str = "0"
    unrealized_pnl: str = "0"
    open_time: str = ""


class OrderItem(BaseModel):
    order_id: str = ""
    symbol: str = ""
    side: str = ""
    quantity: str = "0"
    price: str = "N/A"
    state: str = ""
    filled_quantity: str = "0"
    created_at: str = ""


class LogItem(BaseModel):
    timestamp: str = ""
    level: str = ""
    message: str = ""


class PortfolioSnapshotResponse(BaseModel):
    total_equity: str = "0"
    free_balance: str = "0"
    used_margin: str = "0"
    unrealized_pnl: str = "0"
    realized_pnl: str = "0"
    daily_return: str = "0"


class RiskStatusResponse(BaseModel):
    exposure: str = "0"
    drawdown: str = "0"
    limits: str = "not set"


class IndicatorItem(BaseModel):
    name: str = ""
    description: str = ""
    params: dict[str, Any] = {}


class MarketSnapshotResponse(BaseModel):
    symbols: dict[str, Any] = {}
