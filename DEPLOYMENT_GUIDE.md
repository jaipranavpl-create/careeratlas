# CareerAtlas — Deployment Guide

Target stack: **Render** (web service, free plan) · **Neon** (PostgreSQL) · **Cloudflare R2**
(resume files, optional) · optional Gemini / OpenAI keys.
One Render service serves both the API (`/api/*`) and the static frontend (`/`).

> Nothing in this guide has been run against your real Neon, R2 or Render accounts: those steps
> need your credentials. Every step was rehearsed locally (clean install, PostgreSQL 17,
> mocked R2, production-mode start); see FINAL_LAUNCH_REPORT.md for exactly what was verified.

## 0. Before you start

* Read **SECURITY_AUDIT.md → Open findings**. H3 (who can see candidate profiles) and M5
  (password-reset e-mail) should be resolved, or knowingly accepted, before a public launch.
* Accounts: GitHub (repo), Render, Neon, Cloudflare (for R2).
* Never paste credentials into the repository, chat or tickets. They belong only in the Render
  dashboard and in your local, git-ignored `backend/.env`.

## 1. Neon (PostgreSQL)

1. Create a project. **Region: AWS Asia Pacific (Singapore)** to sit next to Render's
   `singapore` region in `render.yaml`. Postgres 17 (what the tests ran on).
2. Dashboard → **Connect**. Copy two strings for the same database and role:
   * **Pooled** (host contains `-pooler`) → `DATABASE_URL` (used by the app)
   * **Direct** (no `-pooler`) → `MIGRATION_DATABASE_URL` (used only by Alembic; Neon recommends a
     direct connection for schema changes)
   Keep `?sslmode=require`. Both `postgres://` and `postgresql://` forms are accepted.
3. Recommended: create a **branch** (e.g. `staging`) and do steps 2–3 there first. Neon
   branches are instant copies, a cheap rehearsal and an easy rollback point.

## 2. Create the schema

The Render start command runs `alembic upgrade head` on every start (Render's free plan has no
pre-deploy command), so you can skip this step. To do it yourself first, from `backend/`:

```bash
# Windows PowerShell: $env:MIGRATION_DATABASE_URL="<direct url>"
export MIGRATION_DATABASE_URL="<neon DIRECT url>"
python -m alembic upgrade head      # creates all tables; safe to re-run
python -m alembic current           # -> 0005 (head)
```

The app refuses to start on PostgreSQL if the schema is missing (it never creates tables itself).
Seed data (degrees, skills, 316 private jobs, 48 government notifications, eligibility rules)
is inserted on first start; demo accounts are **not** created in production.

## 3. (Optional) Copy your existing local data to Neon

Only if you want the users and profiles from `backend/talentlens.db`. The script
**never modifies the SQLite file**: it backs it up, verifies the backup, reads only from the
backup, refuses a non-empty target and inserts everything in one transaction.

```bash
cd backend
export TARGET_DATABASE_URL="<neon DIRECT url of an EMPTY, migrated database>"
python scripts/migrate_sqlite_to_postgres.py --dry-run     # backup + checks, writes nothing
python scripts/migrate_sqlite_to_postgres.py               # copy + row-count/PK verification
```

A JSON report (masked URL, row counts, backup checksum) is written to `backend/backups/`.
Rehearsed on PostgreSQL 17 with a copy of your DB: 610 rows in 9 tables copied and verified,
sequences continued correctly (next user id 4), a re-run refused to overwrite.
Do this **before** the first Render start if you want the copy: the first start seeds catalog
tables, and the script then refuses because the target is not empty. Alternatively, copy into a
fresh Neon branch.

## 4. Cloudflare R2 (optional: keep original resume files)

Without R2, use `STORAGE_BACKEND=none`: the parsed profile is saved, the original file is not.

1. Cloudflare dashboard → **Storage & databases → R2 → Overview** → **Create bucket**, e.g.
   `careeratlas-resumes`. Leave **public access disabled** (the app only uses short-lived
   presigned links). Location: Asia-Pacific hint, or the EU jurisdiction if required (then set
   `R2_ENDPOINT=https://<ACCOUNT_ID>.eu.r2.cloudflarestorage.com`).
2. R2 → **Manage API tokens** → **Create Account API token** → permission **Object Read &
   Write** → **Apply to specific buckets only** → select only this bucket → Create.
3. Copy **Access Key ID** and **Secret Access Key** (the secret is shown once) and your
   **Account ID** (the S3 endpoint is `https://<ACCOUNT_ID>.r2.cloudflarestorage.com`).
4. In Render set `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET`, then
   `STORAGE_BACKEND=r2`. With `r2` selected but any value missing, the app refuses to start and
   says which setting is missing.
5. No bucket CORS rule is needed: downloads are presigned links opened by the browser, and
   uploads go through the API.

What the code does with R2 (tested offline with moto and botocore's Stubber; no real bucket was
used): keys `resumes/<user_id>/<random>.<ext>` (no names or e-mails), correct `Content-Type`,
old file deleted on re-upload, file deleted on request, 5-minute SigV4 presigned downloads with
region `auto`, and errors that never include credentials.

