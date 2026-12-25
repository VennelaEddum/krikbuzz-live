"""SQLAlchemy database engine, session factory, and base class."""
from __future__ import annotations

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import normalize_database_url, settings


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


def _build_engine(database_url: str) -> Engine:
    normalized = normalize_database_url(database_url)
    is_sqlite = normalized.startswith("sqlite")
    if is_sqlite:
        engine = create_engine(
            normalized,
            connect_args={"check_same_thread": False, "timeout": 30},
            future=True,
        )

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.execute("PRAGMA busy_timeout=15000")
            cursor.close()

        return engine

    return create_engine(
        normalized,
        pool_pre_ping=True,
        pool_size=20,
        max_overflow=30,
        pool_recycle=1800,
        future=True,
    )


engine = _build_engine(settings.normalized_database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False, future=True)


def reconfigure_database(database_url: str) -> None:
    """Reconfigure engine and SessionLocal (used by automated tests)."""
    global engine, SessionLocal
    engine.dispose()
    engine = _build_engine(database_url)
    SessionLocal.configure(bind=engine)


def init_db() -> None:
    """Create database tables if they do not exist."""
    import app.models  # noqa: F401
    Base.metadata.create_all(bind=engine)
