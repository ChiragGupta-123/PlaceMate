# filepath: backend/app/core/database.py
"""
PlaceMate — Database Engine & Session Management (Step 8.1)
===========================================================

SQLAlchemy 2.x base class, engine/sessionmaker factories, and FastAPI ``get_db``
dependency.  Resolves relative SQLite URLs against ``backend/`` so tests and
CLI runs never depend on the caller's working directory.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterator

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

_BACKEND_ROOT: Path = Path(__file__).resolve().parents[2]


class Base(DeclarativeBase):
    """Shared declarative base for all ORM models."""


def resolve_database_url(database_url: str) -> str:
    """Resolve relative ``sqlite:///...`` URLs relative to ``backend/``."""
    prefix = "sqlite:///"
    if not database_url.startswith(prefix):
        return database_url

    raw_path = database_url[len(prefix) :]
    if not raw_path or raw_path == ":memory:":
        return database_url

    # On Windows/POSIX, treat absolute paths as-is; anchor relative paths to backend/.
    db_path = Path(raw_path)
    if not db_path.is_absolute():
        db_path = _BACKEND_ROOT / db_path
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{db_path.as_posix()}"


def create_db_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy engine with SQLite foreign-key enforcement."""
    resolved = resolve_database_url(database_url)
    connect_args: dict[str, Any] = {}
    if resolved.startswith("sqlite:"):
        connect_args["check_same_thread"] = False

    engine = create_engine(resolved, connect_args=connect_args)

    if resolved.startswith("sqlite:"):
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_conn: Any, _conn_record: Any) -> None:
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Return a configured ``sessionmaker`` bound to *engine*."""
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def init_db(engine: Engine) -> None:
    """Create all registered ORM tables if they do not exist."""
    import app.models  # noqa: F401 — ensure all models are registered on Base.metadata

    Base.metadata.create_all(bind=engine)


# ── Default runtime singletons ───────────────────────────────────────

_default_engine: Engine | None = None
_default_session_factory: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    """Return or initialize the default SQLAlchemy engine from settings."""
    global _default_engine, _default_session_factory
    if _default_engine is None:
        settings = get_settings()
        _default_engine = create_db_engine(settings.database_url)
        _default_session_factory = create_session_factory(_default_engine)
    return _default_engine


def get_session_factory() -> sessionmaker[Session]:
    """Return the default session factory."""
    if _default_session_factory is None:
        get_engine()
    assert _default_session_factory is not None
    return _default_session_factory


def reset_db_state() -> None:
    """Dispose cached engine/session factory (test isolation)."""
    global _default_engine, _default_session_factory
    if _default_engine is not None:
        _default_engine.dispose()
    _default_engine = None
    _default_session_factory = None


def get_db() -> Iterator[Session]:
    """FastAPI dependency yielding one transactional DB session per request."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()
