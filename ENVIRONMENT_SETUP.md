# ENVIRONMENT SETUP

**Status:** Phase 3 — last updated 2026-12-08

## 1. Prerequisites

| Tool | Version | Notes |
|---|---|---|
| Git | any recent | |
| Docker + Docker Compose | Docker Desktop / Engine 24+ | runs the full local stack |
| Python | 3.11+ (3.14 in containers per D-010) | for running tests/lint outside Docker |
| (Phase 10) Flutter SDK | 3.50.2 stable | for the mobile/web app |

## 2. First-time setup (Docker path — recommended)

```bash
git clone <repo-url> mathtricks
cd mathtricks
cp .env.example .env          # edit secrets for anything beyond local dev
docker compose up --build
```

Services:

| URL | Service |
|---|---|
| http://localhost:8080 | Nginx → API (use this from browsers) |
| http://localhost:8000 | API direct (uvicorn, hot reload) |
| http://localhost:8000/docs | OpenAPI UI (local only) |
| localhost:5432 | PostgreSQL 18 (`mathtricks`/`mathtricks` — local dev only) |
| localhost:6379 | Redis 8 |
| localhost:9000 / :9001 | MinIO API / console |

### Database migrations

```bash
docker compose exec api alembic upgrade head
```

## 3. Backend tests without Docker (what CI runs)

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements-dev.txt
cd backend
../.venv/bin/ruff check .        # lint
../.venv/bin/python -m pytest    # unit tests (DB tests auto-skip)
```

With a reachable PostgreSQL (full suite):

```bash
export TEST_DATABASE_URL="postgresql+psycopg://user:pass@localhost:5432/db"
../.venv/bin/python -m pytest
```

## 4. Rules

- **Never commit `.env`** — only `.env.example` with placeholders.
- Production secrets live on the server / CI secret store, never in Git.
- Alembic is the only way to change schema — no manual DDL.
- Local dev credentials in `docker-compose.yml` are for local use only and
  must be overridden in production (Phase 19).

## 5. Troubleshooting

| Symptom | Fix |
|---|---|
| `readyz` returns 503 | `docker compose ps` — postgres/redis not healthy yet |
| Port already in use | change host ports in `docker-compose.yml` |
| Migration errors after pull | `docker compose exec api alembic upgrade head` |
| Tests skip with `TEST_DATABASE_URL` | expected — set the env var to enable DB tests |
