#!/usr/bin/env python3

import argparse
import csv
import shlex
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEDULE = ROOT / "results/randomized_schedule.csv"
WORKSPACES = ROOT / "results/main_experiment/workspaces"

TOOLS = {
    "terraform-ansible": "terraform",
    "opentofu-ansible": "tofu",
}


def show(label, command):
    print(f"\n[{label}]")
    print(shlex.join(command))


def main():
    parser = argparse.ArgumentParser(
        description="Preview IaC commands without executing AWS"
    )
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()

    run_id = args.run_id

    if not (
        len(run_id) == 3
        and run_id.isdigit()
        and 1 <= int(run_id) <= 159
    ):
        parser.error("Run ID harus 001 sampai 159.")

    with SCHEDULE.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    matches = [r for r in rows if r["run_id"] == run_id]

    if len(matches) != 1:
        parser.error("Run ID tidak unik atau tidak ditemukan.")

    pipeline = matches[0]["pipeline"]

    if pipeline not in TOOLS:
        parser.error(
            "Preview ini khusus Terraform/OpenTofu. "
            "CloudFormation akan ditangani terpisah."
        )

    workspace = WORKSPACES / f"run-{run_id}"

    if not workspace.is_dir():
        parser.error(
            "Workspace belum ada. Jalankan prepare-workspace.py."
        )

    tool = TOOLS[pipeline]
    prefix = [tool, f"-chdir={workspace}"]

    print("=" * 58)
    print("IaC COMMAND PREVIEW — NO EXECUTION")
    print("=" * 58)
    print("Run ID   :", run_id)
    print("Pipeline :", pipeline)
    print("Workspace:", workspace)
    print("Tool     :", tool)

    show("INIT", prefix + [
        "init",
        "-backend=false",
        "-lockfile=readonly",
        "-input=false",
    ])

    show("VALIDATE", prefix + ["validate"])

    show("PLAN", prefix + [
        "plan",
        "-input=false",
        "-out=deployment.tfplan",
    ])

    show("APPLY", prefix + [
        "apply",
        "-input=false",
        "deployment.tfplan",
    ])

    show("OUTPUT", prefix + [
        "output",
        "-json",
    ])

    show("DESTROY", prefix + [
        "destroy",
        "-auto-approve",
        "-input=false",
    ])

    print("\nMODE: PREVIEW ONLY")
    print("AWS commands executed: 0")
    print("Files changed: 0")
    print("=" * 58)


if __name__ == "__main__":
    main()
