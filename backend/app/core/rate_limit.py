"""In-process fixed-window rate limiter for abuse-prone endpoints (login, chat).

The key is the client address. When the immediate peer is the trusted Nginx
container, that address is the last X-Forwarded-For hop (the one Nginx added).
Earlier hops are whatever the client sent and are ignored.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from app.config.settings import settings

_lock = threading.Lock()
_hits: dict[str, deque[float]] = defaultdict(deque)


def _trusted_proxies() -> set[str]:
    return {item.strip() for item in settings.forwarded_allow_ips.split(",") if item.strip()}


def client_address(request: Request) -> str:
    """Return the caller address after dropping client-supplied forwarded hops."""
    peer = request.client.host if request.client else "unknown"
    if peer not in _trusted_proxies():
        return peer
    hops = [part.strip() for part in request.headers.get("x-forwarded-for", "").split(",") if part.strip()]
    if not hops:
        return peer
    return hops[-1]


def limit(scope: str, max_calls: int, window_seconds: int):
    """Return a FastAPI dependency that allows max_calls per window per client."""

    def dependency(request: Request) -> None:
        if not settings.rate_limit_enabled:
            return
        key = f"{scope}:{client_address(request)}"
        now = time.monotonic()
        with _lock:
            hits = _hits[key]
            while hits and now - hits[0] >= window_seconds:
                hits.popleft()
            if len(hits) >= max_calls:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please wait a moment and try again.",
                    headers={"Retry-After": str(window_seconds)},
                )
            hits.append(now)

    return dependency
