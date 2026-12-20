"""
In-process sliding-window rate limiter.

Counters live in this process's memory: correct for a single instance (Render free), not shared
across instances. Before scaling out, move them to Postgres or Redis (see SECURITY_AUDIT.md).

Client IP: behind Render's proxy uvicorn runs with --proxy-headers, so request.client.host is
taken from X-Forwarded-For, which a client can pre-fill. IP keys are therefore only one layer;
every sensitive limit is ALSO keyed on something the client cannot rotate (the target e-mail
or user id).
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from .. import config

_windows: dict[tuple, deque] = defaultdict(deque)
_lock = threading.Lock()
_MAX_KEYS = 50_000


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "?"


def hit(bucket: str, key: str, limit: int, window_seconds: float, message: str = "Too many requests. Please try again later.") -> None:
    """Record one event for (bucket, key); raise 429 if more than `limit` happened in the window."""
    if not config.RATE_LIMIT_ENABLED:
        return
    now = time.monotonic()
    with _lock:
        if len(_windows) > _MAX_KEYS:  # bound memory under a key-spraying attack
            for k in [k for k, q in _windows.items() if not q or now - q[-1] > 3600]:
                _windows.pop(k, None)
        q = _windows[(bucket, key)]
        while q and now - q[0] > window_seconds:
            q.popleft()
        if len(q) >= limit:
            retry = int(window_seconds - (now - q[0])) + 1
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=message,
                                headers={"Retry-After": str(max(1, retry))})
        q.append(now)


def reset_all() -> None:
    """Tests only."""
    with _lock:
        _windows.clear()
