# CareerAtlas — Security Audit

Date: 2026-12-18 · Scope: FastAPI backend (`backend/app`), static frontend (`index.html`,
`app.js`, `views.js`, `data.js`), deployment configuration (`render.yaml`, `Dockerfile`,
`.env.example`), migration scripts and test tooling.
Method: manual code review of authentication, authorisation, uploads, storage, configuration and
headers; automated regression tests for every fix; production-mode smoke test of a clean install
on local PostgreSQL 17; `pip-audit` of the exact production dependency set; `npm audit` of the
test tooling. This is an internal review, **not** a third-party penetration test.

## Summary

**Update 2026-12-20 (backend audit):** the open launch blockers from the 2026-12-18 review are
resolved: **H3** (candidate data access) and **M5** (password reset) are fixed, together with
M7 (rate limits) and L8 (e-mail verification); M6 is partly fixed (tokens are now revocable and
last 24 h). Full detail of the new work: [BACKEND_AUDIT.md](BACKEND_AUDIT.md) (findings B1–B24).

| Severity | Found (both reviews) | Fixed | Open |
|---|---|---|---|
| Critical | 1 | 1 | 0 |
| High | 5 (H1–H3, B2, B3) | 5 | 0 |
| Medium | 11 (M1–M7, B5, B7, B9, B11) | 10 | 1 (M6 remainder: token in localStorage) |
| Low / hardening / info | 15 (L1–L8, B16–B18, B20–B22, B24) | 14 | 1 (L7: CSP `'unsafe-inline'`) |

(L8 e-mail verification is counted once, under Low, although B8 rated it Medium in the new review.)

**Before public launch still required:** real e-mail delivery configured and tested (O2), one
test run on PostgreSQL (O3), and a privacy notice that describes discovery consent (O13). See
"Before going public" below.

## Findings fixed on 2026-12-20

| ID | Severity | Finding | Fix | Verified by |
|---|---|---|---|---|
| H3 / B1 | **High** | Any recruiter could list every candidate's full profile for any job | Applicants to own jobs + explicit discovery opt-in (`discoverable_at`) + demo-only samples; age/category/disability never shown to recruiters | `test_backend_audit.py` privacy section |
| B2 | **High** | IDOR: any recruiter could change any candidate's status on any job and create applications for them | Ownership + visibility check on every candidate endpoint; no application injection | IDOR checks |
| B3 | **High** | Recruiter workspace listed other recruiters' postings | Own postings only | test |
| M5 / B4 | Medium | Password reset not delivered in production; codes in memory | Hashed DB codes, Resend/SMTP delivery, attempts, single use, session revocation | tests (delivery offline only) |
| B5 | Medium | Tokens not revocable (logout, password change, role change) | `token_version` claim; `POST /api/auth/logout` | tests |
| M7 / B6 | Medium | No rate limits on register/reset/upload; login limit bypassable with spoofed `X-Forwarded-For` | Limiter keyed on IP **and** account/e-mail | tests |
| B7 | Medium | E-mail change without re-authentication (takeover path) | Password required; old address notified | tests |
| L8 / B8 | Medium | No e-mail verification | Verification flow + optional enforcement | tests |
| B9 | Medium | Upload DoS: PDF pages, DOCX zip bombs, parsing on the event loop | Caps, zip inspection, thread pool, limits | tests |
| B11 | Medium | Demo password changeable by any visitor | Immutable demo credentials | test |
| B16 | Low | Exception text returned to clients | Safe messages, JSON 500 handler | test |
| B17 | Low | Unbounded / unvalidated input fields | Schema limits and validators | tests |
| B18 | Low | Admin self-demotion; unaudited role changes | Refused; logged; sessions revoked | test |
| B20 | Low | No account deletion | `DELETE /api/auth/account` | test |
| B21 | Low | Cacheable personal-data responses; e-mail in JWT | `no-store`; e-mail removed; claims required | test |
| B22 | Low | AI prompt injection / unbounded AI latency | Fencing, output sanitising, 45 s budget | tests |
| B24 | Info | Bandit SHA-1 / assert findings | Fixed | Bandit re-run |

## Fixed findings

