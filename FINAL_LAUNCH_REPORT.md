# CareerAtlas — Final Launch Report

## Update 2026-12-20: backend audit and frontend integration

Branch `backend-production-hardening` (local only; nothing pushed or deployed). The original
2026-12-18 report follows below as a record; where they differ, this section is current.

### What changed since 2026-12-18

* **Backend audit** (commit `76bf021`, details in BACKEND_AUDIT.md): candidate data private by
  default with opt-in discovery (was H3), recruiter access limited to their own postings,
  password reset and e-mail verification by e-mail (was M5, L8), revocable 24 h tokens, rate
  limits on sign-up/reset/upload (was M6 in part), upload hardening, server-computed scores, account
  deletion API, notifications API, migration 0002.
* **Frontend integration** (this update), all using the real API:
  * **Notification centre**: bell with unread badge in the top bar (refreshes every 60 s and on
    window focus), `#/notifications` page with All/Unread, mark as read, mark all as read, Open
    (in-app links only), Show more, plus loading, error and empty states for each role.
  * **E-mail verification** in Account settings: status badge, send/resend code, 6-digit entry,
    separate messages for wrong code (attempts left), expired or cancelled code, and success.
    On a development server without an e-mail provider the code is shown on screen.
  * **Account deletion** in Account settings: danger zone, then a dialog that lists what is deleted
    for your role (resume file, profile, applications, notifications, chats, settings;
    recruiters' postings) and what is not (sent e-mails, anonymous usage counts, backups until
    they expire). Requires the current password and typing DELETE. Disabled for demo accounts.
  * Privacy switches now explain discovery consent; local defaults match the server (off);
    the new-password hint says 8 characters (the server's rule) instead of 6.
  * On phones 320 px wide the top-bar buttons are slightly smaller so the bell fits.
* **Backend fixes found while integrating** (BACKEND_AUDIT B25–B28): a deleted account's token
  could act as a new account on SQLite (id reuse), now rejected; account-deletion error no
  longer echoes storage details; verification gives specific messages; notification
  timestamps carry a timezone.

### Tests on 2026-12-20 (final code)

| Suite | Result |
|---|---|
| Backend suites, SQLite (`run_tests.py`) | **5 / 5 pass**; audit suite **166 / 166** checks (151 before this update) |
| Browser tests, 8 browser/device profiles × 16 tests | **121 passed, 0 failed, 7 skipped** (device-specific skips by design), in two consecutive full runs |
| **Neon PostgreSQL 18.7** (disposable test branch), all backend suites | **5 / 5 pass**; no application changes needed |
| App on Neon's pooled endpoint, end-to-end HTTP checks | **49 / 49 pass** |
| SQLite re-run after the Neon tooling changes | **5 / 5 pass**; audit suite 166 / 166 |

New browser tests: notification centre (badge, mark one, mark all, unread filter, Open link,
server agrees); recruiter notified of a new applicant and admin centre; notification permissions
(signed out → 401, another user's notification → 404, signed-out page); verification (too short,
wrong code with attempts left, expired message, success, persists after reload); account deletion
(cancel, DELETE must match, wrong password, success, old token → 401, login fails); demo account
cannot be deleted.

### Pending now

1. **Create the schema on the Neon production branch**: take a branch of production first
   (the restore window is only **6 hours** on the Free plan), then run
   `alembic upgrade head` with the direct (non-pooled) URL. Not done yet, by your instruction.
2. **E-mail provider** (Resend account and verified domain) so codes and notifications are
   delivered; until then production returns "e-mail delivery is not configured".
3. **Privacy notice** text describing discovery consent, deletion and retention (DPDP Act 2023).
4. Decide whether to turn on `REQUIRE_EMAIL_VERIFICATION` once e-mail works.
5. Still open from before: R2 / Render setup with your credentials (Neon: see below), Docker build,
   HttpOnly-cookie auth and CSP without `'unsafe-inline'` (M7, L7), SBERT evaluation run, a resume
   download/delete button in the UI, Google sign-in (not implemented at the time; added with GitHub on 2026-12-21, see
   SOCIAL_AUTH_IMPLEMENTATION_REPORT.md).
6. Notifications have no live push; the badge refreshes every 60 s and on focus.

### Neon status (2026-12-20)

**Verified:** the app, its migrations and all backend suites work on Neon PostgreSQL 18.7
(test branch `careeratlas-test`, expires 2026-12-27), including the pooled endpoint the app
uses in production. Production branch untouched (no tables). Details: DATABASE_REPORT.md §7,
BACKEND_TEST_REPORT.md §6.

**Remaining deployment limitations**
* Production branch has **no schema yet**; SQLite data has **not** been copied (by your
  instruction). The copy script exists (`scripts/migrate_sqlite_to_postgres.py`).
* **6-hour restore window** (Free plan): take a branch before every migration; consider a paid
  plan before real users.
* Free plan limits: 1 GB per branch, 10 branches, compute scales to zero (first request after
  idle is slower).
* No `statement_timeout` set on the database role yet.
* The browser test suite has only run against SQLite.
* Render, R2, Resend, Gemini: no accounts configured or tested; nothing deployed.
* Rate limits are per process (fine for one Render instance only).
* The Neon CLI setup linked the project's **production** branch in `.env.local`; the app does
  not read that file, but do not point a local server at it for testing.

---


Date: 2026-12-18 · Base commit `ec94c97` + uncommitted working tree (nothing committed or
pushed in this session; nothing deployed).

## Verdict

**Ready for a private / staging deployment. Not yet ready for a public launch.** Two items need
your decision or accounts first: candidate data visibility (SECURITY_AUDIT H3) and password-reset
e-mail (M5). Everything that could be verified without your credentials has been verified; the
steps that need Neon, R2 or Render credentials are documented in DEPLOYMENT_GUIDE.md and have
**not** been run.

## Safety constraints honoured

| Constraint | Status |
|---|---|
| No push to GitHub | Nothing committed or pushed |
| No public deployment | Nothing deployed; no Render, Neon or R2 account accessed |
| Real database not overwritten | `backend/talentlens.db` SHA-256 `f73bdd16…2d1d57` identical before and after; a backup copy is in `backend/backups/` (git-ignored). Migration rehearsals used a copy, PostgreSQL work used a throwaway local server (stopped and removed from use) |
| No credentials exposed | No credentials used or created; scan of all 84 committable files found only placeholders; test runs strip API/DB/R2 variables and ignore `.env` |

## Test results (final runs on the finished code)

| Suite | Result |
|---|---|
| Backend suites on SQLite (`run_tests.py`): API, AI, storage + security, frontend static | **4 / 4 pass** |
| Same suites on **PostgreSQL 17.12** (local, fresh migrated DB per suite) | **4 / 4 pass** |
| Same suites via `pytest` from a **clean venv** built only from `requirements-dev.txt` | **4 / 4 pass**; `pip check` clean |
| Alembic on PostgreSQL 17: upgrade → downgrade → upgrade; `alembic check` (model drift) | pass; no drift |
| SQLite → PostgreSQL copy (copy of your DB) | 610 rows / 9 tables copied and verified; sequences correct; re-run refused |
| Production-mode smoke test (clean install, `APP_ENV=production`, Postgres) | pass: unsafe config refused with clear message; docs hidden; demo off; admin/recruiter self-signup blocked; reset code not leaked; CSP + HSTS present; foreign CORS origin refused; ~190 MB RAM |
| R2 (mocked): API upload → stored → presigned download → replace → delete; R2 endpoint/SigV4 shape; no secret in errors | pass (moto + botocore Stubber; **no real bucket**) |
| **Playwright**, 8 projects × 10 tests (Chromium, Firefox, WebKit; desktop, Pixel 7, iPhone 14, iPhone SE 320 px, iPad Mini, Firefox 375 px) | **73 passed, 0 failed, 7 skipped by design** (final run). See note below |
| `pip-audit` (production deps) / `npm audit` (test tooling) | 0 known vulnerabilities / 0 |

Playwright stability note: across five full or partial runs (73 + 72 + 81 + 180 + 73 test
executions), **one** test failed once: mobile-safari registration, where WebKit reported "Load
failed" (a network-level fetch error, no server error). I suspected a keep-alive race, but a
deliberate 1-second keep-alive did **not** reproduce it (81/81 passed), so that unproven change
was reverted. 260+ subsequent WebKit executions passed. Status: **intermittent, cause unknown,
not fixed**. Retries are disabled so it would show up again.

## Completed

1. **Script loading / single initialisation**
   * `index.html` loads `data.js`, `app.js`, `views.js` exactly once each (it already did; no
     duplicate tags were present in the current file).
   * `initApp()` now runs inside a one-time boot guard (`window.__careerAtlasBooted`).
   * Browser test proves exactly one `/api/health` call on load and that injecting a duplicate
     `views.js` does not start the app again. Static test guards the tag order and count.
   * Removed two unused CDN libraries (pdf.js, mammoth, ~1 MB) and self-hosted the icon library:
     the page now runs no third-party script.
2. **Dependencies**
   * `requirements.txt`: added bounds; added `python-dotenv`; verified clean install on Python
     3.13.9 with no httpx, torch or spaCy pulled into production.
   * `requirements-dev.txt`: **was missing `pytest`**, and declared `httpx` while the installed
     Starlette 1.x TestClient uses `httpx2` (its maintained successor; httpx is only a deprecated
     fallback). Now lists `pytest`, `httpx2` and `httpx`. **httpx is not needed in production**
     (no runtime import); it is only for tests.
   * `requirements-ml.txt`: install order documented; marked not for the free plan.
3. **Deployment files:** `render.yaml` (free plan, Python 3.13.9 pinned, migrations at start
   because pre-deploy is paid-only, no `rootDir` because Render hides files outside it and the
   frontend is at the repo root, no hard-coded secrets, Render-generated JWT secret);
   `Dockerfile` + `.dockerignore`; complete `.env.example`; DEPLOYMENT_GUIDE.md.
4. **Environment variables and production security**
   * All variables the code reads are documented in `.env.example`.
   * Production refuses to start on: missing/SQLite DB, weak JWT secret, `CORS_ORIGINS=*`, local
     storage, incomplete R2, **demo login enabled** (new). The check now runs before the DB engine
     is created (previously an opaque crash).
   * Fixed: **admin self-registration (critical)**, recruiter editing/deleting others' job posts,
     open recruiter sign-up in production, missing CSP, unpinned CDN scripts, 6-character
     passwords, needless CORS credentials, public API docs in production. Details: SECURITY_AUDIT.md.
5. **Neon / PostgreSQL:** migrations, ORM drift check, full API suites, data copy script and
   sequence handling verified on a local PostgreSQL 17.12. Added `MIGRATION_DATABASE_URL`
   (Neon recommends a direct, non-pooled connection for schema changes) and confirmed Neon's
   pooler supports psycopg's protocol-level prepared statements.
6. **Cloudflare R2:** mocked end-to-end tests added; real setup documented (bucket, scoped token,
   endpoint, jurisdiction, no CORS needed).
7. **Phase 7 evaluation:** development, tuning and independent held-out results reported
   separately (EVALUATION_REPORT.md). Found and disclosed that the old "hold-out" set had been
   tuned on; wrote a new 24-resume held-out set after freezing the code (hashes recorded), scored
   it once. Held-out: skills F1 0.949 (95 % CI 0.921–0.974), employment entries F1 0.870,
   government decisions 44/44, ranking nDCG@10 0.960. Errors documented, deliberately not fixed.
8. **Phase 8 Playwright:** `e2e/` suite with 8 browser/device projects (results above).
9. **All tests re-run** (results above); new runner `run_tests.py` and a pytest entry point (the
   suites were scripts that pytest collected as 0 tests).
10. **Reports:** SECURITY_AUDIT.md, EVALUATION_REPORT.md, DEPLOYMENT_GUIDE.md, this file;
    `backend/README.md` updated.

## Failed / not achieved

| Item | Detail |
|---|---|
| Docker image build | **Not built or run**: Docker is not installed on this machine. The Dockerfile is written but unverified. The tested path is the native Python runtime in `render.yaml`. |
| Real Neon connection | Not tested (no credentials, by your instruction). PostgreSQL compatibility was verified on local PG 17.12, not on Neon itself (pooler, TLS, scale-to-zero). |
| Real R2 bucket | Not tested (no credentials). Only mocked. |
| Render deploy / `render.yaml` validation by Render | Not run (no deployment by your instruction). YAML parses and contains no secrets; Render's own Blueprint validation happens when you create it. |
| One intermittent WebKit test failure | Seen once in five runs; cause not established (see above). |
| `pgserver` PostgreSQL package | Had no Windows / Python 3.13 build; used the `embedded-postgres` npm binaries instead (scratch folder only). |

## Pending (needs you, or later work)

**Before a public launch**
1. **Decide candidate visibility (H3):** opt-in visibility, or recruiters see only their applicants;
   mask contact details; scope status changes to the job owner; privacy notice (DPDP Act 2023).
2. **Password-reset e-mail (M5):** choose a provider; store reset codes in the DB.
3. Provide credentials and run DEPLOYMENT_GUIDE steps 1–7 (Neon, optional data copy, R2, Render,
   first admin, verification), first on a Neon branch / staging service.
4. Review and commit the working tree (Phases 5–8 are all uncommitted), then push when you approve.

**Soon after**
5. Rate-limit register / forgot-password / upload; shorter JWT lifetime; plan HttpOnly-cookie
   auth (M6, M7); remove inline handlers so CSP can drop `'unsafe-inline'` (L7); e-mail
   verification (L8).
6. Build and test the Docker image on a machine with Docker.
7. Evaluation: real, consented resumes with two annotators; fix the documented parser errors,
   then measure on a new held-out set v3; revisit fit/stretch ordering (−16 points R@10).
8. UI: no button exists to download or delete a stored resume file (the API supports both).
9. Pin exact versions with a lock file if you want byte-reproducible builds; re-run `pip-audit`
   before each deploy.
10. Neon: consider a least-privilege app role (no DDL) separate from the migration role.

## Files added or changed in this session

* Frontend: `index.html` (scripts), `views.js` (boot guard, password message), `app.js` (password
  rules, recruiter option hidden when disabled), `assets/vendor/lucide-0.460.0.min.js`
* Backend: `app/config.py`, `app/database.py`, `app/main.py`, `app/schemas.py`,
  `app/routers/auth.py`, `app/routers/recruiter.py`, `migrations/env.py`, `requirements*.txt`,
  `.env.example`, `README.md`, `run_tests.py`
* Tests: `tests/_testdb.py`, `tests/conftest.py`, `tests/test_suites.py`,
  `tests/test_frontend_static.py`; extended `tests/test_storage_security.py`; DB setup in
  `tests/test_api.py`, `tests/test_ai.py`
* Evaluation: `eval/holdout_v2.py`, set selectors in both runners, `eval/results/*v2*`,
  `FREEZE_holdout_v2.sha256`
* Deployment: `render.yaml`, `Dockerfile`, `.dockerignore`, `.gitignore`
* Browser tests: `e2e/` (config, server launcher, spec, README; `node_modules` git-ignored)
* Reports: `SECURITY_AUDIT.md`, `EVALUATION_REPORT.md`, `DEPLOYMENT_GUIDE.md`, `FINAL_LAUNCH_REPORT.md`
