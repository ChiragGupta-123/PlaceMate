# filepath: backend/tests/unit/test_db_models.py
"""
Step 8.1 tests: SQLAlchemy engine, init_db, ORM models, and FK integrity.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from app.core.database import (
    create_db_engine,
    create_session_factory,
    init_db,
    resolve_database_url,
)
from app.models import (
    ExecutionModel,
    InterviewModel,
    ReportModel,
    SubmissionModel,
)


def test_resolve_database_url_anchors_relative_sqlite_paths() -> None:
    resolved = resolve_database_url("sqlite:///data/test_rel.db")
    assert resolved.startswith("sqlite:///")
    assert resolved.endswith("/backend/data/test_rel.db")
    assert resolve_database_url("sqlite:///:memory:") == "sqlite:///:memory:"


def test_init_db_creates_all_tables_and_crud_relationships(tmp_path: Path) -> None:
    db_file = tmp_path / "placemate_test.db"
    engine = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    init_db(engine)

    tables = set(inspect(engine).get_table_names())
    assert {"interviews", "submissions", "executions", "reports"} <= tables

    Session = create_session_factory(engine)
    with Session() as db:
        interview = InterviewModel(
            id="sess-1",
            thread_id="thread-1",
            candidate_name="Ada Lovelace",
            target_company="Acme",
            target_role="Backend Engineer",
            interview_mode="standard",
            difficulty="medium",
            interview_phase="coding",
            current_turn=0,
            total_turns=5,
            current_problem_id="two_sum",
        )
        db.add(interview)
        db.flush()

        sub = SubmissionModel(
            interview_id=interview.id,
            turn_number=5,
            answer_text="Using a hash map.",
            code="def two_sum(nums, target): return [0, 1]",
            language="python",
            problem_id="two_sum",
        )
        db.add(sub)
        db.flush()

        exe = ExecutionModel(
            interview_id=interview.id,
            submission_id=sub.id,
            problem_id="two_sum",
            status="passed",
            passed_count=3,
            total_count=3,
            perf_ok=True,
            cpu_time_ms=12.4,
            memory_kb=1024.0,
        )
        report = ReportModel(
            interview_id=interview.id,
            total_score=90.0,
            verdict="strong_hire",
            rubric_scores_json=json.dumps({"code_correctness": 20.0}),
            strengths_json=json.dumps(["Clean code"]),
            weaknesses_json=json.dumps([]),
            final_feedback="Great job",
            code_not_scored=False,
        )
        db.add_all([exe, report])
        db.commit()

    with Session() as db:
        loaded = db.get(InterviewModel, "sess-1")
        assert loaded is not None
        assert len(loaded.submissions) == 1
        assert len(loaded.executions) == 1
        assert loaded.report is not None
        assert loaded.report.verdict == "strong_hire"

    engine.dispose()


def test_foreign_key_constraint_enforced_in_sqlite(tmp_path: Path) -> None:
    db_file = tmp_path / "fk_test.db"
    engine = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    init_db(engine)
    Session = create_session_factory(engine)

    with Session() as db:
        db.add(
            SubmissionModel(
                interview_id="missing-interview",
                turn_number=0,
                answer_text="hi",
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

    engine.dispose()
