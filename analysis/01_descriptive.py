from pathlib import Path
import pandas as pd
import numpy as np
from scipy import stats
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import seaborn as sns

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "results/main_experiment/metrics.csv"
TABLES = ROOT / "results/analysis/tables"
FIGURES = ROOT / "results/analysis/figures"

df = pd.read_csv(SOURCE, dtype={"run_id": str})

pipelines = [
    "cloudformation-ansible",
    "terraform-ansible",
    "opentofu-ansible"
]

labels = {
    "cloudformation-ansible": "CloudFormation",
    "terraform-ansible": "Terraform",
    "opentofu-ansible": "OpenTofu"
}

metrics = {
    "plan_time_sec": "Plan Time",
    "apply_time_sec": "Apply Time",
    "ansible_time_sec": "Ansible Time",
    "total_provisioning_time_sec": "Total Provisioning Time",
    "destroy_time_sec": "Destroy Time"
}

assert len(df) == 159, "Jumlah data bukan 159"
assert df["run_id"].nunique() == 159
assert df["pipeline"].value_counts().to_dict() == {
    p: 53 for p in pipelines
}
assert df["deployment_success"].eq(1).all()

rows = []

sns.set_theme(style="whitegrid")

for metric, title in metrics.items():
    selected = [
        p for p in pipelines
        if not (
            metric == "plan_time_sec"
            and p == "cloudformation-ansible"
        )
    ]

    for pipeline in selected:
        x = pd.to_numeric(
            df.loc[df["pipeline"] == pipeline, metric],
            errors="coerce"
        )

        assert len(x) == 53
        assert np.isfinite(x).all()
        assert (x >= 0).all()

        n = len(x)
        mean = x.mean()
        sd = x.std(ddof=1)

        margin = stats.t.ppf(
            0.975, n - 1
        ) * sd / np.sqrt(n)

        rows.append({
            "metric": title,
            "pipeline": labels[pipeline],
            "n": n,
            "mean": mean,
            "median": x.median(),
            "std_dev": sd,
            "variance": x.var(ddof=1),
            "min": x.min(),
            "max": x.max(),
            "q1": x.quantile(0.25),
            "q3": x.quantile(0.75),
            "iqr": x.quantile(0.75) - x.quantile(0.25),
            "cv_percent": sd / mean * 100 if mean else np.nan,
            "ci95_lower": mean - margin,
            "ci95_upper": mean + margin
        })

    plot_df = df[df["pipeline"].isin(selected)].copy()
    plot_df[metric] = pd.to_numeric(
        plot_df[metric], errors="raise"
    )
    plot_df["Pipeline"] = plot_df["pipeline"].map(labels)

    fig, ax = plt.subplots(figsize=(8, 5))

    sns.boxplot(
        data=plot_df,
        x="Pipeline",
        y=metric,
        order=[labels[p] for p in selected],
        showmeans=True,
        ax=ax
    )

    ax.set_title(title)
    ax.set_xlabel("Pipeline")
    ax.set_ylabel("Time (seconds)")

    fig.tight_layout()

    fig.savefig(
        FIGURES / f"boxplot_{metric}.png",
        dpi=300,
        bbox_inches="tight"
    )

    plt.close(fig)

result = pd.DataFrame(rows)

result.to_csv(
    TABLES / "descriptive_statistics.csv",
    index=False,
    float_format="%.6f"
)

result.round(3).to_excel(
    TABLES / "descriptive_statistics.xlsx",
    index=False
)

print("=== STATISTIK DESKRIPTIF ===")
print("Total dataset:", len(df))

columns = [
    "metric", "pipeline", "n",
    "mean", "median", "std_dev",
    "cv_percent", "ci95_lower", "ci95_upper"
]

print(result[columns].round(3).to_string(index=False))

print("\n=== OUTPUT ===")
print("Tabel CSV dan Excel: tersedia")
print("Boxplot: 5 grafik")
print("Resolusi grafik: 300 DPI")
print("Dataset asli: hanya dibaca")
print("ANALISIS DESKRIPTIF SELESAI")
