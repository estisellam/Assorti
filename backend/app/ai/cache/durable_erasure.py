"""Database serialization boundary for private RAG and account erasure.

No schema creation, JSON import, or recovery of unavailable DBs happens here.
All workers must share this database and run the upgraded implementation.
"""
from contextlib import contextmanager
from collections.abc import Callable, Iterator
from uuid import UUID

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.models.account_lifecycle import AccountLifecycle, PrivateRagDocument
from app.models.user import User


SessionFactory = Callable[[], Session]

def session_factory() -> SessionFactory:
    from app.database.database import SessionLocal
    return SessionLocal


@contextmanager
def transaction(factory: SessionFactory | None = None) -> Iterator[Session]:
    with (factory or session_factory())() as session:
        with session.begin():
            yield session


def lock_active(session: Session, user_id: UUID) -> bool:
    # A no-op UPDATE is a write/row lock on SQLite/PostgreSQL/SQL Server.
    # SELECT then INSERT would leave a check-to-publication race.
    result = session.execute(update(AccountLifecycle).where(
        AccountLifecycle.user_id == user_id,
        AccountLifecycle.state == "active",
    ).values(generation=AccountLifecycle.generation))
    return result.rowcount == 1 and session.scalar(select(User.id).where(
        User.id == user_id, User.is_active.is_(True),
    )) is not None


def owner_allowed(user_id: UUID, factory: SessionFactory | None = None) -> bool:
    with transaction(factory) as session:
        state = session.scalar(select(AccountLifecycle.state).where(
            AccountLifecycle.user_id == user_id,
            AccountLifecycle.user_id.in_(select(User.id).where(User.is_active.is_(True))),
        ))
        # Missing migration/registration state is not permission to use a cache.
        return state == "active"


def begin_erasure(user_id: UUID, factory: SessionFactory | None = None) -> None:
    """Commit fence and private-row erasure before irreversible cleanup."""
    with transaction(factory) as session:
        result = session.execute(update(AccountLifecycle).where(
            AccountLifecycle.user_id == user_id,
        ).values(state="erasing", generation=AccountLifecycle.generation + 1))
        if result.rowcount != 1:
            # Allows safe retries for missing/legacy owners, never active creation.
            session.add(AccountLifecycle(user_id=user_id, state="erasing", generation=1))
            session.flush()
        session.execute(delete(PrivateRagDocument).where(PrivateRagDocument.user_id == user_id))
        from app.models.stored_file import StoredFile
        from sqlalchemy import func
        session.execute(update(StoredFile).where(
            StoredFile.owner_id == user_id, StoredFile.state != 'deleted',
        ).values(state='delete_pending', deletion_requested_at=func.coalesce(
            StoredFile.deletion_requested_at, func.now())))
