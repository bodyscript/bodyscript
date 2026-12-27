# Infrastructure

Everything runs with Docker Compose (decision D26), locally and on the production server (D27).

## Run it locally

```bash
docker compose -f infra/compose/docker-compose.yml up -d --build
uv run python scripts/e2e_scan.py --admin     # upload a sample sheet and follow it to a plan
```

Put `GEMINI_API_KEY` in the repository's `.env` to get AI plans; without it scans still finish
with nutrition targets and a friendly `plan_error`.

| What | Where | Sign in |
|---|---|---|
| API gateway (Traefik) | http://localhost:8000 | Keycloak token |
| Traefik dashboard | http://localhost:8090 | none (local only) |
| Keycloak | http://localhost:8080 | admin / keycloak-admin-local |
| Temporal UI (workflows) | http://localhost:8233 | none (local only) |
| RabbitMQ | http://localhost:15672 | bodyscript / rabbit-local |
| SeaweedFS (S3 storage) | http://localhost:9333, S3 on :8333 | keys in `compose/seaweedfs/s3.json` |
| PostgreSQL | localhost:5432 | postgres / postgres-local |
| Mailpit (catches every email Keycloak sends) | http://localhost:8025 | none (local only) |
| Admin portal (run separately, see [apps/admin](../apps/admin/README.md)) | http://localhost:3000 | the admin test account |
| Sign-in pages (what the app and portal show) | http://localhost:8080/realms/bodyscript/account | either test account |
| iOS app (run separately, see [apps/mobile](../apps/mobile/README.md)) | simulator, Metro on http://localhost:8081 | either test account |

Every service also serves its own OpenAPI docs at `/docs` inside the network.

## Test accounts (local only)

The development realm (`compose/keycloak/bodyscript-realm.json`) creates two accounts:

- `demo@bodyscript.local` / `demo-password-local`: a normal user
- `admin@bodyscript.local` / `admin-password-local`: user and admin

Keycloak only imports the realm when it doesn't exist yet. To bring a running Keycloak up to date with the realm
file's clients and settings without losing accounts, run the update script (safe to run again):

```bash
docker compose -f infra/compose/docker-compose.yml exec -T keycloak bash < infra/compose/keycloak/update-realm.sh
```

It sets up the admin portal's client, the `bodyscript-user-admin` service account the profile service uses to
manage accounts (only the view, query and manage users roles), email through Mailpit, the BodyScript sign-in theme
and the sign-up field order (name first).

### Sign-in pages

Sign in, sign up and password reset are Keycloak's own pages, shown in the app's browser sheet and by the admin
portal. They wear the BodyScript look from `compose/keycloak/themes/bodyscript/login`, which Compose mounts into
Keycloak:

- `resources/css/bodyscript.css`: colours, fields and buttons, matched to the app (48px fields, 52px buttons).
- `template.ftl`: the page layout (logo, EN/TR switch, title and subtitle; a forest panel on wide screens).
- `login-reset-password.ftl`: the only page whose form is changed; every other page comes from Keycloak's
  `keycloak.v2` theme.
- `messages/messages_{en,tr}.properties`: our wording, including clearer form errors. Escape `'` as `''`.

Keycloak in `start-dev` doesn't cache themes, so a browser reload shows edits. The app sends its language as
`kc_locale`, so the pages open in the same language as the app.

To start from the realm file from scratch instead (new user ids, so app data no longer matches), reset its database:

```bash
docker compose -f infra/compose/docker-compose.yml exec -T postgres psql -U postgres -c "DROP DATABASE keycloak WITH (FORCE);" -c "CREATE DATABASE keycloak OWNER keycloak;"
docker compose -f infra/compose/docker-compose.yml up -d --force-recreate keycloak
```

## How a scan moves

