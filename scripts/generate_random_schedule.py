import csv
import random
from collections import Counter
from pathlib import Path

SEED = 20261112
OUTPUT = Path("results/randomized_schedule.csv")

pipelines = (
    ["terraform-ansible"] * 53
    + ["opentofu-ansible"] * 53
    + ["cloudformation-ansible"] * 53
)

rng = random.Random(SEED)
rng.shuffle(pipelines)

counts = Counter()
rows = []

for run_id, pipeline in enumerate(pipelines, start=1):
    counts[pipeline] += 1
    rows.append([
        f"{run_id:03d}",
        pipeline,
        counts[pipeline]
    ])

assert len(rows) == 159
assert len({row[0] for row in rows}) == 159
assert all(counts[p] == 53 for p in counts)

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

if OUTPUT.exists():
    raise SystemExit(
        f"Jadwal sudah ada: {OUTPUT}. "
        "Tidak ditimpa agar urutan eksperimen tetap."
    )

with OUTPUT.open("w", newline="", encoding="utf-8") as file:
    writer = csv.writer(file)
    writer.writerow(["run_id", "pipeline", "pipeline_run"])
    writer.writerows(rows)

print(f"Jadwal dibuat: {OUTPUT}")
print(f"Random seed: {SEED}")
print(f"Total run: {len(rows)}")

for pipeline, count in sorted(counts.items()):
    print(f"{pipeline}: {count} run")

print("\n10 urutan pertama:")
for row in rows[:10]:
    print(",".join(map(str, row)))
