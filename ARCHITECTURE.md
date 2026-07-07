# ARCHITECTURE.md — AI-Crypto-Trader Platform Architecture

> Production-grade, event-driven, domain-driven crypto trading platform.
> Python 3.12 · FastAPI · Async · PostgreSQL · Redis · SQLAlchemy 2.0

---

## High-Level Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                            INTERFACES LAYER                                 │
│                                                                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌───────────────┐  │
│  │   REST API   │  │  WebSocket   │  │   CLI/Term   │  │  Scheduler /  │  │
│  │  (FastAPI)   │  │  Streaming   │  │   Commands   │  │    Workers    │  │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  │  (APScheduler)│  │
│         │                 │                  │          └──────┬────────┘  │
│         └─────────────────┼──────────────────┼─────────────────┘           │
│                           │                  │                             │
├───────────────────────────┼──────────────────┼─────────────────────────────┤
│                    APPLICATION LAYER (Use Cases)                           │
│                                                                            │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │  MarketService  │  TradingService  │  PortfolioService  │  Account  │  │
│  │  Query/Service  │  Query/Command   │  Query/Command     │  Service  │  │
│  │  Data Health    │  Paper Trading   │  Engine            │           │  │
│  │                 │  Strategy Engine │  Metrics           │           │  │
│  │                 │  Risk Engine     │  Performance       │           │  │
│  │                 │  Indicator Eng.  │  Allocation        │           │  │
│  │                 │  Backtesting     │                    │           │  │
│  │                 │  Replay          │                    │           │  │
│  │                 │  Optimization    │                    │           │  │
│  │                 │  Walk Forward    │                    │           │  │
│  │                 │  Forward Test    │                    │           │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                            │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │              UseCaseResult[T] · DTO · ApplicationService              │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
├───────────────────────────┬───────────────────────────────────────────────┤
│                    DOMAIN LAYER (DDD)                                      │
│                                                                            │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐     │
│  │   MARKET     │ │   TRADING    │ │  PORTFOLIO   │ │   ACCOUNT    │     │
│  │  Context     │ │  Context     │ │   Context    │ │   Context    │     │
│  │              │ │              │ │              │ │              │     │
│  │ • Symbol     │ │ • Order      │ │ • Portfolio  │ │ • User       │     │
│  │ • Exchange   │ │ • Position   │ │ • Balance    │ │ • ApiCred    │     │
│  │ • OrderBook  │ │ • Strategy   │ │ • RiskPro    │ │ • Exchange   │     │
│  │ • Ticker     │ │ • Trade      │ │ • PnL        │ │   Connection │     │
│  │ • Candlestick│ │ • ExecReport │ │ • Allocation │ │ • Settings   │     │
│  │              │ │              │ │              │ │              │     │
│  │ Events:      │ │ Events:      │ │ Events:      │ │ Events:      │     │
│  │ PriceUpdated │ │ OrderPlaced  │ │ BalUpdated   │ │ ApiKeyCreated│     │
│  │ OrderBookUpd │ │ OrderFilled  │ │ Rebalanced   │ │ ConnEstab    │     │
│  │ SymbolAdded  │ │ PosOpened    │ │ RiskBreach   │ │ ConnLost     │     │
│  └──────┬───────┘ └──────┬───────┘ └──────┬───────┘ └──────┬───────┘     │
│         │                │                │                │             │
│         └────────────────┼────────────────┼────────────────┘             │
│                          │                │                               │
│         Domain Events ───┴────────────────┴──► EventPublisher             │
│                                                                            │
├───────────────────────────────────────────────────────────────────────────┤
│                         INFRASTRUCTURE LAYER                               │
│                                                                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌───────────────┐ │
│  │  PostgreSQL  │  │    Redis     │  │   Exchange   │  │   Event Bus   │ │
│  │  (SQLAlchm)  │  │   (Cache)    │  │   Adapters   │  │  (In-process  │ │
│  │              │  │              │  │              │  │   + Redis)    │ │
│  │ • 12 tables  │  │ • Rate lim   │  │ • Toobit     │  │               │ │
│  │ • UoW        │  │ • Session    │  │ • Ourbit     │  │ • Publisher   │ │
│  │ • Repos      │  │ • Pub/sub    │  │ • Bitunix    │  │ • Handlers    │ │
│  │ • Migrations │  │ • Cache      │  │ • MEXC       │  │ • Subscriber  │ │
│  └──────────────┘  └──────────────┘  │ • LBank      │  └───────────────┘ │
│                                       │ • KCEX       │                     │
│                                       │ • (Plugins)  │                     │
│                                       └──────────────┘                     │
└───────────────────────────────────────────────────────────────────────────┘
```

---

## Folder Architecture

```
AI-Crypto-Trader/
│
├── src/
│   └── crypto_trader/           # Main application package
│       │
│       ├── main.py              # ASGI entry point (uvicorn)
│       │
│       ├── api/                 # FastAPI HTTP + WebSocket layer
│       │   ├── app.py           # Application factory (create_app)
│       │   ├── lifespan.py      # Startup/shutdown lifecycle
│       │   ├── deps/
│       │   │   └── container.py # Dependency injection container
│       │   ├── middleware/
│       │   │   ├── error_handler.py      # Domain→HTTP exception mapping
│       │   │   └── logging_middleware.py # Request/response logging
│       │   ├── routes/
│       │   │   ├── health.py    # /health, /health/ready
│       │   │   ├── market.py    # /api/v1/market/*
│       │   │   ├── trading.py   # /api/v1/trading/*
│       │   │   ├── portfolio.py # /api/v1/portfolio/*
│       │   │   └── account.py   # /api/v1/account/*
│       │   └── websocket/
│       │       └── handler.py   # WebSocket connection manager
│       │
│       ├── application/         # Use cases / orchestration
│       │   ├── common.py        # DTO, UseCase, UseCaseResult, ApplicationService
│       │   ├── market/
│       │   │   ├── collector/   # Polling, scheduling, health
│       │   │   └── service/     # MarketDataService, MarketQueryService, MarketHistoryService, MarketDataHealth, MarketSnapshot
│       │   ├── paper_trading/   # PaperTradingEngine, OrderSimulator, ExecutionSimulator, PortfolioTracker, PositionManager
│       │   ├── execution/       # ExecutionEngine, OrderManager, PositionManager, ExecutionRouter, state machine, metrics, health, pipeline, scheduler (Phase 7)
│       │   ├── node/            # TradingNode, TradingKernel, NodeLifecycle, HeartbeatMonitor, HealthMonitor, RecoveryManager, NodeSupervisor (Phase 8)
│       │   ├── adapters/        # ExchangeExecutionClient (Toobit, Ourbit, Bitunix, MEXC, LBank, KCEX) — Phase 8.5
│       │   ├── monitoring/      # MetricsCollector, HealthCollector, AlertManager, CircuitBreaker, KillSwitch, Watchdog, monitors (Phase 9)
│       │   ├── operations/      # RateLimiter, ReconnectManager, RetryManager, DeadLetterQueue, ExecutionJournal, AuditLog, StartupRecovery (Phase 9.5)
│       │   ├── ai/              # BaseAIProvider, AIProviderRegistry, AIProviderFactory, InferenceEngine, PromptBuilder, FeatureExtractor, TradeMemory, dataset (Phase 10 — interfaces only)
│       │   ├── trading/
│       │   │   └── services.py  # TradingQueryService, TradingCommandService
│       │   ├── portfolio/
│       │   │   └── services.py  # PortfolioQueryService, PortfolioCommandService
│       │   └── account/
│       │       └── services.py  # AccountQueryService, AccountCommandService
│       │
│       ├── domain/              # DDD — the heart of the system
│       │   ├── __init__.py      # Re-exports: DomainEntity, DomainEvent, ValueObject, etc.
│       │   ├── common/          # Shared domain primitives
│       │   │   ├── base.py      # EntityId, ValueObject, DomainEvent, DomainEntity, AggregateRoot
│       │   │   ├── exceptions.py # DomainError, EntityNotFoundError, DomainValidationError
│       │   │   ├── repository.py # Repository[T, I], UnitOfWork (ports)
│       │   │   └── events.py    # IntegrationEvent, SystemEvent
│       │   ├── market/          # Market bounded context
│       │   │   ├── entities.py       # Symbol, Exchange, OrderBook, Ticker, Candlestick
│       │   │   ├── value_objects.py  # SymbolCode, Price, Volume, CandleInterval, ExchangeType
│       │   │   ├── events.py         # PriceUpdated, OrderBookUpdated, SymbolAdded, etc.
│       │   │   └── repository.py     # MarketRepository (port)
│       │   ├── trading/         # Trading bounded context
│       │   │   ├── entities.py       # Order, Position, Strategy, Trade, ExecutionReport
│       │   │   ├── value_objects.py  # OrderSide, OrderType, OrderStatus, PositionSide, etc.
│       │   │   ├── events.py         # OrderPlaced, OrderFilled, PositionOpened, etc.
│       │   │   └── repository.py     # TradingRepository (port)
│       │   ├── portfolio/       # Portfolio bounded context
│       │   │   ├── entities.py       # Portfolio, Balance, AssetHolding, RiskProfile, PnLSummary
│       │   │   ├── value_objects.py  # Money, Currency, RiskTier, AllocationType
│       │   │   ├── events.py         # BalanceUpdated, RiskThresholdBreached, etc.
│       │   │   └── repository.py     # PortfolioRepository (port)
│       │   ├── account/         # Account bounded context
│       │   │   ├── entities.py       # User, ApiCredential, ExchangeConnection, UserSettings
│       │   │   ├── value_objects.py  # CredentialPermission, ConnectionStatus, ApiKeyPermissions
│       │   │   ├── events.py         # ApiKeyCreated, ConnectionEstablished, etc.
│       │   │   └── repository.py     # AccountRepository (port)
│       │   └── events/          # Cross-context event re-exports
│       │       └── __init__.py
│       │
│       ├── infrastructure/      # Port implementations
│       │   ├── database/
│       │   │   ├── engine.py         # AsyncEngine, session factory, health check
│       │   │   ├── tables.py         # All 12 SQLAlchemy table definitions
│       │   │   ├── unit_of_work.py   # SqlAlchemyUnitOfWork
│       │   │   └── repositories/
│       │   │       ├── base.py               # Base CRUD repository
│       │   │       ├── market_repository.py  # MarketRepository impl
│       │   │       ├── trading_repository.py # TradingRepository impl
│       │   │       ├── portfolio_repository.py # PortfolioRepository impl
│       │   │       └── account_repository.py # AccountRepository impl
│       │   ├── cache/
│       │   │   └── redis_client.py  # Redis client, cache helpers, health check
│       │   ├── message_bus/
│       │   │   └── event_publisher.py   # In-process + Redis pub/sub publisher
│       │   ├── exchange/
│       │   │   ├── base.py           # BaseExchangeAdapter, request/response DTOs
│       │   │   └── registry.py       # ExchangeRegistry, ExchangeFactory, PluginLoader
│       │   ├── logging/
│       │   │   └── logger.py         # Structured logging (JSON/console)
│       │   └── serialization/       # Event/DTO serialization
│       │
│       └── config/
│           └── settings.py       # AppSettings (pydantic-settings, .env)
│
├── migrations/               # Alembic migrations
│   ├── env.py                # Async migration runner
│   ├── script.py.mako        # Migration template
│   └── versions/             # Migration files
│
├── tests/
│   ├── conftest.py           # Shared fixtures (entities, mocks)
│   ├── unit/                 # 760 unit tests
│   │   ├── domain/           # Entity, VO, event tests
│   │   ├── application/      # Service tests with mocked repos
│   │   ├── api/              # Route tests with TestClient
│   │   └── infrastructure/   # Event bus tests
│   └── integration/          # DB/Redis integration tests
│
├── docker/                   # Docker configs
│   ├── postgres/init/        # Schema initialization
│   └── redis/                # Redis configuration
│
├── .github/workflows/        # CI pipeline
├── scripts/                  # Dev/deploy scripts
│
├── Dockerfile                # Multi-stage build
├── docker-compose.yaml       # Full stack orchestration
├── pyproject.toml            # Dependencies, tool config
├── Makefile                  # Common commands
├── alembic.ini               # Migration config
└── tox.ini                   # Multi-env testing
```

---

## Domain Boundaries

### Market Context

**Owns:** Symbol definitions, exchange metadata, price feeds, order books, candlestick data.

**Key Entities:** `Symbol`, `Exchange`, `OrderBook`, `Ticker`, `Candlestick`

**Emitted Events:** `PriceUpdated`, `OrderBookUpdated`, `NewCandlestick`, `SymbolAdded`, `SymbolStatusChanged`

**API Endpoints:** `GET /api/v1/market/symbols`, `GET /api/v1/market/symbols/{code}`, `GET /api/v1/market/exchanges`

### Trading Context

**Owns:** Order lifecycle, position tracking, strategy definitions, trade execution records.

**Key Entities:** `Order`, `Position`, `Strategy`, `Trade`, `ExecutionReport`

**Emitted Events:** `OrderPlaced`, `OrderFilled`, `OrderCancelled`, `OrderRejected`, `PositionOpened`, `PositionClosed`, `PositionUpdated`, `StrategyStarted`, `StrategyStopped`, `TradeExecuted`

**API Endpoints:** `POST /api/v1/trading/orders`, `GET /api/v1/trading/orders`, `POST /{id}/cancel`, `GET /api/v1/trading/positions`, `POST /api/v1/trading/strategies`, `GET /api/v1/trading/strategies`, `POST /{id}/stop`

### Portfolio Context

**Owns:** Portfolio composition, asset balances, P&L calculations, risk metrics, allocation rules.

**Key Entities:** `Portfolio`, `Balance`, `AssetHolding`, `RiskProfile`, `PnLSummary`

**Emitted Events:** `BalanceUpdated`, `PortfolioRebalanced`, `RiskThresholdBreached`, `DailyPnLCalculated`

**API Endpoints:** `POST /api/v1/portfolio`, `GET /api/v1/portfolio`, `POST /{id}/balance`, `POST /{id}/risk-check`

### Account Context

**Owns:** User accounts, API credentials (encrypted), exchange connections, user settings.

**Key Entities:** `User`, `ApiCredential`, `ExchangeConnection`, `UserSettings`

**Emitted Events:** `ApiKeyCreated`, `ApiKeyRevoked`, `ConnectionEstablished`, `ConnectionLost`, `UserSettingsUpdated`

**API Endpoints:** `POST /api/v1/account/users`, `GET /users/{id}`, `POST /credentials`, `GET /users/{id}/credentials`, `POST /credentials/{id}/revoke`, `POST /connections`

---

## Event Flow

### Within a Single Transaction

```
1. Client calls API endpoint
2. Route handler calls ApplicationService
3. ApplicationService loads Aggregate via Repository
4. Aggregate method executes → records events via record_event()
5. ApplicationService calls UnitOfWork.commit()
6. UoW: commit database transaction
7. UoW: publish all recorded events via EventPublisher
8. EventPublisher dispatches to registered handlers
9. Handlers execute cross-context reactions
```

### Across Processes (Future)

```
1. OrderPlaced event published to Redis channel "events:OrderPlaced"
2. Worker processes subscribe to Redis channels
3. Event is deserialized and dispatched to handler
4. Handler loads its own aggregates via its own UoW
```

---

## Exchange Client Layer

### Purpose

The Exchange Client Layer is the **lowest** layer in the exchange
integration stack. It is responsible **only** for communicating with
exchange APIs — no business logic, no normalisation, no persistence.

Every method returns **raw exchange payloads** (dicts and lists).
Normalisation happens in the adapter layer above.

### Layering

```
┌──────────────────────────────────────────────────┐
│              Exchange Adapter Layer               │
│    (Normalisation. Business logic. DTO mapping)   │
│    plugins/exchanges/<name>/adapter.py            │
├──────────────────────────────────────────────────┤
│              Exchange Client Layer                │
│    (HTTP. Auth. Retry. Rate limiting. Raw JSON)   │
│    infrastructure/exchange/clients/               │
├──────────────────────────────────────────────────┤
│              Exchange API (Remote)                │
│    (REST / WebSocket endpoints)                   │
└──────────────────────────────────────────────────┘
```

### Package Structure

```
infrastructure/exchange/clients/
├── __init__.py          # Public API re-exports
├── base.py              # BaseExchangeClient (HTTP, retry, rate limiting)
├── config.py            # ExchangeClientConfig (per-exchange settings)
├── errors.py            # Error hierarchy (7 exception types)
├── registry.py          # ClientRegistry + ExchangeClientFactory
├── toobit.py            # ToobitClient
├── mexc.py              # MexcClient
├── bitunix.py           # BitunixClient
├── lbank.py             # LbankClient
├── kcex.py              # KcexClient
└── ourbit.py            # OurbitClient
```

### HTTP Infrastructure

All clients share the same HTTP infrastructure via ``BaseExchangeClient``:

- **Connection pooling:** ``httpx.AsyncClient`` with keep-alive (30s expiry),
  max 20 connections, 10 keep-alive connections.
- **Timeouts:** Configurable via ``ExchangeClientConfig.timeout`` (default 30s).
- **Retries:** Exponential backoff with jitter for transient failures (timeouts,
  network errors, 5xx). Max 3 retries by default.
- **Rate limiting:** Token bucket algorithm per client instance.
  Async-safe via ``asyncio.Lock``.
- **Error mapping:** All ``httpx`` exceptions are caught and re-raised as
  domain exceptions (``ExchangeError``, ``NetworkError``, etc.).
  Raw HTTP exceptions are **never** exposed to callers.

### Client Lifecycle

1. **Config:** ``ExchangeClientConfig.for_exchange("toobit")`` creates config
   with sensible defaults for the exchange.
2. **Create:** ``ExchangeClientFactory.create("toobit")`` reads API keys from
   ``AppSettings`` and instantiates the client.
3. **Connect:** HTTP client is lazily created on first request.
4. **Use:** Methods return raw exchange payloads (no normalisation).
5. **Close:** ``client.close()`` releases the connection pool.

### Supported Exchanges

| Exchange | Client Class | Default Rate Limit |
|----------|-------------|-------------------|
| Toobit   | ``ToobitClient`` | 1200 req/60s |
| MEXC     | ``MexcClient`` | 1200 req/60s |
| Bitunix  | ``BitunixClient`` | 600 req/60s |
| LBank    | ``LbankClient`` | 600 req/60s |
| KCEX     | ``KcexClient`` | 300 req/60s |
| Ourbit   | ``OurbitClient`` | 600 req/60s |

### Error Hierarchy

All errors extend ``ExchangeClientError``:

| Exception | Trigger | Retries? |
|-----------|---------|----------|
| ``ExchangeError`` | Generic API error | No |
| ``NetworkError`` | DNS / connection failure | Yes (3×) |
| ``TimeoutError`` | Request timeout | Yes (3×) |
| ``RateLimitError`` | HTTP 429 | No (includes ``retry_after``) |
| ``AuthenticationError`` | HTTP 401/403 | No |
| ``ExchangeUnavailableError`` | HTTP 5xx | Yes (3×) |
| ``InvalidResponseError`` | Malformed JSON | No |

### Endpoints

Every client implements these 9 methods:

| Method | Purpose | Returns |
|--------|---------|---------|
| ``ping()`` | Health check | ``dict`` |
| ``server_time()`` | Server time | ``dict`` |
| ``load_markets()`` | Trading pairs | ``list[dict]`` |
| ``fetch_ticker(symbol)`` | 24hr ticker | ``dict`` |
| ``fetch_ohlcv(symbol, interval, limit)`` | Candlesticks | ``list[list]`` |
| ``fetch_orderbook(symbol, limit)`` | Order book depth | ``dict`` |
| ``fetch_recent_trades(symbol, limit)`` | Recent trades | ``list[dict]`` |
| ``fetch_funding_rate(symbol)`` | Funding rate | ``dict`` |
| ``fetch_open_interest(symbol)`` | Open interest | ``dict`` |

All endpoints return raw exchange payloads — no normalisation.

### Documentation

See ``docs/exchanges/client_layer.md`` for detailed endpoint documentation,
authentication flow, retry strategy, and configuration reference.

---

## Exchange Plugin System

### Architecture

The exchange integration follows the **Port/Adapter** pattern:

```
domain/market/repository.py          # Port (interface)
    ↑
