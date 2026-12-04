"""SQLAlchemy 2.0 engine, session factory and dependency.

Dialect-agnostic by design: the same models and migration run on SQLite
(tests/local), PostgreSQL (Render) and MySQL/MariaDB (shared hosting).
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timezone

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings


def utcnow() -> datetime:
    """Return a *naive* UTC timestamp.

    Naive UTC is stored consistently by SQLite, MySQL DATETIME and PostgreSQL
    TIMESTAMP WITHOUT TIME ZONE. Response schemas re-attach the UTC tzinfo.
    """
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    """Declarative base shared by every model and by Alembic metadata."""

    type_annotation_map: dict = {}


def normalize_database_url(url: str) -> str:
    """Normalise common hosting-provider URL schemes to explicit drivers."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("mysql://"):
        return "mysql+pymysql://" + url[len("mysql://") :]
    return url


def build_engine(url: str | None = None) -> Engine:
    """Create an engine with the right pool settings for the chosen dialect."""
    resolved = normalize_database_url(url or settings.DATABASE_URL)
    options: dict = {"pool_pre_ping": True, "future": True}

    if resolved.startswith("sqlite:"):
        options["connect_args"] = {"check_same_thread": False}
        if resolved in {"sqlite:///:memory:", "sqlite://"}:
            options["poolclass"] = StaticPool
    elif resolved.startswith("mysql"):
        # Shared hosts close idle connections aggressively; recycle well below
        # the typical 300s wait_timeout and validate every checkout.
        options["connect_args"] = {"charset": "utf8mb4"}
        options["pool_recycle"] = 280
    elif resolved.startswith("postgresql"):
        options["pool_recycle"] = 1800

    return create_engine(resolved, **options)


engine = build_engine()
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


def get_db() -> Iterator[Session]:
    """Yield a database session and always close it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
