#!/usr/bin/env python3
import argparse
import os
import csv
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "results" / (
    "main_experiment"
    if os.environ.get("EXPERIMENT_MODE") == "main"
    else "integration_tests"
) / "environment_checks.csv"
FIELDS = [
    "run_id", "timestamp_utc", "public_ip",
    "dns_ok", "dns_ms", "ping_ok", "ping_avg_ms",
    "php_version", "nginx_version", "mariadb_version",
    "wordpress_version", "check_status"
]

def command(args, timeout=20):
    try:
        result = subprocess.run(
            args, text=True, capture_output=True, timeout=timeout
        )
        return result.returncode, (result.stdout + result.stderr).strip()
    except Exception as exc:
        return -1, str(exc)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--ip", required=True)
    parser.add_argument("--inventory", required=True)
    args = parser.parse_args()

    row = {key: "N/A" for key in FIELDS}
    row.update({
        "run_id": args.run_id,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "public_ip": args.ip,
        "check_status": "PARTIAL"
    })

    # DNS WSL: mengukur waktu lookup nama endpoint AWS.
    start = __import__("time").monotonic()
    rc, output = command(["getent", "ahostsv4", "sts.us-east-1.amazonaws.com"])
    row["dns_ms"] = round((__import__("time").monotonic()-start)*1000, 2)
    row["dns_ok"] = int(rc == 0 and bool(output))

    # ICMP dapat diblokir, sehingga kegagalan ping bukan kegagalan deployment.
    rc, output = command(["ping", "-c", "3", "-W", "2", args.ip], timeout=12)
    row["ping_ok"] = int(rc == 0)
    match = re.search(r"(?:rtt|round-trip).*?=\s*[\d.]+/([\d.]+)", output)
    if match:
        row["ping_avg_ms"] = match.group(1)

    # Ambil versi dari EC2 menggunakan inventory Ansible yang sudah valid.
    remote = (
        "php -v | head -n 1; "
        "nginx -v 2>&1; "
        "mariadb --version; "
        "grep -E '\\$wp_version\\s*=' "
        "/var/www/html/wordpress/wp-includes/version.php | head -n 1"
    )
    rc, output = command(
        [
            "ansible", "wordpress", "-i", args.inventory,
            "-m", "shell", "-a", remote, "-b", "-o"
        ],
        timeout=45
    )

    if rc == 0:
        patterns = {
            "php_version": r"PHP\s+([\d.]+)",
            "nginx_version": r"nginx/([\d.]+)",
            "mariadb_version": r"(?:Distrib|Ver)\s+([\d.]+)",
            "wordpress_version": r"\$wp_version\s*=\s*['\"]([^'\"]+)"
        }
        for key, pattern in patterns.items():
            found = re.search(pattern, output, re.I)
            if found:
                row[key] = found.group(1)

    if all(row[key] != "N/A" for key in
           ("php_version", "nginx_version", "mariadb_version", "wordpress_version")):
        row["check_status"] = "OK"

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    exists = OUTPUT.exists()
    with OUTPUT.open("a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        if not exists:
            writer.writeheader()
        writer.writerow(row)

    print(f"ENV CHECK: Run {args.run_id}, status {row['check_status']}")
    print(f"ENV CHECK CSV: {OUTPUT}")

if __name__ == "__main__":
    main()
