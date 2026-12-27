#!/usr/bin/env bash
# Makes a portal admin: creates the account if needed and gives it the admin role. Run on the server:
#   infra/deploy/create-admin.sh you@example.com
# A new account gets a one-time password, printed here once; Keycloak asks for a new one at first sign-in.
set -euo pipefail
email="${1:?usage: create-admin.sh <email>}"
here="$(cd "$(dirname "$0")" && pwd)"
temporary="$(openssl rand -base64 18 | tr -d '/+=')"

"$here/compose.sh" exec -T keycloak bash -s "$email" "$temporary" <<'SCRIPT'
set -euo pipefail
email="$1"; temporary="$2"
kc=/opt/keycloak/bin/kcadm.sh
$kc config credentials --server http://localhost:8080 --realm master \
  --user "$KC_BOOTSTRAP_ADMIN_USERNAME" --password "$KC_BOOTSTRAP_ADMIN_PASSWORD" >/dev/null
if [ -z "$($kc get users -r bodyscript -q email="$email" -q exact=true --fields id --format csv --noquotes)" ]; then
  $kc create users -r bodyscript -s username="$email" -s email="$email" -s enabled=true -s emailVerified=true >/dev/null
  $kc set-password -r bodyscript --username "$email" --new-password "$temporary" --temporary
  echo "Created $email with the one-time password: $temporary"
fi
$kc add-roles -r bodyscript --uusername "$email" --rolename admin
echo "$email can now sign in to the admin portal."
SCRIPT
