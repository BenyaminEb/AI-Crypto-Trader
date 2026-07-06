# PRODUCT.md — AI-Crypto-Trader Product Vision

> A professional, multi-exchange, AI-assisted crypto trading platform.
> Modular by design, plugin-based by architecture, production-ready by standard.

---

## Product Vision

AI-Crypto-Trader is a **professional-grade cryptocurrency trading platform** that enables traders to:

- Trade across **multiple exchanges** through a unified interface
- Deploy **AI-assisted trading strategies** without writing ML code
- **Backtest** strategies against historical data
- **Paper trade** strategies with simulated capital
- **Live trade** strategies with real capital
- Monitor portfolios, risk, and performance in real-time

The platform is built from the ground up as a **modular, plugin-based system** — every exchange is a plugin, every strategy is a plugin, and the architecture is designed for extension without modification.

---

## Supported Exchanges

All exchanges are integrated via the **same interface** (`BaseExchangeAdapter`). No exchange-specific logic exists outside its adapter.

| Exchange | Status | Testnet Available |
|---|---|---|
| **Toobit** | 🔜 Planned | Yes |
| **Ourbit** | 🔜 Planned | Yes |
| **Bitunix** | 🔜 Planned | Yes |
| **MEXC** | 🔜 Planned | Yes |
| **LBank** | 🔜 Planned | Yes |
| **KCEX** | 🔜 Planned | Yes |

### Adding New Exchanges

Future exchanges are installable as **plugins**. To add a new exchange:

1. Create a new adapter file in `infrastructure/exchange/adapters/`
2. Implement the `BaseExchangeAdapter` interface (about 15 methods)
3. Register the exchange metadata in the database
4. Add API key environment variables

No core platform code changes are required.

### Why Plugin-Based?

- **Clean separation** — exchange logic stays contained
- **Independent deployment** — each adapter ships and versions independently
- **Community contributions** — third-party exchanges can be added without forking
- **Risk isolation** — a bug in one adapter cannot affect others
- **Testing simplicity** — each adapter has its own test suite and mock data

---

## Exchange Interface Contract

Every exchange adapter must implement the following capabilities:

### Market Data

| Method | Description |
|---|---|
| `get_ticker(symbol)` | Latest price, bid, ask, 24h volume |
| `get_order_book(symbol, limit)` | Order book depth snapshot |
| `get_symbols()` | Available trading pairs with precision |

### Trading

| Method | Description |
|---|---|
| `place_order(request)` | Submit market, limit, stop orders |
| `cancel_order(symbol, id)` | Cancel an open order |
| `get_order_status(symbol, id)` | Check order state |
| `get_open_orders(symbol)` | List all open orders |

### Account

| Method | Description |
|---|---|
| `get_balances()` | All asset balances |

### Real-Time Streaming

| Method | Description |
|---|---|
| `subscribe_ticker(symbols)` | Real-time ticker stream |
| `subscribe_order_book(symbols)` | Real-time order book stream |

### Rate Limiting

| Method | Description |
|---|---|
| `check_rate_limit()` | Remaining calls and reset time |

**All exchanges MUST:** normalize responses to platform types, handle authentication, respect rate limits, and support testnet mode.

---

## Project Goals

### 1. Professional Crypto Trading Platform

- **Production-grade** — designed for 24/7 operation with monitoring, alerting, and disaster recovery
- **High performance** — async from top to bottom, sub-millisecond domain logic
- **Reliable** — transactional consistency via Unit of Work, idempotent event handlers
- **Observable** — structured logging, Prometheus metrics, distributed tracing

### 2. Multi-Exchange

- Trade on **all major exchanges** through one unified API
- **Smart order routing** (future) — route orders to the best available exchange
- **Arbitrage** (future) — detect and execute cross-exchange price differences
- **Unified portfolio** — see all balances across all exchanges in one place

### 3. AI-Assisted Trading

- **Machine learning signals** — price direction, volatility prediction, anomaly detection
- **Ensemble strategies** — combine multiple ML models for robust signals
- **Continuous learning** — models retrain periodically on new data
- **Explainability** — understand why the AI made a recommendation
- **Human oversight** — AI suggests, human decides (configurable)

### 4. Backtesting

- **Historical simulation** — test strategies against years of historical data
- **Realistic fills** — configurable slippage, fees, latency, partial fills
- **Comprehensive metrics** — Sharpe, Sortino, Calmar, drawdown, win rate, profit factor
- **Parameter optimization** — grid search, Bayesian optimization
- **Reproducible** — same data + same strategy = same results, always

### 5. Paper Trading

- **Virtual exchange** — trade with simulated capital in real-time
- **Real market data** — use live exchange data for realistic fills
- **Same API** — drop-in replacement for live trading, zero code changes
- **Performance tracking** — full P&L, win rate, and risk metrics
- **Safe experimentation** — test new strategies without financial risk

### 6. Live Trading

- **Direct exchange integration** — trade with real capital on real exchanges
- **Low latency** — order placement in under 1 second end-to-end
- **Risk controls** — automatic safeguards against catastrophic loss
- **Graceful degradation** — exchange outages handled without data loss
- **Audit trail** — every trade, every decision, every event recorded immutably

### 7. Modular

- **Domain-Driven Design** — each business capability is a self-contained bounded context
- **Clean Architecture** — dependency inversion keeps the domain pure
- **Event-Driven** — bounded contexts communicate through events, not direct calls
- **Plug-and-play** — swap implementations by changing the DI container configuration

### 8. Plugin-Based

