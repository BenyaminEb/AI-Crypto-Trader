"""Application settings loaded from environment variables.

Uses pydantic-settings for validation and type coercion.
All configuration is centralized in this module.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    """Application configuration.

    All values can be overridden via environment variables
    or a .env file.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # ── Application ──────────────────────────────────────────────
    APP_NAME: str = "crypto-trader"
    APP_VERSION: str = "0.1.0"
    APP_ENV: str = "development"
    APP_DEBUG: bool = True
    APP_LOG_LEVEL: str = "DEBUG"
    APP_SECRET_KEY: str = "change-me-to-a-random-secret"
    APP_CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://localhost:8000",
    ]
    APP_TIMEZONE: str = "UTC"

    # ── Server ───────────────────────────────────────────────────
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    WORKERS: int = 4
    MAX_CONNECTIONS: int = 1000
    KEEPALIVE_TIMEOUT: int = 30

    # ── PostgreSQL ───────────────────────────────────────────────
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "crypto_trader"
    POSTGRES_PASSWORD: str = "change-me"
    POSTGRES_DB: str = "crypto_trader"
    POSTGRES_POOL_SIZE: int = 20
    POSTGRES_MAX_OVERFLOW: int = 40
    POSTGRES_POOL_TIMEOUT: int = 30
    POSTGRES_ECHO: bool = False
    POSTGRES_SCHEMA: str = "crypto_trader"

    # ── Redis ────────────────────────────────────────────────────
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: str = ""
    REDIS_SOCKET_TIMEOUT: int = 5
    REDIS_SOCKET_CONNECT_TIMEOUT: int = 5

    # ── Exchange API ─────────────────────────────────────────────
    BINANCE_API_KEY: str = ""
    BINANCE_API_SECRET: str = ""
    BINANCE_TESTNET: bool = True
    BINANCE_RATE_LIMIT: int = 1200

    COINBASE_API_KEY: str = ""
    COINBASE_API_SECRET: str = ""
    COINBASE_TESTNET: bool = True

    KRAKEN_API_KEY: str = ""
    KRAKEN_API_SECRET: str = ""
    KRAKEN_TESTNET: bool = True

    # Toobit
    TOOBIT_API_KEY: str = ""
    TOOBIT_API_SECRET: str = ""
    TOOBIT_TESTNET: bool = True

    # MEXC
    MEXC_API_KEY: str = ""
    MEXC_API_SECRET: str = ""
    MEXC_TESTNET: bool = True

    # Bitunix
    BITUNIX_API_KEY: str = ""
    BITUNIX_API_SECRET: str = ""
    BITUNIX_TESTNET: bool = True

    # LBank
    LBANK_API_KEY: str = ""
    LBANK_API_SECRET: str = ""
    LBANK_TESTNET: bool = True

    # KCEX
    KCEX_API_KEY: str = ""
    KCEX_API_SECRET: str = ""
    KCEX_TESTNET: bool = True

    # Ourbit
    OURBIT_API_KEY: str = ""
    OURBIT_API_SECRET: str = ""
    OURBIT_TESTNET: bool = True

    # ── WebSocket ────────────────────────────────────────────────
    WS_HEARTBEAT_INTERVAL: int = 30
    WS_MAX_CONNECTIONS: int = 1000
    WS_MESSAGE_QUEUE_SIZE: int = 10000

    # ── Scheduler ────────────────────────────────────────────────
    SCHEDULER_ENABLED: bool = True
    SCHEDULER_TIMEZONE: str = "UTC"
    SCHEDULER_MARKET_DATA_INTERVAL: int = 60
    SCHEDULER_HEARTBEAT_INTERVAL: int = 30

    # ── Rate Limiting ────────────────────────────────────────────
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_REQUESTS: int = 100
    RATE_LIMIT_WINDOW_SECONDS: int = 60

    # ── Monitoring ───────────────────────────────────────────────
    SENTRY_DSN: str = ""
    SENTRY_ENVIRONMENT: str = "development"
    SENTRY_TRACES_SAMPLE_RATE: float = 0.1

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    @property
    def is_development(self) -> bool:
        return self.APP_ENV == "development"

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}"
            f":{self.POSTGRES_PASSWORD}@{self.POSTGRES_HOST}"
            f":{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def redis_url(self) -> str:
        if self.REDIS_PASSWORD:
            return (
                f"redis://:{self.REDIS_PASSWORD}"
                f"@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
            )
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"

    @property
    def log_level(self) -> str:
        return "INFO" if self.is_production else self.APP_LOG_LEVEL


@lru_cache()
def get_settings() -> AppSettings:
    """Get the singleton application settings instance."""
    return AppSettings()
