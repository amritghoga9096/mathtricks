# MathTricks — Offline-First Gamified Mathematics Utility SaaS

One Flutter app (Android · iOS · Web), one FastAPI backend, one PostgreSQL
database, admin SaaS + public website in the same backend. Mathematics-only
platform for calculation speed, accuracy and confidence.

## Documentation index

| Document | Purpose |
|---|---|
| `PROJECT_VISION.md` | Product vision, audiences, MVP scope |
| `PROJECT_DECISIONS.md` | Append-only decision log (D-001…) |
| `PHASE_PROGRESS.md` | Current phase, approvals, pending work |
| `SYSTEM_ARCHITECTURE.md` | Architecture + pinned, verified stack |
| `OFFLINE_SYNC_DESIGN.md` | Offline-first + sync design |
| `DATABASE_SCHEMA.md` | Full data model, indexes, migration strategy |
| `ENVIRONMENT_SETUP.md` | Local dev setup |
| `TESTING_GUIDE.md` | How to run tests |

Further guides (API, deployment, security, admin, SEO, backups…) are added
phase by phase per the master plan.

## Quick start

```bash
cp .env.example .env
docker compose up --build
docker compose exec api alembic upgrade head
# API: http://localhost:8000 · docs: http://localhost:8000/docs · nginx: :8080
```

Tests and lint (no Docker needed):

```bash
python3 -m venv .venv && .venv/bin/pip install -r backend/requirements-dev.txt
cd backend && ../.venv/bin/ruff check . && ../.venv/bin/python -m pytest
```

## Repository layout (monorepo — D-017)

```
mathtricks/
├── backend/            # FastAPI + Alembic + tests (Phase 3+)
├── app/                # Flutter application (Phase 10+)
├── nginx/              # reverse-proxy configs
├── docker-compose.yml
└── *.md                # project documentation
```

## Status

**Phase 10 — Flutter Foundation** scaffold completed, awaiting approval
(see `PHASE_PROGRESS.md`). Backend phases 3–9 are implemented and
tested; the `app/` scaffold needs a local `flutter pub get` + test run
(`app/README.md`). No production deployment yet.
