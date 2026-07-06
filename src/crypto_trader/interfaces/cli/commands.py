"""CLI commands for administrative operations.

Provides CLI entrypoints for:
- Running migrations
- Seeding data
- Health checks
- Manual trade operations
"""

from __future__ import annotations

import argparse
import asyncio
import sys


def main() -> None:
    """Main CLI entrypoint."""
    parser = argparse.ArgumentParser(
        description="Crypto Trading Platform CLI",
    )
    parser.add_argument(
        "--version",
        action="store_true",
        help="Show version and exit",
    )

    args = parser.parse_args()

    if args.version:
        from crypto_trader.config.settings import get_settings
        settings = get_settings()
        print(f"{settings.APP_NAME} v{settings.APP_VERSION}")
        sys.exit(0)


if __name__ == "__main__":
    main()
