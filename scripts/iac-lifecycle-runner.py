#!/usr/bin/env python3

import argparse
import os
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEDULE = ROOT / "results/randomized_schedule.csv"
WORKSPACES = ROOT / "results" / (
    "main_experiment"
    if os.environ.get("EXPERIMENT_MODE") == "main"
    else "integration_tests"
) / "workspaces"

TOOLS = {
    "terraform-ansible": "terraform",
    "opentofu-ansible": "tofu",
}


def get_run_config(run_id):
    if not (len(run_id) == 3 and run_id.isdigit()):
        raise ValueError("Run ID harus tiga digit.")

    if not (1 <= int(run_id) <= 159):
        raise ValueError("Run ID harus antara 001 dan 159.")

    with SCHEDULE.open(newline="", encoding="utf-8") as file:
        matches = [
            row for row in csv.DictReader(file)
            if row["run_id"] == run_id
        ]

    if len(matches) != 1:
        raise ValueError("Run ID tidak unik atau tidak ditemukan.")

    row = matches[0]
    pipeline = row["pipeline"]

    if pipeline not in TOOLS:
        raise ValueError(
            "Runner ini hanya mendukung Terraform dan OpenTofu."
        )

    workspace = WORKSPACES / f"run-{run_id}"

    # Workspace boleh belum tersedia saat preview.
    # Validasi keberadaan workspace dilakukan saat eksekusi nyata.

    return {
        "run_id": run_id,
        "pipeline": pipeline,
        "pipeline_run": row["pipeline_run"],
        "tool": TOOLS[pipeline],
        "workspace": workspace,
    }



def measure_command(command, timeout_sec=900, env=None):
    """Mengukur durasi perintah menggunakan monotonic clock."""
    import subprocess
    import time

    started = time.perf_counter()

    try:
        result = subprocess.run(
            command,
            timeout=timeout_sec,
            check=False,
            env=env,
        )
        status = result.returncode
    except subprocess.TimeoutExpired:
        status = 124
    except FileNotFoundError:
        status = 127

    duration = round(time.perf_counter() - started, 3)

    return duration, status


def build_commands(config):
    tool = config["tool"]
    workspace = config["workspace"]

    commands = {
        "plan": [
            tool, f"-chdir={workspace}",
            "plan", "-input=false",
            "-out=deployment.tfplan",
        ],
        "apply": [
            tool, f"-chdir={workspace}",
            "apply", "-input=false",
            "deployment.tfplan",
        ],
        "output": [
            tool, f"-chdir={workspace}",
            "output", "-json", "public_ip",
        ],
        "destroy": [
            tool, f"-chdir={workspace}",
            "destroy", "-auto-approve",
            "-input=false",
        ],
    }

    return commands



def parse_iac_public_ip(output_text):
    """Ambil IPv4 publik dari output -json public_ip."""
    import ipaddress
    import json

    value = json.loads(output_text)

    if not isinstance(value, str):
        raise ValueError("Output public_ip harus berupa string.")

    ip = ipaddress.IPv4Address(value)

    if not ip.is_global:
        raise ValueError("Output public_ip bukan IPv4 publik.")

    return str(ip)



def load_shared_helpers():
    """Memuat fungsi pendukung CloudFormation untuk digunakan bersama."""
    import importlib.util

    helper_path = ROOT / "scripts/cloudformation-runner.py"

    spec = importlib.util.spec_from_file_location(
        "cloudformation_shared_helpers",
        helper_path,
    )

    if spec is None or spec.loader is None:
        raise RuntimeError("Gagal memuat modul CloudFormation.")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    required = [
        "create_inventory_for_run",
        "wait_for_ssh",
        "run_ansible_for_run",
        "verify_wordpress_http",
    ]

    for name in required:
        if not callable(getattr(module, name, None)):
            raise RuntimeError(
                f"Fungsi pendukung tidak tersedia: {name}"
            )

    return module


