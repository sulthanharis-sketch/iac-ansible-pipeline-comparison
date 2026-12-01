#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RESULT_DIR="$PROJECT_ROOT/results/${EXPERIMENT_MODE:-integration_tests}"
if [[ "$RESULT_DIR" == *"/main" ]]; then
    RESULT_DIR="$PROJECT_ROOT/results/main_experiment"
fi
CSV_FILE="${METRICS_CSV:-$RESULT_DIR/metrics.csv}"
SCHEDULE_FILE="${SCHEDULE_CSV:-$PROJECT_ROOT/results/randomized_schedule.csv}"

if [[ $# -ne 13 ]]; then
    echo "Usage:"
    echo "$0 RUN_ID PIPELINE PIPELINE_RUN SESSION_ID PLAN APPLY ANSIBLE TOTAL DESTROY SUCCESS HTTP_STATUS ERROR_MESSAGE SSH_WAIT"
    exit 2
fi

python3 - "$CSV_FILE" "$SCHEDULE_FILE" "$@" <<'PY'
import csv
import math
import os
import sys
import tempfile
from pathlib import Path

(
    csv_path,
    schedule_path,
    run_id,
    pipeline,
    pipeline_run,
    session_id,
    plan,
    apply,
    ansible,
    total,
    destroy,
    success,
    http_status,
    error_message,
    ssh_wait,
) = sys.argv[1:]

csv_path = Path(csv_path)
schedule_path = Path(schedule_path)

FIELDS = [
    "run_id",
    "pipeline",
    "pipeline_run",
    "session_id",
    "plan_time_sec",
    "apply_time_sec",
    "ansible_time_sec",
    "total_provisioning_time_sec",
    "destroy_time_sec",
    "deployment_success",
    "http_status",
    "error_message",
    "ssh_wait_sec",
]

def fail(message):
    raise SystemExit(f"ERROR: {message}")

def parse_duration(value, name, allow_na=False):
    if allow_na and value == "N/A":
        return "N/A"

    if value == "N/A":
        return "N/A"

    try:
        number = float(value)
    except ValueError:
        fail(f"{name} bukan angka valid: {value}")

    if not math.isfinite(number) or number < 0:
        fail(f"{name} harus angka nonnegatif dan finite")

    return f"{number:.3f}"

if not schedule_path.exists():
    fail(f"Jadwal tidak ditemukan: {schedule_path}")

with schedule_path.open(newline="", encoding="utf-8") as f:
    schedule_rows = list(csv.DictReader(f))

schedule = {row["run_id"]: row for row in schedule_rows}

if run_id not in schedule:
    fail(f"run_id {run_id} tidak ada dalam jadwal")

expected = schedule[run_id]

if pipeline != expected["pipeline"]:
    fail("Pipeline tidak sesuai jadwal randomisasi")

if str(pipeline_run) != expected["pipeline_run"]:
    fail("pipeline_run tidak sesuai jadwal")

if not session_id.strip():
    fail("session_id wajib diisi")

if success not in {"0", "1"}:
    fail("deployment_success harus 0 atau 1")

plan = parse_duration(plan, "plan", allow_na=True)
apply = parse_duration(apply, "apply")
ansible = parse_duration(ansible, "ansible")
total = parse_duration(total, "total")
destroy = parse_duration(destroy, "destroy")
ssh_wait = parse_duration(ssh_wait, "ssh_wait")

if pipeline == "cloudformation-ansible":
    if plan != "N/A":
        fail("CloudFormation plan harus N/A")
elif plan == "N/A":
    fail("Terraform/OpenTofu plan harus berupa angka")

if apply != "N/A" and ansible != "N/A":
    calculated = float(apply) + float(ansible)

    if total == "N/A" or abs(calculated - float(total)) > 0.02:
        fail("Total provisioning harus Apply + Ansible")
elif total != "N/A":
    fail("Total harus N/A jika Apply/Ansible tidak tersedia")

if http_status not in {"N/A", ""}:
    if not http_status.isdigit() or not (100 <= int(http_status) <= 599):
        fail("HTTP status tidak valid")

if success == "1":
    if any(v == "N/A" for v in (apply, ansible, total)):
        fail("Run sukses harus memiliki metrik provisioning")
    if http_status not in {"200", "301", "302"}:
        fail("Run sukses harus memiliki HTTP status valid")

row = {
    "run_id": run_id,
    "pipeline": pipeline,
    "pipeline_run": pipeline_run,
    "session_id": session_id,
    "plan_time_sec": plan,
    "apply_time_sec": apply,
    "ansible_time_sec": ansible,
    "total_provisioning_time_sec": total,
    "destroy_time_sec": destroy,
    "deployment_success": success,
    "http_status": http_status or "N/A",
    "error_message": error_message,
    "ssh_wait_sec": ssh_wait,
}

csv_path.parent.mkdir(parents=True, exist_ok=True)

existing = []
if csv_path.exists():
    with csv_path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != FIELDS:
            fail("Header CSV tidak sesuai format eksperimen utama")
        existing = list(reader)

    if any(r["run_id"] == run_id for r in existing):
        fail(f"run_id {run_id} sudah tercatat. Tidak boleh duplikat.")

existing.append(row)

fd, temp_path = tempfile.mkstemp(
    prefix=".metrics_",
    suffix=".csv",
    dir=csv_path.parent
)

try:
    with os.fdopen(fd, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(existing)
        f.flush()
        os.fsync(f.fileno())

    os.replace(temp_path, csv_path)
except BaseException:
    if os.path.exists(temp_path):
        os.unlink(temp_path)
    raise

print(f"SUCCESS: Run {run_id} berhasil dicatat")
print(f"Pipeline : {pipeline}")
print(f"Session  : {session_id}")
print(f"CSV      : {csv_path}")
PY
