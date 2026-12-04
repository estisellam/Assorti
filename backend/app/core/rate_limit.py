"""In-process fixed-window rate limiter for abuse-prone endpoints (login, chat).

Keyed by client IP. Behind Nginx, run uvicorn with --proxy-headers and
--forwarded-allow-ips set to the proxy address so request.client is the real client.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from app.config.settings import settings

_lock = threading.Lock()
_hits: dict[str, deque[float]] = defaultdict(deque)


def limit(scope: str, max_calls: int, window_seconds: int):
    """Return a FastAPI dependency that allows max_calls per window per client IP."""

    def dependency(request: Request) -> None:
        if not settings.rate_limit_enabled:
            return
        client = request.client.host if request.client else "unknown"
        key = f"{scope}:{client}"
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
