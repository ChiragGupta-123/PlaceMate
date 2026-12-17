# filepath: backend/app/models/execution.py
"""ORM model for sanitized code execution outcomes (never stores hidden tests)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.interview import InterviewModel
    from app.models.submission import SubmissionModel


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ExecutionModel(Base):
    """Persisted aggregate result of one sandbox execution attempt."""

    __tablename__ = "executions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    interview_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("interviews.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    submission_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("submissions.id", ondelete="SET NULL"),
        nullable=True,
    )
    problem_id: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    passed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    perf_ok: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    error: Mapped[str] = mapped_column(Text, nullable=False, default="")
    cpu_time_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    memory_kb: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    interview: Mapped[InterviewModel] = relationship(back_populates="executions")
    submission: Mapped[SubmissionModel | None] = relationship(back_populates="executions")
