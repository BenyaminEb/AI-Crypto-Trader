#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

start=$(date +%s)

# ── Activate virtual environment ──
if [ -d .venv ]; then
  . .venv/bin/activate
fi

# ── Set Python path ──
export PYTHONPATH="${PYTHONPATH:-}:${PWD}/src"

# ── Run demo ──
.venv/bin/python3 scripts/runtime_demo.py "$@"
exit_code=$?

# ── Summary ──
end=$(date +%s)
duration=$(( end - start ))

echo ""
echo "═══════════════════════════════════════════"
echo " runtime_demo finished in ${duration}s (exit: ${exit_code})"
echo "═══════════════════════════════════════════"

exit ${exit_code}
