#!/usr/bin/env python3

import argparse
import csv
import json
import shlex
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEDULE = ROOT / "results/randomized_schedule.csv"
TEMPLATE = ROOT / "cloudformation-ansible/template.yaml"
PARAMETERS = ROOT / "cloudformation-ansible/experiment-parameters.json"

def main():
    parser = argparse.ArgumentParser(
        description="Preview CloudFormation commands without execution"
    )
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()

    run_id = args.run_id

    if len(run_id) != 3 or not run_id.isdigit():
        parser.error("Run ID harus tiga digit.")

    if not SCHEDULE.is_file():
        parser.error("Jadwal randomisasi tidak ditemukan.")

    with SCHEDULE.open(newline="", encoding="utf-8") as f:
        matches = [
            row for row in csv.DictReader(f)
            if row["run_id"] == run_id
        ]

    if len(matches) != 1:
        parser.error("Run ID tidak ditemukan atau duplikat.")

    if matches[0]["pipeline"] != "cloudformation-ansible":
        parser.error("Run ID bukan pipeline CloudFormation.")

    if not TEMPLATE.is_file() or not PARAMETERS.is_file():
        parser.error("Template atau parameter CloudFormation tidak ditemukan.")

    params = json.loads(PARAMETERS.read_text(encoding="utf-8"))
    required = {"AmiId", "InstanceType", "KeyName", "SSHAllowedCidr"}
    keys = {item["ParameterKey"] for item in params}

    if keys != required or len(params) != len(required):
        parser.error("Parameter CloudFormation tidak sesuai.")

    stack_name = f"ta-final-wordpress-run-{run_id}"
    region = "us-east-1"

    commands = {
        "CREATE": [
            "aws", "cloudformation", "create-stack",
            "--stack-name", stack_name,
            "--template-body", f"file://{TEMPLATE}",
            "--parameters", f"file://{PARAMETERS}",
            "--region", region,
        ],
        "WAIT CREATE": [
            "aws", "cloudformation", "wait", "stack-create-complete",
            "--stack-name", stack_name,
            "--region", region,
        ],
        "OUTPUT": [
            "aws", "cloudformation", "describe-stacks",
            "--stack-name", stack_name,
            "--region", region,
            "--query", "Stacks[0].Outputs",
            "--output", "json",
        ],
        "DELETE": [
            "aws", "cloudformation", "delete-stack",
            "--stack-name", stack_name,
            "--region", region,
        ],
        "WAIT DELETE": [
            "aws", "cloudformation", "wait", "stack-delete-complete",
            "--stack-name", stack_name,
            "--region", region,
        ],
    }

    print("=" * 55)
    print("CLOUDFORMATION COMMAND PREVIEW - NO EXECUTION")
    print("=" * 55)
    print(f"Run ID       : {run_id}")
    print(f"Pipeline     : {matches[0]['pipeline']}")
    print(f"Stack Name   : {stack_name}")
    print(f"Region       : {region}")

    for label, command in commands.items():
        print(f"\n[{label}]")
        print(shlex.join(command))

    print("\nMODE: PREVIEW ONLY")
    print("AWS commands executed: 0")
    print("Files changed: 0")
    print("=" * 55)

if __name__ == "__main__":
    main()
