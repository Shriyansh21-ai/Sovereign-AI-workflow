# PostgreSQL and migrations

## Prerequisites and isolation

Use PostgreSQL 15 for parity with the included Compose and CI services. The
Compose image includes pgvector; the application also uses a local embedded
Qdrant store, which is separate from PostgreSQL.

Create a dedicated database for this application. Do not point setup, test, or
migration commands at a production or otherwise valuable database. The commands
below require the operator to provide their own connection details without
printing them.

Set `DATABASE_URL` in the process environment or `.env`; the same URL is used
by SQLAlchemy and Alembic. Percent-encode reserved characters in URL credentials.
Alembic intentionally has no hardcoded URL fallback.

## Initialize or upgrade

From the repository root, with the intended dedicated database configured:

```powershell
python -m alembic current
python -m alembic upgrade head
python -m alembic current
```

For a fresh disposable database, run `upgrade head` twice to check that the
second run is a no-op. Do not run `downgrade base` against a database containing
data; downgrades may remove schema objects.

The container entrypoint waits for PostgreSQL and applies `upgrade head` before
starting Uvicorn (`RUN_MIGRATIONS=1`). Host-based startup requires the operator
to apply the migration first. Startup checks both database connectivity and
that `alembic_version` matches the repository head; a missing/outdated schema
fails with an actionable error rather than serving traffic. If PostgreSQL is
unavailable, the container entrypoint fails after `DB_WAIT_TIMEOUT`; direct
application startup fails its database connectivity check. Errors are not
converted into successful startup.

## Schema and legacy GenAI models

The migration chain is the authoritative schema setup. The initial migration
creates the registered application metadata; later migrations add agent-run
fields, indexes, user ownership, and the missing legacy tables needed by active
routes.

Audit of the six legacy memory/job models:

| Table | Current use | Migration status |
|---|---|---|
| `genai_memory` | Used by the legacy GenAI engine/stream workflow | Created by migration `e4f5a6b7c8d9`. |
| `genai_sessions` | Used by the agent-job session manager | Created by migration `e4f5a6b7c8d9`. |
| `genai_task_logs` | Used by the agent-job routes | Included in the initial registered model schema. |
| `chat_memory` | Used by the chat/RAG service | Included in the initial registered model schema. |
| `agent_memory` | No current runtime imports or active route references found | No migration added. |
| `agent_jobs` | Model/service exists, but its API router is not mounted in `main.py` | No migration added. |

The two active missing tables were added in a small idempotent migration, not a
schema rewrite. The unused model definitions remain untouched.

## Pooling, transactions, and checks

SQLAlchemy uses `pool_pre_ping=True`, pool size 10, overflow 20, timeout 30
seconds, and 30-minute recycling by default. PostgreSQL connections also use a
30-second server-side statement timeout. Override with `DB_POOL_*` and
`DB_STATEMENT_TIMEOUT_MS` only after sizing for the database and total number of
application processes.

Request database dependencies close sessions after each request. Write
endpoints/services manage commits and rollbacks at their transaction boundary;
for example, agent execution rolls back when processing fails. `/health/ready`
executes `SELECT 1` and returns HTTP 503 when the database is unavailable. It
does not expose a connection string or database exception to clients.

For a non-destructive connectivity check after migrations:

```powershell
python -c "from sqlalchemy import create_engine, text; from src.db.session import engine; c=engine.connect(); print(c.execute(text('SELECT 1')).scalar()); c.close()"
```

Use the test suite or a newly created disposable database to validate schema
changes. Never use your real database for migration idempotency checks.
