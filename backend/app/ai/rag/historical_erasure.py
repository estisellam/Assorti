"""Explicit offline reconciliation of a bounded legacy RAG snapshot.

Not a scanner or an account-DELETE hook. Callers must select an inventoried file
and quiesce old/uncooperative writers. Missing accounts never authorize removal.
No payloads, owner IDs or underlying exceptions are returned in diagnostics.
"""
from contextlib import contextmanager
from dataclasses import dataclass
import fcntl
import json
import os
from pathlib import Path
import stat
import tempfile
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import select

from app.ai.cache.durable_erasure import transaction
from app.models.account_lifecycle import AccountLifecycle
from app.models.user import User


class HistoricalErasureError(RuntimeError):
    """Safe diagnostic; never includes rejected data or filesystem/DB errors."""


@dataclass(frozen=True)
class ReconciliationResult:
    removed: int
    retained: int
    unresolved: int
    applied: bool


def _no_links(path: Path) -> None:
    for part in (path, *path.parents):
        if part.is_symlink():
            raise HistoricalErasureError('unsafe_path')


@contextmanager
def _locked(path: Path, apply: bool):
    # Persistent sidecar coordinates replacement across independent reconciliers.
    # Dry runs create no files. Old writers must be quiesced before apply.
    if not apply:
        yield
        return
    lock = path.with_name(path.name + '.erasure.lock')
    fd = os.open(lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode) or os.fstat(fd).st_nlink != 1:
            raise HistoricalErasureError('unsafe_path')
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


def reconcile_snapshot(path: Path, *, factory, apply: bool = False,
                       max_bytes: int = 8 * 1024 * 1024) -> ReconciliationResult:
    """Remove only explicitly owned records with a durable erasure tombstone.

    Active, missing, contradictory and ambiguous ownership is retained. A DB
    failure or malformed file performs no rewrite. Apply is opt-in; no discovery,
    tombstone creation, migration, backup deletion or private import occurs.
    """
    temporary = None
    try:
        path = Path(path).absolute()
        _no_links(path)
        with _locked(path, apply):
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, 'rb') as source:
                original = os.fstat(source.fileno())
                if not stat.S_ISREG(original.st_mode) or original.st_nlink != 1:
                    raise HistoricalErasureError('unsafe_path')
                content = source.read(max_bytes + 1)
            if len(content) > max_bytes:
                raise HistoricalErasureError('size_limit')
            rows = json.loads(content)
            if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
                raise HistoricalErasureError('invalid_snapshot')
            keep, removed, unresolved = [], 0, 0
            from app.ai.rag.schemas import IndexedDocument, RagCollection
            with transaction(factory) as session:
                for row in rows:
                    try:
                        IndexedDocument.model_validate(row)
                    except ValidationError:
                        # A malformed owner claim is not deletion authority.
                        unresolved += 1
                        keep.append(row)
                        continue
                    owner = row.get('user_id')
                    if owner is None:
                        unresolved += row.get('collection') not in RagCollection.GLOBAL_COLLECTIONS
                        keep.append(row)
                        continue
                    try:
                        owner = UUID(str(owner))
                    except ValueError:
                        unresolved += 1
                        keep.append(row)
                        continue
                    state = session.scalar(select(AccountLifecycle.state).where(
                        AccountLifecycle.user_id == owner))
                    live_user = session.scalar(select(User.id).where(User.id == owner))
                    # Erasing with a live user is an interrupted deletion, not
                    # authorization to classify every historical copy complete.
                    if state == 'deleted' and live_user is None:
                        removed += 1
                    else:
                        unresolved += state != 'active' or live_user is None
                        keep.append(row)
            if apply and removed:
                # Detect replacement/modification before publishing sanitized data.
                _no_links(path)
                current = path.stat()
                if (current.st_dev, current.st_ino, current.st_size, current.st_mtime_ns) != (
                    original.st_dev, original.st_ino, original.st_size, original.st_mtime_ns):
                    raise HistoricalErasureError('snapshot_changed')
                out_fd, temporary = tempfile.mkstemp(prefix='.rag-erasure-', dir=path.parent)
                with os.fdopen(out_fd, 'w', encoding='utf-8') as output:
                    json.dump(keep, output, ensure_ascii=True)
                    output.flush()
                    os.fsync(output.fileno())
                os.replace(temporary, path)
                temporary = None
                directory = os.open(path.parent, os.O_RDONLY)
                try:
                    os.fsync(directory)
                finally:
                    os.close(directory)
            return ReconciliationResult(removed, len(keep), unresolved, apply)
    except HistoricalErasureError:
        raise
    except Exception:
        raise HistoricalErasureError('reconciliation_failed') from None
    finally:
        if temporary is not None:
            try:
                os.unlink(temporary)
            except OSError:
                raise HistoricalErasureError('temporary_cleanup_failed') from None
