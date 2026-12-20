"""
Test database selection shared by the test suites.

Default: a throwaway SQLite file in backend/ that is deleted before and after the run.

TEST_DATABASE_URL=postgresql://user@127.0.0.1:5432/some_empty_db runs the same suite against
PostgreSQL. The schema must already be at `alembic upgrade head` (run_tests.py --postgres does
this for you on a freshly created database). Only localhost databases are accepted: the suites
create and modify rows, so they must never be pointed at Neon or any shared database.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional
from urllib.parse import urlsplit

BACKEND_DIR = Path(__file__).resolve().parent.parent
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
# Must be set before app.config is imported: a developer's backend/.env (which may hold a Neon
# URL or real API keys) is never read by the tests.
os.environ["CAREERATLAS_SKIP_DOTENV"] = "1"


def configure(name: str) -> Optional[Path]:
    """Point DATABASE_URL at the test database. Returns the SQLite path to clean up, or None."""
    url = os.getenv("TEST_DATABASE_URL", "").strip()
    if url:
        host = urlsplit(url.replace("postgresql+psycopg://", "postgresql://")).hostname or ""
        # run_tests.py --allow-remote-host sets this for one named disposable test host
        if host not in LOCAL_HOSTS and host != os.getenv("TEST_DB_ALLOW_REMOTE_HOST", ""):
            raise SystemExit(
                f"Refusing to run tests against a non-local database host ({host or '?'}). "
                "Tests write data; use a local throwaway PostgreSQL."
            )
        os.environ["DATABASE_URL"] = url
        return None
    path = BACKEND_DIR / f"{name}.db"
    if path.exists():
        path.unlink()
    os.environ["DATABASE_URL"] = f"sqlite:///{path.as_posix()}"
    return path


def cleanup(path: Optional[Path]) -> None:
    if path is not None and path.exists():
        path.unlink()
