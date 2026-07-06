"""SQLAlchemy ORM table definitions (mapped to PostgreSQL).

Follows the "mapping table" approach rather than the
declarative base pattern for cleaner domain/infra separation.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Index,
    JSON,
)
from sqlalchemy.types import DECIMAL
from sqlalchemy.dialects.postgresql import UUID, JSONB

from crypto_trader.infrastructure.database.engine import metadata

# ── Market Context ─────────────────────────────────────────────

exchange_table = metadata.tables.get("exchanges")
if exchange_table is None:
    exchange_table = __import__("sqlalchemy").Table(
        "exchanges",
        metadata,
        Column("id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        Column("name", String(64), nullable=False, unique=True),
        Column("exchange_type", String(32), nullable=False),
        Column("is_testnet", Boolean, default=True),
        Column("is_active", Boolean, default=True),
        Column("rate_limit", Integer, default=1200),
        Column("created_at", DateTime(timezone=True), default=datetime.utcnow),
        schema="crypto_trader",
    )

symbol_table = metadata.tables.get("symbols")
if symbol_table is None:
    symbol_table = __import__("sqlalchemy").Table(
        "symbols",
        metadata,
        Column("id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        Column("exchange_id", UUID(as_uuid=True), ForeignKey("crypto_trader.exchanges.id"), nullable=False),
        Column("code", String(32), nullable=False),
        Column("base_asset", String(16), nullable=False),
        Column("quote_asset", String(16), nullable=False),
        Column("price_precision", Integer, default=8),
        Column("quantity_precision", Integer, default=8),
        Column("min_quantity", DECIMAL(precision=32, scale=8), default=0),
        Column("max_quantity", DECIMAL(precision=32, scale=8), default=0),
        Column("min_notional", DECIMAL(precision=32, scale=8), default=0),
        Column("is_active", Boolean, default=True),
        Column("status", String(32), default="TRADING"),
        Column("created_at", DateTime(timezone=True), default=datetime.utcnow),
        Column("updated_at", DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow),
        UniqueConstraint("exchange_id", "code", name="uq_symbol_exchange_code"),
        Index("ix_symbol_code", "code"),
        Index("ix_symbol_active", "is_active"),
        schema="crypto_trader",
    )

# ── Trading Context ────────────────────────────────────────────

order_table = metadata.tables.get("orders")
if order_table is None:
    order_table = __import__("sqlalchemy").Table(
        "orders",
        metadata,
        Column("id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        Column("exchange_order_id", String(128), nullable=True),
        Column("symbol", String(32), nullable=False),
        Column("exchange", String(32), nullable=False),
        Column("side", String(8), nullable=False),
        Column("order_type", String(32), nullable=False),
        Column("quantity", DECIMAL(precision=32, scale=8), nullable=False),
        Column("filled_quantity", DECIMAL(precision=32, scale=8), default=0),
        Column("price", DECIMAL(precision=32, scale=8), nullable=True),
        Column("stop_price", DECIMAL(precision=32, scale=8), nullable=True),
        Column("time_in_force", String(8), default="GTC"),
        Column("status", String(32), default="PENDING"),
        Column("client_order_id", String(128), nullable=True),
        Column("strategy_id", UUID(as_uuid=True), nullable=True),
        Column("commission", DECIMAL(precision=32, scale=8), default=0),
        Column("commission_asset", String(16), default=""),
        Column("reason", Text, nullable=True),
        Column("created_at", DateTime(timezone=True), default=datetime.utcnow),
        Column("updated_at", DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow),
        Column("filled_at", DateTime(timezone=True), nullable=True),
        Column("cancelled_at", DateTime(timezone=True), nullable=True),
        Index("ix_order_symbol", "symbol"),
        Index("ix_order_status", "status"),
        Index("ix_order_exchange_id", "exchange_order_id"),
        Index("ix_order_strategy", "strategy_id"),
        Index("ix_order_created", "created_at"),
        schema="crypto_trader",
    )

position_table = metadata.tables.get("positions")
if position_table is None:
    position_table = __import__("sqlalchemy").Table(
        "positions",
        metadata,
        Column("id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        Column("symbol", String(32), nullable=False),
        Column("exchange", String(32), nullable=False),
        Column("side", String(8), nullable=False),
        Column("status", String(16), default="OPEN"),
        Column("quantity", DECIMAL(precision=32, scale=8), nullable=False),
        Column("entry_price", DECIMAL(precision=32, scale=8), nullable=False),
        Column("current_price", DECIMAL(precision=32, scale=8), nullable=False),
        Column("liquidation_price", DECIMAL(precision=32, scale=8), default=0),
        Column("realized_pnl", DECIMAL(precision=32, scale=8), default=0),
        Column("unrealized_pnl", DECIMAL(precision=32, scale=8), default=0),
        Column("margin_used", DECIMAL(precision=32, scale=8), default=0),
        Column("leverage", Integer, default=1),
        Column("strategy_id", UUID(as_uuid=True), nullable=True),
        Column("opened_at", DateTime(timezone=True), default=datetime.utcnow),
        Column("closed_at", DateTime(timezone=True), nullable=True),
        Column("updated_at", DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow),
        Index("ix_position_symbol", "symbol"),
        Index("ix_position_status", "status"),
        Index("ix_position_strategy", "strategy_id"),
        schema="crypto_trader",
    )

strategy_table = metadata.tables.get("strategies")
if strategy_table is None:
    strategy_table = __import__("sqlalchemy").Table(
        "strategies",
        metadata,
        Column("id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        Column("name", String(128), nullable=False),
        Column("description", Text, default=""),
        Column("strategy_type", String(32), nullable=False),
        Column("status", String(16), default="DRAFT"),
        Column("symbols", JSONB, default=list),
        Column("exchange", String(32), nullable=False),
        Column("config", JSONB, default=dict),
        Column("parameters", JSONB, default=dict),
        Column("total_trades", Integer, default=0),
        Column("winning_trades", Integer, default=0),
        Column("total_pnl", DECIMAL(precision=32, scale=8), default=0),
        Column("max_drawdown", DECIMAL(precision=32, scale=8), default=0),
        Column("started_at", DateTime(timezone=True), nullable=True),
        Column("stopped_at", DateTime(timezone=True), nullable=True),
        Column("created_at", DateTime(timezone=True), default=datetime.utcnow),
        Column("updated_at", DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow),
        Index("ix_strategy_type", "strategy_type"),
        Index("ix_strategy_status", "status"),
        schema="crypto_trader",
    )

trade_table = metadata.tables.get("trades")
if trade_table is None:
    trade_table = __import__("sqlalchemy").Table(
        "trades",
        metadata,
        Column("id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        Column("order_id", UUID(as_uuid=True), ForeignKey("crypto_trader.orders.id"), nullable=False),
        Column("symbol", String(32), nullable=False),
        Column("exchange", String(32), nullable=False),
        Column("side", String(8), nullable=False),
        Column("price", DECIMAL(precision=32, scale=8), nullable=False),
        Column("quantity", DECIMAL(precision=32, scale=8), nullable=False),
        Column("commission", DECIMAL(precision=32, scale=8), default=0),
        Column("commission_asset", String(16), default=""),
        Column("execution_id", String(128), nullable=True),
        Column("trade_time", DateTime(timezone=True), default=datetime.utcnow),
        Index("ix_trade_order", "order_id"),
        Index("ix_trade_symbol", "symbol"),
        Index("ix_trade_time", "trade_time"),
        schema="crypto_trader",
    )

# ── Portfolio Context ──────────────────────────────────────────

portfolio_table = metadata.tables.get("portfolios")
if portfolio_table is None:
    portfolio_table = __import__("sqlalchemy").Table(
        "portfolios",
        metadata,
        Column("id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        Column("name", String(128), nullable=False),
        Column("owner_id", UUID(as_uuid=True), nullable=False),
        Column("total_equity", DECIMAL(precision=32, scale=8), default=0),
        Column("free_collateral", DECIMAL(precision=32, scale=8), default=0),
        Column("total_margin_used", DECIMAL(precision=32, scale=8), default=0),
        Column("allocation_type", String(32), default="EQUAL_WEIGHT"),
        Column("risk_tier", String(32), default="MODERATE"),
        Column("is_active", Boolean, default=True),
        Column("created_at", DateTime(timezone=True), default=datetime.utcnow),
        Column("updated_at", DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow),
        Index("ix_portfolio_owner", "owner_id"),
        schema="crypto_trader",
    )

balance_table = metadata.tables.get("balances")
if balance_table is None:
    balance_table = __import__("sqlalchemy").Table(
        "balances",
        metadata,
        Column("id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        Column("portfolio_id", UUID(as_uuid=True), ForeignKey("crypto_trader.portfolios.id"), nullable=False),
        Column("asset", String(16), nullable=False),
        Column("free", DECIMAL(precision=32, scale=8), default=0),
        Column("locked", DECIMAL(precision=32, scale=8), default=0),
        Column("total", DECIMAL(precision=32, scale=8), default=0),
        Column("usd_value", DECIMAL(precision=32, scale=8), default=0),
        Column("updated_at", DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow),
        UniqueConstraint("portfolio_id", "asset", name="uq_balance_portfolio_asset"),
        schema="crypto_trader",
    )

# ── Account Context ────────────────────────────────────────────

user_table = metadata.tables.get("users")
if user_table is None:
    user_table = __import__("sqlalchemy").Table(
        "users",
        metadata,
        Column("id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        Column("username", String(64), nullable=False, unique=True),
        Column("email", String(255), nullable=False, unique=True),
        Column("is_active", Boolean, default=True),
        Column("settings", JSONB, default=dict),
        Column("created_at", DateTime(timezone=True), default=datetime.utcnow),
        Column("updated_at", DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow),
        Column("last_login_at", DateTime(timezone=True), nullable=True),
        Index("ix_user_email", "email"),
        schema="crypto_trader",
    )

api_credential_table = metadata.tables.get("api_credentials")
if api_credential_table is None:
    api_credential_table = __import__("sqlalchemy").Table(
        "api_credentials",
        metadata,
        Column("id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        Column("user_id", UUID(as_uuid=True), ForeignKey("crypto_trader.users.id"), nullable=False),
        Column("exchange", String(32), nullable=False),
        Column("api_key_encrypted", Text, nullable=False),
        Column("api_secret_encrypted", Text, nullable=False),
        Column("passphrase_encrypted", Text, nullable=True),
        Column("label", String(128), default=""),
        Column("permissions", JSONB, default=list),
        Column("is_active", Boolean, default=True),
        Column("last_used_at", DateTime(timezone=True), nullable=True),
        Column("created_at", DateTime(timezone=True), default=datetime.utcnow),
        Column("updated_at", DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow),
        Index("ix_credential_user", "user_id"),
        Index("ix_credential_exchange", "exchange"),
        schema="crypto_trader",
    )

exchange_connection_table = metadata.tables.get("exchange_connections")
if exchange_connection_table is None:
    exchange_connection_table = __import__("sqlalchemy").Table(
        "exchange_connections",
        metadata,
        Column("id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        Column("credential_id", UUID(as_uuid=True), ForeignKey("crypto_trader.api_credentials.id"), nullable=False),
        Column("exchange", String(32), nullable=False),
        Column("status", String(32), default="DISCONNECTED"),
        Column("is_testnet", Boolean, default=True),
        Column("last_heartbeat", DateTime(timezone=True), nullable=True),
        Column("error_message", Text, nullable=True),
        Column("rate_limit_remaining", Integer, default=1200),
        Column("rate_limit_reset_at", DateTime(timezone=True), nullable=True),
        Column("connected_at", DateTime(timezone=True), nullable=True),
        Column("created_at", DateTime(timezone=True), default=datetime.utcnow),
        Column("updated_at", DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow),
        schema="crypto_trader",
    )

# ── Event Store ────────────────────────────────────────────────

domain_event_table = metadata.tables.get("domain_events")
if domain_event_table is None:
    domain_event_table = __import__("sqlalchemy").Table(
        "domain_events",
        metadata,
        Column("id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        Column("event_type", String(128), nullable=False),
        Column("aggregate_id", String(64), nullable=True),
        Column("event_data", JSONB, nullable=False),
        Column("occurred_at", DateTime(timezone=True), default=datetime.utcnow),
        Column("processed", Boolean, default=False),
        Column("processed_at", DateTime(timezone=True), nullable=True),
        Index("ix_event_type", "event_type"),
        Index("ix_event_aggregate", "aggregate_id"),
        Index("ix_event_unprocessed", "processed"),
        schema="crypto_trader",
    )
