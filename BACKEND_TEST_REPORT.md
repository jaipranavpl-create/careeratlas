# CareerAtlas — Backend Test Report

Date: 2026-12-20 · Machine: Windows 11, Python 3.13.9 (`backend/.venv`: FastAPI 0.168.1,
Starlette 1.10.0, SQLAlchemy 2.1.10, Alembic 1.20.1, pypdf 7.4.0, moto, fpdf2) · Node + Playwright
for browser tests. Every result below was produced by running the command shown, in this
session. Nothing is estimated.

## 1. Summary

| Area | Command | Result |
|---|---|---|
| Baseline before any change | `python run_tests.py` | **4/4 suites passed** |
| All backend suites after the changes (SQLite) | `.venv/Scripts/python.exe run_tests.py` | **5/5 suites passed** |
| New audit suite | `tests/test_backend_audit.py` | **151/151 checks passed** |
| Browser end-to-end, 8 browser/device profiles × 10 tests | `cd e2e && npx playwright test` | **73 passed, 7 skipped, 0 failed** |
| Production-mode smoke test (`APP_ENV=production`) | scratch script, throwaway DB | **10/10 checks passed** |
| Upgrade of a **copy** of the dev database | scratch script | **Pass**: no rows lost |
| Parser evaluation vs frozen results | `eval/run_parse_eval.py --set holdout2` / `--set all` (`ENABLE_SPACY=false`) | **68/68 metrics identical** on each set |
| Match evaluation vs frozen results (TF-IDF) | `eval/run_match_eval.py` | **684/684 quality metrics identical**; only timings differ |
| Dependency vulnerabilities | `pip-audit -r requirements.txt`; `pip-audit --path .venv/...` | **No known vulnerabilities** (2 non-PyPI packages not auditable: torch CPU build, en-core-web-sm) |
| Static security scan | `bandit -r backend/app` | **0 high, 0 medium, 6 low** (triaged false positives / intentional) |
| PostgreSQL | `run_tests.py --postgres …` | **Not run.** No PostgreSQL or Docker on this machine |

## 2. Backend suites

| Suite | Scope | Assertions/checks | Result |
|---|---|---|---|
| `test_api.py` | End-to-end API flow: auth, upload, matching, ATS, roadmap, chat, applications, recruiter, admin, directory, settings, reset | 76 asserts | Pass |
| `test_ai.py` | AI consent, redaction, limits, invalid output, fallback, invented numbers, usage/cost (mock provider) | 32 asserts | Pass |
| `test_storage_security.py` | Local + **R2 via moto** (ran, not skipped), presigning, path traversal, production config refusal, upload sniffing | 62 asserts | Pass |
| `test_backend_audit.py` (**new**) | See §3 | 151 checks | Pass |
| `test_frontend_static.py` | Static frontend: script tags, CSP-relevant markup | 12 asserts | Pass |

Change to an existing test (deliberate): `test_api.py` step 9 relied on finding B2 (a recruiter
could move a candidate who never applied and thereby create an application for them). The
candidate now applies first, and the test also asserts that the old behaviour returns 404.
`test_storage_security.py`: the "production config is clean" case now also sets
`SHOW_SAMPLE_CANDIDATES=false` and `EMAIL_BACKEND=none`, and asserts both new refusals.

## 3. New audit suite: `tests/test_backend_audit.py` (151 checks)

