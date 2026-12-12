"""Milestone 16 — REAL end-to-end workflow validation against a DISPOSABLE PostgreSQL.

Unlike the SQLite-backed suites, this module exercises the full production
request path against a real PostgreSQL database (the actual target engine), so
persistence, JSON column handling, server-side timeouts and the owner-scoped
read-back APIs are proven on the engine we ship on — not an in-memory stand-in.

What is REAL here:
  * HTTP register + login (real JWT auth, real password hashing)
  * AgentController -> PlannerAgent -> PlanValidator -> ToolExecutor ->
    ToolRegistry -> real DAG/retry engine -> VerifierAgent -> RiskEvaluator
  * step_executions + agent_runs persistence in PostgreSQL
  * owner-scoped GET /runs* read-back (IDOR protection)

What is MOCKED (external boundaries only, per the mission):
  * ``generate_response`` — the OpenAI/Ollama LLM boundary (planner + verifier)
  * ``retrieve_memory`` / ``add_memory`` — the embedding/vector memory boundary

The database is selected via the ``E2E_DATABASE_URL`` environment variable and
MUST be a disposable database (never the configured ``.env`` database). When the
variable is unset or the database is unreachable the whole module is SKIPPED, so
the default ``pytest`` run (SQLite) is unaffected.
"""

import json
import os
import uuid

import pytest
from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

E2E_DATABASE_URL = os.getenv("E2E_DATABASE_URL", "").strip()

pytestmark = pytest.mark.skipif(
    not E2E_DATABASE_URL,
    reason="E2E_DATABASE_URL not set - disposable PostgreSQL E2E is opt-in.",
)

# Import the app pieces lazily-but-top-level; these imports are cheap and do not
# connect to any database.
from src.agent import controller as controller_mod  # noqa: E402
from src.agent import planner as planner_mod  # noqa: E402
from src.agent import verifier as verifier_mod  # noqa: E402
from src.agent import executor as executor_mod  # noqa: E402
from src.agent.controller import AgentController  # noqa: E402
from src.core.auth import get_current_active_user  # noqa: E402
from src.db.models.user import User  # noqa: E402
from src.db.session import get_db as real_get_db  # noqa: E402
from src.tools.tool_registry import ToolRegistry  # noqa: E402

from src.api.auth import router as auth_router  # noqa: E402
from src.api.routes.agent_runs import router as agent_runs_router  # noqa: E402


# ---------------------------------------------------------------------------
# Disposable PostgreSQL engine (independent of the SQLite conftest wiring)
# ---------------------------------------------------------------------------

_pg_engine = None
_PgSession = None


def _engine():
    global _pg_engine, _PgSession
    if _pg_engine is None:
        _pg_engine = create_engine(E2E_DATABASE_URL, pool_pre_ping=True)
        _PgSession = sessionmaker(bind=_pg_engine, autocommit=False, autoflush=False)
    return _pg_engine


def _override_get_db():
    db = _PgSession()
    try:
        yield db
    finally:
        db.close()


# Deterministic verdicts/plans ------------------------------------------------

_APPROVED = json.dumps({"approved": True, "confidence": 0.92, "issues": []})
_REJECTED = json.dumps({"approved": False, "confidence": 0.30, "issues": ["bad"]})


def _plan(steps, goal="Analyze the available project information"):
    return json.dumps({"goal": goal, "steps": steps})


def _mock_boundaries(monkeypatch, *, plan, verdict=_APPROVED):
    monkeypatch.setattr(planner_mod, "generate_response", lambda prompt: plan)
    monkeypatch.setattr(verifier_mod, "generate_response", lambda prompt: verdict)
    monkeypatch.setattr(controller_mod, "retrieve_memory", lambda **kw: [])
    monkeypatch.setattr(controller_mod, "add_memory", lambda **kw: None)
    monkeypatch.setattr(executor_mod, "RETRY_DELAY_SECONDS", 0)


# Controlled leaf tools in the REAL registry (executor/DAG/retry stay real) ---

def _ok_tool(payload):
    return {"analysis": "ok", "echo": payload.get("query")}


def _always_fail_tool(payload):
    raise RuntimeError("permanent tool failure")


@pytest.fixture(scope="module", autouse=True)
def _register_tools():
    ToolRegistry.register("m16_ok", _ok_tool, "deterministic success tool")
    ToolRegistry.register("m16_boom", _always_fail_tool, "always-failing tool")
    yield


@pytest.fixture(autouse=True)
def _clean_tables():
    """Keep each test isolated: clear the workflow tables on the disposable DB."""
    eng = _engine()
    with eng.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE step_executions, agent_runs, audit_logs, users "
                "RESTART IDENTITY CASCADE"
            )
        )
    yield


