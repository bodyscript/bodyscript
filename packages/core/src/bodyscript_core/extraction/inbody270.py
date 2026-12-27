# pyright: reportArgumentType=false, reportCallIssue=false
# (OpenCV and regex results are loosely typed; the behaviour is covered by tests)
"""Read InBody 270 result sheets (PDF or photo) into body-composition values.

Written by Faraz Faiyazazar; packaged for the BodyScript services.
"""

import itertools
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
import pdfplumber
import pytesseract

from .preprocess import load_image, make_versions

PDF_TYPES = {".pdf"}
IMAGE_TYPES = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp", ".bmp", ".tif", ".tiff"}


class InBodyReadError(Exception):
    """The file could not be read as an InBody sheet. The message is safe to show to the user."""


# Fields that are connected by body-composition math (English + Turkish labels)
BODY_PATTERNS = {
    "weight_kg": [r"Weight \(kg\) (\d{1,3}\.\d)", r"Agirlik \(kg\) (\d{1,3}\.\d)"],
    "bfm_kg": [r"Body Fat Mass \(kg\) (\d{1,3}\.\d)", r"Vucut Yag Agirligi \(kg\) (\d{1,3}\.\d)"],
    "ffm_kg": [r"Fat Free Mass (\d{1,3}\.\d)", r"Yagsiz Agirlik (\d{1,3}\.\d)"],
    "pbf_percent": [r"Percent Body Fat[^\d\n]*(\d{1,2}\.\d)", r"Vucut Yag Orani[^\d\n]*(\d{1,2}\.\d)"],
    "bmr_kcal": [r"Basal Metabolic Rate (\d{3,4})", r"Bazal Metabolik Hiz[^\d\n]{0,3}(\d{3,4})"],
}

# A number followed by its normal range, e.g. "46.5( 48.0~65.0 )". Used as a backup when a label
# could not be read: the body math then decides which number is the weight and which is the fat.
TABLE_VALUE = r"(\d{1,3}\.\d)\s?\(\s?\d"

# Other fields: we take the most common answer
OTHER_PATTERNS = {
    "height_cm": ([r"(\d{3}) ?cm"], int),
    "smm_kg": ([r"Skeletal Musc[il]e Mass ?(\d{1,3}\.\d)", r"Iskelet Kasi Agirligi[^\d\n]{0,3}(\d{1,3}\.\d)"], float),
    "age": ([r"cm (\d{2})\b", r"(\d{2}) (?:Male|Female|Bayan|Erkek)\b"], int),
    "gender": ([r"\b(Male|Female|Bayan|Erkek)\b"], str),
}
GENDER_WORDS = {"Bayan": "Female", "Erkek": "Male"}

# Turkish letters -> plain letters, so one set of patterns works for OCR and PDF text
TURKISH = str.maketrans("ğĞıİşŞçÇöÖüÜ", "gGiIsScCoOuU")


def normalize(text):
    """Turkish letters to plain letters, and decimal commas to dots (46,5 -> 46.5)."""
    text = text.translate(TURKISH)
    return re.sub(r"(\d),(\d)", r"\1.\2", text)


@dataclass
class PreparedSheet:
    """A sheet ready for reading: the exact PDF text, or cleaned images for OCR."""

    source: str  # "pdf" (has a text layer), "scanned_pdf" or "photo"
    text: str | None = None
    images: list[np.ndarray] = field(default_factory=list)

    @property
    def from_photo(self) -> bool:
        return self.source != "pdf"


def _versions(image):
    try:
        return make_versions(image)
    except pytesseract.TesseractError:
        raise InBodyReadError("This photo could not be read. Please upload a clear photo of the sheet.") from None


def prepare_sheet(path) -> PreparedSheet:
    """Stage 1 (preprocessing): check the file and make it ready for reading."""
    path = Path(path)
    if not path.is_file():
        raise InBodyReadError("The file was not found.")
    kind = path.suffix.lower()

    if kind in PDF_TYPES:
        try:
            with pdfplumber.open(path) as pdf:
                page = pdf.pages[0]
                text = page.extract_text() or ""
                if len(text.strip()) >= 50:
                    return PreparedSheet(source="pdf", text=text)
                # scanned PDF (only a picture inside): turn the page into an image and use OCR
                picture = page.to_image(resolution=300).original.convert("RGB")
        except Exception:
            raise InBodyReadError("This PDF could not be opened. Please upload the InBody PDF again.") from None
        return PreparedSheet(source="scanned_pdf", images=_versions(cv2.cvtColor(np.array(picture), cv2.COLOR_RGB2BGR)))

    if kind in IMAGE_TYPES:
        image = load_image(path)
        if image is None:
            raise InBodyReadError("This photo could not be opened. Please upload a JPG or PNG photo.")
        return PreparedSheet(source="photo", images=_versions(image))

    raise InBodyReadError("Please upload a PDF or a photo (JPG, PNG or HEIC) of your InBody sheet.")


