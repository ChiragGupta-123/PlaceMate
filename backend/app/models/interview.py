# filepath: backend/app/models/interview.py
"""ORM model for mock interview sessions."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.execution import ExecutionModel
    from app.models.report import ReportModel
    from app.models.submission import SubmissionModel


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class InterviewModel(Base):
    """Persisted metadata and current progress for one interview session."""

    __tablename__ = "interviews"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    thread_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    candidate_name: Mapped[str] = mapped_column(String(120), nullable=False)
    target_company: Mapped[str] = mapped_column(String(120), nullable=False)
    target_role: Mapped[str] = mapped_column(String(120), nullable=False)
    interview_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(32), nullable=False)
    interview_phase: Mapped[str] = mapped_column(String(32), nullable=False, default="intro")
    current_turn: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_turns: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    current_problem_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_complete: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    submissions: Mapped[list[SubmissionModel]] = relationship(
        back_populates="interview",
        cascade="all, delete-orphan",
    )
    executions: Mapped[list[ExecutionModel]] = relationship(
        back_populates="interview",
        cascade="all, delete-orphan",
    )
    report: Mapped[ReportModel | None] = relationship(
        back_populates="interview",
        uselist=False,
        cascade="all, delete-orphan",
    )
