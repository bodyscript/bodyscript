"""End-to-end check against the running Compose stack.

    uv run python scripts/e2e_scan.py [sheet] [--admin] [--fix field=value ...]

Signs in as the local demo user (development realm only), uploads a sheet through the gateway,
confirms the values if asked, and waits for nutrition and the plan.
"""

import json
import sys
import time
from pathlib import Path

import httpx

GATEWAY = "http://localhost:8000"
TOKEN_URL = "http://localhost:8080/realms/bodyscript/protocol/openid-connect/token"
SAMPLE = Path(__file__).resolve().parents[1] / "packages/core/evaluation/fixtures/pdf/InBody270_sample_1.pdf"
ANSWERS = {
    "activity": "moderate",
    "goal": "lose_fat",
    "experience": "beginner",
    "equipment": "gym",
    "days_per_week": 3,
    "injuries": "none",
    "diet": "halal",
    "allergies": ["nuts"],
}
# test accounts from infra/compose/keycloak/bodyscript-realm.json (local development only)
ACCOUNTS = {
    "demo": ("demo@bodyscript.local", "demo-password-local"),
    "admin": ("admin@bodyscript.local", "admin-password-local"),
}


def token(who: str) -> str:
    username, password = ACCOUNTS[who]
    response = httpx.post(
        TOKEN_URL,
        data={
            "grant_type": "password",
            "client_id": "bodyscript-mobile",
            "username": username,
            "password": password,
            "scope": "openid",
        },
    )
    response.raise_for_status()
    return response.json()["access_token"]


def main() -> int:
    sheet = Path(next((a for a in sys.argv[1:] if not a.startswith("-") and "=" not in a), SAMPLE))
    client = httpx.Client(base_url=GATEWAY, headers={"Authorization": f"Bearer {token('demo')}"}, timeout=30)

    profile = client.put("/v1/profile/me", json={"answers": ANSWERS, "accept_health_disclaimer": True})
    print("profile:", profile.status_code, "onboarded =", profile.json().get("onboarded"))

    with sheet.open("rb") as f:
        upload = client.post("/v1/scans", files={"file": (sheet.name, f)}, data={"answers": json.dumps(ANSWERS)})
    upload.raise_for_status()
    scan_id = upload.json()["id"]
    print("uploaded:", scan_id)

    started, last = time.time(), None
    while time.time() - started < 600:
        scan = client.get(f"/v1/scans/{scan_id}").json()
        if scan["status"] != last:
            print(f"  {time.time() - started:5.1f}s  {scan['status']}")
            last = scan["status"]
        if scan["status"] == "needs_confirmation":
            print("  values:", {k: v for k, v in scan["values"].items() if k not in ("segmental_lean",)})
            print("  flags:", scan["flags"])
            # like a user correcting the flagged boxes: --fix smm_kg=29.9
            fixes = {k: float(v) for k, v in (a.split("=", 1) for a in sys.argv if "=" in a and not a.startswith("-"))}
            if fixes:
                print("  user corrects:", fixes)
            confirm = client.post(f"/v1/scans/{scan_id}/confirm", json={"values": {**scan["values"], **fixes}})
            if confirm.status_code == 422:
                print("  confirmation refused:", confirm.json()["detail"])
                return 1
            confirm.raise_for_status()
        if scan["status"] in ("completed", "failed", "expired"):
            break
        time.sleep(1)

    print("nutrition:", scan.get("nutrition"))
    if scan.get("plan"):
        plan = scan["plan"]
        print(
            f"plan: {len(plan['days'])} days, {len(plan['meals'])} meals, model {plan['model']}, "
            f"{plan['attempts']} attempt(s)"
        )
    print("plan_error:", scan.get("plan_error"), "| error:", scan.get("error"))

    time.sleep(2)  # events reach progress and notifications a moment later
    progress = client.get("/v1/progress/me").json()
    print(
        f"progress: {len(progress['measurements'])} scan(s), insights {progress['insights']}, "
        f"next adjustment {progress['next_adjustment']}"
    )
    inbox = client.get("/v1/notifications").json()
    print(f"inbox: {inbox['unread']} unread, latest: {[n['title'] for n in inbox['items'][:3]]}")
    catalog = client.get("/v1/catalog/exercises", params={"limit": 1}).json()
    print(f"catalog: {catalog['total']} exercises available")

    if "--admin" in sys.argv:
        admin = httpx.Client(base_url=GATEWAY, headers={"Authorization": f"Bearer {token('admin')}"})
        print("admin scan stats:", admin.get("/v1/admin/scans/stats").json())
        print("admin profile stats:", admin.get("/v1/admin/profiles/stats").json())
        print("admin catalog stats:", admin.get("/v1/admin/catalog/stats").json())
        print("admin progress stats:", admin.get("/v1/admin/progress/stats").json())
        print("admin notification stats:", admin.get("/v1/admin/notifications/stats").json())
        print("demo user on admin route:", client.get("/v1/admin/scans/stats").status_code)
    return 0 if scan["status"] == "completed" else 1


if __name__ == "__main__":
    sys.exit(main())
