# CareerAtlas — Database Report

Date: 2026-12-20 · ORM: SQLAlchemy 2.1 · Local: SQLite · Production: Neon PostgreSQL via
psycopg 3 · Schema management: Alembic (`backend/migrations`, head = **0002**).

## 1. Schema (15 tables)

| Table | Purpose | Keys, constraints, indexes |
|---|---|---|
| `users` | Accounts | PK `id`; **unique `email`** (always stored lower-case); new `token_version`, `email_verified`, `email_verified_at` |
| `user_preferences` | Settings & consents | unique FK `user_id`; `profile_visible` + new **`discoverable_at`** (discovery consent), `ai_consent` + `ai_consent_at` |
| `candidate_profiles` | Parsed resume (users) and synthetic pool (`is_pool`) | unique FK `user_id` (NULL for pool); file metadata; new `resume_sha256` |
| `applications` | Candidate applications | FK `user_id` (indexed); `job_id` indexed; **unique (`user_id`, `job_id`)** prevents duplicates |
| `private_jobs` | Postings (catalogue + recruiter) | FK `recruiter_id` **now indexed** |
| `recruiter_candidate_statuses` | Pipeline status per job/profile | FK `candidate_profile_id`; **unique (`job_id`, `candidate_profile_id`)** |
| `auth_codes` (new) | Reset/verification codes, **hash only** | FK `user_id` ON DELETE CASCADE; indexes `user_id`, `created_at` |
| `notifications` (new) | In-app notifications | FK `user_id` ON DELETE CASCADE; indexes `user_id`, `created_at` |
| `chat_messages`, `ai_usage` | Assistant history; AI call log (no content) | FK `user_id` indexed; `ai_usage.created_at` indexed |
| `govt_jobs`, `catalog_degrees`, `catalog_skills`, `eligibility_rules`, `data_sources` | Reference data (admin-managed) | PKs |

Relationships: `User` → profile, preferences, applications, chat messages (ORM cascade
`all, delete-orphan`). Account deletion removes the rest explicitly (`auth_codes`,
`notifications`, pipeline statuses, own postings) so it also works on SQLite, where foreign-key
enforcement is off by default; `ai_usage.user_id` is set to NULL (anonymised totals kept).

## 2. Findings

| ID | Sev. | Finding | Fix / status | Verified |
|---|---|---|---|---|
| D1 | Low | Duplicate application or registration under **concurrent** requests raised IntegrityError → HTTP 500 | Unique constraints were already correct; the handlers now catch the error and return 409 | 8 parallel applies → 1 row, 7×409; 6 parallel registrations → 1 account (SQLite) |
| D2 | Low | `private_jobs.recruiter_id` unindexed although every recruiter query filters on it | Index added in migration 0002 | migration test |
| D3 | Info | `applications.job_id` and `recruiter_candidate_statuses.job_id` are **not** foreign keys (a job id may be private or government). Deleting a posting keeps candidates' applications (their history) and removes pipeline rows in code | By design; documented | existing tests |
| D4 | Info | Every PK column also has `index=True`, so PostgreSQL keeps a redundant second index per table | Harmless at this size; dropping needs a migration. Left as is | — |
| D5 | Info | Some handlers commit twice (resume upload: profile, then file metadata). If storage fails, the parsed profile is kept and the file is optional. Account deletion removes the stored file first; if the DB step then failed, the account would remain with a dangling file key (the download returns 404) | Accepted trade-off; documented | — |
| D6 | Medium | **Privacy defaults in the data model**: `profile_visible` and `allow_recruiter_contact` defaulted to **true**, so every candidate was visible without consent | Defaults now false; visibility also requires `discoverable_at` (consent timestamp). Migration 0002 adds the column as NULL for existing rows, so **nobody is discoverable until they opt in** | test + upgrade of a copy of the dev DB: 0 discoverable |

## 3. PostgreSQL compatibility

* All queries go through the ORM with bound parameters; no dialect-specific SQL in the app.
  `ilike` (admin search) is native on PostgreSQL and emulated on SQLite.
* Booleans use `server_default=sa.false()` in the migration; timestamps are
  `timezone=True` and written in UTC. Code compares expiry times timezone-aware on both
  dialects (`_aware()` in `routers/auth.py`).
* Production refuses to start unless the schema is at an Alembic revision (`alembic_version`
  exists); SQLite in development uses `create_all` + `ensure_sqlite_columns()` (adds the new
  columns in place without data loss).
* **Verified on Neon PostgreSQL 18.7 (2026-12-20)** on a disposable test branch (details in
  §7): migrations 0001 → 0002 apply cleanly, all 5 backend suites pass, and 49/49 end-to-end
  HTTP checks pass against the app running on Neon's pooled endpoint. No PostgreSQL
  compatibility change to the application was needed. (PostgreSQL 17 was verified locally in
  the 2026-12-18 review.)

## 4. Migrations & rollback

