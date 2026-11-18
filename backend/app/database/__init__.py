"""Database engine, session factory, and dependency helpers."""

from typing import Any

__all__ = [
    "Base",
    "SessionLocal",
    "check_database_connection",
    "engine",
    "get_db",
    "resolve_database_url",
    "warmup_database_connection",
]


def __getattr__(name: str) -> Any:
    """Import engine helpers lazily so utility modules can load without connecting."""
    if name in __all__:
        from app.database import database as database_module

        return getattr(database_module, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
