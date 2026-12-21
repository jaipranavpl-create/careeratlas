# Backend Engineering Audit: Phase 4

*2026-12-20 · branch `phase4-backend-engineering` (from `c714834`, Phase 3) · not pushed, not deployed.*

This audit builds on the earlier reviews (`SECURITY_AUDIT.md`, `BACKEND_AUDIT.md`), which had already fixed the access-control, privacy, upload and AI-consent issues. Phase 4 re-checked every subsystem, **measured** where possible, and fixed what was genuinely weak. Where something was already sound, it is listed as such with the evidence, not rewritten.

## 1. How the inspection was done

| Area | Method | Evidence |
|---|---|---|
| Authorization on every route | Walked FastAPI's dependency tree for all 100 `/api` routes that existed then and listed each route's guard (now 106 routes, 34 public, after Google/GitHub sign-in) | 31 routes need no sign-in, by design: sign-in and reset; health; reference data (catalog, degrees, knowledge base, job lists); anonymous resume and ATS checks (IP rate-limited, nothing stored without an account); and the signature-checked webhook. Every admin route requires `admin`. Every recruiter route requires `recruiter`/`admin` and checks job ownership (existing IDOR tests) |
| N+1 queries | Counted SQL statements per request with 3 and then 15 candidates, across 10 heavy endpoints | Identical counts at both sizes on every endpoint (DATABASE_OPTIMIZATION_REPORT.md) |
| Indexes | Timed hot queries on a synthetic 200 000-row database; `EXPLAIN QUERY PLAN` | All use an index, median < 0.7 ms. Composite indexes **not** justified |
| Upload limits | Raw-socket chunked upload against a real uvicorn server, old vs new code | Old: **200 MB accepted** without a response. New: cut off at 5.1 MB with 413 |
| Dependencies | `pip-audit -r requirements.txt`; `bandit -r app -ll` | No known vulnerabilities; no medium/high findings |
| Matching regression | Frozen evaluation re-run, compared value by value | 2 126 quality values identical |
| Migrations | 0003→0004→0003→0004 on SQLite with rows. PostgreSQL: see the evidence column | SQLite upgrade, rollback, re-upgrade and model-drift checks pass in `test_backend_audit.py` (re-run 2026-12-21, now through 0005). Full suite on the Neon **test** branch: reported in Phase 4, but **unverified**: no recorded output was kept. A leftover temporary database on the Neon test branch, migrated to 0004, shows that a run was at least started |

## 2. Findings

Severity: **Critical** = exploitable now with serious impact. **High** = realistic abuse or integrity failure. **Medium** = weakness with real but limited impact. **Low** = hardening or operability.

| ID | Sev. | Finding | Status | Fix / evidence |
|---|---|---|---|---|
| P4-1 | **High** | **Unbounded chunked uploads.** The size check read only `Content-Length`. A chunked request (no length) was parsed and spooled to disk whole: measured **200 MB accepted** with no response, so a few clients could exhaust disk and memory | **Fixed** | FastAPI `max_body_size` counts bytes as they stream in. Measured: 413 after 5.1 MB, on a real server |
| P4-2 | Medium | Password hashing: PBKDF2-SHA256 at **150 000** iterations, below the OWASP recommendation of 600 000 | **Fixed** | 600 000 iterations. Self-describing hash format; old hashes still verify and are **upgraded at the next sign-in** (tested). Cost: about 220 ms per sign-in on this machine |
| P4-3 | Medium | No check against common passwords (`password123`, `12345678`… were accepted) | **Fixed** | NIST SP 800-63B-style policy on register, reset and change: common-password list, minimum variety, not containing the e-mail or name, not the same as the current password. Reset checks it **before** the account lookup, so it reveals nothing about which accounts exist, and before the code is used, so a rejected password doesn't burn the code |
| P4-4 | Medium | Sign-in throttling counted **successful** sign-ins: 10 normal sign-ins in 15 minutes locked a legitimate user out | **Fixed** | Only failures count. A success clears the per-IP failure counter. A broad per-IP cap (300 per 15 min) is kept against credential stuffing |
| P4-5 | Medium | **Admin actions not auditable**: only a free-text log line, lost on restart and unsearchable | **Fixed** | `admin_audit_log` table. Every admin change (user role/active, government jobs, degrees, skills, rules, sources) writes a row **in the same transaction** as the change. No personal data in details. `GET /api/admin/audit-log` |
| P4-6 | Medium | **E-mail outcomes not recorded.** A failed send was a log line; "accepted by provider" could not be told apart from "delivered"; no retry | **Fixed** | `email_events` table (masked recipient, no body or code). Statuses: `accepted`/`failed`/`logged`/`disabled`. A **signature-verified Resend webhook** adds `delivered`/`delayed`/`bounced`/`complained`/`rejected`, never moving a status backwards. Retries: 3 tries with backoff on 429/5xx/network under one idempotency key (at most one e-mail); 4xx is not retried |
| P4-7 | Medium | Resume parser **silently** discarded impossible dates and silently defaulted the reservation category to "General" | **Fixed (reported)** | `details.quality`: per-field status (found / assumed / missing), rule-based confidence, warnings (future or inverted dates, overlapping jobs, no skills section, almost no text, instruction-like text). The category default is now marked **assumed** |
| P4-8 | Low | AI data fencing matched only exact lower-case tags (`</CONTEXT>` or `</ context>` passed through) | **Fixed** | Case- and space-insensitive regex |
| P4-9 | Low | No check that AI output doesn't quote the system prompt | **Fixed** | Replies containing distinctive prompt fragments are withheld (structured features return 502; chat falls back to rule-based) |
| P4-10 | Low | Identical AI requests cost quota and money each time | **Fixed** | Per-user cache (1 h TTL, keyed on the full context, so any profile change is a miss). Consent is re-checked before serving from cache |
| P4-11 | Low | No way to tie a user's error report to a log line; no latency metrics | **Fixed** | `X-Request-ID` on every response and in 500 bodies, on every log line, optional JSON logs. Per-route p50/p95 by **route template**. Admin system-health endpoint |
| P4-12 | Low | Jobs could not separate required from preferred skills, so nice-to-haves were scored as mandatory | **Fixed** | `preferredSkills`: bonus only, at most 5 points; missing ones never lower a score (tested). Existing jobs score exactly as before |
| P4-13 | Low | Deleting an account would leave new log rows linked to the user id on SQLite (foreign keys off) | **Fixed (preventive)** | Explicit unlinking in account deletion |

