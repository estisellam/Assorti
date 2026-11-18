#!/usr/bin/env python3
"""One-time Azure SQL Server → local PostgreSQL data migration for Assorté.

Copies application tables in FK-safe order, merges seeded categories without
duplicating unique name/slug rows, and syncs any PostgreSQL sequences.

Properties:
  - Never writes to Azure SQL (source is read-only)
  - Single target transaction: any error rolls back the whole copy
  - Categories use INSERT ... ON CONFLICT DO NOTHING and slug/name remapping
  - Idempotent for other tables: existing PostgreSQL primary keys are skipped
  - Prints per-table row counts and a final summary

Usage (from project root):

    PYTHONPATH=backend python backend/scripts/migrate_azure_to_postgres.py

    PYTHONPATH=backend python backend/scripts/migrate_azure_to_postgres.py --dry-run

Environment:
  AZURE_DATABASE_URL   Azure SQL source (mssql+pyodbc://...)
  DATABASE_URL         PostgreSQL target (default: local Docker URL)
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator
from uuid import UUID

BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND_ROOT))
os.chdir(PROJECT_ROOT)

# FK-safe copy order (parents before children). alembic_version is excluded.
MIGRATION_TABLE_NAMES: tuple[str, ...] = (
    "users",
    "categories",
    "clothing_items",
    "outfits",
    "outfit_items",
    "ai_conversations",
    "ai_messages",
    "calendar_events",
    "events",
)

DEFAULT_POSTGRES_URL = (
    "postgresql+psycopg2://assorti:assorti_pass@localhost:5432/assorti_db"
)
FALLBACK_AZURE_DATABASE_URL = (
    "mssql+pyodbc://assorteadmin:huqga6-noxtot-pecdyW@"
    "assorte-sql-esther.database.windows.net:1433/free-sql-db-1011062"
    "?driver=ODBC+Driver+18+for+SQL+Server&Encrypt=yes&TrustServerCertificate=no"
)
DEFAULT_BATCH_SIZE = 200


@dataclass
class TableResult:
    """Per-table migration counters."""

    table: str
    source_count: int = 0
    target_before: int = 0
    inserted: int = 0
    skipped: int = 0
    remapped: int = 0
    target_after: int = 0
    error: str | None = None


@dataclass
class MigrationSummary:
    """Aggregate migration outcome."""

    results: list[TableResult] = field(default_factory=list)
    aborted: bool = False
    abort_reason: str | None = None
    sequences_updated: list[str] = field(default_factory=list)

    @property
    def total_inserted(self) -> int:
        return sum(item.inserted for item in self.results)

    @property
    def total_skipped(self) -> int:
        return sum(item.skipped for item in self.results)


def _print(section: str, message: str) -> None:
    print(f"[{section}] {message}", flush=True)


def _explain_azure_error(exc: BaseException) -> str:
    """Return a clearer message for common Azure SQL connectivity failures."""
    message = str(exc)
    lowered = message.lower()
    if "40615" in message or "firewall" in lowered:
        return (
            "Azure SQL firewall blocked this client IP. Add the IP in the Azure "
            "portal (SQL server → Networking → Firewall rules) and re-run.\n"
            f"{exc}"
        )
    return message


def _safe_url(database_url: str) -> str:
    from sqlalchemy.engine import make_url

    parsed = make_url(database_url)
    host = parsed.host or "localhost"
    port = f":{parsed.port}" if parsed.port else ""
    database = parsed.database or ""
    return f"{parsed.drivername}://{host}{port}/{database}"


def _as_uuid(value: Any) -> UUID:
    """Normalize SQL Server UNIQUEIDENTIFIER / string / 16-byte GUID values."""
    if isinstance(value, UUID):
        return value
    if isinstance(value, memoryview):
        value = bytes(value)
    if isinstance(value, (bytes, bytearray)) and len(value) == 16:
        return UUID(bytes_le=bytes(value))
    return UUID(str(value))


def _uuid_column_names(table: Any) -> set[str]:
    from sqlalchemy import Uuid

    return {column.name for column in table.columns if isinstance(column.type, Uuid)}


def _json_column_names(table: Any) -> set[str]:
    from sqlalchemy import JSON

    return {column.name for column in table.columns if isinstance(column.type, JSON)}


def _boolean_column_names(table: Any) -> set[str]:
    from sqlalchemy import Boolean

    return {column.name for column in table.columns if isinstance(column.type, Boolean)}


def _normalize_row(
    row: dict[str, Any],
    *,
    uuid_columns: set[str],
    json_columns: set[str],
    boolean_columns: set[str],
    column_names: list[str],
) -> dict[str, Any]:
    """Normalize one Azure row for PostgreSQL insertion."""
    normalized: dict[str, Any] = {}
    for key in column_names:
        if key not in row:
            continue
        value = row[key]
        if value is None:
            normalized[key] = None
            continue
        if key in uuid_columns:
            normalized[key] = _as_uuid(value)
            continue
        if key in boolean_columns:
            normalized[key] = bool(value) if not isinstance(value, bool) else value
            continue
        if key in json_columns:
            if isinstance(value, str):
                normalized[key] = json.loads(value) if value else None
            elif isinstance(value, (dict, list)):
                normalized[key] = json.loads(json.dumps(value, default=str))
            else:
                normalized[key] = value
            continue
        if isinstance(value, memoryview):
            normalized[key] = bytes(value)
            continue
        normalized[key] = value
    return normalized


def _open_azure_engine(source_url: str):
    from app.database.database import create_app_engine
    from app.database.dialects import is_sql_server_url, normalize_database_url

    normalized = normalize_database_url(source_url)
    if not is_sql_server_url(normalized):
        raise ValueError(
            "Source must be an Azure SQL / SQL Server URL (mssql+pyodbc://...). "
            f"Got: {normalized.split('://', 1)[0]!r}"
        )
    return create_app_engine(normalized)


def _open_postgres_engine(target_url: str):
    from app.database.database import create_app_engine
    from app.database.dialects import is_postgresql_url, normalize_database_url

    normalized = normalize_database_url(target_url)
    if not is_postgresql_url(normalized):
        raise ValueError(
            "Target must be a PostgreSQL URL (postgresql+psycopg2://...). "
            f"Got: {normalized.split('://', 1)[0]!r}"
        )
    return create_app_engine(normalized)


def _table_by_name() -> dict[str, Any]:
    import app.models  # noqa: F401
    from app.database.database import Base

    return {table.name: table for table in Base.metadata.sorted_tables}


def _count_rows(connection: Any, table: Any) -> int:
    from sqlalchemy import func, select

    return int(connection.execute(select(func.count()).select_from(table)).scalar_one())


def _existing_primary_keys(connection: Any, table: Any) -> set[UUID]:
    from sqlalchemy import select

    pk_columns = list(table.primary_key.columns)
    if len(pk_columns) != 1:
        raise RuntimeError(f"Table {table.name} must have a single-column primary key.")
    rows = connection.execute(select(pk_columns[0])).scalars().all()
    keys: set[UUID] = set()
    for value in rows:
        if value is None:
            continue
        keys.add(_as_uuid(value))
    return keys


def _shared_column_names(source_conn: Any, table: Any) -> list[str]:
    from sqlalchemy import inspect

    source_names = {
        column["name"] for column in inspect(source_conn).get_columns(table.name)
    }
    return [column.name for column in table.columns if column.name in source_names]


def _iter_source_batches(
    source_conn: Any,
    table: Any,
    column_names: list[str],
    batch_size: int,
) -> Iterator[list[dict[str, Any]]]:
    from sqlalchemy import select

    pk = list(table.primary_key.columns)[0]
    selected = [table.c[name] for name in column_names]
    offset = 0
    while True:
        rows = (
            source_conn.execute(
                select(*selected).order_by(pk).offset(offset).limit(batch_size)
            )
            .mappings()
            .all()
        )
        if not rows:
            break
        yield [dict(row) for row in rows]
        offset += batch_size


def _insert_chunk(target_conn: Any, table: Any, chunk: list[dict[str, Any]]) -> None:
    from sqlalchemy import insert

    if not chunk:
        return
    target_conn.execute(insert(table), chunk)


def _insert_categories_merge(
    target_conn: Any,
    table: Any,
    chunk: list[dict[str, Any]],
) -> None:
    """Insert categories, ignoring PK / unique name / unique slug conflicts."""
    from sqlalchemy.dialects.postgresql import insert as pg_insert

    if not chunk:
        return
    statement = pg_insert(table).values(chunk).on_conflict_do_nothing()
    target_conn.execute(statement)


def build_category_id_remap(
    source_conn: Any,
    target_conn: Any,
    categories: Any,
) -> dict[UUID, UUID]:
    """Map Azure category ids onto PostgreSQL ids that share slug or name."""
    from sqlalchemy import select

    source_rows = source_conn.execute(
        select(categories.c.id, categories.c.slug, categories.c.name)
    ).mappings().all()
    target_rows = target_conn.execute(
        select(categories.c.id, categories.c.slug, categories.c.name)
    ).mappings().all()
    by_slug = {str(row["slug"]): _as_uuid(row["id"]) for row in target_rows}
    by_name = {str(row["name"]): _as_uuid(row["id"]) for row in target_rows}

    remap: dict[UUID, UUID] = {}
    for row in source_rows:
        source_id = _as_uuid(row["id"])
        mapped = by_slug.get(str(row["slug"])) or by_name.get(str(row["name"])) or source_id
        remap[source_id] = mapped
    return remap


def migrate_table(
    *,
    source_conn: Any,
    target_conn: Any,
    table: Any,
    dry_run: bool,
    batch_size: int,
    category_remap: dict[UUID, UUID] | None,
) -> TableResult:
    """Copy one table from Azure SQL into PostgreSQL."""
    result = TableResult(table=table.name)
    result.source_count = _count_rows(source_conn, table)
    result.target_before = _count_rows(target_conn, table)

    pk_name = list(table.primary_key.columns)[0].name
    uuid_columns = _uuid_column_names(table)
    json_columns = _json_column_names(table)
    boolean_columns = _boolean_column_names(table)
    column_names = _shared_column_names(source_conn, table)
    existing = set() if table.name == "categories" else _existing_primary_keys(
        target_conn, table
    )

    pending: list[dict[str, Any]] = []
    for batch in _iter_source_batches(source_conn, table, column_names, batch_size):
        for mapping in batch:
            row = _normalize_row(
                mapping,
                uuid_columns=uuid_columns,
                json_columns=json_columns,
                boolean_columns=boolean_columns,
                column_names=column_names,
            )
            pk_value = _as_uuid(row[pk_name]) if pk_name in uuid_columns else row[pk_name]
            if table.name != "categories" and pk_value in existing:
                result.skipped += 1
                continue
            if (
                table.name == "clothing_items"
                and category_remap
                and row.get("category_id") is not None
            ):
                source_category_id = _as_uuid(row["category_id"])
                mapped_id = category_remap.get(source_category_id, source_category_id)
                if mapped_id != source_category_id:
                    result.remapped += 1
                row["category_id"] = mapped_id
            pending.append(row)

    if dry_run:
        if table.name == "categories":
            result.skipped = result.target_before
            result.inserted = max(result.source_count - result.skipped, 0)
        else:
            result.inserted = len(pending)
        result.target_after = result.target_before
        return result

    if table.name == "categories":
        for index in range(0, len(pending), batch_size):
            _insert_categories_merge(
                target_conn, table, pending[index : index + batch_size]
            )
        result.target_after = _count_rows(target_conn, table)
        result.inserted = max(result.target_after - result.target_before, 0)
        result.skipped = max(result.source_count - result.inserted, 0)
        return result

    for index in range(0, len(pending), batch_size):
        _insert_chunk(target_conn, table, pending[index : index + batch_size])
    result.inserted = len(pending)
    result.target_after = _count_rows(target_conn, table)
    return result


def sync_postgres_sequences(
    connection: Any,
    table_names: tuple[str, ...],
) -> list[str]:
    """Set sequences to MAX(column) after copy. UUID PKs have no sequences."""
    updated: list[str] = []
    for table_name in table_names:
        columns = connection.execute(
            text_sequence_columns(),
            {"table_name": table_name},
        ).scalars().all()
        if not columns:
            _print("sequence", f"{table_name}: no serial sequences (UUID primary key)")
            continue
        for column_name in columns:
            safe_table = table_name.replace('"', "")
            safe_column = column_name.replace('"', "")
            sequence_name = connection.execute(
                text_pg_get_serial_sequence(),
                {"tbl": f"public.{safe_table}", "col": safe_column},
            ).scalar()
            if not sequence_name:
                continue
            new_value = connection.execute(
                text_setval(safe_table, safe_column),
                {"seq": sequence_name},
            ).scalar()
            label = f"{table_name}.{column_name}={new_value}"
            updated.append(label)
            _print("sequence", f"synced {label}")
    return updated


def text_sequence_columns():
    from sqlalchemy import text

    return text(
        """
        SELECT a.attname
        FROM pg_class t
        JOIN pg_namespace n ON n.oid = t.relnamespace
        JOIN pg_attribute a
            ON a.attrelid = t.oid AND a.attnum > 0 AND NOT a.attisdropped
        WHERE n.nspname = 'public'
          AND t.relname = :table_name
          AND pg_get_serial_sequence('public.' || t.relname, a.attname) IS NOT NULL
        """
    )


def text_pg_get_serial_sequence():
    from sqlalchemy import text

    return text("SELECT pg_get_serial_sequence(:tbl, :col)")


def text_setval(table_name: str, column_name: str):
    from sqlalchemy import text

    return text(
        f'SELECT setval(:seq, COALESCE((SELECT MAX("{column_name}") '
        f'FROM "{table_name}"), 1), true)'
    )


def verify_migration(
    source_conn: Any,
    target_conn: Any,
    tables: dict[str, Any],
    category_remap: dict[UUID, UUID],
) -> list[dict[str, Any]]:
    """Confirm every Azure primary key is present on PostgreSQL (after remap)."""
    report: list[dict[str, Any]] = []
    for name in MIGRATION_TABLE_NAMES:
        table = tables[name]
        source_pks = _existing_primary_keys(source_conn, table)
        target_pks = _existing_primary_keys(target_conn, table)
        if name == "categories":
            expected = {category_remap.get(pk, pk) for pk in source_pks}
            missing = expected - target_pks
        else:
            missing = source_pks - target_pks
        report.append(
            {
                "table": name,
                "source_count": _count_rows(source_conn, table),
                "target_count": _count_rows(target_conn, table),
                "missing_pks": len(missing),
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
    print("=" * 80)
    print("AZURE SQL → POSTGRESQL MIGRATION SUMMARY")
    print("=" * 80)
    print(
        f"{'table':<20} {'source':>8} {'before':>8} {'inserted':>9} "
        f"{'skipped':>8} {'remap':>6} {'after':>8}"
    )
    print("-" * 80)
    for item in summary.results:
        status = f"  ERROR: {item.error}" if item.error else ""
        print(
            f"{item.table:<20} {item.source_count:>8} {item.target_before:>8} "
            f"{item.inserted:>9} {item.skipped:>8} {item.remapped:>6} "
            f"{item.target_after:>8}{status}"
        )
    print("-" * 80)
    print(
        f"{'TOTAL':<20} {'':>8} {'':>8} {summary.total_inserted:>9} "
        f"{summary.total_skipped:>8}"
    )
    if summary.sequences_updated:
        print()
        print("SEQUENCES:", ", ".join(summary.sequences_updated))
    if summary.aborted:
        print(f"\nABORTED: {summary.abort_reason}")
    if coverage_report is not None:
        print()
        print("VERIFICATION (Azure PKs must exist on PostgreSQL)")
        print("-" * 80)
        all_ok = True
        for row in coverage_report:
            mark = "OK" if row["ok"] else "MISSING"
            if not row["ok"]:
                all_ok = False
            print(
                f"{row['table']:<20} azure={row['source_count']:<5} "
                f"postgres={row['target_count']:<5} "
                f"missing_pks={row['missing_pks']:<4} {mark}"
            )
        print("-" * 80)
        print(
            "VERIFICATION:",
            "PASSED" if all_ok and not summary.aborted else "FAILED",
        )
    print("=" * 80)


def parse_args() -> argparse.Namespace:
    from app.config.settings import settings

    parser = argparse.ArgumentParser(
        description="Migrate Assorté data from Azure SQL to local PostgreSQL.",
    )
    parser.add_argument(
        "--source",
        default=(
            os.getenv("AZURE_DATABASE_URL")
            or os.getenv("SOURCE_DATABASE_URL")
            or FALLBACK_AZURE_DATABASE_URL
        ),
        help="Azure SQL source URL. Defaults to AZURE_DATABASE_URL or fallback credentials.",
    )
    parser.add_argument(
        "--target",
        default=(
            os.getenv("TARGET_DATABASE_URL")
            or os.getenv("DATABASE_URL")
            or settings.database_url
            or DEFAULT_POSTGRES_URL
        ),
        help="PostgreSQL target URL. Defaults to DATABASE_URL.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=DEFAULT_BATCH_SIZE,
        help=f"Rows per read/write batch (default: {DEFAULT_BATCH_SIZE}).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Count inserts/skips without writing to PostgreSQL.",
    )
    return parser.parse_args()


def _ping(engine: Any) -> None:
    from sqlalchemy import text

    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
        connection.commit()


def main() -> int:
    from app.config.settings import settings
    from app.database.connect_retry import connect_with_retry
    from sqlalchemy import text

    args = parse_args()
    if not args.source or not args.target:
        _print("error", "Both source (Azure) and target (PostgreSQL) URLs are required.")
        return 2
    if args.batch_size < 1:
        _print("error", "--batch-size must be >= 1")
        return 2

    _print("config", f"source={_safe_url(args.source)}")
    _print("config", f"target={_safe_url(args.target)}")
    _print("config", f"batch_size={args.batch_size} dry_run={args.dry_run}")

    try:
        source_engine = _open_azure_engine(args.source)
        target_engine = _open_postgres_engine(args.target)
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
    category_remap: dict[UUID, UUID] = {}

    try:
        _print("source", "Connecting to Azure SQL (retries if the database is paused)…")
        connect_with_retry(
            _ping,
            (source_engine,),
            attempts=settings.database_connect_retry_attempts,
            delay_seconds=settings.database_connect_retry_delay_seconds,
        )
        _print("source", "Azure SQL connection verified.")
        _ping(target_engine)
        _print("target", "PostgreSQL connection verified.")

        with source_engine.connect() as source_conn:
            source_conn.execute(text("SELECT 1"))

            if args.dry_run:
                with target_engine.connect() as target_conn:
                    category_remap = build_category_id_remap(
                        source_conn, target_conn, tables["categories"]
                    )
                    for name in MIGRATION_TABLE_NAMES:
                        table = tables[name]
                        remap = category_remap if name == "clothing_items" else None
                        _print("migrate", f"Planning {name}…")
                        result = migrate_table(
                            source_conn=source_conn,
                            target_conn=target_conn,
                            table=table,
                            dry_run=True,
                            batch_size=args.batch_size,
                            category_remap=remap,
                        )
                        summary.results.append(result)
                        _print(
                            "migrate",
                            f"{name}: would_insert={result.inserted} "
                            f"would_skip={result.skipped} source={result.source_count}",
                        )
            else:
                with target_engine.begin() as target_conn:
                    for name in MIGRATION_TABLE_NAMES:
                        table = tables[name]
                        _print("migrate", f"Copying {name}…")
                        try:
                            if name == "clothing_items":
                                category_remap = build_category_id_remap(
                                    source_conn, target_conn, tables["categories"]
                                )
                            result = migrate_table(
                                source_conn=source_conn,
                                target_conn=target_conn,
                                table=table,
                                dry_run=False,
                                batch_size=args.batch_size,
                                category_remap=(
                                    category_remap if name == "clothing_items" else None
                                ),
                            )
                        except Exception as exc:  # noqa: BLE001
                            summary.results.append(TableResult(table=name, error=str(exc)))
                            summary.aborted = True
                            summary.abort_reason = f"{name}: {exc}"
                            _print("error", summary.abort_reason)
                            raise
                        summary.results.append(result)
                        extra = (
                            f" remapped_category_id={result.remapped}"
                            if result.remapped
                            else ""
                        )
                        _print(
                            "migrate",
                            f"{name}: inserted={result.inserted} "
                            f"skipped={result.skipped} source={result.source_count}"
                            f"{extra}",
                        )
                    if not category_remap:
                        category_remap = build_category_id_remap(
                            source_conn, target_conn, tables["categories"]
                        )
                    summary.sequences_updated = sync_postgres_sequences(
                        target_conn, MIGRATION_TABLE_NAMES
                    )

                if not summary.aborted:
                    with target_engine.connect() as target_conn:
                        coverage_report = verify_migration(
                            source_conn,
                            target_conn,
                            tables,
                            category_remap,
                        )
                        if any(not row["ok"] for row in coverage_report):
                            summary.aborted = True
                            summary.abort_reason = (
                                "Verification failed: one or more Azure primary keys "
                                "are missing on PostgreSQL."
                            )
    except Exception as exc:  # noqa: BLE001
        if not summary.aborted:
            summary.aborted = True
            summary.abort_reason = _explain_azure_error(exc)
            _print("error", summary.abort_reason)
    finally:
        source_engine.dispose()
        target_engine.dispose()

    print_summary(summary, coverage_report)

    if summary.aborted:
        return 1
    if args.dry_run:
        _print("done", "Dry run complete — no rows were written to PostgreSQL.")
        return 0
    _print("done", "Migration complete. Azure SQL was not modified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
