# filepath: backend/app/main.py
"""
PlaceMate — FastAPI Application Entrypoint (Step 8.3)
=====================================================
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import api_router
from app.core.config import Settings, get_settings
from app.core.database import get_engine, init_db


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application."""
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        init_db(get_engine())
        if cfg.question_source == "llm":
            from app.services.assessor_service import get_assessor_service
            from app.services.debater_service import get_debater_service
            from app.services.question_service import get_question_service

            get_question_service()
            get_debater_service()
            get_assessor_service()
        yield

    application = FastAPI(
        title="PlaceMate API",
        version="0.1.0",
        lifespan=lifespan,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(cfg.cors_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.include_router(api_router, prefix="/api/v1")
    return application


app = create_app()
