from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib import font_manager

ROOT = Path(__file__).resolve().parent.parent

SOURCE = ROOT / "results/main_experiment/metrics.csv"
SUMMARY = ROOT / "results/analysis/tables/descriptive_statistics.csv"
OUTPUT = ROOT / "analysis/publication/figures"

OUTPUT.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(SOURCE, dtype={"run_id": str})
summary = pd.read_csv(SUMMARY)

assert len(df) == 159
assert df["run_id"].nunique() == 159
assert df["pipeline"].value_counts().eq(53).all()
assert df["deployment_success"].eq(1).all()

# Gunakan font Windows tanpa mengubah font sistem
font_path = Path(
    __import__("os").environ.get(
        "TA_FONT_PATH",
        "/mnt/c/Windows/Fonts/times.ttf"
    )
)

if font_path.is_file():
    font_manager.fontManager.addfont(str(font_path))
    font_name = font_manager.FontProperties(
        fname=str(font_path)
    ).get_name()
else:
    font_name = "DejaVu Serif"

plt.rcParams.update({
    "font.family": font_name,
    "font.size": 9,
    "axes.labelsize": 9,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "axes.linewidth": 0.8,
    "savefig.dpi": 300,
    "pdf.fonttype": 42,
    "figure.facecolor": "white",
    "axes.facecolor": "white"
})

pipelines = {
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

def style_axis(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(
        axis="y",
        linestyle="--",
        linewidth=0.4,
        color="0.8"
    )
    ax.set_axisbelow(True)

def save_figure(fig, filename):
    fig.savefig(
        OUTPUT / f"{filename}.png",
        dpi=300,
        bbox_inches="tight",
        facecolor="white"
    )
    fig.savefig(
        OUTPUT / f"{filename}.pdf",
        bbox_inches="tight",
        facecolor="white"
    )
    plt.close(fig)

    print(f"OK: {filename} | PNG + PDF")

print("=== PEMBUATAN GRAFIK PUBLIKASI JITU ===")
print("Dataset:", len(df))
print("Font:", font_name)

# 1. BOXPLOT SELURUH METRIK
for number, (column, title) in enumerate(
    metrics.items(), start=1
):
    groups = []
    labels = []

    for pipeline, label in pipelines.items():

        if (
            column == "plan_time_sec"
            and pipeline == "cloudformation-ansible"
        ):
            continue

        values = pd.to_numeric(
            df.loc[df["pipeline"].eq(pipeline), column],
            errors="coerce"
        ).dropna()

        assert len(values) == 53
        assert np.isfinite(values).all()

        groups.append(values.to_numpy())
        labels.append(label)

    fig, ax = plt.subplots(figsize=(5.8, 3.5))

    bp = ax.boxplot(
        groups,
        tick_labels=labels,
        widths=0.45,
        patch_artist=True,
        showfliers=True,
        boxprops={
            "edgecolor": "black",
            "linewidth": 0.9
        },
        medianprops={
            "color": "black",
            "linewidth": 1.5
        },
        whiskerprops={"color": "black"},
        capprops={"color": "black"},
        flierprops={
            "marker": "o",
            "markersize": 3,
            "markerfacecolor": "none",
            "markeredgecolor": "black",
            "markeredgewidth": 0.7
        }
    )

    shades = ["0.85", "0.65", "0.45"]

    for box, shade in zip(bp["boxes"], shades):
        box.set_facecolor(shade)

    ax.set_xlabel("Pipeline")
    ax.set_ylabel(f"{title} (s)")

    style_axis(ax)
    fig.tight_layout()

    save_figure(
        fig,
        f"figure_{number:02d}_boxplot_{column}"
    )

# 2. MEAN DAN CONFIDENCE INTERVAL 95%
fig, axes = plt.subplots(
    3, 2,
    figsize=(7.2, 8.5)
)

axes = axes.flatten()

for i, title in enumerate(metrics.values()):
    ax = axes[i]

    data = summary[
        summary["metric"].eq(title)
    ].copy()

    order = [
        label for label in pipelines.values()
        if label in data["pipeline"].values
    ]

    data = data.set_index("pipeline").loc[order]

    expected = 2 if title == "Plan Time" else 3
    assert len(data) == expected

    mean = data["mean"].to_numpy()
    lower = data["ci95_lower"].to_numpy()
    upper = data["ci95_upper"].to_numpy()

    assert np.isfinite(mean).all()
    assert np.isfinite(lower).all()
    assert np.isfinite(upper).all()

    errors = np.vstack([
        mean - lower,
        upper - mean
    ])

    positions = np.arange(len(data))

    ax.errorbar(
        positions,
        mean,
        yerr=errors,
        fmt="o",
        color="black",
        ecolor="black",
        capsize=4,
        markersize=4,
        linewidth=1
    )

    ax.set_xticks(positions)
    ax.set_xticklabels(order, fontsize=7)
    ax.set_xlim(-0.5, len(data) - 0.5)
    ax.set_ylabel("Time (s)")

    ax.set_title(
        f"({chr(97+i)}) {title}",
        fontsize=9
    )

    style_axis(ax)

axes[5].axis("off")

fig.tight_layout(pad=1.5)

save_figure(
    fig,
    "figure_06_mean_confidence_interval"
)

print("\n=== OUTPUT PUBLIKASI ===")
print("Folder:", OUTPUT.relative_to(ROOT))
print("Jumlah grafik: 6")
print("PNG: 6 file")
print("PDF: 6 file")
print("Resolusi PNG: 300 DPI")
print("Outlier: Tetap ditampilkan")
print("Dataset asli: Hanya dibaca")
print("PEMBUATAN GRAFIK SELESAI")
