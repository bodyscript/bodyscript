#!/usr/bin/env bash
# Starts one release on the server and waits until every service is healthy. GitHub Actions runs it after each
# merge to main; by hand (for example to roll back to an earlier commit):
#   infra/deploy/deploy.sh <git sha>
set -euo pipefail
version="${1:?usage: deploy.sh <version (git sha)>}"
export BODYSCRIPT_ROOT="${BODYSCRIPT_ROOT:-/opt/bodyscript}"
here="$(cd "$(dirname "$0")" && pwd)"
compose() { "$here/compose.sh" "$@"; }

required=(BODYSCRIPT_DOMAIN ACME_EMAIL AUTH_ISSUER CORS_ORIGINS SERVICES_ENV_FILE POSTGRES_PASSWORD
  KEYCLOAK_DB_PASSWORD TEMPORAL_DB_PASSWORD SCAN_DB_PASSWORD PROFILE_DB_PASSWORD CATALOG_DB_PASSWORD
  PROGRESS_DB_PASSWORD NOTIFICATION_DB_PASSWORD RABBITMQ_PASSWORD S3_SECRET_KEY KEYCLOAK_ADMIN_PASSWORD
  ADMIN_CLIENT_SECRET USER_ADMIN_CLIENT_SECRET AUTH_SECRET)
for key in "${required[@]}"; do
  if ! grep -q "^$key=." "$BODYSCRIPT_ROOT/.env"; then
    echo "$key is missing from $BODYSCRIPT_ROOT/.env (create it with infra/deploy/make-env.sh)." >&2
    exit 1
  fi
done
if grep -q -- "-local$" "$BODYSCRIPT_ROOT/.env"; then
  echo "$BODYSCRIPT_ROOT/.env still has a development value (ending in -local)." >&2
  exit 1
fi
grep -q "^GEMINI_API_KEY=." "$BODYSCRIPT_ROOT/services.env" 2>/dev/null ||
  echo "Warning: GEMINI_API_KEY is empty in services.env, so new plans will fail." >&2

cat > "$BODYSCRIPT_ROOT/release.env" <<RELEASE
BODYSCRIPT_IMAGES=${BODYSCRIPT_IMAGES:-ghcr.io/bodyscript/bodyscript}
BODYSCRIPT_VERSION=$version
RELEASE
mkdir -p "$BODYSCRIPT_ROOT/backups" "$BODYSCRIPT_ROOT/downloads"

# A container keeps the settings file it started with, even after rsync replaces it. These checksums are labels in the
# Compose file, so a changed file gives a new container and an unchanged one is left alone.
checksum() { sha256sum "$here/../compose/$1" | cut -c1-16; }
SITE_CONFIG=$(checksum site/nginx.conf)
TRAEFIK_CONFIG=$(checksum traefik/dynamic.yml)
export SITE_CONFIG TRAEFIK_CONFIG

echo "Starting release $version"
[ "${SKIP_PULL:-}" = 1 ] || compose pull --quiet
compose up -d --remove-orphans --no-build

# Wait for health checks: nothing restarting, starting or unhealthy.
deadline=$((SECONDS + ${DEPLOY_TIMEOUT:-600}))
while :; do
  waiting=$(compose ps --format '{{.Service}} {{.State}} {{.Health}}' | awk '$2 != "running" || $3 == "starting" || $3 == "unhealthy"')
  [ -z "$waiting" ] && break
  if [ $SECONDS -ge $deadline ]; then
    echo "Release $version is not healthy yet:" >&2
    echo "$waiting" >&2
    exit 1
  fi
  sleep 5
done
compose ps --format 'table {{.Service}}\t{{.Status}}'

# Remove BodyScript images older than a week (only ours: CI labels them with this repository). Newer ones stay so a
# rollback does not need the registry.
docker image prune -af --filter "until=168h" \
  --filter "label=org.opencontainers.image.source=https://github.com/bodyscript/bodyscript" >/dev/null
echo "Release $version is up: https://api.$(grep '^BODYSCRIPT_DOMAIN=' "$BODYSCRIPT_ROOT/.env" | cut -d= -f2)"
