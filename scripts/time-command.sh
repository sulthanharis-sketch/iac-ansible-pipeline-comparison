#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 2 ]]; then
    echo "Usage: $0 RESULT_FILE COMMAND [ARGS...]"
    exit 2
fi

RESULT_FILE="$1"
shift

python3 - "$RESULT_FILE" "$@" <<'PY'
import csv
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

result_file = Path(sys.argv[1])
command = sys.argv[2:]

timeout_value = os.environ.get(
    "TIME_COMMAND_TIMEOUT_SEC", "900"
)

try:
    timeout_sec = float(timeout_value)
    if not 0 < timeout_sec < float("inf"):
        raise ValueError()
except ValueError:
    print("ERROR: Timeout harus angka positif.", file=sys.stderr)
    sys.exit(2)

if result_file.exists():
    print(
        f"ERROR: File hasil sudah ada: {result_file}",
        file=sys.stderr
    )
    sys.exit(2)

result_file.parent.mkdir(parents=True, exist_ok=True)

print("=" * 55, flush=True)
print(f"COMMAND : {subprocess.list2cmdline(command)}", flush=True)
print(f"TIMEOUT : {timeout_sec:.0f} seconds", flush=True)
print("STATUS  : RUNNING", flush=True)
print("=" * 55, flush=True)

start = time.perf_counter()
status = 1

try:
    completed = subprocess.run(
        command,
        timeout=timeout_sec,
        check=False
    )
    status = completed.returncode

except subprocess.TimeoutExpired:
    status = 124
    print("ERROR: Command timeout.", file=sys.stderr)

except FileNotFoundError:
    status = 127
    print("ERROR: Command not found.", file=sys.stderr)

except KeyboardInterrupt:
    status = 130
    print("ERROR: Interrupted.", file=sys.stderr)

finally:
    elapsed = time.perf_counter() - start
    duration = f"{elapsed:.3f}"

    fd, temporary = tempfile.mkstemp(
        prefix=".timing_",
        suffix=".csv",
        dir=result_file.parent
    )

    try:
        with os.fdopen(fd, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([duration, status])
            f.flush()
            os.fsync(f.fileno())

        if result_file.exists():
            raise FileExistsError(
                f"File hasil sudah ada: {result_file}"
            )

        os.replace(temporary, result_file)

    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)

    print("=" * 55, flush=True)
    print(f"DURATION: {duration} seconds", flush=True)
    print(f"EXIT CODE: {status}", flush=True)
    print(f"RESULT  : {result_file}", flush=True)
    print("=" * 55, flush=True)

sys.exit(status if status >= 0 else 128 - status)
PY
