# filepath: backend/app/api/v1/code.py
"""Code submission and sandbox execution endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_interview_service
from app.schemas.code import SubmitCodeRequest, SubmitCodeResponse
from app.services.interview_service import (
    InterviewConflictError,
    InterviewNotFoundError,
    InterviewService,
)

router = APIRouter(prefix="/interviews", tags=["code"])


@router.post("/{session_id}/code", response_model=SubmitCodeResponse)
def submit_code(
    session_id: str,
    payload: SubmitCodeRequest,
    db: Session = Depends(get_db),
    service: InterviewService = Depends(get_interview_service),
) -> SubmitCodeResponse:
    """Submit candidate code for sandbox execution and routing."""
    try:
        return service.submit_code(db, session_id, payload)
    except InterviewNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from None
    except InterviewConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from None
