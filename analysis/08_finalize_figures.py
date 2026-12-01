from pathlib import Path
import hashlib

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.ticker import MaxNLocator

ROOT = Path(__file__).resolve().parent.parent

SOURCE = ROOT / "results/main_experiment/metrics.csv"

SUMMARY = (
    ROOT / "results/analysis/tables"
    / "descriptive_statistics.csv"
)

OUTPUT = ROOT / "analysis/publication/final/figures"

def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

source_hash = checksum(SOURCE)
summary_hash = checksum(SUMMARY)

df = pd.read_csv(SOURCE, dtype={"run_id": str})
summary = pd.read_csv(SUMMARY)

assert len(df) == 159
assert df["run_id"].nunique() == 159
assert df["pipeline"].nunique() == 3
assert df["pipeline"].value_counts().eq(53).all()
assert df["deployment_success"].eq(1).all()

OUTPUT.mkdir(parents=True, exist_ok=True)

if list(OUTPUT.glob("*.png")) or list(OUTPUT.glob("*.pdf")):
    raise SystemExit(
        "STOP: Grafik final sudah tersedia."
    )

# ==========================================
# 1. FORMAT PUBLIKASI
# ==========================================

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
    "axes.titlesize": 9,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "axes.linewidth": 0.7,
    "savefig.dpi": 300,
    "pdf.fonttype": 42,
    "axes.unicode_minus": False,
})

pipelines = [
    "cloudformation-ansible",
    "terraform-ansible",
    "opentofu-ansible",
]

labels = {
    "cloudformation-ansible": "CF",
    "terraform-ansible": "TF",
    "opentofu-ansible": "OT",
}

colors = {
    "cloudformation-ansible": "#D9D9D9",
    "terraform-ansible": "#AAAAAA",
    "opentofu-ansible": "#808080",
}

metrics = {
    "plan_time_sec": "Plan Time",
    "apply_time_sec": "Apply Time",
    "ansible_time_sec": "Ansible Time",
    "total_provisioning_time_sec": "Total Provisioning Time",
    "destroy_time_sec": "Destroy Time",
}

WIDTH = 15.5 / 2.54

