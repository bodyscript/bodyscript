import csv
import glob
import time
from pathlib import Path

from bodyscript_core.extraction import InBodyReadError, read_inbody

FOLDER = Path(__file__).parent

# The correct values for sample 1 (all photos are of the printed sample 1 sheet)
TRUTH = {
    "height_cm": 174,
    "weight_kg": 89.7,
    "bfm_kg": 31.6,
    "smm_kg": 29.9,
    "pbf_percent": 35.2,
    "ffm_kg": 58.1,
    "bmr_kcal": 1624,
    "age": 58,
    "gender": "Male",
}

photos = sorted(glob.glob(str(FOLDER / "fixtures" / "photos" / "photo_*.*")))
rows = []
field_correct = {name: 0 for name in TRUTH}

for path in photos:
    start = time.time()
    try:
        data = read_inbody(path)
    except InBodyReadError:
        data = {name: None for name in TRUTH}  # could not read the photo at all
    seconds = round(time.time() - start, 1)

    row = {"photo": Path(path).name, "seconds": seconds}
    correct = 0
    for name, true_value in TRUTH.items():
        if data[name] == true_value:
            row[name] = "OK"
            correct += 1
            field_correct[name] += 1
        elif data[name] is None:
            row[name] = "missing"
        else:
            row[name] = f"WRONG ({data[name]})"
    row["score"] = f"{correct}/{len(TRUTH)}"
    rows.append(row)
    print(f"{Path(path).name}: {row['score']}  ({seconds}s)")

with open(FOLDER / "results" / "ocr.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

print("\n📊 ACCURACY PER FIELD")
for name, count in field_correct.items():
    print(f"{name:12} {count}/{len(photos)}")

total = sum(field_correct.values())
possible = len(photos) * len(TRUTH)
print(f"\nOverall: {total}/{possible} fields correct ({round(total / possible * 100)}%)")
print("Saved results/ocr.csv")
