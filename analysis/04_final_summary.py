from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "results/main_experiment"
OUTPUT = ROOT / "analysis/final_summary"

df = pd.read_csv(
    SOURCE / "metrics.csv",
    dtype={"run_id": str}
)

env = pd.read_csv(
    SOURCE / "environment_checks.csv",
    dtype={"run_id": str}
)

pipelines = {
    "cloudformation-ansible": "CloudFormation",
    "terraform-ansible": "Terraform",
    "opentofu-ansible": "OpenTofu",
}

metrics = {
    "plan_time_sec": "Plan Time",
    "apply_time_sec": "Apply Time",
    "ansible_time_sec": "Ansible Time",
    "total_provisioning_time_sec": "Total Provisioning Time",
    "destroy_time_sec": "Destroy Time",
}

rows = []

for column, metric in metrics.items():
    for pipeline, label in pipelines.items():

        if column == "plan_time_sec" and pipeline == "cloudformation-ansible":
            continue

        values = pd.to_numeric(
            df.loc[df["pipeline"] == pipeline, column],
            errors="coerce"
        ).to_numpy(dtype=float)

        if len(values) != 53 or not np.isfinite(values).all():
            raise SystemExit(
                f"STOP: Data tidak lengkap: {metric} - {label}"
            )

        q1, median, q3 = np.percentile(
            values, [25, 50, 75]
        )

        rows.append({
            "metric": metric,
            "pipeline": label,
            "n": len(values),
            "mean": np.mean(values),
            "median": median,
            "std_dev": np.std(values, ddof=1),
            "q1": q1,
            "q3": q3,
            "iqr": q3 - q1,
            "minimum": np.min(values),
            "maximum": np.max(values),
        })

summary = pd.DataFrame(rows)

# Ringkasan indikator kondisi jaringan.
network_rows = []

for source, column, label in [
    (env, "dns_ms", "DNS Lookup (ms)"),
    (env, "ping_avg_ms", "ICMP Ping (ms)"),
    (df, "ssh_wait_sec", "SSH Wait (s)"),
]:
    values = pd.to_numeric(
        source[column], errors="coerce"
    )

    valid = values[np.isfinite(values)]

    network_rows.append({
        "indicator": label,
        "total": len(values),
        "available": len(valid),
        "unavailable": len(values) - len(valid),
        "mean": valid.mean(),
        "median": valid.median(),
        "std_dev": valid.std(),
        "minimum": valid.min(),
        "maximum": valid.max(),
    })

network = pd.DataFrame(network_rows)

# Ringkasan versi software.
version_rows = []

for column in [
    "php_version",
    "nginx_version",
    "mariadb_version",
    "wordpress_version",
]:
    counts = env[column].value_counts(dropna=False)

    for version, count in counts.items():
        version_rows.append({
            "software": column,
            "recorded_version": version,
            "count": count,
        })

versions = pd.DataFrame(version_rows)

# Menggabungkan hasil uji inferensial sebelumnya.
tests = pd.read_csv(
    ROOT / "analysis/inferential_tests/omnibus_tests.csv"
)

posthoc = pd.read_csv(
    ROOT / "analysis/inferential_tests/posthoc_dunn_holm.csv"
)

effects = pd.read_csv(
    ROOT / "analysis/inferential_tests/pairwise_effect_sizes.csv"
)

OUTPUT.mkdir(parents=True, exist_ok=True)

summary.to_csv(
    OUTPUT / "distribution_summary.csv", index=False
)

network.to_csv(
    OUTPUT / "network_summary.csv", index=False
)

versions.to_csv(
    OUTPUT / "software_versions.csv", index=False
)

with pd.ExcelWriter(
    OUTPUT / "final_research_summary.xlsx",
    engine="openpyxl"
) as writer:
    summary.to_excel(
        writer, sheet_name="Distribution", index=False
    )
    network.to_excel(
        writer, sheet_name="Network", index=False
    )
    versions.to_excel(
        writer, sheet_name="Software Versions", index=False
    )
    tests.to_excel(
        writer, sheet_name="Statistical Tests", index=False
    )
    posthoc.to_excel(
        writer, sheet_name="Post Hoc", index=False
    )
    effects.to_excel(
        writer, sheet_name="Effect Sizes", index=False
    )

fmt = lambda x: f"{x:.3f}"

print("=== RINGKASAN FINAL PENELITIAN ===")

print("\n=== 1. DISTRIBUSI DATA ===")
print(summary.to_string(
    index=False, float_format=fmt
))

print("\n=== 2. KONDISI JARINGAN ===")
print(network.to_string(
    index=False, float_format=fmt
))

print("\n=== 3. VERSI SOFTWARE TERCATAT ===")
print(versions.to_string(index=False))

print("\n=== OUTPUT ===")
print("Folder:", OUTPUT.relative_to(ROOT))
print("CSV: 3 file")
print("Excel: 1 file, 6 sheet")
print("Dataset asli: hanya dibaca")
print("RINGKASAN FINAL SELESAI")