**Critical findings: none.**

## 3. Verified sound, no change needed

- **Authorization:** every protected route has the right dependency (automated listing). Cross-user and cross-recruiter access is covered by the existing IDOR tests (still passing).
- **OTPs:** `secrets.randbelow`; stored as an HMAC (keyed with the server secret); single-use; 5 attempts; expiry; earlier codes voided when a new one is issued.
- **JWT:** algorithm pinned, `exp`/`iat`/`sub` required, revocation via `token_version`, issued-before-account-creation tokens rejected.
- **Errors:** generic 500s with no stack, SQL or paths (tested again; now with a request id).
- **Queries:** no N+1. Indexes adequate at 200k rows. Pagination present on users, jobs, candidates and applications.
- **AI engine:** retries with backoff and jitter, provider fallback, time budget, schema validation, PII redaction, invented-number guard, per-user and global quotas, token and cost logging (already present; tested).
- **Eligibility:** deterministic rules only; closed notifications labelled "reference only, not a current vacancy"; records carry verification status and linked sources.

## 4. Open: not fixed, with the reason

| ID | Item | Why open | What is needed |
|---|---|---|---|
| O-1 | Rate limits and AI cache are **in process** | Correct for one Render instance | A shared store (Postgres or Redis) before running more than one instance |
| O-2 | Token in `localStorage`; CSP `'unsafe-inline'` | Needs a cookie + CSRF migration and an inline-handler refactor of the frontend | Planned frontend work |
| O-3 | Register returns 409 for an existing e-mail (account enumeration) | Removing it needs an e-mail-first sign-up flow (UX change). Mitigated by 10 sign-ups per hour per IP | Product decision |
| O-4 | **Scanned PDFs (OCR)** and legacy **.doc** are not supported | OCR needs Tesseract or a paid API (heavy for Render free); `.doc` needs a converter. Uploads with almost no text now get a clear warning | Decide on an OCR service |
| O-5 | Malware scanning of uploads | Needs ClamAV or a scanning API; files are never executed or served inline, types are checked by content, and downloads go through presigned R2 URLs | Optional ClamAV sidecar or R2 + scanning service |
| O-6 | Postgres `statement_timeout` | A role setting in Neon | `ALTER ROLE … SET statement_timeout='15s'` |
| O-7 | No job queue (AI/parsing in the request; e-mail after the response) | Acceptable at beta load | A worker + DB-backed queue if volume grows |
| O-8 | SBERT path not re-evaluated | `ENABLE_SBERT=false` in production; model not loaded here | Run the evaluation with the ML extras |
| O-9 | Government records: separate "historical/superseded" status values | Existing model: `verification_status` (official / secondary / unverified / outdated / conflicting / rejected) plus a date-derived window (open / closed / unknown). This covers verified / secondary / unverified / closed / expired. "Superseded" is not modelled | Add when superseded notifications are imported |
| O-10 | Neon production is **empty**: no tables and no migrations applied (checked read-only on 2026-12-21; an earlier version of this report wrongly said 0002) | Needs your approval and a backup branch | Approve, then `alembic upgrade head` on Neon production (applies 0001 to 0005) |
| O-11 | Real e-mail delivery, webhook setup | Needs a verified sending domain (option A/B/C) | Then set `RESEND_WEBHOOK_SECRET` and add the webhook in Resend |
| O-12 | Google and GitHub sign-in | **Closed 2026-12-21:** implemented after this audit; one real sign-in with each provider succeeded locally | Production credentials and HTTPS redirect addresses (SOCIAL_AUTH_IMPLEMENTATION_REPORT.md) |
