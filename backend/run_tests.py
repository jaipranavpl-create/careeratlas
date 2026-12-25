"""
Run every backend test suite, each in its own process (they configure the app at import time).

    python run_tests.py                       # SQLite (default, offline)
    python run_tests.py --postgres postgresql://user@127.0.0.1:5432/postgres
                                              # local PostgreSQL: a fresh database per suite is
                                              # created, migrated with `alembic upgrade head`,
                                              # tested and dropped. Localhost only, unless:
    python run_tests.py --postgres <TEST-branch URL> --allow-remote-host <that exact host>
                                              # e.g. a disposable Neon test branch. Never point this
                                              # at production: each suite creates and drops a
                                              # database named ca_test_<random> on that server.

Exit code is non-zero if any suite fails. `pytest` runs the same suites via tests/test_suites.py.
"""
from __future__ import annotations

import argparse
import os
import secrets
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

BACKEND = Path(__file__).resolve().parent
SUITES = [
    ("test_api.py", "ALL_BACKEND_TESTS_PASSED"),
    ("test_ai.py", "ALL_AI_TESTS_PASSED"),
    ("test_storage_security.py", "ALL_STORAGE_SECURITY_TESTS_PASSED"),
    ("test_backend_audit.py", "ALL_BACKEND_AUDIT_TESTS_PASSED"),
    ("test_kb.py", "ALL_KB_TESTS_PASSED"),
    ("test_phase4.py", "ALL_PHASE4_TESTS_PASSED"),
    ("test_oauth.py", "ALL_OAUTH_TESTS_PASSED"),
    ("test_critical_fixes.py", "ALL_CRITICAL_FIX_TESTS_PASSED"),
    ("test_ats_and_degrees.py", "ALL_ATS_AND_DEGREE_TESTS_PASSED"),
    ("test_trust_fixes.py", "ALL_TRUST_FIX_TESTS_PASSED"),
    ("test_frontend_static.py", "ALL_FRONTEND_STATIC_TESTS_PASSED"),
]
SAFE_ENV_DROP = (
    # never let a developer's real settings leak into the tests
    "DATABASE_URL", "TARGET_DATABASE_URL", "MIGRATION_DATABASE_URL", "APP_ENV", "GEMINI_API_KEY", "OPENAI_API_KEY", "LLM_API_KEY",
    "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_ACCOUNT_ID", "R2_BUCKET", "R2_ENDPOINT", "STORAGE_BACKEND",
    "TEST_DB_ALLOW_REMOTE_HOST", "RESEND_API_KEY", "RESEND_WEBHOOK_SECRET", "SMTP_HOST", "SMTP_USERNAME", "SMTP_PASSWORD", "EMAIL_BACKEND", "EMAIL_FROM",
    "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REDIRECT_URI", "GITHUB_CLIENT_ID", "GITHUB_CLIENT_SECRET", "GITHUB_REDIRECT_URI",
)


def base_env() -> dict:
    env = {k: v for k, v in os.environ.items() if k not in SAFE_ENV_DROP}
    env.setdefault("LOG_LEVEL", "WARNING")
    env["CAREERATLAS_SKIP_DOTENV"] = "1"  # a developer's backend/.env must not reach the tests
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def with_db(url: str, db: str) -> str:
    p = urlsplit(url)
    return urlunsplit((p.scheme, p.netloc, "/" + db, p.query, p.fragment))


def run_suite(name: str, marker: str, env: dict) -> tuple[bool, float, str]:
    t0 = time.perf_counter()
    proc = subprocess.run([sys.executable, str(BACKEND / "tests" / name)], cwd=BACKEND, env=env,
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = proc.stdout + proc.stderr
    ok = proc.returncode == 0 and marker in out
    return ok, time.perf_counter() - t0, out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--postgres", metavar="ADMIN_URL", help="PostgreSQL URL with CREATEDB rights, or env:VARNAME to read it from the environment")
    ap.add_argument("--allow-remote-host", metavar="HOST",
                    help="allow this exact non-local host (a disposable test server or Neon test branch)")
    ap.add_argument("-k", help="only suites whose file name contains this text")
    args = ap.parse_args()
    if args.postgres and args.postgres.startswith("env:"):
        # read the URL from an environment variable so the password is not on the command line
        args.postgres = os.environ.get(args.postgres[4:], "")
        if not args.postgres:
            print("Refusing: the --postgres environment variable is empty")
            return 2

    suites = [s for s in SUITES if not args.k or args.k in s[0]]
    failures = 0
    for name, marker in suites:
        env = base_env()
        db = None
        if args.postgres and name != "test_frontend_static.py":
            import psycopg

            host = urlsplit(args.postgres).hostname or ""
            if host not in ("127.0.0.1", "localhost", "::1"):
                if not args.allow_remote_host or args.allow_remote_host != host:
                    print("Refusing: --postgres must be a localhost server, or name the same host in --allow-remote-host")
                    return 2
                env["TEST_DB_ALLOW_REMOTE_HOST"] = host
            db = f"ca_test_{secrets.token_hex(4)}"
            with psycopg.connect(args.postgres.replace("postgresql+psycopg://", "postgresql://"), autocommit=True) as c:
                c.execute(f'CREATE DATABASE "{db}"')
            env["TEST_DATABASE_URL"] = env["DATABASE_URL"] = with_db(args.postgres, db)
            mig = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, env=env,
                                 capture_output=True, text=True)
            if mig.returncode != 0:
                print(f"FAIL {name}: alembic upgrade failed\n{mig.stderr[-2000:]}")
                failures += 1
                continue
            env.pop("DATABASE_URL")
        try:
            ok, secs, out = run_suite(name, marker, env)
        finally:
            if db:
                import psycopg

                with psycopg.connect(args.postgres.replace("postgresql+psycopg://", "postgresql://"), autocommit=True) as c:
                    c.execute(f'DROP DATABASE IF EXISTS "{db}" WITH (FORCE)')
        label = ("postgresql-remote" if args.allow_remote_host else "postgresql") if db else ("n/a" if name == "test_frontend_static.py" else "sqlite")
        print(f"{'PASS' if ok else 'FAIL'} {name:28s} [{label}] {secs:6.1f}s")
        if not ok:
            failures += 1
            print(out[-4000:])
    print(f"\n{len(suites) - failures}/{len(suites)} suites passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
