#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

# Activate venv if exists
if [ -d .venv ]; then
    source .venv/bin/activate
fi

export PYTHONPATH="${PYTHONPATH:-}:${PWD}/src"

echo "==============================================="
echo "  AI Crypto Trader — Dashboard"
echo "  URL: http://localhost:8080"
echo "==============================================="
echo ""

.venv/bin/python3 scripts/dashboard.py "$@"
