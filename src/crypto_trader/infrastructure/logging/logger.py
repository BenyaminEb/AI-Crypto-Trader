"""Structured logging configuration.

Provides JSON-formatted logging for production environments
and human-readable console output for development.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any


class JsonFormatter(logging.Formatter):
    """JSON log formatter for structured logging.

    Produces single-line JSON log entries suitable for
    log aggregation systems (ELK, Datadog, etc.).
    """

    def format(self, record: logging.LogRecord) -> str:
        log_entry: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(
                record.created, tz=timezone.utc
            ).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
            "message": record.getMessage(),
        }

        if record.exc_info and record.exc_info[0]:
            log_entry["exception"] = {
                "type": record.exc_info[0].__name__,
                "message": str(record.exc_info[1]),
            }

        if hasattr(record, "extra_fields"):
            log_entry.update(record.extra_fields)  # type: ignore[attr-defined]

        return json.dumps(log_entry, default=str)


def setup_logging(
    env: str = "development",
    log_level: str = "DEBUG",
    log_file: str | None = None,
) -> None:
    """Configure application-wide logging.

    Args:
        env: Application environment (development/production).
        log_level: Minimum log level to capture.
        log_file: Optional path to a log file.
    """
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level.upper())

    # Remove existing handlers
    root_logger.handlers.clear()

    if env == "production":
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        root_logger.addHandler(handler)

        if log_file:
            file_path = Path(log_file)
            try:
                file_path.parent.mkdir(parents=True, exist_ok=True)
                file_handler = RotatingFileHandler(
                    str(file_path),
                    max_bytes=100 * 1024 * 1024,  # 100 MB
                    backup_count=5,
                )
                file_handler.setFormatter(JsonFormatter())
                root_logger.addHandler(file_handler)
            except OSError:
                logging.warning("Could not create log file at %s", log_file)
    else:
        fmt = logging.Formatter(
            "%(asctime)s [%(levelname)-8s] %(name)s:%(lineno)d — %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(fmt)
        root_logger.addHandler(handler)

    # Set specific levels for noisy libraries
    logging.getLogger("sqlalchemy.engine").setLevel(
        logging.WARNING if env == "production" else logging.INFO
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("redis").setLevel(logging.WARNING)
    logging.getLogger("apscheduler").setLevel(logging.WARNING)

    # Suppress uvicorn access logs (we have our own)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)

    logger = logging.getLogger("crypto_trader")
    logger.info(
        "Logging initialized: env=%s, level=%s",
        env,
        log_level,
    )


def get_logger(name: str) -> logging.Logger:
    """Get a named logger under the crypto_trader namespace."""
    return logging.getLogger(f"crypto_trader.{name}")
