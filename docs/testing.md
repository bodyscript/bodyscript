# Testing

How we know BodyScript works (decision D30). Every layer below runs in CI on each pull request.

| Layer | What it checks | Where | Run it |
|---|---|---|---|
| Unit | Sheet reading, validation, nutrition, plan safety, each service's API and workflow, with fakes | `packages/*/tests`, `services/*/tests` | `uv run pytest packages services` |
| Contract | Every operation of the 5 HTTP services answers as its OpenAPI spec says (Schemathesis generates the requests) | `system-tests/contract` | `uv run pytest system-tests/contract` |
| Integration | Each service's migrations on a real PostgreSQL 17 match its models and can be undone | `system-tests/integration` | `uv run pytest system-tests/integration` |
| End-to-end | The admin portal through the real Keycloak sign-in and the real services (Playwright, desktop and phone screens) | `apps/admin/e2e` | `pnpm --filter @bodyscript/admin e2e` |
| Load | 30 people at once on the screens the app uses most, through Traefik (k6) | `system-tests/load/api.js` | see below |
| Accuracy | Photo reading against labelled sheets, inside the OCR image | `packages/core/evaluation` | CI's images job |

The contract and integration tests start their own PostgreSQL with Testcontainers, so they need Docker running and
are skipped without it. The end-to-end and load tests need the local stack ([infra/README.md](../infra/README.md)) and
use the development realm's test accounts.

## Load test

```bash
docker run --rm -i --network host -v "$PWD/system-tests/load:/load" grafana/k6 run /load/api.js
```

On macOS, where `--network host` doesn't reach the host, point it at `host.docker.internal`:

```bash
docker run --rm -i -e API_URL=http://host.docker.internal:8000 -e TOKEN_URL=http://host.docker.internal:8080/realms/bodyscript/protocol/openid-connect/token -v "$PWD/system-tests/load:/load" grafana/k6 run /load/api.js
```

A run passes when fewer than 1% of requests fail and 95% answer within 500 ms. On a laptop (21 Dec 2026) 30 people
made 4,257 requests with none failing, and 95% answered within 21 ms. Uploads are left out because each one calls
Gemini; `scripts/e2e_scan.py` follows one upload through the whole pipeline instead.

## What the system tests found

All of these are fixed:

- `GET /v1/scans?limit=-1` and `GET /v1/notifications?limit=-1` crashed with a server error on PostgreSQL (SQLite,
  used by the unit tests, accepts a negative limit). Both limits are now checked like the other list endpoints.
- A NUL character in a search, an id or a device token, or an offset beyond 64 bits, crashed with a server error.
  Offsets are capped, and any value the database refuses is now a 422 with a plain explanation.
- The specs didn't list 400, 401, 403, 404, 409, 413, 415 or 503, and described 422 bodies as field lists only.
  They now list every answer, so the generated TypeScript client knows all of them.
- The admin portal offered "Disable account" on the admin's own row: Auth.js gives each sign-in a random id, so
  the portal didn't recognise its own user. The session now carries the Keycloak id.

## Still to add

- Maestro flows for the mobile app (sign in, onboarding, upload, plan), run on an emulator in CI.
