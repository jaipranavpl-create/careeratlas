# Database Optimization Report: Phase 4

*2026-12-20. All measurements were taken on this machine with synthetic data only. The real database `backend/talentlens.db` was not modified (checksum `f73bdd16…` unchanged).*

## 1. Query count per request (N+1 check)

Method:
- An SQLAlchemy `before_cursor_execute` counter around each request.
- Synthetic recruiter, admin and candidates.
- Measured with 3 candidates, then again with 15 applicants and opted-in profiles.

| Endpoint | 3 candidates | 15 candidates |
|---|---|---|
| GET /api/recruiter/jobs/{id}/candidates | 6 | 6 |
| GET /api/recruiter/jobs | 3 | 3 |
| GET /api/admin/users | 3 | 3 |
| GET /api/admin/stats | 10 | 10 |
| GET /api/applications | 3 | 3 |
| GET /api/matches | 4 | 4 |
| GET /api/notifications | 4 | 4 |
| GET /api/jobs/private | 3 | 3 |
| GET /api/kb/qualifications | 3 | 3 |
| GET /api/admin/kb/overview | 18 | 18 |

**No N+1 pattern:** the query count does not grow with the data. No change was needed.

## 2. Hot-query latency and indexes

Synthetic SQLite database: 2 000 users, 200 000 notifications (10% unread), 200 000 AI-usage rows, 100 000 one-time codes. 300 random-user runs per query.

| Query (runs on every page load or AI request) | Median | p95 | Plan |
|---|---|---|---|
| Unread notification count (polled every 60 s) | 0.63 ms | 0.82 ms | `SEARCH notifications USING INDEX ix_notifications_user_id` |
| AI usage today for a user (quota check) | 0.65 ms | 0.78 ms | `SEARCH ai_usage USING INDEX ix_ai_usage_user_id` |
| Current one-time code | 0.52 ms | 0.59 ms | user_id index |

**Decision: no new indexes.** Composite indexes (for example `(user_id, read_at)`) would save fractions of a millisecond at this volume while adding write cost and migration risk. Re-measure when any table passes about 10⁶ rows, or when `/api/admin/system-health` shows a p95 regression.

The new tables have indexes for their lookups:
- `email_events`: `provider_message_id` (webhook), `status`, `created_at`, `user_id`;
- `admin_audit_log`: `action`, `created_at`, `actor_id`.

## 3. Schema changes: migration 0004

Purely additive:
- `private_jobs.preferred_skills_json` (`TEXT NOT NULL DEFAULT '[]'`);
- new tables `admin_audit_log` and `email_events`, whose foreign keys use `ON DELETE SET NULL`. The application also unlinks rows explicitly on account deletion, because SQLite doesn't enforce foreign keys by default.

| Check | Result |
|---|---|
| SQLite: 0003 → 0004 with existing rows | Rows kept; existing jobs get `[]` |
| SQLite: 0004 → 0003 downgrade | Removes exactly the new column and tables; rows kept |
| SQLite: re-upgrade after rollback | OK |
| Fresh `upgrade head` → `downgrade 0001` → `upgrade head`, plus model/migration drift check | OK (existing audit suite) |
| PostgreSQL (Neon **test** branch): every suite on a freshly migrated database | Reported in Phase 4, but **unverified**: no recorded output was kept. A leftover temporary database on the Neon test branch, migrated to 0004, shows that a run was at least started |
| Copy of the real development database through the start-up upgrade (`create_all` + additive columns) | All 12 existing tables keep their row counts; 316/316 jobs get `[]`; new tables empty |

**Production (Neon main branch): empty.** It has no tables and no migrations applied (checked read-only on 2026-12-21; an earlier version of this report wrongly said 0002). Creating the schema means applying 0001 to 0005 and needs your approval.

## 4. Connections and transactions

- **PostgreSQL:**
  - `pool_pre_ping`;
  - `pool_recycle=280 s` (under Neon's idle timeout);
  - pool 5 + overflow 5 (configurable);
  - 15 s connect timeout.
- **Sessions:** one per request (`get_db`, always closed). Background e-mail and webhook handlers open and close their own session.
- **Transactions:** audit rows share the action's transaction. The e-mail log writes in its own short transaction, so a failure to log never affects the request.
- **Open:** Neon `statement_timeout` (O-6) and a slow-query view (Neon's `pg_stat_statements`).

## 5. Data integrity rules (existing, re-checked)

- Unique: `(user_id, job_id)` on applications; `(job_id, candidate_profile_id)` on recruiter statuses; KB pathway and source links.
- Every external FK is indexed (automated check: the only unindexed FK is `kb_specialisations.legacy_degree_id`, a rarely-read reference column).
- Validation happens in Pydantic schemas: lengths, ranges, enumerations, salary order.
