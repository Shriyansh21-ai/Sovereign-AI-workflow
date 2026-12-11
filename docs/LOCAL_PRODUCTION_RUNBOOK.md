# Local production-like runbook

This runbook uses the repository's Docker Compose stack. It does not select or
deploy to a cloud provider.

## Prerequisites

- Docker Engine with Docker Compose v2.
- Python 3.13 for host-based backend operation.
- Node.js 22 and npm for host-based frontend operation.
- A dedicated PostgreSQL database if not using Compose.
- Tesseract and Poppler only for scanned-document OCR.

## Docker Compose

From the repository root:

```powershell
Copy-Item .env.example .env
```

Edit `.env`: set `POSTGRES_DB`, `POSTGRES_USER`, and a strong URL-safe
`POSTGRES_PASSWORD`; keep `DATABASE_URL` blank for Compose, set
`VITE_API_URL=http://localhost:8000`, and set a local `JWT_SECRET_KEY` if you
want tokens to survive backend restarts. Do not commit `.env`.

Validate the Compose configuration and start all services:

```powershell
docker compose config --quiet
docker compose up --build -d
docker compose ps
```

Services:

- PostgreSQL/pgvector: loopback port `POSTGRES_PORT` (default 5432).
- FastAPI: port 8000. Entrypoint waits for PostgreSQL, applies migrations, and
  starts Uvicorn.
- Frontend/nginx: host port 5173.

Check endpoints:

```powershell
Invoke-RestMethod http://localhost:8000/health
Invoke-RestMethod http://localhost:8000/health/ready
Invoke-WebRequest http://localhost:5173/
```

`/health` is liveness; `/health/ready` must report ready and HTTP 200 before
traffic is sent to the backend. Compose's backend healthcheck currently uses
the liveness endpoint; use readiness separately when validating dependencies.

Inspect logs and restart a service:

```powershell
docker compose logs --tail 100 app
docker compose restart app
docker compose ps
```

To stop services while retaining named database, Qdrant, and model-cache
volumes:

```powershell
docker compose down
```

Do not add `--volumes`/`-v` when data must be retained.

## Host-based startup

Create and activate a virtual environment, install backend dependencies, and
configure a dedicated PostgreSQL `DATABASE_URL`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env`, then apply migrations before starting the API:

```powershell
python -m alembic upgrade head
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

In another PowerShell window:

```powershell
Set-Location frontend
npm ci
$env:VITE_API_URL = "http://127.0.0.1:8000"
npm run dev
```

The Vite development server prints its frontend address (normally
`http://localhost:5173`). For a production frontend bundle, provide
`VITE_API_URL` at build time:

```powershell
$env:VITE_API_URL = "https://api.example.invalid"
npm ci
npm run build
```

Build the static frontend Docker image with the same public build argument:

```powershell
docker build --build-arg VITE_API_URL=https://api.example.invalid -t ai-process-bottleneck-frontend ./frontend
```

The `.invalid` hostname above is a documentation placeholder; replace it with
the actual API origin. Do not embed credentials or private keys in the URL.

## Troubleshooting

| Symptom | Checks |
|---|---|
| Alembic says `DATABASE_URL` is required | Set the URL in the current environment or repository-root `.env`; verify it targets the intended dedicated database. |
| Compose PostgreSQL is unhealthy | Check `POSTGRES_*` values and port conflicts with `docker compose logs postgres`; use a URL-safe password. |
| App waits then exits | Check PostgreSQL health, `DATABASE_URL`, and `docker compose logs app`; entrypoint does not suppress migration failures. |
| `/health` works but readiness is 503 | Check database connectivity and required configuration; inspect backend logs without printing environment values. |
| Browser cannot reach API | Set browser-reachable `VITE_API_URL` and include the frontend origin in production `CORS_ALLOW_ORIGINS`. Never use the Compose service name as the browser API host. |
| JWTs stop working after restart in development | Set a local `JWT_SECRET_KEY`; without it, the development signing key is intentionally ephemeral. |
| Ollama/OpenAI unavailable | Confirm `LLM_PROVIDER`, provider reachability, and provider-specific key needs. Optional providers do not need credentials unless explicitly selected. |
| OCR unavailable | Install optional packages from `requirements-ocr.txt` and the Tesseract/Poppler binaries; ordinary text-PDF support does not require OCR. |
| Qdrant local store is locked | Stop other processes using the same `qdrant_data` directory before starting another backend instance. |

For database backups, restoration, and recovery, see
[BACKUP_RECOVERY.md](BACKUP_RECOVERY.md).