def preview(config):
    tool = config["tool"]
    workspace = config["workspace"]
    commands = build_commands(config)

    print("=" * 55)
    print("IAC LIFECYCLE RUNNER — PREVIEW ONLY")
    print("=" * 55)
    print(f"Run ID       : {config['run_id']}")
    print(f"Pipeline     : {config['pipeline']}")
    print(f"Pipeline Run : {config['pipeline_run']}")
    print(f"Tool         : {tool}")
    print(f"Workspace    : {workspace}")

    for phase, command in commands.items():
        print(f"\n[{phase.upper()}]")
        print(" ".join(map(str, command)))

    print("\nAWS commands executed: 0")
    print("Files changed: 0")




def run_plan_apply(config, commands, execute=False):
    """Ukur fase Plan dan Apply Terraform/OpenTofu secara terpisah."""
    import os

    if not execute:
        print("MODE: PREVIEW ONLY")
        print("PLAN :", " ".join(commands["plan"]))
        print("APPLY:", " ".join(commands["apply"]))
        return None, None, None

    env = os.environ.copy()
    env.setdefault("TF_VAR_ssh_allowed_cidr", "0.0.0.0/0")

    # Gunakan mirror provider yang sesuai dengan tool IaC.
    if config["tool"] == "terraform":
        provider_config = ROOT / "terraform-offline.tfrc"
    elif config["tool"] == "tofu":
        provider_config = ROOT / "tofu-offline.tfrc"
    else:
        raise RuntimeError(f"Tool IaC tidak dikenal: {config['tool']}")

    # Use the local offline configuration when available.
    # Otherwise respect the user's CLI configuration or
    # the default provider installation mechanism.
    if provider_config.is_file():
        env["TF_CLI_CONFIG_FILE"] = str(provider_config)
    else:
        print(
            "Offline provider configuration not found; "
            "using the existing/default CLI configuration.",
            flush=True
        )

    # Inisialisasi workspace sebelum pengukuran Plan Time.
    # Berlaku untuk Terraform dan OpenTofu saja.
    import subprocess

    workspace = config["workspace"]
    tool = config["tool"]

    if not workspace.is_dir():
        raise RuntimeError(
            f"Workspace belum tersedia: {workspace}"
        )

    init_command = [
        tool,
        f"-chdir={workspace}",
        "init",
        "-input=false",
        "-no-color",
    ]

    print(f"Menjalankan inisialisasi {tool}...", flush=True)

    try:
        init_result = subprocess.run(
            init_command,
            env=env,
            check=False,
            timeout=300,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(
            f"Inisialisasi {tool} timeout setelah 300 detik."
        ) from exc
    except FileNotFoundError as exc:
        raise RuntimeError(
            f"Executable {tool} tidak ditemukan."
        ) from exc

    if init_result.returncode != 0:
        raise RuntimeError(
            f"Inisialisasi {tool} gagal "
            f"(exit {init_result.returncode})."
        )

    print(
        f"SUCCESS: {tool} init berhasil. "
        "Memulai pengukuran Plan Time.",
        flush=True,
    )

    plan_time, plan_status = measure_command(
        commands["plan"],
        timeout_sec=900,
        env=env,
    )

    print(f"Plan Time: {plan_time:.3f} seconds")
    print(f"Plan Status: {plan_status}")

    if plan_status != 0:
        return plan_time, None, plan_status

    apply_time, apply_status = measure_command(
        commands["apply"],
        timeout_sec=900,
        env=env,
    )

    print(f"Apply Time: {apply_time:.3f} seconds")
    print(f"Apply Status: {apply_status}")

    return plan_time, apply_time, apply_status



def get_iac_public_ip(config, commands, execute=False):
    """Ambil public IP dari output Terraform/OpenTofu."""
    import subprocess

    if not execute:
        print("MODE: PREVIEW ONLY")
        print("OUTPUT:", " ".join(commands["output"]))
        return None

    result = subprocess.run(
        commands["output"],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    if result.returncode != 0:
        raise RuntimeError(
            "Gagal mengambil public IP: "
            + result.stderr.strip()
        )

    return parse_iac_public_ip(result.stdout)



def prepare_ansible_inventory(config, commands, execute=False):
    """Siapkan inventory Ansible untuk satu run Terraform/OpenTofu."""

    if not execute:
        print("MODE: PREVIEW ONLY")
        print("Run ID:", config["run_id"])
        print("OUTPUT:", " ".join(commands["output"]))
        print("Inventory tidak dibuat.")
        return None

    public_ip = get_iac_public_ip(
        config,
        commands,
        execute=True,
    )

    shared = load_shared_helpers()

    inventory_path = shared.create_inventory_for_run(
        config["run_id"],
        public_ip,
    )

    print(f"Public IP EC2: {public_ip}")
    print(f"Inventory Ansible: {inventory_path}")

    return inventory_path




def prepare_iac_connection(config, commands, execute=False):
    """Ambil IP publik dan buat inventory Ansible untuk satu run."""
    if not execute:
        print("MODE: PREVIEW ONLY")
        print("OUTPUT:", " ".join(commands["output"]))
        print("Public IP dan inventory tidak dibuat.")
        return None, None

    public_ip = get_iac_public_ip(
        config,
        commands,
        execute=True,
    )

    shared = load_shared_helpers()

    inventory_path = shared.create_inventory_for_run(
        config["run_id"],
        public_ip,
    )

    print(f"Public IP EC2: {public_ip}")
    print(f"Inventory Ansible: {inventory_path}")

    return public_ip, inventory_path



def run_iac_lifecycle(run_id, execute=False):
    """Lifecycle Terraform/OpenTofu dengan cleanup dan pencatatan metrik."""
    import csv
    import os
    import subprocess

    config = get_run_config(run_id)
    commands = build_commands(config)

    if not execute:
        preview(config)
        return 0

    if not os.environ.get("WP_DB_PASSWORD"):
        raise RuntimeError("WP_DB_PASSWORD belum tersedia.")

    shared = load_shared_helpers()

    plan_time = None
    apply_time = None
    ansible_time = None
    destroy_time = None
    ssh_wait_time = None
    http_status = "N/A"

    plan_status = 1
    apply_status = 1
    destroy_status = None
    deployment_success = False
    apply_attempted = False
    error_message = ""

    try:
        plan_time, apply_time, phase_status = run_plan_apply(
            config, commands, execute=True
        )

        if apply_time is None:
            plan_status = phase_status
            raise RuntimeError("Terraform/OpenTofu Plan gagal.")

        plan_status = 0
        apply_attempted = True
        apply_status = phase_status

        if apply_status != 0:
            raise RuntimeError("Terraform/OpenTofu Apply gagal.")

        public_ip, inventory_path = prepare_iac_connection(
            config, commands, execute=True
        )

        ssh_wait_time, ssh_ready = shared.wait_for_ssh(
            public_ip, timeout_sec=180, interval_sec=5
        )

        if not ssh_ready:
            raise RuntimeError("SSH EC2 tidak siap.")

        ansible_time, ansible_status = shared.run_ansible_for_run(
            inventory_path, timeout_sec=900
        )

        if ansible_status != 0:
            raise RuntimeError("Ansible gagal.")

        http_success, http_status = shared.verify_wordpress_http(
            public_ip, timeout_sec=30
        )

        if not http_success:
            raise RuntimeError("Verifikasi HTTP gagal.")

        deployment_success = True

        # Catat kondisi jaringan dan versi software sebelum EC2 dihapus.
        env_record = subprocess.run(
            [
                "python3",
                str(ROOT / "scripts/record-environment.py"),
                "--run-id", run_id,
                "--ip", public_ip,
                "--inventory", str(inventory_path),
            ],
            check=False,
        )

        if env_record.returncode != 0:
            print(
                "WARNING: Pencatatan lingkungan gagal. "
                "Periksa environment_checks.csv."
            )

    except Exception as exc:
        error_message = str(exc)
        print(f"ERROR: {error_message}")

    finally:
        if apply_attempted:
            print("Menjalankan cleanup Terraform/OpenTofu...")
            destroy_time, destroy_status = measure_command(
                commands["destroy"],
                timeout_sec=900,
                env={
                    **os.environ,
                    "TF_VAR_ssh_allowed_cidr": os.environ.get(
                        "TF_VAR_ssh_allowed_cidr", "0.0.0.0/0"
                    ),
                },
            )

            print(f"Destroy Time: {destroy_time}")
            print(f"Destroy Status: {destroy_status}")

    total_time = (
        round(apply_time + ansible_time, 3)
        if apply_time is not None and ansible_time is not None
        else None
    )

    final_success = deployment_success and destroy_status == 0

    if destroy_status not in (None, 0):
        error_message = (
            (error_message + "; " if error_message else "")
            + "Cleanup gagal"
        )

    schedule_path = ROOT / "results/randomized_schedule.csv"

    with schedule_path.open(newline="", encoding="utf-8") as f:
        matches = [
            row for row in csv.DictReader(f)
            if row["run_id"] == run_id
        ]

    if len(matches) != 1:
        raise RuntimeError("Run ID tidak unik dalam jadwal.")

    scheduled = matches[0]

    if scheduled["pipeline"] != config["pipeline"]:
        raise RuntimeError("Pipeline tidak sesuai jadwal.")

    def metric(value):
        return "N/A" if value is None else str(value)

    record_command = [
        "bash",
        str(ROOT / "scripts/record-result.sh"),
        run_id,
        config["pipeline"],
        scheduled["pipeline_run"],
        "aws-session-main",
        metric(plan_time),
        metric(apply_time),
        metric(ansible_time),
        metric(total_time),
        metric(destroy_time),
        "1" if final_success else "0",
        str(http_status),
        error_message or ("N/A" if final_success else "Deployment gagal"),
        metric(ssh_wait_time),
    ]

    record = subprocess.run(record_command, check=False)

    if record.returncode != 0:
        print("ERROR: Pencatatan metrik gagal.")
        return 1

    print("\n=== EXPERIMENT METRICS ===")
    print(f"Run ID: {run_id}")
    print(f"Pipeline: {config['pipeline']}")
    print(f"Plan Time: {metric(plan_time)}")
    print(f"Apply Time: {metric(apply_time)}")
    print(f"Ansible Time: {metric(ansible_time)}")
    print(f"Total Provisioning Time: {metric(total_time)}")
    print(f"Destroy Time: {metric(destroy_time)}")
    print(f"SSH Wait: {metric(ssh_wait_time)}")
    print(f"HTTP Status: {http_status}")
    print(f"Deployment Success: {1 if final_success else 0}") 

    if destroy_status not in (None, 0):
        print("ERROR: Cleanup gagal. Jangan lanjutkan eksperimen.")
        return 1

    return 0 if final_success else 1


def main():
    parser = argparse.ArgumentParser(
        description="Terraform/OpenTofu lifecycle runner"
    )
    parser.add_argument("--run-id", required=True)

    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--preview",
        action="store_true",
        help="Tampilkan perintah tanpa menjalankan AWS",
    )
    mode.add_argument(
        "--execute",
        action="store_true",
        help="Jalankan satu eksperimen AWS",
    )

    args = parser.parse_args()

    try:
        result = run_iac_lifecycle(
            args.run_id,
            execute=args.execute,
        )
    except (ValueError, FileNotFoundError, OSError, RuntimeError) as exc:
        parser.error(str(exc))

    raise SystemExit(result)


if __name__ == "__main__":
    main()
