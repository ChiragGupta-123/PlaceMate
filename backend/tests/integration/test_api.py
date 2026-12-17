# filepath: backend/tests/integration/test_api.py
"""
Step 8.3 integration tests: FastAPI REST endpoints end-to-end with
TestClient, isolated tmp_path SQLite DB, MemorySaver LangGraph, FakeSandbox,
and FakeLLM (100% offline).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterator

import pytest
from fastapi.testclient import TestClient

from app.api.deps import LangGraphRunner, get_db, reset_api_state, set_graph_runner
from app.core.config import Settings
from app.core.database import (
    create_db_engine,
    create_session_factory,
    init_db,
)
from app.graph.workflow import build_interview_graph
from app.main import create_app
from app.rubrics.sde import RUBRIC_CATEGORIES
from app.services import problem_bank
from app.services.assessor_service import (
    AssessorService,
    reset_assessor_service,
    set_assessor_service,
)
from app.services.debater_service import (
    DebaterService,
    reset_debater_service,
    set_debater_service,
)
from app.services.execution_service import ExecutionService, set_execution_service
from app.services.question_service import (
    QuestionService,
    reset_question_service,
    set_question_service,
)
from app.tools.fake_llm import FakeLLM
from app.tools.fake_sandbox import FakeSandbox

GOOD_CODE = (
    "def two_sum(nums, target):\n"
    "    seen = {}\n"
    "    for i, num in enumerate(nums):\n"
    "        if target - num in seen:\n"
    "            return [seen[target - num], i]\n"
    "        seen[num] = i\n"
    "    return []\n"
)


@pytest.fixture()
def api_client(tmp_path: Path) -> Iterator[TestClient]:
    reset_api_state()
    reset_question_service()
    reset_debater_service()
    reset_assessor_service()
    set_execution_service(None)

    cfg = Settings(
        _env_file=None,
        question_source="llm",
        llm_provider="fake",
        sandbox_provider="fake",
        checkpointer_backend="memory",
        database_url=f"sqlite:///{(tmp_path / 'api_test.db').as_posix()}",
    )

    engine = create_db_engine(cfg.database_url)
    init_db(engine)
    SessionFactory = create_session_factory(engine)

    def _override_db() -> Iterator[Any]:
        db = SessionFactory()
        try:
            yield db
        finally:
            db.close()

    q_llm = FakeLLM(
        responses=[
            {"question": "Intro question?", "question_type": "behavioral", "topic": "bg", "difficulty": "medium", "problem_id": None},
            *[{"question": f"Tech {i}?", "question_type": "technical", "topic": f"t{i}", "difficulty": "medium", "problem_id": None} for i in range(4)],
            {"question": "Solve two_sum.", "question_type": "coding", "topic": "arrays", "difficulty": "medium", "problem_id": "two_sum"},
            {"question": "Solve valid_parentheses.", "question_type": "coding", "topic": "stack", "difficulty": "medium", "problem_id": "valid_parentheses"},
        ]
    )
    d_llm = FakeLLM(
        responses=[
            {
                "challenge": "What is the time complexity?",
                "complexity_analysis": "O(n) hash map solution.",
                "detected_time_complexity": "O(n)",
                "detected_space_complexity": "O(n)",
            }
        ]
    )
    a_llm = FakeLLM(
        responses=[
            {
                "category_ratings": {cat: 8.5 for cat in RUBRIC_CATEGORIES},
                "strengths": ["Clean O(n) solution"],
                "weaknesses": ["None noted"],
                "summary": "Solid interview.",
            }
        ]
    )

    set_question_service(QuestionService(llm=q_llm, settings=cfg, problem_bank=problem_bank))
    set_debater_service(DebaterService(llm=d_llm, settings=cfg, problem_bank=problem_bank))
    set_assessor_service(AssessorService(llm=a_llm, settings=cfg))
    set_execution_service(ExecutionService(provider=FakeSandbox(scenarios=["pass"]), settings=cfg))
    set_graph_runner(LangGraphRunner(build_interview_graph(checkpointer_backend="memory")))

    app = create_app(settings=Settings(_env_file=None, question_source="mock"))
    app.dependency_overrides[get_db] = _override_db

    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
        reset_api_state()
        reset_question_service()
        reset_debater_service()
        reset_assessor_service()
        set_execution_service(None)


def test_health_endpoint(api_client: TestClient) -> None:
    resp = api_client.get("/api/v1/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_unknown_session_returns_404(api_client: TestClient) -> None:
    assert api_client.get("/api/v1/interviews/missing").status_code == 404
    assert (
        api_client.post("/api/v1/interviews/missing/respond", json={"answer": "hi"}).status_code
        == 404
    )
    assert (
        api_client.post("/api/v1/interviews/missing/code", json={"code": "x=1"}).status_code
        == 404
    )
    assert api_client.get("/api/v1/interviews/missing/report").status_code == 404


def test_full_interview_http_flow_and_no_secret_leakage(api_client: TestClient) -> None:
    start_resp = api_client.post(
        "/api/v1/interviews",
        json={
            "candidate_name": "Ada",
            "target_company": "Acme",
            "target_role": "Backend Engineer",
            "interview_mode": "standard",
            "difficulty": "medium",
        },
    )
    assert start_resp.status_code == 201
    start_data = start_resp.json()
    sid = start_data["session_id"]
    assert start_data["interview_phase"] == "intro"
    assert start_data["current_question"] == "Intro question?"

    # Reject code submission during intro and report before completion.
    assert (
        api_client.post(f"/api/v1/interviews/{sid}/code", json={"code": GOOD_CODE}).status_code
        == 409
    )
    assert api_client.get(f"/api/v1/interviews/{sid}/report").status_code == 409

    # Advance through intro + 4 technical turns -> coding phase.
    state_data = start_data
    for _ in range(5):
        r = api_client.post(
            f"/api/v1/interviews/{sid}/respond",
            json={"answer": "Here is my technical answer."},
        )
        assert r.status_code == 200
        state_data = r.json()

    assert state_data["interview_phase"] == "coding"
    assert state_data["problem"]["id"] == "two_sum"
    coding_blob = json.dumps(state_data).lower()
    assert "hidden_tests" not in coding_blob
    assert "perf_test" not in coding_blob
    assert "system_prompt" not in coding_blob

    # Submit code -> executes via FakeSandbox and triggers debater follow-up.
    code_resp = api_client.post(
        f"/api/v1/interviews/{sid}/code",
        json={"code": GOOD_CODE, "language": "python"},
    )
    assert code_resp.status_code == 200
    code_data = code_resp.json()
    assert code_data["execution_result"]["status"] == "passed"
    assert code_data["current_question_type"] == "follow_up"

    # Answer remaining turns until complete.
    cur = api_client.get(f"/api/v1/interviews/{sid}").json()
    while not cur["is_complete"]:
        cur = api_client.post(
            f"/api/v1/interviews/{sid}/respond",
            json={"answer": "O(n) time and space."},
        ).json()

    assert cur["interview_phase"] == "complete"

    # Cannot respond after completion.
    assert (
        api_client.post(
            f"/api/v1/interviews/{sid}/respond", json={"answer": "too late"}
        ).status_code
        == 409
    )

    # Fetch finalized report and verify no rubric weights or hidden tests leaked.
    report_resp = api_client.get(f"/api/v1/interviews/{sid}/report")
    assert report_resp.status_code == 200
    report_data = report_resp.json()
    assert report_data["session_id"] == sid
    assert report_data["total_score"] == pytest.approx(85.0)
    assert report_data["verdict"] == "strong_hire"
    assert "max_score" not in report_data
    assert "rubric_weights" not in json.dumps(report_data).lower()
    assert "untrusted data" not in json.dumps(report_data).lower()
