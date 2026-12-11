# Production setup overview

This repository is deployment-platform independent. It uses FastAPI/Uvicorn,
PostgreSQL with SQLAlchemy and Alembic, an embedded Qdrant store, and a Vite
React frontend served by nginx. No cloud provider is selected or required by
these instructions.

## Architecture and startup

- Backend entrypoint: `main:app` in the repository-root `main.py`.
- Container startup: `entrypoint.sh` waits for PostgreSQL, runs
  `python -m alembic upgrade head`, then starts Uvicorn.
- Host startup: apply Alembic migrations explicitly before starting Uvicorn.
- Frontend: `frontend/src/main.jsx`; `npm run build` creates `frontend/dist`,
  served by nginx in the frontend image.
- Database: SQLAlchemy reads `DATABASE_URL`; Alembic reads the same variable.
  `.env` is ignored by Git; configure production secrets through the runtime's
  secret/environment mechanism.
- Authentication: JWT bearer tokens; production requires `JWT_SECRET_KEY`.
  Production also requires an explicit `CORS_ALLOW_ORIGINS` allow-list.
- LLM: the application router supports mock, local Ollama, OpenAI, or automatic
  fallback. OpenAI and Tavily keys are not globally required. Selecting OpenAI
  explicitly in production requires `OPENAI_API_KEY`.
- Retrieval: Qdrant runs embedded under `qdrant_data`; local embedding models
  use the Hugging Face cache. Compose persists both directories in volumes.
- Health: `/health` is liveness; `/health/ready` checks database connectivity
  and required configuration and returns 503 when not ready.

## Configure and run

1. Review [environment configuration](ENVIRONMENT_CONFIGURATION.md).
2. Set up a dedicated PostgreSQL database and apply migrations as described in
   [database setup](DATABASE_SETUP.md).
3. Use the [local production runbook](LOCAL_PRODUCTION_RUNBOOK.md) for either
   the Docker Compose stack or a host-based backend/frontend run.
4. Verify `/health` and `/health/ready` before directing traffic to the app.

## Production principles

- Keep `ENV=production`; set a unique, strong `JWT_SECRET_KEY` and explicit
  frontend origins. Do not rely on development defaults.
- Apply migrations before serving traffic. Do not use ORM `create_all` as a
  production schema-management mechanism.
- Keep PostgreSQL and vector/model data on persistent storage, with backups.
- Do not put backend secrets in `VITE_*` variables, frontend images, source
  control, or logs. `VITE_API_URL` is public browser configuration.
- Run behind a TLS-terminating reverse proxy and set `FORWARDED_ALLOW_IPS` only
  to trusted proxy addresses.
- The included Compose file is for a local production-like stack, not a
  production hosting recommendation. Choose a hosting platform only after
  reviewing this foundation.

## Known limitations

- Docker runtime validation depends on Docker Engine and Compose v2; if Docker
  is unavailable, image and service startup cannot be claimed as validated.
- Embedded Qdrant and model-cache persistence are local-volume assumptions.
  Multi-instance/shared-storage behavior must be evaluated before scaling.
- OCR requires the optional native Tesseract and Poppler tools; see
  `requirements-ocr.txt` and the teammate validation guide.
