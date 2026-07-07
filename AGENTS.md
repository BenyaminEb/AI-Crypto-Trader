# AGENTS.md — Permanent Coding Rules

> This file defines the immutable coding standards, architectural constraints, and quality gates for the AI-Crypto-Trader project. Every agent and developer MUST follow these rules without exception.

---

## 1. Domain-Driven Design Rules

### 1.1 Bounded Contexts Are Sacred

The project has exactly **four bounded contexts**. No code from one context may directly reference entities, services, or repositories from another context.

| Context | Package | Ownership |
|---|---|---|
| **Market** | `domain.market.*` | Symbols, exchanges, price feeds, order books, tickers |
| **Trading** | `domain.trading.*` | Orders, positions, strategies, trades, execution reports |
| **Portfolio** | `domain.portfolio.*` | Portfolios, balances, P&L, risk profiles, allocations |
| **Account** | `domain.account.*` | Users, API credentials, exchange connections, settings |

**Cross-context communication is ONLY permitted through:**
- Domain events (published via `EventPublisher`)
- Application-level orchestration (the `application/` layer)

### 1.2 Aggregate Rules

- **AggregateRoot** is the only entry point for modifications within its consistency boundary.
- All aggregates extend `AggregateRoot` from `domain.common.base`.
- Aggregates record domain events via `record_event()` and expose them via `pull_events()`.
- Events are published **after** the transaction commits (in the Unit of Work).
- Aggregates must enforce their own invariants — never rely on application or infrastructure code.

### 1.3 Entity Rules

- Entities have identity defined by `EntityId` (ULID-based).
- Equality is by identity, not by attributes.
- Use `__slots__` for all entities to minimize memory footprint.
- Entities are mutable, value objects are immutable.

### 1.4 Value Object Rules

- All value objects must be `@dataclass(frozen=True)` or extend `ValueObject`.
- Value objects validate themselves in `__post_init__`.
- Equality is by structural value (all attributes).
- Never assign a new identity to a value object.

### 1.5 Repository Rules

- Repository **interfaces (ports)** are defined in the domain layer.
- Repository **implementations (adapters)** live in `infrastructure/database/repositories/`.
- Repositories accept domain entities and return domain entities — never ORM models.
- Repository methods use domain types, not infrastructure types.

---

## 2. Clean Architecture / Layered Architecture Rules

### 2.1 Dependency Rule

Source code dependencies MUST point **inward**. Nothing in an inner circle can know about something in an outer circle.

```
┌──────────────────────────────────────────────┐
│  Interfaces: api/, interfaces/ (outermost)    │
│  Depends on: Application                      │
├──────────────────────────────────────────────┤
│  Application: application/                    │
│  Depends on: Domain                           │
├──────────────────────────────────────────────┤
│  Domain: domain/ (innermost)                  │
│  Depends on: Nothing                          │
├──────────────────────────────────────────────┤
│  Infrastructure: infrastructure/              │
│  Implements: Domain ports                     │
└──────────────────────────────────────────────┘
```

### 2.2 Strict Layer Violations — NEVER DO THESE

| Violation | Why It's Forbidden |
|---|---|
| Importing infrastructure from domain | Breaks dependency inversion |
| Importing HTTP/framework code in application | Couples use cases to transport |
| Importing application from domain | Domain must be independent |
| Using SQLAlchemy models in domain | Domain entities must be pure Python |
| Throwing HTTP exceptions from application | Application doesn't know about HTTP |

### 2.3 What Each Layer May Import

| Layer | May Import |
|---|---|
| `domain/` | Only Python stdlib, `ulid`, `pydantic` (for DTO patterns) |
| `application/` | `domain/`, `pydantic`, stdlib |
| `infrastructure/` | `domain/`, `application/`, `sqlalchemy`, `redis`, `httpx` |
| `api/` | `application/`, `infrastructure/`, `fastapi`, `starlette` |
| `interfaces/` | `application/`, `infrastructure/` |

---

## 3. Event-Driven Design Rules

### 3.1 Event Types

- **Domain Events** (`DomainEvent` base): Something meaningful that happened in the domain. Named in past tense (`OrderPlaced`, `PriceUpdated`).
- **Integration Events** (`IntegrationEvent` base): Cross-context events that may carry serialized payloads.
- **System Events** (`SystemEvent` base): Application lifecycle, health, and error events.

### 3.2 Event Flow

```
Aggregate.record_event(event)
  → Unit of Work commits transaction
    → EventPublisher.publish(event)
      → Registered in-process handlers execute
        → Optionally: Redis pub/sub for cross-process delivery
```

### 3.3 Event Handler Rules

- Handlers MUST be idempotent (events may be delivered more than once).
- Handlers MUST NOT fail the transaction — errors are logged, not propagated.
- Register handlers via `EventPublisher.register()` in `interfaces/consumers/event_handlers.py`.
- Handler logic should be thin — delegate to application services.