infrastructure/exchange/base.py      # Abstract adapter (BaseExchangeAdapter)
    ↑
plugins/exchanges/                   # Concrete plugins (loaded dynamically)
    ├── toobit/adapter.py
    ├── ourbit/adapter.py
    ├── bitunix/adapter.py
    ├── mexc/adapter.py
    ├── lbank/adapter.py
    └── kcex/adapter.py
```

### Plugin Contract

Every exchange adapter:

1. Extends ``BaseExchangeAdapter``
2. Implements all abstract methods (ticker, order book, place order, cancel, balances, WebSocket streams)
3. Normalizes all responses to platform types (``ExchangeTicker``, ``ExchangeOrderRequest``, ``ExchangeOrderResponse``, ``ExchangeBalance``)
4. Handles exchange-specific authentication (API key, secret, passphrase)
5. Manages rate limits per exchange
6. Is discovered automatically by ``PluginLoader`` — no manual registration needed

### Adding a New Exchange

```python
# plugins/exchanges/my_exchange/adapter.py
from crypto_trader.infrastructure.exchange.base import (
    BaseExchangeAdapter,
    ExchangeOrderRequest,
    ExchangeOrderResponse,
    ExchangeTicker,
    ExchangeBalance,
)

class MyExchangeAdapter(BaseExchangeAdapter):
    @property
    def name(self) -> str:
        return "my_exchange"

    async def get_ticker(self, symbol: str) -> ExchangeTicker:
        # Implementation using exchange's REST API
        ...

    # ... all other required methods
```

---

## Canonical Market Data Layer

### Purpose

The Canonical Market Data Layer defines the **exchange-normalised**,
immutable data types that every exchange adapter **must** produce
before data enters the core engine.

**Golden rule:** No exchange-specific payload may pass beyond the
adapter layer. Every adapter converts its exchange-specific responses
into these canonical types. The rest of the system never knows which
exchange produced the data.

This isolation means:
- **Adapters can be swapped** without affecting strategies, risk
  checks, storage, or AI models.
- **New exchanges** can be added by writing one adapter that maps
  exchange-specific fields onto the canonical types.
- **Exchange-specific bugs** (e.g. flipped bid/ask) are contained
  inside the adapter.

### Package Structure

```
domain/market/models/
├── __init__.py          # Public API re-exports
├── enums.py             # OrderSide, MarketType, AssetType
├── value_objects.py     # Symbol, ExchangeName, Timeframe, Price, Quantity, Percentage, Money
└── models.py            # Ticker, OHLCV, Trade, OrderBook, FundingRate, OpenInterest, Liquidation
```

### Normalisation Rules

All exchange-specific symbol formats **must** be converted to the
canonical ``BASE/QUOTE`` format before constructing model instances:

| Exchange format | Canonical form |
|----------------|----------------|
| ``BTCUSDT``    | ``BTC/USDT``   |
| ``BTC-USDT``   | ``BTC/USDT``   |
| ``BTC/USDT``   | ``BTC/USDT``   |

### Validation

Every value object and model validates its inputs at construction time
and raises ``DomainValidationError`` on invalid data:

- **Symbol:** Must match ``^[A-Z0-9]{2,10}/[A-Z0-9]{2,10}$``
- **ExchangeName:** Must be lowercase alphanumeric (1–32 chars)
- **Timeframe:** Must match ``^[1-9]\d*[mhdwM]$`` (e.g. ``1m``, ``4h``, ``1d``)
- **Price/Quantity/Money:** Must be non-negative
- **Percentage:** Must be in range ``[-100, 100]``
- **Timestamps:** Must be ``datetime`` instances
- **Trade ID:** Must not be empty
- **Trade count:** Must not be negative

### Immutability

All models are frozen dataclasses — once constructed they cannot be
modified. This guarantees thread safety and predictable behaviour
when models are shared across pipeline stages (collectors, strategies,
risk checks, storage).

### Canonical Models

| Model | Description | Key fields |
|-------|-------------|------------|
| ``Ticker`` | 24-hour ticker snapshot | bid, ask, last, high_24h, low_24h, volume, funding_rate (opt), open_interest (opt) |
| ``OHLCV`` | Candlestick | open, high, low, close, volume, trades, open_time, close_time |
| ``Trade`` | Public trade | trade_id, side (BUY/SELL), price, quantity, is_buyer_maker |
| ``OrderBookLevel`` | Single price level | price, quantity |
| ``OrderBook`` | Order book snapshot | bids, asks, best_bid, best_ask, spread, mid_price |
| ``FundingRate`` | Perpetual funding rate | funding_rate, funding_time, mark_price (opt) |
| ``OpenInterest`` | Open interest | open_interest, timestamp |
| ``Liquidation`` | Liquidation event | side (BUY/SELL), price, quantity |

---

## Market Data Collector

### Purpose

The Market Data Collector is the **orchestration layer** between exchange
clients and the rest of the system. It is responsible for:

- **Scheduling** periodic market data requests at configured intervals
- **Calling** exchange clients (raw HTTP, no business logic)
- **Passing** raw payloads to normalizers (strategy pattern)
- **Producing** canonical domain models (Ticker, OrderBook, etc.)
- **Managing** the polling lifecycle (start, stop, pause, resume, restart)
- **Tracking** health metrics (latency, uptime ratio, error rates)

The collector is **not** responsible for: trading, strategy, risk, AI,
database persistence, Redis caching, or the event bus.

### Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     CollectorManager                             │
│  (Top-level orchestration — entry point for app lifecycle)       │
└──────────┬──────────────────────────────────────────────────────┘
           │
┌──────────▼──────────────────────────────────────────────────────┐
│                     CollectorScheduler                           │
│  (Multi-exchange, multi-data-type lifecycle management)          │
│                                                                  │
│  Creates and manages N × M collectors                           │
│  (N = exchanges, M = data types)                                │
└───┬──────────┬──────────┬──────────┬──────────┬─────────────────┘
    │          │          │          │          │
    ▼          ▼          ▼          ▼          ▼
┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐
│Ticker  │ │Orderbk │ │ Trades │ │ OHLCV  │ │Funding/│
│Collect.│ │Collect.│ │Collect.│ │Collect.│ │OI Coll.│
└───┬────┘ └───┬────┘ └───┬────┘ └───┬────┘ └───┬────┘
    │          │          │          │          │
    ▼          ▼          ▼          ▼          ▼
┌─────────────────────────────────────────────────────────────────┐
│                  MarketDataCollector (per exchange × data type)  │
│                                                                  │
│  Creates one asyncio.Task per symbol                             │
│  Each task runs _poll_loop → _poll_symbol → worker method       │
└───┬─────────────────────────────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────────────────────────────────┐
│                    CollectorWorker (per symbol)                  │
│                                                                  │
│  1. Calls exchange client fetch method                          │
│  2. Passes raw payload to normalizer                            │
│  3. Returns canonical model (or None on failure)                │
│  4. Records health metrics (success/failure/latency)            │
└───┬──────────────────────────────────────────────────────────────┘
    │
    ├──► ExchangeClient (raw HTTP, retry, rate limiting)
    └──► DataNormalizer (strategy pattern, exchange-specific)
```

### Package Structure

```
application/market/collector/
├── __init__.py          # Public API re-exports
├── config.py            # CollectorConfig + CollectorManagerConfig
├── health.py            # CollectorHealth + CollectorStatus enum
├── normalizer.py        # DataNormalizer ABC (strategy pattern)
├── worker.py            # CollectorWorker (poll + retry logic)
├── collector.py         # MarketDataCollector (polling loop per symbol)
├── scheduler.py         # CollectorScheduler (multi-exchange management)
└── manager.py           # CollectorManager (top-level orchestration)
```

### Data Flow

```
                    ┌─────────────┐
                    │ Application │
                    │  Lifecycle  │
                    └──────┬──────┘
                           │ start/stop/pause/resume
                           ▼
                   ┌───────────────┐
                   │CollectorManager│
                   └───────┬───────┘
                           │ delegates to
                           ▼
                   ┌──────────────────┐
                   │CollectorScheduler │
                   │                   │
                   │ Resolves exchanges│
                   │ Builds configs    │
                   │ Creates collectors│
                   └───┬───┬───┬───┬───┘
                       │   │   │   │
              ┌────────┘   │   │   └────────┐
              ▼             ▼   ▼            ▼
       ┌──────────┐  ┌──────────┐  ┌──────────┐
       │ Ticker   │  │ OrderBook│  │ Funding  │ ...
       │Collector │  │Collector │  │Collector │
       └────┬─────┘  └────┬─────┘  └────┬─────┘
            │              │             │
            ▼              ▼             ▼
    ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
    │ Worker       │ │ Worker       │ │ Worker       │
    │ poll_ticker  │ │ poll_orderbk │ │ poll_funding │
    └──────┬───────┘ └──────┬───────┘ └──────┬───────┘
           │                │                │
           ▼                ▼                ▼
    ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
    │ Exchange     │ │ Exchange     │ │ Exchange     │
    │ Client       │ │ Client       │ │ Client       │
    │ (raw JSON)   │ │ (raw JSON)   │ │ (raw JSON)   │
    └──────┬───────┘ └──────┬───────┘ └──────┬───────┘
           │                │                │
           ▼                ▼                ▼
    ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
    │ Normalizer   │ │ Normalizer   │ │ Normalizer   │
    │ (canonical   │ │ (canonical   │ │ (canonical   │
    │  model)      │ │  model)      │ │  model)      │
    └──────────────┘ └──────────────┘ └──────────────┘
```

