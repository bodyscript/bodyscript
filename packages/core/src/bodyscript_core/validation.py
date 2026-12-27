"""Check InBody values and questionnaire answers."""

import math

RANGES = {
    "height_cm": (120, 220),
    "weight_kg": (30, 250),
    "bfm_kg": (2, 150),
    "smm_kg": (10, 70),
    "pbf_percent": (3, 65),
    "ffm_kg": (20, 120),
    "bmr_kcal": (800, 3000),
    "age": (10, 100),
}


def validate(data):
    flags = []

    # Check 0: missing or out-of-range values
    for name, value in data.items():
        if value is None:
            flags.append(name)
        elif name in RANGES:
            low, high = RANGES[name]
            if value < low or value > high:
                flags.append(name)

    # Only do the math checks if the values exist
    def have(*names):
        return all(data[n] is not None for n in names)

    # Check 1: body fat %
    if have("bfm_kg", "weight_kg", "pbf_percent"):
        pbf = data["bfm_kg"] / data["weight_kg"] * 100
        if abs(pbf - data["pbf_percent"]) > 1:
            flags.append("pbf_percent")

    # Check 2: fat free mass
    if have("weight_kg", "bfm_kg", "ffm_kg"):
        ffm = data["weight_kg"] - data["bfm_kg"]
        if abs(ffm - data["ffm_kg"]) > 0.5:
            flags.append("ffm_kg")

    # Check 3: BMR
    if have("ffm_kg", "bmr_kcal"):
        bmr = 370 + 21.6 * data["ffm_kg"]
        if abs(bmr - data["bmr_kcal"]) > 30:
            flags.append("bmr_kcal")

    # a field can fail more than one check; report it once, in the order found
    return list(dict.fromkeys(flags))


# ---------------------------------------------------------------------------
# Input checks for the backend: questionnaire answers and InBody values
# ---------------------------------------------------------------------------

INBODY_FIELDS = {
    "height_cm": int,
    "weight_kg": float,
    "bfm_kg": float,
    "smm_kg": float,
    "pbf_percent": float,
    "ffm_kg": float,
    "bmr_kcal": int,
    "age": int,
    "gender": str,
}

ANSWER_CHOICES = {
    "activity": ["sedentary", "light", "moderate", "active", "very_active"],
    "goal": ["lose_fat", "maintain", "gain_muscle"],
    "experience": ["beginner", "intermediate"],
    "equipment": ["gym", "home"],
    "diet": ["none", "vegetarian", "vegan", "halal", "pescatarian"],
}
ALLERGY_CHOICES = ["nuts", "dairy", "eggs", "gluten", "fish", "shellfish", "soy"]


MAX_INJURIES_LENGTH = 200


def clean_answers(answers):
    """Tidy the questionnaire answers. Returns (clean_answers, errors).

    Small differences are fixed (" Moderate " -> "moderate", "3" -> 3, "nuts, dairy" -> ["nuts", "dairy"]).
    Optional fields get defaults: injuries "none", diet "none", allergies [].
    """
    answers = dict(answers or {})
    clean, errors = {}, []

    def text(value):
        return str(value).strip().lower().replace(" ", "_").replace("-", "_")

    for field, choices in ANSWER_CHOICES.items():
        value = answers.get(field)
        if value in (None, ""):
            if field == "diet":
                clean[field] = "none"
                continue
            errors.append(f"'{field}' is missing. Choose one of: {', '.join(choices)}.")
            continue
        value = text(value)
        if value not in choices:
            errors.append(f"'{field}' must be one of: {', '.join(choices)}.")
        clean[field] = value

    try:
        days = int(answers.get("days_per_week"))  # pyright: ignore[reportArgumentType]
        if not 2 <= days <= 6:
            raise ValueError
        clean["days_per_week"] = days
    except (TypeError, ValueError):
        errors.append("'days_per_week' must be a whole number from 2 to 6.")

    injuries = " ".join(str(answers.get("injuries") or "none").split())
    if len(injuries) > MAX_INJURIES_LENGTH:
        # this text goes into the plan prompt, so keep it short
        errors.append(f"'injuries' must be at most {MAX_INJURIES_LENGTH} characters.")
    clean["injuries"] = injuries or "none"

    allergies = answers.get("allergies") or []
    if isinstance(allergies, str):
        allergies = allergies.split(",")
    clean["allergies"] = []
    for allergy in allergies:
        allergy = str(allergy).strip().lower()
        if not allergy or allergy == "none":
            continue
        if allergy not in ALLERGY_CHOICES:
            errors.append(f"Unknown allergy '{allergy}'. Choose from: {', '.join(ALLERGY_CHOICES)}.")
        elif allergy not in clean["allergies"]:
            clean["allergies"].append(allergy)

    return clean, errors


def clean_inbody(data):
    """Make InBody values safe to use: every field present, numbers as numbers.

    The backend may send values from a form as text ("46.5") or leave some out.
    Missing or unreadable values become None, so they show up in the flags.
    """
    data = dict(data or {})
    clean = {}
    for field, kind in INBODY_FIELDS.items():
        value = data.get(field)
        if value in (None, ""):
            clean[field] = None
        elif kind is str:
            value = str(value).strip().capitalize()
            clean[field] = value if value in ("Male", "Female") else None
        else:
            try:
                number = float(str(value).replace(",", "."))
                if not math.isfinite(number):  # "nan" and "inf" are numbers to Python, and pass every range check
                    raise ValueError
                clean[field] = round(number) if kind is int else number
            except ValueError:
                clean[field] = None

    segmental = data.get("segmental_lean")
    clean["segmental_lean"] = segmental if isinstance(segmental, dict) else {}
    weak = data.get("weak_parts")
    clean["weak_parts"] = [p for p in weak if p in ("arms", "trunk", "legs")] if isinstance(weak, list) else []
    return clean


# What a person types when they enter a result by hand. The rest follows from these.
MANUAL_FIELDS = ("height_cm", "weight_kg", "pbf_percent", "smm_kg", "age", "gender")


def complete_manual(data):
    """Work out the values a person doesn't type, with the formulas the sheet uses. Returns (values, flags).

    The flags only name fields the person typed, so the app can point at them.
    """
    values = clean_inbody({field: (data or {}).get(field) for field in MANUAL_FIELDS})
    weight, pbf = values["weight_kg"], values["pbf_percent"]
    if weight is not None and pbf is not None:
        values["bfm_kg"] = round(weight * pbf / 100, 1)
        values["ffm_kg"] = round(weight - values["bfm_kg"], 1)
        values["bmr_kcal"] = round(370 + 21.6 * values["ffm_kg"])

    problems = validate(values)
    flags = [field for field in problems if field in MANUAL_FIELDS]
    if not flags and problems:  # each is fine alone, but together they give an impossible body
        flags = ["weight_kg", "pbf_percent"]
    if not flags and values["smm_kg"] >= values["ffm_kg"]:  # muscle is only a part of the fat-free mass
        flags = ["smm_kg"]
    return values, flags
