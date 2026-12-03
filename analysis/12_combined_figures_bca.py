
from pathlib import Path
import hashlib
import math
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.ticker import (
    FuncFormatter, MaxNLocator
)

ROOT = Path(__file__).resolve().parent.parent



SOURCE = ROOT / "results/main_experiment/metrics.csv"

SUMMARY = (
    ROOT / "results/analysis/tables"
    / "descriptive_statistics.csv"
)

OUTPUT = (
    ROOT / "analysis/publication/final"
    / "figures_3x2"
)

def checksum(path):
    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()

protected = [
    SOURCE,
    SUMMARY,
    ROOT / "results/main_experiment/environment_checks.csv",
    ROOT / "results/main_experiment/run_progress.csv",
    ROOT / "results/randomized_schedule.csv",
]

before = {
    p: checksum(p) for p in protected
}

df = pd.read_csv(
    SOURCE, dtype={"run_id": str}
)

summary = pd.read_csv(SUMMARY)

pipelines = [
    "cloudformation-ansible",
    "terraform-ansible",
    "opentofu-ansible"
]

labels = {
    "cloudformation-ansible": "CF",
    "terraform-ansible": "TF",
    "opentofu-ansible": "OT"
}

full_names = {
    "cloudformation-ansible": "CloudFormation",
    "terraform-ansible": "Terraform",
    "opentofu-ansible": "OpenTofu"
}

colors = {
    "cloudformation-ansible": "#D9D9D9",
    "terraform-ansible": "#A6A6A6",
    "opentofu-ansible": "#808080"
}

metrics = [
    ("plan_time_sec", "Plan Time"),
    ("apply_time_sec", "Apply Time"),
    ("ansible_time_sec", "Ansible Time"),
    (
        "total_provisioning_time_sec",
        "Total Provisioning Time"
    ),
    ("destroy_time_sec", "Destroy Time")
]

assert len(df) == 159
assert df["run_id"].nunique() == 159

assert df["pipeline"].value_counts().to_dict() == {
    p: 53 for p in pipelines
}

assert df["deployment_success"].eq(1).all()

assert len(summary) == 14
assert summary["n"].eq(53).all()

assert not summary.duplicated(
    ["metric", "pipeline"]
).any()

assert np.isfinite(
    summary[
        ["mean", "ci95_lower", "ci95_upper"]
    ].to_numpy()
).all()

assert (
    summary["ci95_lower"] <= summary["mean"]
).all()

assert (
    summary["mean"] <= summary["ci95_upper"]
).all()

def selected_pipelines(metric):
    return [
        p for p in pipelines
        if not (
            metric == "plan_time_sec"
            and p == "cloudformation-ansible"
        )
    ]

def get_values(metric, pipeline):
    x = pd.to_numeric(
        df.loc[
            df["pipeline"] == pipeline,
            metric
        ],
        errors="raise"
    ).to_numpy(dtype=float)

    assert len(x) == 53
    assert np.isfinite(x).all()
    assert (x > 0).all()

    return x

# Validasi CI dan mean terhadap data sumber.
for metric, title in metrics:
    for p in selected_pipelines(metric):
        part = summary.loc[
            (summary["metric"] == title)
            & (
                summary["pipeline"]
                == full_names[p]
            )
        ]

        assert len(part) == 1

        assert np.isclose(
            part["mean"].iloc[0],
            get_values(metric, p).mean(),
            rtol=0,
            atol=0.000001
        )

print("Dataset: PASS")
print("Mean dan struktur CI: PASS")

import os

custom_font = os.environ.get("TA_FONT_PATH")

font_path = (
    Path(custom_font)
    if custom_font
    else Path("/mnt/c/Windows/Fonts/times.ttf")
)

if custom_font and not font_path.is_file():
    raise FileNotFoundError(font_path)

if font_path.is_file():
    font_manager.fontManager.addfont(str(font_path))
    font_name = font_manager.FontProperties(
        fname=str(font_path)
    ).get_name()
else:
    available = {
        f.name for f in font_manager.fontManager.ttflist
    }
    font_name = (
        "Times New Roman"
        if "Times New Roman" in available
        else "DejaVu Serif"
    )

plt.rcParams.update({
    "font.family": font_name,
    "font.size": 8,
    "axes.titlesize": 8.5,
    "axes.labelsize": 8,
    "xtick.labelsize": 8,
    "ytick.labelsize": 7.5,
    "axes.linewidth": 0.8,
    "savefig.dpi": 300,
    "pdf.fonttype": 42,
    "figure.facecolor": "white",
    "axes.facecolor": "white"
})

OUTPUT.mkdir(
    parents=True, exist_ok=False
)

def make_layout():
    fig = plt.figure(
        figsize=(15.5 / 2.54, 8.5 / 2.54)
    )

    gs = fig.add_gridspec(
        2, 6,
        hspace=0.85,
        wspace=1.25
    )

    axes = [
        fig.add_subplot(gs[0, 0:2]),
        fig.add_subplot(gs[0, 2:4]),
        fig.add_subplot(gs[0, 4:6]),
        fig.add_subplot(gs[1, 1:3]),
        fig.add_subplot(gs[1, 3:5])
    ]

    fig.subplots_adjust(
        left=0.085,
        right=0.985,
        top=0.92,
        bottom=0.13
    )

    return fig, axes

