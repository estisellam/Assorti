"""Database dialect helpers for PostgreSQL, SQLite, and SQL Server."""

from __future__ import annotations

from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.sql.elements import TextClause


def is_sqlite_url(database_url: str) -> bool:
    """Return True when the URL targets SQLite."""
    return database_url.strip().lower().startswith("sqlite")


def is_postgresql_url(database_url: str) -> bool:
    """Return True when the URL targets PostgreSQL."""
    lowered = database_url.strip().lower()
    return lowered.startswith("postgres://") or lowered.startswith("postgresql")


def is_sql_server_url(database_url: str) -> bool:
    """Return True when the URL targets Microsoft SQL Server."""
    lowered = database_url.strip().lower()
    return (
        lowered.startswith("mssql")
        or "+pyodbc://" in lowered
        or "sqlserver" in lowered
    )


def normalize_database_url(database_url: str) -> str:
    """Normalize DATABASE_URL for SQLAlchemy (prefer postgresql+psycopg2)."""
    url = database_url.strip()
    if not url:
        raise ValueError("DATABASE_URL must not be empty.")

    if is_sqlite_url(url):
        return url

    if is_postgresql_url(url):
        return _normalize_postgresql_url(url)

    if url.lower().startswith("mssql://"):
        url = "mssql+pyodbc://" + url[len("mssql://") :]
    elif url.lower().startswith("mssql+pyodbc://"):
        pass
    elif is_sql_server_url(url) and "+pyodbc://" not in url.lower():
        # Accept alternate forms such as mssql+aioodbc if already explicit.
        return url

    if not is_sql_server_url(url):
        return url

    return _ensure_sql_server_query_defaults(url)


def _normalize_postgresql_url(database_url: str) -> str:
    """Prefer the explicit psycopg2 driver without changing credentials."""
    lowered = database_url.lower()
    if lowered.startswith("postgres://"):
        return "postgresql+psycopg2://" + database_url[len("postgres://") :]
    if lowered.startswith("postgresql://"):
        return "postgresql+psycopg2://" + database_url[len("postgresql://") :]
    return database_url


def _ensure_sql_server_query_defaults(database_url: str) -> str:
    """Ensure ODBC driver and certificate options exist for Somee/cloud SQL Server."""
    parsed = urlparse(database_url)
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))

    driver = query.get("driver") or query.get("Driver")
    if not driver:
        query["driver"] = "ODBC Driver 18 for SQL Server"

    # Somee and many cloud SQL Server hosts use certificates that require this.
    trust_key = next(
        (key for key in query if key.lower() == "trustservercertificate"),
        None,
    )
    if trust_key is None:
        query["TrustServerCertificate"] = "yes"
    else:
        # Normalize casing for pyodbc.
        value = query.pop(trust_key)
        query["TrustServerCertificate"] = value or "yes"

    # Prefer LoginTimeout for remote Somee connections.
    timeout_key = next((key for key in query if key.lower() == "timeout"), None)
    if timeout_key is None and "LoginTimeout" not in query:
        query["LoginTimeout"] = "30"

    new_query = urlencode(query, safe="+")
    return urlunparse(parsed._replace(query=new_query))


def build_connect_args(database_url: str) -> dict[str, object]:
    """Return driver-specific SQLAlchemy connect arguments."""
    if is_sqlite_url(database_url):
        return {"check_same_thread": False}

    if is_postgresql_url(database_url):
        return {"connect_timeout": 10}

    if is_sql_server_url(database_url):
        # Keep connect args minimal; driver options live in the URL query string.
        return {"timeout": 30}

    return {}


def timestamp_server_default() -> TextClause:
    """Portable CURRENT_TIMESTAMP default for migrations."""
    return text("CURRENT_TIMESTAMP")


def empty_json_server_default(*, dialect_name: str | None = None) -> TextClause:
    """Portable empty JSON object default for migrations."""
    if dialect_name == "postgresql":
        return text("'{}'::json")
    return text("'{}'")


def dialect_name_from_url(database_url: str) -> str:
    """Return a short dialect label for logging and health diagnostics."""
    if is_sqlite_url(database_url):
        return "sqlite"
    if is_postgresql_url(database_url):
        return "postgresql"
    if is_sql_server_url(database_url):
        return "mssql"
    try:
        return make_url(database_url).get_backend_name()
    except Exception:
        return "unknown"
