# filepath: backend/app/api/v1/reports.py
"""Final assessment report endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_interview_service
from app.schemas.report import ReportResponse
from app.services.interview_service import (
    InterviewConflictError,
    InterviewNotFoundError,
    InterviewService,
)

router = APIRouter(prefix="/interviews", tags=["reports"])


@router.get("/{session_id}/report", response_model=ReportResponse)
def get_interview_report(
    session_id: str,
    db: Session = Depends(get_db),
    service: InterviewService = Depends(get_interview_service),
) -> ReportResponse:
    """Return the finalized assessment report for a completed interview."""
    try:
        return service.get_report(db, session_id)
    except InterviewNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from None
    except InterviewConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from None
