from collections.abc import Generator
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    """Shared declarative base for all SQLAlchemy ORM models."""


def normalize_database_url(raw_url: str) -> str:
    """Ensure PostgreSQL URLs use SQLAlchemy's psycopg v3 driver.

    Neon provides URLs starting with ``postgresql://`` (or legacy ``postgres://``).
    Converting the scheme to ``postgresql+psycopg://`` guarantees SQLAlchemy uses
    the installed ``psycopg`` v3 driver while preserving SSL query parameters.
    """
    url = raw_url.strip()
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    """Lazily construct the SQLAlchemy engine so imports work without a live DB."""
    global _engine
    if _engine is None:
        if not settings.database_url.strip():
            raise RuntimeError(
                "DATABASE_URL is not set. Add your Neon PostgreSQL connection string "
                "to backend/.env before connecting to the database."
            )
        normalized_url = normalize_database_url(settings.database_url)
        _engine = create_engine(
            normalized_url,
            pool_pre_ping=True,   # Handles Neon scale-to-zero dropped connections
            pool_recycle=300,     # Recycle connections every 5 minutes
            pool_size=5,
            max_overflow=5,
            future=True,
        )
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    """Return a configured sessionmaker bound to the shared engine."""
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(
            bind=get_engine(),
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )
    return _SessionLocal


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding one database session per request."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()
