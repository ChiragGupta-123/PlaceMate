# filepath: backend/app/tools/__init__.py
"""
PlaceMate — Tools Package
===========================

Provides two factories:

• ``get_sandbox_provider(settings)`` → ``SandboxInterface``
• ``get_llm_provider(settings)``     → ``LLMInterface``

Provider-specific modules are imported **lazily** so that optional SDKs
(``httpx`` for Judge0, an LLM SDK in Step 4.4) are only loaded when the
corresponding provider is actually configured.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.tools.code_sandbox import SandboxInterface
from app.tools.llm_client import LLMConfigurationError, LLMInterface

if TYPE_CHECKING:
    from app.core.config import Settings


def get_sandbox_provider(settings: Any) -> SandboxInterface:
    """Factory: return the sandbox provider based on settings.

    - ``"fake"`` → ``FakeSandbox`` (offline, no deps)
    - ``"judge0"`` → ``Judge0Sandbox`` (lazy import of httpx)
    """
    if settings.sandbox_provider == "judge0":
        # Lazy import so httpx is only loaded when needed
        from app.tools.judge0 import Judge0Sandbox
        return Judge0Sandbox(settings=settings)
    else:
        from app.tools.fake_sandbox import FakeSandbox
        return FakeSandbox()


def get_llm_provider(settings: Any) -> LLMInterface:
    """Factory: return the LLM provider based on settings.

    - ``"fake"``   → ``FakeLLM`` (offline, when ``question_source != "llm"``)
    - ``"gemini"`` → ``GeminiLLM`` (lazy import of google-genai)

    Fails fast with ``LLMConfigurationError`` if ``question_source == "llm"``
    with ``llm_provider == "fake"``, if key/model are missing for a real
    provider, or if an unknown provider is configured.
    """
    provider = getattr(settings, "llm_provider", "fake")
    question_source = getattr(settings, "question_source", "mock")

    if question_source == "llm" and provider == "fake":
        raise LLMConfigurationError(
            "QUESTION_SOURCE=llm requires a real LLM_PROVIDER (got 'fake')."
        )

    if provider == "fake":
        from app.tools.fake_llm import FakeLLM
        return FakeLLM()

    if provider == "gemini":
        key = getattr(settings, "llm_api_key", None)
        secret = key.get_secret_value().strip() if key is not None else ""
        if not secret:
            raise LLMConfigurationError(
                "LLM_API_KEY must be set when LLM_PROVIDER=gemini."
            )
        model = (getattr(settings, "llm_model", "") or "").strip()
        if not model or model == "fake-model":
            raise LLMConfigurationError(
                "LLM_MODEL must be set when LLM_PROVIDER=gemini."
            )
        # Lazy import so google-genai is only loaded when needed
        from app.tools.llm_gemini import GeminiLLM
        return GeminiLLM(settings=settings)

    raise LLMConfigurationError(
        f"LLM provider '{provider}' is not implemented yet. "
        "Available providers: 'fake', 'gemini'."
    )
