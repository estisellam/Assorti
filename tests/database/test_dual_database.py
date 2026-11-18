"""Tests for database dialect configuration (PostgreSQL primary, SQLite, SQL Server)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError
from sqlalchemy.dialects import mssql, postgresql, sqlite
from sqlalchemy.pool import QueuePool
from sqlalchemy.schema import CreateTable

from app.config.settings import Settings
from app.database.database import Base, create_app_engine, resolve_database_url
from app.database.dialects import (
    build_connect_args,
    dialect_name_from_url,
    empty_json_server_default,
    is_postgresql_url,
    is_sql_server_url,
    is_sqlite_url,
    normalize_database_url,
)
import app.models  # noqa: F401

POSTGRES_URL = "postgresql+psycopg2://assorti:assorti_pass@localhost:5432/assorti_db"


def test_settings_accept_comma_separated_cors(monkeypatch: pytest.MonkeyPatch) -> None:
    """Comma-separated CORS values must not be decoded as JSON."""
    monkeypatch.setenv(
        "CORS_ORIGINS",
        "http://127.0.0.1:8000,http://localhost:8000",
    )

    configured = Settings(_env_file=None)

    assert configured.cors_origins == [
        "http://127.0.0.1:8000",
        "http://localhost:8000",
    ]


def test_settings_default_to_sqlite(monkeypatch: pytest.MonkeyPatch) -> None:
    """Local default DATABASE_URL uses an isolated SQLite database."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    configured = Settings(_env_file=None)
    assert configured.is_sqlite
    assert configured.database_url == "sqlite:///./database/assorti.db"
    assert configured.database_dialect == "sqlite"


def test_production_requires_configured_secret_key() -> None:
    """Production must reject an unset or placeholder JWT signing key."""
    with pytest.raises(ValidationError, match="SECRET_KEY must be configured"):
        Settings(_env_file=None, environment="production", secret_key="")
    with pytest.raises(ValidationError, match="SECRET_KEY must be configured"):
        Settings(
            _env_file=None,
            environment="production",
            secret_key="replace-with-a-random-local-signing-secret",
        )


def test_development_generates_ephemeral_secret_key() -> None:
    """Development gets an ephemeral key instead of a shared weak default."""
    first = Settings(_env_file=None, environment="development", secret_key="")
    second = Settings(_env_file=None, environment="development", secret_key="")
    assert len(first.secret_key) >= 32
    assert first.secret_key != second.secret_key


class TestDialectHelpers:
    """URL detection and normalization."""

    def test_detects_sqlite(self) -> None:
        assert is_sqlite_url("sqlite:///./database/assorti.db")
        assert not is_sql_server_url("sqlite:///./database/assorti.db")
        assert not is_postgresql_url("sqlite:///./database/assorti.db")
        assert dialect_name_from_url("sqlite:///:memory:") == "sqlite"

    def test_detects_postgresql(self) -> None:
        assert is_postgresql_url(POSTGRES_URL)
        assert not is_sqlite_url(POSTGRES_URL)
        assert not is_sql_server_url(POSTGRES_URL)
        assert dialect_name_from_url(POSTGRES_URL) == "postgresql"

    def test_detects_sql_server(self) -> None:
        url = (
            "mssql+pyodbc://user:publication-user-0003@example.com/db"
            "?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes"
        )
        assert is_sql_server_url(url)
        assert not is_sqlite_url(url)
        assert not is_postgresql_url(url)
        assert dialect_name_from_url(url) == "mssql"

    def test_normalizes_postgres_scheme_to_psycopg2(self) -> None:
        assert (
            normalize_database_url("postgres://assorti:assorti_pass@localhost:5432/assorti_db")
            == POSTGRES_URL
        )
        assert (
            normalize_database_url(
                "postgresql://assorti:assorti_pass@localhost:5432/assorti_db"
            )
            == POSTGRES_URL
        )
        assert normalize_database_url(POSTGRES_URL) == POSTGRES_URL

    def test_normalizes_mssql_scheme_to_pyodbc(self) -> None:
        normalized = normalize_database_url(
            "mssql://user:publication-user-0003@example.com/AssortiDB"
        )
        assert normalized.startswith("mssql+pyodbc://")
        assert "driver=ODBC+Driver+18+for+SQL+Server" in normalized
        assert "TrustServerCertificate=yes" in normalized

    def test_sqlite_connect_args(self) -> None:
        assert build_connect_args("sqlite:///:memory:") == {"check_same_thread": False}

    def test_postgresql_connect_args(self) -> None:
        assert build_connect_args(POSTGRES_URL) == {"connect_timeout": 10}

    def test_sql_server_connect_args(self) -> None:
        args = build_connect_args("mssql+pyodbc://u:p@h/db?driver=ODBC+Driver+18+for+SQL+Server")
        assert args.get("timeout") == 30

    def test_empty_json_default_casts_on_postgresql(self) -> None:
        assert str(empty_json_server_default(dialect_name="postgresql")) == "'{}'::json"
        assert str(empty_json_server_default()) == "'{}'"


