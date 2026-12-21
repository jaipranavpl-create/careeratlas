# API Reliability Report: Phase 4

*2026-12-20.*

## 1. Inventory

There are **106 `/api` endpoints** (recounted from the running app on 2026-12-21: 100 after Phase 4, plus 6 for Google/GitHub sign-in) across 14 router modules plus the health check. 34 need no sign-in by design:
- sign-in and password reset, including the Google/GitHub start, callback and exchange steps;
- health;
- public reference data (catalogue, degrees, knowledge base, job lists);
- anonymous resume and ATS checks (IP rate-limited, nothing stored);
- the signature-checked e-mail webhook.

All the others require a valid, unrevoked token. Admin routes require the `admin` role; recruiter routes require `recruiter`/`admin` **and** ownership of the job.

**New in Phase 4:**

| Route | Access | Purpose |
|---|---|---|
| `GET /api/admin/system-health` | admin | DB (latency, migration revision, pool), AI (providers, 24 h outcome by status; no live call), e-mail (backend, webhook, 7-day status counts), storage, background-job model, process, per-route latency |
| `GET /api/admin/audit-log` | admin | Paginated admin actions (`action` filter) |
| `GET /api/admin/email-events` | admin | Paginated delivery log (`status` filter); masked recipients |
| `POST /api/webhooks/resend` | Svix signature | Delivery status updates; 404 unless `RESEND_WEBHOOK_SECRET` is set |

**Changed contracts (all additive; existing clients unaffected):**
- `profile.details.quality` (new object);
- job `preferredSkills` (new field; optional on create and update);
- match `components.preferred` (only when the job lists preferred skills);
- AI feature responses gain `cached: true|false`;
- 500 responses gain `requestId`;
- the `X-Request-ID` header on all responses.

## 2. Error handling and status codes

| Situation | Response |
|---|---|
| Validation failure | 422 with field locations (Pydantic) |
| Bad business input (weak password, wrong code, same password) | 400 with a human-readable `detail` |
| Not signed in / revoked token | 401 |
| Wrong role, deactivated, unverified (when required) | 403 |
| Not found or not yours (same answer, so nothing is revealed about existence) | 404 |
| Duplicate (application, e-mail) | 409 |
| Body too large (declared or streamed) | 413 |
| Unsupported file type (by content) | 415 |
| Rate limited | 429 with `Retry-After` |
| AI provider failure after retries and fallback | 502, with a rule-based alternative in the UI |
| AI not configured / capacity | 503 |
| Anything unexpected | 500 `{"detail": "Internal server error…", "requestId": …}`; never a stack trace, SQL or path (tested) |

## 3. Limits and timeouts

- **Request body:** 5 MB + 64 KB, enforced on streamed bodies (measured).
- **Pagination caps:** users ≤ 1000, candidates ≤ 500, applications ≤ 500, audit and e-mail logs ≤ 500.
- **AI:**
  - per-call timeout 30 s;
  - total budget 45 s across retries and fallback;
  - 4 requests per minute and 25 per day per user;
  - a global daily cap.
- **E-mail:** 5 s connect / 10 s read per attempt, at most 3 attempts, run after the response.
- **Database:** 15 s connect timeout. A statement timeout is still open (O-6).
- **Not set:** a server-wide request timeout. Uvicorn has none built in. Render terminates requests at its proxy timeout, and AI, the slowest path, has its own budget.

## 4. API versioning

**Not added.** The only API client is the bundled frontend, deployed together with the backend. Every Phase 4 change is additive, so a `/v1` prefix would add routing complexity with no consumer to protect. Revisit if a third-party or mobile client is added.
