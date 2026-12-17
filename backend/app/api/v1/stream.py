# filepath: backend/app/api/v1/stream.py
"""Server-Sent Events (SSE) streaming endpoints for interview turns."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_interview_service
from app.schemas.code import SubmitCodeRequest
from app.schemas.interview import RespondRequest
from app.services.interview_service import (
    InterviewConflictError,
    InterviewNotFoundError,
    InterviewService,
)

router = APIRouter(prefix="/interviews", tags=["stream"])

_SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "X-Accel-Buffering": "no",
}


@router.post("/{session_id}/stream/respond")
def stream_respond(
    session_id: str,
    payload: RespondRequest,
    db: Session = Depends(get_db),
    service: InterviewService = Depends(get_interview_service),
) -> StreamingResponse:
    """Stream LangGraph updates while processing a prose interview response."""
    try:
        stream_fn = service.prepare_answer_stream(db, session_id, payload)
    except InterviewNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from None
    except InterviewConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from None

    return StreamingResponse(
        stream_fn(),
        media_type="text/event-stream",
        headers=_SSE_HEADERS,
    )


@router.post("/{session_id}/stream/code")
def stream_code(
    session_id: str,
    payload: SubmitCodeRequest,
    db: Session = Depends(get_db),
    service: InterviewService = Depends(get_interview_service),
) -> StreamingResponse:
    """Stream LangGraph updates while executing submitted code."""
    try:
        stream_fn = service.prepare_code_stream(db, session_id, payload)
    except InterviewNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from None
    except InterviewConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from None

    return StreamingResponse(
        stream_fn(),
        media_type="text/event-stream",
        headers=_SSE_HEADERS,
    )
