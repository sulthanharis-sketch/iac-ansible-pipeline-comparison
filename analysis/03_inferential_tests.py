from pathlib import Path
from itertools import combinations

import numpy as np
import pandas as pd
from scipy import stats
import scikit_posthocs as sp
from statsmodels.stats.multitest import multipletests

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "results/main_experiment/metrics.csv"
OUTPUT = ROOT / "analysis/inferential_tests"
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
    raise SystemExit("STOP: Dataset bukan 159 run unik.")

omnibus_rows = []
posthoc_rows = []
effect_rows = []
group_data = {}

for column, metric in metrics.items():
    groups = {}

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

        groups[label] = values

    group_data[metric] = groups
    k = len(groups)
    n = sum(len(x) for x in groups.values())

    if k == 2:
        a, b = list(groups.values())

        statistic, p = stats.mannwhitneyu(
            a, b,
            alternative="two-sided",
            method="asymptotic"
        )

        effect = 2 * statistic / (len(a) * len(b)) - 1
        method = "Mann-Whitney U"
        effect_name = "Rank-biserial r"

    else:
        statistic, p = stats.kruskal(*groups.values())

        effect = max(0.0, (statistic - k + 1) / (n - k))
        method = "Kruskal-Wallis"
        effect_name = "Eta-squared H"

    omnibus_rows.append({
        "metric": metric,
        "test": method,
        "n": n,
        "statistic": statistic,
        "df": k - 1 if k > 2 else np.nan,
        "p_value": p,
        "effect_type": effect_name,
        "effect_size": effect,
    })

omnibus = pd.DataFrame(omnibus_rows)

# Koreksi Holm untuk lima pengujian utama.
omnibus["p_holm"] = multipletests(
    omnibus["p_value"], method="holm"
)[1]

omnibus["decision_raw"] = np.where(
    omnibus["p_value"] < ALPHA,
    "Signifikan", "Tidak signifikan"
)

omnibus["decision_holm"] = np.where(
    omnibus["p_holm"] < ALPHA,
    "Signifikan", "Tidak signifikan"
)

for _, row in omnibus.iterrows():
    metric = row["metric"]
    groups = group_data[metric]
    labels = list(groups)

    if len(groups) == 3 and row["p_value"] < ALPHA:
        long_df = pd.DataFrame([
            {"pipeline": label, "value": value}
            for label, values in groups.items()
            for value in values
        ])

        dunn_raw = sp.posthoc_dunn(
            long_df,
            val_col="value",
            group_col="pipeline",
            p_adjust=None
        )

        dunn_holm = sp.posthoc_dunn(
            long_df,
            val_col="value",
            group_col="pipeline",
            p_adjust="holm"
        )

        for a, b in combinations(labels, 2):
            p_raw = float(dunn_raw.loc[a, b])
            p_adj = float(dunn_holm.loc[a, b])

            posthoc_rows.append({
                "metric": metric,
                "group_a": a,
                "group_b": b,
                "p_raw": p_raw,
                "p_holm": p_adj,
                "decision": (
                    "Signifikan" if p_adj < ALPHA
                    else "Tidak signifikan"
                ),
                "omnibus_holm_pass": row["p_holm"] < ALPHA,
            })

    # Effect size pasangan: Cliff's delta.
    for a, b in combinations(labels, 2):
        x, y = groups[a], groups[b]

        delta = (
            np.sum(x[:, None] > y[None, :])
            - np.sum(x[:, None] < y[None, :])
        ) / (len(x) * len(y))

        magnitude = abs(delta)

        if magnitude < 0.147:
            category = "Negligible"
        elif magnitude < 0.33:
            category = "Small"
        elif magnitude < 0.474:
            category = "Medium"
        else:
            category = "Large"

        effect_rows.append({
            "metric": metric,
            "group_a": a,
            "group_b": b,
            "cliffs_delta": delta,
            "magnitude": category,
        })

posthoc = pd.DataFrame(posthoc_rows, columns=[
    "metric", "group_a", "group_b",
    "p_raw", "p_holm", "decision",
    "omnibus_holm_pass"
])

effects = pd.DataFrame(effect_rows)

OUTPUT.mkdir(parents=True, exist_ok=True)

omnibus.to_csv(
    OUTPUT / "omnibus_tests.csv", index=False
)
posthoc.to_csv(
    OUTPUT / "posthoc_dunn_holm.csv", index=False
)
effects.to_csv(
    OUTPUT / "pairwise_effect_sizes.csv", index=False
)

with pd.ExcelWriter(
    OUTPUT / "inferential_tests.xlsx",
    engine="openpyxl"
) as writer:
    omnibus.to_excel(
        writer, sheet_name="Omnibus Tests", index=False
    )
    posthoc.to_excel(
        writer, sheet_name="Dunn Holm", index=False
    )
    effects.to_excel(
        writer, sheet_name="Effect Sizes", index=False
    )

fmt = lambda x: f"{x:.6g}"

print("=== ANALISIS STATISTIK INFERENSIAL ===")
print("Total dataset:", len(df))
print("Alpha:", ALPHA)

print("\n=== 1. UJI KOMPARATIF ===")
print(omnibus.to_string(
    index=False, float_format=fmt
))

print("\n=== 2. POST HOC DUNN + HOLM ===")
if posthoc.empty:
    print("Tidak ada uji lanjut yang diperlukan.")
else:
    print(posthoc.to_string(
        index=False, float_format=fmt
    ))

print("\n=== 3. EFFECT SIZE ANTAR PIPELINE ===")
print(effects.to_string(
    index=False, float_format=fmt
))

print("\n=== OUTPUT ===")
print("Folder:", OUTPUT.relative_to(ROOT))
print("CSV: 3 file")
print("Excel: 1 file")
print("Dataset asli: hanya dibaca")
print("ANALISIS INFERENSIAL SELESAI")
