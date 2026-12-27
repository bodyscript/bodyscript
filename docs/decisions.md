# Decisions

The technology and design choices behind BodyScript, with the main alternatives. The numbers appear in code comments, so
you can look up why something is the way it is.

## Product

| # | Question | Choice | Why | Also considered |
|---|---|---|---|---|
| D1 | Feature scope | Scans, targets, plans and progress | Progress between scans is what a single plan can't give | Core only; AI coach chat |
| D2 | Who uses the portal | Admins only | No review step needs a coach role, and Keycloak can add one later | Admins and coaches; several gyms |
| D3 | Languages | English and Turkish | Matches the sheets we can read and the people around us | English only; adding Persian |

## Backend

| # | Question | Choice | Why | Also considered |
|---|---|---|---|---|
| D4 | Architecture | Event-driven microservices | Reading and planning take seconds to minutes and grow separately | Modular monolith; serverless; Kubernetes |
| D5 | Size of the services | One per step of the pipeline | Each has one clear job | 4 large services; 14 or more small ones |
| D6 | Leading a scan through the steps | Temporal | Retries, waiting for the user and a history of every run are built in | Celery; events only; a cloud workflow service |
| D7 | Events between services | RabbitMQ | Flexible routing, dead-letter queues and a good interface | NATS; Redis Streams; Kafka |
| D8 | Direct calls | REST and JSON | Easiest to debug, one style everywhere | gRPC; GraphQL federation |
| D9 | API for the apps | REST described with OpenAPI | Typed clients are generated from it; the app polls while a scan runs | GraphQL; gRPC-Web |
| D10 | Gateway | Traefik | Finds services by itself and handles HTTPS certificates | Kong; APISIX; our own |
| D11 | Language | Python 3.12 with FastAPI | The data science is Python too, so the code is shared | TypeScript; Go; Kotlin; C# |
| D12 | Database | PostgreSQL, one database per service | One engine for tables and JSON plans | Supabase; MongoDB |
| D13 | Files | S3-compatible storage with SeaweedFS | The same setup on a laptop and on the server | MinIO; a cloud bucket |
| D14 | Sign-in | Keycloak | Open standards, self-hosted, roles included | Firebase Authentication; Zitadel; Auth0 |
| D15 | Sharing the data science code | One typed, tested Python package | One source of truth for every service | Copying modules into services |

## Data science

| # | Question | Choice | Why | Also considered |
|---|---|---|---|---|
| D16 | Reading a sheet | OpenCV and Tesseract, physical checks, then the user confirms | Fast, runs on our own server, and mistakes are caught | A vision model; a cloud document service |
| D17 | Workout plan | Our rules choose the allowed exercises, AI writes the plan, our checks decide | Personal, but never outside the approved list | Rules only; one large prompt without checks |
| D18 | Meal plan | AI meals checked for calories, protein, diet and allergies | Variety with a safety net | Meal templates; an optimiser |
| D19 | AI provider | Gemini behind a neutral interface, with several models in order | When one model is busy the next one answers | A second provider; hosting an open model |
| D20 | Learning from progress | Trends plus calorie adaptation | Turns a single plan into a loop | Charts only |

## Apps

| # | Question | Choice | Why | Also considered |
|---|---|---|---|---|
| D21 | Mobile framework | React Native with Expo | One codebase, same language as the portal | Flutter; Kotlin Multiplatform; native apps |
| D22 | Portal framework | Next.js with shadcn/ui | Widely used, shares types with the app | Vite with Refine; Angular; Vue |
| D23 | Typeface | Inter | Clear numbers, the same on every device | Plus Jakarta Sans; system fonts |
| D24 | Push messages | Firebase Cloud Messaging | Free, and reaches both platforms | Expo Push; OneSignal |
| D34 | Mobile styling | NativeWind | The same tokens and class names as the portal | Tamagui; Unistyles |
| D35 | API client | openapi-typescript with openapi-fetch | A breaking backend change fails at compile time | Orval; hand-written calls |
| D36 | App state | TanStack Query with Zustand | Caching, retries and polling come ready | Redux Toolkit; SWR |
| D37 | Progress charts | Victory Native XL | Smooth to touch and drag | react-native-gifted-charts |
| D38 | Portal screens | Overview, scans, exercises and users | What running the service needs | An audit log |
| D39 | Health data in the portal | Totals and metadata only | The portal doesn't show body values or sheets | Showing one scan with every view logged |
| D40 | Portal data flow | Server-side only | Tokens never reach the browser | Calls from the browser |
| D41 | Managing accounts | In the portal, through Keycloak's Admin API | One place to work, with a narrow service account | Keycloak's own console |

## Engineering

| # | Question | Choice | Why | Also considered |
|---|---|---|---|---|
| D25 | Repository | One monorepo with uv and Turborepo | A contract and its clients change together | One repository per service |
| D26 | Running it | Docker Compose on one server | The same on a laptop and in production | Cloud Run; Kubernetes |
| D27 | Server | Hostinger VPS | Enough memory at a low price | Hetzner; DigitalOcean; Azure |
| D28 | Build and deploy | GitHub Actions | Every deploy is logged, and a rollback is a redeploy | GitLab CI; Argo CD |
| D30 | Testing | Unit, contract, migration, end-to-end, load and accuracy tests | See [testing.md](testing.md) | Unit tests only |
| D31 | Privacy | Consent, little data to the AI, deletion from the app | Body measurements are health data | Doing the minimum |
| D32 | Teamwork | Short branches and pull requests | Every change is tested before it is merged | GitFlow |
| D33 | Documentation | In the repository | Changes together with the code | A separate wiki |

## Not built yet

We considered these and left them out of the first version:

- **D29, tracing across services** with OpenTelemetry and Grafana. Today there are service logs and Temporal's history.
- **A food database** to calculate meals from their ingredients. Today the plan's totals are checked, not each food.
- **The phone's document scanner** and a vision model for photos that are hard to read.
- **Automatic tests of the mobile app's screens.**
