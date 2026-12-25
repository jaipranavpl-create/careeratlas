# CareerAtlas — API Documentation

Base path `/api`. JSON in and out (except resume upload: `multipart/form-data`). Interactive
docs (`/docs`, `/redoc`, `/openapi.json`) are available in development and **disabled in
production** unless `ENABLE_API_DOCS=true`. The app registers **106 `/api` endpoints**
(method + path, counted from the running app's route table on 2026-12-21). 105 appear in
`/openapi.json`; the e-mail webhook is deliberately left out of it.

## Conventions

**Authentication.** `Authorization: Bearer <access_token>` from register/login. Tokens are
HS256 JWTs (`sub`, `ver`, `typ`, `iat`, `exp`), valid 24 h (`JWT_EXPIRE_HOURS`). They are
revoked by logout, password change/reset, role change and deactivation (the `ver` claim must
match the user's current `token_version`), and a token issued before its account was created is
rejected (protects against a deleted account's token matching a new account that reuses the id). The role is always read from the database.

**Access levels used below:** `public` · `optional` (works anonymously; uses your profile if
signed in) · `user` (any signed-in account; data is always scoped to the caller) ·
`candidate+verified` · `recruiter/admin` · `role+verified` · `admin`. "verified" applies only
when `REQUIRE_EMAIL_VERIFICATION=true`.

**Errors.** `{"detail": "<message>"}`, plus `"code"` on AI errors. Status codes:
400 bad input / wrong code · 401 not signed in / token invalid, expired or revoked ·
403 not allowed · 404 not found **or not visible to you** (private candidates and other users'
objects give the same 404, so ids cannot be probed) · 409 duplicate · 413 file too large ·
415 unsupported file · 422 validation failed (field-level messages) · 429 rate limited
(`Retry-After` header) · 500 `"Internal server error. Please try again."` (never internals) ·
502/503 storage or AI provider unavailable.

**Pagination.** Where offered: `limit` and `offset` query parameters; responses include
`total`. Lists that the frontend loads whole keep returning everything when `limit` is omitted.

**Headers on every `/api` response:** `Cache-Control: no-store`, `X-Content-Type-Options:
nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`; HSTS in production.

**Rate limits** (per process; HTTP 429): register 10/h per IP · login 10/15 min per
e-mail+IP and 30/15 min per e-mail · forgot-password 5/h per e-mail and 20/h per IP ·
reset-password 30/h per IP · verification e-mail 5/h per user · change-password 10/15 min per
user · resume upload/analyze 30/h per IP and per user · AI: `AI_USER_PER_MINUTE`,
`AI_USER_DAILY_LIMIT`, `AI_GLOBAL_DAILY_LIMIT`.

## Authentication & account

| Method | Path | Access | Body → Response |
|---|---|---|---|
| POST | `/auth/register` | public | `{name, email, password(8–128), role: candidate\|recruiter}` → 201 `{access_token, user}`. Recruiter only if `ALLOW_RECRUITER_SIGNUP`. E-mails a verification code (in development, fetch it with `/auth/verify-email/request`). Account starts `email_verified: false` |
| POST | `/auth/login` | public | `{email, password}` → `{access_token, token_type, user}`. 401 on bad credentials (same message for unknown e-mail) |
| POST | `/auth/demo-login` | public | `{role}` → token. 404 unless `ENABLE_DEMO_LOGIN` |
| POST | `/auth/oauth/{google\|github}/start` | public | `{role?}` → `{authorizationUrl}` + HttpOnly cookie. 503 not configured, 409 wrong host. Full flow: `SOCIAL_AUTH_IMPLEMENTATION_REPORT.md` |
| GET | `/auth/oauth/{provider}/callback` | provider | Redirects to `/?oauth=ok\|linked\|error&provider=…` |
| POST | `/auth/oauth/exchange` | ticket cookie | → the same `{access_token, token_type, user}` as `/auth/login`; single use |
| POST | `/auth/oauth/{provider}/link` | user (signed in ≤ 15 min ago) | → `{authorizationUrl}`; connects the provider to this account |
| GET | `/auth/oauth/identities` | user | → `{hasPassword, identities: [{provider, email, linkedAt}]}` |
| DELETE | `/auth/oauth/{provider}` | user | → `{disconnected: true}`; 400 if it is the only way to sign in |
| POST | `/auth/logout` | user | → `{loggedOut: true}`. Ends **all** sessions of the account |
| POST | `/auth/forgot-password` | public | `{email}` → always `{sent: true, message}`; e-mails a 6-digit code (15 min, 5 attempts). Development without a real provider also returns `verificationCode` |
| POST | `/auth/reset-password` | public | `{email, reset_code, new_password}` → `{reset: true}`. Single use; ends all sessions; marks the e-mail verified |
| POST | `/auth/verify-email/request` | user | → `{sent, verified, emailConfigured}` (+ `verificationCode` in development) |
| POST | `/auth/verify-email/confirm` | user | `{code}` → `{verified: true, user}`. 400 messages say which case applies (only to the signed-in owner of the code): wrong code with *N attempts left*, *expired*, or *can no longer be used* (cancelled after 5 wrong tries or replaced by a newer code). 422 if the code is not 4–64 characters. Password reset deliberately keeps one generic message |
| GET | `/auth/me` | user | → `{id, name, email, role, is_active, email_verified, has_password}`. `has_password: false` = created through Google/GitHub: `current_password` may then be omitted below, but only within 15 minutes of signing in (otherwise 403) |
| PUT | `/auth/account` | user | `{name?, email?, current_password?}` → `{user}`. **Changing `email` requires `current_password`**; the old address is notified and verification restarts |
| POST | `/auth/change-password` | user | `{current_password, new_password}` → `{updated, access_token}`. Other sessions end; use the returned token |
| DELETE | `/auth/account` | user | `{current_password, confirm: "DELETE"}` → `{deleted: true}`. Removes profile, stored file, applications, chats, notifications; recruiters' own postings too. Errors: 400 wrong password / demo account / last active admin; 422 if `confirm` is not exactly `DELETE`; 502 if the stored resume file cannot be deleted (**nothing** is deleted then; the message contains no storage details). Existing tokens stop working immediately |
| GET | `/settings` | user | → `{settings}` |
| PUT | `/settings` | user | Any of `theme, email_notifications, job_alerts, application_updates, profile_visible, allow_recruiter_contact, ai_consent`. `profile_visible=true` records discovery consent (`discoverable_at`); `false` withdraws it immediately. `ai_consent` likewise records `ai_consent_at` |

## Resume & profile

| Method | Path | Access | Notes |
|---|---|---|---|
| POST | `/resumes/upload` | optional | form field `file`: PDF, DOCX or TXT, ≤ `MAX_UPLOAD_MB` (5). Type from file content. PDF ≤ 30 pages, not encrypted, must contain text; DOCX checked for zip bombs. → `{text, profile, duplicate, keptEdits}`; `keptEdits` names the entries corrected by hand (`PUT /profile`) that the new resume did not replace; `duplicate: true` when the same file is uploaded again (existing profile and edits kept) |
| POST | `/resumes/analyze` | optional | `{text (20–100 000 chars)}` → `{text, profile, keptEdits}` |
| POST | `/resumes/sample/{sample_key}` | optional | Built-in sample resume. 409 if the account already holds a real resume; `?replace=true` confirms replacing it |
| GET | `/resumes/file` | user | Own original file: R2 → `{url, expiresInSeconds: 300}`; local → file download |
| DELETE | `/resumes/file` | user | Delete own stored file |
| GET | `/profile` | user | Own parsed profile |
| PUT | `/profile` | user | `{name?, email?, phone?, skills? (≤150), degrees? (≤20), pursuing? (those of `degrees` still being studied; they do not count as finished), years? (0–60), age? (14–80), category? (General\|OBC\|SC\|ST\|EWS), pwd?, resume_text?}` |

## Jobs, matching & directory

| Method | Path | Access | Notes |
|---|---|---|---|
| GET | `/catalog`, `/companies`, `/degrees`, `/degrees/{id}/jobs` | public | Reference data |
| GET | `/directory?category&degree_id&sector&q` | optional | Career directory with eligibility status when signed in |
| GET | `/jobs/private?q&company&dept&level&limit&offset` | optional | Signed in with a profile: evaluations sorted by score (`matched: true`) |
| GET | `/jobs/govt` | optional | With `evaluations` when signed in |
| GET | `/matches` | user | `{profile, engine, fit, stretch, govOk, govNo}`. Government rows carry `status` (DIRECT, CONDITIONAL, VERIFY, NOT ELIGIBLE; the same as in `/directory`) and `conditions` |

Every private-job evaluation contains `score` (1–98), `components` (value, weight, points for
skills/semantic/degree/experience + seniority penalty), `explanation`, `missingSkills`, and
**`eligibility`** `{eligible, mandatory[], advisory[], note}`, which is rule-based and independent of
the score. Government evaluations contain `eligible`, `qOk`, `ageOk`, `relax`, `maxAge`,
`reasons` and the same `eligibility` block.

## ATS

| Method | Path | Access | Notes |
|---|---|---|---|
| POST | `/ats/check` | optional | `{text?, role?}` (uses your stored resume if `text` omitted). Score = 60 points for the document + 40 for the role's keywords; without a known role the document alone is scaled to 100. Each check has `w` (weight) and `pts` (0–1). Limit: 30 per 10 min per address, 120 per signed-in user (429), shared with the two below |
| POST | `/ats/improve` | optional | Suggested rewrites |
| POST | `/ats/apply-fixes` | user | Applies fixes to your stored resume and re-parses it; entries corrected by hand stay |

## Applications (candidate)

| Method | Path | Access | Notes |
|---|---|---|---|
| GET | `/applications?limit&offset` | user | Own applications; each has `recruiterManaged` |
| POST | `/applications` | candidate+verified | `{kind: private\|govt, jobId}` → 201. **Score is computed by the server** (any `score` sent is ignored) and equals the score shown on Matches. 409 if already applied (also under concurrent requests). Notifies the posting's recruiter |
| PATCH | `/applications/{id}/advance` | user (owner) | Next stage. **403 for recruiter-managed applications** |
| PATCH | `/applications/{id}` | user (owner) | `{status}`. 403 for recruiter-managed applications |
| DELETE | `/applications/{id}` | user (owner) | Withdraw |

## Recruiter

A recruiter can open only **their own** postings (admins: any). In demo deployments
(`SHOW_SAMPLE_CANDIDATES`) the catalogue's representative roles are also open, without applicant access.

| Method | Path | Access | Notes |
|---|---|---|---|
| GET | `/recruiter/jobs` | recruiter/admin | Own postings (+ catalogue roles in demo mode / for admins) |
| POST | `/jobs/private` | role+verified | Create posting. Bounds: title 2–200, ≤ 40 skills, description ≤ 10 000, salary `[min ≤ max]` |
| PUT / DELETE | `/jobs/private/{id}` | recruiter/admin (owner) | 403 for another recruiter's posting |
| GET | `/recruiter/jobs/{id}/candidates?limit&offset` | recruiter/admin (owner) | Ranked candidates the recruiter may see: **applicants** to this job, **discoverable** (opted-in) candidates, **sample** profiles in demo mode. Each profile has `relation` and `contactVisible`; never `age`, `category`, `pwd` or `userId`. Discoverable candidates: no resume text, and contact details only if they allow contact |
| POST | `/recruiter/jobs/{id}/compare` | recruiter/admin (owner) | `{profileIds: [2–4]}` among visible candidates |
| POST | `/recruiter/jobs/{id}/auto-shortlist` | recruiter/admin (owner) | Shortlists up to 3 visible candidates scoring ≥ 60 who hold any mandatory degree |
| PATCH | `/recruiter/jobs/{id}/candidates/{profile_id}/status` | recruiter/admin (owner) | `{status: New\|Shortlisted\|Interview\|Offer\|Rejected}`. 404 if the candidate is not visible. Mirrors into the candidate's tracker **only if they applied**, and notifies them |
| GET | `/recruiter/jobs/{id}/candidates/{profile_id}/resume` | recruiter/admin (owner) | Original file of an **applicant** only (404 otherwise). Access is logged (ids only) |

## Notifications

| Method | Path | Access | Notes |
|---|---|---|---|
| GET | `/notifications?unread_only&limit&offset` | user | `{notifications, total, unread}` |
| POST | `/notifications/{id}/read` | user (owner) | 404 for someone else's notification |
| POST | `/notifications/read-all` | user | |

Each notification: `{id, kind, title, body, link, read, createdAt}`. `createdAt` is ISO 8601
with an explicit UTC offset (`…+00:00`). `link` is an in-app route such as `#/tracker` or
`#/recruiter`; the web app follows only links of that form.

Kinds: `application_submitted`, `application_status`, `recruiter_new_applicant`. E-mail copies
follow the user's `email_notifications` / `application_updates` settings.

## Roadmap, assistant & AI

| Method | Path | Access | Notes |
|---|---|---|---|
| GET | `/roadmap/private?role`, `/roadmap/govt?govt_id` | user | Rule-based roadmaps |
| GET / POST / DELETE | `/assistant/history`, `/assistant/chat` | user | Chat; uses the AI provider only with consent, otherwise rule-based |
| GET | `/ai/status` | user | Providers, limits, consent, usage today |
| POST | `/ai/resume-review`, `/ai/match-explanation`, `/ai/skill-gap-roadmap`, `/ai/interview-prep` | user + **AI consent** | `{role?}` or `{job_id?}`. Errors carry `code`: `not_configured` (503), `consent_required` (403), `rate_limited` / `quota_exceeded` (429), `failed` (502) |
| GET | `/admin/ai-usage?days` | admin | Calls, tokens, cost per feature/provider/status |

## Admin

All `admin` only: `GET /admin/stats` · `GET /admin/users?q&role&limit&offset` ·
`PATCH /admin/users/{id}` `{role?, is_active?}` (cannot demote or deactivate yourself; changes
end the user's sessions; demo roles fixed) · `GET /admin/jobs/private` · `POST/PUT/DELETE
/admin/govt[/{id}]`, `POST /admin/govt/reset` · `GET/POST/DELETE /admin/degrees[/{id}]` ·
`GET/POST/DELETE /admin/skills[/{id}]` · `GET /admin/rules`, `PUT /admin/rules/{key}`
(`category_relaxation` is validated (0–15 years each for OBC/SC/ST/PwBD) and applied immediately;
`matching_weights` and `seniority_thresholds` are read-only → 400) · `GET/POST/DELETE
/admin/sources[/{id}]`.

Operations: `GET /admin/system-health` · `GET /admin/audit-log?action&limit&offset` ·
`GET /admin/email-events?status&limit&offset` (recipients are masked). Knowledge-base review:
`/admin/kb/*`, described in the next section.

## Webhooks

`POST /webhooks/resend`: e-mail delivery updates from Resend. No token; the Svix signature is
checked instead (401 if invalid). 404 unless `RESEND_WEBHOOK_SECRET` is set.

## Education-to-career knowledge base (2026-12-20)

Read-only and public (no token needed). Prefix `/api/kb`. Every record carries
`verificationStatus` (official · multi_source · secondary · unverified · outdated · conflicting ·
rejected) and a human label. Lists are paginated with `page` (≥1) and `limit` (≤200).

| Endpoint | Purpose |
|---|---|
| `GET /kb/stats` | Counts, status breakdown, dataset checksum and import time, label maps |
| `GET /kb/qualifications?level&category&parent_id&q&verification_status&page&limit` | Search qualifications; `q` also matches aliases (e.g. SSLC). Returns `levels` counts |
| `GET /kb/qualifications/{id}` | Detail: parent and children (branches/trades), specialisations, `nextSteps` / `previousSteps` (a branch inherits its parent's progression), mapped occupations with relation, `government` grouped into eligible / conditional / insufficient (checked without age or certificates), international pointers, evidence. 404 if unknown |
| `GET /kb/occupations?q&industry&qualification_id&skill&page&limit` | Occupation search; `skill` accepts aliases |
| `GET /kb/occupations/{id}?qualification_ids=a,b&skills=x,y` | Detail; with inputs adds `fit`: qualificationMatch, skillsMatched / skillsMissing, skillCoverage %, experience note. Salary is "Not verified" |
| `GET /kb/recruitments?level&state&organisation&q&verification_status&window=open\|closed\|unknown&page&limit` | Government / bank / PSU references; `applicationWindow` computed from `lastDate` against today |
| `GET /kb/recruitments/{id}` | Detail with named qualifications, min/max education level, structured requirements and quoted evidence |
| `POST /kb/eligibility` | Body `{qualification_ids[1..10], age?, state?, experience_years?, held[], level?, only_state?, include_unverified?}`. Returns per record `result` (eligible · eligible_with_certification · eligible_with_experience · eligible_with_subject · not_eligible · insufficient_information), `met`, `unmet`, `missing`, `conditions`, `notes`, `evidence`, `verificationStatus`, `applicationWindow`; plus `summary` and `disclaimer`. Unverified, outdated or rejected records are excluded unless `include_unverified`, and then never yield a verdict (`provisionalResult` only). 422 on invalid input |
| `GET /kb/skills?q&category` · `GET /kb/skills/resolve?name=` | Skill taxonomy; resolve an alias to its canonical id |
| `GET /kb/international?country=GB` | Country pointers (links with their link-check result) and regulator pathways, with a no-automatic-recognition disclaimer |
| `GET /kb/sources?source_type` | Source register with the number of records citing each source |

**Admin** (`admin` role; 401 without a token, 403 for other roles), prefix `/api/admin/kb`:

| Endpoint | Purpose |
|---|---|
| `GET /overview` | Stats, last 5 dataset versions with rejected records, last 30 audit entries |
| `GET /records?entity=recruitment\|qualification\|occupation\|specialisation&verification_status&q&page&limit` | Review list |
| `PATCH /records/{entity}/{id}` | Body `{status \| null, note (3–500 chars, required)}`. Sets or clears an admin override and writes an audit row. `official` needs a linked official source and `multi_source` needs ≥2 sources (otherwise 422); unknown record → 404 |
| `POST /reimport` | Force a re-import of `backend/data/kb`; admin overrides are kept; audit row written |

In the web app: **Explore → Education atlas** (`#/atlas`) and **Admin → Government → Knowledge base** (`#/admin/kb`).

## Health

`GET /api/health` (public): status, database reachability and dialect, storage backend, demo /
recruiter-signup / e-mail flags, upload limit, NLP and semantic engine, AI provider configured.
No secrets or connection strings.

## Where these appear in the web app (2026-12-20)

| Feature | Screen | Endpoints used |
|---|---|---|
| Notification centre | Bell in the top bar (unread badge, refreshed every 60 s and on window focus) → `#/notifications`: All / Unread tabs, Mark as read, Mark all as read, Open, Show more | `GET /notifications`, `POST /notifications/{id}/read`, `POST /notifications/read-all` |
| E-mail verification | Account settings → *E-mail verification*: status badge, Send verification code, 6-digit code entry, success / wrong / expired messages | `POST /auth/verify-email/request`, `POST /auth/verify-email/confirm` |
| Account deletion | Account settings → *Delete account* → dialog listing what is deleted for your role; needs current password and the word DELETE | `DELETE /auth/account` |