### Poll Intervals

| Data Type | Default Interval | Notes |
|-----------|-----------------|-------|
| Ticker | 1s | Most frequent — used for price displays |
| OrderBook | 2s | Depth snapshots at moderate rate |
| Trades | 2s | Recent public trades |
| OHLCV | 60s | Candlestick data — stable |
| Funding Rate | 300s | Changes slowly |
| Open Interest | 300s | Changes slowly |

### Health Metrics

Each collector tracks per-symbol health via ``CollectorHealth``:

| Metric | Type | Description |
|--------|------|-------------|
| ``status`` | enum | RUNNING / PAUSED / STOPPED / ERROR / STARTING |
| ``success_count`` | int | Total successful polls |
| ``failure_count`` | int | Total failed polls |
| ``consecutive_failures`` | int | Current streak of failures |
| ``avg_latency`` | float | Average poll duration (seconds) |
| ``uptime_ratio`` | float | Success / (success + failure) |
| ``last_error`` | str | Most recent error message |
| ``total_poll_time`` | float | Cumulative wall-clock poll time |

### Retry Strategy

The ``CollectorWorker`` implements retry with:
- Configurable ``max_retries`` (default: 3)
- Fixed ``retry_delay`` between attempts (default: 0.5s)
- Graceful degradation: after all retries exhausted, records failure and returns ``None``
- Empty responses are treated as failures
- Normalizer failures are treated as failures
- The polling loop continues on error (one failed symbol does not affect others)

### Lifecycle States

```
STOPPED ──► start() ──► RUNNING ──► pause() ──► PAUSED
  ▲                         │                      │
  │                         │ resume()             │ resume()
  │                         ▼                      │
  └── stop() ◄─────── RUNNING ◄────────────────────┘
```

### Configuration

```python
@dataclass(frozen=True)
class CollectorConfig:
    data_type: str = ""              # "ticker", "orderbook", etc.
    interval: float = 1.0            # Poll interval in seconds
    symbols: tuple[str, ...] = ()    # Symbols to poll
    max_retries: int = 3             # Max retry attempts
    retry_delay: float = 0.5         # Delay between retries (seconds)
    timeout: float = 30.0            # Per-request timeout (seconds)

@dataclass(frozen=True)
class CollectorManagerConfig:
    enabled_exchanges: tuple[str, ...] = ()
    enabled_symbols: tuple[str, ...] = ()
    # Per-data-type intervals override the defaults above
    ticker_interval: float = 1.0
    orderbook_interval: float = 2.0
    trades_interval: float = 2.0
    ohlcv_interval: float = 60.0
    funding_interval: float = 300.0
    open_interest_interval: float = 300.0
    max_retries: int = 3
    max_concurrent: int = 5
    enabled_data_types: tuple[str, ...] = ("ticker", "orderbook", ...)
```

### Test Coverage

67 tests covering:
- ``CollectorConfig`` construction and defaults
- ``CollectorHealth`` recording and metrics (avg latency, uptime ratio, reset)
- ``DataNormalizer`` protocol verification
- ``CollectorWorker``: all 6 poll methods, retry logic, success/failure paths
- ``MarketDataCollector``: full lifecycle (start, stop, pause, resume, restart, health)
- Poll loop routing for all 6 data types
- Exception handling (worker failure, normalizer failure, unexpected errors)
- ``CollectorScheduler``: multi-exchange orchestration, missing normalizers, empty symbols
- ``CollectorManager``: lifecycle delegation, health aggregation
- Edge cases: empty symbols, already-stopped collector, done tasks, stop-event boundary
- **Target: >95% coverage** — achieved 99% overall

### Key Design Decisions

1. **Strategy Pattern for Normalizers:** Each exchange gets its own ``DataNormalizer``
   implementation, injected at construction. The collector never knows which exchange
   it is polling — it just calls ``fetch_xxx()`` → ``normalize_xxx()``.

2. **One Task Per Symbol:** Each symbol gets its own ``asyncio.Task`` running an
   infinite loop. This means one slow symbol cannot delay others (within the same
   exchange × data type collector).

3. **Defense in Depth:** The ``_poll_symbol`` method wraps the worker call in a
   ``try/except`` that catches truly unexpected exceptions. The worker's
   ``_poll_with_retry`` already handles expected failures. The dual layer ensures
   a single crash never takes down the entire collector.

4. **Mutable Health:** ``CollectorHealth`` is a mutable ``@dataclass`` (not frozen)
   so it can be updated in-place by the worker without creating new instances on
   every poll cycle. This minimizes GC pressure at high polling rates.

---

## Event Bus

### Purpose

The Event Bus is the **central nervous system** of the application. It
distributes canonical market events internally to all interested
subscribers.

It is **not** responsible for persistence, trading, or strategies —
it only distributes events.

### Architecture

```
 ┌──────────┐    ┌───────────────────────────────────────┐
 │ Collector│───►│              Event Bus                 │
 │  Worker  │    │                                       │
 └──────────┘    │  ┌────────────┐  ┌──────────────────┐ │
                 │  │EventBus    │──►SubscriptionManager│ │
 ┌──────────┐    │  │(central    │  │(topic routing    │ │
 │ Strategy │───►│  │ hub)       │  │ + wildcard match)│ │
 │ Engine   │    │  │            │  └────────┬─────────┘ │
 └──────────┘    │  │            │           │           │
                 │  │            │  ┌────────▼─────────┐ │
 ┌──────────┐    │  │            │  │  EventDispatcher  │ │
 │ Service  │───►│  │            │  │ (concurrent       │ │
 │ (any)    │    │  │            │  │  fan-out + fail   │ │
 └──────────┘    │  │            │  │  isolation)       │ │
                 │  │            │  └────────┬─────────┘ │
                 │  └───┬───┬────┘           │           │
                 │      │   │                │           │
                 │      │   │  ┌─────────────▼─────────┐ │
                 │      │   └──│  InMemoryPublisher    │ │
                 │      │      │  (local only)         │ │
                 │      │      └───────────┬───────────┘ │
                 │      │                  │             │
                 │      │      ┌───────────▼───────────┐ │
                 │      └──────│  EventPublisher (ABC) │ │
                 │             │  (pluggable: Redis,   │ │
                 │             │   Kafka, RabbitMQ)    │ │
                 │             └───────────────────────┘ │
                 └───────────────────────────────────────┘
                                   │
                          ┌────────▼────────┐
                          │  Subscribers    │
                          │  (strategies,   │
                          │   risk engine,  │
                          │   storage,      │
                          │   websocket)    │
                          └─────────────────┘
```

### Package Structure

```
infrastructure/message_bus/
├── __init__.py              # Public API re-exports
├── bus.py                   # EventBus (central hub)
├── events.py                # BusEvent + 13 market event types
├── dispatcher.py            # EventDispatcher (concurrent fan-out)
├── publisher.py             # EventPublisher ABC + InMemoryPublisher
├── subscriber.py            # EventSubscriber ABC + CallbackSubscriber
└── subscription_manager.py  # SubscriptionManager (topic matching)
```

### Event Model

Every event carries:

| Field | Type | Description |
|-------|------|-------------|
| `event_id` | `str` (ULID) | Globally unique event ID |
| `event_type` | `str` | Class name (auto-set) |
| `exchange` | `str` | Exchange name (e.g. ``toobit``) |
| `symbol` | `str` | Trading pair (e.g. ``BTC/USDT``) |
| `timestamp` | `datetime` | Event creation time (UTC) |
| `payload` | `dict` | Type-specific data |
| `trace_id` | `str` (ULID) | Trace ID for distributed tracing |

### Supported Events (13 Types)

| Event | Trigger |
|-------|---------|
| `TickerUpdated` | 24h ticker snapshot arrives |
| `OHLCVUpdated` | New candlestick produced |
| `OrderBookUpdated` | Order book snapshot arrives |
| `TradeReceived` | Public trade received |
| `FundingRateUpdated` | Funding rate data arrives |
| `OpenInterestUpdated` | Open interest data arrives |
| `LiquidationReceived` | Liquidation event detected |
| `Heartbeat` | Periodic bus-alive signal |
| `CollectorStarted` | Collector begins polling |
| `CollectorStopped` | Collector stops polling |
| `CollectorFailed` | Collector encounters fatal error |

### Topic Routing

Subscription topics use dot-separated format:
``event_type.exchange.symbol``

Wildcards:
- ``*`` matches exactly one segment
- ``**`` matches zero or more segments

Examples:

| Pattern | Matches |
|---------|---------|
| ``TickerUpdated.toobit.BTC/USDT`` | Exact match |
| ``TickerUpdated.*.BTC/USDT`` | Any exchange, BTC/USDT ticker |
| ``TickerUpdated.toobit.*`` | All symbols on toobit |
| ``TickerUpdated.**`` | All ticker events on any exchange |
| ``**`` | All events |

### Message Flow

```
1. Publisher publishes BusEvent via EventBus.publish()
2. EventBus delegates to InMemoryPublisher
3. Publisher forwards to EventDispatcher
4. Dispatcher queries SubscriptionManager for matching handlers
5. SubscriptionManager checks exact matches then wildcard patterns
6. Dispatcher fans out: one asyncio.Task per handler
7. Each handler runs safely in a try/except wrapper
8. Failed handlers are logged — bus continues unaffected
```

### Error Handling

- Subscriber failures are caught, logged, and discarded
- One failing subscriber never blocks other subscribers
- The bus itself never crashes from subscriber errors
- Shutdown cancels in-flight tasks with configurable timeout

### Subscriber Types

**CallbackSubscriber** — wraps an async callback with topic list:

```python
sub = CallbackSubscriber(
    topics=["TickerUpdated.toobit.*"],
    callback=my_handler,
)
await bus.subscribe_subscriber(sub)
```

**EventSubscriber (ABC)** — for structured subscribers:

```python
class MyStrategySubscriber(EventSubscriber):
    @property
    def topics(self) -> list[str]:
        return ["TickerUpdated.**", "OrderBookUpdated.**"]

    async def handle(self, event: BusEvent) -> None:
        # Process event
        ...
```

### Future Redis Integration

The ``EventPublisher`` ABC defines the contract for external brokers.
To add Redis support:

1. Implement ``EventPublisher`` with Redis pub/sub
2. Inject into ``EventBus`` at construction

```python
class RedisPublisher(EventPublisher):
    async def publish(self, event: BusEvent, **kwargs) -> None:
        await self.redis.publish(f"events:{event.event_type}", event.json())

    async def start(self) -> None:
        self.redis = await get_redis()

    async def close(self) -> None:
        await self.redis.close()
```

The same pattern applies to Kafka, RabbitMQ, or any other broker.

### Configuration via DI

```python
# In container
bus = EventBus(
    publisher=InMemoryPublisher(
        dispatcher=EventDispatcher(
            subscription_manager=SubscriptionManager()
        )
    )
)
```

### Test Coverage

93 unit tests covering:
- All 13 event types (construction, fields, defaults, frozen)
- ``SubscriptionManager``: exact match, wildcard (\*, \*\*), multi-sub, unsub, clear
- ``EventDispatcher``: fan-out, failure isolation, concurrent dispatch, shutdown
- ``InMemoryPublisher``: lifecycle (start, publish, close)
- ``EventBus``: full integration (pub/sub/unsub/shutdown/concurrent)
- ``CallbackSubscriber``: topic registration, dispatch
- Ordering preservation, edge cases, concurrent stress tests



---

## Persistence Layer

### Purpose

The Persistence Layer stores canonical market data. It is responsible
for:

- **Redis cache** — latest market state (ticker, order book, funding
  rate, open interest, liquidation) with TTL-based expiry
- **PostgreSQL persistence** — historical time-series data (OHLCV,
  trades, funding history, open interest history, liquidation history,
  market events)

It is **not** responsible for business logic, strategy execution, or
trading.

### Architecture

```
                    ┌──────────────────┐
                    │    Event Bus     │
                    └────────┬─────────┘
                             │ subscribes to 8 topics
                             ▼
              ┌──────────────────────────────┐
              │      PersistenceManager       │
              │  (lifecycle orchestration)     │
              └──────────────┬───────────────┘
                             │
              ┌──────────────▼───────────────┐
              │       PersistenceWorker        │
              │  - receives events from bus    │
              │  - writes latest to Redis      │
              │  - buffers batches for PG      │
              │  - periodic flush every 5s     │
              └──────┬──────────────┬──────────┘
                     │              │
         ┌───────────▼───┐   ┌─────▼───────────┐
         │ RedisRepository│  │PostgresRepository│
         │ (latest cache) │  │(batch historical)│
         │                │  │                  │
         │ • Ticker  10s  │  │ • OHLCV          │
         │ • OrderBk  5s  │  │ • Trades         │
         │ • Funding 120s │  │ • Funding hist   │
         │ • OI      120s │  │ • OI hist        │
         │ • Liq     60s  │  │ • Liq hist       │
         └────────────────┘  │ • Market events  │
                             └──────────────────┘

              ┌──────────────────────────────┐
              │       PersistenceHealth        │
              │  tracks Redis + PG separately │
              │  partial failure tolerated     │
              └──────────────────────────────┘
```

### Package Structure

```
infrastructure/persistence/
├── __init__.py              # Public API re-exports
├── persistence_manager.py   # PersistenceManager (lifecycle)
├── persistence_worker.py    # PersistenceWorker (event subscriber)
├── persistence_health.py    # PersistenceHealth + BackendHealth
├── redis_repository.py      # RedisRepository (cache layer)
└── postgres_repository.py   # PostgresRepository (historical storage)
```

### Redis Caching

| Data Type | Key Pattern | TTL | Purpose |
|-----------|-------------|-----|---------|
| Ticker | ``persistence:ticker:{ex}:{sym}`` | 10s | Display / quick lookup |
| OrderBook | ``persistence:orderbook:{ex}:{sym}`` | 5s | Depth snapshots |
| Funding Rate | ``persistence:funding:{ex}:{sym}`` | 120s | Perpetual rate |
| Open Interest | ``persistence:open_interest:{ex}:{sym}`` | 120s | OI tracking |
| Liquidation | ``persistence:liquidation:{ex}:{sym}`` | 60s | Recent liq events |

All values are JSON-serialised with ``default=str`` for datetime support.

