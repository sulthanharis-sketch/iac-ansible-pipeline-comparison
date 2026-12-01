from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "results/main_experiment/metrics.csv"
OUTPUT = ROOT / "analysis/assumption_tests"
ALPHA = 0.05

df = pd.read_csv(SOURCE, dtype={"run_id": str})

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

if len(df) != 159 or df["run_id"].nunique() != 159:
    raise SystemExit("STOP: Dataset tidak berjumlah 159 run unik.")

normality_rows = []
homogeneity_rows = []
decision_rows = []

for column, metric in metrics.items():
    groups = []
    normal_flags = []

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

        groups.append(values)

        w, p = stats.shapiro(values)
        normal = p >= ALPHA
        normal_flags.append(normal)

        normality_rows.append({
            "metric": metric,
            "pipeline": label,
            "n": len(values),
            "shapiro_w": w,
            "p_value": p,
            "decision": "Normal" if normal else "Tidak normal",
        })

    levene_stat, levene_p = stats.levene(
        *groups, center="median"
    )

    homogeneous = levene_p >= ALPHA
    all_normal = all(normal_flags)

    homogeneity_rows.append({
        "metric": metric,
        "groups": len(groups),
        "levene_stat": levene_stat,
        "p_value": levene_p,
        "decision": (
            "Homogen" if homogeneous else "Tidak homogen"
        ),
    })

    if len(groups) == 2:
        if not all_normal:
            method = "Mann-Whitney U"
        elif homogeneous:
            method = "Independent t-test"
        else:
            method = "Welch t-test"

        posthoc = "Tidak diperlukan"

    elif not all_normal:
        method = "Kruskal-Wallis"
        posthoc = "Dunn + Holm"

    elif homogeneous:
        method = "One-way ANOVA"
        posthoc = "Pairwise t-test + Holm"

    else:
        method = "Welch ANOVA"
        posthoc = "Games-Howell"

    decision_rows.append({
        "metric": metric,
        "groups": len(groups),
        "normality": (
            "Normal" if all_normal else "Tidak normal"
        ),
        "homogeneity": (
            "Homogen" if homogeneous else "Tidak homogen"
        ),
        "recommended_test": method,
        "posthoc_if_significant": posthoc,
    })

normality = pd.DataFrame(normality_rows)
homogeneity = pd.DataFrame(homogeneity_rows)
decisions = pd.DataFrame(decision_rows)

OUTPUT.mkdir(parents=True, exist_ok=True)

normality.to_csv(
    OUTPUT / "normality_shapiro.csv", index=False
)
homogeneity.to_csv(
    OUTPUT / "homogeneity_levene.csv", index=False
)
decisions.to_csv(
    OUTPUT / "statistical_test_decisions.csv", index=False
)

with pd.ExcelWriter(
    OUTPUT / "assumption_tests.xlsx",
    engine="openpyxl"
) as writer:
    normality.to_excel(
        writer, sheet_name="Shapiro-Wilk", index=False
    )
    homogeneity.to_excel(
        writer, sheet_name="Levene", index=False
    )
    decisions.to_excel(
        writer, sheet_name="Test Decisions", index=False
    )

print("=== UJI ASUMSI STATISTIK ===")
print("Total dataset:", len(df))
print("Alpha:", ALPHA)

print("\n=== 1. UJI NORMALITAS SHAPIRO-WILK ===")
print(normality.to_string(
    index=False,
    float_format=lambda x: f"{x:.6g}"
))

print("\n=== 2. UJI HOMOGENITAS LEVENE ===")
print(homogeneity.to_string(
    index=False,
    float_format=lambda x: f"{x:.6g}"
))

print("\n=== 3. KEPUTUSAN METODE STATISTIK ===")
print(decisions.to_string(index=False))

print("\n=== OUTPUT ===")
print("Folder:", OUTPUT.relative_to(ROOT))
print("CSV: 3 file")
print("Excel: 1 file")
print("Dataset asli: hanya dibaca")
print("UJI ASUMSI SELESAI")
