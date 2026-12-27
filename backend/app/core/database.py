"""SQLAlchemy 2.0 database engine, declarative base, and session provider."""

from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Generator, Optional

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool, StaticPool

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Base ORM declarative model class."""


def utcnow() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


def create_db_engine(database_url: str) -> Engine:
    """Create SQLAlchemy engine with pool/dialect safeguards for PostgreSQL, MySQL, and SQLite."""
    settings = get_settings()
    is_sqlite = database_url.startswith("sqlite")
    is_mysql = database_url.startswith("mysql")
    is_postgres = database_url.startswith("postgresql")
    kwargs: dict = {"future": True, "pool_pre_ping": not is_sqlite}
    if is_sqlite:
        is_memory = database_url in {"sqlite://", "sqlite:///:memory:"} or ":memory:" in database_url
        kwargs["poolclass"] = StaticPool if is_memory else NullPool
        kwargs["connect_args"] = {"check_same_thread": False, "timeout": 15}
    else:
        kwargs["pool_size"] = settings.db_pool_size
        kwargs["max_overflow"] = settings.db_max_overflow
        kwargs["pool_timeout"] = settings.db_pool_timeout_seconds
        kwargs["pool_recycle"] = settings.db_pool_recycle_seconds
        if is_mysql and "pymysql" in database_url:
            kwargs["connect_args"] = {
                "charset": "utf8mb4",
                "connect_timeout": 10,
                "read_timeout": max(5, settings.db_statement_timeout_ms // 1000),
                "write_timeout": max(5, settings.db_statement_timeout_ms // 1000),
            }
        elif is_postgres:
            kwargs["connect_args"] = {
                "connect_timeout": 10,
                "options": f"-c statement_timeout={int(settings.db_statement_timeout_ms)}",
            }

    eng = create_engine(database_url, **kwargs)
    if is_sqlite:
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_conn, _connection_record):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.execute("PRAGMA busy_timeout=10000")
            cursor.close()
    return eng


_engine: Optional[Engine] = None
_session_factory: Optional[sessionmaker] = None


def get_engine() -> Engine:
    """Lazily initialize and cache the SQLAlchemy engine."""
    global _engine
    if _engine is None:
        _engine = create_db_engine(get_settings().database_url)
    return _engine


def get_session_factory() -> sessionmaker:
    """Lazily initialize and cache the SQLAlchemy sessionmaker."""
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(
            bind=get_engine(), autoflush=False, autocommit=False, expire_on_commit=False
        )
    return _session_factory


def reset_engine() -> None:
    """Dispose cached engine (used when settings/env change in tests)."""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    db = get_session_factory()()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    """Transactional context manager for CLI/seed scripts."""
    db = get_session_factory()()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