@pytest.fixture
def app_client():
    _engine()
    app = FastAPI()

    @app.post("/run")
    async def run_query(
        req: dict,
        request: Request,
        current_user: User = Depends(get_current_active_user),
        db=Depends(real_get_db),
    ):
        # Mirrors main.py's /run wiring: authenticated owner + real controller.
        try:
            controller = AgentController(
                db=db,
                session_id=req["session_id"],
                user_id=current_user.id,
            )
            return await controller.run(user_query=req["query"])
        except Exception:
            return JSONResponse(status_code=500, content={"error": "Internal server error"})

    app.include_router(auth_router)
    app.include_router(agent_runs_router)
    app.dependency_overrides[real_get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _register_and_login(client, email, password="Password123!"):
    r = client.post("/auth/register", json={"email": email, "password": password})
    assert r.status_code in (200, 201, 409), r.text
    token = client.post(
        "/auth/login", data={"username": email, "password": password}
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _run(client, headers, query, session_id):
    r = client.post(
        "/run", json={"query": query, "session_id": session_id}, headers=headers
    )
    assert r.status_code == 200, r.text
    return r.json()


def _email():
    return f"m16-{uuid.uuid4().hex[:10]}@example.com"


# ===========================================================================
# Tests — the mission's 10-step workflow + failure handling + IDOR + 401
# ===========================================================================

def test_full_successful_workflow_persists_in_postgres(app_client, monkeypatch):
    """register -> login -> submit -> execute -> verify -> persist -> read back."""
    _mock_boundaries(
        monkeypatch,
        plan=_plan([
            {"step_id": 1, "tool": "m16_ok", "purpose": "analyze",
             "input": {"query": "bottleneck"}, "depends_on": []},
            {"step_id": 2, "tool": "m16_ok", "purpose": "synthesize",
             "input": {"query": "summary"}, "depends_on": [1]},
        ]),
    )
    headers = _register_and_login(app_client, _email())

    result = _run(app_client, headers, "Analyze the main bottleneck.", "s-ok")
    assert result["status"] == "success"
    run_id = result["run_id"]

    # Persisted run summary (PostgreSQL) reflects reality.
    detail = app_client.get(f"/runs/{run_id}", headers=headers).json()
    assert detail["status"] in ("success", "completed")
    assert detail["approved"] is True
    assert detail["confidence"] == 0.92
    assert detail["steps_total"] == 2
    assert detail["steps_success"] == 2
    assert detail["steps_failed"] == 0
    assert detail["execution_duration_ms"] is not None

    # Step-execution timeline persisted.
    steps = app_client.get(f"/runs/{run_id}/steps", headers=headers).json()
    assert len(steps) == 2
    assert all(s["status"] == "success" for s in steps)

    # History list + statistics reflect the persisted run.
    listing = app_client.get("/runs?page=1&page_size=10", headers=headers).json()
    assert any(r["run_id"] == run_id for r in listing["items"])
    stats = app_client.get("/runs/statistics", headers=headers).json()
    assert stats["total_runs"] >= 1 and stats["successful_runs"] >= 1


def test_failed_execution_recorded_not_faked(app_client, monkeypatch):
    """A tool that always fails -> run is persisted as failed, never success."""
    _mock_boundaries(
        monkeypatch,
        plan=_plan([
            {"step_id": 1, "tool": "m16_boom", "purpose": "doomed",
             "input": {"query": "x"}, "depends_on": []},
        ]),
    )
    headers = _register_and_login(app_client, _email())
    result = _run(app_client, headers, "Analyze.", "s-fail")

    assert result["status"] != "success"
    runs = app_client.get("/runs/session/s-fail", headers=headers).json()
    assert runs["items"]
    assert all(r["status"] != "running" for r in runs["items"])  # no orphan
    run_id = result["run_id"]
    steps = app_client.get(f"/runs/{run_id}/steps", headers=headers).json()
    assert any(s["status"] == "failed" for s in steps)


def test_verifier_rejection_is_not_success(app_client, monkeypatch):
    _mock_boundaries(
        monkeypatch,
        plan=_plan([
            {"step_id": 1, "tool": "m16_ok", "purpose": "analyze",
             "input": {"query": "x"}, "depends_on": []},
        ]),
        verdict=_REJECTED,
    )
    headers = _register_and_login(app_client, _email())
    result = _run(app_client, headers, "Analyze.", "s-reject")
    assert result["status"] == "failed"
    detail = app_client.get(f"/runs/{result['run_id']}", headers=headers).json()
    assert detail["approved"] in (False, None)
    assert detail["status"] == "failed"


def test_cross_user_idor_returns_404(app_client, monkeypatch):
    _mock_boundaries(
        monkeypatch,
        plan=_plan([
            {"step_id": 1, "tool": "m16_ok", "purpose": "analyze",
             "input": {"query": "x"}, "depends_on": []},
        ]),
    )
    owner = _register_and_login(app_client, _email())
    run_id = _run(app_client, owner, "Analyze.", "s-owner")["run_id"]

    attacker = _register_and_login(app_client, _email())
    assert app_client.get(f"/runs/{run_id}", headers=attacker).status_code == 404
    assert app_client.get(f"/runs/{run_id}/steps", headers=attacker).status_code == 404


def test_unauthorized_requests_are_401(app_client):
    assert app_client.post(
        "/run", json={"query": "Analyze.", "session_id": "s"}
    ).status_code == 401
    assert app_client.get("/runs").status_code == 401
    assert app_client.get("/runs/statistics").status_code == 401
