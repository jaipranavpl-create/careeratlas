# Google and GitHub sign-in: implementation report

Date: 2026-12-21. Status: implemented, and **working locally with both real providers**: one GitHub
and one Google sign-in succeeded on the local server. The automated tests use **mocked** providers.
It has not been set up or tested in production, and no production data was touched.

## 1. How it works

1. The browser calls `POST /api/auth/oauth/{provider}/start`. The server creates a random state,
   nonce (Google) and PKCE verifier, stores them in a signed HttpOnly cookie valid for 10 minutes,
   and returns the provider's URL.
2. The user approves at Google or GitHub, which redirects to `GET /api/auth/oauth/{provider}/callback`.
3. The server checks the state, exchanges the code using the client secret, and verifies the identity.
   It then finds, links or creates the CareerAtlas user.
4. The server sets a one-time HttpOnly ticket cookie (2 minutes) and redirects to the app.
5. The app calls `POST /api/auth/oauth/exchange` and receives the **same JWT** as password sign-in,
   then opens the dashboard for the user's role.

The JWT never appears in a URL.

## 2. API endpoints added

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | `/api/auth/oauth/{google\|github}/start` | public | `{role?}` → `{authorizationUrl}`. 409 on the wrong host, 503 when not configured |
| GET | `/api/auth/oauth/{google\|github}/callback` | provider redirect | Always redirects to `/?oauth=ok\|linked\|error&provider=…[&reason=code]` |
| POST | `/api/auth/oauth/exchange` | ticket cookie | → `{access_token, user}` (single use) |
| POST | `/api/auth/oauth/{provider}/link` | signed in within 15 min | Connect a provider to the current account |
| GET | `/api/auth/oauth/identities` | user | Connected accounts |
| DELETE | `/api/auth/oauth/{provider}` | user | Disconnect; refused if it is the only way to sign in |

`GET /api/health` also reports `socialLogin: {google, github}` (on/off only).

## 3. Database changes

Migration `0005_oauth_identities` adds one table and changes nothing else. SQLite creates it at
start-up; PostgreSQL needs `alembic upgrade head`, which the Render start command already runs.

