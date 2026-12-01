from pathlib import Path
import hashlib

from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import (
    WD_TABLE_ALIGNMENT,
    WD_CELL_VERTICAL_ALIGNMENT,
)
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parent.parent

SOURCE = (
    ROOT / "analysis/publication/tables"
    / "tabel_hasil_penelitian_JITU.docx"
)

OUTPUT = (
    ROOT / "analysis/publication/final/tables"
    / "tabel_hasil_penelitian_JITU_FINAL.docx"
)

DATASET = ROOT / "results/main_experiment/metrics.csv"

def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

assert SOURCE.is_file(), "Dokumen sumber tidak ditemukan"
assert DATASET.is_file(), "Dataset tidak ditemukan"

source_hash = checksum(SOURCE)
dataset_hash = checksum(DATASET)

doc = Document(SOURCE)

assert len(doc.tables) == 7, "Jumlah tabel bukan 7"

# ==================================================
# 1. FORMAT HALAMAN JITU
# ==================================================

for section in doc.sections:
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.left_margin = Cm(3)
    section.right_margin = Cm(2.5)
    section.top_margin = Cm(3)
    section.bottom_margin = Cm(2.5)

style = doc.styles["Normal"]
style.font.name = "Times New Roman"
style.font.size = Pt(10)

def format_paragraph(p, size=8, bold=False):
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0

    for run in p.runs:
        run.font.name = "Times New Roman"
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = RGBColor(0, 0, 0)

def set_cell_text(cell, value):
    cell.text = str(value)

def prevent_row_split(row):
    trPr = row._tr.get_or_add_trPr()

    if trPr.find(qn("w:cantSplit")) is None:
        trPr.append(OxmlElement("w:cantSplit"))

def repeat_header(row):
    trPr = row._tr.get_or_add_trPr()

    if trPr.find(qn("w:tblHeader")) is None:
        trPr.append(OxmlElement("w:tblHeader"))

def set_cell_border(cell, edge, val, size=4):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = tcPr.find(qn("w:tcBorders"))

    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tcPr.append(borders)

    element = borders.find(qn(f"w:{edge}"))

    if element is None:
        element = OxmlElement(f"w:{edge}")
        borders.append(element)

    element.set(qn("w:val"), val)
    element.set(qn("w:sz"), str(size))
    element.set(qn("w:color"), "000000")

def set_table_width(table, widths):
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    assert len(table.columns) == len(widths)
    assert abs(sum(widths) - 15.5) < 0.001

    for i, width in enumerate(widths):
        table.columns[i].width = Cm(width)

    for row in table.rows:
        for i, cell in enumerate(row.cells):
            cell.width = Cm(widths[i])

    tblPr = table._tbl.tblPr
    tblW = tblPr.find(qn("w:tblW"))

    if tblW is None:
        tblW = OxmlElement("w:tblW")
        tblPr.append(tblW)

    tblW.set(qn("w:type"), "dxa")
    tblW.set(qn("w:w"), str(Cm(15.5).twips))

    margins = tblPr.find(qn("w:tblCellMar"))

    if margins is None:
        margins = OxmlElement("w:tblCellMar")
        tblPr.append(margins)

    for side in ("top", "bottom", "left", "right"):
        element = margins.find(qn(f"w:{side}"))

        if element is None:
            element = OxmlElement(f"w:{side}")
            margins.append(element)

        element.set(qn("w:w"), "55")
        element.set(qn("w:type"), "dxa")

