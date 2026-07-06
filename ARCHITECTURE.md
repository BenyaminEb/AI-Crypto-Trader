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
│  │  Query/Command  │  Query/Command   │  Query/Command     │  Service  │  │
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
│       │   │   └── services.py  # MarketQueryService, MarketCommandService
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
│   ├── unit/                 # 67 unit tests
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

5. **No External Dependencies:** The collector has no dependency on database, Redis,
   or event bus. It produces canonical domain models and health metrics — what
   happens to them is the caller's responsibility. This keeps the collector
   testable and focused.

---

## AI Subsystem (Future)

The AI subsystem will be a future bounded context (`domain/ai/`) that integrates with:

- **Strategy Engine** — AI-powered signal generation
- **Risk Engine** — Anomaly detection, VaR prediction
- **Market Analysis** — Pattern recognition, sentiment analysis
- **Portfolio Optimization** — Allocation recommendations

The AI subsystem will communicate via domain events and will have its own application services and infrastructure adapters (ML model serving, feature stores).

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

## Execution Engine (Future)

The Execution Engine will handle:

- Smart order routing across exchanges
- Order splitting (TWAP, VWAP)
- Slippage management
- Partial fill accumulation
- Error recovery and retry logic
- Execution quality analysis

---

## Backtesting Engine (Future)

The Backtesting Engine will:

1. Replay historical market data from the database
2. Execute strategies against historical data
3. Simulate order fills with configurable slippage and fees
4. Generate performance reports (Sharpe ratio, Sortino, CAGR, max drawdown)
5. Support parameter optimization via grid search or Bayesian optimization

---

## Paper Trading Engine (Future)

The Paper Trading Engine will:

1. Simulate a virtual exchange environment
2. Execute orders against real-time market data without real capital
3. Track virtual portfolio performance
4. Validate strategy behavior before live deployment
5. Support the same API endpoints as live trading for drop-in replacement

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
