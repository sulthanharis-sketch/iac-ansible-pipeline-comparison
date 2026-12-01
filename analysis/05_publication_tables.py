from pathlib import Path
import pandas as pd
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parent.parent
ANALYSIS = ROOT / "analysis"
OUTPUT = ANALYSIS / "publication/tables"
OUTPUT.mkdir(parents=True, exist_ok=True)

# Membaca hasil analisis sebelumnya
descriptive = pd.read_csv(
    ROOT / "results/analysis/tables/descriptive_statistics.csv"
)
distribution = pd.read_csv(
    ANALYSIS / "final_summary/distribution_summary.csv"
)
normality = pd.read_csv(
    ANALYSIS / "assumption_tests/normality_shapiro.csv"
)
homogeneity = pd.read_csv(
    ANALYSIS / "assumption_tests/homogeneity_levene.csv"
)
omnibus = pd.read_csv(
    ANALYSIS / "inferential_tests/omnibus_tests.csv"
)
posthoc = pd.read_csv(
    ANALYSIS / "inferential_tests/posthoc_dunn_holm.csv"
)
effects = pd.read_csv(
    ANALYSIS / "inferential_tests/pairwise_effect_sizes.csv"
)
network = pd.read_csv(
    ANALYSIS / "final_summary/network_summary.csv"
)
software = pd.read_csv(
    ANALYSIS / "final_summary/software_versions.csv"
)

# Dataset asli hanya dibaca
metrics = pd.read_csv(
    ROOT / "results/main_experiment/metrics.csv",
    dtype={"run_id": str}
)

assert len(metrics) == 159
assert metrics["run_id"].nunique() == 159
assert metrics["pipeline"].value_counts().eq(53).all()
assert metrics["deployment_success"].eq(1).all()

# Format dokumen sesuai template JITU
doc = Document()
section = doc.sections[0]

section.page_width = Cm(21)
section.page_height = Cm(29.7)
section.left_margin = Cm(3)
section.top_margin = Cm(3)
section.right_margin = Cm(2.5)
section.bottom_margin = Cm(2.5)

style = doc.styles["Normal"]
style.font.name = "Times New Roman"
style.font.size = Pt(8)
style.font.color.rgb = RGBColor(0, 0, 0)
style.paragraph_format.space_after = Pt(0)
style.paragraph_format.line_spacing = 1

def format_value(value, column):
    if pd.isna(value):
        return "N/A"

    if isinstance(value, bool):
        return "Ya" if value else "Tidak"

    if isinstance(value, (int, float)):
        if column.startswith("p_") or column == "p":
            if 0 < abs(value) < 0.001:
                return f"{value:.3e}"
            return f"{value:.4f}"

        if column in [
            "n", "df", "groups", "count",
            "total", "available", "unavailable"
        ]:
            return str(int(value))

        return f"{value:.3f}"

    return str(value)

def border(element, edge, val="single"):
    borders = element.find(qn("w:tblBorders"))

    if borders is None:
        borders = OxmlElement("w:tblBorders")
        element.append(borders)

    item = OxmlElement(f"w:{edge}")
    item.set(qn("w:val"), val)
    item.set(qn("w:sz"), "4")
    item.set(qn("w:color"), "000000")
    borders.append(item)

def set_cell(cell, value, bold=False):
    cell.text = str(value)
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    for run in p.runs:
        run.font.name = "Times New Roman"
        run.font.size = Pt(8)
        run.font.color.rgb = RGBColor(0, 0, 0)
        run.bold = bold

def add_table(number, title, data, columns, note=""):
    # Pastikan kolom sumber tersedia
    missing = set(columns) - set(data.columns)

    if missing:
        raise ValueError(
            f"Tabel {number}: kolom tidak tersedia {missing}"
        )

    data = data[list(columns)].copy()

    doc.add_paragraph()

    caption = doc.add_paragraph(
        f"Tabel {number}. {title}"
    )
    caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption.paragraph_format.keep_with_next = True

    table = doc.add_table(
        rows=1,
        cols=len(columns)
    )
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False

    width = 15.5 / len(columns)

    for col in table.columns:
        col.width = Cm(width)

    props = table._tbl.tblPr

    for edge in ["top", "bottom"]:
        border(props, edge)

    for edge in [
        "left", "right", "insideV", "insideH"
    ]:
        border(props, edge, "nil")

    header = table.rows[0]

    repeat = OxmlElement("w:tblHeader")
    header._tr.get_or_add_trPr().append(repeat)

    for i, label in enumerate(columns.values()):
        header.cells[i].width = Cm(width)
        set_cell(header.cells[i], label, True)

        tcpr = header.cells[i]._tc.get_or_add_tcPr()
        borders = OxmlElement("w:tcBorders")
        bottom = OxmlElement("w:bottom")
        bottom.set(qn("w:val"), "single")
        bottom.set(qn("w:sz"), "4")
        borders.append(bottom)
        tcpr.append(borders)

    for _, row in data.iterrows():
        cells = table.add_row().cells

        for i, column in enumerate(columns):
            cells[i].width = Cm(width)
            set_cell(
                cells[i],
                format_value(row[column], column)
            )

    if note:
        p = doc.add_paragraph(note)

        for run in p.runs:
            run.italic = True

    doc.add_paragraph()

    print(
        f"OK: Tabel {number} - {title}"
        f" ({len(data)} baris)"
    )

