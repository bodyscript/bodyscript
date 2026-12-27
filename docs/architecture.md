# Architecture

BodyScript is a set of small services behind one gateway. Reading a sheet and writing a plan can take from a few seconds
to a few minutes, so that work runs in the background and the app is told when it is ready. Numbers like D6 point to
[decisions.md](decisions.md).

## The services

| Service | Job | Has an API | Has a database |
|---|---|:---:|:---:|
| scan | Takes uploads, owns the scan workflow and its result | yes | yes |
| profile | Goals, diet, equipment, consent and account management | yes | yes |
| catalog | The 504 exercises and which of them a person may get | yes | yes |
| progress | Measurements across scans, trends and calorie adaptation | yes | yes |
| notification | The in-app inbox and push messages, in English and Turkish | yes | yes |
| preprocessing | Straightens and cleans photos | | |
| extraction | Reads the values and checks them against each other | | |
| nutrition | Calculates the daily targets | | |
| planner | Asks Gemini for a plan and keeps it only if it passes the safety checks | | |

The last four are workers: they take tasks from a queue, and more copies can be started when many sheets arrive at once.

## What happens to a scan

```mermaid
sequenceDiagram
  actor User
  participant Scan as scan
  participant T as Temporal
  participant W as Workers
  User->>Scan: Photo, PDF or typed values
  Scan->>T: Start the workflow
  T->>W: Prepare the sheet, then read it
  W-->>T: Values and anything suspicious
  opt Photo, or a value doesn't fit
    T-->>User: Please check these values
    User->>T: Confirmed
  end
  T->>W: Adapt calories, calculate targets
  opt The user allowed AI plans
    T->>W: Allowed exercises, then the plan
    W-->>T: A plan that passed the safety checks
  end
  T->>Scan: Save the result
  Scan-->>User: Notification: it's ready
```

Temporal stores every step (D6). If a worker crashes, or the user confirms two days later, the scan continues where it
stopped. Without permission for AI plans the workflow ends after the targets, and nothing leaves our own services.

## How the parts talk

- **Apps to services:** REST through Traefik (D9, D10). TypeScript types are generated from each service's OpenAPI
  description, so a change that breaks an app fails at compile time (D35).
- **Inside a scan:** Temporal task queues. The messages are Pydantic models in `packages/contracts`.
- **Between services afterwards:** events on RabbitMQ (D7). `scan.completed` updates progress and sends a notification;
  `account.deleted` makes every service delete its part.
- **Data:** each service has its own PostgreSQL database and login, and never reads another service's tables (D12). Sheets
  are in S3-compatible storage (D13).

## Sign-in and privacy

Keycloak handles accounts (D14). The app uses OpenID Connect with PKCE and keeps only the refresh token, in the phone's
Keychain or Keystore. The portal keeps its tokens in an encrypted cookie that the browser can't read (D40). Every service
checks the token itself.

The AI service gets the measurements and the answers a plan needs, such as age, goal and allergies. It never gets a name,
an email address or the sheet. Limits per account and per address protect the services from floods; the counters are in Valkey.

## Where it runs

The same Docker Compose file runs on a laptop and on one Ubuntu server, with a second file for production settings (D26).
GitHub Actions tests every change, builds the images and starts the new release over SSH (D28). Only SSH, HTTP and HTTPS are
open. See the [deployment guide](../infra/deploy/README.md).