| ID | Severity | Finding | Fix | Verified by |
|---|---|---|---|---|
| C1 | **Critical** | `POST /api/auth/register` accepted `"role": "admin"`. Anyone could create an administrator and then promote or deactivate any account. The UI only offered candidate/recruiter, but the API did not enforce it. | Registration schema accepts only `candidate` / `recruiter`; admins are created only with `scripts/create_admin.py` | `test_storage_security.py` (422); production smoke test (422) |
| H1 | High | A recruiter could **edit or delete another recruiter's job post** (only the `custom` flag was checked, not ownership) | `_require_owner`: recruiters may change only posts where `recruiter_id` is their own; admins any | `test_storage_security.py` (403 for the other recruiter, 200 for the owner) |
| H2 | High | Open self-service recruiter sign-up. Combined with H3, anyone could register as a recruiter and download every candidate's name, e-mail, phone and full resume text | New `ALLOW_RECRUITER_SIGNUP`: default **off in production** (on in development). The UI hides the option when off, an admin promotes accounts in the Admin console, and the API returns 403 | test (403 + health flag); production smoke test (403) |
| M1 | Medium | Shared demo accounts have a published password (`demo1234`). Enabling demo login in production would hand any visitor the demo **admin** console and the demo **recruiter** view of all candidates | Production now **refuses to start** with `ENABLE_DEMO_LOGIN=true`; demo accounts are not seeded or accepted when it is off (as before) | `production_problems()` test |
| M2 | Medium | Three third-party scripts loaded from unpkg/cdnjs **without Subresource Integrity**. Two of them (pdf.js, mammoth, ~1 MB) were no longer used at all | Unused scripts removed; lucide 0.460.0 (ISC licence) **self-hosted** in `assets/vendor/`. The page now loads no third-party script | static test + browser tests (icons render, no CSP errors) |
| M3 | Medium | No Content-Security-Policy | CSP on all frontend responses: `default-src 'self'; script-src 'self' 'unsafe-inline'; … object-src 'none'; frame-ancestors 'none'`. Fonts are allowed from Google Fonts only. (`'unsafe-inline'` remains, see L7) | API test; 73 browser tests across 3 engines fail on any CSP violation |
| M4 | Medium | With `APP_ENV=production` and no `DATABASE_URL`, the app crashed with an opaque SQLAlchemy parse error instead of the safety message, which hides misconfiguration during deploy | Production checks run before the engine is created: `Refusing to start in production: DATABASE_URL is not set; JWT_SECRET …; CORS_ORIGINS …` (names settings, never values) | manual run from a clean install |
| L1 | Low | Minimum password length 6 | 8 for register, reset and change (API + UI messages) | test (422 for 7 characters) |
| L2 | Low | CORS sent `allow_credentials=True`, but auth is a Bearer header and no cookie is ever used | `allow_credentials=False`; production refuses `CORS_ORIGINS=*` (as before) | test; smoke test: a foreign origin gets no CORS grant |
| L3 | Low | Swagger UI / OpenAPI schema public in production | `ENABLE_API_DOCS`, default off in production | smoke test: `/docs`, `/openapi.json` → 404 |
| L4 | Low | Test suites hard-coded SQLite but nothing stopped a developer pointing them elsewhere; a local `.env` (which may hold a Neon URL or API keys) could also reach tests | Tests accept `TEST_DATABASE_URL` for **localhost only**, ignore `.env`, and strip `DATABASE_URL`, `MIGRATION_DATABASE_URL`, `TARGET_DATABASE_URL`, API and R2 keys from the environment | `_testdb.py`, `run_tests.py` |
| L5 | Low | `.env.example` implied that `.env` was read, but it was silently ignored, inviting people to export secrets in shell history | `python-dotenv` loads `backend/.env` locally and never overrides real environment variables | manual |
| L6 | Low | `.gitignore` did not cover `.env.*` variants or test/e2e artefacts | Added; verified nothing env/db/backup/upload-like would be committed; credential-pattern scan of all 84 committable files found only `.env.example` placeholders | `git check-ignore`, scan |

## Open findings from 2026-12-18 (status updated 2026-12-20)

