# Crypto Trading Platform

Production-grade, event-driven, domain-driven crypto trading platform built with Python 3.12, FastAPI, and async architecture.

## Architecture

```
┌─────────────┐    ┌──────────────┐    ┌──────────────┐
│  REST API   │    │  WebSocket   │    │   CLI/Sched  │
│  (FastAPI)  │    │  (FastAPI)   │    │   Consumers  │
└──────┬──────┘    └──────┬───────┘    └──────┬───────┘
       │                  │                    │
       └──────────────────┼────────────────────┘
                          │
                   ┌──────▼──────┐
                   │ Application │
                   │  Services   │
                   │  (Use Cases)│
                   └──────┬──────┘
                          │
              ┌───────────┼───────────┐
              │           │           │
       ┌──────▼────┐ ┌───▼────┐ ┌───▼──────┐
       │  Domain   │ │Events  │ │  Ports   │
       │  Model    │ │  Bus   │ │(Adapters)│
       └───────────┘ └────────┘ └────┬─────┘
                                      │
              ┌───────────────────────┼───────────┐
              │                       │           │
       ┌──────▼──────┐      ┌────────▼───┐ ┌─────▼────┐
       │  PostgreSQL  │      │    Redis    │ │ Exchanges│
       │ (SQLAlchemy) │      │ (Cache/QS) │ │ Adapters │
       └─────────────┘      └────────────┘ └──────────┘
```

## Technology Stack

| Layer | Technology |
|---|---|
| Language | Python 3.12 |
| Web Framework | FastAPI |
| Async Runtime | asyncio (uvicorn) |
| ORM | SQLAlchemy 2.0 (async) |
| Database | PostgreSQL 16 |
| Cache/Queue | Redis 7 |
| Validation | Pydantic v2 |
| Migrations | Alembic |
| Dependency Injection | dependency-injector |
| Package Manager | Poetry |
| Testing | pytest + pytest-asyncio |
| Linting | Ruff |
| Formatting | Black |
| Type Checking | mypy (strict) |
| Containerization | Docker + Docker Compose |
| Scheduling | APScheduler |

## Project Structure

```
src/
└── crypto_trader/
    ├── api/              # FastAPI application, routes, middleware
    ├── application/      # Use cases / application services
    ├── domain/           # Domain models, aggregates, events, value objects
    ├── infrastructure/   # Database, cache, message bus, external adapters
    ├── interfaces/       # CLI, WebSocket consumers, scheduled jobs
    └── config/           # Application settings (pydantic-settings)
tests/
├── unit/                 # Unit tests (no external deps)
├── integration/          # Integration tests (DB/Redis)
├── fixtures/             # Shared test fixtures
└── mocks/                # Mock factories
```

## Quick Start

### Prerequisites

- Python 3.12+
- Poetry
- Docker & Docker Compose
- Make

### Setup

```bash
# Clone and enter the project
git clone <repo-url>
cd crypto-trader

# Copy environment config
cp .env.example .env
# Edit .env with your settings

# Install dependencies
make install

# Start infrastructure
make infra-up

# Run migrations
make migrate

# Start development server
make dev
```

## Available Commands

```bash
make help           # Show all commands
make install        # Install dependencies
make dev            # Start dev server with hot reload
make build          # Build Docker image
make up             # Start all services via Compose
make down           # Stop all services
make lint           # Run Ruff linter
make format         # Run Black formatter
make typecheck      # Run mypy
make test           # Run all tests
make test-unit      # Run unit tests only
make test-integration # Run integration tests
make coverage       # Run tests with coverage
make migrate        # Run Alembic migrations
make migrate-auto   # Auto-generate migration
make shell          # Open Python shell
```

## API Documentation

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
- Health: http://localhost:8000/health

## Domain-Driven Design

The platform is organized around bounded contexts:

| Context | Description |
|---|---|
| **Market** | Price feeds, order books, market data, symbols |
| **Trading** | Orders, executions, positions, strategies |
| **Portfolio** | Balances, risk metrics, P&L, allocations |
| **Account** | API keys, exchange connections, user settings |

Each context has its own:
- **Domain entities and value objects**
- **Domain events and handlers**
- **Repository interfaces (ports)**
- **Application services (use cases)**

## Event-Driven Design

The platform uses an internal event bus for asynchronous communication between bounded contexts:

```
OrderPlaced ──► PortfolioService.updateBalances()
              ─► TradingService.evaluateStrategy()
              ─► MarketService.refreshOrderBook()

PriceUpdated ──► TradingService.evaluateEntries()
              ─► PortfolioService.revaluePositions()
```

Events are published to Redis for cross-process delivery and to the internal event bus for in-process handlers.

## License

Proprietary — All rights reserved.
