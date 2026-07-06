#!/bin/bash
# ──────────────────────────────────────────────
# Docker container entrypoint
# ──────────────────────────────────────────────
set -euo pipefail

echo "Starting Crypto Trading Platform..."

# Run migrations on startup (optional, controlled by env var)
if [ "${RUN_MIGRATIONS:-false}" = "true" ]; then
    echo "Running database migrations..."
    alembic upgrade head
    echo "Migrations complete."
fi

# Execute the main command
exec "$@"
