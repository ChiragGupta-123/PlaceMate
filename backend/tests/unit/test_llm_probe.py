# filepath: backend/tests/unit/test_llm_probe.py
"""
Offline unit tests for ``scripts/llm_probe.py`` (Step 4.5).

Verifies CLI argument bounds, settings validation guards, 6-call ceiling,
and safe telemetry output using ``FakeLLM`` only (no network, no real key).
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.tools.fake_llm import FakeLLM
from scripts import llm_probe

APP_DIR = Path(__file__).resolve().parents[2] / "app"
FAKE_KEY = "AIzaSy-sentinel-probe-test-key"


def _gemini_settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "_env_file": None,
        "llm_provider": "gemini",
        "llm_model": "gemini-2.5-flash",
        "llm_api_key": SecretStr(FAKE_KEY),
    }
    values.update(overrides)
    return Settings(**values)


# ── Argument parsing & bounds ────────────────────────────────────────

def test_parse_args_defaults_and_rejects_out_of_range() -> None:
    args = llm_probe.parse_args([])
    assert args.max_calls == llm_probe.MAX_PROBE_CALLS == 6

    custom = llm_probe.parse_args(["--max-calls", "3"])
    assert custom.max_calls == 3

    for bad in ("0", "-1", "7"):
        with pytest.raises(SystemExit):
            llm_probe.parse_args(["--max-calls", bad])


# ── Settings guard ───────────────────────────────────────────────────

def test_validate_probe_settings_requires_gemini_key_and_model() -> None:
    with pytest.raises(ValueError, match="LLM_PROVIDER='gemini'"):
        llm_probe.validate_probe_settings(Settings(_env_file=None, llm_provider="fake"))

    with pytest.raises(ValueError, match="LLM_MODEL"):
        llm_probe.validate_probe_settings(_gemini_settings(llm_model="fake-model"))

    no_key = Settings.model_construct(
        llm_provider="gemini",
        llm_model="gemini-2.5-flash",
        llm_api_key=None,
    )
    with pytest.raises(ValueError, match="LLM_API_KEY"):
        llm_probe.validate_probe_settings(no_key)


def test_main_exits_cleanly_when_provider_not_gemini(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    empty_env = tmp_path / "empty.env"
    empty_env.write_text("LLM_PROVIDER=fake\n", encoding="utf-8")

    code = llm_probe.main(["--env-file", str(empty_env)])
    captured = capsys.readouterr()

    assert code == 1
    assert "LLM_PROVIDER='gemini'" in captured.err


def test_main_never_leaks_key_when_settings_fail(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    bad_env = tmp_path / "bad.env"
    bad_env.write_text(
        f"LLM_PROVIDER=gemini\nLLM_API_KEY={FAKE_KEY}\nLLM_MODEL=\n",
        encoding="utf-8",
    )

    code = llm_probe.main(["--env-file", str(bad_env)])
    captured = capsys.readouterr()

    assert code == 1
    assert FAKE_KEY not in captured.err
    assert FAKE_KEY not in captured.out


# ── Probe run with FakeLLM (offline) ─────────────────────────────────

def test_run_probe_with_fake_llm_succeeds_for_three_phases() -> None:
    fake = FakeLLM(
        responses=[
            {
                "question": "Walk me through a project you built.",
                "question_type": "behavioral",
                "topic": "experience",
                "difficulty": "medium",
                "problem_id": None,
            },
            {
                "question": "How does consistent hashing reduce cache churn?",
                "question_type": "technical",
                "topic": "distributed systems",
                "difficulty": "medium",
                "problem_id": None,
            },
            {
                "question": "Given an array of integers, find two indices summing to target.",
                "question_type": "coding",
                "topic": "hash map",
                "difficulty": "medium",
                "problem_id": "two_sum",
            },
        ]
    )

    outcomes, total_calls = llm_probe.run_probe(
        llm=fake,
        settings=_gemini_settings(),
    )

    assert total_calls == 3
    assert len(fake.calls) == 3
    assert [o.source for o in outcomes] == ["llm", "llm", "llm"]
    assert [o.question_type.value for o in outcomes] == [
        "behavioral",
        "technical",
        "coding",
    ]
    assert outcomes[2].problem_id == "two_sum"
    assert all(o.error_class is None for o in outcomes)

    for call in fake.calls:
        assert "ExampleCorp" in call.system_prompt
        assert "Software Engineer" in call.system_prompt
        assert "Test Candidate" in call.user_prompt


def test_run_probe_enforces_six_call_cap_and_reports_fallback_error_class() -> None:
    # Even if every call times out and retries once, total calls never exceed 6.
    fake = FakeLLM(scenarios=["timeout"] * 10)

    outcomes, total_calls = llm_probe.run_probe(
        llm=fake,
        settings=_gemini_settings(),
        max_calls=6,
    )

    assert total_calls == 6
    assert len(fake.calls) == 6
    assert [o.source for o in outcomes] == ["fallback", "fallback", "fallback"]
    assert [o.error_class for o in outcomes] == [
        "LLMTimeout",
        "LLMTimeout",
        "LLMTimeout",
    ]


def test_run_probe_respects_tighter_max_calls_cap() -> None:
    fake = FakeLLM(scenarios=["timeout"] * 10)

    outcomes, total_calls = llm_probe.run_probe(
        llm=fake,
        settings=_gemini_settings(),
        max_calls=2,
    )

    assert total_calls == 2
    assert len(fake.calls) == 2
    assert outcomes[0].error_class == "LLMTimeout"
    assert outcomes[1].error_class == "ProbeCallLimitReached"
    assert outcomes[2].error_class == "ProbeCallLimitReached"


# ── Isolation: app/ never imports scripts ────────────────────────────

def test_app_never_imports_scripts() -> None:
    offenders: list[str] = []
    for path in sorted(APP_DIR.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                if any(
                    a.name == "scripts" or a.name.startswith("scripts.")
                    for a in node.names
                ):
                    offenders.append(path.relative_to(APP_DIR).as_posix())
            elif isinstance(node, ast.ImportFrom) and node.module:
                if node.module == "scripts" or node.module.startswith("scripts."):
                    offenders.append(path.relative_to(APP_DIR).as_posix())
    assert offenders == [], f"app/ must never import scripts: {offenders}"
