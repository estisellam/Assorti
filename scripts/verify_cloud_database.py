#!/usr/bin/env python3
"""Verify Assorté database connectivity, migrations, and smoke CRUD.

Usage (from project root):

    PYTHONPATH=backend python scripts/verify_cloud_database.py

Uses DATABASE_URL from the environment / .env:
- sqlite:///...     local development (always runnable)
- mssql+pyodbc://…  Somee / cloud SQL Server (requires ODBC Driver 18)

Exit codes:
  0 success
  1 failure
  2 SQL Server URL configured but ODBC driver / connection unavailable
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from uuid import uuid4

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))
os.chdir(PROJECT_ROOT)


def _print(section: str, message: str) -> None:
    print(f"[{section}] {message}")


def main() -> int:
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import inspect, select, text

    from app.config.settings import settings
    from app.core.security import hash_password, verify_password
    from app.database.database import SessionLocal, check_database_connection, create_app_engine
    from app.database.dialects import is_sql_server_url, is_sqlite_url
    from app.models.category import Category
    from app.models.clothing_item import ClothingItem
    from app.models.event import Event
    from app.models.outfit import Outfit
    from app.models.user import User
    from app.repositories.user_repository import UserRepository

    url = settings.database_url
    _print("config", f"ENVIRONMENT={settings.environment}")
    _print("config", f"dialect={settings.database_dialect}")
    _print("config", f"DATABASE_URL driver={url.split('://', 1)[0]}")

    if is_sql_server_url(url):
        try:
            import pyodbc
        except ImportError:
            _print("error", "pyodbc is not installed. Run: pip install -r requirements.txt")
            return 2
        drivers = pyodbc.drivers()
        _print("odbc", f"drivers={drivers or '(none)'}")
        if not any("SQL Server" in driver for driver in drivers):
            _print(
                "error",
                "No ODBC SQL Server driver found. Install "
                "'ODBC Driver 18 for SQL Server' then retry.",
            )
            return 2

    engine = create_app_engine(url)
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        _print("connection", "SQL connection verified.")
    except Exception as exc:  # noqa: BLE001
        _print("connection", f"FAILED: {exc}")
        return 2 if is_sql_server_url(url) else 1
    finally:
        engine.dispose()

    if not check_database_connection():
        _print("connection", "Application engine health check failed.")
        return 1

    alembic_cfg = Config(str(PROJECT_ROOT / "backend" / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(PROJECT_ROOT / "backend" / "alembic"))
    try:
        command.upgrade(alembic_cfg, "head")
        _print("migrations", "alembic upgrade head succeeded.")
    except Exception as exc:  # noqa: BLE001
        _print("migrations", f"FAILED: {exc}")
        return 1

    engine = create_app_engine(url)
    try:
        tables = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()

    required = {
        "users",
        "categories",
        "clothing_items",
        "outfits",
        "outfit_items",
        "events",
        "calendar_events",
        "ai_conversations",
        "ai_messages",
    }
    missing = sorted(required - tables)
    if missing:
        _print("schema", f"Missing tables: {missing}")
        return 1
    _print("schema", f"Required tables present ({len(required)}).")

    session = SessionLocal()
    try:
        user_repo = UserRepository(session)
        email = f"verify_{uuid4().hex[:8]}@example.com"
        password = "VerifyPass123!"
        user = user_repo.create(
            email=email,
            password_hash=hash_password(password),
            display_name="Cloud Verify",
        )
        user.style_preferences = {"palette": ["navy"], "favorite": True}
        session.add(user)
        session.commit()

        loaded = user_repo.get_by_email(email)
        assert loaded is not None
        assert verify_password(password, loaded.password_hash)
        assert loaded.style_preferences is not None
        _print("crud", f"Registration/login hash OK ({loaded.email}).")

        category = session.scalar(select(Category).where(Category.is_system == True))  # noqa: E712
        if category is None:
            category = Category(
                id=uuid4(),
                name=f"Verify-{uuid4().hex[:6]}",
                slug=f"verify-{uuid4().hex[:6]}",
                is_system=True,
            )
            session.add(category)
            session.flush()

        item = ClothingItem(
            id=uuid4(),
            user_id=user.id,
            category_id=category.id,
            name="Verify Shirt",
            color="white",
            tags=["smoke", "test"],
            fashion_metadata={"category": "top", "score": 0.9},
            is_favorite=True,
            analysis_status="pending",
        )
        outfit = Outfit(
            id=uuid4(),
            user_id=user.id,
            name="Verify Outfit",
            occasion="casual",
            is_favorite=False,
        )
        event = Event(
            id=uuid4(),
            aggregate_type="ClothingItem",
            aggregate_id=str(item.id),
            event_type="ClothingCreated",
            version=1,
            payload={"name": item.name},
            event_metadata={"source": "verify_cloud_database"},
            user_id=user.id,
        )
        session.add_all([item, outfit, event])
        session.commit()

        reloaded_item = session.get(ClothingItem, item.id)
        reloaded_event = session.get(Event, event.id)
        assert reloaded_item is not None
        assert reloaded_item.is_favorite is True
        assert reloaded_item.tags == ["smoke", "test"]
        assert reloaded_item.fashion_metadata is not None
        assert reloaded_event is not None
        assert reloaded_event.version == 1
        assert reloaded_event.event_metadata.get("source") == "verify_cloud_database"
        _print(
            "crud",
            "Clothing/Outfit/Event Store OK "
            f"(uuids, bools, json, versions on {settings.database_dialect}).",
        )
    except Exception as exc:  # noqa: BLE001
        session.rollback()
        _print("crud", f"FAILED: {exc}")
        return 1
    finally:
        session.close()

    mode = "SQLite (local)" if is_sqlite_url(url) else "SQL Server (cloud)"
    _print("done", f"Validation succeeded against {mode}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
