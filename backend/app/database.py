"""SQLAlchemy database engine, session factory, and base class."""
from __future__ import annotations

from sqlalchemy import create_engine, event, inspect, text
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


def _ensure_additive_provider_columns() -> None:
    """Safely add Milestone 5 provider columns on existing SQLite/Postgres databases."""
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    is_sqlite = engine.dialect.name == "sqlite"
    match_columns = {
        "provider": "VARCHAR(32) NOT NULL DEFAULT 'demo'",
        "external_match_id": "VARCHAR(128)",
        "match_format": "VARCHAR(16) NOT NULL DEFAULT 't20'",
        "scheduled_start": "DATETIME" if is_sqlite else "TIMESTAMP WITH TIME ZONE",
        "last_synced_at": "DATETIME" if is_sqlite else "TIMESTAMP WITH TIME ZONE",
        "sync_status": "VARCHAR(32) NOT NULL DEFAULT 'demo'",
        "has_ball_by_ball": "BOOLEAN NOT NULL DEFAULT 1" if is_sqlite else "BOOLEAN NOT NULL DEFAULT TRUE",
        "data_delay_note": "VARCHAR(240)",
        "external_snapshot_json": "TEXT",
    }
    ball_columns = {
        "external_event_key": "VARCHAR(120)",
    }

    with engine.begin() as conn:
        if "matches" in tables:
            existing_match = {c["name"] for c in inspector.get_columns("matches")}
            for col, ddl in match_columns.items():
                if col not in existing_match:
                    conn.execute(text(f"ALTER TABLE matches ADD COLUMN {col} {ddl}"))
        if "balls" in tables:
            existing_ball = {c["name"] for c in inspector.get_columns("balls")}
            for col, ddl in ball_columns.items():
                if col not in existing_ball:
                    conn.execute(text(f"ALTER TABLE balls ADD COLUMN {col} {ddl}"))


def init_db() -> None:
    """Create database tables if they do not exist and apply safe additive columns."""
    import app.models  # noqa: F401
    Base.metadata.create_all(bind=engine)
    _ensure_additive_provider_columns()
