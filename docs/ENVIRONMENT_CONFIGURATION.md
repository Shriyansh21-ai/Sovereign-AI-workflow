# Environment configuration

Copy `.env.example` to `.env` for local work. `.env` is Git-ignored. The
template contains blank values or clearly marked placeholders, never usable
credentials. Never copy backend secrets into `frontend/.env` or any `VITE_*`
variable; Vite values are public in the browser bundle.

Generate secrets locally, for example:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Store generated values only in `.env` for local use or in the selected runtime's
secret store. In production, set `ENV=production`.

## Required configuration

| Variable | Required when | Notes |
|---|---|---|
| `DATABASE_URL` | Backend startup / Alembic | SQLAlchemy URL; URL-encode reserved characters in credentials. |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Local Compose PostgreSQL | Compose database initialization. Use a URL-safe password because Compose constructs the backend URL from these values. |
| `JWT_SECRET_KEY` | Production | Strong, unique signing key. Never reuse the development or test value. |
| `CORS_ALLOW_ORIGINS` | Production | Comma-separated explicit origin(s); wildcard is rejected in production. |
| `OPENAI_API_KEY` | Production only when `LLM_PROVIDER=openai` | Optional for mock, Ollama, and automatic fallback modes. |
| `VITE_API_URL` | Frontend build when API is not same-origin | Public base URL the browser uses for FastAPI. Use a reverse-proxy-relative deployment only if the proxy routes API requests. |

## Optional configuration

| Variable(s) | Purpose / default |
|---|---|
| `LLM_PROVIDER` | `mock`, `ollama`, `openai`, or `auto`; unset behaves as `auto`. |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_TEMPERATURE` | OpenAI provider; missing key is safe unless OpenAI is explicitly selected. |
| `OLLAMA_MODEL`, `OLLAMA_BASE_URL`, `OLLAMA_TEMPERATURE`, `LLM_TIMEOUT_SECONDS` | Local Ollama provider and request timeout. Ollama failure is reported as a degraded provider result rather than a startup requirement. |
| `TAVILY_API_KEY` | Enables the web-search tool; without it that tool reports unavailable. |
| `EMBEDDINGS_PROVIDER`, `RAG_SIMILARITY_THRESHOLD` | Embedding backend and retrieval threshold. |
| `DEFAULT_PROVIDER`, `OPENAI_ENABLED` | Legacy GenAI path only; not the primary `LLM_PROVIDER` router. |
| `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES` | JWT algorithm and token lifetime (defaults: `HS256`, 60 minutes). |
| `RATE_LIMIT_ENABLED`, `AUTH_RATE_LIMIT`, `RUN_RATE_LIMIT` | Rate-limit behavior and limits. Keep enabled outside tests. |
| `CORS_ALLOW_ORIGINS` | Development default is `*`; production must provide explicit origins. |
| `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_TIMEOUT`, `DB_POOL_RECYCLE`, `DB_STATEMENT_TIMEOUT_MS` | SQLAlchemy pool and PostgreSQL query-timeout tuning. |
| `LOG_LEVEL` | Application log level; defaults to `INFO`. |
| `APP_HOST`, `APP_PORT`, `WEB_CONCURRENCY`, `DB_WAIT_TIMEOUT`, `RUN_MIGRATIONS` | Entrypoint/runtime controls. Keep one worker per container by default. |
| `FORWARDED_ALLOW_IPS` | Trusted proxy peers; defaults to loopback. |
| `MAX_REQUEST_BYTES`, `UPLOAD_MAX_REQUEST_BYTES`, `UPLOAD_PATH_PREFIXES` | Request limits; defaults are 1 MiB generally and 20 MiB for upload paths. |
| `DOCUMENT_MAX_BYTES`, `DOCUMENT_OCR_DPI`, `DOCUMENT_OCR_LANG`, `DOCUMENT_PREVIEW_CHARS`, `DOCUMENT_TEXT_MIN_CHARS` | Document extraction/OCR limits and behavior. Defaults: 20 MiB, 200 DPI, `eng`, 500 preview chars, 20 text chars. |
| `TOOL_TIMEOUT_SECONDS`, `EXECUTION_TIMEOUT_SECONDS`, `MAX_PLAN_STEPS`, `MAX_PARALLEL_STEPS` | Agent execution safety limits. |
| `POSTGRES_PORT` | Local Compose host-side PostgreSQL port; defaults to `5432` and remains bound to loopback. |

## Development-only values and behavior

- `ENV=dev` is the default when `ENV`/`ENVIRONMENT` is unset. `ENVIRONMENT` is
  accepted as a backward-compatible alias.
- Development CORS defaults to `*`; do not use that as a production allow-list.
- Without `JWT_SECRET_KEY`, development uses an ephemeral process-local key.
  Existing development tokens become invalid after a backend restart. Set a
  local key to retain tokens between restarts.
- `LLM_PROVIDER=mock` is useful for deterministic, offline tests and demos.
- `RATE_LIMIT_ENABLED=false` is suitable only for controlled tests.
- `RUN_MIGRATIONS=0` is for operators who apply migrations separately; it must
  not be used unless deployment orchestration guarantees migrations first.

## Secret and logging checks

- `.env` is ignored by `.gitignore`; `.env.example` is tracked and contains only
  blank/placeholder values.
- Alembic no longer has a credential-bearing fallback URL; it fails clearly if
  `DATABASE_URL` is unavailable.
- Configuration logs report presence/status only, not secret values.
- Never share `.env` output, environment dumps, or connection strings in issue
  reports.
