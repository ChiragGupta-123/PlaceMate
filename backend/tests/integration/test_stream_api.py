# filepath: backend/tests/integration/test_stream_api.py
"""
Phase 9 integration tests: FastAPI SSE endpoints (/stream/respond and
/stream/code) with TestClient, SQLite DB, MemorySaver LangGraph, FakeSandbox,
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
from app.core.database import create_db_engine, create_session_factory, init_db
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


def _decode_sse(body: str) -> list[tuple[str, dict[str, Any]]]:
    events: list[tuple[str, dict[str, Any]]] = []
    for block in body.strip().split("\n\n"):
        if not block.strip():
            continue
        ev = ""
        payload: dict[str, Any] = {}
        for line in block.splitlines():
            if line.startswith("event: "):
                ev = line[len("event: ") :]
            elif line.startswith("data: "):
                payload = json.loads(line[len("data: ") :])
        if ev:
            events.append((ev, payload))
    return events


@pytest.fixture()
def stream_client(tmp_path: Path) -> Iterator[TestClient]:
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
        database_url=f"sqlite:///{(tmp_path / 'stream_api.db').as_posix()}",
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
            {"question": "Intro?", "question_type": "behavioral", "topic": "bg", "difficulty": "medium", "problem_id": None},
            *[{"question": f"Tech {i}?", "question_type": "technical", "topic": f"t{i}", "difficulty": "medium", "problem_id": None} for i in range(4)],
            {"question": "Solve two_sum.", "question_type": "coding", "topic": "arrays", "difficulty": "medium", "problem_id": "two_sum"},
            {"question": "Solve valid_parentheses.", "question_type": "coding", "topic": "stack", "difficulty": "medium", "problem_id": "valid_parentheses"},
        ]
    )
    d_llm = FakeLLM(
        responses=[
            {
                "challenge": "Explain time complexity.",
                "complexity_analysis": "O(n) solution.",
                "detected_time_complexity": "O(n)",
                "detected_space_complexity": "O(n)",
            }
        ]
    )
    a_llm = FakeLLM(
        responses=[
            {
                "category_ratings": {cat: 9.0 for cat in RUBRIC_CATEGORIES},
                "strengths": ["Optimal O(n)"],
                "weaknesses": [],
                "summary": "Strong hire.",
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


def test_stream_endpoints_404_and_409_guards(stream_client: TestClient) -> None:
    assert (
        stream_client.post(
            "/api/v1/interviews/missing/stream/respond",
            json={"answer": "hi"},
        ).status_code
        == 404
    )
    assert (
        stream_client.post(
            "/api/v1/interviews/missing/stream/code",
            json={"code": GOOD_CODE},
        ).status_code
        == 404
    )

    sid = stream_client.post(
        "/api/v1/interviews",
        json={
            "candidate_name": "Ada",
            "target_company": "Acme",
            "target_role": "SWE",
        },
    ).json()["session_id"]

    assert (
        stream_client.post(
            f"/api/v1/interviews/{sid}/stream/code",
            json={"code": GOOD_CODE},
        ).status_code
        == 409
    )


def test_full_streaming_interview_and_report_persistence(
    stream_client: TestClient,
) -> None:
    sid = stream_client.post(
        "/api/v1/interviews",
        json={
            "candidate_name": "Ada",
            "target_company": "Acme",
            "target_role": "Backend",
        },
    ).json()["session_id"]

    # Stream intro + 4 technical answers -> reaches coding phase.
    last_events: list[tuple[str, dict[str, Any]]] = []
    for _ in range(5):
        resp = stream_client.post(
            f"/api/v1/interviews/{sid}/stream/respond",
            json={"answer": "Technical explanation."},
        )
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/event-stream")
        last_events = _decode_sse(resp.text)
        assert last_events[-1][0] == "done"

    names = [n for n, _ in last_events]
    assert "question" in names
    assert "state" in names
    q_ev = dict(last_events)["question"]
    assert q_ev["interview_phase"] == "coding"
    assert q_ev["problem"]["id"] == "two_sum"

    # Stream code submission -> execution + follow_up + state + done.
    code_resp = stream_client.post(
        f"/api/v1/interviews/{sid}/stream/code",
        json={"code": GOOD_CODE, "language": "python"},
    )
    assert code_resp.status_code == 200
    code_events = _decode_sse(code_resp.text)
    assert [n for n, _ in code_events] == ["execution", "follow_up", "state", "done"]
    assert code_events[0][1]["execution_result"]["status"] == "passed"
    assert code_events[1][1]["current_question"] == "Explain time complexity."

    # Stream remaining turns until report_ready.
    is_complete = False
    while not is_complete:
        r = stream_client.post(
            f"/api/v1/interviews/{sid}/stream/respond",
            json={"answer": "O(n) time and space."},
        )
        assert r.status_code == 200
        evs = _decode_sse(r.text)
        is_complete = evs[-1][1]["is_complete"]

    assert any(n == "report_ready" for n, _ in evs)

    # Persisted report available via GET /report without rubric weights.
    report = stream_client.get(f"/api/v1/interviews/{sid}/report")
    assert report.status_code == 200
    assert report.json()["total_score"] == pytest.approx(90.0)
    assert "max_score" not in report.json()
