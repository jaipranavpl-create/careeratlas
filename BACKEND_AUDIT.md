# CareerAtlas — Backend Audit & Production Hardening

Date: 2026-12-20 · Scope: `backend/app` (FastAPI, SQLAlchemy, matching, AI, storage), its
migrations, tests and deployment config. Method: line-by-line review of every router and
service, then fixes with a regression test for each, then the full test and evaluation suites.
This is an internal engineering review, **not** a third-party penetration test.

Companion reports: [SECURITY_AUDIT.md](SECURITY_AUDIT.md) · [API_DOCUMENTATION.md](API_DOCUMENTATION.md) ·
[DATABASE_REPORT.md](DATABASE_REPORT.md) · [AI_ENGINE_REPORT.md](AI_ENGINE_REPORT.md) ·
[BACKEND_TEST_REPORT.md](BACKEND_TEST_REPORT.md)

## 1. Status at a glance

| | Count | Notes |
|---|---|---|
| Findings fixed and verified by automated tests | **24** | table in §3 |
| Fixed but only partly verifiable here | 2 | e-mail delivery (no provider account yet), PostgreSQL run (no local server) |
| Open / pending (need a decision, credentials or larger work) | 14 | §5 |
| Tests | **5/5 backend suites pass** (incl. 151 new audit checks); browser tests **73 passed, 0 failed** (7 device-specific skips) | [BACKEND_TEST_REPORT.md](BACKEND_TEST_REPORT.md) |
| Parser / matcher quality after the changes | **Identical** to the frozen results (68/68 parser metrics, 684/684 non-SBERT match metrics) | §6 |
| Dependency scan | `pip-audit`: no known vulnerabilities | Bandit: 0 high / 0 medium |

Nothing was pushed or deployed. The real `backend/talentlens.db` was not modified (upgrade was
tested on a copy). No real user data, credentials or external AI/e-mail services were used.

## 2. Behaviour changes you will notice

These are intended consequences of the fixes. Review them before release.

1. **Candidates are private by default.** Recruiters see only (a) candidates who applied to
   *their own* posting, (b) candidates who opted in under Settings → "Visible in recruiter
   searches", and (c) synthetic sample profiles, only in demo deployments. **Existing users are
   not discoverable after the upgrade** until they opt in again, because they never gave explicit
   consent.
2. **Recruiters see only their own postings** in the workspace. Catalogue roles appear only in
   demo mode, or for admins.
3. Recruiters **no longer see age, reservation category or disability**, and see contact details
   and resume text only for applicants (or discoverable candidates who allow contact).
4. A candidate can no longer "Advance" an application to a recruiter's posting: the recruiter
   sets that status. The tracker shows "Recruiter-managed" there. Government and catalogue
   applications still advance as before.
5. **Sign-out ends all sessions** of the account; a password change or reset ends all other
   sessions. Tokens now last 24 h (was 72 h).
6. Changing the sign-in e-mail **asks for the current password** (browser prompt) and the old
   address is told about it.
7. New accounts start **unverified**. A verification code is e-mailed; enforcement is off until
   you set `REQUIRE_EMAIL_VERIFICATION=true`.

## 3. Findings fixed

Severity: **High** = exposure of other people's personal data or privilege escalation;
**Medium** = abuse or integrity risk with real impact; **Low** = hardening / correctness.

