#!/usr/bin/env python3

import argparse
import os
import csv
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEDULE = ROOT / "results/randomized_schedule.csv"
WORKSPACES = ROOT / "results" / (
    "main_experiment"
    if os.environ.get("EXPERIMENT_MODE") == "main"
    else "integration_tests"
) / "workspaces"

SOURCES = {
    "terraform-ansible": ROOT / "terraform-ansible",
    "opentofu-ansible": ROOT / "opentofu-ansible",
}

ALLOWED_FILES = {
    "main.tf",
    "variables.tf",
    "outputs.tf",
    "versions.tf",
    ".terraform.lock.hcl",
}


def main():
    parser = argparse.ArgumentParser(
        description="Prepare isolated IaC workspace for one run"
    )
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()

    if not (
        len(args.run_id) == 3
        and args.run_id.isdigit()
        and 1 <= int(args.run_id) <= 159
    ):
        parser.error("Run ID harus 001 sampai 159.")

    with SCHEDULE.open(newline="", encoding="utf-8") as f:
        schedule = {
            row["run_id"]: row
            for row in csv.DictReader(f)
        }

    if args.run_id not in schedule:
        parser.error("Run ID tidak ada dalam jadwal.")

    pipeline = schedule[args.run_id]["pipeline"]

    if pipeline not in SOURCES:
        parser.error(
            "Workspace ini hanya untuk Terraform/OpenTofu. "
            "CloudFormation menggunakan stack terpisah."
        )

    source = SOURCES[pipeline]
    target = WORKSPACES / f"run-{args.run_id}"

    if target.exists():
        parser.error(
            f"Workspace sudah ada: {target}. "
            "Tidak boleh ditimpa."
        )

    missing = [
        filename
        for filename in ("main.tf", "variables.tf", "outputs.tf", "versions.tf")
        if not (source / filename).is_file()
    ]

    if missing:
        parser.error(f"File konfigurasi hilang: {missing}")

    target.mkdir(parents=True, exist_ok=False)

    try:
        for filename in sorted(ALLOWED_FILES):
            src = source / filename
            if src.is_file():
                shutil.copy2(src, target / filename)
    except Exception:
        shutil.rmtree(target)
        raise

    print("SUCCESS: Workspace created")
    print("Run ID   :", args.run_id)
    print("Pipeline :", pipeline)
    print("Location :", target)
    print("State    : Belum dibuat")
    print("AWS      : Tidak dijalankan")


if __name__ == "__main__":
    main()
