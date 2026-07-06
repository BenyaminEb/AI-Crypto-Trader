# ROADMAP.md — AI-Crypto-Trader Development Roadmap

> Ten-phase development plan from core infrastructure to production deployment.
> Each phase delivers independently testable, deployable value.

---

## Phase 1 — Core Infrastructure

**Status:** ✅ COMPLETE

### Goals

- Establish the foundational DDD + Clean Architecture codebase
- Build the async PostgreSQL + Redis infrastructure layer
- Create the application factory, DI container, and configuration system
- Implement health checks and logging

### Deliverables

- [x] Poetry project with all dependencies (`pyproject.toml`)
- [x] Docker + Docker Compose for PostgreSQL 16, Redis 7, API server, worker
- [x] FastAPI application factory with CORS, middleware, exception handlers
- [x] SQLAlchemy 2.0 async engine with connection pooling and retry logic
- [x] Redis client with connection management and cache helpers
- [x] Domain-Driven Design base classes (`EntityId`, `ValueObject`, `DomainEvent`, `AggregateRoot`, `Repository`, `UnitOfWork`)
- [x] Domain exceptions hierarchy (`DomainError`, `EntityNotFoundError`, etc.)
- [x] Application layer base classes (`UseCase`, `ApplicationService`, `UseCaseResult`, `DTO`)
- [x] Structured logging (JSON for production, console for development)
- [x] Settings management via `pydantic-settings` + `.env`
- [x] Alembic async migrations
- [x] Makefile with common commands
- [x] Docker multi-stage build (development + production)
- [x] `.editorconfig`, `.gitignore`, `.dockerignore`, `.pre-commit-config.yaml`
- [x] GitHub Actions CI pipeline (lint → test → build)
- [x] 67 unit tests passing, 59%+ code coverage
- [x] Project documentation (`README.md`, `AGENTS.md`, `ARCHITECTURE.md`, `ROADMAP.md`, `PRODUCT.md`)

### Exit Criteria

- [x] `poetry install` completes without errors
- [x] `make test` runs all 67 unit tests — all passing
- [x] `poetry run python -c "from crypto_trader.main import app"` loads successfully
- [x] Docker images build without errors
- [x] CI pipeline passes on GitHub Actions

---

## Phase 2 — Exchange Gateway

**Status:** ✅ COMPLETE

### Goals

- Implement concrete exchange adapters for all target exchanges
- Build the exchange registry and discovery mechanism
- Create standard authentication and rate limiting
- Implement all market data REST endpoints

### Deliverables

- [x] `plugins/exchanges/toobit/adapter.py` — mock adapter (full interface)
- [x] `plugins/exchanges/ourbit/adapter.py` — mock adapter (full interface)
- [x] `plugins/exchanges/bitunix/adapter.py` — mock adapter (full interface)
- [x] `plugins/exchanges/mexc/adapter.py` — mock adapter (full interface)
- [x] `plugins/exchanges/lbank/adapter.py` — mock adapter (full interface)
- [x] `plugins/exchanges/kcex/adapter.py` — mock adapter (full interface)
- [x] Exchange registry (`infrastructure/exchange/registry.py`) — auto-discovery of adapters
- [x] Rate limiter per exchange (check_rate_limit method on every adapter)
- [x] API key configuration via environment variables (all 6 exchanges)
- [x] Connection health monitoring (connect/disconnect lifecycle with state tracking)
- [x] Unit test suite — 40+ tests covering DTOs, registry, factory, plugin loader, and full interface compliance for all 6 adapters

### Exit Criteria

- [x] All 6 exchange adapters pass the standard conformance test suite
- [x] Each adapter can fetch ticker, order book, and symbols
- [x] Each adapter can place, cancel, and query orders (mock)
- [x] Each adapter can fetch balances
- [x] Rate limiting is exposed via check_rate_limit method
- [x] Connection lifecycle is managed via connect/disconnect pattern

---

## Phase 3 — Market Data Pipeline

**Status:** 🔜 PLANNED

### Goals

- Build real-time market data ingestion from WebSocket streams
- Store ticker, order book, and candlestick data in PostgreSQL + Redis
- Expose market data through REST API and WebSocket
- Implement data normalization and validation

### Deliverables

- [ ] WebSocket market data consumer service
- [ ] Order book management (depth tracking, diff streams, snapshots)
- [ ] Candlestick aggregator (stream trades → OHLCV at multiple intervals)
- [ ] Redis-based price cache with configurable TTL
- [ ] PostgreSQL time-series storage for historical data
- [ ] WebSocket endpoint (`/ws`) for real-time streaming to clients
- [ ] Channel-based subscription management
- [ ] Heartbeat mechanism for connection health
- [ ] Rate-limited data broadcasting
- [ ] Data validation pipeline (reject malformed data)

### Exit Criteria

