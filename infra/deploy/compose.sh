#!/usr/bin/env bash
# docker compose for the production stack on the server, with both Compose files and the server's settings.
# Any compose command works:
#   infra/deploy/compose.sh ps
#   infra/deploy/compose.sh logs -f scan-api
set -euo pipefail
export BODYSCRIPT_ROOT="${BODYSCRIPT_ROOT:-/opt/bodyscript}"
infra="$(cd "$(dirname "$0")/.." && pwd)"
env_files=(--env-file "$BODYSCRIPT_ROOT/.env")
[ -f "$BODYSCRIPT_ROOT/release.env" ] && env_files+=(--env-file "$BODYSCRIPT_ROOT/release.env")
files=(-f "$infra/compose/docker-compose.yml" -f "$infra/compose/docker-compose.prod.yml")
# Only for trying the production setup on a laptop (infra/deploy/README.md): one more Compose file on top.
[ -n "${BODYSCRIPT_EXTRA_COMPOSE:-}" ] && files+=(-f "$BODYSCRIPT_EXTRA_COMPOSE")
exec docker compose -p "${BODYSCRIPT_PROJECT:-bodyscript}" "${files[@]}" "${env_files[@]}" "$@"
