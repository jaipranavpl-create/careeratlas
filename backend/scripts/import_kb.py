"""Validate and import the education-to-career knowledge base.

Usage (from backend/):
  python scripts/import_kb.py --dry-run                 # validate only, print counts and rejected records
  python scripts/import_kb.py --database-url URL        # import into that database (SQLite or PostgreSQL)
  python scripts/import_kb.py --database-url URL --force

The target database must already have the kb_* tables (SQLite dev: started once by the app;
PostgreSQL: `alembic upgrade head`). Re-running is safe: records are upserted, link rows are
synchronised, nothing is deleted except stale link rows, and admin status decisions are kept.
The project's own backend/talentlens.db is refused unless --allow-dev-db is given.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--database-url", default=None, help="Target database URL (default: none; required unless --dry-run)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true", help="Import even if the checksum matches the last import")
    ap.add_argument("--allow-dev-db", action="store_true", help="Allow writing to backend/talentlens.db")
    ap.add_argument("--report", default=None, help="Write the JSON report to this file")
    a = ap.parse_args()

    os.environ.setdefault("CAREERATLAS_SKIP_DOTENV", "1")
    from app.services.kb_data import build_dataset, counts

    ds = build_dataset()
    if a.dry_run:
        rep = {"dry_run": True, "checksum": ds["checksum"], "counts": counts(ds), "rejected": ds["rejected"],
               "skill_alias_conflicts": ds["skill_alias_conflicts"]}
    else:
        if not a.database_url:
            ap.error("--database-url is required (or use --dry-run)")
        if a.database_url.startswith("sqlite"):
            target = Path(a.database_url.split("///", 1)[-1]).resolve()
            if target == (HERE / "talentlens.db").resolve() and not a.allow_dev_db:
                print("Refusing to write to backend/talentlens.db without --allow-dev-db.", file=sys.stderr)
                return 2
        from sqlalchemy import create_engine, inspect
        from sqlalchemy.orm import sessionmaker

        from app.services.kb_import import import_dataset

        eng = create_engine(a.database_url, future=True)
        if not inspect(eng).has_table("kb_qualifications"):
            print("The kb_* tables do not exist in the target database. Run `alembic upgrade head` first.", file=sys.stderr)
            return 3
        db = sessionmaker(bind=eng)()
        try:
            rep = import_dataset(db, ds, force=a.force)
        finally:
            db.close()
            eng.dispose()
    text = json.dumps(rep, indent=1, ensure_ascii=False, default=str)
    if a.report:
        Path(a.report).write_text(text, encoding="utf-8")
    print(text if len(text) < 8000 else text[:8000] + "\n…(truncated; use --report)")
    return 0 if not rep.get("rejected") else 1


if __name__ == "__main__":
    raise SystemExit(main())