---

## 4. Async-First Policy

- All I/O-bound operations MUST be async.
- All database access uses `SQLAlchemy 2.0 async` with `asyncpg`.
- All Redis operations use `redis.asyncio`.
- All HTTP calls use `httpx.AsyncClient`.
- All tests use `pytest-asyncio` with `asyncio_mode = "auto"`.
- Never use `sync_to_async` wrappers — if a library is sync-only, wrap it in a thread pool.
- Event loops are never shared across processes.

---

## 5. Dependency Injection Rules

- Use `dependency-injector` (via `ApplicationContainer` in `api/deps/container.py`) for all service wiring.
- Do NOT use global singletons except for the container itself.
- Do NOT use `FastAPI`'s `request.state` for business dependencies.
- Override dependencies in tests via the container's override mechanism.
- The container wires: `uow → repositories → services → routes`.

---

## 6. Testing Requirements

### 6.1 Test Structure

```
tests/
├── unit/           # Pure unit tests — no external dependencies
│   ├── domain/     # Entities, value objects, events
│   ├── application/# Use cases with mocked repositories
│   ├── api/        # Route handlers with TestClient
│   └── infrastructure/ # Event bus, serialization
├── integration/    # Require PostgreSQL or Redis
├── fixtures/       # Shared test fixtures
└── mocks/          # Mock repositories, exchange adapters
```

### 6.2 Coverage Requirements

| Layer | Minimum Coverage |
|---|---|
| Domain entities | 90%+ |
| Domain value objects | 100% |
| Domain events | 100% |
| Application services | 80%+ |
| API routes | 70%+ |
| Infrastructure | 60%+ |

### 6.3 Testing Rules

- Unit tests MUST NOT touch the network, filesystem, or database.
- Mock all external dependencies using `unittest.mock.AsyncMock`.
- Integration tests MUST be marked with `@pytest.mark.integration`.
- Slow tests MUST be marked with `@pytest.mark.slow`.
- Every domain entity method must have at least one test.
- Every domain event must have at least one test verifying its creation.
- Test exception paths, not just happy paths.
- Use factory fixtures from `tests/conftest.py` for entity creation.

---

## 7. Coding Standards

### 7.1 Python Style

- **Line length**: 100 characters.
- **Formatting**: Black with default settings.
- **Linting**: Ruff with selected rulesets (E, W, F, I, N, UP, B, SIM, ARG, RUF, C4, EM, T20, PTH).
- **Type hints**: Required for all functions and methods. `from __future__ import annotations` in every file.
- **Naming**: `snake_case` for functions/variables, `PascalCase` for classes, `UPPER_CASE` for constants.
- **Imports**: Group as stdlib → third-party → local, separated by blank lines.
- **Docstrings**: Google-style or descriptive triple-quote for all modules, classes, and public methods.

### 7.2 File Structure

```
# Every Python file follows this structure:
"""
Module docstring describing purpose.
"""

from __future__ import annotations

# stdlib imports
import abc
from datetime import datetime, timezone
from decimal import Decimal

# third-party imports
from pydantic import BaseModel

# local imports
from crypto_trader.domain.common.base import AggregateRoot

# code...
```

### 7.3 Error Handling

- Domain exceptions extend `DomainError` (in `domain/common/exceptions.py`).
- Repository `get()` raises `EntityNotFoundError` when not found.
- Repository `get_or_none()` returns `None` when not found (no exception).
- Application services return `UseCaseResult` with `success`, `data`, `error`, `error_code`.
- HTTP layer catches domain exceptions via `add_exception_handler`.
- Never catch bare `Exception` in domain or application layers.

---

## 8. Exchange Integration Rules

### 8.1 Plugin Architecture

- Every exchange implements `BaseExchangeAdapter` from `infrastructure/exchange/base.py`.
- Exchange adapters live in `infrastructure/exchange/adapters/<exchange_name>.py`.
- Exchange discovery is registry-based — adapters self-register on import.
- No exchange-specific logic outside the adapter.

### 8.2 Exchange Interface Contract

Every adapter MUST implement:

```python
class ExchangeAdapter(BaseExchangeAdapter):
    @property
    def name(self) -> str: ...

    async def get_ticker(self, symbol: str) -> ExchangeTicker: ...
    async def get_order_book(self, symbol: str, limit: int = 100) -> dict: ...
    async def get_symbols(self) -> list[dict]: ...

    async def place_order(self, request: ExchangeOrderRequest) -> ExchangeOrderResponse: ...
    async def cancel_order(self, symbol: str, exchange_order_id: str) -> dict: ...
    async def get_order_status(self, symbol: str, exchange_order_id: str) -> ExchangeOrderResponse: ...
    async def get_open_orders(self, symbol: str | None = None) -> list[ExchangeOrderResponse]: ...

    async def get_balances(self) -> list[ExchangeBalance]: ...

    async def subscribe_ticker(self, symbols: list[str]) -> AsyncIterator[ExchangeTicker]: ...
    async def subscribe_order_book(self, symbols: list[str]) -> AsyncIterator[dict]: ...

    async def check_rate_limit(self) -> tuple[int, int]: ...
```

