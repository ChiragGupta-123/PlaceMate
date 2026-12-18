# filepath: backend/app/core/logging.py
"""
PlaceMate — Structured Logging & Secret Redaction (Step 11.1)
=============================================================

Provides:
• Correlation ContextVars (``request_id`` and ``session_id``) propagated
  across async FastAPI requests and synchronous service calls.
• ``SecretRedactingFilter`` that scrubs configured API keys and common
  credential patterns from every log record before emission.
• Single-line JSON log formatter for production observability.
"""

from __future__ import annotations

import json
import logging
import re
from contextvars import ContextVar, Token
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Iterable, Tuple

if TYPE_CHECKING:
    from app.core.config import Settings

REDACTED = "[REDACTED]"

_request_id_var: ContextVar[str | None] = ContextVar("placemate_request_id", default=None)
_session_id_var: ContextVar[str | None] = ContextVar("placemate_session_id", default=None)

_PLACEMATE_HANDLER_ATTR = "_placemate_managed"

_SECRET_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"AIza[0-9A-Za-z\-_]{16,}"),
    re.compile(r"sk-[0-9A-Za-z\-_]{10,}"),
    re.compile(r"(?i)\b(bearer\s+)[A-Za-z0-9\-._~+/]+=*"),
    re.compile(
        r"(?i)\b([A-Za-z0-9_-]*(?:api[_-]?key|secret|token)|authorization)"
        r"(\s*[:=]\s*['\"]?)([^\s,'\";\}]+)"
    ),
)

_SAFE_EXTRA_KEYS: Tuple[str, ...] = (
    "event",
    "method",
    "path",
    "status_code",
    "latency_ms",
    "client_ip",
    "model",
    "error_type",
)


def get_request_id() -> str | None:
    """Return the current request correlation ID, if bound."""
    return _request_id_var.get()


def get_session_id() -> str | None:
    """Return the current interview session ID, if bound."""
    return _session_id_var.get()


def set_request_context(
    request_id: str | None = None,
    session_id: str | None = None,
) -> Tuple[Token[str | None], Token[str | None]]:
    """Bind request/session correlation IDs and return reset tokens."""
    req_token = _request_id_var.set(request_id)
    sess_token = _session_id_var.set(session_id)
    return req_token, sess_token


def reset_request_context(tokens: Tuple[Token[str | None], Token[str | None]]) -> None:
    """Restore correlation ContextVars using tokens from ``set_request_context``."""
    req_token, sess_token = tokens
    _request_id_var.reset(req_token)
    _session_id_var.reset(sess_token)


def clear_request_context() -> None:
    """Reset both correlation ContextVars to None."""
    _request_id_var.set(None)
    _session_id_var.set(None)


def redact_secrets(text: str, extra_secrets: Iterable[str] = ()) -> str:
    """Scrub explicit secrets and common credential patterns from text."""
    result = text
    for secret in extra_secrets:
        if secret and len(secret) >= 4:
            result = result.replace(secret, REDACTED)

    result = _SECRET_PATTERNS[0].sub(REDACTED, result)
    result = _SECRET_PATTERNS[1].sub(REDACTED, result)
    result = _SECRET_PATTERNS[2].sub(rf"\1{REDACTED}", result)
    result = _SECRET_PATTERNS[3].sub(rf"\1\2{REDACTED}", result)
    return result


def _scrub_value(value: Any, extra_secrets: Tuple[str, ...]) -> Any:
    if isinstance(value, str):
        return redact_secrets(value, extra_secrets)
    if isinstance(value, dict):
        return {k: _scrub_value(v, extra_secrets) for k, v in value.items()}
    if isinstance(value, tuple):
        return tuple(_scrub_value(v, extra_secrets) for v in value)
    if isinstance(value, list):
        return [_scrub_value(v, extra_secrets) for v in value]
    return value


