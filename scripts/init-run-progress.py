#!/usr/bin/env python3
import csv
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEDULE = ROOT / "results/randomized_schedule.csv"
OUTPUT = ROOT / "results/main_experiment/run_progress.csv"

PIPELINES = {
    "terraform-ansible",
    "opentofu-ansible",
    "cloudformation-ansible",
}

if not SCHEDULE.is_file():
    raise SystemExit("ERROR: Jadwal randomisasi tidak ditemukan.")

if OUTPUT.exists():
    raise SystemExit(
        "ERROR: run_progress.csv sudah ada. "
        "File progres tidak boleh ditimpa."
    )

with SCHEDULE.open(newline="", encoding="utf-8") as f:
    reader = csv.DictReader(f)

    if reader.fieldnames != [
        "run_id", "pipeline", "pipeline_run"
    ]:
        raise SystemExit("ERROR: Header jadwal tidak sesuai.")

    schedule = list(reader)

counts = Counter(row["pipeline"] for row in schedule)

assert len(schedule) == 159
assert set(counts) == PIPELINES
assert all(counts[p] == 53 for p in PIPELINES)

for i, row in enumerate(schedule, start=1):
    assert row["run_id"] == f"{i:03d}"

for pipeline in PIPELINES:
    numbers = [
        int(row["pipeline_run"])
        for row in schedule
        if row["pipeline"] == pipeline
    ]
    assert sorted(numbers) == list(range(1, 54))

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

with OUTPUT.open("x", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow([
        "run_id",
        "pipeline",
        "pipeline_run",
        "session_id",
        "status",
        "started_at",
        "finished_at",
        "notes",
    ])

    for row in schedule:
        writer.writerow([
            row["run_id"],
            row["pipeline"],
            row["pipeline_run"],
            "",
            "PENDING",
            "",
            "",
            "",
        ])

print("SUCCESS: File progres berhasil dibuat.")
print(f"Lokasi: {OUTPUT}")
print("Total run: 159")
print("Status awal: 159 PENDING")
print("Jadwal randomisasi tidak diubah.")
