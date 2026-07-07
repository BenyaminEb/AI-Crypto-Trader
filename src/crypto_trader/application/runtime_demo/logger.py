"""Runtime demo logger — structured logging to console + file.

Logs every signal, trade, rejection, portfolio update, and error.
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path


def setup_demo_logger(log_dir: Path) -> logging.Logger:
    """Configure runtime demo logger — console + file handler."""
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "runtime_demo.log"

    logger = logging.getLogger("crypto_trader.runtime_demo")
    logger.setLevel(logging.DEBUG)
    logger.handlers.clear()

    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # File handler — everything
    fh = logging.FileHandler(log_file, mode="w")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    # Console handler — info+
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    return logger
