"""Shared pytest fixtures for Assorti backend tests."""

import os
from collections.abc import Iterator
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

# Keep the suite offline. The server default is on; this does not change a running app.
os.environ.setdefault("REMOVE_BACKGROUND", "false")
# Many tests log in from the same test client IP; the limiter is tested on its own.
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")
# Existing tests create accounts directly; invite-only signup is tested separately.
os.environ.setdefault("OPEN_REGISTRATION", "true")
# Keep test runs out of the local development database.
import tempfile  # noqa: E402
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"

from app.core.security import hash_password  # noqa: E402
from app.database.database import Base  # noqa: E402
from app.models.user import User  # noqa: E402
from app.repositories.conversation_repository import ConversationRepository  # noqa: E402
from app.repositories.user_repository import UserRepository  # noqa: E402

import app.models  # noqa: E402, F401


@pytest.fixture()
def db_session(tmp_path) -> Iterator[Session]:
    """Provide an isolated in-memory database session."""
    engine = create_engine(
        "sqlite:///" + str(tmp_path / "synthetic-test.db"),
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def user_repository(db_session: Session) -> UserRepository:
    """Provide a user repository bound to the test session."""
    return UserRepository(db_session)


@pytest.fixture()
def conversation_repository(db_session: Session) -> ConversationRepository:
    """Provide a conversation repository bound to the test session."""
    return ConversationRepository(db_session)


@pytest.fixture()
def primary_user(user_repository: UserRepository) -> User:
    """Create the primary authenticated test user, with terms already accepted."""
    user = user_repository.create(
        email="primary@example.com",
        password_hash=hash_password("password123"),
        display_name="Primary User",
    )
    return user_repository.mark_terms_accepted(user, datetime.now(timezone.utc))


@pytest.fixture()
def secondary_user(user_repository: UserRepository) -> User:
    """Create a second user for ownership isolation tests, with terms already accepted."""
    user = user_repository.create(
        email="secondary@example.com",
        password_hash=hash_password("password123"),
        display_name="Secondary User",
    )
    return user_repository.mark_terms_accepted(user, datetime.now(timezone.utc))


@pytest.fixture(autouse=True)
def isolated_erasure_database(db_session, monkeypatch):
    """Never let durable privacy guards reach the configured development DB."""
    from app.ai.cache import durable_erasure
    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    monkeypatch.setattr(durable_erasure, "session_factory", lambda: factory)
