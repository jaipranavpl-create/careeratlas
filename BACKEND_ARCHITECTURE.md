# Backend Architecture

*Current as of 2026-12-21 (Phase 4 plus Google/GitHub sign-in).*

## 1. Shape

A single FastAPI process serves the API (`/api/*`) and the static frontend (`/`, `/assets`). There's no framework on the frontend: vanilla JS talks to the API with a Bearer token.

```
Browser (index.html, app.js, views.js, assets/)
   │  HTTPS, Authorization: Bearer <JWT>
   ▼
FastAPI app (app/main.py)
   ├─ middleware: request id → Content-Length check → security headers / CSP → metrics + access log
   │              streamed body cap (FastAPI max_body_size)
   ├─ routers/   auth · oauth · resumes · jobs · ats · applications · recruiter · admin · career · ai
   │             notifications · kb (+ admin) · ops (admin operations) · webhooks
   ├─ services/  nlp_parser + resume_entities + resume_quality   (resume intelligence)
   │             matcher + semantic                               (hybrid matching)
   │             kb_eligibility + kb_import + kb_data             (education & government rules)
   │             ai/{service, providers, guard, schemas}          (consent → quota → cache → providers)
   │             oauth · mailer · notify · storage · ratelimit · audit · observability
   ├─ models.py  SQLAlchemy 2 ORM          security.py  hashing, policy, JWT, role guards
   ▼
SQLAlchemy ── SQLite (development: create_all + additive column upgrades)
          └─ PostgreSQL / Neon (production: Alembic migrations only; app refuses to start un-migrated)
Object storage: local folder (dev) or Cloudflare R2 (private bucket, presigned downloads)
E-mail: console (dev) · Resend HTTPS API · SMTP;  delivery webhook → email_events
AI: Gemini primary, OpenAI fallback, mock for tests;  every call → ai_usage (no content stored)
```

## 2. Request lifecycle

1. **Request id:** reused from `X-Request-ID` if it is a safe token, otherwise generated. Stored in a context variable, so every log line carries it. Returned in the response header and in any 500 body.
2. **Size limits:** a declared `Content-Length` over the cap gets 413 at once. Bodies without a length (chunked) are counted as they stream in and cut off at the same cap.
3. **Authentication:** `get_optional_user` / `get_current_user` decode the JWT (algorithm pinned), load the user, and reject:
   - revoked tokens (`token_version`);
   - tokens issued before the account was created;
   - deactivated users;
   - demo accounts when demo mode is off.
4. **Authorization:** `require_role(...)` on admin and recruiter routes. Object ownership is checked inside handlers (jobs belong to the recruiter; applications, profile and files to the user).
5. **Validation:** Pydantic schemas with length and range limits. The password policy runs in `security.password_problem`.
6. **Response:** security headers. `Cache-Control: no-store` on the API. CSP on pages. Metrics are recorded by **route template**.
7. **Errors:** unhandled exceptions become a generic 500 with a request id. The traceback goes only to the server log.

## 3. Key design decisions

| Decision | Why |
|---|---|
| Deterministic rules decide eligibility, scores and match buckets; AI only explains | Eligibility has legal and financial consequences and must be reproducible and evidence-based. The AI is given the computed results as read-only context |
| AI is consent-gated, PII-redacted, fenced, schema-validated, number-guarded, quota-limited and cached per user | Untrusted resume text is never instructions; the model can't invent figures; cost stays bounded |
| `accepted` ≠ `delivered` for e-mail | Only a signed provider webhook can confirm delivery |
| Audit rows are written in the same transaction as the admin change | Either both are stored or neither is |
| In-process rate limits, metrics and AI cache | Render free runs one instance. Every one of them has a single, small module to swap for a shared store later |
| SQLite in development, PostgreSQL in production | Zero-setup local work. Additive SQLite column upgrades keep the developer's data. Production schema changes only through reviewed Alembic migrations |
| No job queue yet | E-mail runs after the response (background task). AI and parsing run in the thread pool under a time budget. `services/` functions are plain functions, so a worker can call them unchanged later |

## 4. Data model (main tables)

- **Accounts:** `users` (hash, role, token_version, verification), `user_preferences` (consent flags with timestamps), `auth_codes` (HMAC of OTPs and one-time sign-in tickets), `oauth_identities` (linked Google/GitHub accounts; no provider tokens).
- **Candidates:** `candidate_profiles` (parsed profile, `details_json` including the quality report, stored-file metadata), `applications` (unique per user and job), `notifications`, `chat_messages`.
- **Jobs:** `private_jobs` (required and **preferred** skills), `govt_jobs` (legacy catalogue), `recruiter_candidate_statuses`.
- **Knowledge base:** `kb_*` (17 tables, see EDUCATION_DATABASE_REPORT.md), with sources and verification status on every factual row, plus `kb_audit_log`.
- **Operations:**
  - `ai_usage`: one row per AI call, tokens, cost, status, no content.
  - `email_events`: masked recipient, status, attempts, provider id.
  - `admin_audit_log`: actor, action, target, ids only.

Migrations: `0001` baseline · `0002` auth/privacy/notifications · `0003` knowledge base · `0004` audit log, e-mail log, preferred skills · `0005` Google/GitHub identities.

## 5. Configuration

Everything comes from environment variables (`app/config.py`), and `backend/.env` is read only in development. In production the app **refuses to start** with:
- a development JWT secret;
- `CORS=*`;
- demo login enabled;
- local storage;
- console e-mail;
- sample candidates shown;
- incomplete R2 or e-mail settings.

New in Phase 4:
- `LOG_FORMAT` (`text`|`json`);
- `AI_CACHE_TTL_SECONDS` (default 3600, `0` = off);
- `RESEND_WEBHOOK_SECRET` (enables `/api/webhooks/resend`).