### PostgreSQL Storage

| Table | Data | Insert Strategy |
|-------|------|----------------|
| ``ohlcv`` | Candlestick data | Batch (100 rows or 5s flush) |
| ``market_trades`` | Public trade records | Batch |
| ``funding_history`` | Funding rate history | Batch |
| ``open_interest_history`` | OI history | Batch |
| ``liquidation_history`` | Liquidation events | Batch |
| ``market_events`` | Lifecycle/error events | Single insert |

### Event Bus Integration

The ``PersistenceWorker`` subscribes to 8 event topics:

| Event | Redis Action | PG Action |
|-------|-------------|-----------|
| ``TickerUpdated`` | ``set_ticker()`` with TTL | — |
| ``OHLCVUpdated`` | — | Buffer → batch insert |
| ``OrderBookUpdated`` | ``set_orderbook()`` with TTL | — |
| ``TradeReceived`` | — | Buffer → batch insert |
| ``FundingRateUpdated`` | ``set_funding_rate()`` with TTL | Buffer → batch insert |
| ``OpenInterestUpdated`` | ``set_open_interest()`` with TTL | Buffer → batch insert |
| ``LiquidationReceived`` | ``set_liquidation()`` with TTL | Buffer → batch insert |
| ``Heartbeat`` | — | Event counting only |

### Failure Handling

- **Redis failure**: logged, PostgreSQL continues unaffected
- **PostgreSQL failure**: logged, Redis caching continues unaffected
- **Event Bus**: never blocked — subscriber failures are isolated
- **Retry**: batch insert failure returns 0 (caller logs, buffer cleared)
- **Startup**: no external dependency is required at init

### Health Tracking

``PersistenceHealth`` tracks both backends independently:

| Metric | Description |
|--------|-------------|
| ``redis.connected`` | Last Redis operation success |
| ``redis.uptime_ratio`` | Redis success / total ratio |
| ``postgres.connected`` | Last PG operation success |
| ``postgres.uptime_ratio`` | PG success / total ratio |
| ``worker_active`` | Worker is subscribed and flushing |
| ``total_events_received`` | Events received since start |

### Test Coverage

49 unit tests covering:
- ``RedisRepository``: set/get for all 5 data types, TTL verification,
  clear with cursor pagination, failure handling, health
- ``PostgresRepository``: batch insert for all 6 table types, empty
  batch, failure rollback, multi-row batch, health
- ``PersistenceHealth``: tracking, uptime ratio, partial failure
  tolerance, serialisation
- ``PersistenceWorker``: event handling for all 8 topics, buffer
  flush, stop cleanup
- ``PersistenceManager``: start/stop lifecycle, health dict
- Failure isolation: Redis down → PG continues, PG down → Redis
  continues, bus never crashes

---

## AI Subsystem

**Status: Interface Layer Complete** — see Phase 10 above.

The AI integration interfaces (`application/ai/`) define the contract between the trading engine and AI/LLM providers:
- `BaseAIProvider` ABC with `AIProviderRegistry` + `AIProviderFactory`
- `InferenceEngine` ABC for batch/stream inference
- `PromptBuilder` and `FeatureExtractor` for structured AI input
- `TradeMemory` and `TradeDataset` for training data management
- Provider stubs: `OpenAIProvider`, `DeepSeekProvider`, `AnthropicProvider`, `LocalLLMProvider`

**Not implemented** (future work):
- AI model implementations (all providers raise `NotImplementedError`)
- Reinforcement learning training pipeline
- Auto-training and model retraining
- LLM prompt engineering and optimization

---

## Strategy Engine (Future)

The Strategy Engine will be an application-layer service that:

1. Evaluates trading signals from multiple sources (AI, technical indicators, external APIs)
2. Manages strategy lifecycle (DRAFT → ACTIVE → PAUSED → STOPPED)
3. Generates order placement commands based on strategy parameters
4. Tracks strategy performance (win rate, P&L, drawdown)
5. Supports multiple strategy types: MOMENTUM, MEAN_REVERSION, ARBITRAGE, GRID, DCA, CUSTOM

---

## Risk Engine (Future)

The Risk Engine will monitor:

- Portfolio-level exposure and concentration
- Position-level risk (liquidation proximity, margin usage)
- Maximum drawdown thresholds
- Value at Risk (VaR) at configurable confidence levels
- Leverage and margin usage limits
- Exchange-level rate limit consumption

Risk breaches emit `RiskThresholdBreached` events that can trigger automatic position reduction, strategy pausing, or alert notifications.

---

---

## Execution Layer (Phase 7)

### Purpose

The Execution Layer provides a **unified execution pipeline** that works identically across all four modes: BACKTEST, PAPER, SANDBOX, LIVE. Research-to-Live parity is mandatory — the same pipeline routes signals through the same validation, same state machine, same events regardless of mode.

### Execution Flow

```
┌──────────┐   ┌──────────┐   ┌───────────┐   ┌─────────────────┐   ┌───────────────┐
│ Strategy │──►│  Risk    │──►│Execution  │──►│ExecutionRouter  │──►│ExecutionClient│
│ Engine   │   │  Engine  │   │Engine     │   │(mode → client)  │   │(mode-specific)│
└──────────┘   └──────────┘   └─────┬─────┘   └─────────────────┘   └───────┬───────┘
                                    │                                       │
                                    │  ┌─────────────────┐                  │
                                    └──► ExecutionState  │  PAPER  ─── PaperExecutionClient
                                    │  │ Machine         │  SANDBOX ─── SandboxExecutionClient
                                    │  └─────────────────┘  LIVE    ─── LiveExecutionClient*
                                    │
                                    │  ┌─────────────────┐   *Interface only — NotImplementedError
                                    ├──► OrderManager    │
                                    │  └─────────────────┘
                                    │
                                    │  ┌─────────────────┐
                                    ├──► PositionManager │
                                    │  └─────────────────┘
                                    │
                                    │  ┌─────────────────┐
                                    ├──► ExecutionScheduler
                                    │  └─────────────────┘
                                    │
                                    │  ┌─────────────────┐
                                    ├──► ExecutionPipeline
                                    │  └─────────────────┘
                                    │
                                    │  ┌─────────────────┐
                                    ├──► ExecutionMetrics
                                    │  └─────────────────┘
                                    │
                                    │  ┌─────────────────┐
                                    └──► ExecutionHealth │
                                       └─────────────────┘
```

### Order State Machine

Orders follow a strict lifecycle with validated transitions:

```
CREATED ──► ACCEPTED ──► SUBMITTED ──► ACKNOWLEDGED ──► PARTIALLY_FILLED ──► FILLED
                                                              │
                                                              ├──► CANCELLED
                                                              ├──► EXPIRED
                                                              ├──► REJECTED
                                                              └──► FAILED
```

Transition rules in `ExecutionStateMachine`:
- Only forward progression allowed (no state regression)
- FILLED, CANCELLED, EXPIRED, REJECTED, FAILED are terminal states
- PARTIALLY_FILLED can transition to FILLED, CANCELLED, EXPIRED, or FAILED
- Any state → FAILED is valid (error recovery)
- Illegal transitions raise `IllegalStateTransition`

### Package Structure

```
application/execution/
├── __init__.py              # Public API re-exports
├── base.py                  # ExecutionMode, ExecutionState, ExecutionCommand,
│                            # ExecutionFill, ExecutionOrder, PositionRecord,
│                            # AccountBalance, AccountState
├── execution_state.py       # ExecutionStateMachine (transition map + validation)
├── execution_validator.py   # ExecutionValidator (command integrity, balance checks)
├── order_manager.py         # OrderManager (in-memory order CRUD + lifecycle)
├── position_manager.py      # PositionManager (in-memory position tracking)
├── execution_client.py      # BaseExecutionClient ABC, Registry, Factory,
│                            # PaperExecutionClient (wraps PaperTradingEngine),
│                            # SandboxExecutionClient (wraps exchange adapter),
│                            # LiveExecutionClient (interface only)
├── router.py                # ExecutionRouter (mode → client dispatch)
├── execution_metrics.py     # ExecutionMetrics (latency, fill volume, percentiles)
├── execution_health.py      # ExecutionHealth (component health tracking)
├── execution_report.py      # ExecutionReport (order/fill/position aggregation)
├── execution_session.py     # ExecutionSession (per-session state, context)
├── execution_pipeline.py    # ExecutionPipeline (Signal → RiskDecision → ExecutionOrder)
├── execution_scheduler.py   # ExecutionScheduler (periodic order cleanup, health checks)
├── engine.py                # ExecutionEngine (orchestrator — execute_signal, cancel_order)
├── commands.py              # CommandFactory, OrderCommandType, OrderCommand
├── events.py                # ExecutionEvent types (13 event constants)
└── models.py                # ExecutionContext DTO
```

### Execution Clients

| Client | Mode | Adapter |
|--------|------|---------|
| `PaperExecutionClient` | PAPER | Wraps `PaperTradingEngine` |
| `SandboxExecutionClient` | SANDBOX | Wraps exchange adapter (testnet) |
| `LiveExecutionClient` | LIVE | Interface only — raises `NotImplementedError` |

All implement `BaseExecutionClient` ABC with: `submit_order()`, `cancel_order()`, `get_order_status()`, `get_balances()`.

### Key Components

| Component | Responsibility |
|-----------|---------------|
| `ExecutionEngine` | Central orchestrator — execute_signal, cancel_order, position/balance queries |
| `ExecutionStateMachine` | Validated order lifecycle state transitions |
| `ExecutionValidator` | Pre-submission command validation |
| `OrderManager` | In-memory order tracking with state machine integration |
| `PositionManager` | Position open/close/update tracking |
| `ExecutionRouter` | Mode-aware client dispatch |
| `ExecutionPipeline` | End-to-end: Signal → RiskDecision → ExecutionOrder |
| `ExecutionScheduler` | Periodic order cleanup, status polling, health checks |
| `ExecutionMetrics` | Latency percentiles (avg/p95/p99), fill volume tracking |
| `ExecutionHealth` | Component health registration and querying |
| `ExecutionReport` | Order/fill/position aggregation for logging and export |

### Registration Pattern

Follows the same Registry + Factory + Plugin pattern as `ExchangeRegistry`:

```python
registry = ExecutionClientRegistry()
registry.register("paper", PaperExecutionClient)
registry.register("sandbox", SandboxExecutionClient)

factory = ExecutionClientFactory(registry)
router = ExecutionRouter(factory)
router.set_route(ExecutionMode.PAPER, "paper")
```

---

## Trading Node Layer (Phase 8)

### Purpose

The Trading Node wraps the execution pipeline into a self-contained trading unit. Each node manages its own lifecycle, sessions, health, heartbeats, and recovery. Multi-node deployments are supported (e.g., one node per exchange or strategy).

### Node State Machine

```
STOPPED ──► STARTING ──► RUNNING ──► STOPPING ──► STOPPED
                │            │
                ▼            ▼
              ERROR ──► RECOVERING ──► RUNNING
                │
                ▼
            STOPPED (recovery failed)
```

### Architecture

```
┌──────────────────────────────────────────────────┐
│                  TradingNode                       │
│                                                    │
│  ┌──────────────┐  ┌──────────────────────────┐   │
│  │ NodeLifecycle │  │      TradingKernel        │   │
│  │ (state mgmt)  │  │  (main loop — tick →     │   │
│  └──────┬───────┘  │   execute → report)        │   │
│         │          └──────────┬───────────────┘   │
│         │                     │                    │
│  ┌──────▼─────────────────────▼───────────────┐   │
│  │         NodeSupervisor                       │   │
│  │  ┌──────────┐ ┌──────────┐ ┌─────────────┐  │   │
│  │  │Heartbeat  │ │Health    │ │Recovery     │  │   │
│  │  │Monitor    │ │Monitor   │ │Manager      │  │   │
│  │  └──────────┘ └──────────┘ └─────────────┘  │   │
│  └──────────────────────────────────────────────┘   │
│                                                    │
│  ┌──────────────────────────────────────────────┐   │
│  │            SessionManager                     │   │
│  │  Creates, tracks, manages trading sessions    │   │
│  └──────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────┘
```

### Package Structure

```
application/node/
├── __init__.py              # Public API re-exports
├── base.py                  # EnvironmentMode, NodeState, NodeConfiguration,
│                            # NodeContext
├── node_state.py            # NodeStateMachine (validated lifecycle transitions)
├── node_lifecycle.py        # NodeLifecycle (start/stop/pause/resume/error/recover)
├── kernel.py                # TradingKernel (main loop iteration)
├── session_manager.py       # SessionManager (create/close/list/count sessions)
├── heartbeat.py             # HeartbeatMonitor (periodic beat → is_alive check)
├── health_monitor.py        # HealthMonitor (component health aggregation)
├── recovery_manager.py      # RecoveryManager (component recovery orchestration)
├── node_supervisor.py       # NodeSupervisor (heartbeat+health+recovery coordination)
└── engine.py                # TradingNode (top-level composition)
```

### Environment Modes

| Mode | Execution Client | Exchange Access | Risk Profile |
|------|-----------------|----------------|--------------|
| BACKTEST | Backtest simulator | None (historical data) | Full validation |
| PAPER | `PaperExecutionClient` | None (simulated) | Full validation |
| SANDBOX | `SandboxExecutionClient` | Testnet API | Full validation |
| LIVE | `LiveExecutionClient` | Production API | Interface only |

### Key Components

| Component | Responsibility |
|-----------|---------------|
| `TradingNode` | Top-level composition — wires kernel, lifecycle, supervisor, sessions |
| `TradingKernel` | Main loop: data → indicator → strategy → risk → execution → report |
| `NodeLifecycle` | State machine transitions with lifecycle hooks |
| `NodeSupervisor` | Coordinates heartbeat, health monitors, and recovery |
| `HeartbeatMonitor` | Periodic beat signal with expiry detection |
| `HealthMonitor` | Component-level health tracking (healthy/unhealthy/unknown) |
| `RecoveryManager` | Recovers components after error state |
| `SessionManager` | Creates and tracks trading sessions (per-exchange/per-strategy) |

---

## Exchange Trading Adapters — Execution Client Layer (Phase 8.5)

### Purpose

Exchange adapters implement `BaseExecutionClient` for real exchange execution. They wrap `BaseExchangeAdapter` instances, converting exchange-specific order types to the canonical `ExecutionCommand`/`ExecutionOrder` format.

### Package Structure

```
application/adapters/
├── __init__.py              # Public API re-exports
├── base.py                  # ExchangeExecutionClient (ABC wrapping adapter)
├── registry.py              # ExecutionAdapterRegistry + ExecutionAdapterFactory
├── toobit.py                # ToobitExecutionClient
├── ourbit.py                # OurbitExecutionClient
├── bitunix.py               # BitunixExecutionClient
├── mexc.py                  # MexcExecutionClient
├── lbank.py                 # LbankExecutionClient
└── kcex.py                  # KcexExecutionClient
```