```
phone ── POST /v1/scans ──> Traefik ──> scan-api ──(start)──> Temporal: ScanWorkflow
                                            │                       │ task queues
                                            └─ file ─> SeaweedFS    ├─ preprocessing-worker  (OpenCV)
                                                                    ├─ extraction-worker     (OCR + physics checks)
                                                                    ├─ [waits for the user to confirm values]
                                                                    ├─ progress-worker       (calorie adaptation)
                                                                    ├─ nutrition-worker
                                                                    ├─ catalog-worker        (allowed exercises)
                                                                    ├─ planner-worker        (Gemini + safety checks)
                                                                    └─ scan-worker ── saves progress, publishes
                                                                                      scan.* events on RabbitMQ
RabbitMQ scan.completed / scan.deleted ──> progress-worker      (measurement history)
RabbitMQ scan.* / profile.updated     ──> notification-worker  (inbox + Firebase push, en/tr)
RabbitMQ account.deleted              ──> scan-, progress- and notification-worker  (each deletes the user's data)
```

Deleting an account (`DELETE /v1/profile/me/account`, the app's Settings page) removes the profile and the Keycloak
account at once; the other services delete their part within seconds, when they receive `account.deleted`. Copies age
out on their own: Temporal's workflow history after 24 hours, the nightly database backups after 14 days.
Administrators can't delete their own account this way.

## Limits

Everyone at an event shares one Wi-Fi address, so the strict limits are per account and the per-address one is only
there to stop floods.

| What | Limit | Answer |
| --- | --- | --- |
| Requests to one service, per account | 300 a minute (`REQUESTS_PER_MINUTE`) | 429 with `Retry-After` |
| Sheets, per account | 6 in 10 minutes and 20 a day | 429 with `Retry-After` |
| Sheets being read or planned, for everyone | 150 | 503 with `Retry-After` |
| Requests from one address (production) | 200 a second, 600 at once | 429 |

The counters are in Valkey; if it is down, requests are allowed. PDFs with a text layer have their own queue, so they
don't wait behind photos. When the AI service is busy, the plan is tried again for up to 30 minutes.

`uv run python scripts/event_load.py 30` rehearses an event on the local stack: 30 new accounts upload a sheet at the
same moment. On two cores all 30 (half photos, half PDFs) were done in about three minutes without an error.

## Gateway routes

| Path | Service |
|---|---|
| `/v1/scans`, `/v1/admin/scans` | scan |
| `/v1/profile`, `/v1/admin/profiles`, `/v1/admin/users` | profile |
| `/v1/catalog`, `/v1/admin/catalog` | catalog |
| `/v1/progress`, `/v1/admin/progress` | progress |
| `/v1/notifications`, `/v1/admin/notifications` | notification |

## Push notifications

Until Firebase is set up, the notification service fills the in-app inbox and only logs pushes. To send real
pushes, save the Firebase project's service account key as `infra/compose/secrets/fcm.json` (gitignored; never commit
it), then set `FCM_CREDENTIALS_FILE=/run/secrets/fcm.json` and `FCM_PROJECT_ID` in the stack's `.env` and restart
`notification-worker`. On the server the key must be readable by the service's user:

```bash
ssh bodyscript 'sudo install -D -o 10001 -m 400 /dev/stdin /opt/bodyscript/infra/compose/secrets/fcm.json' < KEY.json
```

`apps/mobile/GoogleService-Info.plist` and `google-services.json` belong to the same Firebase project. They are not
in this repository: download your own from the Firebase console. iPhones also need an APNs key (`.p8`) uploaded to Firebase.

## Services and their databases

One PostgreSQL server, one database and login per service (D12): `scan`, `profile`, `catalog`, `progress`,
`notification`, `keycloak`, `temporal`. The `db-setup` step creates any that are missing on every start, so new
services also work on an existing volume. Migrations (`*-migrate`) run before each service starts.

## Production

The same stack runs on one Hostinger server with `compose/docker-compose.prod.yml` on top. Setup, deploys, backups and
admin access are in [deploy/README.md](deploy/README.md). What changes there:

- Traefik serves HTTPS (Let's Encrypt) for `api.`, `auth.` and `admin.bodyscript.fit`; nothing else is public.
- Keycloak runs `start` behind HTTPS and imports `bodyscript-realm.prod.json`: no test accounts, secrets from the
  server's settings. Its admin console is reachable only through an SSH tunnel. Themes are cached in `start` mode, so
  restart Keycloak after a theme change.
- Every `*-local` password is replaced by a random secret generated on the server; the services only see their own.
- SeaweedFS stays on the server (its data is in the nightly server backup); Mailpit is not started.
- The admin portal runs as a container (`infra/docker/admin.Dockerfile`), and a `backup` container dumps every
  database each night.