def style_axis(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    ax.grid(
        axis="y",
        which="major",
        linestyle="--",
        color="#CCCCCC",
        linewidth=0.5
    )

    ax.set_axisbelow(True)

def save_figure(fig, name):
    for ext in ["png", "pdf"]:
        path = OUTPUT / f"{name}.{ext}"

        assert not path.exists()

        fig.savefig(
            path,
            dpi=300,
            facecolor="white"
        )

        print("OK:", path.name)

    plt.close(fig)

def log_minor_formatter(x, pos):
    if x <= 0:
        return ""

    mantissa = x / (
        10 ** math.floor(math.log10(x))
    )

    if np.isclose(
        mantissa, [2, 3, 4, 6]
    ).any():
        return f"{x:g}"

    return ""

# ==================================================
# GAMBAR 1: BOXPLOT FULL RANGE, SKALA LOGARITMIK
# ==================================================

print("=== BOXPLOT GABUNGAN 3-2 ===")

fig, axes = make_layout()

for i, (ax, (metric, title)) in enumerate(
    zip(axes, metrics)
):
    selected = selected_pipelines(metric)

    data = [
        get_values(metric, p)
        for p in selected
    ]

    bp = ax.boxplot(
        data,
        patch_artist=True,
        widths=0.48,
        whis=1.5,
        showfliers=True,
        medianprops={
            "color": "black",
            "linewidth": 1.4
        },
        boxprops={"linewidth": 0.9},
        whiskerprops={"linewidth": 0.9},
        capprops={"linewidth": 0.9},
        flierprops={
            "marker": "o",
            "markerfacecolor": "none",
            "markeredgecolor": "black",
            "markersize": 2.5,
            "markeredgewidth": 0.7
        }
    )

    for patch, p in zip(
        bp["boxes"], selected
    ):
        patch.set_facecolor(colors[p])

    ax.set_xticks(
        range(1, len(selected) + 1)
    )

    ax.set_xticklabels(
        [labels[p] for p in selected]
    )

    ax.set_yscale("log")

    ax.yaxis.set_major_formatter(
        FuncFormatter(
            lambda x, pos: f"{x:g}"
        )
    )

    ax.yaxis.set_minor_formatter(
        FuncFormatter(log_minor_formatter)
    )

    ax.set_title(
        f"({chr(97+i)}) {title}"
    )

    ax.set_ylabel("Time (s, log scale)")
    ax.set_xlabel("Pipeline")

    style_axis(ax)

    # Memastikan semua nilai termasuk outlier
    # berada dalam rentang sumbu.
    low, high = ax.get_ylim()

    assert low <= min(
        x.min() for x in data
    )

    assert high >= max(
        x.max() for x in data
    )

    print("PASS:", title)

save_figure(
    fig,
    "figure_07_combined_boxplots_FINAL_3x2"
)

# ==================================================
# GAMBAR 2: MEAN + 95% CI BOOTSTRAP BCa
# ==================================================

print("=== MEAN + CI BCa 3-2 ===")

fig, axes = make_layout()

count = 0

for i, (ax, (metric, title)) in enumerate(
    zip(axes, metrics)
):
    selected = selected_pipelines(metric)

    names = [
        full_names[p] for p in selected
    ]

    part = (
        summary.loc[
            summary["metric"] == title
        ]
        .set_index("pipeline")
        .loc[names]
    )

    mean = part["mean"].to_numpy()
    lower = part["ci95_lower"].to_numpy()
    upper = part["ci95_upper"].to_numpy()

    errors = np.vstack([
        mean - lower,
        upper - mean
    ])

    assert (errors >= 0).all()

    x = np.arange(len(selected))

    ax.errorbar(
        x,
        mean,
        yerr=errors,
        fmt="o",
        color="black",
        ecolor="black",
        markersize=4,
        elinewidth=1.1,
        capsize=3,
        capthick=1
    )

    ax.set_xticks(x)

    ax.set_xticklabels(
        [labels[p] for p in selected]
    )

    ax.set_xlim(
        -0.15, len(selected) - 0.85
    )

    ax.set_title(
        f"({chr(97+i)}) {title}"
    )

    ax.set_ylabel("Time (s)")

    ax.yaxis.set_major_locator(
        MaxNLocator(5)
    )

    style_axis(ax)

    low, high = ax.get_ylim()

    assert low <= lower.min()
    assert high >= upper.max()

    count += len(mean)

    print(
        f"PASS: {title} | CI: {len(mean)}"
    )

assert count == 14

save_figure(
    fig,
    "figure_06_mean_CI_BCa_FINAL_3x2"
)

for p, digest in before.items():
    assert checksum(p) == digest
    print("MATCH:", p.relative_to(ROOT))

print("Total CI:", count)
print("Layout: 3-2")
print("Font:", font_name)
print("Resolusi: 300 DPI")
print("PNG:", len(list(OUTPUT.glob("*.png"))))
print("PDF:", len(list(OUTPUT.glob("*.pdf"))))
print("Dataset dan statistik: Identik")
print("PEMBUATAN GRAFIK SELESAI")