### Adapter Hierarchy

```
BaseExecutionClient (ABC)
    └── ExchangeExecutionClient (ABC, wraps BaseExchangeAdapter)
         ├── ToobitExecutionClient
         ├── OurbitExecutionClient
         ├── BitunixExecutionClient
         ├── MexcExecutionClient
         ├── LbankExecutionClient
         └── KcexExecutionClient
```

Each exchange client inherits `submit_order()`, `cancel_order()`, `get_order_status()`, `get_balances()` from `ExchangeExecutionClient`. Only exchange-specific conversion overrides are needed per adapter.

---

## Monitoring Layer (Phase 9)

### Purpose

Real-time monitoring of system health, performance metrics, alerts, circuit breakers, kill switches, and hardware resource usage. Provides the operational visibility needed for production trading.

### Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      Monitoring Layer                         │
│                                                               │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────────────┐  │
│  │Metrics       │  │Health        │  │AlertManager       │  │
│  │Collector     │  │Collector     │  │(severity tracking) │  │
│  └──────┬───────┘  └──────┬───────┘  └────────┬──────────┘  │
│         │                 │                    │              │
│  ┌──────▼───────┐  ┌──────▼───────┐  ┌────────▼──────────┐  │
│  │CPUMonitor    │  │CircuitBreaker│  │KillSwitch         │  │
│  │MemoryMonitor │  │(state:       │  │(emergency stop)   │  │
│  │LatencyMonitor│  │ CLOSED/OPEN  │  │                    │  │
│  │QueueMonitor  │  │ /HALF_OPEN)  │  │                    │  │
│  │EventMonitor  │  │              │  │                    │  │
│  └──────────────┘  └──────────────┘  └────────────────────┘  │
│                                                               │
│  ┌──────────────┐  ┌───────────────────┐  ┌───────────────┐  │
│  │Watchdog      │  │RecoverySupervisor │  │Dashboard      │  │
│  │(timeout det.)│  │(orchestrated      │  │Backend        │  │
│  └──────────────┘  │ recovery)         │  │(status + perf)│  │
│                    └───────────────────┘  └───────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

### Package Structure

```
application/monitoring/
├── __init__.py              # Public API re-exports
├── base.py                  # HealthStatus, Alert, PerformanceSnapshot
├── metrics_collector.py     # MetricsCollector (named metrics with tagging)
├── health_collector.py      # HealthCollector (component health registry)
├── alert_manager.py         # AlertManager (severity-based alert lifecycle)
├── circuit_breaker.py       # CircuitBreaker (CLOSED/OPEN/HALF_OPEN state machine)
├── kill_switch.py           # KillSwitch (emergency system stop)
├── watchdog.py              # Watchdog (timeout detection with feed)
├── monitors.py              # CPUMonitor, MemoryMonitor, LatencyMonitor,
│                            # QueueMonitor, EventMonitor
├── recovery_supervisor.py   # RecoverySupervisor (coordinated recovery)
└── dashboard_backend.py     # SystemDashboardBackend (status + perf summaries)
```

### Key Components

| Component | Responsibility |
|-----------|---------------|
| `MetricsCollector` | Named metric recording with tags, avg/p95/p99 retrieval |
| `HealthCollector` | Component health registry with healthy/unhealthy reports |
| `AlertManager` | Alert lifecycle (raise/resolve/query) with severity levels |
| `CircuitBreaker` | State machine (CLOSED→OPEN→HALF_OPEN) with call wrapping |
| `KillSwitch` | Emergency system stop with reason tracking |
| `Watchdog` | Timeout detection with periodic feed |
| `CPUMonitor` | CPU usage sampling and averaging |
| `MemoryMonitor` | Memory usage tracking with peak detection |
| `LatencyMonitor` | Per-component latency tracking with percentiles |
| `QueueMonitor` | Queue size tracking with peak detection |
| `EventMonitor` | Event rate tracking per event type |

---

## Operations Layer (Phase 9.5)

### Purpose

Production-grade operational infrastructure: rate limiting, retry with backoff, reconnection logic, dead letter queues, execution journaling, audit logging, persistent state recovery, and exchange reconciliation.

### Package Structure

```
application/operations/
├── __init__.py              # Public API re-exports
├── rate_limiter.py          # RateLimiter (token bucket with async context manager)
├── reconnect_manager.py     # ReconnectManager (exponential backoff reconnect)
├── retry_manager.py         # RetryManager (configurable retry with delay)
├── queues.py                # DeadLetterQueue + RecoveryQueue
├── journal.py               # ExecutionJournal + AuditLog
└── persistent_state.py      # PersistentExecutionState + StartupRecovery +
                             # ExecutionReconciliation
```

### Key Components

| Component | Responsibility |
|-----------|---------------|
| `RateLimiter` | Token bucket rate limiter with async context manager |
| `ReconnectManager` | Exponential backoff reconnection (max 5 retries, base 1s) |
| `RetryManager` | Configurable retry with exponential backoff |
| `DeadLetterQueue` | Failed message storage with source/error tracking |
| `RecoveryQueue` | Recoverable task queue |
| `ExecutionJournal` | Order execution event journal |
| `AuditLog` | Action audit trail (who did what to what) |
| `PersistentExecutionState` | In-memory state store supporting startup recovery |
| `StartupRecovery` | Rebuilds engine state from persisted orders |
| `ExecutionReconciliation` | Compares local state with exchange state |

---

## AI Integration Interfaces (Phase 10)

### Purpose

Abstract interfaces for AI/LLM provider integration. Defines the contract between the trading engine and AI decision providers without implementing any specific model. Supports pluggable providers (OpenAI, DeepSeek, Anthropic, Local LLM) via Registry + Factory pattern.

### Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     AI Integration Layer                      │
│                                                               │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────────────┐  │
│  │BaseAIProvider│  │AIProvider    │  │AIProviderFactory   │  │
│  │(ABC)         │  │Registry      │  │(creates instances) │  │
│  └──────┬───────┘  └──────────────┘  └───────────────────┘  │
│         │                                                     │
│  ┌──────▼────────────────────────────────────────────────┐   │
│  │                  Provider Implementations               │   │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌────────┐ │   │
│  │  │OpenAI    │  │DeepSeek  │  │Anthropic │  │Local   │ │   │
│  │  │Provider* │  │Provider* │  │Provider* │  │LLM*    │ │   │
│  │  └──────────┘  └──────────┘  └──────────┘  └────────┘ │   │
│  │  * Not implemented — raise NotImplementedError          │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                               │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────────────┐  │
│  │Inference     │  │PromptBuilder │  │FeatureExtractor   │  │
│  │Engine (ABC)  │  │(prompt       │  │(feature           │  │
│  │              │  │ construction)│  │  extraction)      │  │
│  └──────────────┘  └──────────────┘  └───────────────────┘  │
│                                                               │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────────────┐  │
│  │TradeMemory   │  │TradeDataset  │  │DecisionValidator   │  │
│  │(trade history)│  │(training     │  │(confidence checks) │  │
│  │              │  │  samples)    │  │                    │  │
│  └──────────────┘  └──────────────┘  └───────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

### Package Structure

```
application/ai/
├── __init__.py              # Public API re-exports
├── base.py                  # DecisionContext, DecisionRequest, DecisionResponse,
│                            # BaseAIProvider (ABC)
├── provider_registry.py     # AIProviderRegistry + AIProviderFactory
├── inference_engine.py      # InferenceEngine (ABC) — infer(), batch_infer()
├── prompt_builder.py        # PromptBuilder — build_trading_prompt(), build_analysis_prompt()
├── feature_extractor.py     # FeatureExtractor — extract_technical_features(),
│                            # extract_market_features()
├── trade_memory.py          # TradeMemoryEntry, TradeMemory (trade history store)
├── dataset.py               # TradeDataset + LearningDataset (training data stores)
├── decision_validator.py    # DecisionValidator (response + confidence validation)
└── providers/
    └── __init__.py          # OpenAIProvider*, DeepSeekProvider*,
                             # AnthropicProvider*, LocalLLMProvider*
                             # * raise NotImplementedError
```

### Data Types

| Type | Description |
|------|-------------|
| `DecisionContext` | Full market context (indicators, market data, positions, portfolio) |
| `DecisionRequest` | Request to an AI provider (context + prompt) |
| `DecisionResponse` | Response from an AI provider (BUY/SELL/HOLD + confidence + reason) |
| `TradeMemoryEntry` | Historical trade record with features, AI decision, PnL |
| `TradeMemory` | Sliding window trade history (win rate, per-symbol queries) |
| `TradeDataset` | Feature-label pairs for ML model training |
| `LearningDataset` | Time-series observations with train/test split |

### AI Decision Flow

```
1. Market event triggers StrategyEngine
2. StrategyEngine → Signal
3. Security: mode check — AI decisions allowed only for signals
4. DecisionContext built from market data + indicators + positions
5. DecisionRequest created with context + prompt
6. AIProviderRegistry resolves provider → AIProviderFactory creates instance
7. BaseAIProvider.decide() → DecisionResponse
8. DecisionValidator validates (confidence min threshold)
9. Validated decision routed back to ExecutionEngine
```

---

## Runtime Integration Layer (Phase 11)

### Purpose

The Runtime Integration Layer wires every existing engine into one executable end-to-end pipeline. It is NOT a new architectural layer — it is the **glue** that makes the framework runnable. All business logic stays in the existing engines.

### Architecture

```
┌────────────────────────────────────────────────────────────────────┐
│                      TradingRuntime                                │
│                                                                    │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │                   TradingPipeline                             │  │
│  │                                                               │  │
│  │  collect_market()                                             │  │
│  │       ↓                                                       │  │
│  │  normalize() / publish() / persist()                          │  │
│  │       ↓                                                       │  │
│  │  load_snapshot()                                              │  │
│  │       ↓                                                       │  │
│  │  calculate_indicators()  ← IndicatorEngine                    │  │
│  │       ↓                                                       │  │
│  │  evaluate_strategy()     ← StrategyEngine                     │  │
│  │       ↓                                                       │  │
│  │  risk_validation()       ← RiskEngine                         │  │
│  │       ↓                                                       │  │
│  │  execution()             ← ExecutionEngine                    │  │
│  │       ↓                                                       │  │
│  │  paper_trade()           ← PaperTradingEngine                 │  │
│  │       ↓                                                       │  │
│  │  portfolio_update()      ← PortfolioEngine                    │  │
│  │       ↓                                                       │  │
│  │  publish_events() / metrics()                                 │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                    │
│  ┌────────────────────┐  ┌──────────────┐  ┌──────────────────┐  │
│  │ Bootstrapper        │  │RuntimeConfig │  │RuntimeContext     │  │
│  │ (DI wiring)         │  │(immutable)   │  │(mutable counters)│  │
│  └────────────────────┘  └──────────────┘  └──────────────────┘  │
│                                                                    │
│  ┌────────────────────┐  ┌──────────────┐  ┌──────────────────┐  │
│  │ RuntimeHealth       │  │StartupValid. │  │GracefulShutdown  │  │
│  │ (aggregation)       │  │(pre-flight)  │  │ (clean stop)     │  │
│  └────────────────────┘  └──────────────┘  └──────────────────┘  │
│                                                                    │
│  ┌────────────────────┐  ┌──────────────┐                         │
│  │ RuntimeScheduler    │  │RuntimeReport │                         │
│  │ (periodic tick)     │  │ (post-run)   │                         │
│  └────────────────────┘  └──────────────┘                         │
└────────────────────────────────────────────────────────────────────┘
```

### Package Structure

```
application/integration/
├── __init__.py              # Public API re-exports
├── config.py                # RuntimeConfig (immutable settings)
├── context.py               # RuntimeContext (mutable counters, timestamps)
├── health.py                # RuntimeHealth (aggregate health from subsystems)
├── report.py                # RuntimeReport (post-run summary)
├── startup.py               # StartupValidator (pre-flight checks)
├── shutdown.py              # GracefulShutdown (coordinated stop)
├── scheduler.py             # RuntimeScheduler (periodic tick loop)
├── bootstrap.py             # Bootstrapper (DI wiring of all engines)
├── pipeline.py              # TradingPipeline (end-to-end orchestration)
└── runtime.py               # TradingRuntime (top-level lifecycle)
```

### Key Components

| Component | Responsibility |
|-----------|---------------|
| `TradingRuntime` | Top-level asyncio runtime — start / stop / pause / resume |
| `Bootstrapper` | Creates and wires all engines via constructor injection |
| `TradingPipeline` | One pipeline cycle: market → indicators → strategy → risk → execution → portfolio |
| `RuntimeScheduler` | Periodic tick loop at configurable interval |
| `StartupValidator` | Pre-runtime verification (config, plugins, connectivity) |
| `GracefulShutdown` | Coordinated subsystem stop with error isolation |
| `RuntimeConfig` | Immutable configuration dataclass |
| `RuntimeContext` | Mutable runtime state (counters, latency, errors) |
| `RuntimeHealth` | Aggregate health from all subsystems |
| `RuntimeReport` | Post-run summary report |

### Runtime Lifecycle

```
1. TradingRuntime.start()
   ├── Bootstrapper.create_all(config)
   │     ├── MarketDataService
   │     ├── IndicatorEngine + IndicatorRegistry
   │     ├── StrategyEngine + StrategyRegistry
   │     ├── RiskEngine + RiskRegistry
   │     ├── ExecutionEngine + Router + Clients
   │     ├── PaperTradingEngine + PaperAccount
   │     └── PortfolioEngine
   ├── StartupValidator.validate()
   │     ├── config check
   │     ├── exchange adapter check
   │     ├── plugin registry checks
   │     └── optional Redis/Postgres checks
   └── RuntimeScheduler.start()
         └── _loop() — every tick_interval_seconds:
               └── for each exchange × symbol × timeframe:
                     └── TradingPipeline.run_tick()
                           └── market → indicators → strategy
                               → risk → execution → paper → portfolio

2. TradingRuntime.pause()  → scheduler stops (market data continues)
3. TradingRuntime.resume() → scheduler restarts
4. TradingRuntime.stop()
   ├── Scheduler.stop()
   ├── GracefulShutdown.shutdown()
   │     ├── stop engines
   │     ├── flush persistence
   │     └── close connections
   ├── RuntimeReport.generate()
   └── RuntimeContext.finalize()
```

### Integration Tests

Integration tests live in `tests/integration/runtime/` and cover:

