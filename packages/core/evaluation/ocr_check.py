"""Score photo reading against the known values, anywhere (Mac, Docker, CI). Writes no files.

    python ocr_check.py [photo folder] [--min N]   # folder default: fixtures/photos next to this file

With --min, exits with an error when fewer than N values are right (used by CI on the Docker image).
"""

import sys
import time
from pathlib import Path

import pytesseract

from bodyscript_core.extraction import InBodyReadError, read_inbody

# all photos are of the printed sample 1 sheet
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


def main() -> None:
    args = sys.argv[1:]
    minimum = int(args.pop(args.index("--min") + 1)) if "--min" in args else None
    args = [a for a in args if a != "--min"]
    folder = Path(args[0]) if args else Path(__file__).parent / "fixtures" / "photos"
    photos = sorted(folder.glob("photo_*.*"))
    print(f"Tesseract {pytesseract.get_tesseract_version()}, {len(photos)} photos")
    total = 0
    for path in photos:
        start = time.time()
        try:
            data = read_inbody(path)
        except InBodyReadError as error:
            data, note = dict.fromkeys(TRUTH), str(error)
        else:
            note = ""
        wrong = {k: data[k] for k, v in TRUTH.items() if data[k] != v}
        total += len(TRUTH) - len(wrong)
        print(
            f"  {path.name}: {len(TRUTH) - len(wrong)}/{len(TRUTH)}  {time.time() - start:4.1f}s  {wrong or ''} {note}"
        )
    print(f"TOTAL {total}/{len(TRUTH) * len(photos)}")
    if minimum is not None and total < minimum:
        sys.exit(f"Photo reading got worse: {total} values right, at least {minimum} expected.")


if __name__ == "__main__":
    main()
