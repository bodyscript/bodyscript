# Deploying BodyScript

One Hostinger KVM 2 server (2 vCPU, 8 GB, 100 GB disk, Ubuntu 24.04) runs the same Docker Compose stack as a laptop (D26, D27), with
`infra/compose/docker-compose.prod.yml` on top. GitHub Actions builds the images and deploys every commit that passes CI
on `main` (D28).

| Address | What it is |
|---|---|
| `https://api.bodyscript.fit` | API gateway (Traefik), used by the app |
| `https://auth.bodyscript.fit` | Keycloak sign-in pages (its admin console is not public) |
| `https://admin.bodyscript.fit` | Admin portal |

Only ports 22, 80 and 443 are open. HTTPS certificates come from Let's Encrypt and renew on their own. Every secret is
generated on the server and stays there.

## Files

| File | What it does |
|---|---|
| `setup-server.sh` | Prepares a fresh Ubuntu 24.04 server, from any provider: `deploy` user with SSH keys only, Docker, firewall, security updates, swap |
| `make-env.sh` | Writes `/opt/bodyscript/.env` (settings and random secrets) and `services.env` (Gemini key) |
| `compose.sh` | `docker compose` with both Compose files and the server's settings: `compose.sh ps`, `compose.sh logs -f scan-api` |
| `deploy.sh` | Starts one release (a commit) and waits until every service is healthy |
| `create-admin.sh` | Creates a portal admin with a one-time password |
| `configure-email.sh` | Applies the `SMTP_*` settings to Keycloak |
| `make-prod-realm.py` | Writes `keycloak/bodyscript-realm.prod.json` from the development realm (CI checks it is current) |
| `../../.github/workflows/deploy.yml` | Builds the 10 images into GHCR and runs `deploy.sh` over SSH |

On the server everything lives in `/opt/bodyscript`: `.env`, `services.env`, `release.env` (the running commit),
`backups/`, `downloads/` (the signed Android app) and `infra/` (copied by every deploy).

## First setup (once)

1. **Domain.** Buy `bodyscript.fit`.
2. **Deploy key for GitHub** on your Mac:
   ```bash
   ssh-keygen -t ed25519 -f ~/.ssh/bodyscript-deploy -N "" -C "github-actions-deploy"
   ```
3. **Server.** In Hostinger's panel set up the KVM 2 with plain **Ubuntu 24.04 LTS** in an EU location. Add your own
   public key (`cat ~/.ssh/id_ed25519.pub`), and leave the malware scanner and Docker Manager off. Turn on automatic
   backups and note the IPv4 address. Then, from the repository:
   ```bash
   scp infra/deploy/setup-server.sh ~/.ssh/id_ed25519.pub ~/.ssh/bodyscript-deploy.pub root@SERVER_IP:/root/
   ssh root@SERVER_IP bash /root/setup-server.sh /root/id_ed25519.pub /root/bodyscript-deploy.pub
   ```
   It takes a few minutes and turns off root and password sign-in, so check that `ssh deploy@SERVER_IP` works before
   closing anything. If you are ever locked out, Hostinger's browser terminal still opens the server.
4. **DNS.** At the registrar add five A records pointing at that address: `api`, `auth`, `admin`, `@` (the website) and `www`.
5. **Settings on the server.** From the repository:
   ```bash
   rsync -az infra/compose infra/deploy deploy@SERVER_IP:/opt/bodyscript/infra/
   ssh deploy@SERVER_IP
   /opt/bodyscript/infra/deploy/make-env.sh bodyscript.fit YOUR_EMAIL
   nano /opt/bodyscript/services.env   # paste the Gemini key after GEMINI_API_KEY=
   ```
   `YOUR_EMAIL` only receives Let's Encrypt notices.
6. **GitHub.** In the repository settings, under *Secrets and variables → Actions*:
   - Variables: `DEPLOY_HOST` = the server's IPv4, `DEPLOY_DOMAIN` = `bodyscript.fit`
   - Secrets: `DEPLOY_SSH_KEY` = the content of `~/.ssh/bodyscript-deploy` (the private key), and
     `DEPLOY_KNOWN_HOSTS` = the output of `ssh-keyscan SERVER_IP`

   Until `DEPLOY_HOST` is set, the deploy job is skipped and only the images are built.