- Complete startup → validation → scheduler running
- Pause / resume lifecycle
- Graceful shutdown with subsystem stop verification
- Pipeline tick with mocked market data
- Scheduler error tolerance (errors logged, loop continues)
- Bootstrapper wiring completeness

### Usage Example

```python
import asyncio
from crypto_trader.application.integration import RuntimeConfig, TradingRuntime

async def main():
    config = RuntimeConfig(
        environment="paper",
        exchanges=("toobit",),
        symbols=("BTC/USDT", "ETH/USDT"),
        tick_interval_seconds=60.0,
    )
    runtime = TradingRuntime(config)
    await runtime.start()
    # Runs until Ctrl+C
    await runtime.stop()
    report = runtime.generate_report()
    print(report)

asyncio.run(main())
```

---

The complete end-to-end execution flow now includes the new layers:

```
1. Market tick arrives via EventBus or scheduler
    ↓
2. MarketDataService provides latest prices
    ↓
3. IndicatorEngine calculates technical indicators
    ↓
4. StrategyEngine evaluates strategies → produces Signal
    ↓
5. StrategyValidator checks signal integrity
    ↓
6. RiskEngine validates signal → RiskDecision
    ↓
7. ExecutionPipeline converts to ExecutionCommand
    ↓
8. ExecutionValidator validates command
    ↓
9. ExecutionRouter dispatches to mode-appropriate ExecutionClient
       ├── BACKTEST → backtest simulator
       ├── PAPER → PaperExecutionClient (wraps PaperTradingEngine)
       ├── SANDBOX → SandboxExecutionClient (wraps exchange testnet)
       └── LIVE → LiveExecutionClient (interface only)
    ↓
10. OrderManager tracks order lifecycle via ExecutionStateMachine
    ↓
11. PositionManager updates positions
    ↓
12. ExecutionScheduler runs periodic cleanup/health checks
    ↓
13. ExecutionMetrics records latency and fill data
    ↓
14. PortfolioEngine takes snapshot, computes metrics
    ↓
15. Events emitted for monitoring layer
    ↓
16. NodeSupervisor monitors heartbeat + health + recovery
    ↓
17. Operations layer manages rate limits, retries, journaling
```

---

## Dependency Update

```
Allowed:
  MarketDataService
    ↓
  IndicatorEngine
    ↓
  StrategyEngine
    ↓
  RiskEngine
    ↓
  ExecutionEngine ← ExecutionPipeline ← ExecutionRouter
    ↓
  ExecutionClient (PaperExecutionClient / SandboxExecutionClient / LiveExecutionClient)
    ↓
  OrderManager → PositionManager
    ↓
  PortfolioEngine

Cross-cutting:
  Monitoring Layer (MetricsCollector, HealthCollector, AlertManager, CircuitBreaker, KillSwitch)
  Operations Layer (RateLimiter, RetryManager, DeadLetterQueue, Journal)
  AI Layer (BaseAIProvider, TradeMemory, PromptBuilder) — interfaces only
  Node Layer (TradingNode, TradingKernel, NodeLifecycle, HeartbeatMonitor)
```

## Backtesting Engine (Future)

The Backtesting Engine will:

1. Replay historical market data from the database
2. Execute strategies against historical data
3. Simulate order fills with configurable slippage and fees
4. Generate performance reports (Sharpe ratio, Sortino, CAGR, max drawdown)
5. Support parameter optimization via grid search or Bayesian optimization

---

## Market Data Service Layer

### Purpose

The Market Data Service Layer provides a **single read API** for all market
data. Nothing outside this layer accesses RedisRepository or PostgresRepository
directly.

### Architecture

```
                    ┌─────────────────────────────────────┐
                    │        MarketDataService             │
                    │  (facade — single entry point)       │
                    └──────────┬──────────────────────────┘
                               │
              ┌────────────────┼────────────────┐
              ▼                ▼                ▼
   ┌──────────────────┐ ┌──────────────┐ ┌──────────────┐
   │ MarketQueryService│ │MarketHistory │ │MarketData    │
   │ (latest from     │ │Service       │ │Health        │
   │  Redis/PG)       │ │(historical   │ │(backend      │
   │                  │ │ from PG)     │ │ connectivity)│
   └────────┬─────────┘ └──────┬───────┘ └──────────────┘
            │                  │
            ▼                  ▼
   ┌──────────────┐  ┌──────────────┐
   │     Redis    │  │  PostgreSQL  │
   │  Repository  │  │  Repository  │
   └──────────────┘  └──────────────┘
```

### Components

| Component | Responsibility | Backend |
|-----------|---------------|---------|
| `MarketQueryService` | Latest ticker, order book, funding rate, OI | Redis (primary), PG (fallback) |
| `MarketHistoryService` | OHLCV candles, recent trades | PostgreSQL |
| `MarketDataService` | Facade: delegates + `get_market_snapshot()` (5 concurrent queries) | Both |
| `MarketSnapshot` | Aggregated market state for one symbol | Aggregation |
| `MarketDataHealth` | Redis/PG connectivity tracking | Both |

### Key Design Decisions

1. **Single entry point**: All market data access flows through
   `MarketDataService`. No direct repository access from higher layers.
2. **Graceful degradation**: Redis failure falls back to PG for ticker data.
   Partial failures in `get_market_snapshot()` are isolated per query.
3. **Concurrent snapshot**: `get_market_snapshot()` runs all 5 queries
   concurrently with per-task error isolation — one failure never blocks
   the other queries.

### Package Structure

```
application/market/service/
├── __init__.py              # Public API re-exports
├── market_data_service.py   # MarketDataService (facade)
├── market_data_health.py    # MarketDataHealth
├── market_history_service.py # MarketHistoryService
├── market_query_service.py   # MarketQueryService
└── market_snapshot.py        # MarketSnapshot
```

### Test Coverage

31 unit tests covering:
- `MarketQueryService`: Redis reads, PG fallback, domain model conversion, health marking
- `MarketHistoryService`: OHLCV + trades from PG, error handling, empty results
- `MarketDataService`: facade delegation, full snapshot, partial failure
- `MarketDataHealth`: connectivity states, recovery, to_dict

---

## Paper Trading Engine

### Purpose

The Paper Trading Engine simulates a virtual exchange environment. It is a
production-grade engine for:
- **Paper trading** — execute orders against real-time market data without
  real capital
- **Strategy validation** — test strategies before live deployment
- **Backtesting** — replay and execute against historical data

**Golden rule**: The Paper Trading Engine uses ONLY `MarketDataService`
for market data. No direct Redis, PostgreSQL, or exchange client access.

### Architecture

```
                    ┌─────────────────────────────────────┐
                    │       PaperTradingEngine             │
                    │  (main orchestrator)                  │
                    └──────┬──────────┬──────────┬────────┘
                           │          │          │
              ┌────────────┼──────────┼──────────┼────────────┐
              ▼            ▼          ▼          ▼            ▼
   ┌──────────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐
   │OrderSimulator│ │Execution │ │Portfolio │ │Position  │ │MarketData│
   │(validation)  │ │Simulator │ │Tracker   │ │Manager   │ │Service   │
   │              │ │(matching)│ │(balances)│ │(PnL,pos) │ │(read-only)│
   └──────────────┘ └──────────┘ └──────────┘ └──────────┘ └──────────┘
```

### Components

| Component | Responsibility |
|-----------|---------------|
| `PaperTradingEngine` | Main orchestrator — place/cancel/modify orders, process ticks, settle |
| `OrderSimulator` | Validates orders (quantity, price, balance) before acceptance |
| `ExecutionSimulator` | Matches orders (market, limit, stop-loss, take-profit, IOC/FOK) |
| `PortfolioTracker` | Tracks account balances, trade history, commission |
| `PaperPositionManager` | Manages open/closed positions, P&L, mark-to-market |
| `Commission` | Fee models (fixed-rate, zero) |
| `Slippage` | Slippage models (fixed, order-book-based, zero) |

### Supported Order Types

| Type | Execution |
|------|-----------|
| `MARKET` | Immediate fill at current price + slippage |
| `LIMIT` | Fills when bid/ask crosses limit price |
| `STOP_LOSS` | Triggers when mark price crosses stop price |
| `TAKE_PROFIT` | Triggers when mark price crosses take-profit price |

### Order Lifecycle

```
PENDING ──► NEW ──► PARTIALLY_FILLED ──► FILLED
  │                  │
  └──► CANCELLED    └──► CANCELLED
  └──► REJECTED
  └──► EXPIRED (IOC/FOK)
```

### Events

All engine state changes emit events for external consumers:

| Event | Trigger |
|-------|---------|
| `PaperOrderPlaced` | Order accepted by engine |
| `PaperOrderFilled` | Order fills (partially or fully) |
| `PaperOrderCancelled` | Active order cancelled |
| `PaperOrderRejected` | Order rejected (validation failure) |
| `PaperOrderExpired` | IOC/FOK order expires |
| `PaperPositionOpened` | New position created |
| `PaperPositionClosed` | Position closed/reduced to zero |
| `PaperSettlement` | End-of-period settlement |

### Key Design Decisions

1. **Stateless models**: `PaperOrder`, `PaperTrade`, `PaperExecutionReport`
   are frozen dataclasses. State transitions produce new instances + events.
2. **Pluggable fee/slippage**: `FeeModel` and `SlippageModel` protocols
   enable different strategies (fixed-rate, tiered, order-book-based).
3. **Position reduction**: Opposite-side trades reduce existing positions
   rather than opening opposing positions (netting mode).
4. **Event-driven**: All lifecycle events are emitted for integration with
   Event Bus, logging, and UI updates.
5. **Market data isolation**: Only `MarketDataService` is injected — no
   direct backend access.

### Package Structure

```
application/paper_trading/
├── __init__.py          # Public API re-exports
├── models.py            # PaperOrder, PaperTrade, PaperExecutionReport, PaperAccount
├── events.py            # PaperOrderPlaced, PaperOrderFilled, etc.
├── engine.py            # PaperTradingEngine (main orchestrator)
├── order_simulator.py   # OrderSimulator + OrderValidationError
├── execution.py         # ExecutionSimulator (market/limit/stop matching)
├── portfolio.py         # PortfolioTracker + PnLSnapshot
├── position_manager.py  # PaperPositionManager + PaperPosition
├── commission.py        # FeeModel protocol + FixedRateFeeModel + ZeroFeeModel
└── slippage.py          # SlippageModel protocol + FixedSlippageModel + ZeroSlippageModel
```

### Test Coverage

106 unit tests covering:
- Models: PaperOrder states, PaperTrade value, PaperAccount debit/credit
- Events: all 8 event types construction and fields
- OrderSimulator: validation for all order types, balance checks, creation
- ExecutionSimulator: market fills, limit matching, stop/tp triggers,
  partial fills, wrong-order-type guards
- PortfolioTracker: balance updates, buy/sell cycle, commission tracking
- PaperPositionManager: position opening, accumulation, reduction, close,
  P&L tracking, event emission
- PaperTradingEngine: full place/cancel/modify flow, process_tick,
  lifecycle (start/stop/reset), event emission, status dict
- Commission: fixed rate (maker/taker), zero, custom rates
- Slippage: fixed rate, zero quantity, zero model

---

## Database Layer

### Schema

All tables reside in the `crypto_trader` PostgreSQL schema.

### Tables (12 defined)

| Context | Table | Purpose |
|---|---|---|
| Market | `exchanges` | Exchange metadata (name, type, testnet status) |
| Market | `symbols` | Trading symbols with precision and limits |
| Trading | `orders` | Order lifecycle (side, type, quantity, status, fills) |
| Trading | `positions` | Open/closed positions with P&L |
| Trading | `strategies` | Strategy definitions and performance stats |
| Trading | `trades` | Individual fills/executions |
| Portfolio | `portfolios` | Portfolio metadata and equity |
| Portfolio | `balances` | Per-asset balance snapshots |
| Account | `users` | User accounts |
| Account | `api_credentials` | Encrypted API keys with permissions |
| Account | `exchange_connections` | Active exchange connection state |
| System | `domain_events` | Event store for audit/replay |

### Conventions

- UUID primary keys (generated via ULID)
- `created_at` / `updated_at` timestamps (UTC, timezone-aware)
- `DECIMAL(32, 8)` for all monetary and quantity columns
- `JSONB` for flexible configuration storage
- Foreign keys within bounded context only
- Cross-context references by UUID string (no FK constraint)

---

## Cache Layer

Redis provides:

| Use Case | Key Pattern | TTL |
|---|---|---|
| Price cache | `price:{exchange}:{symbol}` | 10s |
| Order book cache | `orderbook:{exchange}:{symbol}` | 5s |
| Rate limit counters | `ratelimit:{exchange}:{key}` | Variable |
| Pub/sub events | `events:{event_type}` | N/A |
| Session data | `session:{user_id}` | 24h |
| API response cache | `cache:{path}:{params}` | 60s |

---

## Future Dashboard (Future)

A web-based dashboard will provide:

- Real-time portfolio overview
- Position monitoring and management
- Strategy performance charts
- Order history with filters
- Risk metrics display
- Exchange connection status
- AI signal visualization
- Backtest result analysis

---

## Future Telegram Bot (Future)

A Telegram bot will provide:

- Trade notifications (order filled, position opened/closed)
- Portfolio summary on demand
- Risk alerts (threshold breaches)
- Quick order entry
- Strategy start/stop commands
- Performance reports

---

## Indicator Engine

### Purpose

The Indicator Engine provides **pure function technical indicators** with
composable pipelines. Indicators produce immutable results — no signals,
no buy/sell decisions.

### Architecture

```
IndicatorEngine (orchestrator)
  ├── IndicatorRegistry — catalogue of available indicators
  ├── IndicatorFactory — creates configured instances
  ├── IndicatorCache — optional LRU in-memory cache with TTL
  └── IndicatorHealth — execution statistics (calls, errors, latency)

IndicatorPipeline — ordered execution of multiple indicators
  └── Result dict keyed by indicator name (fed forward)
```

### Components

| Component | Responsibility |
|-----------|---------------|
| `IndicatorEngine` | Central orchestrator — calculate, calculate_many, pipeline |
| `IndicatorRegistry` | Maps indicator names to classes (self-registering) |
| `IndicatorFactory` | Creates configured indicator instances |
| `IndicatorPipeline` | Sequential multi-indicator execution |
| `IndicatorCache` | In-memory LRU cache with TTL-based expiry |
| `IndicatorHealth` | Per-indicator call/error/latency stats |
| `IndicatorContext` | Immutable input (OHLCV, ticker, trades, price helpers) |
| `IndicatorResult` | Immutable output (values, extra bands, metadata) |

### Built-in Indicators (17)

