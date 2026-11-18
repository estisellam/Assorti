"""Tests for Azure SQL connect retry and database error mapping."""

from __future__ import annotations

from unittest.mock import Mock

import pytest
from fastapi import Request
from sqlalchemy.exc import DBAPIError

from app.core.exception_handlers import database_error_handler
from app.database.connect_retry import connect_with_retry, is_transient_database_error


def test_detects_postgres_startup_error() -> None:
    assert is_transient_database_error(Exception("the database system is starting up"))
    assert is_transient_database_error(Exception("connection refused")) is True
    assert is_transient_database_error(Exception("password authentication failed")) is False


def test_detects_azure_paused_database_error() -> None:
    message = (
        "[HY000] [Microsoft][ODBC Driver 18 for SQL Server][SQL Server]"
        "Database 'free-sql-db-1011062' on server 'example.database.windows.net' "
        "is not currently available. (40613)"
    )
    assert is_transient_database_error(Exception(message)) is True
    assert is_transient_database_error(Exception("login failed for user")) is False


def test_connect_with_retry_succeeds_after_transient_failure() -> None:
    calls = {"count": 0}

    def connect() -> str:
        calls["count"] += 1
        if calls["count"] < 3:
            raise Exception("Database is not currently available. (40613)")
        return "ok"

    sleeps: list[float] = []
    result = connect_with_retry(
        connect,
        attempts=6,
        delay_seconds=4.0,
        sleep=sleeps.append,
    )

    assert result == "ok"
    assert calls["count"] == 3
    assert sleeps == [4.0, 4.0]


def test_connect_with_retry_does_not_retry_permanent_errors() -> None:
    def connect() -> str:
        raise Exception("login failed for user")

    with pytest.raises(Exception, match="login failed"):
        connect_with_retry(
            connect,
            attempts=6,
            delay_seconds=4.0,
            sleep=lambda _delay: None,
        )


@pytest.mark.asyncio
async def test_database_error_handler_returns_friendly_503() -> None:
    orig = Exception("Database is not currently available. (40613)")
    exc = DBAPIError("SELECT 1", {}, orig, True)

    response = await database_error_handler(Mock(spec=Request), exc)

    assert response.status_code == 503
    payload = response.body.decode("utf-8")
    assert "DATABASE_UNAVAILABLE" in payload
    assert "not available" in payload
    assert "40613" not in payload
    assert "windows.net" not in payload
