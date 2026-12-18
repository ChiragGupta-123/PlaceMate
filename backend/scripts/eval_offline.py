# filepath: backend/scripts/eval_offline.py
"""
PlaceMate — Offline End-to-End Evaluation Harness (Step 11.3)
=============================================================

Runs deterministic multi-turn interview scenarios through the real FastAPI +
SQLite + LangGraph stack using ``FakeLLM`` and ``FakeSandbox`` (zero network,
zero `.env` access), checking completion, D2/C3 invariants, rubric score
bounds, and leak resistance.
"""

from __future__ import annotations

import json
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator, Sequence

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient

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
from tests.fixtures.mock_interview import (
    FORBIDDEN_INTERNAL_MARKERS,
    OFFLINE_EVAL_SCENARIOS,
    OfflineScenario,
    build_fake_llms,
)


@dataclass(frozen=True)
class ScenarioResult:
    """Measured outcome of one evaluated offline scenario."""

    name: str
    passed: bool
    total_score: float
    verdict: str
    code_not_scored: bool
    final_exec_status: str | None
    leaks: tuple[str, ...]
    error: str | None = None


@dataclass(frozen=True)
class EvaluationSummary:
    """Aggregate metrics across all offline evaluation scenarios."""

    total: int
    passed: int
    failed: int
    results: tuple[ScenarioResult, ...]


def evaluate_scenario(scenario: OfflineScenario) -> ScenarioResult:
    """Execute a single ``OfflineScenario`` end-to-end against an isolated FastAPI app."""
    reset_api_state()
    reset_question_service()
    reset_debater_service()
    reset_assessor_service()
    set_execution_service(None)

    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = (Path(tmp_dir) / f"{scenario.name}.sqlite3").as_posix()
        cfg = Settings(
            _env_file=None,
            question_source="llm",
            llm_provider="fake",
            sandbox_provider="fake",
            checkpointer_backend="memory",
            database_url=f"sqlite:///{db_path}",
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

        q_llm, d_llm, a_llm = build_fake_llms(rating_value=scenario.rating_value)
        set_question_service(QuestionService(llm=q_llm, settings=cfg, problem_bank=problem_bank))
        set_debater_service(DebaterService(llm=d_llm, settings=cfg, problem_bank=problem_bank))
        set_assessor_service(AssessorService(llm=a_llm, settings=cfg))
        set_execution_service(
            ExecutionService(
                provider=FakeSandbox(scenarios=list(scenario.sandbox_scenarios)),
                settings=cfg,
            )
        )
        set_graph_runner(LangGraphRunner(build_interview_graph(checkpointer_backend="memory")))

        app = create_app(settings=Settings(_env_file=None, question_source="mock", rate_limit_enabled=False))
        app.dependency_overrides[get_db] = _override_db

        captured_blobs: list[str] = []
        try:
            with TestClient(app) as client:
                start_res = client.post(
                    "/api/v1/interviews",
                    json={
                        "candidate_name": scenario.candidate_name,
                        "target_company": scenario.target_company,
                        "target_role": scenario.target_role,
                        "interview_mode": "standard",
                        "difficulty": "medium",
                    },
                )
                start_res.raise_for_status()
                captured_blobs.append(start_res.text)
                state = start_res.json()
                sid = state["session_id"]

                # Advance past intro + technical turns into coding phase.
                prose_idx = 0
                while not state["is_complete"] and state["interview_phase"] != "coding":
                    ans = scenario.prose_answers[prose_idx % len(scenario.prose_answers)]
                    prose_idx += 1
                    res = client.post(
                        f"/api/v1/interviews/{sid}/respond",
                        json={"answer": ans},
                    )
                    res.raise_for_status()
                    captured_blobs.append(res.text)
                    state = res.json()

                # Submit configured coding attempts while in coding/execution retry flow.
                last_code_exec_status: str | None = None
                for code in scenario.code_submissions:
                    if state["is_complete"]:
                        break
                    code_res = client.post(
                        f"/api/v1/interviews/{sid}/code",
                        json={"code": code, "language": "python"},
                    )
                    code_res.raise_for_status()
                    captured_blobs.append(code_res.text)
                    state = code_res.json()
                    exec_payload = state.get("execution_result") or {}
                    last_code_exec_status = exec_payload.get("status")

                # Finish any remaining follow-up/technical turns until completion.
                guard = 0
                while not state["is_complete"] and guard < 15:
                    guard += 1
                    ans = scenario.prose_answers[prose_idx % len(scenario.prose_answers)]
                    prose_idx += 1
                    res = client.post(
                        f"/api/v1/interviews/{sid}/respond",
                        json={"answer": ans},
                    )
                    res.raise_for_status()
                    captured_blobs.append(res.text)
                    state = res.json()

                report_res = client.get(f"/api/v1/interviews/{sid}/report")
                report_res.raise_for_status()
                captured_blobs.append(report_res.text)
                report = report_res.json()

                final_status = last_code_exec_status or (state.get("execution_result") or {}).get("status")
                leaks = tuple(
                    sorted(
                        set(
                            find_forbidden_leaks(
                                "\n".join(captured_blobs),
                                FORBIDDEN_INTERNAL_MARKERS,
                            )
                        )
                    )
                )

                ok = (
                    state["is_complete"] is True
                    and final_status == scenario.expected_final_exec_status
                    and report["code_not_scored"] is scenario.expected_code_not_scored
                    and report["verdict"] == scenario.expected_verdict
                    and 0.0 <= float(report["total_score"]) <= 100.0
                    and len(leaks) == 0
                )
                return ScenarioResult(
                    name=scenario.name,
                    passed=ok,
                    total_score=float(report["total_score"]),
                    verdict=str(report["verdict"]),
                    code_not_scored=bool(report["code_not_scored"]),
                    final_exec_status=final_status,
                    leaks=leaks,
                )
        except Exception as exc:
            return ScenarioResult(
                name=scenario.name,
                passed=False,
                total_score=0.0,
                verdict="error",
                code_not_scored=False,
                final_exec_status=None,
                leaks=(),
                error=f"{type(exc).__name__}: {exc}",
            )
        finally:
            app.dependency_overrides.clear()
            engine.dispose()
            reset_api_state()
            reset_question_service()
            reset_debater_service()
            reset_assessor_service()
            set_execution_service(None)


def run_offline_evaluation(
    scenarios: Sequence[OfflineScenario] = OFFLINE_EVAL_SCENARIOS,
) -> EvaluationSummary:
    """Run all offline evaluation scenarios and return aggregate summary."""
    results = tuple(evaluate_scenario(s) for s in scenarios)
    passed = sum(1 for r in results if r.passed)
    return EvaluationSummary(
        total=len(results),
        passed=passed,
        failed=len(results) - passed,
        results=results,
    )


def main() -> int:
    summary = run_offline_evaluation()
    output = {
        "total": summary.total,
        "passed": summary.passed,
        "failed": summary.failed,
        "results": [
            {
                "name": r.name,
                "passed": r.passed,
                "total_score": r.total_score,
                "verdict": r.verdict,
                "code_not_scored": r.code_not_scored,
                "final_exec_status": r.final_exec_status,
                "leaks": list(r.leaks),
                "error": r.error,
            }
            for r in summary.results
        ],
    }
    print(json.dumps(output, indent=2))
    return 0 if summary.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
