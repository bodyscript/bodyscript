#!/usr/bin/env bash
# Writes the server's settings with fresh random secrets. Run once, on the server, so no secret leaves it:
#   infra/deploy/make-env.sh bodyscript.fit you@example.com
# Then put the Gemini key into /opt/bodyscript/services.env.
set -euo pipefail
domain="${1:?usage: make-env.sh <domain> <email for certificate notices>}"
email="${2:?usage: make-env.sh <domain> <email for certificate notices>}"
root="${BODYSCRIPT_ROOT:-/opt/bodyscript}"
for file in "$root/.env" "$root/services.env"; do
  if [ -e "$file" ]; then echo "$file already exists; not overwriting it." >&2; exit 1; fi
done
secret() { openssl rand -hex 24; }
umask 077
mkdir -p "$root"

cat > "$root/.env" <<SETTINGS
# BodyScript production settings, read by infra/deploy/compose.sh. Generated $(date -u +%F). Keep private.
BODYSCRIPT_DOMAIN=$domain
ACME_EMAIL=$email
BODYSCRIPT_ENVIRONMENT=production
AUTH_ISSUER=https://auth.$domain/realms/bodyscript
CORS_ORIGINS=["https://admin.$domain"]
SERVICES_ENV_FILE=$root/services.env

POSTGRES_PASSWORD=$(secret)
KEYCLOAK_DB_PASSWORD=$(secret)
TEMPORAL_DB_PASSWORD=$(secret)
SCAN_DB_PASSWORD=$(secret)
PROFILE_DB_PASSWORD=$(secret)
CATALOG_DB_PASSWORD=$(secret)
PROGRESS_DB_PASSWORD=$(secret)
NOTIFICATION_DB_PASSWORD=$(secret)
RABBITMQ_PASSWORD=$(secret)
S3_SECRET_KEY=$(secret)
KEYCLOAK_ADMIN_PASSWORD=$(secret)
ADMIN_CLIENT_SECRET=$(secret)
USER_ADMIN_CLIENT_SECRET=$(secret)
AUTH_SECRET=$(openssl rand -base64 32)

# Email for password resets (any SMTP provider). Without it, "Forgot password?" cannot send.
SMTP_HOST=
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=
SMTP_FROM=no-reply@$domain

# Push notifications (D24): set both once the key is in place (infra/README.md). Without them only the inbox works.
FCM_CREDENTIALS_FILE=
FCM_PROJECT_ID=
SETTINGS

cat > "$root/services.env" <<SETTINGS
# Secrets the BodyScript services read (and nothing else). Keep private.
GEMINI_API_KEY=
SETTINGS

echo "Wrote $root/.env and $root/services.env. Add GEMINI_API_KEY to services.env before the first deploy."
