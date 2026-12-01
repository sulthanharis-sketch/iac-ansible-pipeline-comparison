#!/usr/bin/env python3

import argparse
import csv
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SCHEDULE_FILE = ROOT / "results/randomized_schedule.csv"
PROGRESS_FILE = (
    ROOT / "results/main_experiment/run_progress.csv"
)

PIPELINES = {
    "terraform-ansible",
    "opentofu-ansible",
    "cloudformation-ansible",
}

VALID_STATUSES = {
    "PENDING",
    "RUNNING",
    "COMPLETED",
    "FAILED",
    "INTERRUPTED",
}

EXPECTED_COLUMNS = [
    "run_id",
    "pipeline",
    "pipeline_run",
]


def load_csv(path):
    if not path.exists():
        raise SystemExit(f"ERROR: File tidak ditemukan: {path}")

    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def validate_schedule(schedule):
    if len(schedule) != 159:
        raise SystemExit("ERROR: Jadwal harus 159 run.")

    counts = Counter(r["pipeline"] for r in schedule)

    if set(counts) != PIPELINES:
        raise SystemExit("ERROR: Pipeline tidak sesuai.")

    if any(counts[p] != 53 for p in PIPELINES):
        raise SystemExit(
            "ERROR: Setiap pipeline harus 53 run."
        )

    for index, row in enumerate(schedule, start=1):
        if row["run_id"] != f"{index:03d}":
            raise SystemExit(
                "ERROR: Urutan run_id tidak valid."
            )

    for pipeline in PIPELINES:
        numbers = sorted(
            int(row["pipeline_run"])
            for row in schedule
            if row["pipeline"] == pipeline
        )

        if numbers != list(range(1, 54)):
            raise SystemExit(
                f"ERROR: pipeline_run tidak valid: {pipeline}"
            )


def validate_progress(schedule, progress):
    if len(progress) != len(schedule):
        raise SystemExit(
            "ERROR: Jumlah progres berbeda dari jadwal."
        )

    for planned, actual in zip(schedule, progress):
        for column in EXPECTED_COLUMNS:
            if planned[column] != actual[column]:
                raise SystemExit(
                    f"ERROR: Data {column} tidak sesuai "
                    f"pada run {planned['run_id']}."
                )

        if actual["status"] not in VALID_STATUSES:
            raise SystemExit(
                f"ERROR: Status tidak valid: "
                f"{actual['status']}"
            )


def main():
    parser = argparse.ArgumentParser(
        description="Experiment controller (dry-run only)"
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=10,
        help="Jumlah run yang ditampilkan (default: 10)"
    )

    args = parser.parse_args()

    if args.limit < 1:
        parser.error("--limit harus minimal 1")

    schedule = load_csv(SCHEDULE_FILE)
    progress = load_csv(PROGRESS_FILE)

    validate_schedule(schedule)
    validate_progress(schedule, progress)

    status_counts = Counter(
        row["status"] for row in progress
    )

    print("=" * 60)
    print("EXPERIMENT CONTROLLER — DRY RUN")
    print("=" * 60)

    print(f"Total scheduled : {len(schedule)}")

    for status in sorted(VALID_STATUSES):
        print(
            f"{status:12}: {status_counts.get(status, 0)}"
        )

    print("-" * 60)

    pending = [
        row for row in progress
        if row["status"] == "PENDING"
    ]

    if not pending:
        print("Tidak ada run PENDING.")
        return

    print(
        f"Menampilkan {min(args.limit, len(pending))} "
        "run PENDING berikutnya:"
    )

    for row in pending[:args.limit]:
        print(
            f"RUN {row['run_id']} | "
            f"{row['pipeline']} | "
            f"pipeline_run={row['pipeline_run']}"
        )

    print("-" * 60)
    print("MODE: SIMULASI")
    print("Tidak ada perintah AWS yang dijalankan.")
    print("Tidak ada file progres yang diubah.")


if __name__ == "__main__":
    main()
