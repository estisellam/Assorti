"""In-memory cache for expensive wardrobe context assembly."""

from __future__ import annotations

from dataclasses import dataclass
from threading import Lock
from uuid import UUID

from app.ai.cache.account_erasure import register_cache, snapshot_access

from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import WardrobeContext


@dataclass(frozen=True)
class WardrobeContextCacheKey:
    """Cache key for a wardrobe context snapshot."""

    user_id: UUID
    intent: AdelleIntent
    wardrobe_version: str
    requested_style: str | None
    requested_occasion: str | None
    requested_season: str | None


class WardrobeContextCache:
    """Thread-safe in-memory cache for wardrobe context bodies."""

    def __init__(self) -> None:
        self._entries: dict[WardrobeContextCacheKey, WardrobeContext] = {}
        self._lock = Lock()
        register_cache(self)

    def get(self, key: WardrobeContextCacheKey) -> WardrobeContext | None:
        """Return a cached context when present."""
        with snapshot_access(key.user_id) as allowed, self._lock:
            if not allowed:
                self._entries = {k: v for k, v in self._entries.items() if k.user_id != key.user_id}
                return None
            cached = self._entries.get(key)
            if cached is None:
                return None
            return cached.model_copy(deep=True)

    def set(self, key: WardrobeContextCacheKey, context: WardrobeContext) -> None:
        """Store a deep copy of the wardrobe context."""
        with snapshot_access(key.user_id) as allowed, self._lock:
            if not allowed:
                self._entries = {k: v for k, v in self._entries.items() if k.user_id != key.user_id}
                return
            self._entries[key] = context.model_copy(deep=True)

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
