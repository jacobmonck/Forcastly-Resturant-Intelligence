# Restaurant Intelligence

Multi-tenant restaurant forecasting and ordering intelligence platform.

```
restaurant-intelligence/
├── apps/
│   ├── api/      # FastAPI backend (Python, SQLAlchemy, RQ, Chronos-2)
│   └── web/      # Next.js 15 dashboard (TypeScript, App Router, TanStack Query)
├── docker-compose.yml
└── README.md
```

## Local development

Prereqs: Docker + Docker Compose, [`uv`](https://github.com/astral-sh/uv) for the API, [`pnpm`](https://pnpm.io/) for the web app, Node 20+.

### One-shot via Docker Compose

Brings up Postgres, Redis, the FastAPI API + worker, runs migrations, and serves the dashboard on `http://localhost:3000`:

```bash
docker compose up --build
```

The web container builds the Next.js app against `NEXT_PUBLIC_API_BASE_URL`. Override with environment variables before `docker compose up` if you want to point at a remote API.

### Running each app separately

API:

```bash
cd apps/api
uv sync --dev
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
# Worker: uv run python -m app.workers.worker
```

Web:

```bash
cd apps/web
pnpm install
cp .env.example .env.local
pnpm generate:api      # generates TypeScript types from /openapi.json
pnpm dev               # http://localhost:3000
```

## Configuration

The dashboard reads three public env vars (all `NEXT_PUBLIC_*`):

| Var                          | Example                                   |
| ---------------------------- | ----------------------------------------- |
| `NEXT_PUBLIC_API_BASE_URL`   | `http://localhost:8000/api/v1`            |
| `NEXT_PUBLIC_OPENAPI_URL`    | `http://localhost:8000/openapi.json`      |
| `NEXT_PUBLIC_APP_ENV`        | `development` / `staging` / `production`  |

The API allows browser origins from `CORS_ALLOW_ORIGINS` (comma-separated). Defaults to `http://localhost:3000,http://127.0.0.1:3000` in development.

## Deployment

### Web

- **Vercel** — point Vercel at `apps/web/`, set the `NEXT_PUBLIC_*` env vars, deploy.
- **Docker** — `docker build apps/web -t restaurant-intelligence-web --build-arg NEXT_PUBLIC_API_BASE_URL=https://api.example.com/api/v1`.
- **Static export** — set `output: 'export'` in `next.config.ts` and serve `apps/web/out/` from any CDN. The dashboard does not depend on any Next.js server features (no API routes, no server actions for business logic), so static export is supported.

### API

The API ships as a single container (`apps/api/Dockerfile`). Run the API and one or more workers, with Postgres + Redis. See `apps/api/README.md` for details.

## Project commands

```bash
# Top-level
docker compose up --build

# API (cd apps/api)
uv run pytest
uv run ruff check .
uv run uvicorn app.main:app --reload

# Web (cd apps/web)
pnpm typecheck
pnpm lint
pnpm test
pnpm test:e2e
pnpm build
```

## Architecture overview

The FastAPI backend is the source of truth for all business logic, including
forecast jobs, weather sync, POS sync, supplier email, ordering recommendations,
and Chronos-2 inference. The Next.js dashboard is a thin presentation layer that:

- generates TypeScript types from the API's OpenAPI schema (`/openapi.json`)
- talks to the API via a typed `openapi-fetch` client wrapped in TanStack Query hooks
- never implements business logic in Next.js API routes
- never stores secrets — `NEXT_PUBLIC_*` only

A provider-agnostic auth abstraction in `apps/web/src/lib/auth/` lets you swap
Clerk, Auth0, or WorkOS in without touching the dashboard pages.