def format_table(table):
    table.style = "Normal Table"

    for i, row in enumerate(table.rows):
        prevent_row_split(row)

        for cell in row.cells:
            cell.vertical_alignment = (
                WD_CELL_VERTICAL_ALIGNMENT.CENTER
            )

            for edge in (
                "top", "bottom", "left", "right",
                "insideH", "insideV"
            ):
                set_cell_border(cell, edge, "nil")

            for p in cell.paragraphs:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                format_paragraph(p, 8, i == 0)

                # Jaga seluruh baris tabel tetap utuh
                p.paragraph_format.keep_together = True

                if i == 0:
                    p.paragraph_format.keep_with_next = True

            if i == 0:
                set_cell_border(cell, "top", "single", 6)
                set_cell_border(cell, "bottom", "single", 4)

            if i == len(table.rows) - 1:
                set_cell_border(cell, "bottom", "single", 6)

    repeat_header(table.rows[0])

def merge_metrics(table):
    start = 1

    while start < len(table.rows):
        value = table.cell(start, 0).text.strip()
        end = start

        while end + 1 < len(table.rows):
            next_value = table.cell(end + 1, 0).text.strip()

            if next_value != value:
                break

            end += 1

        if end > start:
            merged = table.cell(start, 0).merge(
                table.cell(end, 0)
            )
            merged.text = value

            for p in merged.paragraphs:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                format_paragraph(p)

        start = end + 1

# ==================================================
# 2. FINALISASI ISI DAN LEBAR KOLOM
# ==================================================

aliases = {
    "CloudFormation": "CF",
    "Terraform": "TF",
    "OpenTofu": "OT",
}

metric_aliases = {
    "Plan Time": "Plan",
    "Apply Time": "Apply",
    "Ansible Time": "Ansible",
    "Total Provisioning Time": "Total Prov.",
    "Destroy Time": "Destroy",
}

# Tabel 1: Statistik deskriptif
t = doc.tables[0]

for row in t.rows[1:]:
    c = row.cells

    set_cell_text(
        c[0],
        metric_aliases.get(c[0].text, c[0].text)
    )

    set_cell_text(
        c[1],
        aliases.get(c[1].text, c[1].text)
    )

    # CI dipadatkan tanpa mengubah nilai
    set_cell_text(
        c[8],
        c[8].text.replace(" - ", "–")
    )

set_table_width(
    t,
    [2.0, 0.9, 0.7, 1.5, 1.5,
     1.5, 1.3, 1.3, 4.8]
)

format_table(t)
merge_metrics(t)

# Tabel 2: Normalitas
t = doc.tables[1]

for row in t.rows[1:]:
    c = row.cells

    set_cell_text(
        c[0],
        metric_aliases.get(c[0].text, c[0].text)
    )

set_table_width(
    t,
    [2.6, 3.4, 0.9, 2.0, 3.2, 3.4]
)

format_table(t)
merge_metrics(t)

# Tabel 3: Homogenitas
t = doc.tables[2]

set_table_width(
    t,
    [4.0, 2.0, 2.7, 3.0, 3.8]
)

format_table(t)

# Tabel 4: Uji komparatif
t = doc.tables[3]

for row in t.rows[1:]:
    c = row.cells

    set_cell_text(
        c[0],
        metric_aliases.get(c[0].text, c[0].text)
    )

    if c[1].text == "Mann-Whitney U":
        set_cell_text(c[1], "Mann–Whitney U")

set_table_width(
    t,
    [2.0, 2.9, 1.6, 2.3, 2.3, 1.6, 2.8]
)

format_table(t)

for row in t.rows[1:]:
    if row.cells[0].text == "Apply":
        for cell in row.cells:
            for p in cell.paragraphs:
                format_paragraph(p, 8, True)

# Tabel 5: Post hoc
t = doc.tables[4]

for row in t.rows[1:]:
    c = row.cells

    for i in (0, 1):
        set_cell_text(
            c[i],
            aliases.get(c[i].text, c[i].text)
        )

    category = {
        "Large": "Besar",
        "Negligible": "Sangat kecil",
    }

    set_cell_text(
        c[5],
        category.get(c[5].text, c[5].text)
    )

set_table_width(
    t,
    [1.3, 1.3, 2.6, 2.6, 2.3, 2.6, 2.8]
)

format_table(t)

# Tabel 6: Kondisi jaringan
t = doc.tables[5]