# TABEL 1: Statistik deskriptif
descriptive = descriptive.merge(
    distribution[["metric", "pipeline", "iqr"]],
    on=["metric", "pipeline"],
    how="left",
    validate="one_to_one"
) if "iqr" not in descriptive.columns else descriptive

assert len(descriptive) == 14
assert descriptive["iqr"].notna().all()

descriptive["ci95"] = descriptive.apply(
    lambda r: (
        f"{r['ci95_lower']:.3f} - "
        f"{r['ci95_upper']:.3f}"
    ),
    axis=1
)

add_table(
    1,
    "Statistik Deskriptif Waktu Eksekusi Pipeline",
    descriptive,
    {
        "metric": "Metrik",
        "pipeline": "Pipeline",
        "n": "n",
        "mean": "Mean",
        "median": "Median",
        "std_dev": "SD",
        "cv_percent": "CV (%)",
        "iqr": "IQR",
        "ci95": "95% CI"
    },
    "Satuan waktu: detik. CI merupakan interval "
    "kepercayaan 95% untuk rata-rata. "
    "Plan Time CloudFormation tidak tersedia."
)

# TABEL 2: Normalitas
add_table(
    2,
    "Hasil Uji Normalitas Shapiro-Wilk",
    normality,
    {
        "metric": "Metrik",
        "pipeline": "Pipeline",
        "n": "n",
        "shapiro_w": "W",
        "p_value": "p-value",
        "decision": "Keputusan"
    },
    "Taraf signifikansi 0,05."
)

# TABEL 3: Homogenitas
add_table(
    3,
    "Hasil Uji Homogenitas Levene",
    homogeneity,
    {
        "metric": "Metrik",
        "groups": "Kelompok",
        "levene_stat": "Statistik",
        "p_value": "p-value",
        "decision": "Keputusan"
    },
    "Taraf signifikansi 0,05."
)

# TABEL 4: Uji komparatif
add_table(
    4,
    "Hasil Uji Komparatif Antar-Pipeline",
    omnibus,
    {
        "metric": "Metrik",
        "test": "Uji",
        "statistic": "U/H",
        "p_value": "p-value",
        "p_holm": "p-Holm",
        "effect_size": "Effect Size",
        "decision_holm": "Keputusan"
    },
    "Keputusan utama berdasarkan p-value terkoreksi "
    "Holm pada taraf 0,05. Ukuran efek: "
    "rank-biserial untuk Plan Time dan "
    "eta-squared H untuk Kruskal-Wallis."
)

# TABEL 5: Post hoc Apply Time
apply_posthoc = posthoc[
    posthoc["metric"].eq("Apply Time")
].copy()

apply_effects = effects[
    effects["metric"].eq("Apply Time")
][[
    "metric", "group_a", "group_b",
    "cliffs_delta", "magnitude"
]]

apply_posthoc = apply_posthoc.merge(
    apply_effects,
    on=["metric", "group_a", "group_b"],
    how="left",
    validate="one_to_one"
)

assert len(apply_posthoc) == 3
assert apply_posthoc["cliffs_delta"].notna().all()

add_table(
    5,
    "Hasil Uji Post Hoc Apply Time",
    apply_posthoc,
    {
        "group_a": "Pipeline A",
        "group_b": "Pipeline B",
        "p_raw": "p-value",
        "p_holm": "p-Holm",
        "cliffs_delta": "Cliff's Delta",
        "magnitude": "Kategori Efek",
        "decision": "Keputusan"
    },
    "Post hoc Dunn dengan koreksi Holm. "
    "Apply Time signifikan pada uji omnibus "
    "setelah koreksi Holm."
)

# TABEL 6: Kondisi jaringan
add_table(
    6,
    "Ringkasan Kondisi Jaringan Eksperimen",
    network,
    {
        "indicator": "Indikator",
        "total": "Total",
        "available": "Tersedia",
        "unavailable": "Tidak Tersedia",
        "mean": "Mean",
        "median": "Median",
        "std_dev": "SD"
    },
    "DNS dan ICMP dalam milidetik, SSH Wait "
    "dalam detik. ICMP tidak menghasilkan data "
    "pengukuran yang tersedia."
)

# TABEL 7: Versi software
add_table(
    7,
    "Konsistensi Versi Software Lingkungan Eksperimen",
    software,
    {
        "software": "Software",
        "recorded_version": "Versi Tercatat",
        "count": "Jumlah Run"
    },
    "Versi berdasarkan hasil pencatatan otomatis "
    "environment checks."
)

target = OUTPUT / "tabel_hasil_penelitian_JITU.docx"

doc.save(target)

print("\n=== OUTPUT PUBLIKASI ===")
print("Dataset:", len(metrics), "run")
print("Jumlah tabel: 7")
print("File:", target.relative_to(ROOT))
print("Format: Times New Roman 8 pt")
print("Garis vertikal: Tidak ada")
print("Dataset asli: Hanya dibaca")
print("PEMBUATAN TABEL SELESAI")
