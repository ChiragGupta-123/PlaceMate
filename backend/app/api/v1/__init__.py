# filepath: backend/app/api/v1/__init__.py
"""API v1 router aggregation."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.code import router as code_router
from app.api.v1.health import router as health_router
from app.api.v1.interview import router as interview_router
from app.api.v1.reports import router as reports_router
from app.api.v1.stream import router as stream_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(interview_router)
api_router.include_router(code_router)
api_router.include_router(reports_router)
api_router.include_router(stream_router)

__all__ = ["api_router"]
