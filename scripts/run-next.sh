#!/usr/bin/env bash
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR/.." || exit 1

# Explicit opt-in for infrastructure execution.
if [[ "${TA_ALLOW_AWS_EXECUTION:-}" != "YES" ]]; then
    echo "STOP: AWS execution is disabled by default."
    echo "Review README and AWS configuration first."
    exit 1
fi
export EXPERIMENT_MODE=main

LOG_DIR="results/main_experiment/logs"
mkdir -p "$LOG_DIR"

RUN_ID=$(python3 - <<'PY'
import csv
from pathlib import Path

path = Path("results/main_experiment/run_progress.csv")

with path.open(newline="", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

pending = [r["run_id"] for r in rows if r["status"] == "PENDING"]

if not pending:
    raise SystemExit("STOP: Tidak ada run PENDING.")

print(pending[0])
PY
) || exit 1

LOG_FILE="$LOG_DIR/run-${RUN_ID}-execution.log"

if [[ -e "$LOG_FILE" ]]; then
    echo "STOP: Log $LOG_FILE sudah ada. Tidak akan ditimpa."
    exit 1
fi

echo "==================================="
echo " MENJALANKAN RUN $RUN_ID"
echo "==================================="

python3 -u scripts/execute-experiment.py --execute \
  2>&1 | tee "$LOG_FILE"

RUN_EXIT=${PIPESTATUS[0]}

echo ""
echo "=== STATUS PENELITIAN ==="
python3 scripts/execute-experiment.py --check

echo ""
echo "=== RUN $RUN_ID SELESAI (EXIT CODE: $RUN_EXIT) ==="

exit "$RUN_EXIT"
