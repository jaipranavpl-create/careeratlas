"""
Copy all CareerAtlas data from the local SQLite database into PostgreSQL (Neon).

Safety guarantees
  * The SQLite file is never modified or deleted. A backup copy is made first with
    SQLite's online-backup API and verified (integrity_check + identical row counts);
    data is then read from that verified backup, opened read-only.
  * The target must already be at the latest Alembic revision and must be EMPTY;
    the script refuses to overwrite or delete anything.
  * Everything is inserted in ONE transaction: on any error nothing is committed.
  * Credentials are read from the environment and never printed or written to the report.

Usage (from backend/):
    # 1. create the schema on Neon
    DATABASE_URL="<neon url>" alembic upgrade head
    # 2. dry run (backup + checks only, no writes)
    TARGET_DATABASE_URL="<neon url>" python scripts/migrate_sqlite_to_postgres.py --dry-run
    # 3. migrate
    TARGET_DATABASE_URL="<neon url>" python scripts/migrate_sqlite_to_postgres.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

from alembic.config import Config  # noqa: E402
from alembic.script import ScriptDirectory  # noqa: E402
from sqlalchemy import create_engine, func, inspect, select, text  # noqa: E402

from app import models  # noqa: E402,F401
from app.config import mask_database_url, normalize_database_url  # noqa: E402
from app.database import Base  # noqa: E402

BATCH = 500


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sqlite_counts(path: Path) -> dict[str, int]:
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    try:
        tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        return {t: con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for t in tables}
    finally:
        con.close()


def make_backup(source: Path, backup_dir: Path) -> tuple[Path, dict]:
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest = backup_dir / f"{source.stem}-{stamp}.db"
    src = sqlite3.connect(f"file:{source.as_posix()}?mode=ro", uri=True)
    dst = sqlite3.connect(dest.as_posix())
    try:
        src.backup(dst)  # consistent snapshot even while the app is running
    finally:
        dst.close()
        src.close()
    con = sqlite3.connect(f"file:{dest.as_posix()}?mode=ro", uri=True)
    try:
        integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        con.close()
    src_counts, bak_counts = sqlite_counts(source), sqlite_counts(dest)
    info = {"path": str(dest), "sha256": sha256(dest), "integrity": integrity, "rowCounts": bak_counts}
    if integrity != "ok":
        raise SystemExit(f"Backup integrity check failed: {integrity}")
    if src_counts != bak_counts:
        raise SystemExit("Backup row counts differ from the source; aborting")
    return dest, info


def alembic_head() -> str:
    cfg = Config(str(BACKEND / "alembic.ini"))
    return ScriptDirectory.from_config(cfg).get_current_head()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", default=str(BACKEND / "talentlens.db"), help="SQLite file to copy from (read only)")
    ap.add_argument("--target-env", default="TARGET_DATABASE_URL", help="env var holding the target URL")
    ap.add_argument("--backup-dir", default=str(BACKEND / "backups"))
    ap.add_argument("--dry-run", action="store_true", help="backup and checks only; write nothing")
    args = ap.parse_args()

    source = Path(args.source).resolve()
    if not source.exists():
        raise SystemExit(f"Source database not found: {source.name}")
    target_url = normalize_database_url(os.getenv(args.target_env, ""))
    if not target_url:
        raise SystemExit(f"Set {args.target_env} to the target database URL")
    if Path(target_url.replace("sqlite:///", "")).resolve() == source:
        raise SystemExit("Target is the same file as the source")

    report: dict = {"startedAt": datetime.now(timezone.utc).isoformat(), "source": source.name,
                    "target": mask_database_url(target_url), "dryRun": args.dry_run}
    print(f"Source: {source.name}\nTarget: {report['target']}")

    # 1. backup + verify
    backup, binfo = make_backup(source, Path(args.backup_dir))
    report["backup"] = binfo
    print(f"Backup verified: {Path(binfo['path']).name} (integrity ok, sha256 {binfo['sha256'][:12]}...)")

    # 2. target checks
    tgt = create_engine(target_url, future=True, pool_pre_ping=True)
    insp = inspect(tgt)
    if not insp.has_table("alembic_version"):
        raise SystemExit("Target schema missing. Run: DATABASE_URL=<target> alembic upgrade head")
    with tgt.connect() as c:
        rev = c.execute(text("SELECT version_num FROM alembic_version")).scalar()
    head = alembic_head()
    if rev != head:
        raise SystemExit(f"Target is at revision {rev}, expected {head}. Run alembic upgrade head first.")
    tables = Base.metadata.sorted_tables  # parents before children (foreign keys)
    with tgt.connect() as c:
        non_empty = {t.name: c.execute(select(func.count()).select_from(t)).scalar() for t in tables}
    non_empty = {k: v for k, v in non_empty.items() if v}
    if non_empty:
        raise SystemExit(f"Target is not empty ({non_empty}); refusing to overwrite. Use a fresh database/branch.")

    # 3. read from the verified backup (read-only)
    src = create_engine(f"sqlite:///file:{Path(binfo['path']).as_posix()}?mode=ro&uri=true", future=True)
    src_cols = {t: {c["name"] for c in inspect(src).get_columns(t)} for t in inspect(src).get_table_names()}
    plan = []
    for t in tables:
        if t.name not in src_cols:
            plan.append((t, [], 0))
            continue
        cols = [c for c in t.columns if c.name in src_cols[t.name]]
        with src.connect() as c:
            n = c.execute(select(func.count()).select_from(t)).scalar()
        plan.append((t, cols, n))
        missing = [c.name for c in t.columns if c.name not in src_cols[t.name]]
        print(f"  {t.name:32s} {n:6d} rows" + (f"  (new columns filled with defaults: {', '.join(missing)})" if missing else ""))
    report["plan"] = {t.name: n for t, _, n in plan}

    if args.dry_run:
        print("Dry run: nothing written.")
        _write_report(args.backup_dir, report)
        return

    # 4. copy in one transaction
    with src.connect() as sc, tgt.begin() as tc:
        for t, cols, n in plan:
            if not cols or not n:
                continue
            result = sc.execute(select(*cols).order_by(*t.primary_key.columns))
            while True:
                rows = result.fetchmany(BATCH)
                if not rows:
                    break
                tc.execute(t.insert(), [dict(r._mapping) for r in rows])
        if tgt.dialect.name == "postgresql":
            for t, cols, n in plan:
                pk = list(t.primary_key.columns)
                if len(pk) == 1 and pk[0].autoincrement and str(pk[0].type) in ("INTEGER", "BIGINT"):
                    tc.execute(text(
                        f"SELECT setval(pg_get_serial_sequence('{t.name}', '{pk[0].name}'), "
                        f"COALESCE((SELECT MAX({pk[0].name}) FROM {t.name}), 1), "
                        f"(SELECT MAX({pk[0].name}) FROM {t.name}) IS NOT NULL)"
                    ))

    # 5. verify
    problems = []
    with src.connect() as sc, tgt.connect() as tc:
        for t, cols, n in plan:
            got = tc.execute(select(func.count()).select_from(t)).scalar()
            if got != n:
                problems.append(f"{t.name}: {got} rows in target, {n} in source")
                continue
            if n and cols:
                pk = list(t.primary_key.columns)
                s_ids = [tuple(r) for r in sc.execute(select(*pk).order_by(*pk))]
                t_ids = [tuple(r) for r in tc.execute(select(*pk).order_by(*pk))]
                if s_ids != t_ids:
                    problems.append(f"{t.name}: primary keys differ")
    report["verified"] = not problems
    report["problems"] = problems
    report["finishedAt"] = datetime.now(timezone.utc).isoformat()
    _write_report(args.backup_dir, report)
    if problems:
        raise SystemExit("Verification FAILED: " + "; ".join(problems))
    print(f"Migration complete and verified: {sum(n for _, _, n in plan)} rows in {sum(1 for _, _, n in plan if n)} tables.")


def _write_report(backup_dir: str, report: dict) -> None:
    p = Path(backup_dir) / f"migration-report-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
    p.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Report: {p.name}")


if __name__ == "__main__":
    main()