| ID | Sev. | Finding & root cause | Files | Fix | Test (all in `tests/test_backend_audit.py` unless named) | Result |
|---|---|---|---|---|---|---|
| B1 | **High** | **Any recruiter could list every candidate** (name, e-mail, phone, full resume, age, category, disability) ranked against **any** job, including other recruiters' jobs. Root cause: `_ranked_candidates` queried all `CandidateProfile` rows with no ownership or consent check (was open item H3). | `routers/recruiter.py`, `serializers.py`, `models.py` | Access model: applicants to the recruiter's own job, opted-in candidates, demo samples. `recruiter_profile_view()` minimises fields. Unknown or private profile ids return the same 404 (no existence oracle) | 7 cross-recruiter endpoint checks (403), "private by default", opt-in, withdrawal, field-minimisation checks | Pass |
| B2 | **High** | **IDOR on pipeline status**: a recruiter could set the status of *any* profile id on *any* job, and `_sync_candidate_application` **created an application** in the candidate's tracker that the candidate never made | `routers/recruiter.py` | `_job_access` + `_visible_profile` on every candidate endpoint; sync updates only an application the candidate made | "IDOR: status change on invisible profile → 404", "recruiter cannot inject an application" | Pass |
| B3 | **High** | `/api/recruiter/jobs` returned **every** recruiter's postings | `routers/recruiter.py` | Own postings only (admins: all) | "recruiter B does not see A's posting" | Pass |
| B4 | Medium | **Password reset did not work in production** (code never delivered), and codes lived in process memory (lost on restart, not shared) | `routers/auth.py`, `models.py`, `services/mailer.py` | Codes stored as HMAC-SHA256 in `auth_codes`, 15-min expiry, 5 attempts, single use, older codes voided; delivered by Resend (HTTPS) or SMTP; reset ends all sessions | hash-only storage, e-mailed, 5-guess void, single use, revokes sessions | Pass (offline; **real delivery unverified**, see O2) |
| B5 | Medium | **Tokens could not be revoked**: logout was client-side only; password change/reset and role changes left old tokens valid for 72 h | `security.py`, `routers/auth.py`, `routers/admin.py`, `app.js` | `users.token_version` in every token; bumped by logout, password change/reset, role change and deactivation. `POST /api/auth/logout` (frontend calls it). 24 h default | logout, change-password, reset, role change → old token 401 | Pass |
| B6 | Medium | **Rate limits missing** on register, forgot/reset, upload and analyze; the login limit keyed on the client IP, which is **spoofable** because uvicorn trusts `X-Forwarded-For` from anyone (`--forwarded-allow-ips='*'`) | `services/ratelimit.py`, `routers/auth.py`, `routers/resumes.py` | Sliding-window limiter; every sensitive limit **also** keyed on the target e-mail / user id, which a client cannot rotate | register 10/h/IP, forgot 5/h/address, login 10/15 min, parse 30/h | Pass (per-process: O4) |
| B7 | Medium | **E-mail change without re-authentication**: a stolen token could change the login e-mail, then reset the password = account takeover | `routers/auth.py`, `schemas.py`, `views.js` | Current password required; old address notified; verification reset | without, wrong and right password; old-address notice | Pass |
| B8 | Medium | **No e-mail verification** (was L8) | `routers/auth.py`, `security.py`, `models.py` | Verify flow (`/auth/verify-email/*`); `require_verified` guards applying and job posting when `REQUIRE_EMAIL_VERIFICATION=true` | request/confirm/wrong code; enforcement on applications and job posts | Pass |
| B9 | Medium | **Upload resource exhaustion**: no PDF page cap, DOCX zip bombs expanded fully, parsing ran **on the event loop** (`async` endpoint calling sync code, which stalls every request), anonymous parsing unlimited | `services/nlp_parser.py`, `routers/resumes.py` | 30-page cap, encrypted/damaged-PDF handling, DOCX entry/size/ratio checks before opening, 100k-char cap, parse in thread pool, per-IP/per-user limits | encrypted, corrupted, blank, over-page, zip bomb, fake DOCX, exe, NUL binary, empty | Pass |
| B10 | Medium | **Admin rule editor had no effect**: editing `category_relaxation` did not change eligibility (hard-coded in `eval_govt`); `matching_weights` showed **stale** weights (0.52/0.12/0.18/0.18 vs real 0.30/0.50/0.10/0.10) and edits were ignored | `services/matcher.py`, `seed_data.py`, `routers/admin.py` | Relaxation loaded from DB at start-up and applied live on save (validated 0–15 yrs); weights/thresholds synced and read-only (400 explains why) | rule changes eligibility; invalid → 422; read-only → 400; shows real weights | Pass |
| B11 | Medium | Shared **demo account password could be changed** by any visitor, locking others out (demo deployments) | `routers/auth.py` | Demo passwords and e-mails immutable; demo logout does not end other visitors' sessions | "demo account password cannot be changed" | Pass |
| B12 | Low | Client-controlled application data: `POST /applications` stored the **client's `score`**; candidates could set their own application to "Offer" | `routers/applications.py`, `views.js` | Score always computed on the server; recruiter-managed applications refuse candidate status changes (UI hides the button) | score 99 ignored; stored = shown; 403 on advance/patch | Pass |
| B13 | Low | Application score computed with a **different formula** (no semantic part) than the Matches page, so tracker and Matches disagreed | `services/matcher.py`, `routers/applications.py` | `score_private/score_govt` use the same corpus as `/api/matches`, so the stored score equals the score the candidate saw | "stored score == score the candidate was shown" | Pass (residual: O6) |
| B14 | Low | Mandatory eligibility mixed into the similarity score for private jobs (only implicit via `bucket`) | `services/matcher.py` | `eligibility` block (`mandatory` vs `advisory`) on every private and government evaluation, independent of score | "mandatory eligibility separate from score" | Pass |
| B15 | Low | Duplicate registration/application **race → HTTP 500** (IntegrityError at flush/commit) | `routers/auth.py`, `routers/applications.py` | Caught, returns 409 | 8 concurrent applies → 1 row; 6 concurrent registrations → 1 account | Pass |
| B16 | Low | **Info leakage**: `"Could not extract text: {exc}"` echoed parser exceptions; storage errors echoed exception text; unhandled errors used framework default | `routers/resumes.py`, `main.py` | User-safe messages; global JSON 500 handler logs type server-side | "500 hides internals", "corrupted PDF → safe message" | Pass |
| B17 | Low | Missing input bounds: unbounded resume text, job description, skill lists; salary min > max accepted; free-text `category`; e-mail format unchecked; unbounded admin text | `schemas.py` | Length/size caps on every field, e-mail validation, salary/age range validators, category enum, URL pattern for data sources | 422 checks for each | Pass |
| B18 | Low | Admin could **remove their own admin role** (last-admin lock-out); role changes were not audited | `routers/admin.py` | Refused; changes logged (ids only) and sessions revoked | "admin cannot remove own admin role" | Pass |
| B19 | Low | Synthetic **sample candidates** would appear to real recruiters in production | `config.py`, `routers/recruiter.py` | `SHOW_SAMPLE_CANDIDATES` (follows demo mode); production refuses `true` | visible in demo, hidden when off; `production_problems` test | Pass |
| B20 | Low | No way to **delete an account** (data-subject right under DPDP Act 2023) | `routers/auth.py` | `DELETE /api/auth/account` (password + "DELETE"): profile, file in storage, applications, chats, notifications, codes; AI usage rows anonymised | deletes profile and file; login fails | Pass |
| B21 | Low | API responses with personal data were cacheable; JWT carried the e-mail address | `main.py`, `security.py` | `Cache-Control: no-store` on `/api/*`; e-mail removed from token; `exp/iat/sub` required | header + token checks | Pass |
| B22 | Low | AI: no total time budget (worst case ≈ 3 attempts × 30 s × 2 providers); untrusted resume text not fenced; output not sanitised server-side | `services/ai/providers.py`, `services/ai/service.py` | 45 s budget across retries and fallback; `<context>` fencing + system rule; links/markup stripped | budget, fencing, sanitising checks; existing AI suite | Pass |
| B23 | Low | No notifications | `services/notify.py`, `routers/notifications.py`, `models.py` | In-app notifications + e-mail (respects preferences), sent as background tasks: application submitted, new applicant (recruiter), status change (candidate) | recruiter & candidate notified; IDOR on mark-read → 404 | Pass |
| B24 | Info | Bandit: SHA-1 cache key flagged High; `assert` in provider retry path | `services/semantic.py`, `services/ai/providers.py` | `usedforsecurity=False`; explicit error | Bandit re-run: 0 high | Pass |
| B25 | **Medium** | **A deleted account's login token could work for a new account.** Found by the browser tests on 2026-12-20. SQLite (development) can reuse the highest deleted row id; the old token named that id and carried the same session version (0), so it was accepted as the new user. PostgreSQL sequences never reuse ids, so Neon was not affected | `security.py`, `models.py` | Tokens issued before the account's `created_at` are rejected; `users` uses `sqlite_autoincrement` for new SQLite databases | forged pre-creation token → 401, same token issued now → 200; browser deletion test (old token → 401) on 8 browser profiles | Pass |
| B26 | Low | Account deletion returned the storage error text to the user (`Could not delete your stored resume file (<details>)`) | `routers/auth.py` | Generic message; the exception type is logged | simulated storage failure: 502, account kept, no details in the response | Pass |
| B27 | Low | Verification confirm returned one generic message, so a signed-in user could not tell a wrong code from an expired one | `routers/auth.py` | Specific messages (attempts left / expired / cancelled) for the signed-in owner of the code; password reset stays generic | wrong ("4 attempts left"), expired, malformed (422), no token (401) | Pass |
| B28 | Low | Notification times were sent without a timezone on SQLite, so browsers showed them hours off ("6 h ago" for a new item in UTC+5:30) | `services/notify.py` | `createdAt` always carries `+00:00` | offset check | Pass |

