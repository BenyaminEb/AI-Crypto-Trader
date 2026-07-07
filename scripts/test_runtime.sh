#!/usr/bin/env bash
# Run the full end-to-end runtime demo
set -euo pipefail

echo "=== Runtime Demo ==="
echo ""

# Option 1: Quick smoke test (unit tests only)
echo "1) Quick smoke test (30s)"
echo "   pytest tests/unit/application/execution/ tests/unit/application/node/ -q"
echo ""

# Option 2: Full runtime lifecycle test
echo "2) Runtime lifecycle tests"
echo "   pytest tests/integration/runtime/ -v"
echo ""

# Option 3: Acceptance test
echo "3) Acceptance test (fake market data)"
echo "   pytest tests/integration/runtime/test_acceptance.py -v"
echo ""

# Option 4: Full suite
echo "4) Full test suite (2636 tests ~75s)"
echo "   pytest tests/ --ignore=tests/integration/test_database.py -q"
echo ""

# Option 5: Python script demo
echo "5) Interactive Python demo"
echo "   python3 -c \"import asyncio; exec(open('/tmp/test_e2e_full.py').read())\""
echo ""
echo "Or just run the full e2e script:"
echo "   python3 scripts/run_e2e.py"
