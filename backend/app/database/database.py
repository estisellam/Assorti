"""SQLAlchemy engine and session factory."""

from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.engine.url import make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import QueuePool

from app.config.settings import settings
from app.database.connect_retry import connect_with_retry
from app.database.dialects import (
    build_connect_args,
    dialect_name_from_url,
    is_sql_server_url,
    is_sqlite_url,
    normalize_database_url,
)

# Re-export for Alembic and callers that import from database.py.
__all__ = [
    "Base",
    "SessionLocal",
    "build_connect_args",
    "check_database_connection",
    "create_app_engine",
    "engine",
    "get_active_dialect_name",
    "get_db",
    "resolve_database_url",
    "warmup_database_connection",
]

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Base(DeclarativeBase):
    """Base class for SQLAlchemy ORM models."""


def resolve_database_url(database_url: str) -> str:
    """Resolve and normalize DATABASE_URL for the active environment."""
    normalized = normalize_database_url(database_url)
    url = make_url(normalized)

    if not url.drivername.startswith("sqlite"):
        return normalized

    if url.database in (None, "", ":memory:"):
        return normalized

    database_path = Path(url.database)
    if not database_path.is_absolute():
        database_path = (PROJECT_ROOT / database_path).resolve()

    database_path.parent.mkdir(parents=True, exist_ok=True)
    return str(url.set(database=str(database_path)))


def create_app_engine(database_url: str | None = None) -> Engine:
    """Create a SQLAlchemy engine configured for PostgreSQL, SQLite, or SQL Server."""
    resolved_url = resolve_database_url(database_url or settings.database_url)
    engine_kwargs: dict[str, object] = {
        "connect_args": build_connect_args(resolved_url),
        "echo": settings.debug,
        "pool_pre_ping": True,
    }

    if is_sqlite_url(resolved_url):
        # SQLite uses StaticPool / NullPool defaults; avoid remote pool settings.
        pass
    else:
        # QueuePool is the SQLAlchemy default for PostgreSQL and other client/server DBs.
        engine_kwargs["poolclass"] = QueuePool
        engine_kwargs["pool_size"] = settings.database_pool_size
        engine_kwargs["max_overflow"] = settings.database_max_overflow
        engine_kwargs["pool_recycle"] = settings.database_pool_recycle_seconds
        engine_kwargs["pool_timeout"] = settings.database_pool_timeout_seconds
        if is_sql_server_url(resolved_url):
            # Faster multi-row inserts via pyodbc when supported by the driver.
            engine_kwargs["fast_executemany"] = True

    return create_engine(resolved_url, **engine_kwargs)


engine = create_app_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session and ensure it is closed after use."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_connection() -> bool:
    """Return True when the database is reachable."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def warmup_database_connection() -> bool:
    """Retry connecting at startup while Docker Postgres or a remote DB comes up."""
    if settings.is_sqlite:
        return check_database_connection()

    def _ping() -> bool:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True

    try:
        return connect_with_retry(
            _ping,
            attempts=settings.database_connect_retry_attempts,
            delay_seconds=settings.database_connect_retry_delay_seconds,
        )
    except Exception:
        return False


def get_active_dialect_name() -> str:
    """Return the dialect name for the configured DATABASE_URL."""
    return dialect_name_from_url(settings.database_url)