`oauth_identities`: `user_id`, `provider`, `subject` (the provider's stable user id), `email`,
`avatar_url`, `created_at`, `last_login_at`. Unique on (provider, subject) and (user, provider).
Provider tokens are never stored. The picture is stored but not displayed, because the site's
Content-Security-Policy blocks images from other hosts.

Accounts created through a provider hold an unusable password marker, so password sign-in stays
impossible until the user sets a password.

## 4. Account rules

| Situation | Result |
|---|---|
| Provider account already connected | Signs in to that user, even if the provider e-mail changed |
| Verified e-mail matches an account whose e-mail is **verified** | Linked. Role, name and password are kept; the user is notified by e-mail |
| It matches an account whose e-mail is **not verified** | Not linked. The user must verify the e-mail or reset the password first. Otherwise someone could pre-register a victim's address and keep access |
| It matches an **admin** account | Not linked by e-mail alone. The admin signs in normally and connects it in Settings |
| No account | A new verified candidate, or recruiter if chosen on "Create account" and `ALLOW_RECRUITER_SIGNUP` is on. Never admin |
| Deactivated account, demo address, or unverified provider e-mail | Refused |

Accounts without a password can set one, change their e-mail or delete the account only within 15
minutes of signing in. Other accounts still need their password for this.

## 5. Security protections

- State, PKCE (S256) and nonce; each attempt is bound to the browser that started it.
- Google ID token: RS256 signature against Google's published keys, issuer, audience, authorised
  party, expiry and nonce. Unsigned tokens are rejected.
- GitHub: only the primary, verified address from `/user/emails` is used, never the public profile e-mail.
- Redirect URIs must have the exact expected path. In production they must be HTTPS, and the app
  refuses to start with an `http://` or half-configured provider.
- Cookies: HttpOnly, SameSite, limited to `/api/auth/oauth`, and Secure over HTTPS.
- Rate limits per IP: start 30, callback 30 and exchange 60 per 10 minutes. New accounts share the
  existing sign-up limit.
- Errors use fixed codes; provider error text is never shown.
- Codes, tokens, secrets and e-mails are not logged. uvicorn's access log is filtered because it
  would otherwise print the callback's `code`. A hosting provider's own request log is outside the
  app's control; codes are single-use and useless without the secret and the PKCE verifier.
- After a password reset on an unverified account, connected accounts with a different e-mail are removed.

## 6. Setup

The redirect URI must match **character for character** in the console and in the variable.

| | Local | Production |
|---|---|---|
| Google | `http://localhost:8000/api/auth/oauth/google/callback` | `https://YOUR-SITE/api/auth/oauth/google/callback` |
| GitHub | `http://localhost:8000/api/auth/oauth/github/callback` | `https://YOUR-SITE/api/auth/oauth/github/callback` |

### A. Google

1. Open <https://console.cloud.google.com/>, create or select a project, and configure the OAuth
   consent screen (app name, support e-mail). While it is in testing mode, add the people who may
   sign in as test users.
2. Create an OAuth client ID of type **Web application**.
3. Authorised JavaScript origins are not required for this server-side flow. If you want to fill
   them in: `http://localhost:8000` and `https://YOUR-SITE`.
4. Authorised redirect URIs: add the Google URL(s) from the table.
5. Copy the client ID and secret to `backend/.env` (git-ignored):

```
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GOOGLE_REDIRECT_URI=http://localhost:8000/api/auth/oauth/google/callback
```

### B. GitHub

1. GitHub → Settings → Developer settings → OAuth Apps → New OAuth App.
2. Homepage URL `http://localhost:8000`; authorization callback URL from the table. If the form
   offers wildcard matching for callback URLs, leave it off.
3. Generate a client secret and add to `backend/.env`:

```
GITHUB_CLIENT_ID=
GITHUB_CLIENT_SECRET=
GITHUB_REDIRECT_URI=http://localhost:8000/api/auth/oauth/github/callback
```

Use a separate OAuth App for production, so local and live secrets stay apart.

Restart the backend and open the site at `http://localhost:8000` (not `127.0.0.1`).

### C. Production (Render)

1. Render dashboard → the service → **Environment**. Add the six variables with the `https://` URLs.
   `render.yaml` lists them with `sync: false`, so no value is ever in the repository.
2. Add the same `https://` URLs in the Google and GitHub consoles.
3. Save and redeploy. If start-up is refused, the log names the variable to fix, never its value.

## 7. Limits to know about

- **Other devices on the Wi-Fi:** Google does not accept redirect URIs with a raw IP address such as
  `192.168.x.x`. With `localhost` configured, only the PC running the server can use these buttons;
  other devices get a message naming the right address. They need a real HTTPS domain.
- **E-mail:** the "verify first" path needs working e-mail delivery (`EMAIL_BACKEND`).
- **"E-mail OTP login":** the project uses e-mail codes for address verification and password reset.
  There was no sign-in-by-code feature before this work, and none was added.
- On a production server an unconfigured provider's button is hidden. In development it stays
  visible and explains that sign-in is not set up.

## 8. Files changed

| Area | Files |
|---|---|
| New backend | `backend/app/services/oauth.py`, `backend/app/routers/oauth.py`, `backend/migrations/versions/0005_oauth_identities.py` |
| Changed backend | `config.py`, `main.py`, `models.py`, `schemas.py`, `security.py`, `serializers.py`, `routers/auth.py`, `services/observability.py` |
| Frontend | `app.js`, `views.js` (Settings: Connected accounts, first password), `styles.css`, `index.html` (cache versions) |
| Configuration | `backend/.env.example`, `render.yaml`, `backend/requirements.txt` (`PyJWT[crypto]`, needed to check Google's signature) |
| Tests | `backend/tests/test_oauth.py`, `backend/run_tests.py`, `e2e/tests/social.spec.ts`, `e2e/server.py` |
| Documentation | this file, `API_DOCUMENTATION.md`, `DEPLOYMENT_GUIDE.md` |

## 9. Test results

| Suite | Result |
|---|---|
| Backend, all suites on SQLite (before the change: 7/7) | 8/8 passed |
| `test_oauth.py` | 113/113 checks |
| All browser tests, 8 browser/device profiles, 30 tests each | 232 passed, 7 skipped by design, **1 failed** (intermittent; see the note on the assistant page in PRODUCTION_READINESS_REPORT.md, section 4) |
| Real sign-in, local server | one with GitHub and one with Google succeeded; each created a verified candidate account |
| Start-up on a copy of the local database | table added, users unchanged |
| Google endpoints compared with Google's live discovery document | match |

Not tested: linking, unlinking and recruiter sign-up with real provider accounts; sign-in over a
production HTTPS address; and the migration on a live PostgreSQL server (only its generated SQL was
reviewed). During development, new browser tests failed because of test
timing and a Content-Security-Policy restriction on the test's own code; those tests were corrected.
No existing browser test was changed for this feature.
