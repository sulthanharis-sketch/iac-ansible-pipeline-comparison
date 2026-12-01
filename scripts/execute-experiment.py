import os
#!/usr/bin/env python3

import argparse
import subprocess
import sys
import csv
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEDULE = ROOT / "results/randomized_schedule.csv"
PROGRESS = ROOT / "results/main_experiment/run_progress.csv"
METRICS = ROOT / "results/main_experiment/metrics.csv"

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


def read_csv(path):
    if not path.is_file():
        raise SystemExit(f"ERROR: File tidak ditemukan: {path}")

    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def check_experiment():
    schedule = read_csv(SCHEDULE)
    progress = read_csv(PROGRESS)

    if len(schedule) != 159 or len(progress) != 159:
        raise SystemExit("ERROR: Jadwal/progres harus 159 run.")

    counts = Counter(row["pipeline"] for row in schedule)

    if set(counts) != PIPELINES:
        raise SystemExit("ERROR: Nama pipeline tidak sesuai.")

    if any(count != 53 for count in counts.values()):
        raise SystemExit("ERROR: Setiap pipeline harus 53 run.")

    for index, (planned, actual) in enumerate(
        zip(schedule, progress), start=1
    ):
        expected_id = f"{index:03d}"

        if planned["run_id"] != expected_id:
            raise SystemExit(f"ERROR: Jadwal run {expected_id} tidak sesuai.")

        for field in ("run_id", "pipeline", "pipeline_run"):
            if planned[field] != actual[field]:
                raise SystemExit(
                    f"ERROR: Jadwal dan progres tidak cocok pada run {expected_id}."
                )

        if actual["status"] not in VALID_STATUSES:
            raise SystemExit(f"ERROR: Status tidak valid pada run {expected_id}.")

    statuses = Counter(row["status"] for row in progress)

    if statuses["RUNNING"] > 0:
        raise SystemExit(
            "ERROR: Ada run berstatus RUNNING. "
            "Periksa dan pulihkan sebelum melanjutkan."
        )

    metrics_count = 0

    if METRICS.exists():
        with METRICS.open(newline="", encoding="utf-8") as f:
            metrics_count = len(list(csv.DictReader(f)))

    print("=" * 60)
    print("EXPERIMENT EXECUTOR — CHECK MODE")
    print("=" * 60)

    print("Total scheduled :", len(schedule))
    print("Metrics recorded:", metrics_count)

    for status in sorted(VALID_STATUSES):
        print(f"{status:12}: {statuses[status]}")

    print("-" * 60)

    pending = [
        row for row in progress
        if row["status"] == "PENDING"
    ]

    if pending:
        next_run = pending[0]
        print("NEXT RUN:")
        print("Run ID       :", next_run["run_id"])
        print("Pipeline     :", next_run["pipeline"])
        print("Pipeline Run :", next_run["pipeline_run"])
    else:
        print("Tidak ada run PENDING.")

    print("-" * 60)
    print("MODE: CHECK ONLY")
    print("Tidak ada perintah AWS dijalankan.")
    print("Tidak ada file diubah.")