def sheet_texts(prepared: PreparedSheet) -> list[str]:
    """Stage 2a (extraction): the PDF text, or one OCR text per cleaned image."""
    if prepared.text is not None:
        return [normalize(prepared.text)]
    try:
        return [normalize(pytesseract.image_to_string(v, lang="eng+tur", config="--psm 4")) for v in prepared.images]
    except pytesseract.TesseractError:
        raise InBodyReadError("This photo could not be read. Please upload a clear photo of the sheet.") from None


def to_number(text, kind=float):
    try:
        return kind(text)
    except ValueError:
        return None


def most_common(texts, patterns, kind):
    """Read a field from every text and return the most common value."""
    values = []
    for text in texts:
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                value = match.group(1) if kind is str else to_number(match.group(1), kind)
                if value is not None:
                    values.append(value)
                break
    return Counter(values).most_common(1)[0][0] if values else None


def count_rules_ok(w, b, f, pbf, bmr):
    """How many body-composition rules do these 5 values agree with?"""
    ok = 0
    if None not in (w, b, f) and abs(w - (b + f)) <= 0.3:  # weight = fat + fat-free mass
        ok += 1
    if None not in (w, b, pbf) and w > 0 and abs(pbf - b / w * 100) <= 0.6:  # PBF = fat / weight
        ok += 1
    if None not in (f, bmr) and abs(bmr - (370 + 21.6 * f)) <= 3:  # InBody BMR formula
        ok += 1
    return ok


def pick_consistent(texts):
    """Collect every candidate number, then pick the combination that best fits the body math."""
    candidates = {name: Counter() for name in BODY_PATTERNS}
    for text in texts:
        for name, patterns in BODY_PATTERNS.items():
            for pattern in patterns:
                for found in re.findall(pattern, text):
                    value = to_number(found)
                    if value is not None:
                        candidates[name][value] += 1
        # backup: unlabeled table numbers can be the weight or the fat mass (0 votes)
        for found in re.findall(TABLE_VALUE, text):
            value = to_number(found)
            for name in ("weight_kg", "bfm_kg"):
                if value is not None and value not in candidates[name]:
                    candidates[name][value] = 0

    options = [list(candidates[name]) or [None] for name in BODY_PATTERNS]
    best_key, best = None, {}
    for combo in itertools.product(*options):
        votes = sum(candidates[name][v] for name, v in zip(BODY_PATTERNS, combo, strict=True) if v is not None)
        key = (count_rules_ok(*combo), votes)
        if best_key is None or key > best_key:
            best_key, best = key, dict(zip(BODY_PATTERNS, combo, strict=True))

    # An unlabeled number that no rule confirms is only a guess (it can be the body water): leave it empty,
    # so the user is asked for it instead of being shown a wrong value.
    w, b, f, pbf = (best[name] for name in ("weight_kg", "bfm_kg", "ffm_kg", "pbf_percent"))
    if count_rules_ok(w, b, f, pbf, None) == 0:
        for name in ("weight_kg", "bfm_kg"):
            if best[name] is not None and candidates[name][best[name]] == 0:
                best[name] = None
    return best


def repair(r):
    """Fix values that still break the body math, using the values we trust more."""
    if r["bmr_kcal"] is not None and (r["ffm_kg"] is None or abs(r["bmr_kcal"] - (370 + 21.6 * r["ffm_kg"])) > 3):
        r["ffm_kg"] = round((r["bmr_kcal"] - 370) / 21.6, 1)
    if (
        r["bfm_kg"] is not None
        and r["ffm_kg"] is not None
        and (r["weight_kg"] is None or abs(r["weight_kg"] - (r["bfm_kg"] + r["ffm_kg"])) > 0.3)
    ):
        r["weight_kg"] = round(r["bfm_kg"] + r["ffm_kg"], 1)
    if (
        r["weight_kg"]
        and r["bfm_kg"] is not None
        and (r["pbf_percent"] is None or abs(r["pbf_percent"] - r["bfm_kg"] / r["weight_kg"] * 100) > 0.6)
    ):
        r["pbf_percent"] = round(r["bfm_kg"] / r["weight_kg"] * 100, 1)
    return r