set_table_width(
    t,
    [3.3, 1.3, 1.7, 2.2, 2.3, 2.3, 2.4]
)

format_table(t)

# Tabel 7: Versi software
t = doc.tables[6]

software_names = {
    "php_version": "PHP",
    "nginx_version": "Nginx",
    "mariadb_version": "MariaDB",
    "wordpress_version": "WordPress",
}

for row in t.rows[1:]:
    c = row.cells

    set_cell_text(
        c[0],
        software_names.get(c[0].text, c[0].text)
    )

set_table_width(t, [5.0, 5.5, 5.0])
format_table(t)

# ==================================================
# 3. JUDUL DAN CATATAN TABEL
# ==================================================

for p in doc.paragraphs:
    text = p.text.strip()

    if text.startswith("Tabel "):
        format_paragraph(p, 8)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.keep_with_next = True

    elif text.startswith("Satuan waktu:"):
        p.text = (
            "Satuan waktu: detik. CF = CloudFormation; "
            "TF = Terraform; OT = OpenTofu. "
            "Total Prov. = Total Provisioning Time. "
            "CI = interval kepercayaan 95% untuk rata-rata. "
            "Plan Time CloudFormation tidak tersedia."
        )
        format_paragraph(p)

    elif text.startswith("Keputusan utama"):
        p.text = (
            "Keputusan berdasarkan p-Holm pada taraf 0,05. "
            "Total Prov. = Total Provisioning Time. "
            "Ukuran efek: rank-biserial untuk Plan Time "
            "dan eta-squared H untuk Kruskal-Wallis."
        )
        format_paragraph(p)

    elif text.startswith("Post hoc Dunn"):
        p.text = (
            "Post hoc Dunn dengan koreksi Holm. "
            "CF = CloudFormation; TF = Terraform; "
            "OT = OpenTofu. Cliff's Delta positif "
            "menunjukkan kecenderungan waktu pipeline A "
            "lebih tinggi daripada pipeline B. "
            "Apply Time signifikan pada uji omnibus "
            "setelah koreksi Holm."
        )
        format_paragraph(p)

    elif text.startswith("Versi berdasarkan"):
        p.text = (
            "Versi berdasarkan pencatatan otomatis "
            "environment checks. Nilai MariaDB 15.1 "
            "merupakan nilai yang tertangkap oleh parser "
            "dan belum dapat dipastikan sebagai versi "
            "server database."
        )
        format_paragraph(p)

    elif text:
        format_paragraph(p, 8)

    if text and not text.startswith("Tabel "):
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_after = Pt(6)

# ==================================================
# 4. SIMPAN DAN VALIDASI
# ==================================================

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

if OUTPUT.exists():
    raise SystemExit(
        "STOP: File final sudah tersedia. "
        "Tidak dilakukan penimpaan."
    )

doc.save(OUTPUT)

check = Document(OUTPUT)

expected_rows = [14, 14, 5, 5, 3, 3, 4]

assert len(check.tables) == 7

for i, table in enumerate(check.tables):
    assert len(table.rows) - 1 == expected_rows[i]

assert checksum(SOURCE) == source_hash
assert checksum(DATASET) == dataset_hash

print("=== FINALISASI TABEL PUBLIKASI JITU ===")

for i, table in enumerate(check.tables, 1):
    print(
        f"OK: Tabel {i} | "
        f"{len(table.rows)-1} baris data"
    )

print("\n=== OUTPUT ===")
print("Jumlah tabel: 7")
print("Lebar tabel: 15.5 cm")
print("Font tabel: Times New Roman 8 pt")
print("Garis vertikal: Tidak ada")
print("Pemotongan baris: Dicegah")
print("Dokumen sebelumnya: Identik")
print("Dataset metrics.csv: Identik")
print("File:", OUTPUT.relative_to(ROOT))
print("\nFINALISASI TABEL SELESAI")