7. **First deploy.** *Actions → Deploy → Run workflow*. It takes about 10 minutes the first time (Keycloak imports the
   realm, Let's Encrypt issues the certificate).
8. **First admin**, on the server:
   ```bash
   /opt/bodyscript/infra/deploy/create-admin.sh YOUR_EMAIL
   ```
   It prints a one-time password. Sign in at `https://admin.bodyscript.fit`; Keycloak asks for a new password and
   your name.
9. **Email (optional).** Password-reset emails need an SMTP provider. Fill in `SMTP_HOST`, `SMTP_USER`,
   `SMTP_PASSWORD` and `SMTP_FROM` in `/opt/bodyscript/.env`, then run:
   ```bash
   /opt/bodyscript/infra/deploy/compose.sh up -d keycloak && /opt/bodyscript/infra/deploy/configure-email.sh
   ```

## Everyday

- **Deploys** run on their own after each merge to `main` once CI passes. The *production* environment in GitHub
  lists every deploy.
- **Roll back:** *Actions → Deploy → Run workflow* with the commit to go back to. Images from the last week stay on
  the server.
- **Logs and status:** `compose.sh ps`, `compose.sh logs -f --tail 100 scan-worker`.
- **Admin tools** (Keycloak admin console, Temporal UI, RabbitMQ) listen only on the server itself. Open a tunnel:
  ```bash
  ssh -L 8080:localhost:8080 -L 8233:localhost:8233 -L 15672:localhost:15672 deploy@SERVER_IP
  ```
  Then use http://localhost:8080/admin (user `admin`, password `KEYCLOAK_ADMIN_PASSWORD` from `.env`),
  http://localhost:8233 and http://localhost:15672 (user `bodyscript`, password `RABBITMQ_PASSWORD`).
- **Realm changes.** Keycloak imports `bodyscript-realm.prod.json` only on its first start. Later changes go through
  the admin console or `kcadm.sh` inside the container. Do **not** run `keycloak/update-realm.sh` on the server: it
  sets the local development secrets.

## Backups

At 03:00 UTC every night the `backup` service writes `/opt/bodyscript/backups/bodyscript-YYYY-MM-DD.sql.gz` (all
databases, kept 14 days). Hostinger's automatic server backups copy them off the machine, together with the uploaded sheets.
Restore one into a fresh stack:

```bash
gunzip -c /opt/bodyscript/backups/bodyscript-2026-12-28.sql.gz | \
  /opt/bodyscript/infra/deploy/compose.sh exec -T postgres psql -U postgres
```

## Trying the production setup on a laptop

Everything except the real certificate can be checked locally under `bodyscript.localhost` (Traefik then serves a
self-signed certificate). Stop the development stack first, since both use the same local ports:

```bash
docker compose -f infra/compose/docker-compose.yml stop
export BODYSCRIPT_ROOT=/tmp/bodyscript-prod BODYSCRIPT_PROJECT=bodyscript-prodtest BODYSCRIPT_IMAGES=bodyscript SKIP_PULL=1
mkdir -p $BODYSCRIPT_ROOT && infra/deploy/make-env.sh bodyscript.localhost you@example.com
echo "ACME_CA_SERVER=https://acme-staging-v02.api.letsencrypt.org/directory" >> $BODYSCRIPT_ROOT/.env
printf 'services:\n  admin:\n    environment:\n      NODE_TLS_REJECT_UNAUTHORIZED: "0"\n' > $BODYSCRIPT_ROOT/laptop.yml
export BODYSCRIPT_EXTRA_COMPOSE=$BODYSCRIPT_ROOT/laptop.yml
docker build -f infra/docker/admin.Dockerfile -t bodyscript/admin:local .
infra/deploy/deploy.sh local
curl -sk https://auth.bodyscript.localhost/realms/bodyscript/.well-known/openid-configuration
infra/deploy/compose.sh down -v   # when done
```

## App builds against the server

`apps/mobile/eas.json` has a `preview` profile (an installable Android APK, and an internal iOS build) and a
`production` profile, both pointing at `bodyscript.fit`. They build on Expo's service, which needs an Expo account:

```bash
cd apps/mobile && npx eas-cli login && npx eas-cli build --platform android --profile preview
```

Installing on an iPhone needs an Apple Developer account; Android needs nothing more.
