#!/usr/bin/env python3
import os

import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PREVIEW = ROOT / "scripts/cloudformation-command-preview.py"


def measure_command(command, timeout_sec=900, env=None):
    """Mengukur durasi wall-clock perintah menggunakan monotonic clock."""
    start = time.perf_counter()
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

    duration = round(time.perf_counter() - start, 3)
    return duration, status



def measure_phase(commands, timeout_sec=900):
    """Ukur seluruh fase, termasuk AWS waiter."""
    start = time.perf_counter()

    for command in commands:
        elapsed = time.perf_counter() - start
        remaining = timeout_sec - elapsed

        if remaining <= 0:
            return round(elapsed, 3), 124

        _, status = measure_command(
            command,
            timeout_sec=remaining,
        )

        if status != 0:
            return round(time.perf_counter() - start, 3), status

    return round(time.perf_counter() - start, 3), 0



def build_cloudformation_commands(run_id):
    """Siapkan perintah AWS untuk satu run CloudFormation."""
    template = ROOT / "cloudformation-ansible/template.yaml"
    parameters = ROOT / "cloudformation-ansible/experiment-parameters.json"

    if not template.is_file() or not parameters.is_file():
        raise FileNotFoundError(
            "Template atau parameter CloudFormation tidak ditemukan."
        )

    stack_name = f"ta-final-wordpress-run-{run_id}"
    region = "us-east-1"

    base = [
        "aws", "cloudformation"
    ]

    create = base + [
        "create-stack",
        "--stack-name", stack_name,
        "--template-body", f"file://{template}",
        "--parameters", f"file://{parameters}",
        "--region", region,
    ]

    wait_create = base + [
        "wait", "stack-create-complete",
        "--stack-name", stack_name,
        "--region", region,
    ]

    output = base + [
        "describe-stacks",
        "--stack-name", stack_name,
        "--region", region,
        "--query", "Stacks[0].Outputs",
        "--output", "json",
    ]

    delete = base + [
        "delete-stack",
        "--stack-name", stack_name,
        "--region", region,
    ]

    wait_delete = base + [
        "wait", "stack-delete-complete",
        "--stack-name", stack_name,
        "--region", region,
    ]

    return {
        "create": create,
        "wait_create": wait_create,
        "output": output,
        "delete": delete,
        "wait_delete": wait_delete,
    }



