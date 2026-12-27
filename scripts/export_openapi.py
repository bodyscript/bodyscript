"""Write each HTTP service's OpenAPI spec into packages/ts/api-client/openapi/ for the typed TypeScript client.

Run: uv run python scripts/export_openapi.py        (CI runs it with --check to catch a stale client)
"""

import importlib
import json
import sys
from pathlib import Path

SERVICES = ["scan", "profile", "catalog", "progress", "notification"]
OUT = Path(__file__).resolve().parents[1] / "packages/ts/api-client/openapi"


def spec(service: str) -> str:
    app = importlib.import_module(f"{service}_service.main").build_app()
    document = app.openapi()
    document["paths"] = {p: v for p, v in document["paths"].items() if not p.startswith("/health")}
    return json.dumps(document, indent=2, sort_keys=True) + "\n"


def main() -> int:
    check = "--check" in sys.argv
    stale = []
    OUT.mkdir(parents=True, exist_ok=True)
    for service in SERVICES:
        path, text = OUT / f"{service}.json", spec(service)
        if check:
            if not path.exists() or path.read_text() != text:
                stale.append(path.name)
        else:
            path.write_text(text)
            print(f"wrote {path.relative_to(OUT.parents[3])}")
    if stale:
        print("OpenAPI specs are out of date, run scripts/export_openapi.py:", ", ".join(stale))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
