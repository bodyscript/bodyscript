"""Write infra/compose/keycloak/bodyscript-realm.prod.json from the development realm file.

Production gets the same realm without the test accounts, with the public addresses and with every secret left as a
${...} placeholder that Keycloak fills from its environment on first start (docker-compose.prod.yml passes them).

    python3 infra/deploy/make-prod-realm.py           # write the file
    python3 infra/deploy/make-prod-realm.py --check   # CI: fail if the file is out of date
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "infra/compose/keycloak/bodyscript-realm.json"
TARGET = ROOT / "infra/compose/keycloak/bodyscript-realm.prod.json"

ADMIN_URL = "https://admin.${BODYSCRIPT_DOMAIN}"


def production_realm(realm: dict) -> dict:
    realm = json.loads(json.dumps(realm))  # deep copy

    # Only the service account the profile service signs in with; people sign up, the first admin is made with
    # infra/deploy/create-admin.sh.
    realm["users"] = [u for u in realm["users"] if u.get("serviceAccountClientId")]
    for user in realm["users"]:
        user.pop("credentials", None)

    for client in realm["clients"]:
        match client["clientId"]:
            case "bodyscript-mobile":
                # The installed app only; no Expo Go or Metro addresses.
                client["redirectUris"] = ["bodyscript://*"]
                client["attributes"]["post.logout.redirect.uris"] = "bodyscript://*"
            case "bodyscript-admin":
                client["redirectUris"] = [f"{ADMIN_URL}/*"]
                client["webOrigins"] = [ADMIN_URL]
                client["attributes"]["post.logout.redirect.uris"] = f"{ADMIN_URL}/*"
                client["secret"] = "${ADMIN_CLIENT_SECRET}"
                client["description"] = "Admin portal. Confidential: the secret stays on the portal's server (D40)."
            case "bodyscript-user-admin":
                client["secret"] = "${USER_ADMIN_CLIENT_SECRET}"
                client["description"] = "Service account the profile service uses for admin user management (D41)."
        for key in [k for k in client.get("attributes", {}) if not client["attributes"][k]]:
            del client["attributes"][key]

    realm["smtpServer"] = {
        "host": "${SMTP_HOST}",
        "port": "${SMTP_PORT}",
        "from": "${SMTP_FROM}",
        "fromDisplayName": "BodyScript",
        "auth": "true",
        "user": "${SMTP_USER}",
        "password": "${SMTP_PASSWORD}",
        "starttls": "true",
    }
    return realm


def render() -> str:
    realm = json.loads(SOURCE.read_text(encoding="utf-8"))
    return json.dumps(production_realm(realm), indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    text = render()
    if "--check" in sys.argv:
        if not TARGET.exists() or TARGET.read_text(encoding="utf-8") != text:
            print(f"{TARGET.relative_to(ROOT)} is out of date: run python3 infra/deploy/make-prod-realm.py")
            return 1
        print(f"{TARGET.relative_to(ROOT)} is up to date")
        return 0
    TARGET.write_text(text, encoding="utf-8")
    print(f"wrote {TARGET.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
