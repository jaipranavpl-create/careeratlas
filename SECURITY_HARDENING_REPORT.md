# Security Hardening Report: Phase 4

*2026-12-20. Earlier work is in SECURITY_AUDIT.md and BACKEND_AUDIT.md. This report covers the Phase 4 review against the OWASP Top 10 and ASVS-style checks. Passing tests don't make the application "fully secure"; the open risks are listed in §4.*

## 1. Changes made in Phase 4

| Area | Before | After | Test |
|---|---|---|---|
| Password storage | PBKDF2-SHA256, 150k iterations | 600k (OWASP 2023+). Self-describing format; legacy hashes verify and are re-hashed at the next sign-in; a tampered iteration count is refused | `test_phase4`: 5 checks |
| Password policy | Length 8–128 only | Plus: common-password list (case-insensitive, trailing symbols ignored), at least 5 distinct characters, must not contain the e-mail or start with the name, must differ from the current password | `test_phase4`: 9 checks, including API 400s |
| Reset flow | n/a | Policy is checked **before** the account lookup (same answer for unknown accounts) and before the code is consumed | `test_phase4` |
| Brute force | 10 attempts per (e-mail, IP) **including successes** | 10 **failures** per (e-mail, IP); 30 per e-mail on any IP; 300 per IP; `Retry-After` header; a correct password is also refused during lockout | `test_phase4` + existing audit tests |
| Upload DoS | Chunked uploads were not limited (measured: 200 MB accepted) | Streamed byte cap of 5 MB plus 64 KB; 413 | Real-server probe + `test_phase4` |
| Admin accountability | Text log line | `admin_audit_log` row per change, in the same transaction | `test_phase4` |
| Prompt injection | Exact-case fence; no leak check | Case- and space-insensitive fence; replies quoting the system prompt are withheld; instruction-like resume text flagged to the user | `test_phase4` |
| E-mail webhook | n/a | Svix HMAC-SHA256 signature, ±5-minute timestamp window, constant-time compare, multiple signatures supported, 256 KB body cap, per-IP rate limit, disabled unless configured | `test_phase4`: 9 checks (bad signature, tampered body, replay, ordering) |
| Error disclosure | Generic 500 | Same, plus a request id for support; verified that internal text and paths don't leak | `test_phase4` |
| Data minimisation | n/a | E-mail log stores a masked address and never the body or code; audit details store ids only; deleted users are unlinked from both logs | `test_phase4` |

## 2. OWASP Top 10 (2021) review

| Risk | Status | Evidence |
|---|---|---|
| A01 Broken access control | Sound | Guard listing of the 100 routes that existed in Phase 4 (106 now; the 6 Google/GitHub routes are covered by `test_oauth.py`); IDOR tests (cross-user, cross-recruiter, private profiles return 404); new admin endpoints return 403/401 for recruiter, candidate and anonymous users |
| A02 Cryptographic failures | Improved | PBKDF2 600k; HMAC-hashed OTPs; JWT HS256 with a ≥32-character secret enforced in production; HSTS in production |
| A03 Injection | Sound | SQLAlchemy bound parameters everywhere, including `ilike` searches. Frontend escapes all user text. AI output stripped of markup and links |
| A04 Insecure design | Improved | Deterministic eligibility; AI cannot change scores; `accepted` ≠ `delivered` |
| A05 Misconfiguration | Sound | Production start-up refuses unsafe settings; docs off in production; CSP, X-Frame-Options, nosniff, Referrer-Policy, Permissions-Policy |
| A06 Vulnerable components | Clean | `pip-audit -r requirements.txt`: no known vulnerabilities (2026-12-20) |
| A07 Identification and authentication failures | Improved | Policy, cost, failure-only throttling, revocable tokens, password change ends other sessions |
| A08 Software and data integrity | Sound | Signed webhook; KB dataset checksum; idempotent e-mail retries |
| A09 Logging and monitoring failures | Improved | Request ids, JSON logs, audit log, e-mail log, AI usage log, metrics, admin health |
| A10 SSRF | Not applicable | The server fetches only fixed provider URLs (Gemini, OpenAI, Resend, R2, Google, GitHub); no user-supplied URL is ever fetched |

Also checked:
- **CSRF:** not applicable to the API. API access uses a Bearer header, never a cookie, and CORS sends no credentials. Google/GitHub sign-in uses short-lived HttpOnly cookies, protected by state, PKCE and SameSite.
- **Static analysis:** `bandit -r app -ll` reports no medium or high issues.
- **Sensitive logging:** OTPs, passwords and keys are never logged. The access log omits query strings. Database URLs are masked.

## 3. Upload security (Part 9)

- **Already in place:**
  - Size cap, now also enforced on streamed bodies.
  - Type decided by **content signature** (`%PDF`, DOCX zip structure, text heuristics), not by name or browser MIME type.
  - DOCX zip-bomb checks: entry count, size and ratio.
  - PDF page cap and encrypted/corrupt handling.
  - 100k-character cap; parsing in the thread pool.
  - Random storage keys `resumes/<user_id>/<random>.<ext>` with no personal data.
  - Path-traversal-safe local storage.
  - Private R2 bucket with 5-minute presigned downloads.
  - Download authorization: the owner, or a recruiter whose own job the candidate applied to.
  - Deletion on request and on account deletion.
- **Not implemented:**
  - Malware scanning (O-5).
  - OCR (O-4).
  - Legacy `.doc` (rejected with a clear message).

## 4. Unresolved risks

1. **Bearer token in `localStorage` plus CSP `'unsafe-inline'`:** any XSS would expose the token. Mitigations: all output escaped, 24 h expiry, revocable. A real fix needs HttpOnly cookies + CSRF + removing inline handlers.
2. **In-process rate limits** reset on restart and are not shared between instances.
3. **Account enumeration at sign-up** (409 for an existing e-mail). Rate-limited, but not eliminated.
4. **No malware scanning** of stored resumes.
5. **No MFA** for administrators. Recommended before public launch: TOTP for the admin role.
6. **The demo mode** has published passwords. It is refused in production, but any public demo deployment must never hold real data.
7. **E-mail is not yet delivered for real**, so verification and reset don't work in production until a sending domain is set up.
