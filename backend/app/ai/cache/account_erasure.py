"""Durable account fences plus immediate process-local cache eviction.

Only UUID tombstones are retained. Cache objects are weakly registered so
request-scoped caches do not become a new source of snapshot retention.
"""
from contextlib import contextmanager
from threading import RLock
from uuid import UUID
from weakref import WeakSet

from app.core.exceptions import InvalidTokenError

_lock = RLock()
_erased: set[UUID] = set()
_caches: WeakSet = WeakSet()


def register_cache(cache) -> None:
    with _lock:
        _caches.add(cache)


@contextmanager
def snapshot_access(user_id: UUID):
    """Linearize cache read/write against erasure; never wait during model work."""
    with _lock:
        yield user_id not in _erased and _durable_allowed(user_id)


def require_snapshot_access(user_id: UUID) -> None:
    with _lock:
        if user_id in _erased or not _durable_allowed(user_id):
            # A remote erasure is observed lazily; discard all managed local
            # snapshots before rejecting the next service entry/exit check.
            for cache in list(_caches):
                cache._discard_user(user_id)
            raise InvalidTokenError()


def erase_account_snapshots(user_id: UUID, *, factory=None) -> None:
    """Fence late writers and evict every version from all live local caches.

    Called before deletion side effects; on deletion failure, remain fail closed.
    UUIDs are never reused and clear() must not remove an erasure fence.
    """
    from app.ai.cache.durable_erasure import begin_erasure
    begin_erasure(user_id, factory)
    with _lock:
        _erased.add(user_id)
        first_error = None
        for cache in list(_caches):
            try:
                cache._discard_user(user_id)
            except Exception as error:
                # A persistence error must not leave other memory stores intact.
                if first_error is None:
                    first_error = error
        if first_error is not None:
            raise first_error


def snapshot_owner_allowed(user_id: UUID | None) -> bool:
    with _lock:
        return user_id is None or (user_id not in _erased and _durable_allowed(user_id))


def synchronized_snapshots(operation):
    """Serialize small shared-store operations with the erasure fence."""
    from functools import wraps

    @wraps(operation)
    def wrapped(*args, **kwargs):
        with _lock:
            return operation(*args, **kwargs)
    return wrapped


def _durable_allowed(user_id):
    from app.ai.cache.durable_erasure import owner_allowed
    return owner_allowed(user_id)
