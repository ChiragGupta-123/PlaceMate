# filepath: backend/app/main.py
"""
PlaceMate — FastAPI Application Entrypoint (Step 8.3)
=====================================================
"""

from __future__ import annotations

from contextlib import asynccontextmanager
import logging
import re
import time
import uuid
from typing import AsyncIterator, Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import api_router
from app.core.config import Settings, get_settings
from app.core.database import get_engine, init_db
from app.core.logging import (
    configure_logging,
    reset_request_context,
    set_request_context,
)
from app.core.security import (
    InMemoryRateLimiter,
    apply_security_headers,
    extract_client_ip,
)

_http_logger = logging.getLogger("app.http")
_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
_SESSION_PATH_RE = re.compile(r"^/api/v1/interviews/([^/]+)")
_RATE_LIMIT_EXEMPT_PATHS = frozenset({"/api/v1/health"})


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application."""
    cfg = settings or get_settings()
    configure_logging(level=cfg.log_level, json_logs=cfg.log_json, settings=cfg)
    rate_limiter = InMemoryRateLimiter(
        max_requests=max(1, cfg.rate_limit_requests_per_minute),
        window_seconds=60.0,
    )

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
    application.state.rate_limiter = rate_limiter

    @application.middleware("http")
    async def request_context_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        incoming_id = request.headers.get("X-Request-ID", "").strip()
        request_id = (
            incoming_id if _REQUEST_ID_RE.fullmatch(incoming_id) else uuid.uuid4().hex
        )
        match = _SESSION_PATH_RE.match(request.url.path)
        session_id = match.group(1) if match else None
        tokens = set_request_context(request_id=request_id, session_id=session_id)
        started = time.perf_counter()

        try:
            if (
                cfg.rate_limit_enabled
                and request.method != "OPTIONS"
                and request.url.path not in _RATE_LIMIT_EXEMPT_PATHS
            ):
                decision = rate_limiter.check(extract_client_ip(request))
                if not decision.allowed:
                    latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
                    limited = JSONResponse(
                        status_code=429,
                        content={"detail": "Rate limit exceeded. Please retry later."},
                        headers={"Retry-After": str(decision.retry_after_s)},
                    )
                    limited.headers["X-Request-ID"] = request_id
                    apply_security_headers(limited, request.url.path)
                    _http_logger.warning(
                        "http_rate_limited",
                        extra={
                            "event": "http_rate_limited",
                            "method": request.method,
                            "path": request.url.path,
                            "status_code": 429,
                            "latency_ms": latency_ms,
                            "client_ip": extract_client_ip(request),
                        },
                    )
                    return limited

            response = await call_next(request)
        except Exception as exc:
            latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
            _http_logger.exception(
                "http_request_failed",
                extra={
                    "event": "http_request_failed",
                    "method": request.method,
                    "path": request.url.path,
                    "latency_ms": latency_ms,
                    "error_type": type(exc).__name__,
                },
            )
            raise
        finally:
            reset_request_context(tokens)

        latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
        response.headers["X-Request-ID"] = request_id
        apply_security_headers(response, request.url.path)
        _http_logger.info(
            "http_request",
            extra={
                "event": "http_request",
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "latency_ms": latency_ms,
            },
        )
        return response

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
