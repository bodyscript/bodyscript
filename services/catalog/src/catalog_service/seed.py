import json
from importlib import resources


def bundled_exercises() -> list[dict]:
    """The 504 exercises we selected from the public-domain Free Exercise DB."""
    text = resources.files("bodyscript_core.data").joinpath("exercises.json").read_text()
    return [{**ex, "mechanic": ex.get("mechanic"), "enabled": True} for ex in json.loads(text)]