- [ ] Real-time ticker data streams from at least 3 exchanges simultaneously
- [ ] Order book snapshots update within 500ms of exchange update
- [ ] Candlestick aggregation works at 1m, 5m, 15m, 1h, 4h, 1d intervals
- [ ] Redis cache hit rate > 95% for frequently requested symbols
- [ ] WebSocket clients receive updates within 200ms of ingestion
- [ ] All market data APIs respond < 100ms (cached) or < 500ms (fresh)

---

## Phase 4 — Paper Trading Engine

**Status:** 🔜 PLANNED

### Goals

- Build a simulated exchange environment for testing strategies
- Execute orders against real-time market data without real capital
- Track virtual portfolio performance
- Provide identical API surface as live trading

### Deliverables

- [ ] Virtual order book that mirrors real exchange but with simulated fills
- [ ] Order fill simulator (configurable slippage, latency, partial fills)
- [ ] Virtual portfolio with balance tracking
- [ ] Paper trading account management
- [ ] Paper trading order API (identical to live, different prefix)
- [ ] Paper trading WebSocket events
- [ ] Performance reporting (PnL, win rate, Sharpe, drawdown)
- [ ] Reset/restart capability for paper trading accounts

### Exit Criteria

- [ ] Paper trading orders fill realistically against live market data
- [ ] Virtual balances track correctly across 1000+ trades
- [ ] Paper trading API surface matches live trading API exactly
- [ ] Portfolio reports show accurate P&L calculations
- [ ] A strategy can run on paper trading with zero code changes to switch to live

---

## Phase 5 — Backtesting Engine

**Status:** 🔜 PLANNED

### Goals

- Replay historical data to evaluate strategy performance
- Generate comprehensive performance reports
- Support parameter optimization

### Deliverables

- [ ] Historical data loader (database → backtest engine)
- [ ] Order fill simulator with configurable parameters
- [ ] Fee model (maker/taker, exchange-specific)
- [ ] Slippage model (fixed percentage or volume-based)
- [ ] Performance metrics calculator:
  - Sharpe ratio, Sortino ratio, Calmar ratio
  - CAGR, total return, max drawdown
  - Win rate, profit factor, expectancy
  - Win/loss ratio, average trade duration
- [ ] Equity curve generation
- [ ] Trade journal export (CSV, JSON)
- [ ] Parameter optimization (grid search)
- [ ] Backtest report HTML generator
- [ ] REST API for running backtests

### Exit Criteria

- [ ] Backtest engine processes 1 year of 1m data in < 60 seconds
- [ ] Fill simulation accuracy matches exchange fills within 0.1%
- [ ] Performance metrics match known reference implementations
- [ ] Parameter optimization completes 1000 combinations in < 30 minutes
- [ ] Backtest reports are reproducible (same data → same results)

---

## Phase 6 — Strategy Engine

**Status:** 🔜 PLANNED

### Goals

- Build a flexible strategy execution framework
- Support multiple strategy types
- Enable strategy lifecycle management
- Integrate with paper trading and live trading

### Deliverables

- [ ] Strategy base class with lifecycle hooks:
  - `on_start()`, `on_stop()`, `on_tick()`, `on_order_book()`
  - `on_fill()`, `on_candle()`, `on_timer()`
- [ ] Built-in strategy templates:
  - Simple moving average crossover
  - RSI mean reversion
  - Grid trading
  - Dollar-cost averaging
- [ ] Strategy configuration system (parameters, symbols, timeframes)
- [ ] Strategy scheduler (cron-based or interval-based execution)
- [ ] Strategy error handling and recovery
- [ ] Strategy metrics tracking
- [ ] Strategy import/export (JSON configuration)
- [ ] Strategy backtesting integration
- [ ] Strategy paper trading integration
- [ ] Strategy live trading mode

### Exit Criteria

- [ ] 4 built-in strategies execute correctly in backtest and paper trading
- [ ] Custom strategy can be written with < 50 lines of code
- [ ] Strategy can be configured entirely via API (no code changes)
- [ ] Strategy error does not crash the engine
- [ ] Strategy metrics update in real-time during paper trading

---

## Phase 7 — Risk Management

**Status:** 🔜 PLANNED

### Goals

- Implement comprehensive risk monitoring and enforcement
- Prevent catastrophic losses through automated safeguards
- Integrate risk checks at every entry and exit point

### Deliverables

- [ ] Position sizing calculator (fixed, percent, Kelly criterion)
- [ ] Maximum drawdown limiter (pause trading on threshold breach)
- [ ] Daily loss limit (hard stop per day/per strategy)
- [ ] Maximum position count limiter
- [ ] Maximum exposure per symbol/exchange
- [ ] Leverage and margin usage monitor
- [ ] Liquidation price monitor and early warning
- [ ] Risk threshold configuration (per strategy, per portfolio, global)
- [ ] Automatic position reduction on risk breach
- [ ] Risk audit log (all risk events stored immutably)
- [ ] Alert system (email, Telegram, WebSocket push)