| Group | Checks | What is covered |
|---|---|---|
| Authentication | 36 | role escalation (`admin` → 422), mass-assignment ignored, e-mail validation, reserved domain, forged / alg=none / no-exp / bad-sub tokens → 401, no e-mail in JWT, verification request/confirm/wrong code, logout revokes all sessions, change-password revokes old and issues new token, e-mail change needs password + notifies old address, reset code stored hashed, e-mailed, 5-guess void, single use, revokes sessions, rate limits (forgot 5/h, login 10/15 min, register 10/h), demo password immutable |
| Authorization & privacy (roles: anonymous, candidate, two recruiters, admin) | 62 | anonymous 401 / candidate 403 / recruiter 403 on admin; recruiter B blocked (403) on all 7 of recruiter A's job endpoints; private by default; IDOR status change → 404; no application injection; discovery opt-in, minimised view (no contact, resume text, age, category, disability, user id), contact only with permission, **consent withdrawal immediate**; applicant visibility, resume download (owner only, applicants only, `no-store`); score from server not client; recruiter/candidate notifications; candidate cannot self-advance recruiter-managed apps; notification and application IDOR → 404; recruiters cannot apply; samples only in demo mode; deactivated users hidden and rejected; admin self-demotion refused; role change revokes sessions; admin search + pagination; `REQUIRE_EMAIL_VERIFICATION` gates applying and posting; account deletion (password, profile, stored file, sign-in) |
| Invalid / malicious uploads | 14 | encrypted PDF, corrupted PDF (safe message), image-only PDF, page limit, 60 MB DOCX zip bomb (≈ 60 KB upload), zip without document body, exe renamed `.pdf`, NUL binary, empty file, valid DOCX, duplicate detection keeps edits, re-parse on new file, anonymous parse rate limit, oversized text |
| Malformed requests & API hygiene | 14 | malformed JSON, short title, salary min > max, over-long skill/description → 422; pagination; SQL-injection strings in public search and admin search return nothing; `no-store` and security headers; 500 response hides internals; read-only rule → 400; invalid relaxation → 422; rule shows real weights |
| Matching | 12 | determinism, bounds, explainable components, score = sum of points, mandatory eligibility separate from score, empty profile, job without skills, prompt-injected resume text, government relaxation from the admin rule (change → eligibility flips → restore) |
| AI guards | 5 | context fencing, output link/markup stripping, system rule present, retry loop stops at the time budget, timeout restored |
| Concurrency | 2 | 8 parallel duplicate applications → exactly 1 row (others 409); 6 parallel identical registrations → 1 account (others 409) |
| Migrations | 6 | upgrade head, new objects present, downgrade to 0001, re-upgrade, no model/migration drift |

(Counts measured per test function: 36 + 62 + 14 + 14 + 12 + 5 + 2 + 6 = 151.)

Measured during the run: recruiter-ranking vs stored application score drift under TF-IDF = **1 point**
(open item O6 in BACKEND_AUDIT.md).

## 4. Browser tests (frontend preserved)

`e2e/` (Playwright; throwaway SQLite DB, mock AI) on chromium-desktop, firefox-desktop,
webkit-desktop, mobile-chrome, mobile-safari, small-safari, tablet-safari and firefox-narrow
(8 profiles × 10 tests = 80). Final run: **73 passed, 7 skipped** (device-specific tests skip on
non-matching devices by design), 1.8 min.

Two earlier runs in this session failed, for reasons outside the app code. They are recorded
here with what changed in the test harness:
1. **61 passed / 12 failed**: 11 failures were HTTP 429 "Too many sign-ups from this network".
   All browser tests register from 127.0.0.1 and hit the new per-IP sign-up limit (B6). The E2E
   server now sets `RATE_LIMIT_ENABLED=false`; the limits are tested in the backend suite. The
   12th was a Firefox load timeout (see 2).
2. Many tests timed out in `page.goto` waiting for the `load` event: **Google Fonts was
   unreachable from this machine** (`curl https://fonts.googleapis.com/...` → no response in
   15 s). The spec now serves an empty stylesheet for the two Google Fonts hosts
   (`E2E_REAL_FONTS=1` restores real fonts), so the suite does not depend on the network.

## 5. Not tested in this session (and why)

| Item | Reason | How to test |
|---|---|---|
| PostgreSQL (all suites, migration 0002) | No PostgreSQL/Docker installed | `python run_tests.py --postgres postgresql://user@127.0.0.1:5432/postgres` |
| Real e-mail delivery (Resend/SMTP) | No provider account; offline `console` backend used | Configure Resend, request a reset for your own address |
| Real Gemini/OpenAI calls | No keys used (mock provider) | Set a key on a non-production deployment; call `/api/ai/resume-review` |
| Real Cloudflare R2 | moto mock only | Upload + download once against the real bucket |
| Sentence-BERT engine | `ENABLE_SBERT=false`; model not loaded | `ENABLE_SBERT=true python eval/run_match_eval.py` |
| Concurrency on PostgreSQL / multiple instances | SQLite single process only | Part of the PostgreSQL run; rate limits are per process by design |
| Load / performance testing | Out of scope | — |