def extract_secrets_from_settings(settings: Settings | None) -> Tuple[str, ...]:
    """Collect configured non-empty SecretStr values strictly for redaction."""
    if settings is None:
        return ()
    found: list[str] = []
    field_names = tuple(getattr(type(settings), "model_fields", {}).keys())
    for attr in field_names:
        secret = getattr(settings, attr, None)
        if secret is not None and hasattr(secret, "get_secret_value"):
            raw = secret.get_secret_value()
            if isinstance(raw, str) and raw.strip():
                found.append(raw)
    return tuple(found)


class SecretRedactingFilter(logging.Filter):
    """Logging filter that strips secrets and attaches correlation context."""

    def __init__(self, secrets: Iterable[str] = ()) -> None:
        super().__init__()
        self._secrets: Tuple[str, ...] = tuple(
            s for s in secrets if isinstance(s, str) and len(s) >= 4
        )

    def __repr__(self) -> str:
        return f"SecretRedactingFilter(secret_count={len(self._secrets)})"

    def set_secrets(self, secrets: Iterable[str]) -> None:
        self._secrets = tuple(s for s in secrets if isinstance(s, str) and len(s) >= 4)

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
            record.msg = redact_secrets(rendered, self._secrets)
            record.args = None
        except Exception:
            if isinstance(record.msg, str):
                record.msg = redact_secrets(record.msg, self._secrets)
            if record.args:
                record.args = _scrub_value(record.args, self._secrets)

        if record.exc_text:
            record.exc_text = redact_secrets(record.exc_text, self._secrets)

        if not getattr(record, "request_id", None):
            record.request_id = get_request_id()
        if not getattr(record, "session_id", None):
            record.session_id = get_session_id()
        return True


class StructuredJsonFormatter(logging.Formatter):
    """Format log records as single-line JSON without leaking credentials."""

    def __init__(self, secrets: Iterable[str] = ()) -> None:
        super().__init__()
        self._secrets: Tuple[str, ...] = tuple(
            s for s in secrets if isinstance(s, str) and len(s) >= 4
        )

    def format(self, record: logging.LogRecord) -> str:
        message = redact_secrets(record.getMessage(), self._secrets)
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": message,
        }

        request_id = getattr(record, "request_id", None) or get_request_id()
        session_id = getattr(record, "session_id", None) or get_session_id()
        if request_id:
            payload["request_id"] = request_id
        if session_id:
            payload["session_id"] = session_id

        for key in _SAFE_EXTRA_KEYS:
            value = getattr(record, key, None)
            if value is not None:
                payload[key] = _scrub_value(value, self._secrets)

        if record.exc_info:
            payload["exception"] = redact_secrets(
                self.formatException(record.exc_info),
                self._secrets,
            )

        return json.dumps(payload, default=str, ensure_ascii=True)


def configure_logging(
    *,
    level: str = "INFO",
    json_logs: bool = True,
    settings: Settings | None = None,
) -> logging.Logger:
    """Configure the ``app`` logger idempotently with redaction and structured output."""
    secrets = extract_secrets_from_settings(settings)
    numeric_level = getattr(logging, level.upper(), logging.INFO)

    app_logger = logging.getLogger("app")
    app_logger.setLevel(numeric_level)

    # Replace only previously installed PlaceMate handlers so pytest caplog stays intact.
    for existing in list(app_logger.handlers):
        if getattr(existing, _PLACEMATE_HANDLER_ATTR, False):
            app_logger.removeHandler(existing)

    handler = logging.StreamHandler()
    setattr(handler, _PLACEMATE_HANDLER_ATTR, True)
    handler.setLevel(numeric_level)
    handler.addFilter(SecretRedactingFilter(secrets=secrets))

    if json_logs:
        handler.setFormatter(StructuredJsonFormatter(secrets=secrets))
    else:
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s %(levelname)s [%(name)s] [req=%(request_id)s sess=%(session_id)s] %(message)s"
            )
        )

    app_logger.addHandler(handler)
    return app_logger
