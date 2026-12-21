"""
Request ids, structured logs and in-process API metrics.

* Every request gets an id (a client-supplied X-Request-ID is reused only if it is a short
  safe token). It is returned in the X-Request-ID header and in 500 responses, and added to
  every log line written while the request runs, so a user's error report can be matched to
  the server log without exposing anything else.
* LOG_FORMAT=json writes one JSON object per log line (for Render's log search / a drain).
* Metrics: per route template (e.g. /api/jobs/private/{job_id}, never the raw path, so ids and
  e-mails never become metric keys): count, 4xx, 5xx, and p50/p95/max over the last 500
  requests. In-process: reset on restart and per instance (Render free runs one).
"""
from __future__ import annotations

import contextvars
import json
import logging
import re
import secrets
import threading
import time
from collections import defaultdict, deque

request_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")
_SAFE_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
STARTED_AT = time.time()


def new_request_id(incoming: str | None) -> str:
    if incoming and _SAFE_ID.match(incoming):
        return incoming
    return secrets.token_hex(8)


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        out = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
            "request_id": getattr(record, "request_id", "-"),
        }
        if record.exc_info:
            out["exc_type"] = record.exc_info[0].__name__ if record.exc_info[0] else None
            out["exc"] = self.formatException(record.exc_info)[-4000:]
        return json.dumps(out, ensure_ascii=False)


class OAuthQueryFilter(logging.Filter):
    """uvicorn's access log prints full URLs; an OAuth callback URL holds the authorization code."""

    def filter(self, record: logging.LogRecord) -> bool:
        a = record.args
        if isinstance(a, tuple) and len(a) >= 3 and isinstance(a[2], str) and "/api/auth/oauth/" in a[2] and "?" in a[2]:
            record.args = (*a[:2], a[2].split("?", 1)[0] + "?[redacted]", *a[3:])
        return True


def configure_logging(level: str, fmt: str) -> None:
    root = logging.getLogger()
    root.setLevel(level)
    handler = logging.StreamHandler()
    if fmt == "json":
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s [%(request_id)s]: %(message)s"))
    handler.addFilter(RequestIdFilter())
    root.handlers[:] = [handler]
    access = logging.getLogger("uvicorn.access")
    if not any(isinstance(f, OAuthQueryFilter) for f in access.filters):
        access.addFilter(OAuthQueryFilter())


class Metrics:
    WINDOW = 500

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._routes: dict[str, dict] = defaultdict(lambda: {"count": 0, "4xx": 0, "5xx": 0, "lat": deque(maxlen=self.WINDOW)})

    def observe(self, method: str, route: str, status: int, ms: float) -> None:
        with self._lock:
            r = self._routes[f"{method} {route}"]
            r["count"] += 1
            if 400 <= status < 500:
                r["4xx"] += 1
            elif status >= 500:
                r["5xx"] += 1
            r["lat"].append(ms)

    def snapshot(self, top: int = 25) -> dict:
        with self._lock:
            rows = []
            total = errors = 0
            for key, r in self._routes.items():
                lat = sorted(r["lat"])
                n = len(lat)
                total += r["count"]
                errors += r["5xx"]
                rows.append({
                    "route": key, "count": r["count"], "clientErrors": r["4xx"], "serverErrors": r["5xx"],
                    "p50Ms": round(lat[n // 2], 1) if n else None,
                    "p95Ms": round(lat[min(n - 1, int(n * 0.95))], 1) if n else None,
                    "maxMs": round(lat[-1], 1) if n else None,
                })
        rows.sort(key=lambda x: (x["p95Ms"] or 0), reverse=True)
        return {"requests": total, "serverErrors": errors, "uptimeSeconds": int(time.time() - STARTED_AT),
                "slowestRoutes": rows[:top], "note": "In-process since last restart; latency over the last 500 requests per route."}

    def reset(self) -> None:
        with self._lock:
            self._routes.clear()


METRICS = Metrics()


def process_memory_mb() -> float | None:
    """Resident memory of this process, where the platform exposes it without extra packages."""
    try:
        import resource  # Unix only (Render runs Linux)

        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return round(rss / 1024, 1)  # Linux reports KiB (peak RSS)
    except Exception:
        return None
