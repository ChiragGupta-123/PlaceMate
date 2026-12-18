# filepath: backend/app/core/security.py
"""
PlaceMate — API Security, Input Sanitization & Rate Limiting (Step 11.2)
========================================================================
"""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Callable, Deque, Dict, Iterable, Mapping

from fastapi import Request, Response

_INVISIBLE_CHARS = frozenset(
    {
        "\u200b",
        "\u200c",
        "\u200d",
        "\u200e",
        "\u200f",
        "\ufeff",
        "\u202a",
        "\u202b",
        "\u202c",
        "\u202d",
        "\u202e",
        "\u2066",
        "\u2067",
        "\u2068",
        "\u2069",
    }
)

SECURITY_HEADERS: Mapping[str, str] = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
}

DEFAULT_MAX_SOURCE_BYTES = 20_000


@dataclass(frozen=True)
class RateLimitDecision:
    """Result of one sliding-window rate-limit check."""

    allowed: bool
    remaining: int
    retry_after_s: int


class InMemoryRateLimiter:
    """Thread-safe per-key sliding-window rate limiter."""

    def __init__(
        self,
        max_requests: int = 60,
        window_seconds: float = 60.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if max_requests < 1:
            raise ValueError("max_requests must be >= 1")
        if window_seconds <= 0:
            raise ValueError("window_seconds must be > 0")
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._buckets: Dict[str, Deque[float]] = {}

    def check(self, key: str) -> RateLimitDecision:
        """Record a request for ``key`` if allowed and return quota decision."""
        now = self._clock()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._buckets.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= self.max_requests:
                wait_s = max(1, math.ceil(self.window_seconds - (now - bucket[0])))
                return RateLimitDecision(
                    allowed=False,
                    remaining=0,
                    retry_after_s=wait_s,
                )

            bucket.append(now)
            return RateLimitDecision(
                allowed=True,
                remaining=self.max_requests - len(bucket),
                retry_after_s=0,
            )

    def reset(self) -> None:
        """Clear all tracked client windows."""
        with self._lock:
            self._buckets.clear()


def extract_client_ip(request: Request) -> str:
    """Extract client IP directly from the socket peer (ignore spoofable headers)."""
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def apply_security_headers(response: Response, path: str) -> None:
    """Attach standard HTTP hardening headers to every API response."""
    for name, value in SECURITY_HEADERS.items():
        response.headers.setdefault(name, value)
    if path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")


def sanitize_user_text(value: str, *, allow_empty: bool = False) -> str:
    """Reject null bytes, strip invisible bidi/zero-width chars, and trim outer whitespace."""
    if "\x00" in value:
        raise ValueError("null bytes are not allowed")
    cleaned = "".join(ch for ch in value if ch not in _INVISIBLE_CHARS).strip()
    if not allow_empty and not cleaned:
        raise ValueError("must not be blank")
    return cleaned


def validate_code_payload(
    value: str,
    *,
    max_bytes: int = DEFAULT_MAX_SOURCE_BYTES,
) -> str:
    """Validate candidate source code payload without executing or parsing it."""
    if "\x00" in value:
        raise ValueError("null bytes are not allowed in code")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("must not be blank")
    encoded_size = len(cleaned.encode("utf-8"))
    if encoded_size > max_bytes:
        raise ValueError(f"code exceeds {max_bytes} bytes limit ({encoded_size} bytes)")
    return cleaned


def find_forbidden_leaks(payload_text: str, forbidden_terms: Iterable[str]) -> list[str]:
    """Return any non-empty forbidden internal strings found in ``payload_text``."""
    lowered = payload_text.lower()
    hits: list[str] = []
    for term in forbidden_terms:
        if term and term.lower() in lowered:
            hits.append(term)
    return hits