| Check (SQLite, `tests/test_backend_audit.py`) | Result |
|---|---|
| `alembic upgrade head` on an empty database | Pass |
| New columns and tables present after 0002 | Pass |
| `alembic downgrade 0001` removes exactly what 0002 added | Pass |
| Re-`upgrade head` after the rollback | Pass |
| Models vs migrations (`alembic.autogenerate.compare_metadata`, ignoring default/nullable cosmetics) | No drift |
| App start-up against a **copy** of the real `backend/talentlens.db` | 3 users, 11 profiles, 316 jobs: row counts unchanged; new columns/tables added; 0 discoverable |

Production procedure (Neon):

1. Neon console → create a **branch** (instant copy) first. The project's restore window is
   **6 hours** (Free plan, `history_retention_seconds` = 21600): point-in-time restore cannot go
   further back than that, so a branch is the safer rollback point.
2. `MIGRATION_DATABASE_URL=<direct, non-pooled Neon URL> alembic upgrade head` (or let the
   Render start command run it).
3. Rollback: `alembic downgrade 0001` drops the 0002 columns/tables (**loses** verification
   state, consent timestamps, codes and notifications), or restore the Neon branch/PITR point.
   Prefer restoring the branch for anything beyond a failed deploy.

## 5. Connection pooling & timeouts

PostgreSQL engine: `pool_pre_ping=True` (Neon closes idle connections and can scale to zero),
`pool_recycle=280 s`, `connect_timeout=15 s`, `pool_size`/`max_overflow` from
`DB_POOL_SIZE`/`DB_MAX_OVERFLOW` (render.yaml: 3 + 2, within Neon free connection limits).
One session per request (`get_db`), always closed. **Open:** no server-side
`statement_timeout`; set it on the application role in Neon (`ALTER ROLE … SET
statement_timeout = '15s'`), because the pooled endpoint may reject start-up options.

## 6. Personal data, backups and retention

* Personal data lives in `users`, `candidate_profiles` (resume text and parsed details,
  including age/category/disability when the resume states them), `applications`,
  `chat_messages`, `notifications`. Original files live in R2 (private bucket, keys
  `resumes/<user_id>/<random>`), never in the database.
* Secrets: passwords as PBKDF2 hashes; one-time codes as HMAC-SHA256 hashes (keyed with
  `JWT_SECRET`, so a database dump alone cannot be used to test codes); no API keys in the DB.
* `ai_usage` stores no prompt or response content.
* Local backups (`backend/backups/`), databases (`*.db`), uploads and `.env` are git-ignored
  (verified with `git check-ignore`).
* Production backups are Neon's point-in-time restore, which on the current Free plan covers
  only the **last 6 hours**. For anything older there is no copy unless you take one: create a
  branch or snapshot before risky changes, or move to a paid plan for a longer window.
  Restrict Neon console access, never copy production dumps to laptops, and delete branches
  made for migrations once verified.
* Deletion: `DELETE /api/auth/account` removes a user's data (see §1). Expired `auth_codes`
  are voided but not purged; add a periodic purge (e.g. older than 30 days) when convenient.

## 7. Neon PostgreSQL verification (2026-12-20)

| Item | Value |
|---|---|
| Neon project | `my-neon-project`, AWS ap-southeast-1 (Singapore), Free plan (10 branches, 1 GB per branch) |
| Server | PostgreSQL **18.7** |
| Restore window | **6 hours** |
| Production branch | Default branch. **Not modified**: still no tables; databases, roles and size identical to a snapshot taken before the work; the only operations recorded on it were compute suspend/start (idle sleep and read-only checks) |
| Test branch | `careeratlas-test`, created from production, read-write compute, **expires 2026-12-27** |
| Credentials | Written by the Neon CLI straight into git-ignored local files (`.env.local` for production, `backend/.env.neon-test` for the test branch). Never printed, never in the repository |

| Check | Result |
|---|---|
| `alembic upgrade head` on the test branch (direct endpoint) | 0001 → 0002 applied; 16 tables incl. `alembic_version` |
| All backend suites (`run_tests.py --postgres env:PGURL --allow-remote-host <test host>`): each suite on its own fresh `ca_test_<random>` database, migrated from scratch, dropped afterwards | **5/5 pass**; no leftover test databases or roles |
| App on the test branch through the **pooled** endpoint (port 8001) + 49 end-to-end HTTP checks | **49/49 pass**: auth, registration, verification, TXT/DOCX upload, jobs, matching, 6 concurrent duplicate applies (1×201, 5×409), recruiter flow, notifications, admin `ILIKE` search, account deletion |
| Compatibility fixes needed | **None** |

**Incident during setup (fixed).** The first migration attempt loaded the test-branch URL
through a shell `source`, which split the URL at `&`. The empty variable made Alembic fall back
to the app's default development database, the real `backend/talentlens.db`, where it created
one **empty** `alembic_version` table (no other change; verified table-by-table and row-by-row).
The file was restored from its byte-identical backup (SHA-256 `f73bdd16…2d1d57`).
`migrations/env.py` now refuses to run without an explicit `DATABASE_URL` /
`MIGRATION_DATABASE_URL` and always refuses `backend/talentlens.db` (tested on a copy: 5 refusal
cases, other SQLite files still migrate).

Still not verified on Neon: production-scale data, the browser test suite (local SQLite only),
long-idle reconnects after scale-to-zero beyond the test session, and `statement_timeout` (open, §5).
