# BodyScript admin portal

The web portal for BodyScript admins (decisions D22 and D38–D41). Next.js 16 with the App Router, shadcn/ui on
Base UI, Tailwind 4 and Auth.js signing in through Keycloak.

| Screen | What it shows | What an admin can do |
|---|---|---|
| Overview | Scans at each pipeline step, uploads over 30 days, accounts, onboarding, goals, catalog and notification totals | Jump to the scans at a step |
| Scans | Every scan's status, timing, how it was read and why it stopped | Filter by status or by person |
| Exercises | The 504 exercises plans are built from | Turn one off, change its level, home flag and steps |
| Users | Every account, its status, onboarding and app language | Disable or enable an account, send a password reset email |

The portal shows no body values or sheet images (D39), only totals and metadata.

## Run it

Start the backend first ([infra/README.md](../../infra/README.md)), then from the repository root:

```bash
pnpm install
pnpm --filter @bodyscript/admin dev
```

Open http://localhost:3000 and sign in with the admin test account listed in the infra README. Locally no
environment variables are needed: the defaults match the Compose stack. Password reset emails land in Mailpit at
http://localhost:8025.

If your Keycloak was created before the portal existed, run `update-realm.sh` once (see the infra README) so the
portal's client and the user management service account exist.

## How it works

- **Server only (D40).** Pages are Server Components and changes are Server Actions. The browser never holds an
  access token: Auth.js keeps the Keycloak tokens in an encrypted, httpOnly cookie and refreshes them before they
  expire. `src/proxy.ts` sends signed-out visitors to `/signin`.
- **Admins only.** Sign-in is refused unless the Keycloak account has the `admin` realm role, and the services check
  the role again on every call.
- **Account changes (D41)** go through the profile service (`/v1/admin/users`), which calls Keycloak's Admin API with
  a service account limited to user management. Disabling an account also signs it out of every session; an access
  token it already holds keeps working until it expires (up to 15 minutes).
- **Typed calls.** `@bodyscript/api-client` is generated from the services' OpenAPI specs, so a changed API breaks
  the type check here instead of at runtime.
- **One brand.** Colours live in `@bodyscript/brand`. Tailwind 4 reads its theme from CSS, so `src/app/globals.css`
  repeats them, and `scripts/check-brand.mjs` (part of `lint`) fails if the two drift apart.

## Checks

```bash
pnpm --filter @bodyscript/admin lint    # TypeScript, ESLint, brand colours
pnpm --filter @bodyscript/admin build   # production build, also run in CI
```

## Production settings

In production every setting must be set; the local fallbacks are refused.

| Variable | What it is |
|---|---|
| `AUTH_SECRET` | Encrypts the session cookie: `openssl rand -base64 32` |
| `AUTH_URL` | The portal's public URL, e.g. `https://admin.example.com` (https turns on secure cookies) |
| `AUTH_KEYCLOAK_ISSUER` | `https://<keycloak host>/realms/bodyscript` |
| `AUTH_KEYCLOAK_ID`, `AUTH_KEYCLOAK_SECRET` | The confidential `bodyscript-admin` client |
| `BODYSCRIPT_API_URL` | The API gateway as the portal's server reaches it |

The portal is English only for now.
