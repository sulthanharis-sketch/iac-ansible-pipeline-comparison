#!/usr/bin/env python3

import argparse
import ipaddress
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_KEY = Path.home() / ".ssh" / "vockey.pem"
OUTPUT_DIR = (
    ROOT / "results" /
    ("main_experiment" if os.environ.get("EXPERIMENT_MODE") == "main"
     else "integration_tests") /
    "inventories"
)


def main():
    parser = argparse.ArgumentParser(
        description="Generate Ansible inventory for one EC2 run"
    )
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--ip", required=True)
    parser.add_argument("--test-mode", action="store_true")
    parser.add_argument("--ssh-user", default="ubuntu")
    parser.add_argument("--key-file", default=str(DEFAULT_KEY))
    args = parser.parse_args()

    run_id = args.run_id

    if not (len(run_id) == 3 and run_id.isdigit()):
        parser.error("--run-id must be 3 digits, e.g. 001")

    if not (1 <= int(run_id) <= 159):
        parser.error("--run-id must be between 001 and 159")

    try:
        ip = ipaddress.IPv4Address(args.ip)
    except ipaddress.AddressValueError:
        parser.error("--ip must be a valid IPv4 address")

    if not ip.is_global and not args.test_mode:
        parser.error("--ip must be a public IPv4 address")

    if not args.ssh_user.replace("_", "").isalnum():
        parser.error("--ssh-user contains invalid characters")

    key_file = Path(args.key_file).expanduser().resolve()

    if not key_file.is_file():
        parser.error(f"SSH key not found: {key_file}")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output = OUTPUT_DIR / f"inventory-run-{run_id}.ini"

    if output.exists():
        parser.error(
            f"Inventory already exists: {output}. "
            "Existing inventory will not be overwritten."
        )

    content = (
        "[wordpress]\n"
        f"{ip} "
        f"ansible_user={args.ssh_user} "
        f"ansible_ssh_private_key_file={key_file}\n"
    )

    with output.open("x", encoding="utf-8") as f:
        f.write(content)

    os.chmod(output, 0o600)

    print("SUCCESS: Inventory generated")
    print(f"Run ID : {run_id}")
    print(f"EC2 IP : {ip}")
    print(f"File   : {output}")


if __name__ == "__main__":
    main()
