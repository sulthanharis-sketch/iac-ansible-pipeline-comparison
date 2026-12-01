from pathlib import Path
import hashlib

import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.ticker import FuncFormatter

ROOT = Path(__file__).resolve().parent.parent

SOURCE = ROOT / "results/main_experiment/metrics.csv"

OUTPUT = (
    ROOT / "analysis/publication/final/figures"
)

OUTPUT.mkdir(parents=True, exist_ok=True)

def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

source_hash = checksum(SOURCE)

df = pd.read_csv(SOURCE, dtype={"run_id": str})

# Validasi dataset final
assert len(df) == 159
assert df["run_id"].nunique() == 159
assert df["pipeline"].nunique() == 3
assert df["pipeline"].value_counts().eq(53).all()
assert df["deployment_success"].eq(1).all()

# Font Times New Roman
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
    "font.size": 8,
    "axes.titlesize": 9,
    "axes.labelsize": 8,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "axes.linewidth": 0.8,
    "savefig.dpi": 300
})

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

colors = {
    "cloudformation-ansible": "#D9D9D9",
    "terraform-ansible": "#A6A6A6",
    "opentofu-ansible": "#808080"
}

metrics = [
    ("plan_time_sec", "(a) Plan Time"),
    ("apply_time_sec", "(b) Apply Time"),
    ("ansible_time_sec", "(c) Ansible Time"),
    ("total_provisioning_time_sec",
     "(d) Total Provisioning Time"),
    ("destroy_time_sec", "(e) Destroy Time")
]

# Layout 2-2-1
fig = plt.figure(figsize=(15.5 / 2.54, 16 / 2.54))

gs = fig.add_gridspec(
    3, 4,
    hspace=0.65,
    wspace=0.9
)

axes = [
    fig.add_subplot(gs[0, 0:2]),
    fig.add_subplot(gs[0, 2:4]),
    fig.add_subplot(gs[1, 0:2]),
    fig.add_subplot(gs[1, 2:4]),
    fig.add_subplot(gs[2, 1:3])
]

print("=== BOXPLOT GABUNGAN JITU ===")

for ax, (metric, title) in zip(axes, metrics):

    data = []
    names = []
    palette = []

    for pipeline in pipelines:

        if (
            metric == "plan_time_sec"
            and pipeline == "cloudformation-ansible"
        ):
            continue

        values = pd.to_numeric(
            df.loc[df["pipeline"] == pipeline, metric],
            errors="coerce"
        ).dropna()

        assert len(values) == 53, (
            f"Jumlah data tidak sesuai: {metric}"
        )

        assert values.gt(0).all(), (
            f"Nilai tidak positif: {metric}"
        )

        data.append(values.to_numpy())
        names.append(labels[pipeline])
        palette.append(colors[pipeline])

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
        boxprops={
            "linewidth": 0.9
        },
        whiskerprops={
            "linewidth": 0.9
        },
        capprops={
            "linewidth": 0.9
        },
        flierprops={
            "marker": "o",
            "markerfacecolor": "none",
            "markeredgecolor": "black",
            "markersize": 2.5,
            "markeredgewidth": 0.7
        }
    )

    for patch, color in zip(bp["boxes"], palette):
        patch.set_facecolor(color)

    ax.set_xticks(range(1, len(names) + 1))
    ax.set_xticklabels(names)

    # Skala visual saja; data tidak ditransformasi
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(
        FuncFormatter(lambda x, pos: f"{x:g}")
    )
    ax.yaxis.set_minor_formatter(
        FuncFormatter(lambda x, pos: f"{x:g}"
        if x / 10**int(__import__("math").floor(
            __import__("math").log10(x)
        )) in (2, 3, 4, 6) else "")
    )

    ax.set_title(title)
    ax.set_ylabel("Time (s, log scale)")
    ax.set_xlabel("Pipeline")

    ax.grid(
        axis="y",
        which="major",
        linestyle="--",
        alpha=0.4,
        linewidth=0.5
    )

    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    print(f"OK: {metric}")

fig.subplots_adjust(
    left=0.12,
    right=0.97,
    top=0.95,
    bottom=0.08
)

name = "figure_07_combined_boxplots_JITU_FINAL"

png_path = OUTPUT / f"{name}.png"
pdf_path = OUTPUT / f"{name}.pdf"

# Mencegah penimpaan file
assert not png_path.exists(), "File PNG sudah ada"
assert not pdf_path.exists(), "File PDF sudah ada"

fig.savefig(png_path, dpi=300)
fig.savefig(pdf_path)

plt.close(fig)

assert checksum(SOURCE) == source_hash

print("")
print("=== OUTPUT ===")
print("Dataset:", len(df))
print("Font:", font_name)
print("Jumlah panel: 5")
print("Skala Y: Logaritmik")
print("Outlier: Dipertahankan")
print("Resolusi: 300 DPI")
print("PNG:", png_path)
print("PDF:", pdf_path)
print("Dataset asli: Identik")
print("Grafik lama: Tidak ditimpa")
print("PEMBUATAN BOXPLOT GABUNGAN SELESAI")