def style_axis(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    ax.grid(
        axis="y",
        linestyle="--",
        linewidth=0.5,
        color="#CCCCCC",
    )

    ax.set_axisbelow(True)
    ax.yaxis.set_major_locator(MaxNLocator(5))

def save_figure(fig, name):
    fig.savefig(
        OUTPUT / f"{name}.png",
        dpi=300,
        facecolor="white",
    )

    fig.savefig(
        OUTPUT / f"{name}.pdf",
        facecolor="white",
    )

    plt.close(fig)

    print(f"OK: {name} | PNG + PDF")

# ==========================================
# 2. BOXPLOT FULL RANGE DAN ZOOM
# ==========================================

print("=== FINALISASI BOXPLOT JITU ===")

for number, (metric, title) in enumerate(
    metrics.items(), start=1
):
    groups = [
        p for p in pipelines
        if not (
            metric == "plan_time_sec"
            and p == "cloudformation-ansible"
        )
    ]

    values = [
        pd.to_numeric(
            df.loc[df["pipeline"] == p, metric],
            errors="coerce",
        ).dropna().to_numpy()
        for p in groups
    ]

    assert all(len(v) == 53 for v in values)

    fig, axes = plt.subplots(
        1, 2,
        figsize=(WIDTH, 3.0),
        layout="constrained",
    )

    for ax in axes:
        bp = ax.boxplot(
            values,
            widths=0.48,
            whis=1.5,
            showfliers=True,
            patch_artist=True,
            medianprops={
                "color": "black",
                "linewidth": 1.4,
            },
            boxprops={
                "linewidth": 0.8,
            },
            whiskerprops={
                "linewidth": 0.8,
            },
            capprops={
                "linewidth": 0.8,
            },
            flierprops={
                "marker": "o",
                "markersize": 3,
                "markerfacecolor": "none",
                "markeredgecolor": "black",
                "markeredgewidth": 0.7,
            },
        )

        for patch, p in zip(bp["boxes"], groups):
            patch.set_facecolor(colors[p])

        ax.set_xticks(
            range(1, len(groups) + 1),
            [labels[p] for p in groups],
        )

        ax.set_xlabel("Pipeline")
        ax.set_ylabel(f"{title} (s)")

        style_axis(ax)

    axes[0].set_title("(a) Full range")

    # Zoom berdasarkan whisker seluruh pipeline.
    # Tidak ada observasi yang dihapus.

    whisker_values = []

    for v in values:
        q1, q3 = np.percentile(v, [25, 75])
        iqr = q3 - q1

        inside = v[
            (v >= q1 - 1.5 * iqr)
            & (v <= q3 + 1.5 * iqr)
        ]

        whisker_values.extend([
            inside.min(),
            inside.max(),
        ])

    low = min(whisker_values)
    high = max(whisker_values)

    padding = max((high - low) * 0.12, 0.2)

    ymin = max(0, low - padding)
    ymax = high + padding

    axes[1].set_ylim(ymin, ymax)
    axes[1].set_title("(b) Zoomed view")

    save_figure(
        fig,
        f"figure_{number:02d}_boxplot_{metric}_FINAL",
    )

    print(
        f"    Zoom: {ymin:.3f} - "
        f"{ymax:.3f} detik"
    )

# ==========================================
# 3. MEAN DAN CONFIDENCE INTERVAL 95%
# ==========================================

print("\n=== FINALISASI GRAFIK MEAN + CI ===")

fig, axes = plt.subplots(
    3, 2,
    figsize=(WIDTH, 7.0),
    layout="constrained",
)

axes = axes.ravel()

short_labels = {
    "CloudFormation": "CF",
    "Terraform": "TF",
    "OpenTofu": "OT",
}

for i, title in enumerate(metrics.values()):
    ax = axes[i]

    part = summary.loc[
        summary["metric"] == title
    ].copy()

    assert len(part) == (
        2 if title == "Plan Time" else 3
    )

    means = part["mean"].to_numpy()
    lower = part["ci95_lower"].to_numpy()
    upper = part["ci95_upper"].to_numpy()

    x = np.arange(len(part))

    ax.errorbar(
        x,
        means,
        yerr=[
            means - lower,
            upper - means,
        ],
        fmt="o",
        color="black",
        markersize=4,
        capsize=3,
        linewidth=1,
    )

    ax.set_xticks(
        x,
        [
            short_labels.get(p, p)
            for p in part["pipeline"]
        ],
    )

    ax.set_title(
        f"({chr(97+i)}) {title}"
    )

    ax.set_ylabel("Time (s)")
    style_axis(ax)

axes[5].axis("off")

save_figure(
    fig,
    "figure_06_mean_confidence_interval_FINAL",
)

# ==========================================
# 4. VALIDASI OUTPUT
# ==========================================

assert len(list(OUTPUT.glob("*.png"))) == 6
assert len(list(OUTPUT.glob("*.pdf"))) == 6

assert checksum(SOURCE) == source_hash
assert checksum(SUMMARY) == summary_hash

print("\n=== OUTPUT FINAL ===")
print("Dataset: 159 run")
print("Font:", font_name)
print("Lebar grafik: 15.5 cm")
print("Boxplot: 5 gambar multipanel")
print("Mean + CI: 1 gambar multipanel")
print("PNG: 6 file")
print("PDF: 6 file")
print("Resolusi PNG: 300 DPI")
print("Outlier: Dipertahankan")
print("Dataset asli: Identik")
print("Statistik deskriptif: Identik")
print("Folder:", OUTPUT.relative_to(ROOT))
print("\nFINALISASI GRAFIK SELESAI")