### 8.3 Data Normalization

All exchange data MUST be normalized to the platform's standard types before entering the domain layer:
- `ExchangeTicker` for ticker data
- `ExchangeOrderRequest` / `ExchangeOrderResponse` for orders
- `ExchangeBalance` for balances
- Raw exchange responses go in `raw_response` field only — never used for business logic.

---

## 9. Security Rules

- API credentials are encrypted at rest — never stored as plaintext.
- `ApiCredential` stores only encrypted values (`api_key_encrypted`, `api_secret_encrypted`).
- Encryption keys are managed via environment variables, never in code.
- API secrets are never logged.
- API secrets are never returned from API endpoints.
- Credential permissions are enforced via `ApiKeyPermissions` (READ, TRADE, WITHDRAW, etc.).
- CORS origins are configured via `APP_CORS_ORIGINS` environment variable.
- Rate limiting is enforced at the API gateway level (configurable via environment).
- Health endpoints do not leak sensitive information.
- WebSocket connections are authenticated (future: JWT-based).

---

## 10. Configuration Rules

- All configuration is loaded from environment variables via `pydantic-settings` in `config/settings.py`.
- Never hardcode configuration values.
- Configuration has sensible defaults for development.
- Secrets are NEVER committed to version control.
- Use `.env.example` as a template — keep it in sync with `AppSettings`.

---

## 11. Database Rules

- All tables use `UUID` primary keys with `ulid` generation.
- All tables include `created_at` and `updated_at` timestamps (timezone-aware UTC).
- All tables exist under the `crypto_trader` PostgreSQL schema.
- Use `DECIMAL(precision=32, scale=8)` for all monetary and quantity columns.
- Use `JSONB` for flexible configuration/parameter storage.
- Foreign keys are used for relationships within the same bounded context.
- Cross-context references use UUID strings (not foreign keys) to maintain bounded context independence.
- SQLAlchemy table definitions live in `infrastructure/database/tables.py`.

---

## 12. Migration Rules

- All schema changes are managed via Alembic migrations.
- Migrations are auto-generated via `make migrate-auto`.
- Migration files are reviewed before committing — never trust autogenerate blindly.
- Down migrations are required for all changes.
- Migration files are never deleted — use `downgrade` to roll back.
- Run `alembic upgrade head` before starting the application.

---

## 13. Never Violate Architectural Boundaries

**This is the most important rule.** If you are tempted to shortcut across layers, STOP. The correct approach:

1. Define the contract in the appropriate interface (domain port).
2. Implement the contract in the infrastructure layer.
3. Wire it through the dependency injection container.
4. Use events for cross-context communication.

**Examples of violations that are NEVER acceptable:**

```python
# ❌ NEVER: Importing SQLAlchemy in a domain entity
from sqlalchemy import Column  # WRONG

# ❌ NEVER: Throwing HTTP exceptions in application code
from fastapi import HTTPException  # WRONG

# ❌ NEVER: Using infrastructure from domain
from crypto_trader.infrastructure.database import Session  # WRONG

# ❌ NEVER: Domain entity depending on another context's entity
from crypto_trader.domain.trading import Order  # WRONG — use events instead

# ✅ CORRECT: Domain uses only Python types
from decimal import Decimal

# ✅ CORRECT: Application returns UseCaseResult, not HTTP
from crypto_trader.application.common import UseCaseResult

# ✅ CORRECT: Cross-context via domain events
from crypto_trader.domain.common.base import DomainEvent
```

---

# 14. Context Loading Policy

Before implementing any feature:

1. Read this AGENTS.md.

2. Read ONLY the documentation required for the current task.

Examples:

Exchange implementation
→ docs/exchanges/<exchange>.md

Architecture change
→ ARCHITECTURE.md

Product feature
→ PRODUCT.md

Roadmap implementation
→ ROADMAP.md

Testing
→ docs/testing/

Do NOT load unrelated documentation.

Keep context minimal.

If documentation conflicts with implementation,
ask for clarification instead of guessing.


---

# 15. Change Policy

Unless explicitly requested:

- Never implement more than one roadmap phase.

- Never modify unrelated modules.

- Prefer small incremental changes.

- Never refactor working code without reason.

- Never rename files or folders.

- Preserve backward compatibility.

- Existing tests must continue to pass.

- New code must include tests.

- Overall coverage must not decrease.



The project architecture is frozen.

No architectural refactoring is allowed unless explicitly requested.

Every new feature must be implemented by extending existing interfaces.

Do not replace existing components.

Do not rename modules.

Do not move packages.

Do not introduce new abstractions unless there is no existing extension point.

When in doubt, stop and explain instead of refactoring.