## 4. Areas reviewed and found sound (unchanged)

PBKDF2-SHA256 hashing (150 000 iterations, per-user salt, constant-time compare); JWT algorithm
pinned; role taken from the database on every request (never from the token); deactivated users
rejected on every request; registration cannot create admins (fixed earlier, re-tested);
SQLAlchemy ORM everywhere with bound parameters (no string-built SQL; injection probes return
nothing); applications, chats, profile and file endpoints scoped to the owner; file type by
content sniffing; storage keys contain no personal data; R2 presigned 5-minute downloads;
production start-up refuses unsafe settings; security headers and CSP; AI consent gate and PII
redaction; usage/cost logging.

## 5. Open / pending — not done, with the reason

| ID | Item | Why not done | What is needed |
|---|---|---|---|
| O1 | **Google OAuth / account linking** | *Update 2026-12-21: implemented, together with GitHub (SOCIAL_AUTH_IMPLEMENTATION_REPORT.md).* At the time of this audit: not present in the codebase, so there was nothing to audit. Building it needs a Google Cloud OAuth client and a decision on linking rules | Your decision + OAuth client ID/secret. Rules to apply: link only to a **verified** Google e-mail, never auto-link to an unverified local account |
| O2 | **Real e-mail delivery** | No Resend/SMTP account or verified sending domain | Create the account, verify the domain, set `EMAIL_BACKEND=resend`, `RESEND_API_KEY`, `EMAIL_FROM`; send one reset to yourself |
| O3 | **PostgreSQL test run** | No PostgreSQL or Docker on this machine. Migration 0002 was verified on SQLite only (upgrade → downgrade → re-upgrade, no model drift) | `python run_tests.py --postgres postgresql://user@127.0.0.1:5432/postgres` on a local PostgreSQL 16/17 before deploying |
| O4 | Rate limits are **per process** | Render free runs one instance, where they hold | Move counters to Postgres/Redis before running more than one instance |
| O5 | Token in `localStorage`; CSP `'unsafe-inline'` | Needs cookie + CSRF migration and an inline-handler refactor of the frontend | Planned frontend work (was M6/L7) |
| O6 | Recruiter ranking can differ from the stored application score by a few points when TF-IDF is the engine (IDF is fitted per batch; measured drift 1 point) | Fixing it means changing the TF-IDF corpus, which would invalidate the frozen evaluation | Use SBERT (no batch effect) or fit TF-IDF on a fixed reference corpus and re-run `eval/run_match_eval.py` |
| O7 | AI and parsing run in the request (thread pool + 45 s budget), not a job queue | Acceptable for beta load; a queue needs a worker service | Add a worker (e.g. Render background worker + DB-backed queue) if AI latency or volume grows |
| O8 | SBERT path not re-run this session | `ENABLE_SBERT=false` in production; model not loaded here | Run `ENABLE_SBERT=true python eval/run_match_eval.py` on a machine with the ML extras |
| O9 | Parser accuracy improvements | Not attempted, to avoid over-fitting the evaluated rules; accuracy re-measured unchanged on the independent hold-out v2 (skills F1 0.949, degrees F1 0.95) | New labelled resumes (especially PDFs from real templates) before further tuning |
| O10 | Postgres statement timeout | Neon's pooled endpoint may reject start-up `options`; not testable without Neon | Set `ALTER ROLE <app_role> SET statement_timeout = '15s'` in Neon |
| O11 | `REQUIRE_EMAIL_VERIFICATION` default off | Turning it on before e-mail works would lock users out | Turn on after O2 |
| O12 | Frontend UI for new APIs (notifications, verify e-mail, delete account, applicant resume download) | Brief said preserve the frontend; APIs are ready and documented | Small UI additions when you want them |
| O13 | Privacy notice | Text/legal decision | Explain discovery consent, recruiter visibility, AI processing, deletion |
| O14 | Backups | Neon point-in-time restore is a Neon plan setting; local backups are git-ignored | Confirm Neon PITR window; restrict who has Neon console access |

## 6. Evidence that existing functionality is preserved

* All original backend suites pass unchanged, except one deliberate update: the recruiter
  status-sync step now has the candidate **apply first** (the old step relied on the B2 bug).
* Browser tests (Playwright, 8 browser/device profiles × 10 tests): **73 passed, 7 skipped** (device-specific).
* Parser evaluation, production config (no spaCy): **all 68 metrics identical** to
  `parse_holdout_v2_FIRST_RUN_production_nospacy.json` and to `parse_all_without_spacy.json`.
* Match evaluation (TF-IDF): **all 684 quality metrics identical** to
  `match_eval_with_holdout_v2_FIRST_RUN.json` (only timings differ).
* Upgrading a **copy** of the local development database: no rows lost, new columns and tables
  added, 0 users discoverable afterwards (as intended).
