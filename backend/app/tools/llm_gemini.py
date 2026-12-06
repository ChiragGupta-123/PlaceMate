# filepath: backend/app/tools/llm_gemini.py
"""
PlaceMate — Google Gemini LLM Adapter (Step 4.4)
================================================

The ONLY module that knows about the ``google-genai`` SDK.

Implements ``LLMInterface`` via ``google.genai.Client.models.generate_content``
with structured JSON output, strict timeouts, secret scrubbing, and provider
error mapping.

IMPORT RULES
────────────
• Imported ONLY lazily from the factory in ``app/tools/__init__.py``.
• ``google.genai`` and ``httpx`` are imported lazily inside ``__init__``
  and ``generate_structured``, never at module top.
• Credentials are read solely via ``settings.llm_api_key.get_secret_value()``
  and never appear in logs, responses or exceptions.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Callable

from app.core.config import Settings
from app.tools.llm_client import (
    LLMAuthError,
    LLMBadOutput,
    LLMConfigurationError,
    LLMError,
    LLMQuotaExceeded,
    LLMRequest,
    LLMResponse,
    LLMTimeout,
    LLMUnavailable,
)

logger = logging.getLogger(__name__)

_REFUSAL_FINISH_REASONS = frozenset(
    {
        "SAFETY",
        "RECITATION",
        "BLOCKLIST",
        "PROHIBITED_CONTENT",
        "SPII",
        "LANGUAGE",
        "MALFORMED_FUNCTION_CALL",
        "IMAGE_SAFETY",
        "IMAGE_PROHIBITED_CONTENT",
        "IMAGE_RECITATION",
        "MODEL_ARMOR",
    }
)


def _to_timeout_ms(timeout_s: float) -> int:
    """Convert seconds to positive integer milliseconds for ``HttpOptions``."""
    return max(1, int(round(timeout_s * 1000)))


def _enum_name(value: Any) -> str:
    """Safely normalize an enum or string field to its upper-case name."""
    if value is None:
        return ""
    name = getattr(value, "name", None)
    if isinstance(name, str):
        return name.upper()
    return str(value).upper()


class GeminiLLM:
    """Google Gemini adapter implementing ``LLMInterface``.

    Parameters
    ----------
    settings : application ``Settings``
    client : optional pre-built GenAI-compatible client (for offline tests)
    monotonic : injectable clock function (for deterministic latency tests)
    """

    provider = "gemini"

    def __init__(
        self,
        settings: Settings,
        client: Any | None = None,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        model = (settings.llm_model or "").strip()
        if not model or model == "fake-model":
            raise LLMConfigurationError(
                "LLM_MODEL must be set when LLM_PROVIDER=gemini."
            )

        if client is None:
            secret = (
                settings.llm_api_key.get_secret_value().strip()
                if settings.llm_api_key is not None
                else ""
            )
            if not secret:
                raise LLMConfigurationError(
                    "LLM_API_KEY must be set when LLM_PROVIDER=gemini."
                )

            import google.genai as genai
            from google.genai import types as genai_types

            client = genai.Client(
                api_key=secret,
                http_options=genai_types.HttpOptions(
                    timeout=_to_timeout_ms(settings.llm_read_timeout_s),
                ),
            )

        self._settings = settings
        self.model = model
        self._client = client
        self._monotonic = monotonic

    def generate_structured(self, request: LLMRequest) -> LLMResponse:
        """Send one structured generation request to Gemini.

        Returns an ``LLMResponse`` (with ``data=None`` if the text is not a
        JSON object) or raises an ``LLMError`` subclass.  Never logs or echoes
        credentials, prompt text or response text.
        """
        from google.genai import errors as genai_errors
        from google.genai import types as genai_types
        import httpx

        t0 = self._monotonic()
        timeout_s = (
            request.timeout_s
            if request.timeout_s > 0
            else self._settings.llm_read_timeout_s
        )
        max_tokens = (
            request.max_output_tokens
            if request.max_output_tokens > 0
            else self._settings.llm_max_output_tokens
        )

        try:
            config_kwargs: dict[str, Any] = {
                "system_instruction": request.system_prompt,
                "temperature": request.temperature,
                "max_output_tokens": max_tokens,
                "response_mime_type": "application/json",
                "http_options": genai_types.HttpOptions(
                    timeout=_to_timeout_ms(timeout_s),
                ),
            }
            if request.response_schema is not None:
                config_kwargs["response_json_schema"] = dict(request.response_schema)

            config = genai_types.GenerateContentConfig(**config_kwargs)
            raw_resp = self._client.models.generate_content(
                model=self.model,
                contents=request.user_prompt,
                config=config,
            )
            response = self._build_response(raw_resp, t0)
        except LLMError as exc:
            self._log_error(exc, t0)
            raise
        except (httpx.TimeoutException, TimeoutError):
            mapped = LLMTimeout("Gemini request timed out")
            self._log_error(mapped, t0)
            raise mapped from None
        except (httpx.RequestError, ConnectionError, OSError):
            mapped = LLMUnavailable("Gemini API unreachable")
            self._log_error(mapped, t0)
            raise mapped from None
        except genai_errors.APIError as exc:
            mapped = self._map_api_error(exc, genai_errors)
            self._log_error(mapped, t0)
            raise mapped from None
        except (ValueError, TypeError) as exc:
            mapped = LLMConfigurationError(
                self._scrub(
                    f"Gemini invalid request configuration ({type(exc).__name__})"
                )
            )
            self._log_error(mapped, t0)
            raise mapped from None
        except Exception as exc:
            mapped = LLMUnavailable(
                self._scrub(
                    f"Gemini request failed ({type(exc).__name__})"
                )
            )
            self._log_error(mapped, t0)
            raise mapped from None

        logger.info(
            "event=llm_response provider=%s model=%s latency_ms=%.1f "
            "input_tokens=%d output_tokens=%d finish_reason=%s",
            self.provider,
            self.model,
            response.latency_ms,
            response.input_tokens,
            response.output_tokens,
            response.finish_reason or "unknown",
        )
        return response

    # ── Helpers ─────────────────────────────────────────────────────

    def _build_response(self, raw_resp: Any, t0: float) -> LLMResponse:
        """Convert SDK response to ``LLMResponse`` without trusting ``.parsed``."""
        prompt_feedback = getattr(raw_resp, "prompt_feedback", None)
        block_reason = _enum_name(getattr(prompt_feedback, "block_reason", None))
        if block_reason and block_reason != "BLOCKED_REASON_UNSPECIFIED":
            raise LLMBadOutput(
                f"Gemini blocked the prompt ({block_reason.lower()})"
            )

        candidates = getattr(raw_resp, "candidates", None) or []
        finish_reason = ""
        if candidates:
            finish_reason = _enum_name(
                getattr(candidates[0], "finish_reason", None)
            )
            if finish_reason in _REFUSAL_FINISH_REASONS:
                raise LLMBadOutput(
                    f"Gemini refused output ({finish_reason.lower()})"
                )

        try:
            raw_text = getattr(raw_resp, "text", None)
        except Exception:
            raw_text = None

        if not isinstance(raw_text, str) or not raw_text.strip():
            raise LLMBadOutput("Gemini returned an empty response")

        # Never trust response.parsed: parse JSON ourselves so Pydantic
        # (parse_question_draft) remains the sole schema validator.
        data: dict[str, Any] | None = None
        try:
            parsed = json.loads(raw_text)
        except (json.JSONDecodeError, ValueError):
            parsed = None
        if isinstance(parsed, dict):
            data = parsed

        usage = getattr(raw_resp, "usage_metadata", None)
        input_tokens = int(getattr(usage, "prompt_token_count", 0) or 0)
        output_tokens = int(getattr(usage, "candidates_token_count", 0) or 0)
        latency_ms = round((self._monotonic() - t0) * 1000, 1)

        return LLMResponse(
            text=raw_text,
            data=data,
            model=self.model,
            provider=self.provider,
            finish_reason=finish_reason,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            latency_ms=latency_ms,
            requests_made=1,
        )

    def _map_api_error(self, exc: Any, genai_errors: Any) -> LLMError:
        """Map ``google.genai.errors.APIError`` to ``LLMError`` subclasses."""
        code = getattr(exc, "code", None)
        status = _enum_name(getattr(exc, "status", None))

        if code == 408 or status == "DEADLINE_EXCEEDED":
            return LLMTimeout("Gemini request timed out (HTTP 408)")
        if code == 429 or status == "RESOURCE_EXHAUSTED":
            return LLMQuotaExceeded("Gemini rate limit or quota exceeded (HTTP 429)")
        if code in (401, 403) or status in ("UNAUTHENTICATED", "PERMISSION_DENIED"):
            return LLMAuthError(f"Gemini authentication failed (HTTP {code})")
        if code == 404 or status == "NOT_FOUND":
            return LLMAuthError(
                "Gemini model not found (HTTP 404); check LLM_MODEL"
            )
        if (isinstance(code, int) and code >= 500) or isinstance(
            exc, genai_errors.ServerError
        ):
            return LLMUnavailable(f"Gemini service unavailable (HTTP {code})")
        if (isinstance(code, int) and 400 <= code < 500) or isinstance(
            exc, genai_errors.ClientError
        ):
            return LLMConfigurationError(
                f"Gemini rejected the request (HTTP {code}); "
                "check LLM_MODEL, the key and the response schema"
            )
        return LLMUnavailable(f"Gemini service error (HTTP {code})")

    def _log_error(self, exc: LLMError, t0: float) -> None:
        latency_ms = round((self._monotonic() - t0) * 1000, 1)
        logger.warning(
            "event=llm_error provider=%s model=%s latency_ms=%.1f error=%s",
            self.provider,
            self.model,
            latency_ms,
            type(exc).__name__,
        )

    def _scrub(self, text: str) -> str:
        """Strip the configured API key if it ever appears in error text."""
        key = self._settings.llm_api_key
        if key is None:
            return text
        secret = key.get_secret_value()
        if not secret:
            return text
        return text.replace(secret, "[redacted]")