def update_run_status(run_id, new_status, progress_path=None):
    if progress_path is None:
        progress_path = PROGRESS

    """Perbarui satu status run dengan validasi dan penulisan atomik."""
    import os
    import tempfile

    allowed = {
        "PENDING": {"RUNNING"},
        "RUNNING": {"COMPLETED", "FAILED", "INTERRUPTED"},
    }

    progress_path = Path(progress_path)
    schedule = read_csv(SCHEDULE)

    matches = [r for r in schedule if r["run_id"] == run_id]
    if len(matches) != 1:
        raise ValueError("Run ID tidak unik atau tidak ada dalam jadwal.")

    with progress_path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames
        rows = list(reader)

    target = [r for r in rows if r["run_id"] == run_id]
    if len(target) != 1:
        raise ValueError("Run ID tidak unik atau tidak ada dalam progres.")

    row = target[0]

    if new_status not in allowed.get(row["status"], set()):
        raise ValueError(
            f"Transisi status tidak valid: {row['status']} -> {new_status}"
        )

    row["status"] = new_status

    fd, temp_path = tempfile.mkstemp(
        prefix=".progress-",
        suffix=".csv",
        dir=progress_path.parent,
    )

    try:
        with os.fdopen(fd, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
            f.flush()
            os.fsync(f.fileno())

        os.replace(temp_path, progress_path)
    finally:
        if os.path.exists(temp_path):
            os.unlink(temp_path)

    return new_status

def dry_run_experiment():
    """Tampilkan runner untuk run berikutnya tanpa eksekusi AWS."""
    schedule = read_csv(SCHEDULE)
    progress = read_csv(PROGRESS)

    pending = [row for row in progress if row["status"] == "PENDING"]

    if not pending:
        print("Tidak ada run PENDING.")
        return

    next_run = pending[0]
    run_id = next_run["run_id"]
    pipeline = next_run["pipeline"]

    runners = {
        "cloudformation-ansible": ROOT / "scripts/cloudformation-runner.py",
        "terraform-ansible": ROOT / "scripts/iac-lifecycle-runner.py",
        "opentofu-ansible": ROOT / "scripts/iac-lifecycle-runner.py",
    }

    print("=== EXECUTOR DRY RUN ===")
    print(f"Run ID       : {run_id}")
    print(f"Pipeline     : {pipeline}")
    print(f"Pipeline Run : {next_run['pipeline_run']}")

    if pipeline not in runners:
        print("Runner pipeline ini belum diintegrasikan.")
        return

    runner = runners[pipeline]

    if not runner.is_file():
        raise SystemExit(f"ERROR: Runner tidak ditemukan: {runner}")

    print(f"Runner       : {runner}")
    command = [
        sys.executable,
        str(runner),
        "--run-id",
        run_id,
        "--preview",
    ]

    print(f"Perintah     : {' '.join(command)}", flush=True)

    result = subprocess.run(
        command,
        cwd=ROOT,
        check=False,
    )

    if result.returncode != 0:
        raise SystemExit(
            f"ERROR: Preview runner gagal (exit {result.returncode})."
        )

    print("SUCCESS: Runner CloudFormation berhasil dipanggil.")
    print("AWS commands executed: 0")
    print("Files changed: 0")


def execute_next_run():
    """Jalankan satu eksperimen sesuai jadwal dan perbarui status."""
    schedule = read_csv(SCHEDULE)
    progress = read_csv(PROGRESS)

    pending = [row for row in progress if row["status"] == "PENDING"]

    if not pending:
        print("Tidak ada run PENDING.")
        return 0

    next_run = pending[0]
    run_id = next_run["run_id"]
    pipeline = next_run["pipeline"]

    runners = {
        "cloudformation-ansible": ROOT / "scripts/cloudformation-runner.py",
        "terraform-ansible": ROOT / "scripts/iac-lifecycle-runner.py",
        "opentofu-ansible": ROOT / "scripts/iac-lifecycle-runner.py",
    }

    if pipeline not in runners:
        raise RuntimeError(
            f"Runner untuk pipeline {pipeline} belum tersedia."
        )

    runner = runners[pipeline]

    if not runner.is_file():
        raise FileNotFoundError(f"Runner tidak ditemukan: {runner}")

    # Siapkan workspace terisolasi sebelum eksekusi Terraform/OpenTofu.
    # CloudFormation tidak menggunakan mekanisme ini.
    if pipeline in ("terraform-ansible", "opentofu-ansible"):
        workspace = ROOT / "results/main_experiment/workspaces" / f"run-{run_id}"

        if not workspace.is_dir():
            preparation = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts/prepare-workspace.py"),
                    "--run-id",
                    run_id,
                ],
                cwd=ROOT,
                check=False,
            )

            if preparation.returncode != 0:
                print(
                    f"ERROR: Persiapan workspace Run {run_id} gagal. "
                    "Eksekusi AWS dibatalkan."
                )
                return 1

        required = (
            "main.tf",
            "variables.tf",
            "outputs.tf",
            "versions.tf",
        )

        missing = [
            name for name in required
            if not (workspace / name).is_file()
        ]

        if missing:
            print(f"ERROR: Workspace tidak lengkap: {missing}")
            return 1

    update_run_status(run_id, "RUNNING")

    command = [
        sys.executable,
        str(runner),
        "--run-id",
        run_id,
        "--execute",
    ]

    try:
        runner_env = os.environ.copy()
        runner_env["EXPERIMENT_MODE"] = "main"

        result = subprocess.run(
            command,
            cwd=ROOT,
            env=runner_env,
            check=False,
        )

        if result.returncode == 0:
            metrics_rows = read_csv(METRICS) if METRICS.is_file() else []

            matches = [
                row for row in metrics_rows
                if row["run_id"] == run_id
                and row["pipeline"] == pipeline
                and row["deployment_success"] == "1"
            ]

            if len(matches) != 1:
                update_run_status(run_id, "FAILED")
                print(
                    f"ERROR: Run {run_id} tidak memiliki "
                    "tepat satu metrik sukses."
                )
                return 1

            update_run_status(run_id, "COMPLETED")
            print(f"SUCCESS: Run {run_id} COMPLETED.")
            return 0

        update_run_status(run_id, "FAILED")
        print(f"ERROR: Run {run_id} FAILED.")
        return result.returncode

    except KeyboardInterrupt:
        update_run_status(run_id, "INTERRUPTED")
        print(f"INTERRUPTED: Run {run_id}.")
        return 130

    except Exception:
        update_run_status(run_id, "FAILED")
        raise

def main():
    parser = argparse.ArgumentParser(
        description="AWS experiment executor"
    )

    mode = parser.add_mutually_exclusive_group(required=True)

    mode.add_argument(
        "--check",
        action="store_true",
        help="Validasi jadwal dan progres tanpa AWS",
    )
    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulasi pemilihan pipeline tanpa AWS",
    )
    mode.add_argument(
        "--execute",
        action="store_true",
        help="Jalankan satu eksperimen berikutnya",
    )

    args = parser.parse_args()

    if args.check:
        result = check_experiment()
    elif args.dry_run:
        result = dry_run_experiment()
    else:
        result = execute_next_run()

    raise SystemExit(0 if result is None else result)


if __name__ == "__main__":
    main()
