# Exchange Client Layer

The Exchange Client Layer is the **lowest** layer in the exchange
integration stack. It is responsible **only** for communicating with
exchange APIs — no business logic, no normalisation, no persistence.

## Architecture

```
┌──────────────────────────────────────────────────┐
│              Exchange Adapter Layer               │
│    (Normalisation. Business logic. DTO mapping)   │
├──────────────────────────────────────────────────┤
│              Exchange Client Layer                │
│    (HTTP. Auth. Retry. Rate limiting. Raw JSON)   │
├──────────────────────────────────────────────────┤
│              Exchange API (Remote)                │
│    (REST / WebSocket endpoints)                   │
└──────────────────────────────────────────────────┘
```

## Client Lifecycle

1. **Config**: `ExchangeClientConfig` is created per exchange
2. **Create**: `ExchangeClientFactory.create("toobit")` instantiates the client
3. **Connect**: Client lazily creates `httpx.AsyncClient` on first request
4. **Use**: Call methods like `fetch_ticker()`, `load_markets()`
5. **Close**: `client.close()` releases the connection pool

## HTTP Flow

```
_request(method, path, ...)
  │
  ├─► _ensure_client() — lazy-init httpx.AsyncClient
  │     • Connection pool (max 20 connections)
  │     • Keep-alive (30s expiry)
  │     • Timeout (configurable, default 30s)
  │     • User-Agent header
  │
  ├─► _rate_limiter.acquire() — token bucket
  │     • Capacity: config.rate_limit_requests
  │     • Refill: rate_limit_requests / rate_limit_window
  │     • Async-safe via asyncio.Lock
  │
  ├─► _build_request_args() → dict
  │     • Method, URL, params, JSON body
  │     • _sign() hook for auth headers
  │
  ├─► client.request(**args)
  │
  └─► Error mapping:
        • 429 → RateLimitError
        • 401/403 → AuthenticationError
        • 500+ → ExchangeUnavailableError (with retry)
        • Timeout → TimeoutError (with retry)
        • Network → NetworkError (with retry)
        • Invalid JSON → InvalidResponseError
        • Other 4xx → ExchangeError
```

## Retry Strategy

| Error Type | Retry? | Backoff |
|---|---|---|
| Timeout | Yes (3×) | Exponential: 1s, 2s, 4s + jitter |
| Network error | Yes (3×) | Exponential: 1s, 2s, 4s + jitter |
| 5xx (server error) | Yes (3×) | Exponential: 1s, 2s, 4s + jitter |
| 429 (rate limit) | No | Raises immediately with Retry-After |
| 401/403 (auth) | No | Raises immediately |
| 4xx (other) | No | Raises immediately |

## Authentication Flow

The `_sign()` method in `BaseExchangeClient` is a hook that subclasses
override to add exchange-specific authentication (API key headers,
HMAC signatures, etc.).

The default implementation adds:
```
X-MBX-APIKEY: <api_key>
```

Trading endpoints will require signed requests in a future phase.

## Error Handling

All error types extend `ExchangeClientError`:

| Exception | Cause |
|---|---|
| `ExchangeError` | Generic API error |
| `NetworkError` | DNS / connection failure |
| `TimeoutError` | Request timeout |
| `RateLimitError` | HTTP 429 (includes `retry_after`) |
| `AuthenticationError` | HTTP 401/403 |
| `ExchangeUnavailableError` | HTTP 5xx |
| `InvalidResponseError` | Malformed JSON |

## Endpoints by Exchange

### Toobit
| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/v3/ping` | Health check |
| `GET` | `/api/v3/time` | Server time |
| `GET` | `/api/v3/exchangeInfo` | Market list |
| `GET` | `/api/v3/ticker/24hr` | 24hr ticker |
| `GET` | `/api/v3/klines` | OHLCV data |
| `GET` | `/api/v3/depth` | Order book |
| `GET` | `/api/v3/trades` | Recent trades |
| `GET` | `/api/v3/fundingRate` | Funding rate |
| `GET` | `/api/v3/openInterest` | Open interest |

### MEXC
Same endpoint structure as Toobit (Binance-compatible API).

### Bitunix
Same endpoint structure as Toobit (Binance-compatible API).

### LBank
Same endpoint structure as Toobit (Binance-compatible API).

### KCEX
Same endpoint structure as Toobit (Binance-compatible API).

### Ourbit
Same endpoint structure as Toobit (Binance-compatible API).

## Configuration

All clients read from `ExchangeClientConfig`:

```python
@dataclass(frozen=True)
class ExchangeClientConfig:
    exchange_name: str
    api_key: str
    api_secret: str
    base_url: str
    timeout: float = 30.0
    retry_count: int = 3
    retry_backoff_base: float = 1.0
    retry_backoff_max: float = 30.0
    rate_limit_requests: int = 1200
    rate_limit_window: float = 60.0
    testnet: bool = True
    user_agent: str = "AI-Crypto-Trader/0.1.0"
```
