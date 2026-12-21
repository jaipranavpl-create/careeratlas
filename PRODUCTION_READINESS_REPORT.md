# Production Readiness Report

*2026-12-20, after Phase 4; corrected 2026-12-21. Verdict: **not yet production-ready for a public launch.** The code is ready for a closed beta on a staging deployment; the blockers below are mostly configuration, approval and data decisions rather than code defects.*

## 1. Launch blockers (must be done before real users)

| # | Blocker | Owner | Why it blocks |
|---|---|---|---|
| 1 | **Real e-mail delivery**: verify a sending domain (option A/B/C), set `EMAIL_BACKEND=resend`, `RESEND_API_KEY`, `EMAIL_FROM`, then the webhook secret | You | Without it, sign-up verification and password reset can't reach users |
| 2 | **Create the Neon production schema**: production is **empty**, with no tables and no migrations applied (checked read-only 2026-12-21). First test 0005 on PostgreSQL | You approve; then one `alembic upgrade head` (applies 0001 to 0005) | The app refuses to start on PostgreSQL without its tables. The Render start command runs this upgrade automatically, so deploying with the production URL **is** the migration |
| 3 | **Cloudflare R2 credentials** (`STORAGE_BACKEND=r2`), or explicitly `none` | You | Render's disk isn't persistent |
| 4 | **Production secrets in Render**: JWT secret (Render-generated), `CORS_ORIGINS`, AI keys, `ENABLE_DEMO_LOGIN=false` | You | The app refuses to start without safe values (by design) |
| 5 | **Privacy notice** covering discovery consent, recruiter visibility, AI processing, retention and deletion (DPDP Act 2023) | You | Legal requirement for processing resumes |
| 6 | Turn on `REQUIRE_EMAIL_VERIFICATION` once #1 works | Config | Stops unverified accounts from applying or posting |
| 7 | **Rotate three credentials** that were shared in a chat (never in Git): GitHub client secret, Google client secret, Gemini API key | You | Anyone who saw them could use them |
| 8 | **Google/GitHub sign-in in production**: separate OAuth apps, HTTPS redirect addresses, and Google's consent screen published | You | It is set up for local use only, and Google admits only listed test users |

## 2. Strongly recommended before public launch

- **Admin MFA (TOTP)**: admins can change roles and see operations data.
- A **short load test** on staging with the Neon test branch (k6/Locust): throughput, p95, Neon connection pool behaviour.
- Neon `statement_timeout` on the app role; confirm the point-in-time-restore window.
- **Uptime monitoring** of `/api/health`, and a log drain (set `LOG_FORMAT=json`).
- Frontend: move the token to an HttpOnly cookie with CSRF protection, and remove `'unsafe-inline'`.

## 3. Evidence

### 3.1 Phase 4 requirements (as recorded on 2026-12-20)

The automated tests behind these rows were re-run on 2026-12-21 (see 3.2). One-off measurements,
such as the frozen matching evaluation, were not repeated.

| Requirement | Evidence |
|---|---|
| Reliable authentication | Policy, 600k PBKDF2 with transparent upgrade, failure-only throttling, revocation; tests |
| Correct authorization | Guards listed automatically on the 100 routes that existed then; IDOR suite |
| Secure resume processing | Streamed size cap (measured), content-type sniffing, zip-bomb and PDF limits, quality report |
| Explainable matching | Formula documented; components per result; preferred skills never penalise; frozen evaluation unchanged (2 126 values) |
| Grounded AI | Deterministic results as read-only context; fence; leak check; number guard; consent; quotas; cache |
| Evidence-based eligibility | Rules only; sources and verification status per record; closed notifications labelled reference-only |
| Consistent database behaviour | Migration 0004 round trip with data on SQLite; drift check. PostgreSQL: see 3.3 |
| Reliable e-mail handling | Delivery log, retries with idempotency, signed webhook, accepted ≠ delivered |
| Observability | Request ids, JSON logs, metrics, audit log, e-mail log, admin system health |
| Tests | See 3.2 |

### 3.2 Verified on 2026-12-21

| Check | Result |
|---|---|
| Endpoint count | 106 (method + path); 34 need no sign-in, by design |
| Backend suites on SQLite (`backend/run_tests.py`) | 8 of 8 passed |
| Browser tests, 8 browser/device profiles, 30 tests each | 232 passed, 7 skipped by design, **1 failed** (intermittent; see the note on the assistant page in PRODUCTION_READINESS_REPORT.md, section 4) |
| Migrations 0001 to 0005 on a temporary SQLite database: upgrade, rollback to 0001, upgrade again, no model drift | Passed (part of `test_backend_audit.py`) |
| Google and GitHub sign-in with real accounts | One sign-in each succeeded on the local server |
| Neon production | Empty: no tables, no `alembic_version` (read-only check) |
| Secret scan of changed files and Git history | No real credentials found |

### 3.3 Not verified

| Claim or area | Status |
|---|---|
| All backend suites on PostgreSQL after Phase 4 | Reported in Phase 4, but **unverified**: no recorded output was kept. A leftover temporary database on the Neon test branch, migrated to 0004, shows that a run was at least started |
| Migration 0005 on PostgreSQL | Not run; only its generated SQL was reviewed |
| Real e-mail delivery, R2 storage, a Render deployment, load | Not tested |
| One-off Phase 4 measurements (upload probe, 200 000-row timings, `pip-audit`, `bandit`, matching evaluation) | Recorded in their reports on 2026-12-20; not repeated |

## 4. Accepted limitations (documented, not blocking a beta)

- In-process rate limits, metrics and AI cache: fine on one instance; must move to a shared store before scaling out.
- No OCR or legacy `.doc` support; no malware scanning.
- Matching weights are validated on synthetic data only; recalibrate with real outcomes.
- The knowledge base still lacks the UPSC/SSC/IBPS official PDFs you were going to supply.
- Google and GitHub sign-in work locally only, until blocker 8 is done.
- **Open UI issue:** on a 375 px wide screen the assistant's Send row can sit behind the bottom navigation until the page is scrolled. The Firefox narrow-screen test caught it once in the full run and once in 5 repeats.
