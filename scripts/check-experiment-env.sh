#!/usr/bin/env bash
set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1

echo "========================================"
echo "EXPERIMENT ENVIRONMENT PREFLIGHT"
echo "========================================"

errors=0

check_command() {
    local name="$1"
    if command -v "$name" >/dev/null 2>&1; then
        echo "[OK] $name: $(command -v "$name")"
    else
        echo "[MISSING] $name"
        errors=$((errors + 1))
    fi
}

check_file() {
    local path="$1"
    if [[ -f "$path" ]]; then
        echo "[OK] $path"
    else
        echo "[MISSING] $path"
        errors=$((errors + 1))
    fi
}

echo
echo "--- Tools ---"
check_command python3
check_command aws
check_command terraform
check_command tofu
check_command ansible-playbook
check_command ssh

echo
echo "--- Infrastructure files ---"
check_file terraform-ansible/main.tf
check_file opentofu-ansible/main.tf
check_file cloudformation-ansible/template.yaml
check_file ansible/wordpress.yml

echo
echo "--- Experiment files ---"
check_file results/randomized_schedule.csv
check_file results/main_experiment/run_progress.csv
check_file scripts/record-result.sh
check_file scripts/time-command.sh
check_file scripts/experiment-controller.py

echo
echo "--- AWS configuration ---"
if command -v aws >/dev/null 2>&1; then
    region="$(aws configure get region 2>/dev/null || true)"
    if [[ -n "$region" ]]; then
        echo "[INFO] Configured AWS region: $region"
    else
        echo "[INFO] AWS region not configured in CLI profile"
    fi
    echo "[INFO] Credentials not displayed or tested"
fi

echo
echo "========================================"
echo "Missing required items: $errors"

if [[ "$errors" -eq 0 ]]; then
    echo "LOCAL PREFLIGHT: PASSED"
    echo "AWS access and deployment not yet verified."
else
    echo "LOCAL PREFLIGHT: NEEDS REVIEW"
fi

exit 0
