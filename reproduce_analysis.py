#!/usr/bin/env python3
"""Reproduce the statistical analysis of 159 experimental runs."""

from pathlib import Path
import subprocess
import sys
import os

ROOT = Path(__file__).resolve().parent

FOLDERS = [
    "results/analysis",
    "results/analysis/figures",
    "results/analysis/tables",
    "analysis/assumption_tests",
    "analysis/inferential_tests",
    "analysis/final_summary",
]

SCRIPTS = [
    "01_descriptive_bca.py",
    "02_assumption_tests.py",
    "03_inferential_tests.py",
    "04_final_summary.py",
    "12_combined_figures_bca.py",
]

# Protect existing final figures from accidental overwrite.
final_figures = ROOT / "analysis/publication/final/figures_3x2"

if final_figures.exists():
    raise FileExistsError(
        "Final figures already exist. "
        "Use a fresh repository copy for reproduction."
    )

for folder in FOLDERS:
    (ROOT / folder).mkdir(
        parents=True,
        exist_ok=True
    )

env = os.environ.copy()
env["MPLBACKEND"] = "Agg"

for script in SCRIPTS:
    print("Running:", script, flush=True)

    subprocess.run(
        [
            sys.executable,
            str(ROOT / "analysis" / script)
        ],
        cwd=ROOT,
        env=env,
        check=True
    )

print("Statistical analysis completed successfully.")