class TestEngineFactory:
    """Engine creation switches by DATABASE_URL."""

    def test_sqlite_engine_resolves_relative_path(self, tmp_path) -> None:
        db_file = tmp_path / "nested" / "test.db"
        url = f"sqlite:///{db_file}"
        engine = create_app_engine(url)
        try:
            assert engine.dialect.name == "sqlite"
            resolved = resolve_database_url(url)
            assert "test.db" in resolved
        finally:
            engine.dispose()

    def test_postgresql_engine_uses_queue_pool(self) -> None:
        engine = create_app_engine(POSTGRES_URL)
        try:
            assert engine.dialect.name == "postgresql"
            assert isinstance(engine.pool, QueuePool)
            assert engine.pool.size() == 5
            assert engine.pool._max_overflow == 10
            assert engine.pool._pre_ping is True
            assert engine.pool._recycle == 1800
            assert engine.pool._timeout == 30
        finally:
            engine.dispose()

    def test_sql_server_engine_uses_mssql_dialect(self) -> None:
        url = (
            "mssql+pyodbc://user:pass@127.0.0.1/AssortiDB"
            "?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes"
        )
        engine = create_app_engine(url)
        try:
            assert engine.dialect.name == "mssql"
            assert isinstance(engine.pool, QueuePool)
            assert engine.pool.size() == 5
        finally:
            engine.dispose()


class TestPostgresqlSchemaCompatibility:
    """Compile ORM metadata against PostgreSQL without a live server."""

    def test_all_tables_compile_for_postgresql(self) -> None:
        dialect = postgresql.dialect()
        compiled: list[str] = []
        for table in Base.metadata.sorted_tables:
            ddl = str(CreateTable(table).compile(dialect=dialect))
            compiled.append(ddl)
            assert "CREATE TABLE" in ddl.upper()

        joined = "\n".join(compiled).upper()
        assert "UUID" in joined
        assert "BOOLEAN" in joined or "BOOL" in joined
        assert "JSON" in joined


class TestMssqlSchemaCompatibility:
    """Compile ORM metadata against the MSSQL dialect without a live server."""

    def test_all_tables_compile_for_mssql(self) -> None:
        dialect = mssql.dialect()
        compiled: list[str] = []
        for table in Base.metadata.sorted_tables:
            ddl = str(CreateTable(table).compile(dialect=dialect))
            compiled.append(ddl)
            assert "CREATE TABLE" in ddl.upper()

        joined = "\n".join(compiled).upper()
        # UUID → UNIQUEIDENTIFIER on SQL Server
        assert "UNIQUEIDENTIFIER" in joined
        # Boolean → BIT
        assert " BIT" in joined or "BIT," in joined
        # JSON stored as NVARCHAR on SQL Server
        assert "NVARCHAR" in joined or "JSON" in joined

    def test_sqlite_and_mssql_share_same_table_names(self) -> None:
        sqlite_tables = {
            table.name for table in Base.metadata.sorted_tables
        }
        assert "users" in sqlite_tables
        assert "clothing_items" in sqlite_tables
        assert "outfits" in sqlite_tables
        assert "events" in sqlite_tables
        assert "calendar_events" in sqlite_tables
        assert "ai_conversations" in sqlite_tables

        # Ensure CreateTable succeeds for SQLite as well (regression).
        sqlite_dialect = sqlite.dialect()
        for table in Base.metadata.sorted_tables:
            ddl = str(CreateTable(table).compile(dialect=sqlite_dialect))
            assert table.name.upper() in ddl.upper() or table.name in ddl