- **Exchange plugins** — add new exchanges without modifying core code
- **Strategy plugins** — write strategies as self-contained Python classes
- **Indicator plugins** — add custom technical indicators
- **Notification plugins** — add new notification channels (Telegram, Discord, email, Slack)
- **Storage plugins** — swap PostgreSQL for another database by implementing the repository ports

### 9. Production Ready

- **Docker + Kubernetes** — containerized from day one
- **CI/CD** — automated testing, building, and deployment
- **Monitoring** — Prometheus + Grafana for system and trading metrics
- **Alerting** — automated alerts for risk events, exchange disconnects, system issues
- **Backup & recovery** — automated database backups with tested restore procedures
- **Security** — encrypted credentials, API key permissions, rate limiting, audit logging

---

## Architecture Principles

### Domain-Driven Design

The platform is organized around **bounded contexts** — each representing a distinct business capability:

```
┌─────────────────────────────────────────────────────────┐
│  MARKET     │  TRADING    │  PORTFOLIO  │  ACCOUNT      │
│  Context    │  Context    │  Context    │  Context      │
├─────────────┼─────────────┼─────────────┼───────────────┤
│ Symbols     │ Orders      │ Portfolios  │ Users         │
│ Exchanges   │ Positions   │ Balances    │ API Keys      │
│ Tick Prices │ Strategies  │ Risk Prof.  │ Connections   │
│ Order Books │ Trades      │ P&L         │ Settings      │
│ Candles     │ Exec Reports│ Allocations │ Permissions   │
└─────────────┴─────────────┴─────────────┴───────────────┘
```

Each context is **independently deployable, testable, and evolvable**.

### Clean Architecture

Dependencies point **inward** — the domain layer knows nothing about HTTP, databases, or external APIs:

```
Interfaces (API, CLI, WS)  →  Application (Use Cases)  →  Domain (Entities)
                                                              ↑
Infrastructure (DB, Redis, Exchange Adapters) ──────────────────┘
```

### Event-Driven Communication

Bounded contexts communicate through **domain events**:

```
Trading Context: OrderPlaced
    → Portfolio Context: Update balances
    → Strategy Engine: Evaluate next entry
    → Notification: Send alert

Market Context: PriceUpdated
    → Trading Context: Re-evaluate stop losses
    → Portfolio Context: Revalue positions
    → Risk Engine: Check risk thresholds
```

---

## Product Capabilities Matrix

| Capability | Phase | Status |
|---|---|---|
| Core architecture (DDD, Clean, Event-Driven) | 1 | ✅ Done |
| PostgreSQL + Redis infrastructure | 1 | ✅ Done |
| REST API + WebSocket | 1 | ✅ Done |
| Docker + CI/CD | 1 | ✅ Done |
| Exchange adapters (Toobit, Ourbit, Bitunix, MEXC, LBank, KCEX) | 2 | 🔜 Planned |
| Real-time market data pipeline | 3 | 🔜 Planned |
| Historical data storage | 3 | 🔜 Planned |
| Paper trading engine | 4 | 🔜 Planned |
| Backtesting engine | 5 | 🔜 Planned |
| Strategy engine | 6 | 🔜 Planned |
| Built-in strategy templates | 6 | 🔜 Planned |
| Risk management system | 7 | 🔜 Planned |
| Portfolio management | 8 | 🔜 Planned |
| AI/ML signal generation | 9 | 🔜 Planned |
| AI-driven strategies | 9 | 🔜 Planned |
| Kubernetes deployment | 10 | 🔜 Planned |
| Monitoring + alerting | 10 | 🔜 Planned |
| Security hardening | 10 | 🔜 Planned |
| Telegram bot | Future | 🔮 Vision |
| Web dashboard | Future | 🔮 Vision |
| Mobile app | Future | 🔮 Vision |

---

## Target Users

| Persona | Needs | How We Serve |
|---|---|---|
| **Individual Trader** | Simple multi-exchange trading, basic automation | REST API, paper trading, built-in strategies |
| **Quantitative Trader** | Custom strategies, backtesting, optimization | Strategy engine, backtesting, parameter optimization |
| **Institutional Trader** | Risk management, audit trail, compliance | Risk engine, immutable audit log, permission system |
| **AI/ML Engineer** | Train models, deploy signals | Feature pipeline, model serving, signal quality tracking |
| **Exchange Operator** | Add new exchange | Plugin architecture, clear adapter interface |

---

## Competitive Advantages

1. **Multi-exchange from day one** — not an afterthought, but a core architectural decision
2. **Plugin-based exchange architecture** — add any exchange without forking or modifying core
3. **Clean DDD + Clean Architecture** — maintainable at 100,000+ lines of code
4. **Async-first** — handles thousands of simultaneous connections efficiently
5. **AI-native** — ML integration is a first-class bounded context, not a bolt-on
6. **Production-ready foundation** — Docker, CI/CD, monitoring, and security built-in from phase 1
7. **Event-driven** — real-time reactions to market conditions without polling
8. **Open plugin ecosystem** — community can build and share exchange adapters, strategies, and indicators

---

## Technical Differentiators

| Aspect | AI-Crypto-Trader | Typical Trading Bot |
|---|---|---|
| Architecture | DDD + Clean Architecture | Script or monolith |
| Exchange integration | Plugin-based, unified interface | Hardcoded per exchange |
| Testing | 67+ unit tests, integration tests | Minimal or none |
| Async | Async from top to bottom (asyncio) | Synchronous or hybrid |
| Database | PostgreSQL (ACID) | SQLite or file-based |
| Event-driven | Full event bus in-process + Redis | Callbacks or polling |
| AI integration | First-class bounded context | Separate script |
| Scalability | Designed for 100k+ LOC | Typically < 10k LOC |
