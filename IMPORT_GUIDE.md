# Knowledge-Base Import Guide

## Files

| File | Holds |
|---|---|
| `backend/data/kb/curated/sources.json` | Source register |
| `backend/data/kb/curated/qualifications.json` | Researched qualifications (the legacy degrees are added automatically from `backend/app/data_bundle.json`) |
| `backend/data/kb/curated/specialisations.json`, `pathways.json` | Specialisations and progression |
| `backend/data/kb/curated/recruitments.json` | Government, bank and PSU references (the 48 legacy entries are added automatically) |
| `backend/data/kb/curated/international.json` | Countries and regulator pointers |

Schemas are the Pydantic models in `backend/app/services/kb_data.py`.

## Adding a record (example: a new Kerala PSC notification)

1. Download the official PDF and read it. Never fill a field from memory.
2. Add a source to `sources.json`: `source_type: "official"`, the exact `url`, and `accessed_date` / `publication_date` as `YYYY-MM-DD`.
3. Add the record to `recruitments.json`:
   - id, title, organisation, level, state, category_number;
   - `age_min` / `age_max` **only as printed**;
   - `qualification_text` quoted;
   - `qual_rule` with a `min_rank` (7 Std VII, 10 Class 10, 12 Plus Two, 15 bachelor's, 17 master's, 19 doctorate) and/or `accepted` qualification ids, plus `requirements`;
   - `last_date`, `verification_status: "official"`, `source_ids`, and `evidence` excerpts.
4. Validate with `python scripts/import_kb.py --dry-run` (run from `backend/`). The output lists counts and every rejected record with its reason. The exit code is 1 if anything is rejected.

## Validation rules (records breaking them are rejected, not imported)

- Ids must be lowercase `[a-z0-9_]`. Duplicate ids are rejected.
- Status must be one of: official, multi_source, secondary, unverified, outdated, conflicting, rejected.
- A record marked **official must cite at least one official source**.
- Every referenced source, qualification, skill and parent must exist.
- Dates must be ISO `YYYY-MM-DD`, and `age_min` must not exceed `age_max`.
- Source URLs must be `https://`.
- Duplicate pathways are rejected.

## Importing

| Target | How |
|---|---|
| Local app (SQLite) | Automatic at startup when the dataset checksum changes (`KB_AUTO_IMPORT=true`, the default). Set `KB_AUTO_IMPORT=false` to turn it off. |
| Any database explicitly | `python scripts/import_kb.py --database-url URL [--force] [--report out.json]` |
| PostgreSQL (Neon) | Run `alembic upgrade head` first, using `MIGRATION_DATABASE_URL`. **Only on a test branch until production migration is approved.** |

- The script **refuses `backend/talentlens.db`** unless `--allow-dev-db` is given.
- Re-running is safe:
  - unchanged data is skipped;
  - `--force` re-applies the data and changes nothing if the data is unchanged;
  - records dropped from the files become `outdated`;
  - admin status decisions are kept.

## Admin review in the app

Admin → Government → **Knowledge base** (`#/admin/kb`):
- dataset version and counts;
- records filtered by type and status;
- changing a record's status, with a required reason;
- re-import;
- the audit trail.

A record can only be set to *Officially verified* if an official source is linked, and to *Multiple sources* only with two or more sources.