## 5. Render

1. Push the repository to GitHub (your decision; nothing has been pushed).
2. Render → **New → Blueprint** → select the repo. Render reads `render.yaml` and creates the
   `careeratlas` web service (free plan, Singapore, Python 3.13.9, health check `/api/health`).
3. Fill in the values marked *sync: false* when prompted:

| Variable | Value |
|---|---|
| `DATABASE_URL` | Neon **pooled** URL |
| `MIGRATION_DATABASE_URL` | Neon **direct** URL |
| `CORS_ORIGINS` | your site origin, e.g. `https://careeratlas.onrender.com` (exact, no trailing slash; comma-separate several) |
| `R2_*` | from step 4, or leave empty with `STORAGE_BACKEND=none` |
| `GEMINI_API_KEY` / `OPENAI_API_KEY` | optional; without them the AI features stay off and the rest works |

   `JWT_SECRET` is generated by Render. Don't change it later unless you want to sign every
   user out.
4. If the service URL differs from what you put in `CORS_ORIGINS`, fix it and redeploy.
5. Fixed production settings in `render.yaml`: `APP_ENV=production`, `ENABLE_DEMO_LOGIN=false`
   (production refuses to start otherwise), `ALLOW_RECRUITER_SIGNUP=false`,
   `ENABLE_API_DOCS=false`, `ENABLE_SPACY=false`, `ENABLE_SBERT=false`, small DB pool (3 + 2).

### Google / GitHub sign-in (optional)

Set `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` and the three `GITHUB_*`
equivalents in **Environment**. Redirect URIs must be `https://<site>/api/auth/oauth/google/callback`
and `https://<site>/api/auth/oauth/github/callback`, registered identically with the provider.
Step-by-step setup: `SOCIAL_AUTH_IMPLEMENTATION_REPORT.md`. Leave all three empty to keep a provider off.

### Start-up safety checks (`APP_ENV=production`)

The service refuses to start, naming the setting but never its value, if: `DATABASE_URL` is
missing or SQLite · `JWT_SECRET` is missing, shorter than 32 characters or the development value ·
`CORS_ORIGINS` is `*` · `STORAGE_BACKEND=local` · `STORAGE_BACKEND=r2` without all R2 values ·
`ENABLE_DEMO_LOGIN=true`. Check the Render logs for `Refusing to start in production: …`.

## 6. Create the first administrator

The free plan has no Render Shell, so run this from your machine against Neon:

```bash
cd backend
export DATABASE_URL="<neon DIRECT url>"
python scripts/create_admin.py --email you@yourdomain.com --name "Your Name"
# prompts twice for a password (min 12 characters, never echoed or logged)
```

Recruiters: they register as candidates and an admin changes their role in **Admin → Users**
(self-service recruiter sign-up is off in production; see SECURITY_AUDIT.md H2/H3).

## 7. Verify the deployment

```bash
curl https://<your-service>.onrender.com/api/health
```

Expect `"status":"ok"`, `"environment":"production"`, `"database":{"ok":true,"dialect":"postgresql"}`,
`"demoLogin":false`, `"recruiterSignup":false`, `"storage":"r2"` (or `"none"`).
Then in a browser: open the site, register a candidate, upload a resume, check matches, and
create a recruiter via the admin console. `/docs` should return 404.

## 8. Free-tier behaviour to expect

* Render free services **sleep after 15 minutes idle**; the next request waits for a cold start
  (tens of seconds) plus the migration check. Neon free may also scale to zero and add a
  second or two on first query (handled by `pool_pre_ping`).
* Measured locally in production mode: about 190 MB memory after upload + matching, well inside
  512 MB. The first matching request takes about 2.6 s (TF-IDF build), later ones are faster.
* Do **not** install `requirements-ml.txt` on the free plan (PyTorch alone exceeds 512 MB RAM).

## 9. Rollback

* **Code:** Render → service → Events → pick a previous deploy → **Rollback**.
* **Schema:** `python -m alembic downgrade -1` undoes the latest of the five revisions (0001 to 0005)
  and **deletes the data in what it drops**. 0005 has been rehearsed on SQLite only.
  `downgrade base` would **drop every table**. Never run it on production data.
* **Data:** Neon point-in-time restore or restore from a branch created before the change.

## 10. Local development (reference)

```bash
cd backend
python -m venv .venv && .venv\Scripts\activate           # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt                       # runtime + tests (+ requirements-ml.txt for spaCy/SBERT)
copy .env.example .env                                    # optional; defaults work for local SQLite
uvicorn app.main:app --reload --port 8000                 # http://127.0.0.1:8000
python run_tests.py                                       # all backend suites (SQLite)
python run_tests.py --postgres postgresql://user@127.0.0.1:5432/postgres   # same suites on a LOCAL Postgres
cd ../e2e && npm ci && npx playwright install && npm test # browser tests
```

Optional Docker image (`Dockerfile`, same production settings, port 10000). It was **not built**
in this release because Docker is not installed on the build machine. Build and test it before
relying on it.
