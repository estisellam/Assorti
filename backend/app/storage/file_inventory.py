"""Crash-safe new-file publication and bounded owner-scoped recovery.

No filesystem discovery, historical adoption, scheduler or schema creation.
All participants must share the authoritative DB and the same upload root.
"""
from datetime import datetime, timezone
import os
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.ai.cache.durable_erasure import lock_active, transaction
from app.core.exceptions import InvalidImageReferenceError, InvalidTokenError
from app.models.account_lifecycle import AccountLifecycle
from app.models.stored_file import StoredFile
from app.models.user import User


class FileReconciliationError(RuntimeError):
    """Safe fixed error category; no paths or underlying exception strings."""


def _now():
    return datetime.now(timezone.utc)


def _lock_owner(session, owner):
    result = session.execute(update(AccountLifecycle).where(
        AccountLifecycle.user_id == owner,
    ).values(generation=AccountLifecycle.generation))
    if result.rowcount != 1:
        raise InvalidTokenError()


def _path(key, owner):
    from app.utils.clothing_item_image_storage import resolve_owned_image_path
    parts = key.split('/')
    if len(parts) < 3 or parts[1] != str(owner):
        raise InvalidImageReferenceError()
    path = resolve_owned_image_path('/uploads/' + key, user_id=owner, subdir=parts[0])
    if path is None:
        raise InvalidImageReferenceError()
    return path


def _sync_directory(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _write_bytes(path, content):
    # Exclusive creation: a new upload never overwrites a legacy/other file.
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as target:
        target.write(content)
        target.flush()
        os.fsync(target.fileno())
    _sync_directory(path.parent)


def publish_file(owner: UUID, key: str, content: bytes, *, factory=None) -> UUID:
    destination = _path(key, owner)
    file_id = uuid4()
    try:
        with transaction(factory) as session:
            if not lock_active(session, owner):
                raise InvalidTokenError()
            if destination.exists() or destination.is_symlink():
                raise InvalidImageReferenceError()
            session.add(StoredFile(id=file_id, owner_id=owner, storage_key=key,
                purpose='avatar' if key.startswith('user-avatars/') else 'garment',
                provenance='authenticated_upload', state='pending', attempts=0))
        # Intent committed before any bytes/directory publication. Recovery and
        # deletion serialize with this phase via the same owner row lock.
        with transaction(factory) as session:
            if not lock_active(session, owner):
                raise InvalidTokenError()
            row = session.get(StoredFile, file_id)
            if row.state != 'pending':
                raise InvalidImageReferenceError()
            _write_bytes(_path(key, owner), content)
            row.state, row.available_at = 'available', _now()
        return file_id
    except IntegrityError:
        raise InvalidImageReferenceError() from None
    # Other failures leave committed pending intent for bounded recovery. Do not
    # perform an untracked unlink or hide a DB outage by marking success.


def tracked_file_available(path: Path, *, factory=None) -> bool:
    """Legacy behavior retained only for paths with no inventory record."""
    from app.utils.clothing_item_image_storage import get_uploads_root
    key = path.relative_to(get_uploads_root().resolve()).as_posix()
    with transaction(factory) as session:
        row = session.scalar(select(StoredFile).where(StoredFile.storage_key == key))
        if row is None:
            return True  # no historical backfill or implicit legacy deletion
        state = session.scalar(select(AccountLifecycle.state).where(AccountLifecycle.user_id == row.owner_id))
        live = session.scalar(select(User.id).where(User.id == row.owner_id, User.is_active.is_(True)))
        return row.state == 'available' and state == 'active' and live is not None


def request_file_deletion(key, owner, *, factory=None) -> UUID | None:
    """Return the immutable ID only for the supplied owner’s record."""
    with transaction(factory) as session:
        _lock_owner(session, owner)
        row = session.scalar(select(StoredFile).where(StoredFile.storage_key == key, StoredFile.owner_id == owner))
        if row is None:
            return None
        if row.state != 'deleted':
            row.state = 'delete_pending'
            row.deletion_requested_at = row.deletion_requested_at or _now()
        return row.id


def delete_tracked_file(key, owner, *, factory=None) -> bool:
    file_id = request_file_deletion(key, owner, factory=factory)
    if file_id is None:
        return False
    _recover_one(file_id, owner, factory)
    return True


def _recover_one(file_id, owner, factory):
    # Commit deletion intent separately from unlink/completion. A crash at either
    # boundary leaves a retryable record, even if the account row is already gone.
    with transaction(factory) as session:
        _lock_owner(session, owner)
        row = session.get(StoredFile, file_id)
        if row is None or row.owner_id != owner or row.state not in {'pending', 'delete_pending'}:
            return False
        row.state = 'delete_pending'
        row.deletion_requested_at = row.deletion_requested_at or _now()
    try:
        with transaction(factory) as session:
            _lock_owner(session, owner)
            row = session.get(StoredFile, file_id)
            if row.state != 'delete_pending':
                return False
            path = _path(row.storage_key, owner)
            path.unlink(missing_ok=True)
            if path.parent.exists():
                _sync_directory(path.parent)
            row.state, row.deleted_at = 'deleted', _now()
            row.attempts += 1
            row.last_error_code = None
        return True
    except Exception:
        try:
            with transaction(factory) as session:
                _lock_owner(session, owner)
                row = session.get(StoredFile, file_id)
                row.attempts += 1
                row.last_error_code = 'file_cleanup_failed'
        except Exception:
            raise FileReconciliationError('cleanup_status_unavailable') from None
        raise FileReconciliationError('file_cleanup_failed') from None


def recover_owner_files(owner: UUID, *, factory=None, limit=100) -> int:
    """Abort pending uploads / retry deletions, at most limit registered files.

    Explicit maintenance operation, not automatically scheduled. It can abort a
    paused pending upload; that writer rechecks state and cannot publish later.
    Available active-account files and all unregistered files are untouched.
    """
    if not 1 <= limit <= 1000:
        raise ValueError('invalid_recovery_limit')
    with transaction(factory) as session:
        ids = list(session.scalars(select(StoredFile.id).where(
            StoredFile.owner_id == owner, StoredFile.state.in_(['pending', 'delete_pending']),
        ).order_by(StoredFile.created_at, StoredFile.id).limit(limit)))
    return sum(_recover_one(file_id, owner, factory) for file_id in ids)