| Indicator | Category | Default Period | Output |
|-----------|----------|---------------|--------|
| `SMA` | Trend | 14 | Moving average values |
| `EMA` | Trend | 14 | Exponential moving average |
| `WMA` | Trend | 14 | Linearly weighted MA |
| `VWMA` | Trend | 14 | Volume-weighted MA |
| `RSI` | Momentum | 14 | Oscillator (0-100) |
| `MACD` | Momentum | 12/26/9 | MACD line, signal, histogram |
| `ATR` | Volatility | 14 | Average true range |
| `ADX` | Trend | 14 | ADX, +DI, -DI |
| `CCI` | Momentum | 20 | Commodity Channel Index |
| `VWAP` | Volatility | Cumulative | Volume-weighted avg price |
| `OBV` | Volume | Cumulative | On-balance volume |
| `MFI` | Volume | 14 | Money Flow Index |
| `Bollinger Bands` | Volatility | 20 | Upper, middle, lower bands |
| `Donchian Channel` | Trend | 20 | Upper, middle, lower channel |
| `Stochastic RSI` | Momentum | 14/14/3/3 | %K, %D lines |
| `Ichimoku` | Trend | 9/26/52/26 | Conversion, base, span A/B |
| `SuperTrend` | Trend | 10/3 | Value + direction (1/-1) |

### Plugin Architecture

Every indicator is a plugin extending `BaseIndicator`:

```python
from crypto_trader.application.indicators.base import (
    BaseIndicator, IndicatorContext, IndicatorResult, IndicatorMeta,
)

class MyIndicator(BaseIndicator):
    @property
    def meta(self) -> IndicatorMeta: ...

    async def calculate(self, ctx: IndicatorContext) -> IndicatorResult:
        # Pure function — no I/O
        ...
```

Indicators self-register via `IndicatorLoader` (mirrors `PluginLoader` from
exchange architecture). New indicators can be added without modifying the engine.

### Test Coverage

196 unit tests covering all 17 built-in indicators + engine, registry, cache, health.

---

## Strategy Engine

### Purpose

The Strategy Engine produces **trading signals** from market data and indicators.
Strategies consume `IndicatorEngine` + `MarketDataService` — they never place
orders or manage risk.

### Architecture

```
StrategyEngine (orchestrator)
  ├── StrategyRegistry — catalogue of strategies
  ├── StrategyFactory — creates configured instances
  ├── StrategyExecutor — runs strategy + validates signal
  └── StrategyValidator — signal integrity checks

Signal (immutable output)
  ├── strategy, exchange, symbol, timeframe
  ├── decision (ENTRY_LONG, ENTRY_SHORT, EXIT_LONG, EXIT_SHORT, HOLD)
  ├── confidence (HIGH, MEDIUM, LOW, NEUTRAL)
  ├── price, quantity, reason
  └── indicator_values
```

### Components

| Component | Responsibility |
|-----------|---------------|
| `StrategyEngine` | Central orchestrator — evaluate, evaluate_many, evaluate_with_indicators |
| `StrategyRegistry` | Maps strategy names to classes (self-registering) |
| `StrategyFactory` | Creates configured strategy instances |
| `StrategyExecutor` | Runs a strategy + validates output via StrategyValidator |
| `StrategyValidator` | Validates signal completeness and confidence threshold |
| `StrategyContext` | Immutable input (OHLCV, indicators, position state) |
| `Signal` | Immutable output — strategy's only product |

### Built-in Strategies (8)

| Strategy | Category | Entry Logic |
|----------|----------|-------------|
| `EMA Cross` | Trend Following | Fast EMA crosses above/below slow EMA |
| `RSI Reversal` | Mean Reversion | RSI exits oversold (<30) or overbought (>70) |
| `MACD Trend` | Trend Following | MACD crosses above/below signal line |
| `Bollinger Reversion` | Mean Reversion | Price touches upper/lower band |
| `Breakout` | Breakout | Price breaks above/below recent range |
| `Donchian Breakout` | Breakout | Price breaks above/below Donchian channel |
| `SuperTrend` | Trend Following | SuperTrend direction flip |
| `Multi Indicator` | Composite | Consensus from EMA + RSI + MACD (2+ agree) |

### Plugin Architecture

Strategies extend `BaseStrategy` and self-register:

```python
from crypto_trader.application.strategy.base import (
    BaseStrategy, StrategyMeta, Signal, StrategyContext,
)

class MyStrategy(BaseStrategy):
    @property
    def meta(self) -> StrategyMeta: ...

    async def evaluate(self, ctx: StrategyContext) -> Signal:
        # Pure logic — produce signal
        ...
```

### Test Coverage

102 unit tests covering all 8 built-in strategies + engine, registry, executor, validator, context.

---

## Risk Engine

### Purpose

The Risk Engine validates signals against configurable limits before
execution. Input: `Signal` + `RiskProfile`. Output: `APPROVED`, `REJECTED`,
or `MODIFIED`. Never executes orders.

### Architecture

```
RiskEngine (orchestrator)
  ├── RiskRegistry — catalogue of risk models
  ├── RiskFactory — creates configured instances
  ├── RiskValidator — runs all models, stops on first rejection
  ├── ExposureManager — tracks symbol/exchange exposure
  ├── DrawdownMonitor — tracks peak equity and max drawdown
  ├── PositionSizer — calculates position sizes
  └── RiskCalculator — pure metric computations

RiskDecision: APPROVED | REJECTED | MODIFIED
```

### Components

| Component | Responsibility |
|-----------|---------------|
| `RiskEngine` | Central orchestrator — validate_signal, profile management |
| `RiskRegistry` | Maps risk model names to classes |
| `RiskFactory` | Creates configured risk model instances |
| `RiskValidator` | Runs all models in sequence, first rejection stops |
| `ExposureManager` | Tracks per-symbol, per-exchange, and total exposure |
| `DrawdownMonitor` | Tracks peak equity, current/max drawdown |
| `PositionSizer` | ATR, Kelly, and fixed-fractional sizing |
| `RiskCalculator` | Pure static methods for all risk math |
| `RiskLimits` | Configurable limits (position size, daily loss, drawdown, etc.) |
| `RiskProfile` | Current portfolio risk state |

### Built-in Risk Models (12)

| Model | Type | Logic |
|-------|------|-------|
| `MaxPositionSizeRisk` | Validation | Rejects if notional > limit |
| `MaxDailyLossRisk` | Validation | Rejects if daily loss > limit |
| `MaxDrawdownRisk` | Validation | Rejects if drawdown > limit % |
| `MaxExposureRisk` | Validation | Rejects if exposure > limit % |
| `MaxOpenPositionsRisk` | Validation | Rejects if open positions >= limit |
| `PerSymbolRisk` | Validation | Rejects if symbol exposure > limit |
| `PerExchangeRisk` | Validation | Rejects if exchange exposure > limit |
| `LeverageLimitsRisk` | Validation | Rejects if leverage > max |
| `AtrPositionSizing` | Sizing | Sizes position by ATR risk |
| `KellyPositionSizing` | Sizing | Sizes position by Kelly Criterion (25% fractional) |
| `FixedFractionalSizing` | Sizing | Sizes position as fixed % of equity |
| `RiskRewardValidator` | Validation | Rejects if R/R ratio < minimum |

### Test Coverage

126 unit tests covering all 12 risk models + engine, registry, validator, calculator, exposure, sizer, drawdown.

---

## Portfolio Engine

### Purpose

The Portfolio Engine computes **read-only** portfolio metrics and performance
statistics. Reads from `PaperTradingEngine` and `MarketDataService` — never
mutates trading state.

### Architecture

```
PortfolioEngine (orchestrator)
  ├── PortfolioMetricRegistry — catalogue of metrics
  ├── PortfolioMetricFactory — creates configured instances
  ├── PortfolioManager — reads state from PaperTradingEngine
  ├── PerformanceTracker — equity curve, Sharpe, Sortino, max DD
  ├── AllocationEngine — per-symbol and by-side allocation %
  ├── Rebalancer — detects allocation drift
  └── PnLCalculator — pure P&L math

PortfolioSnapshot (immutable) → PortfolioMetrics (aggregate)
```

### Components

| Component | Responsibility |
|-----------|---------------|
| `PortfolioEngine` | Central orchestrator — take_snapshot, compute_metrics, aggregate_metrics |
| `PortfolioMetricRegistry` | Maps metric names to classes |
| `PortfolioMetricFactory` | Creates configured metric instances |
| `PortfolioManager` | Builds snapshots from PaperTradingEngine state |
| `PerformanceTracker` | Equity curve, Sharpe/Sortino ratios, max drawdown |
| `AllocationEngine` | Symbol allocation %, long/short/cash split |
| `Rebalancer` | Detects allocation drift beyond threshold |
| `PnLCalculator` | Static P&L, return %, daily return calculations |

### Built-in Portfolio Metrics (11)

| Metric | Output |
|--------|--------|
| `TotalEquityMetric` | Current total equity value |
| `SharpeRatioMetric` | Annualized Sharpe ratio (risk-free: 2%) |
| `SortinoRatioMetric` | Sortino ratio (downside deviation only) |
| `MaxDrawdownMetric` | Maximum drawdown % from peak |
| `WinRateMetric` | Win/loss ratio from realized P&L |
| `ProfitFactorMetric` | Gross profit / gross loss |
| `AvgWinLossMetric` | Average win and loss amounts |
| `ExposureMetric` | Current position exposure value |
| `PortfolioValueMetric` | Portfolio total value |
| `EquityCurveMetric` | Historical equity values |
| `DailyReturnsMetric` | Latest daily return % |

### Dependency Constraints

```
Allowed:
  MarketDataService
    ↓
  IndicatorEngine
    ↓
  StrategyEngine
    ↓
  RiskEngine
    ↓
  PaperTradingEngine
    ↓
  PortfolioEngine

Forbidden:
  Portfolio → Strategy
  Risk → Indicator
  Indicator → Portfolio
  Strategy → PaperTrading
  Strategy → Risk
```

### Test Coverage

79 unit tests covering all 11 portfolio metrics + engine, manager, allocation, rebalancer, performance.

---

## Execution Flow

```
1. Market tick arrives via EventBus or scheduler
    ↓
2. MarketDataService provides latest prices
    ↓
3. IndicatorEngine calculates technical indicators
    ↓
4. StrategyEngine evaluates strategies → produces Signal
    ↓
5. StrategyValidator checks signal integrity
    ↓
6. RiskEngine validates signal → RiskDecision
       ├── REJECTED → log, notify, stop
       ├── APPROVED → proceed with signal
       └── MODIFIED → apply position sizing
    ↓
7. PaperTradingEngine executes approved signal
       ├── OrderSimulator validates
       ├── ExecutionSimulator matches/fills
       ├── PortfolioTracker updates balances
       └── PaperPositionManager updates positions
    ↓
8. PortfolioEngine takes snapshot, computes metrics
    ↓
9. Events emitted for external consumers
    ↓
10. Research & Validation Layer validates before live trading
```

---

## Research & Validation Layer

The Research & Validation Layer validates trading systems **before** live trading.
No real exchange interaction. No authenticated APIs. No live orders.

### Dependency Graph

```
                     BacktestEngine
                    /      |       \
            Indicator   Strategy    Risk
            Engine      Engine      Engine
                \         |         /
                 BacktestResult
                       |
            ┌──────────┼──────────┐
            |          |          |
      Optimization   WalkForward  ForwardTesting
        Engine        Engine        Engine
```

### Phase 5.1 — Backtesting Engine

#### Purpose

Simulates historical trading: candle-by-candle walkthrough with
commission, slippage, latency, partial fills. Produces performance reports.

#### Architecture

```
BacktestEngine (orchestrator)
  ├── MarketSimulator — simulates order fills
  │     ├── Commission (configurable %)
  │     ├── Slippage (gaussian around config %)
  │     ├── Latency (configurable ms)
  │     └── Partial fills (configurable probability)
  ├── EquityCurve — tracks equity over time
  ├── ReportGenerator — builds PerformanceReport
  │     ├── Returns (total, annualized, %)
  │     ├── Ratios (Sharpe, Sortino, Profit Factor)
  │     ├── Drawdown (max, %)
  │     ├── Trade stats (win rate, avg win/loss, largest)
  │     └── Costs (commission, slippage)
  └── BacktestRunner — multi-strategy execution
        ├── run() — sequential
        └── run_parallel() — concurrent (asyncio.gather)
```

#### Backtest Loop

```
1. Fetch historical OHLCV from MarketDataService
2. For each candle in chronological order:
   a. Update IndicatorContext with current candle
   b. Calculate all required indicators
   c. Build StrategyContext
   d. Evaluate strategy → Signal
   e. If HOLD → skip to next candle
   f. RiskEngine validates signal
   g. If REJECTED → log, skip
   h. MarketSimulator fills order (commission, slippage, partial fill)
   i. Record trade, update equity curve
3. Compute PerformanceReport
```

#### Components

| Component | Responsibility |
|-----------|---------------|
| `BacktestEngine` | Central orchestrator — run(), manages loop |
| `BacktestRunner` | Multi-strategy execution (sequential/parallel) |
| `MarketSimulator` | Simulates order fills with costs |
| `EquityCurve` | Tracks equity, computes max drawdown |
| `ReportGenerator` | Builds performance reports, exports JSON/CSV/MD |
| `BacktestConfig` | Immutable config (dates, capital, fees, slippage) |
| `BacktestTrade` | Immutable trade record (entry/exit, PnL, costs) |
| `PerformanceReport` | Comprehensive performance metrics |
| `BacktestResult` | Complete backtest output (trades, equity, metrics) |

#### Performance Metrics

| Metric | Formula |
|--------|---------|
| Total Return | `final_equity - initial_capital` |
| Total Return % | `(final_equity / initial_capital - 1) * 100` |
| Annualized Return | `total_return_pct / (years)` |
| Sharpe Ratio | `(avg_daily_return - risk_free_rate) / stddev(returns) * sqrt(365)` |
| Sortino Ratio | `(avg_daily_return - risk_free_rate) / downside_stddev(returns)` |
| Max Drawdown | Maximum peak-to-trough decline |
| Win Rate | `winning_trades / total_trades` |
| Profit Factor | `sum(wins) / abs(sum(losses))` |

#### Test Coverage — 85 tests

### Phase 5.2 — Replay Engine

#### Purpose

Replays historical market data tick-by-tick at controlled speed.
Connects strategies for simulation. Supports pause/resume/step modes.

#### Architecture

```
ReplayEngine
  ├── ReplayClock — timing control
  │     ├── Speed multiplier (1x, 2x, 5x, 10x, 100x)
  │     ├── Pause / Resume
  │     └── Step mode (one tick at a time)
  ├── ReplayScheduler — session management
  │     ├── create / start / pause / resume / stop
  │     └── Multiple concurrent sessions
  └── ReplaySession — immutable session state

Output: AsyncGenerator[ReplayTick, None]
```

