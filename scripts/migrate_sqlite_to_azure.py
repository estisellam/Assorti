#!/usr/bin/env python3
"""One-time SQLite → Azure SQL Server data migration for Assorté.

Copies all application tables while preserving primary keys, foreign keys,
timestamps, Event Store rows, and read-model projections.

Properties:
  - Never writes to the SQLite source (opened read-only when possible)
  - Idempotent: existing target primary keys are skipped (duplicate detection)
  - Each table is migrated inside a transaction; errors roll back that table
  - Prints a per-table and overall summary
  - Verifies row counts after migration

Usage (from project root):

    PYTHONPATH=backend python scripts/migrate_sqlite_to_azure.py

    PYTHONPATH=backend python scripts/migrate_sqlite_to_azure.py \\
        --source sqlite:///./database/assorti.db \\
        --target \"mssql+pyodbc://...\"

    PYTHONPATH=backend python scripts/migrate_sqlite_to_azure.py --dry-run

Environment:
  SOURCE_DATABASE_URL  optional override for SQLite (default: local assorti.db)
  DATABASE_URL         used as Azure target when --target is omitted
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import UUID

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))
os.chdir(PROJECT_ROOT)

# FK-safe copy order (parents before children). alembic_version is intentionally excluded.
MIGRATION_TABLE_NAMES: tuple[str, ...] = (
    "users",
    "categories",
    "clothing_items",
    "outfits",
    "outfit_items",
    "calendar_events",
    "ai_conversations",
    "ai_messages",
    "events",
)

DEFAULT_SOURCE_URL = "sqlite:///./database/assorti.db"


@dataclass
class TableResult:
    """Per-table migration counters."""

    table: str
    source_count: int = 0
    target_before: int = 0
    inserted: int = 0
    skipped_duplicates: int = 0
    target_after: int = 0
    error: str | None = None


@dataclass
class MigrationSummary:
    """Aggregate migration outcome."""

    results: list[TableResult] = field(default_factory=list)
    aborted: bool = False
    abort_reason: str | None = None

    @property
    def total_inserted(self) -> int:
        return sum(item.inserted for item in self.results)

    @property
    def total_skipped(self) -> int:
        return sum(item.skipped_duplicates for item in self.results)


def _print(section: str, message: str) -> None:
    print(f"[{section}] {message}")


def _normalize_row(row: dict[str, Any], *, uuid_columns: set[str]) -> dict[str, Any]:
    """Normalize one source row for insertion into the target table."""
    normalized: dict[str, Any] = {}
    for key, value in row.items():
        if value is None:
            normalized[key] = None
            continue
        if key in uuid_columns:
            if isinstance(value, UUID):
                normalized[key] = value
            else:
                normalized[key] = UUID(str(value))
            continue
        if isinstance(value, (dict, list)):
            normalized[key] = json.loads(json.dumps(value, default=str))
            continue
        if isinstance(value, memoryview):
            normalized[key] = bytes(value)
            continue
        normalized[key] = value
    return normalized


def _uuid_column_names(table: Any) -> set[str]:
    from sqlalchemy import Uuid

    names: set[str] = set()
    for column in table.columns:
        if isinstance(column.type, Uuid):
            names.add(column.name)
    return names


def _open_sqlite_engine(source_url: str):
    """Open the SQLite source engine without mutating the database file."""
    from sqlalchemy import create_engine, event
    from sqlalchemy.engine import make_url

    from app.database.database import resolve_database_url
    from app.database.dialects import is_sqlite_url

    resolved = resolve_database_url(source_url)
    if not is_sqlite_url(resolved):
        raise ValueError(f"Source must be a SQLite URL, got: {source_url!r}")

    url = make_url(resolved)
    db_path = Path(url.database or "")
    if not db_path.exists():
        raise FileNotFoundError(f"SQLite database not found: {db_path}")

    engine = create_engine(
        f"sqlite:///{db_path.resolve()}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _sqlite_reject_writes(dbapi_connection, _connection_record) -> None:  # noqa: ANN001
        """Block accidental writes so the SQLite file stays unchanged."""
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA query_only = ON")
        cursor.close()

    return engine


def _open_target_engine(target_url: str):
    from app.database.database import create_app_engine
    from app.database.dialects import is_sql_server_url

    if not is_sql_server_url(target_url):
        raise ValueError(
            "Target must be a SQL Server / Azure URL (mssql+pyodbc://...). "
            f"Got: {target_url.split('://', 1)[0]!r}"
        )
    return create_app_engine(target_url)


def _table_by_name() -> dict[str, Any]:
    import app.models  # noqa: F401
    from app.database.database import Base

    return {table.name: table for table in Base.metadata.sorted_tables}


def _count_rows(connection: Any, table: Any) -> int:
    from sqlalchemy import func, select

    return int(connection.execute(select(func.count()).select_from(table)).scalar_one())


def _existing_primary_keys(connection: Any, table: Any) -> set[Any]:
    from sqlalchemy import select

    pk_columns = list(table.primary_key.columns)
    if len(pk_columns) != 1:
        raise RuntimeError(f"Table {table.name} must have a single-column primary key.")
    pk_col = pk_columns[0]
    rows = connection.execute(select(pk_col)).scalars().all()
    keys: set[Any] = set()
    for value in rows:
        if value is None:
            continue
        if isinstance(value, UUID):
            keys.add(value)
        else:
            try:
                keys.add(UUID(str(value)))
            except ValueError:
                keys.add(value)
    return keys


def migrate_table(
    *,
    source_conn: Any,
    target_conn: Any,
    table: Any,
    dry_run: bool,
) -> TableResult:
    """Copy one table from SQLite to Azure, skipping existing primary keys."""
    from sqlalchemy import insert, select

    result = TableResult(table=table.name)
    result.source_count = _count_rows(source_conn, table)
    result.target_before = _count_rows(target_conn, table)

    pk_name = list(table.primary_key.columns)[0].name
    uuid_columns = _uuid_column_names(table)
    existing = _existing_primary_keys(target_conn, table)

    source_rows = source_conn.execute(select(table)).mappings().all()
    to_insert: list[dict[str, Any]] = []

    for mapping in source_rows:
        row = dict(mapping)
        pk_value = row[pk_name]
        if pk_name in uuid_columns:
            pk_value = UUID(str(pk_value))
        if pk_value in existing:
            result.skipped_duplicates += 1
            continue
        to_insert.append(_normalize_row(row, uuid_columns=uuid_columns))

    if dry_run:
        result.inserted = len(to_insert)
        result.target_after = result.target_before
        return result

    if to_insert:
        # Chunk inserts to keep payloads reasonable for pyodbc.
        chunk_size = 200
        for index in range(0, len(to_insert), chunk_size):
            chunk = to_insert[index : index + chunk_size]
            target_conn.execute(insert(table), chunk)
        result.inserted = len(to_insert)

    result.target_after = _count_rows(target_conn, table)
    return result


def verify_migration(
    source_conn: Any,
    target_conn: Any,
    tables: dict[str, Any],
) -> list[dict[str, Any]]:
    """Verify every SQLite primary key exists on Azure; report counts."""
    report: list[dict[str, Any]] = []
    for name in MIGRATION_TABLE_NAMES:
        table = tables[name]
        source_count = _count_rows(source_conn, table)
        target_count = _count_rows(target_conn, table)
        source_pks = _existing_primary_keys(source_conn, table)
        target_pks = _existing_primary_keys(target_conn, table)
        missing = source_pks - target_pks
        report.append(
            {
                "table": name,
                "source_count": source_count,
                "target_count": target_count,
                "missing_pks": len(missing),
                "extra_pks": len(target_pks - source_pks),
                "ok": len(missing) == 0,
            }
        )
    return report


def print_summary(
    summary: MigrationSummary,
    coverage_report: list[dict[str, Any]] | None,
) -> None:
    """Print human-readable migration summary."""
    print()
    print("=" * 72)
    print("MIGRATION SUMMARY")
    print("=" * 72)
    print(
        f"{'table':<20} {'source':>8} {'before':>8} {'inserted':>9} {'skipped':>8} {'after':>8}"
    )
    print("-" * 72)
    for item in summary.results:
        status = ""
        if item.error:
            status = f"  ERROR: {item.error}"
        print(
            f"{item.table:<20} {item.source_count:>8} {item.target_before:>8} "
            f"{item.inserted:>9} {item.skipped_duplicates:>8} {item.target_after:>8}{status}"
        )
    print("-" * 72)
    print(
        f"{'TOTAL':<20} {'':>8} {'':>8} {summary.total_inserted:>9} "
        f"{summary.total_skipped:>8}"
    )
    if summary.aborted:
        print(f"\nABORTED: {summary.abort_reason}")
    if coverage_report is not None:
        print()
        print("VERIFICATION (every SQLite PK must exist on Azure)")
        print("-" * 72)
        all_ok = True
        for row in coverage_report:
            mark = "OK" if row["ok"] else "MISSING"
            if not row["ok"]:
                all_ok = False
            print(
                f"{row['table']:<20} sqlite={row['source_count']:<5} "
                f"azure={row['target_count']:<5} missing_pks={row['missing_pks']:<4} "
                f"extra_on_azure={row['extra_pks']:<4} {mark}"
            )
        print("-" * 72)
        print(
            "VERIFICATION:",
            "PASSED" if all_ok and not summary.aborted else "FAILED",
        )
        if any(row["extra_pks"] > 0 for row in coverage_report):
            print(
                "Note: Azure may contain extra rows (e.g. smoke-test users) "
                "beyond the SQLite snapshot; that is OK for idempotent migration."
            )
    print("=" * 72)


def parse_args() -> argparse.Namespace:
    from app.config.settings import settings

    parser = argparse.ArgumentParser(
        description="Migrate Assorté data from SQLite to Azure SQL Server.",
    )
    parser.add_argument(
        "--source",
        default=os.getenv("SOURCE_DATABASE_URL", DEFAULT_SOURCE_URL),
        help="SQLite source URL (read-only). Default: local database/assorti.db",
    )
    default_target = (
        os.getenv("TARGET_DATABASE_URL")
        or os.getenv("DATABASE_URL")
        or settings.database_url
    )
    parser.add_argument(
        "--target",
        default=default_target,
        help="Azure SQL target URL (mssql+pyodbc). Defaults to DATABASE_URL from .env.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Count inserts/skips without writing to Azure.",
    )
    return parser.parse_args()


def main() -> int:
    from sqlalchemy import text

    args = parse_args()
    if not args.target:
        _print(
            "error",
            "No target URL. Set DATABASE_URL / TARGET_DATABASE_URL or pass --target.",
        )
        return 2

    _print("config", f"source={args.source}")
    _print("config", f"target_driver={str(args.target).split('://', 1)[0]}")
    _print("config", f"dry_run={args.dry_run}")

    try:
        source_engine = _open_sqlite_engine(args.source)
        target_engine = _open_target_engine(args.target)
    except Exception as exc:  # noqa: BLE001
        _print("error", f"Failed to open engines: {exc}")
        return 2

    tables = _table_by_name()
    missing = [name for name in MIGRATION_TABLE_NAMES if name not in tables]
    if missing:
        _print("error", f"ORM metadata missing tables: {missing}")
        return 1

    summary = MigrationSummary()
    coverage_report: list[dict[str, Any]] | None = None

    try:
        with source_engine.connect() as source_conn:
            source_conn.execute(text("SELECT 1"))
            _print("source", "SQLite connection verified (query_only).")

            # Health-check target on a short-lived connection first.
            with target_engine.connect() as probe:
                probe.execute(text("SELECT 1"))
                probe.commit()
            _print("target", "Azure SQL connection verified.")

            if args.dry_run:
                with target_engine.connect() as target_conn:
                    for name in MIGRATION_TABLE_NAMES:
                        table = tables[name]
                        _print("migrate", f"Planning {name}…")
                        result = migrate_table(
                            source_conn=source_conn,
                            target_conn=target_conn,
                            table=table,
                            dry_run=True,
                        )
                        summary.results.append(result)
                        _print(
                            "migrate",
                            f"{name}: would_insert={result.inserted} "
                            f"would_skip={result.skipped_duplicates} "
                            f"source={result.source_count}",
                        )
                    # No post-copy verification on dry-run (targets are still empty).
                    coverage_report = None
            else:
                # Single transaction for the full copy — abort rolls back everything
                # from this run. Prior successful runs remain (idempotent skips).
                with target_engine.begin() as target_conn:
                    for name in MIGRATION_TABLE_NAMES:
                        table = tables[name]
                        _print("migrate", f"Copying {name}…")
                        try:
                            result = migrate_table(
                                source_conn=source_conn,
                                target_conn=target_conn,
                                table=table,
                                dry_run=False,
                            )
                        except Exception as exc:  # noqa: BLE001
                            summary.results.append(
                                TableResult(table=name, error=str(exc))
                            )
                            summary.aborted = True
                            summary.abort_reason = f"{name}: {exc}"
                            _print("error", summary.abort_reason)
                            raise
                        summary.results.append(result)
                        _print(
                            "migrate",
                            f"{name}: inserted={result.inserted} "
                            f"skipped={result.skipped_duplicates} "
                            f"source={result.source_count}",
                        )

                if not summary.aborted:
                    with target_engine.connect() as target_conn:
                        coverage_report = verify_migration(
                            source_conn,
                            target_conn,
                            tables,
                        )
                        if any(not row["ok"] for row in coverage_report):
                            summary.aborted = True
                            summary.abort_reason = (
                                "Verification failed: one or more SQLite primary keys "
                                "are missing on Azure."
                            )
    except Exception as exc:  # noqa: BLE001
        if not summary.aborted:
            summary.aborted = True
            summary.abort_reason = str(exc)
            _print("error", summary.abort_reason)
    finally:
        source_engine.dispose()
        target_engine.dispose()

    print_summary(summary, coverage_report)

    if summary.aborted:
        return 1
    if args.dry_run:
        _print("done", "Dry run complete — no rows were written to Azure.")
        return 0
    _print("done", "Migration complete. SQLite was not modified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
