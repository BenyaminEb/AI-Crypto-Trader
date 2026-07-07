#!/usr/bin/env python3
"""Live Monitoring Dashboard — FastAPI + WebSocket.

Usage:
    python3 scripts/dashboard.py
    python3 scripts/dashboard.py --port 8080 --host 0.0.0.0
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "src"))

# Load plugins
from crypto_trader.application.indicators.loader import load_all_indicators
from crypto_trader.application.strategy.loader import load_all_strategies

# Import dashboard
from crypto_trader.dashboard import create_app, DashboardConfig

# Import runtime
from crypto_trader.application.integration import RuntimeConfig, TradingRuntime

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-8s | %(message)s")
logger = logging.getLogger("dashboard")


def main():
    parser = argparse.ArgumentParser(description="Live Trading Dashboard")
    parser.add_argument("--host", default="0.0.0.0", help="Bind address")
    parser.add_argument("--port", type=int, default=8080, help="Bind port")
    parser.add_argument("--data-dir", default="runtime_output", help="Path to runtime_output/ directory")
    args = parser.parse_args()

    # Load plugins
    logger.info("Loading plugins...")
    ni = load_all_indicators()
    ns = load_all_strategies()
    logger.info("Loaded %d indicators, %d strategies", ni, ns)

    # Create dashboard app — reads from data dir, no runtime needed
    cfg = DashboardConfig(host=args.host, port=args.port)
    cfg.data_dir = args.data_dir
    app = create_app(config=cfg)

    # Start
    import uvicorn
    logger.info("Dashboard starting on %s:%d", args.host, args.port)
    logger.info("Open http://localhost:%d in browser", args.port)
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
