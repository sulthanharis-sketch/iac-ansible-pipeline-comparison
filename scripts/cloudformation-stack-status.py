#!/usr/bin/env python3

import argparse
import csv
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEDULE = ROOT / "results/randomized_schedule.csv"

def main():
    parser = argparse.ArgumentParser(
        description="Read-only CloudFormation stack status checker"
    )
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()

    run_id = args.run_id

    if (
        len(run_id) != 3
        or not run_id.isdigit()
        or not 1 <= int(run_id) <= 159
    ):
        parser.error("Run ID harus 001 sampai 159.")

    with SCHEDULE.open(newline="", encoding="utf-8") as f:
        matches = [
            row for row in csv.DictReader(f)
            if row["run_id"] == run_id
        ]

    if len(matches) != 1:
        parser.error("Run ID tidak ditemukan atau duplikat.")

    if matches[0]["pipeline"] != "cloudformation-ansible":
        parser.error("Run ID bukan pipeline CloudFormation.")

    stack_name = f"ta-final-wordpress-run-{run_id}"

    command = [
        "aws", "cloudformation", "describe-stacks",
        "--stack-name", stack_name,
        "--region", "us-east-1",
        "--output", "json",
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    print("=" * 55)
    print("CLOUDFORMATION STACK STATUS")
    print("=" * 55)
    print(f"Run ID     : {run_id}")
    print(f"Stack Name : {stack_name}")

    if result.returncode != 0:
        error = result.stderr

        if "does not exist" in error:
            print("Status     : STACK NOT FOUND")
            print("Keterangan : Tidak ada stack aktif dengan nama ini.")
            return

        print("Status     : AWS QUERY FAILED")
        print("Detail     :", error.strip())
        raise SystemExit(1)

    data = json.loads(result.stdout)
    stacks = data.get("Stacks", [])

    if len(stacks) != 1:
        raise SystemExit("ERROR: Jumlah stack tidak sesuai.")

    stack = stacks[0]

    print("Status     :", stack["StackStatus"])
    print("Stack ID   :", stack["StackId"])

    if stack.get("StackStatusReason"):
        print("Reason     :", stack["StackStatusReason"])

    print("=" * 55)
    print("MODE: READ ONLY")
    print("Tidak ada resource AWS yang dibuat atau dihapus.")

if __name__ == "__main__":
    main()