#### Speed Control

| Speed | Wait Time (1m candle) |
|-------|----------------------|
| 1x | 60s real-time |
| 2x | 30s |
| 5x | 12s |
| 10x | 6s |
| 100x | 0.6s |
| Step | No wait (manual advance) |

#### Components

| Component | Responsibility |
|-----------|---------------|
| `ReplayEngine` | Fetches candles, yields ticks at controlled speed |
| `ReplayClock` | Timing: speed multiplier, pause/resume, step mode |
| `ReplayScheduler` | Session lifecycle management |
| `ReplayConfig` | Immutable config (exchange, symbols, timeframe, speed) |
| `ReplayTick` | Single tick of replayed data (OHLCV + trades + orderbook) |
| `ReplaySession` | Immutable session state (index, status, config) |

#### Test Coverage — 62 tests

### Phase 5.3 — Optimization Engine

#### Purpose

Discovers optimal strategy parameters. Supports grid search, random search,
and Bayesian optimization (interface ready).

#### Architecture

```
Optimizer
  ├── ParameterGenerator — generates parameter combinations
  │     ├── generate_grid() — exhaustive cartesian product
  │     ├── generate_random() — random sampling
  │     └── expand_grid/expand_random — multi-param expansion
  ├── ObjectiveFunctions — evaluates backtest results
  │     ├── sharpe, pnl, profit_factor
  │     └── max_drawdown (negated), sortino, win_rate
  ├── method: grid_search()
  ├── method: random_search()
  └── method: bayesian_search() — interface stub (random fallback)

OptimizationRunner — job management
  ├── submit() — run optimization
  ├── get_result() — retrieve report
  └── list_jobs() — all jobs
```

#### Search Methods

| Method | Description | Use Case |
|--------|-------------|----------|
| Grid Search | Exhaustive cartesian product | Small parameter spaces |
| Random Search | Random sampling with iteration limit | Large spaces |
| Bayesian | Interface stub (random fallback) | Future: informed search |

#### Objective Functions

| Objective | Direction | Notes |
|-----------|-----------|-------|
| `sharpe` | Maximize | Risk-adjusted return |
| `pnl` | Maximize | Total profit |
| `profit_factor` | Maximize | Win/loss ratio |
| `max_drawdown` | Minimize | Negated for maximization |
| `sortino` | Maximize | Downside-risk adjusted |
| `win_rate` | Maximize | % of winning trades |

#### Components

| Component | Responsibility |
|-----------|---------------|
| `Optimizer` | Central orchestrator — grid/random/bayesian search |
| `OptimizationRunner` | Job lifecycle management |
| `ParameterSpace` | Parameter type, range, step, categories |
| `ParameterGenerator` | Grid/random value generation |
| `ObjectiveFunctions` | Objective computation from BacktestResult |
| `OptimizationJob` | Immutable job definition |
| `OptimizationResult` | Single trial result |
| `OptimizationReport` | Complete optimization output |

#### Test Coverage — 49 tests

### Phase 5.4 — Walk Forward Analysis

#### Purpose

Detects overfitting by testing parameter stability across rolling
train/test windows. Validates strategy generalization.

#### Architecture

```
WalkForwardEngine
  ├── WindowGenerator — creates rolling train/test splits
  │     └── generate() — configurable window size, step, overlap
  ├── analyze() — full walk-forward pipeline
  │     ├── For each window:
  │     │   ├── Optimize on train → best params
  │     │   └── Backtest on test → out-of-sample performance
  │     └── Compute overfitting score
  └── compute_overfitting() — metrics
        ├── Train/test performance gap
        └── Parameter stability (stddev across windows)
```

#### Window Structure

```
|←←←← Train →→→→|←← Test →→|  ← Window 1
                 |←←←← Train →→→→|←← Test →→|  ← Window 2
                                      ...
```

| Parameter | Default | Description |
|-----------|---------|-------------|
| `train_duration_days` | 90 | Length of training window |
| `test_duration_days` | 30 | Length of out-of-sample test |
| `step_days` | 30 | Step between window starts |

#### Overfitting Score

| Score | Meaning |
|-------|---------|
| 0-20 | Good generalization |
| 20-50 | Moderate overfitting |
| 50-80 | Significant overfitting |
| 80-100 | Extreme overfitting — strategy may not transfer |

Score formula: `max(0, min(100, (avg_train - avg_test) * 100))` with
parameter stability penalty (high parameter variance = higher score).

#### Components

| Component | Responsibility |
|-----------|---------------|
| `WalkForwardEngine` | Central orchestrator — analyze() |
| `WindowGenerator` | Generates rolling train/test windows |
| `WalkForwardWindow` | Single train/test window definition |
| `WalkForwardResult` | Result for one window (train + test) |
| `WalkForwardReport` | Complete analysis with overfitting score |

#### Test Coverage — 24 tests

### Phase 5.5 — Forward Testing

#### Purpose

Runs strategies on live market data through PaperTradingEngine.
Compares expected vs executed outcomes (price, PnL, latency, slippage).

#### Architecture

```
ForwardTestingEngine
  ├── ForwardValidator — validation
  │     ├── validate_config() — pre-flight checks
  │     └── compare_signals() — expected vs executed comparison
  ├── run_forward_test() — main pipeline
  │     ├── Reset PaperTradingEngine with initial capital
  │     ├── Stream market ticks
  │     │   └── Each tick: indicator → strategy → risk → execute
  │     └── Compare expected vs executed
  └── ForwardSession — session management

ForwardTradeComparison — expected vs executed delta
  ├── expected_price → executed_price → slippage
  ├── expected_quantity → executed_quantity
  ├── expected_pnl → executed_pnl
  └── latency_ms
```

#### Comparison Metrics

| Metric | Formula |
|--------|---------|
| Slippage | `abs(expected_price - executed_price)` |
| Slippage (bps) | `(|expected - executed| / expected) * 10000` |
| Signal Match Rate | `executed_signals / total_signals` |
| Avg Latency | `avg(latency_ms for all trades)` |
| PnL Delta | `expected_pnl - executed_pnl` |

#### Components

| Component | Responsibility |
|-----------|---------------|
| `ForwardTestingEngine` | Central orchestrator — run_forward_test() |
| `ForwardValidator` | Config validation, signal comparison |
| `ForwardSession` | Session lifecycle tracking |
| `ForwardTestConfig` | Immutable test configuration |
| `ForwardTradeComparison` | Expected vs executed trade delta |
| `ForwardTestResult` | Complete forward test output |

#### Test Coverage — 83 tests

---

## System Validation Layer

### Purpose

Validates the complete trading system as one integrated whole.
No new features — only verification that every subsystem works correctly,
handles failures gracefully, and performs within production tolerances.

### Architecture

```
SystemValidator (orchestrator)
  ├── PipelineValidator
  │     ├── Pipeline A: MarketData → Indicator → Strategy → Risk → PaperTrading → Portfolio
  │     └── Pipeline B: Historical Data → Backtest → Optimization → WalkForward → ForwardTest
  ├── IntegrationRunner — cross-subsystem integration checks
  ├── BenchmarkRunner — engine performance benchmarks
  ├── StressRunner — load testing (10 → 1000 symbols)
  ├── FailureRunner — failure simulation (13 scenarios)
  ├── LatencyProfiler — p50/p95/p99 latency tracking
  ├── MemoryProfiler — memory usage tracking (tracemalloc)
  ├── PerformanceMetrics — aggregate performance statistics
  ├── HealthDashboard — real-time subsystem health checks
  └── ValidationReport — multi-format report generation
```

### Validated Pipelines

**Pipeline A — Trading Flow:**
```
Collector → Normalizer → Persistence → MarketDataService
  → IndicatorEngine → StrategyEngine → RiskEngine
  → PaperTradingEngine → PortfolioEngine → EventBus
```

**Pipeline B — Research Flow:**
```
Historical Data → Backtesting → Optimization
  → Walk Forward → Forward Testing → Performance Report
```

### Integration Tests (Phase 6.1-6.2)

Each test validates that two or more subsystems work together correctly:

| Integration | What It Validates |
|------------|------------------|
| Market → Indicator | OHLCV data feeds correctly into indicator calculations |
| Indicator → Strategy | Indicator values produce valid strategy signals |
| Strategy → Risk | Signals pass through risk validation |
| Risk → Paper Trading | Approved signals execute through paper engine |
| Paper Trading → Portfolio | Executed trades update portfolio metrics |
| Backtest → Optimization | Backtest results feed parameter optimization |
| Backtest → Walk Forward | Historical data splits correctly for WFA |

### Failure Recovery Tests (Phase 6.4)

| Scenario | Expected Behavior |
|----------|------------------|
| Redis unavailable | Cache fallback, no crash, log warning |
| Postgres unavailable | Serve cached data, retry, no crash |
| EventBus subscriber crash | Other handlers unaffected, log error |
| Collector timeout | Retry with backoff, no crash |
| Exchange timeout | Return cached data, no crash |
| Invalid market data | Skip bad data, log warning |
| Corrupted candles | Validate before processing, reject bad |
| Out-of-order timestamps | Sort buffers, handle gracefully |
| Duplicate trades | Deduplicate, log warning |
| Slow indicator | Timeout isolation, continue pipeline |
| Slow strategy | Timeout isolation, continue pipeline |
| Memory pressure | Reduce batch sizes, trigger GC |
| Queue overflow | Backpressure, drop oldest, no crash |

### Stress Tests (Phase 6.3)

| Symbol Count | Verifies |
|-------------|----------|
| 10 | Baseline performance |
| 50 | Moderate load |
| 100 | Heavy load |
| 250 | High throughput |
| 500 | Stress threshold |
| 1000 | Maximum capacity |

**Measured:** CPU, RAM, latency (avg/p95/p99), throughput, dropped events, queue size.

### Long-Run Tests

| Duration | Verifies |
|----------|----------|
| 1 hour (simulated) | No memory leaks |
| 6 hours (simulated) | No task leaks |
| 24 hours (simulated) | No deadlocks |
| 72 hours (simulated) | No duplicate events |

### Benchmarks (Phase 6.5)

| Component | What's Measured |
|-----------|----------------|
| Indicator Engine | Latency per indicator (all 17) |
| Strategy Engine | Latency per strategy (all 8) |
| Risk Engine | Latency per risk model (all 12) |
| Portfolio Engine | Latency per metric (all 11) |
| Backtesting | 1000/5000/10000 candle throughput |
| Replay Engine | Tick throughput per second |
| Optimization | Grid search iterations/second |

### Performance Metrics Collected

| Metric | Collection Method |
|--------|------------------|
| Average latency | Per-operation timing |
| P95 latency | Percentile calculation |
| P99 latency | Percentile calculation |
| Peak RAM | tracemalloc snapshots |
| Average RAM | Sequential snapshots |
| Peak CPU | Process CPU times |
| Average CPU | Sequential sampling |
| Events/sec | Throughput counter |
| Candles/sec | Backtest throughput |
| Orders/sec | Paper trading throughput |
| Trades/sec | Execution throughput |

### Components

| Component | Responsibility |
|-----------|---------------|
| `SystemValidator` | Top-level orchestrator, runs all validation stages |
| `PipelineValidator` | Validates end-to-end Pipeline A and B |
| `IntegrationRunner` | Cross-subsystem integration checks |
| `BenchmarkRunner` | Engine performance benchmarking |
| `StressRunner` | Load testing at increasing symbol counts |
| `FailureRunner` | Failure/recovery scenario simulation (13 scenarios) |
| `LatencyProfiler` | Per-operation latency tracking (avg/p95/p99) |
| `MemoryProfiler` | Memory usage tracking with tracemalloc |
| `PerformanceMetrics` | Aggregate performance stats collection |
| `HealthDashboard` | Subsystem health status checks |
| `ValidationReport` | Multi-format report generation (MD/JSON/CSV) |
| `TestDatasets` | Deterministic test data generators |
| `ValidationFixtures` | Mock engine/service factories |

### Test Coverage — 437 tests

---

## Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| Language | Python 3.12 | Type-hinted, async-native |
| Web Framework | FastAPI 0.115 | Async, OpenAPI, WebSocket |
| ASGI Server | uvicorn 0.32 | Production ASGI server |
| ORM | SQLAlchemy 2.0 | Async PostgreSQL ORM |
| Database | PostgreSQL 16 | Primary data store |
| Cache | Redis 7 | Caching, pub/sub, rate limiting |
| Validation | Pydantic v2 | Request/response validation |
| Migrations | Alembic | Schema versioning |
| DI | dependency-injector | IoC container |
| Scheduling | APScheduler | Background tasks |
| Testing | pytest + pytest-asyncio | Async test framework |
| Linting | Ruff | Fast Python linter |
| Formatting | Black | Deterministic formatter |
| Type Checking | mypy (strict) | Static type analysis |
| Packaging | Poetry | Dependency management |
| Containerization | Docker + Compose | Dev/prod environments |

---

## API Summary

| Method | Endpoint | Context |
|---|---|---|
| `GET` | `/health` | System |
| `GET` | `/health/ready` | System |
| `GET` | `/api/v1/market/symbols` | Market |
| `GET` | `/api/v1/market/symbols/{code}` | Market |
| `GET` | `/api/v1/market/exchanges` | Market |
| `POST` | `/api/v1/trading/orders` | Trading |
| `GET` | `/api/v1/trading/orders` | Trading |
| `GET` | `/api/v1/trading/orders/{id}` | Trading |
| `POST` | `/api/v1/trading/orders/{id}/cancel` | Trading |
| `GET` | `/api/v1/trading/positions` | Trading |
| `POST` | `/api/v1/trading/strategies` | Trading |
| `GET` | `/api/v1/trading/strategies` | Trading |
| `POST` | `/api/v1/trading/strategies/{id}/stop` | Trading |
| `POST` | `/api/v1/portfolio` | Portfolio |
| `GET` | `/api/v1/portfolio` | Portfolio |
| `POST` | `/api/v1/portfolio/{id}/balance` | Portfolio |
| `POST` | `/api/v1/portfolio/{id}/risk-check` | Portfolio |
| `POST` | `/api/v1/account/users` | Account |
| `GET` | `/api/v1/account/users/{id}` | Account |
| `POST` | `/api/v1/account/credentials` | Account |
| `GET` | `/api/v1/account/users/{id}/credentials` | Account |
| `POST` | `/api/v1/account/credentials/{id}/revoke` | Account |
| `POST` | `/api/v1/account/connections` | Account |
| `WS` | `/ws` | Real-time streaming |