| ID | Severity | Finding | Why not fixed now | Recommendation |
|---|---|---|---|---|
| ~~H3~~ **FIXED 2026-12-20 (B1)** | High | **Candidate data access model.** Any recruiter or admin can list **all** candidate profiles (name, e-mail, phone, full resume text, parsed details) ranked against **any** job, including jobs they don't own, and can change any candidate's pipeline status (which syncs into the candidate's own tracker). Candidates never opt in to being visible. H2 reduces exposure to admin-approved recruiters, but every approved recruiter still sees everyone. | This is a product and privacy-law decision (India's DPDP Act 2023 requires consent for the purpose of processing). Changing it alters core recruiter features. | Before public launch, choose one: (a) candidates opt in to "visible to recruiters" (default off), or (b) recruiters see only candidates who applied to their own jobs. Also mask contact details until a candidate accepts, scope status changes to the job owner, and update the privacy notice. |
| ~~M5~~ **FIXED (B4)** | Medium | **Password reset does not work in production.** The code is correctly never returned by the API, but nothing sends it by e-mail. Codes are also in-process memory (lost on restart). | Needs an e-mail provider account and domain. | Add a transactional e-mail provider (e.g. Resend, Postmark, SES); store hashed codes in the DB with expiry; until then, admins reset passwords manually. |
| M6 **PARTLY FIXED (B5)**: now 24 h and revocable; still in localStorage | Medium | JWT stored in `localStorage` (72 h, not revocable on logout). Any XSS could read it. Deactivating an account does revoke access (checked on every request). | Moving to HttpOnly cookies needs CSRF protection and frontend changes. | Shorten `JWT_EXPIRE_HOURS` (e.g. 12), keep CSP strict, and plan a cookie + CSRF migration. |
| ~~M7~~ **FIXED (B6)**, still per process | Medium | Rate limits are per-process memory: login (10 / 15 min per e-mail+IP) and AI quotas. Register, forgot-password and upload have no rate limit, so sign-up spam and resume-parse CPU abuse are possible. | Needs a shared store for more than one instance. Render free runs one instance, so the current limits do hold there. | Add per-IP limits on register, forgot-password and upload; move counters to Postgres or Redis before scaling out. |
| L7 | Low | CSP needs `'unsafe-inline'` for scripts because the views use inline `on*` handlers. User-supplied text is escaped (`esc()`) before insertion, but the CSP is the second line of defence. | Requires refactoring every inline handler to `addEventListener`. | Refactor gradually, then drop `'unsafe-inline'`. |
| ~~L8~~ **FIXED (B8)** | Low | No e-mail verification on sign-up; anyone can register any address. | Needs e-mail (M5). | Verify e-mail before recruiter promotion and before sending notifications. |

## Areas reviewed and found sound

* **Passwords:** PBKDF2-SHA256, 150 000 iterations, per-user random salt, constant-time compare.
* **JWT:** HS256 with the algorithm pinned on decode; expiry enforced; production refuses a
  missing, short (< 32 characters) or development secret. `render.yaml` has Render generate
  a 256-bit secret.
* **Login throttling** (429 after 10 failures) and **reset-code attempt limit** (5).
* **Uploads:** size limit before the body is read (413), type decided by file content, not
  name (an `.exe` renamed to `.pdf` gives 415), path-traversal-safe local storage.
* **Storage keys** contain no personal data (`resumes/<user_id>/<random>.<ext>`); R2 bucket is
  private; downloads use 5-minute presigned URLs with a sanitised filename; storage errors never
  include credentials (tested).
* **Applications** endpoints are scoped to the owning user.
* **Headers:** `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`,
  `Permissions-Policy`, HSTS in production, CSP (new).
* **Logging:** access logs omit query strings; database URLs are logged masked
  (`scheme://host/db`); no secret appeared in the production smoke-test log.
* **AI features** (from Phase 4): consent-gated, PII redaction before sending, per-user and
  global quotas; keys only from the environment.
* **Migration script:** never writes to the SQLite source, works from a verified backup, refuses
  a non-empty target, and copies in a single transaction.

## Dependency scan

2026-12-20 (this audit), with pip-audit 2.10.1 and Bandit 1.9.4 in a throwaway virtualenv:

* `pip-audit -r backend/requirements.txt` (fresh resolve of the production set): **no known vulnerabilities**.
* `pip-audit` of the installed development venv (production + dev + ML extras): **no known
  vulnerabilities**; `torch 2.16.0+cpu` and `en-core-web-sm 3.8.0` are not on PyPI and could not be audited.
* Bandit on `backend/app`: **0 high, 0 medium, 6 low**, all triaged: the development JWT secret
  constant (production refuses it), `"bearer"`/`"False"` string false positives, `random` for
  retry jitter (not security), and two `try/except/pass` around an optional embedding disk cache.

2026-12-18: `pip-audit` no known vulnerabilities; `npm audit` (Playwright tooling) 0.

## Before going public: checklist

- [x] Decide and implement H3 (candidate visibility / consent) — done 2026-12-20
- [ ] Update the privacy notice: discovery consent, what recruiters see, AI processing, deletion
- [ ] E-mail: Resend account + verified domain; `EMAIL_BACKEND=resend`, `RESEND_API_KEY`, `EMAIL_FROM`; test a reset end to end; then `REQUIRE_EMAIL_VERIFICATION=true`
- [ ] Run `python run_tests.py --postgres <local admin URL>` once on PostgreSQL 16/17
- [ ] Render: `APP_ENV=production`, Render-generated `JWT_SECRET`, `CORS_ORIGINS` = the site URL, `SHOW_SAMPLE_CANDIDATES=false`
- [ ] R2 token scoped to **one** bucket with Object Read & Write only; bucket public access **off**
- [ ] Neon: app uses a non-owner role if possible; `statement_timeout` on that role; credentials only in the Render dashboard
- [ ] Create the first admin with `scripts/create_admin.py` (12+ character password)
- [ ] Rotate any credential that was ever pasted into chat, e-mail or a ticket
