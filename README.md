<p align="center">
  <a href="https://bodyscript.fit"><img src="docs/images/banner.jpg" width="820" alt="BodyScript: your body scan, turned into a gym plan"></a>
</p>

<p align="center">
  <a href="https://bodyscript.fit">Website</a> ·
  <a href="docs/architecture.md">Architecture</a> ·
  <a href="docs/decisions.md">Decisions</a> ·
  <a href="docs/testing.md">Testing</a>
</p>

# BodyScript

BodyScript reads an InBody 270 body-composition sheet from a photo or a PDF, checks the values, and turns them into
daily nutrition targets, a workout plan and a meal plan. Scan again a few weeks later, and it shows what changed and
adjusts the next plan.

It is a non-commercial capstone project at Cyprus International University, School of Applied Sciences.

| Today | Workouts | Meals | Progress |
|:---:|:---:|:---:|:---:|
| <img src="docs/images/app-home.webp" width="190" alt="Home screen with the latest result and daily targets"> | <img src="docs/images/app-workouts.webp" width="190" alt="A workout day"> | <img src="docs/images/app-meals.webp" width="190" alt="A day of meals"> | <img src="docs/images/app-progress.webp" width="190" alt="A weight chart across scans"> |

## What it does

- **Reads the sheet.** PDFs are read directly. Photos are straightened and cleaned with OpenCV, then read with Tesseract,
  in English and Turkish. You can also type the values in.
- **Checks the numbers.** Weight has to equal fat mass plus fat-free mass, for example. Values that don't fit are
  corrected or shown to the user, who confirms them before anything is calculated.
- **Plans around the person.** Targets follow from the measurements. Workouts use a catalog of 504 exercises filtered by
  equipment and experience, and every generated plan has to pass our own safety checks.
- **Follows progress.** Each new scan updates the charts and adapts the daily calories.
- **Protects health data.** AI plans need the user's permission. Name, email and the sheet itself are never sent to the AI
  service, and an account can be deleted from inside the app.

## How it fits together

```mermaid
flowchart LR
  app[Mobile app<br>iOS and Android] --> gw[Traefik gateway]
  portal[Admin portal] --> gw
  app -. sign-in .-> kc[Keycloak]
  portal -. sign-in .-> kc
  gw --> api[Scan, profile, catalog,<br>progress and notification APIs]
  api --> pg[(PostgreSQL)]
  api --> s3[(SeaweedFS)]
  api --> temporal[Temporal workflow]
  temporal --> workers[Preprocessing, extraction,<br>nutrition and planner workers]
  workers --> gemini[Gemini]
  api -- events --> mq[RabbitMQ]
  mq --> notify[Progress and notifications]
```

Nine Python services each do one job, and a durable workflow leads every scan through them. The details are in
[docs/architecture.md](docs/architecture.md).

| Area | Built with |
|---|---|
| Mobile app | React Native, Expo, TypeScript, NativeWind, TanStack Query |
| Admin portal | Next.js, React, shadcn/ui, Tailwind CSS |
| Services | Python 3.12, FastAPI, SQLAlchemy, Pydantic |
| Data science | OpenCV, Tesseract, pdfplumber, Gemini |
| Platform | Temporal, RabbitMQ, PostgreSQL, SeaweedFS, Valkey, Keycloak, Traefik |
| Delivery | Docker Compose, GitHub Actions |

## Repository layout

| Folder | What is in it |
|---|---|
| [`apps/mobile`](apps/mobile/README.md) | The iOS and Android app |
| [`apps/admin`](apps/admin/README.md) | The admin portal |
| `services/` | scan, profile, preprocessing, extraction, nutrition, planner, catalog, progress and notification |
| [`packages/core`](packages/core/README.md) | The data science: reading, validation, nutrition, planning and safety checks |
| `packages/kit`, `packages/contracts` | What the services share: sign-in, limits, storage, and the messages between them |
| `packages/ts` | The typed API client and the design tokens for both apps |
| [`infra`](infra/README.md) | Docker Compose, Keycloak, the website and the [deployment scripts](infra/deploy/README.md) |
| `system-tests/` | Contract, migration and load tests across the services |
| [`docs`](docs/architecture.md) | Architecture, decisions and testing |
| [`brand`](brand/README.md) | The logo and how to use it |

## Run it locally

You need Docker, Python 3.12 with [uv](https://docs.astral.sh/uv/), Node 22 with pnpm, and Tesseract with English and
Turkish data (`brew install tesseract tesseract-lang`, or `apt-get install tesseract-ocr tesseract-ocr-eng
tesseract-ocr-tur`).

```bash
cp .env.example .env        # add your own Gemini key, or leave it empty to run without AI plans
docker compose -f infra/compose/docker-compose.yml up -d --build
uv run python scripts/e2e_scan.py        # uploads a sample sheet and follows it to the result
```

Then start the [mobile app](apps/mobile/README.md) or the [admin portal](apps/admin/README.md). Addresses and local test
accounts are in [infra/README.md](infra/README.md).

Run the checks:

```bash
uv sync && uv run ruff check . && uv run pyright && uv run pytest
pnpm install && pnpm turbo run lint
```

## Team

| | Role |
|---|---|
| Faraz Faiyazazar ([@Farazfaiyazazar](https://github.com/Farazfaiyazazar)) | Data pipeline: reading the sheet, validation, nutrition, planning and safety checks |
| Armin Khabazha ([@arminkhbwork](https://github.com/arminkhbwork)) | Software: services, mobile app and admin portal |
| Armin Safizadeh ([@4rm33n](https://github.com/4rm33n)) | Server and network infrastructure |

## Good to know

- BodyScript gives general guidance for adults. It is not medical advice.
- It is not made by, or connected to, InBody. InBody is a trademark of its owner. Every sheet in this repository is made up.
- The code is public so you can read how it works. It has no open-source licence: see [LICENSE](LICENSE).
- Finlized version on apk and ios