def run_cloudformation_lifecycle(run_id, execute=False):
    """Jalankan fase create dan cleanup dengan pengukuran waktu."""
    commands = build_cloudformation_commands(run_id)

    if not execute:
        print("MODE: SIMULASI")
        print("Apply Time = CREATE + WAIT CREATE")
        print("Destroy Time = DELETE + WAIT DELETE")
        print("AWS commands executed: 0")
        return 0

    apply_time = None
    destroy_time = None
    apply_status = 1
    destroy_status = None
    create_attempted = False
    lifecycle_status = 0
    ansible_time = None
    ssh_wait_time = None
    http_status = "N/A"
    http_success = False

    try:
        create_attempted = True
        apply_time, apply_status = measure_phase(
            [commands["create"], commands["wait_create"]],
            timeout_sec=900,
        )

        print(f"Apply Time: {apply_time:.3f} seconds")
        print(f"Apply Status: {apply_status}")

        if apply_status != 0:
            print("ERROR: Pembuatan stack gagal.")
        else:
            print("Stack berhasil dibuat.")

            output_result = subprocess.run(
                commands["output"],
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )

            if output_result.returncode != 0:
                raise RuntimeError(
                    "Gagal mengambil output CloudFormation: "
                    + output_result.stderr.strip()
                )

            public_ip = parse_cloudformation_public_ip(
                output_result.stdout
            )

            inventory_path = create_inventory_for_run(
                run_id,
                public_ip,
            )

            print(f"Public IP EC2: {public_ip}")
            print(f"Inventory Ansible: {inventory_path}")

            ssh_wait_time, ssh_ready = wait_for_ssh(
                public_ip,
                timeout_sec=180,
                interval_sec=5,
            )

            print(f"SSH Wait Time: {ssh_wait_time:.3f} seconds")
            print(f"SSH Ready: {ssh_ready}")

            if not ssh_ready:
                raise RuntimeError(
                    "SSH EC2 tidak siap dalam batas waktu."
                )

            ansible_time, ansible_status = run_ansible_for_run(
                inventory_path,
                timeout_sec=900,
            )

            print(f"Ansible Time: {ansible_time:.3f} seconds")
            print(f"Ansible Status: {ansible_status}")

            if ansible_status != 0:
                raise RuntimeError(
                    "Eksekusi Ansible gagal."
                )

            http_success, http_status = verify_wordpress_http(
                public_ip,
                timeout_sec=30,
            )

            print(f"HTTP Success: {http_success}")
            print(f"HTTP Status: {http_status}")

            if not http_success:
                raise RuntimeError(
                    "Verifikasi HTTP WordPress gagal."
                )

            import subprocess as _env_subprocess
            _env_subprocess.run([
                "python3", str(ROOT / "scripts/record-environment.py"),
                "--run-id", run_id,
                "--ip", public_ip,
                "--inventory", str(inventory_path),
            ], check=False)
            print("CloudFormation dan Ansible berhasil diverifikasi.")

    except (RuntimeError, ValueError, OSError) as exc:
        print(f"ERROR: {exc}")
        lifecycle_status = 1

    finally:
        if create_attempted:
            print("Menjalankan cleanup CloudFormation...")

            try:
                destroy_time, destroy_status = measure_phase(
                    [commands["delete"], commands["wait_delete"]],
                    timeout_sec=900,
                )
            except (OSError, RuntimeError, ValueError) as exc:
                destroy_status = 1
                print(f"ERROR: Exception saat cleanup: {exc}")
                print(
                    "WARNING: Status resource AWS belum dipastikan. "
                    "Periksa CloudFormation sebelum melanjutkan."
                )

            print(f"Destroy Time: {destroy_time:.3f} seconds" if destroy_time is not None else "Destroy Time: N/A")
            print(f"Destroy Status: {destroy_status}")

            if destroy_status != 0:
                print(
                    "ERROR: Cleanup CloudFormation belum berhasil. "
                    "Periksa resource AWS sebelum melanjutkan."
                )

    deployment_success = (
        lifecycle_status == 0
        and apply_status == 0
        and ansible_time is not None
        and http_success
    )

    total_time = (
        round(apply_time + ansible_time, 3)
        if apply_time is not None and ansible_time is not None
        else None
    )

    print("\n=== EXPERIMENT METRICS ===")
    print(f"Run ID: {run_id}")
    print("Plan Time: N/A")
    print(f"Apply Time: {apply_time}")
    print(f"Ansible Time: {ansible_time}")
    print(f"Total Provisioning Time: {total_time}")
    print(f"Destroy Time: {destroy_time}")
    print(f"SSH Wait: {ssh_wait_time}")
    print(f"HTTP Status: {http_status}")
    print(f"Deployment Success: {int(deployment_success)}")

    import csv

    schedule_path = ROOT / "results/randomized_schedule.csv"

    with schedule_path.open(newline="", encoding="utf-8") as f:
        matches = [
            row for row in csv.DictReader(f)
            if row["run_id"] == run_id
        ]

    if len(matches) != 1:
        print("ERROR: Run ID tidak ditemukan atau duplikat dalam jadwal.")
        return 1

    scheduled = matches[0]

    if scheduled["pipeline"] != "cloudformation-ansible":
        print("ERROR: Pipeline tidak sesuai jadwal.")
        return 1

    pipeline_run = scheduled["pipeline_run"]

    def metric(value):
        return "N/A" if value is None else str(value)

    # Status akhir eksperimen mencakup hasil deployment dan cleanup.
    final_success = (
        deployment_success
        and destroy_status == 0
    )

    record_command = [
        "bash",
        str(ROOT / "scripts/record-result.sh"),
        run_id,
        "cloudformation-ansible",
        pipeline_run,
        "aws-session-main",
        "N/A",
        metric(apply_time),
        metric(ansible_time),
        metric(total_time),
        metric(destroy_time),
        "1" if final_success else "0",
        str(http_status),
        (
            "N/A" if final_success
            else "Deployment, verification, or cleanup failed"
        ),
        metric(ssh_wait_time),
    ]

    result = subprocess.run(record_command, check=False)

    if result.returncode != 0:
        print("ERROR: Gagal mencatat metrik eksperimen.")
        return 1

    if destroy_status != 0:
        print("ERROR: Cleanup gagal. Jangan lanjutkan eksperimen berikutnya.")
        return 1

    if not deployment_success:
        return 1

    return 0



def parse_cloudformation_public_ip(output_text):
    """Ambil PublicIp dari JSON Outputs CloudFormation."""
    import json
    import ipaddress

    outputs = json.loads(output_text)

    if not isinstance(outputs, list):
        raise ValueError("Output CloudFormation harus berupa list.")

    matches = [
        item.get("OutputValue")
        for item in outputs
        if isinstance(item, dict)
        and item.get("OutputKey") == "PublicIp"
    ]

    if len(matches) != 1:
        raise ValueError("PublicIp tidak ditemukan atau duplikat.")

    ip = ipaddress.IPv4Address(matches[0])

    if not ip.is_global:
        raise ValueError("PublicIp bukan alamat IPv4 publik.")

    return str(ip)



