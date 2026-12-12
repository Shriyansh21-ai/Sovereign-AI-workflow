# M16 — Production readiness validation

Concise record of what was changed, how it was validated, and the exact commands
to start and verify the system. Companion to the existing deployment docs:

- Environment variables → [ENVIRONMENT_CONFIGURATION.md](ENVIRONMENT_CONFIGURATION.md), [.env.example](../.env.example)
- Database + migrations → [DATABASE_SETUP.md](DATABASE_SETUP.md)
- Backup / restore / recovery → [BACKUP_RECOVERY.md](BACKUP_RECOVERY.md)
- Local production stack → [LOCAL_PRODUCTION_RUNBOOK.md](LOCAL_PRODUCTION_RUNBOOK.md)
- Production hardening → [PRODUCTION_SETUP.md](PRODUCTION_SETUP.md)

## Changes in M16

| File | Why |
|---|---|
| `src/models/__init__.py` | Register `DocumentChunk` so the baseline migration's idempotent `create_all` provisions `document_chunks` on a **fresh (migration-only)** database. Without it a clean Docker deploy was missing the table RAG/ingest writes to. Additive; existing DBs already have the table. **Head revision unchanged** (`e4f5a6b7c8d9`). |
| `.env` | Aligned `POSTGRES_USER` with the `DATABASE_URL` user (`postgres`) so host and Docker runs use one username. Consumed only by docker-compose; **no database or data was changed.** |
| `frontend/src/components/inspection/severityMeta.js` (new) + `SeverityBadge.jsx` + `FindingCard.jsx` | Move the shared `SEVERITY_META` map / `severityColor()` out of the component file so `eslint` (`react-refresh/only-export-components`) passes. Behaviour unchanged. |
| `tests/test_m16_e2e_postgres.py` (new) | Real end-to-end workflow proof against a **disposable PostgreSQL** (opt-in via `E2E_DATABASE_URL`; skipped otherwise). |

## Validation results (local)

| Check | Result |
|---|---|
| Python compile (`compileall`) | PASS |
| Backend tests (`pytest`) | 332 passed, 7 skipped (2 OCR + 5 opt-in PG E2E) |
| Disposable-PG migration idempotency (`upgrade head` ×2) | PASS — DB at `e4f5a6b7c8d9` = repo head; 2nd run no-op; 17 tables (matches `ai_process`) |
| Postgres-backed E2E workflow | 5 passed (register→login→run→execute→verify→persist→history/steps→IDOR 404→401) |
| Frontend tests (`vitest`) | 45 passed |
| Frontend build (`vite build`) | PASS |
| Frontend lint (`eslint`) | PASS (0 problems) |
| Docker build/runtime | **NOT validated locally** — Docker Engine not installed on this host. Validate in CI / a Docker host (files reviewed statically; see below). |

## Start & verify — host (no Docker)

```powershell
# 1. Configure (dedicated DB only; never an existing valuable DB)
Copy-Item .env.example .env   # edit DATABASE_URL, JWT_SECRET_KEY, CORS_ALLOW_ORIGINS

# 2. Install + migrate BEFORE startup (startup refuses to serve off-head)
python -m pip install -r requirements.txt
python -m alembic upgrade head

# 3. Run the API
python -m uvicorn main:app --host 127.0.0.1 --port 8000

# 4. Verify
Invoke-RestMethod http://localhost:8000/health         # liveness -> 200
Invoke-RestMethod http://localhost:8000/health/ready    # readiness -> 200 {status: ready}
```

Frontend (production bundle):

```powershell
Set-Location frontend
npm ci
$env:VITE_API_URL = "https://api.your-domain.example"   # browser-reachable API origin
npm run build                                           # emits dist/
```

## Start & verify — Docker Compose (run on a Docker host)

```bash
cp .env.example .env            # set POSTGRES_*, JWT_SECRET_KEY, CORS_ALLOW_ORIGINS, VITE_API_URL; leave DATABASE_URL blank
docker compose config --quiet   # validate compose
docker compose up --build -d    # postgres -> app (waits for DB, runs `alembic upgrade head`) -> frontend
docker compose ps
curl -fsS http://localhost:8000/health          # 200
curl -fsS http://localhost:8000/health/ready     # 200
curl -fsS http://localhost:5173/                 # frontend
docker compose restart app && docker compose ps  # restart check
```

## Migration / integration testing (always on a DISPOSABLE DB)

```bash
# Never point these at the configured .env database.
createdb -U <user> -h <host> ai_e2e_test_db
DATABASE_URL=postgresql+psycopg2://<user>:<pass>@<host>:5432/ai_e2e_test_db \
  python -m alembic upgrade head          # run twice -> 2nd is a no-op
E2E_DATABASE_URL=postgresql+psycopg2://<user>:<pass>@<host>:5432/ai_e2e_test_db \
  python -m pytest tests/test_m16_e2e_postgres.py -v
```

## Startup / recovery behaviour

- Startup validates config (hard-fail in production on missing `DATABASE_URL`/`JWT_SECRET_KEY`), connects to the DB, and **refuses to serve unless `alembic_version` equals the repo head** — a misconfigured/outdated schema fails loudly instead of serving broken traffic.
- `/health` (liveness) stays 200 while the process is up; `/health/ready` returns 503 when the DB or required config is unavailable so orchestrators gate traffic.
- Docker entrypoint applies migrations and **fails hard** on migration error (never serves against an incompatible schema).
- Backups / restore / PITR: see [BACKUP_RECOVERY.md](BACKUP_RECOVERY.md). A verified custom-format backup of the current database exists (see the incident report).
