# filepath: backend/app/api/v1/interview.py
"""Interview lifecycle endpoints: start, inspect state, submit prose answer."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_interview_service
from app.schemas.interview import (
    InterviewStateResponse,
    RespondRequest,
    StartInterviewRequest,
)
from app.services.interview_service import (
    InterviewConflictError,
    InterviewNotFoundError,
    InterviewService,
)

router = APIRouter(prefix="/interviews", tags=["interviews"])


@router.post("", response_model=InterviewStateResponse, status_code=status.HTTP_201_CREATED)
def start_interview(
    payload: StartInterviewRequest,
    db: Session = Depends(get_db),
    service: InterviewService = Depends(get_interview_service),
) -> InterviewStateResponse:
    """Create a new interview session and return the first question."""
    return service.start_interview(db, payload)


@router.get("/{session_id}", response_model=InterviewStateResponse)
def get_interview(
    session_id: str,
    db: Session = Depends(get_db),
    service: InterviewService = Depends(get_interview_service),
) -> InterviewStateResponse:
    """Fetch the current public state of an interview session."""
    try:
        return service.get_interview_state(db, session_id)
    except InterviewNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from None


@router.post("/{session_id}/respond", response_model=InterviewStateResponse)
def respond_to_interview(
    session_id: str,
    payload: RespondRequest,
    db: Session = Depends(get_db),
    service: InterviewService = Depends(get_interview_service),
) -> InterviewStateResponse:
    """Submit a prose answer for the active interview question."""
    try:
        return service.submit_answer(db, session_id, payload)
    except InterviewNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from None
    except InterviewConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from None