def create_inventory_for_run(run_id, public_ip):
    """Buat inventory Ansible menggunakan Public IP EC2."""
    import subprocess
    import sys

    command = [
        sys.executable,
        str(ROOT / "scripts/generate-inventory.py"),
        "--run-id", run_id,
        "--ip", public_ip,
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    if result.returncode != 0:
        raise RuntimeError(
            "Gagal membuat inventory Ansible: "
            + result.stderr.strip()
        )

    return (
        ROOT / "results" / (
        "main_experiment"
        if os.environ.get("EXPERIMENT_MODE") == "main"
        else "integration_tests"
    ) / "inventories"
        / f"inventory-run-{run_id}.ini"
    )


def wait_for_ssh(ip, timeout_sec=180, interval_sec=5):
    """Tunggu hingga login SSH EC2 berhasil, bukan hanya port 22 terbuka."""
    import subprocess
    import time
    from pathlib import Path

    key = Path.home() / ".ssh" / "vockey.pem"

    if not key.is_file():
        raise FileNotFoundError(f"SSH key tidak ditemukan: {key}")

    start = time.perf_counter()

    while True:
        elapsed = time.perf_counter() - start
        remaining = timeout_sec - elapsed

        if remaining <= 0:
            return round(elapsed, 3), False

        command = [
            "ssh",
            "-i", str(key),
            "-o", "BatchMode=yes",
            "-o", "StrictHostKeyChecking=accept-new",
            "-o", "ConnectTimeout=5",
            "-o", "ConnectionAttempts=1",
            f"ubuntu@{ip}",
            "true",
        ]

        try:
            result = subprocess.run(
                command,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=min(10, remaining),
                check=False,
            )

            if result.returncode == 0:
                return round(time.perf_counter() - start, 3), True

        except subprocess.TimeoutExpired:
            pass

        elapsed = time.perf_counter() - start
        remaining = timeout_sec - elapsed

        if remaining > 0:
            time.sleep(min(interval_sec, remaining))

def run_ansible_for_run(inventory_path, timeout_sec=900):
    """Jalankan playbook dan ukur durasinya."""
    import os

    command = [
        "ansible-playbook",
        "-i", str(inventory_path),
        str(ROOT / "ansible/wordpress.yml"),
    ]

    env = os.environ.copy()

    if not env.get("WP_DB_PASSWORD"):
        raise RuntimeError(
            "WP_DB_PASSWORD belum tersedia di environment."
        )

    return measure_command(
        command,
        timeout_sec=timeout_sec,
    env=env,
    )




def verify_wordpress_http(public_ip, timeout_sec=30):
    """Periksa HTTP WordPress dari mesin penguji."""
    import urllib.request
    import urllib.error

    url = f"http://{public_ip}/"

    try:
        with urllib.request.urlopen(
            url,
            timeout=timeout_sec,
        ) as response:
            status = response.status
    except urllib.error.HTTPError as exc:
        status = exc.code
    except (urllib.error.URLError, TimeoutError, OSError):
        return False, "N/A"

    return status in (200, 301, 302), str(status)




def record_cloudformation_result(
    run_id,
    apply_time,
    ansible_time,
    total_time,
    destroy_time,
    deployment_success,
    http_status,
    ssh_wait_time,
    error_message="N/A",
    session_id="aws-session-main",
):
    """Catat hasil CloudFormation melalui recorder eksperimen utama."""
    import csv
    import os
    import subprocess
    import sys

    schedule_path = ROOT / "results/randomized_schedule.csv"

    with schedule_path.open(newline="", encoding="utf-8") as f:
        matches = [
            row for row in csv.DictReader(f)
            if row["run_id"] == run_id
        ]

    if len(matches) != 1:
        raise RuntimeError("Run ID tidak ditemukan atau duplikat dalam jadwal.")

    scheduled = matches[0]

    if scheduled["pipeline"] != "cloudformation-ansible":
        raise RuntimeError("Pipeline tidak sesuai jadwal randomisasi.")

    pipeline_run = scheduled["pipeline_run"]

    def metric(value):
        return "N/A" if value is None else str(value)

    command = [
        "bash",
        str(ROOT / "scripts/record-result.sh"),
        run_id,
        "cloudformation-ansible",
        pipeline_run,
        session_id,
        "N/A",
        metric(apply_time),
        metric(ansible_time),
        metric(total_time),
        metric(destroy_time),
        "1" if deployment_success else "0",
        metric(http_status),
        error_message,
        metric(ssh_wait_time),
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        env=os.environ.copy(),
        check=False,
    )

    if result.stdout:
        print(result.stdout.strip())

    if result.stderr:
        print(result.stderr.strip(), file=sys.stderr)

    if result.returncode != 0:
        raise RuntimeError(
            f"Pencatatan hasil gagal (exit code {result.returncode})."
        )

    return True


def main():
    parser = argparse.ArgumentParser(
        description="CloudFormation experiment runner"
    )
    parser.add_argument("--run-id", required=True)
    parser.add_argument(
        "--preview",
        action="store_true",
        help="Tampilkan perintah tanpa menjalankan AWS"
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Jalankan eksperimen AWS secara nyata"
    )
    args = parser.parse_args()

    if args.preview == args.execute:
        parser.error(
            "Pilih tepat satu mode: --preview atau --execute."
        )

    if not PREVIEW.is_file():
        parser.error("File preview CloudFormation tidak ditemukan.")

    if args.preview:
        result = subprocess.run(
            [
                sys.executable,
                str(PREVIEW),
                "--run-id",
                args.run_id,
            ],
            check=False,
        )
        return result.returncode

    return run_cloudformation_lifecycle(
        args.run_id,
        execute=True,
    )

if __name__ == "__main__":
    sys.exit(main())
