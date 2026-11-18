"""In-memory cache for complete wardrobe indexes."""

from __future__ import annotations

from dataclasses import dataclass
from threading import Lock
from uuid import UUID

from app.ai.cache.account_erasure import register_cache, snapshot_access

from app.ai.wardrobe_index.schemas import WardrobeIndex


@dataclass(frozen=True)
class WardrobeIndexCacheKey:
    """Cache key for a wardrobe index snapshot."""

    user_id: UUID
    wardrobe_version: str


class WardrobeIndexCache:
    """Thread-safe in-memory cache for wardrobe indexes."""

    def __init__(self) -> None:
        self._entries: dict[WardrobeIndexCacheKey, WardrobeIndex] = {}
        self._lock = Lock()
        register_cache(self)

    def get(self, key: WardrobeIndexCacheKey) -> WardrobeIndex | None:
        """Return a cached index when present."""
        with snapshot_access(key.user_id) as allowed, self._lock:
            if not allowed:
                self._entries = {k: v for k, v in self._entries.items() if k.user_id != key.user_id}
                return None
            return self._entries.get(key)

    def set(self, key: WardrobeIndexCacheKey, index: WardrobeIndex) -> None:
        """Store a wardrobe index snapshot."""
        with snapshot_access(key.user_id) as allowed, self._lock:
            if not allowed:
                self._entries = {k: v for k, v in self._entries.items() if k.user_id != key.user_id}
                return
            self._entries[key] = index

    def clear(self) -> None:
        """Remove all cached entries."""
        with self._lock:
            self._entries.clear()

    def _discard_user(self, user_id: UUID) -> None:
        """Called under the shared erasure fence; preserve other accounts."""
        with self._lock:
            for key in list(self._entries):
                if key.user_id == user_id:
                    del self._entries[key]