def read_segmental(text):
    """Read muscle % of normal for each body part (Segmental Lean Analysis)."""
    starts = [i for i in (text.find("Segmental Lean"), text.find("Bolgesel Kas")) if i != -1]
    if not starts:
        return {}
    start = min(starts)
    ends = [
        text.find(m, start) for m in ("Body Composition History", "Impedance", "InBody Score", "Vucut Yapisi", "Direnc")
    ]
    end = min([e for e in ends if e != -1] or [len(text)])

    rows = []
    for line in text[start:end].splitlines():
        values = [float(v) for v in re.findall(r"(\d{2,3}\.\d)\s?%", line)]
        if values:
            rows.append(values)

    # Rows on the sheet: arms (left, right), trunk, legs (left, right). Lean values come first.
    arms = next((r for r in rows if len(r) >= 2), None)
    if arms is None:
        return {}
    rest = rows[rows.index(arms) + 1 :]
    trunk = rest[0] if rest else None
    legs = next((r for r in rest[1:] if len(r) >= 2), None)

    seg = {
        "left_arm": arms[0],
        "right_arm": arms[1],
        "trunk": trunk[0] if trunk else None,
        "left_leg": legs[0] if legs else None,
        "right_leg": legs[1] if legs else None,
    }
    return {k: v for k, v in seg.items() if v is not None and 40 <= v <= 200}


def combine_segmental(readings, from_photo):
    """Combine readings; for photos keep only left/right pairs that agree (safer than guessing)."""
    parts = ["left_arm", "right_arm", "trunk", "left_leg", "right_leg"]
    result = {}
    for part in parts:
        values = [r[part] for r in readings if part in r]
        if values:
            result[part] = Counter(values).most_common(1)[0][0]

    if from_photo:
        result.pop("trunk", None)  # the trunk value is not reliable from photos
        for left, right in (("left_arm", "right_arm"), ("left_leg", "right_leg")):
            if not (left in result and right in result and abs(result[left] - result[right]) <= 12):
                result.pop(left, None)
                result.pop(right, None)
    return result


def find_weak_parts(seg):
    """InBody shows 90-110% as normal. Below 90% = weak body part."""
    weak = []
    if any(seg.get(p, 100) < 90 for p in ("left_arm", "right_arm")):
        weak.append("arms")
    if seg.get("trunk", 100) < 90:
        weak.append("trunk")
    if any(seg.get(p, 100) < 90 for p in ("left_leg", "right_leg")):
        weak.append("legs")
    return weak


def values_from_texts(texts: list[str], from_photo: bool) -> dict:
    """Stage 2b (extraction): pick the values that agree with each other and with body physics."""
    results = {name: most_common(texts, patterns, kind) for name, (patterns, kind) in OTHER_PATTERNS.items()}
    results["gender"] = GENDER_WORDS.get(results["gender"], results["gender"])
    results.update(pick_consistent(texts))
    if results["bmr_kcal"] is not None:
        results["bmr_kcal"] = int(results["bmr_kcal"])
    results = repair(results)

    order = ["height_cm", "weight_kg", "bfm_kg", "smm_kg", "pbf_percent", "ffm_kg", "bmr_kcal", "age", "gender"]
    final = {name: results[name] for name in order}

    # Nothing useful found: probably not an InBody 270 sheet, or a very bad photo
    body_values = ["weight_kg", "bfm_kg", "smm_kg", "pbf_percent", "ffm_kg", "bmr_kcal"]
    if sum(final[name] is not None for name in body_values) < 2:
        raise InBodyReadError(
            "We could not read this sheet. Please upload a clear photo or PDF of an InBody 270 result sheet."
        )

    segmental = combine_segmental([read_segmental(t) for t in texts], from_photo=from_photo)
    final["segmental_lean"] = segmental
    final["weak_parts"] = find_weak_parts(segmental)
    return final


def read_inbody(path):
    """Read an InBody 270 sheet (PDF or photo). Raises InBodyReadError with a user-friendly message."""
    prepared = prepare_sheet(path)
    return values_from_texts(sheet_texts(prepared), from_photo=prepared.from_photo)
