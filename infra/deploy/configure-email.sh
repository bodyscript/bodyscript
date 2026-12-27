#!/usr/bin/env bash
# Applies the SMTP_* settings from /opt/bodyscript/.env to Keycloak, so "Forgot password?" emails can be sent.
# Keycloak reads the realm file only on its first start, so run this after filling in or changing SMTP_*:
#   infra/deploy/configure-email.sh
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"

"$here/compose.sh" exec -T keycloak bash <<'SCRIPT'
set -euo pipefail
if [ -z "$SMTP_HOST" ]; then echo "SMTP_HOST is empty in .env; nothing to apply." >&2; exit 1; fi
kc=/opt/keycloak/bin/kcadm.sh
$kc config credentials --server http://localhost:8080 --realm master \
  --user "$KC_BOOTSTRAP_ADMIN_USERNAME" --password "$KC_BOOTSTRAP_ADMIN_PASSWORD" >/dev/null
$kc update realms/bodyscript -s "smtpServer.host=$SMTP_HOST" -s "smtpServer.port=$SMTP_PORT" \
  -s "smtpServer.from=$SMTP_FROM" -s 'smtpServer.fromDisplayName=BodyScript' -s 'smtpServer.starttls=true' \
  -s 'smtpServer.auth=true' -s "smtpServer.user=$SMTP_USER" -s "smtpServer.password=$SMTP_PASSWORD"
echo "Keycloak sends email through $SMTP_HOST:$SMTP_PORT as $SMTP_FROM."
SCRIPT