class TestConversationListQueryCompatibility:
    """GET /conversations list query must work on PostgreSQL, SQLite, and SQL Server.

    SQL Server rejects SELECT of non-aggregated columns when GROUP BY only
    includes the primary key (error 8120). The repository uses a scalar
    subquery for message counts instead.
    """

    def test_list_query_compiles_on_postgresql(self) -> None:
        from uuid import uuid4

        from app.repositories.conversation_repository import (
            build_list_conversations_statement,
        )

        sql = str(
            build_list_conversations_statement(
                uuid4(),
                page=1,
                page_size=50,
            ).compile(
                dialect=postgresql.dialect(),
                compile_kwargs={"literal_binds": False},
            )
        ).upper()
        assert "GROUP BY" not in sql
        assert "COUNT(" in sql
        assert "LIMIT" in sql
        assert "AI_CONVERSATIONS" in sql
        assert "AI_MESSAGES" in sql

    def test_list_query_compiles_without_group_by_on_mssql(self) -> None:
        from uuid import uuid4

        from app.repositories.conversation_repository import (
            build_list_conversations_statement,
        )

        sql = str(
            build_list_conversations_statement(
                uuid4(),
                page=1,
                page_size=50,
            ).compile(
                dialect=mssql.dialect(),
                compile_kwargs={"literal_binds": False},
            )
        ).upper()
        assert "GROUP BY" not in sql
        assert "COUNT(" in sql
        assert "AI_CONVERSATIONS" in sql
        assert "AI_MESSAGES" in sql

    def test_list_query_compiles_on_sqlite(self) -> None:
        from uuid import uuid4

        from app.repositories.conversation_repository import (
            build_list_conversations_statement,
        )

        sql = str(
            build_list_conversations_statement(
                uuid4(),
                page=1,
                page_size=50,
            ).compile(
                dialect=sqlite.dialect(),
                compile_kwargs={"literal_binds": False},
            )
        ).upper()
        assert "GROUP BY" not in sql
        assert "COUNT(" in sql
        assert "LIMIT" in sql

    def test_list_by_user_executes_on_configured_postgresql(self) -> None:
        """Live regression against Docker PostgreSQL when DATABASE_URL is postgres."""
        from uuid import UUID

        from sqlalchemy import create_engine, text
        from sqlalchemy.orm import sessionmaker

        from app.config.settings import settings
        from app.database.dialects import (
            build_connect_args,
            is_postgresql_url,
            normalize_database_url,
        )
        from app.repositories.conversation_repository import ConversationRepository

        url = normalize_database_url(settings.database_url)
        if not is_postgresql_url(url):
            pytest.skip("DATABASE_URL is not PostgreSQL")

        engine = create_engine(
            url,
            pool_pre_ping=True,
            connect_args=build_connect_args(url),
        )
        session_factory = sessionmaker(
            bind=engine,
            autoflush=False,
            autocommit=False,
        )
        try:
            with session_factory() as session:
                user_id = session.execute(
                    text("SELECT user_id FROM ai_conversations LIMIT 1")
                ).scalar()
                if user_id is None:
                    pytest.skip("No ai_conversations rows to exercise list")

                records = ConversationRepository(session).list_by_user(
                    UUID(str(user_id)),
                    page=1,
                    page_size=50,
                )
                assert isinstance(records, list)
                for record in records:
                    assert record.message_count >= 0
                    assert record.conversation.user_id == UUID(str(user_id))
        finally:
            engine.dispose()

    def test_list_by_user_executes_on_configured_azure_sql(self) -> None:
        """Live regression against Azure when DATABASE_URL is mssql."""
        from uuid import UUID

        from sqlalchemy import create_engine, text
        from sqlalchemy.orm import sessionmaker

        from app.config.settings import settings
        from app.database.dialects import (
            build_connect_args,
            is_sql_server_url,
            normalize_database_url,
        )
        from app.repositories.conversation_repository import ConversationRepository

        url = normalize_database_url(settings.database_url)
        if not is_sql_server_url(url):
            pytest.skip("DATABASE_URL is not Azure SQL / SQL Server")

        engine = create_engine(
            url,
            pool_pre_ping=True,
            connect_args=build_connect_args(url),
        )
        session_factory = sessionmaker(
            bind=engine,
            autoflush=False,
            autocommit=False,
        )
        try:
            with session_factory() as session:
                user_id = session.execute(
                    text("SELECT TOP 1 user_id FROM ai_conversations")
                ).scalar()
                if user_id is None:
                    pytest.skip("No ai_conversations rows on Azure to exercise list")

                records = ConversationRepository(session).list_by_user(
                    UUID(str(user_id)),
                    page=1,
                    page_size=50,
                )
                assert isinstance(records, list)
                for record in records:
                    assert record.message_count >= 0
                    assert record.conversation.user_id == UUID(str(user_id))
        finally:
            engine.dispose()
