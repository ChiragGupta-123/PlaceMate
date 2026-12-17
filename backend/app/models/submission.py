# filepath: backend/app/models/submission.py
"""ORM model for candidate text answers and code submissions."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.execution import ExecutionModel
    from app.models.interview import InterviewModel


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class SubmissionModel(Base):
    """One candidate response (prose answer and/or code submission)."""

    __tablename__ = "submissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    interview_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("interviews.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    turn_number: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    answer_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    code: Mapped[str] = mapped_column(Text, nullable=False, default="")
    language: Mapped[str] = mapped_column(String(32), nullable=False, default="python")
    problem_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    interview: Mapped[InterviewModel] = relationship(back_populates="submissions")
    executions: Mapped[list[ExecutionModel]] = relationship(back_populates="submission")
