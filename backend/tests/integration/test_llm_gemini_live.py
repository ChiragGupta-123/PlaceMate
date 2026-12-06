# filepath: backend/tests/integration/test_llm_gemini_live.py
"""
Live smoke test for ``GeminiLLM`` (Step 4.4).

Skipped by default (``addopts = "-m 'not live'"`` in ``pyproject.toml``) and
also skipped automatically when ``LLM_PROVIDER != "gemini"`` or credentials /
model are absent.  Never reads ``.env`` directly; relies on ``Settings``.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.tools import get_llm_provider
from app.tools.llm_client import LLMRequest, LLMResponse

_BACKEND_ENV = Path(__file__).resolve().parents[2] / ".env"


@pytest.mark.live
def test_gemini_live_smoke() -> None:
    try:
        settings = Settings(_env_file=_BACKEND_ENV)
    except ValidationError:
        pytest.skip("LLM settings are incomplete for live Gemini test")

    secret = (
        settings.llm_api_key.get_secret_value().strip()
        if settings.llm_api_key is not None
        else ""
    )
    if settings.llm_provider != "gemini" or not secret:
        pytest.skip("LLM_PROVIDER=gemini and LLM_API_KEY are required for live test")
    if not settings.llm_model or settings.llm_model == "fake-model":
        pytest.skip("LLM_MODEL is required for live Gemini test")

    llm = get_llm_provider(settings)
    response = llm.generate_structured(
        LLMRequest(
            system_prompt="Return a single JSON object with a string field 'ping'.",
            user_prompt='Return {"ping": "pong"}.',
            max_output_tokens=64,
            timeout_s=15.0,
        )
    )

    assert isinstance(response, LLMResponse)
    assert response.provider == "gemini"
    has_text = bool(response.text.strip())
    is_dict = isinstance(response.data, dict)
    assert has_text
    assert is_dict