### Exit Criteria

- [ ] All risk checks execute in < 10ms
- [ ] Risk breach triggers automatic mitigation within 1 second
- [ ] Risk audit log captures every check and decision
- [ ] Multiple risk tiers configurable per account
- [ ] Risk system survives a simulated flash crash without data loss

---

## Phase 8 — Portfolio Management

**Status:** 🔜 PLANNED

### Goals

- Complete the portfolio context with full balance tracking
- Implement allocation management and rebalancing
- Provide comprehensive P&L reporting

### Deliverables

- [ ] Real-time balance synchronization across all exchanges
- [ ] Portfolio equity tracking (historical snapshots)
- [ ] Asset allocation management with target percentages
- [ ] Automatic rebalancing triggers
- [ ] P&L calculation engine (realized + unrealized)
- [ ] Multi-currency support with USD conversion
- [ ] Performance reports (daily, weekly, monthly, yearly)
- [ ] Tax lot accounting (FIFO, LIFO, specific identification)
- [ ] Portfolio risk metrics (VaR, correlation, beta)
- [ ] Portfolio analytics dashboard data API

### Exit Criteria

- [ ] Balance synchronization across 6 exchanges in < 5 seconds
- [ ] Portfolio equity tracked with 1-minute granularity
- [ ] Rebalancing executes correctly for equal-weight and market-cap strategies
- [ ] P&L calculations match exchange-reported figures within 0.01%
- [ ] Tax lot accounting produces correct cost basis for 10000+ trades

---

## Phase 9 — AI Decision Layer

**Status:** 🔜 PLANNED

### Goals

- Integrate machine learning for trading signal generation
- Build feature engineering pipeline
- Implement model serving infrastructure
- Combine multiple AI signals into ensemble decisions

### Deliverables

- [ ] Feature engineering pipeline:
  - Technical indicators (SMA, EMA, RSI, MACD, Bollinger, Ichimoku)
  - Market microstructure features (spread, depth imbalance, order flow)
  - Alternative data sources (funding rates, open interest, social sentiment)
- [ ] ML model serving infrastructure:
  - Model registry with versioning
  - ONNX or TorchScript model serving
  - Batch inference for backtesting
  - Real-time inference for live trading
- [ ] Pre-trained models:
  - Price direction prediction (classification)
  - Volatility prediction (regression)
  - Anomaly detection for market manipulation
- [ ] Signal combination engine (ensemble of models)
- [ ] Signal quality tracking (prediction vs. actual)
- [ ] Model retraining pipeline (scheduled, on-demand)
- [ ] AI strategy that uses ML signals for order placement
- [ ] AI model performance dashboard

### Exit Criteria

- [ ] Feature pipeline computes 100+ features per symbol in < 50ms
- [ ] Real-time inference latency < 100ms (model + feature computation)
- [ ] At least one model achieves > 55% accuracy on out-of-sample data
- [ ] Ensemble signal outperforms any single model
- [ ] Signal quality tracking shows significant p-value (< 0.05)

---

## Phase 10 — Production Deployment

**Status:** 🔜 PLANNED

### Goals

- Harden all systems for 24/7 production operation
- Implement monitoring, alerting, and observability
- Container orchestration with Kubernetes
- Disaster recovery and business continuity

### Deliverables

- [ ] Kubernetes manifests (deployments, services, configmaps, secrets)
- [ ] Helm chart for the full stack
- [ ] Horizontal pod autoscaling (HPA) for API and workers
- [ ] Prometheus metrics endpoint
- [ ] Grafana dashboards (system, trading, risk)
- [ ] Sentry error tracking integration
- [ ] Structured logging with log aggregation (Loki/Elasticsearch)
- [ ] Distributed tracing (OpenTelemetry)
- [ ] Database backup and restoration automation
- [ ] Disaster recovery playbook (RTO < 1 hour, RPO < 5 minutes)
- [ ] SSL/TLS termination (Let's Encrypt via cert-manager)
- [ ] API authentication (JWT or OAuth2)
- [ ] Rate limiting at API gateway level
- [ ] Penetration testing and security audit
- [ ] Load testing (1000+ concurrent users, 10000+ orders/minute)
- [ ] Chaos engineering experiments
- [ ] Runbook for common operational scenarios
- [ ] Post-mortem template for incident analysis

### Exit Criteria

- [ ] 99.9% uptime over 30-day observation period
- [ ] API p99 latency < 200ms under normal load
- [ ] Order placement p99 latency < 1s (including exchange latency)
- [ ] All alerts fire within 1 minute of threshold breach
- [ ] Database recovery tested and verified (RTO achieved)
- [ ] Load test passes with 0 errors at target throughput
- [ ] Security audit passes with no critical findings
- [ ] Runbook covers top 10 failure scenarios
