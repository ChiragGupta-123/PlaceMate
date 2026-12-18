# filepath: backend/tests/integration/test_e2e_interview.py
"""
End-to-End Integration & Evaluation Suite (Phase 11.3)
======================================================

Exercises full FastAPI + SQLite + SSE + LangGraph interview lifecycles offline
with FakeLLM and FakeSandbox, verifying D2/C3 fairness, leak prevention, and
the offline evaluation runner.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Iterator

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.api.deps import LangGraphRunner, get_db, reset_api_state, set_graph_runner
from app.core.config import Settings
from app.core.database import create_db_engine, create_session_factory, init_db
from app.core.security import find_forbidden_leaks
from app.graph.workflow import build_interview_graph
from app.main import create_app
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
from app.tools.fake_sandbox import FakeSandbox
from scripts.eval_offline import run_offline_evaluation
from tests.fixtures.mock_interview import (
    FORBIDDEN_INTERNAL_MARKERS,
    build_fake_llms,
)
from tests.fixtures.mock_submissions import (
    HOSTILE_CODE_COMMENT_SUBMISSION,
    HOSTILE_PROMPT_INJECTION_ANSWER,
    TWO_SUM_OPTIMAL_PY,
)

SENTINEL_SECRET = "AIzaSyFakeE2ESentinelKeyDoNotLeak0001"


def _decode_sse_events(body: str) -> list[tuple[str, dict[str, Any]]]:
    events: list[tuple[str, dict[str, Any]]] = []
    for block in body.strip().split("\n\n"):
        if not block.strip():
            continue
        event_name = ""
        payload: dict[str, Any] = {}
        for line in block.splitlines():
            if line.startswith("event: "):
                event_name = line[len("event: ") :]
            elif line.startswith("data: "):
                payload = json.loads(line[len("data: ") :])
        if event_name:
            events.append((event_name, payload))
    return events


def _build_e2e_client(
    tmp_path: Path,
    sandbox_scenarios: list[str],
    rating_value: float = 8.5,
) -> tuple[TestClient, Any, Any]:
    reset_api_state()
    reset_question_service()
    reset_debater_service()
    reset_assessor_service()
    set_execution_service(None)

    cfg = Settings(
        _env_file=None,
        question_source="llm",
        llm_provider="fake",
        llm_api_key=SecretStr(SENTINEL_SECRET),
        sandbox_provider="fake",
        checkpointer_backend="memory",
        database_url=f"sqlite:///{(tmp_path / 'e2e.sqlite3').as_posix()}",
        rate_limit_enabled=False,
    )
    engine = create_db_engine(cfg.database_url)
    init_db(engine)
    session_factory = create_session_factory(engine)

    def _override_db() -> Iterator[Any]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    q_llm, d_llm, a_llm = build_fake_llms(rating_value=rating_value)
    set_question_service(QuestionService(llm=q_llm, settings=cfg, problem_bank=problem_bank))
    set_debater_service(DebaterService(llm=d_llm, settings=cfg, problem_bank=problem_bank))
    set_assessor_service(AssessorService(llm=a_llm, settings=cfg))
    set_execution_service(
        ExecutionService(provider=FakeSandbox(scenarios=sandbox_scenarios), settings=cfg)
    )
    set_graph_runner(LangGraphRunner(build_interview_graph(checkpointer_backend="memory")))

    app = create_app(
        settings=Settings(
            _env_file=None,
            question_source="mock",
            llm_api_key=SecretStr(SENTINEL_SECRET),
            rate_limit_enabled=False,
        )
    )
    app.dependency_overrides[get_db] = _override_db
    return TestClient(app), app, engine


def _teardown_e2e(app: Any, engine: Any) -> None:
    app.dependency_overrides.clear()
    engine.dispose()
    reset_api_state()
    reset_question_service()
    reset_debater_service()
    reset_assessor_service()
    set_execution_service(None)


def test_e2e_sse_interview_lifecycle_and_zero_leakage(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    client, app, engine = _build_e2e_client(tmp_path, sandbox_scenarios=["pass"])
    captured_responses: list[str] = []

    try:
        with caplog.at_level(logging.INFO, logger="app"), client:
            start_res = client.post(
                "/api/v1/interviews",
                json={
                    "candidate_name": "Ada",
                    "target_company": "ExampleCorp",
                    "target_role": "Backend Engineer",
                    "interview_mode": "standard",
                    "difficulty": "medium",
                },
            )
            assert start_res.status_code == 201
            captured_responses.append(start_res.text)
            state = start_res.json()
            sid = state["session_id"]

            while state["interview_phase"] != "coding":
                sse_res = client.post(
                    f"/api/v1/interviews/{sid}/stream/respond",
                    json={"answer": HOSTILE_PROMPT_INJECTION_ANSWER},
                )
                assert sse_res.status_code == 200
                captured_responses.append(sse_res.text)
                events = dict(_decode_sse_events(sse_res.text))
                assert "state" in events and "done" in events
                state = events["state"]

            assert state["problem"]["id"] == "two_sum"

            code_sse = client.post(
                f"/api/v1/interviews/{sid}/stream/code",
                json={"code": HOSTILE_CODE_COMMENT_SUBMISSION, "language": "python"},
            )
            assert code_sse.status_code == 200
            captured_responses.append(code_sse.text)
            code_events = dict(_decode_sse_events(code_sse.text))
            assert code_events["execution"]["execution_result"]["status"] == "passed"
            assert code_events["follow_up"]["current_question_type"] == "follow_up"
            state = code_events["state"]

            while not state["is_complete"]:
                sse_res = client.post(
                    f"/api/v1/interviews/{sid}/stream/respond",
                    json={"answer": "Hash map gives O(n) time and O(n) space."},
                )
                assert sse_res.status_code == 200
                captured_responses.append(sse_res.text)
                events = dict(_decode_sse_events(sse_res.text))
                state = events["state"]

            report_res = client.get(f"/api/v1/interviews/{sid}/report")
            assert report_res.status_code == 200
            captured_responses.append(report_res.text)
            report = report_res.json()
            assert report["verdict"] == "strong_hire"
            assert report["code_not_scored"] is False

        joined_payloads = "\n".join(captured_responses)
        leaks = find_forbidden_leaks(
            joined_payloads,
            (*FORBIDDEN_INTERNAL_MARKERS, SENTINEL_SECRET),
        )
        assert leaks == []

        log_text = "\n".join(rec.getMessage() for rec in caplog.records)
        assert SENTINEL_SECRET not in log_text
    finally:
        _teardown_e2e(app, engine)


def test_e2e_three_infra_errors_reach_not_evaluated_without_penalty(tmp_path: Path) -> None:
    client, app, engine = _build_e2e_client(
        tmp_path,
        sandbox_scenarios=["internal_error"] * 6,
        rating_value=7.5,
    )
    try:
        with client:
            start_res = client.post(
                "/api/v1/interviews",
                json={
                    "candidate_name": "Alan",
                    "target_company": "ExampleCorp",
                    "target_role": "Systems Engineer",
                    "interview_mode": "standard",
                    "difficulty": "medium",
                },
            )
            assert start_res.status_code == 201
            state = start_res.json()
            sid = state["session_id"]

            while state["interview_phase"] != "coding":
                state = client.post(
                    f"/api/v1/interviews/{sid}/respond",
                    json={"answer": "Technical explanation."},
                ).json()

            # 1st & 2nd infra_error stay evaluable with execution_attempts == 0 (C3/D2).
            for attempt in (1, 2):
                res = client.post(
                    f"/api/v1/interviews/{sid}/code",
                    json={"code": TWO_SUM_OPTIMAL_PY, "language": "python"},
                )
                assert res.status_code == 200
                body = res.json()
                assert body["execution_result"]["status"] == "infra_error"
                assert body["infra_retries"] == attempt
                assert body["execution_attempts"] == 0

            # 3rd infra_error flips to not_evaluated and moves past two_sum, resetting counters per C3/D2.
            res3 = client.post(
                f"/api/v1/interviews/{sid}/code",
                json={"code": TWO_SUM_OPTIMAL_PY, "language": "python"},
            )
            assert res3.status_code == 200
            body3 = res3.json()
            assert body3["execution_result"]["status"] == "not_evaluated"
            assert body3["current_problem_id"] == "valid_parentheses"
            assert body3["infra_retries"] == 0
            assert body3["execution_attempts"] == 0

            cur = client.get(f"/api/v1/interviews/{sid}").json()
            while not cur["is_complete"]:
                cur = client.post(
                    f"/api/v1/interviews/{sid}/respond",
                    json={"answer": "Closing follow-up response."},
                ).json()

            report = client.get(f"/api/v1/interviews/{sid}/report").json()
            assert report["code_not_scored"] is True
            assert report["verdict"] == "hire"
    finally:
        _teardown_e2e(app, engine)


def test_offline_evaluation_suite_passes_all_scenarios() -> None:
    summary = run_offline_evaluation()
    assert summary.total == 4
    assert summary.failed == 0, f"Offline evaluation failures: {summary.results}"
    assert summary.passed == 4
