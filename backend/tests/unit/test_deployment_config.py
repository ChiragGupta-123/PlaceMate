# filepath: backend/tests/unit/test_deployment_config.py
"""Offline validation tests for Dockerfiles, Compose, .dockerignore, and .env examples."""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]


def _read(rel_path: str) -> str:
    path = REPO_ROOT / rel_path
    assert path.is_file(), f"Missing deployment artifact: {path}"
    return path.read_text(encoding="utf-8")


def test_dockerfiles_use_non_root_user_healthcheck_and_ports() -> None:
    backend_df = _read("backend/Dockerfile")
    assert "FROM python:3.13-slim" in backend_df
    assert "USER placemate" in backend_df
    assert "EXPOSE 8000" in backend_df
    assert "HEALTHCHECK" in backend_df
    assert "/api/v1/health" in backend_df
    assert "COPY .env" not in backend_df

    frontend_df = _read("frontend/Dockerfile")
    assert "FROM node:22-alpine" in frontend_df
    assert "USER nextjs" in frontend_df
    assert "EXPOSE 3000" in frontend_df
    assert "HEALTHCHECK" in frontend_df
    assert "server.js" in frontend_df
    assert "COPY .env" not in frontend_df


def test_next_config_enables_standalone_output() -> None:
    next_cfg = _read("frontend/next.config.mjs")
    assert 'output: "standalone"' in next_cfg


def test_dockerignore_files_exclude_secrets_and_build_junk() -> None:
    for rel in (".dockerignore", "backend/.dockerignore", "frontend/.dockerignore"):
        text = _read(rel)
        lines = {line.strip() for line in text.splitlines() if line.strip() and not line.startswith("#")}
        assert ".env" in lines, f"{rel} must exclude .env"
        assert "!.env.example" in lines, f"{rel} should allow .env.example"


def test_docker_compose_wiring_and_volume() -> None:
    compose = _read("docker-compose.yml")
    assert "services:" in compose
    assert "backend:" in compose
    assert "frontend:" in compose
    assert '"8000:8000"' in compose
    assert '"3000:3000"' in compose
    assert "placemate_data:/app/data" in compose
    assert "condition: service_healthy" in compose
    assert "NEXT_PUBLIC_API_URL" in compose
    # Ensure no real API key tokens are ever committed in Compose config.
    assert not re.search(r"AIza[0-9A-Za-z\-_]{16,}|sk-[0-9A-Za-z\-_]{10,}", compose)


def test_env_examples_default_to_offline_safe_values() -> None:
    for rel in (".env.example", "backend/.env.example"):
        text = _read(rel)
        assert "SANDBOX_PROVIDER=fake" in text
        assert "LLM_PROVIDER=fake" in text
        assert "QUESTION_SOURCE=mock" in text
        assert re.search(r"^LLM_API_KEY=\s*$", text, re.MULTILINE)
        assert re.search(r"^JUDGE0_RAPIDAPI_KEY=\s*$", text, re.MULTILINE)
