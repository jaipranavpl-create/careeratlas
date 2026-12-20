# CareerAtlas — FastAPI backend

REST API and static-file server for CareerAtlas (formerly "TalentLens AI"): resume parsing
(PDF/DOCX/TXT), skill/degree/experience extraction, job matching (TF-IDF, optional Sentence-BERT),
government eligibility rules, ATS checks, roadmaps, consent-gated AI assistant, recruiter ranking
and an admin console. SQLite locally, PostgreSQL (Neon) in production via Alembic migrations.

Deployment: see `../DEPLOYMENT_GUIDE.md`. Security: `../SECURITY_AUDIT.md`.
Evaluation: `../EVALUATION_REPORT.md`. Release status: `../FINAL_LAUNCH_REPORT.md`.

## Layout

```text
backend/
├── app/                      # FastAPI application
│   ├── main.py               # app, middleware (limits, security headers, CSP), static frontend
│   ├── config.py             # all settings from environment (+ optional backend/.env); production checks
│   ├── database.py, models.py, schemas.py, serializers.py, security.py, seed_data.py
│   ├── routers/              # auth, resumes, jobs, ats, applications, recruiter, admin, career, ai
│   └── services/             # nlp_parser, matcher, semantic, ats_engine, storage (local/R2), ai/
├── migrations/               # Alembic (schema for PostgreSQL; MIGRATION_DATABASE_URL or DATABASE_URL)
├── scripts/
│   ├── create_admin.py               # create/promote an admin (interactive password)
│   └── migrate_sqlite_to_postgres.py # safe one-way copy SQLite -> empty Postgres
├── eval/                     # offline evaluation: datasets, runners, results/
├── tests/                    # API, AI, storage/security, frontend-static suites
├── run_tests.py              # runs every suite (SQLite, or --postgres against a LOCAL server)
├── requirements.txt          # production runtime (Render)
├── requirements-ml.txt       # + spaCy / sentence-transformers (local, >= 2 GB RAM)
└── requirements-dev.txt      # + pytest, httpx2/httpx, moto, fpdf2
```

## Quick start (local)

```bash
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

Website: http://127.0.0.1:8000/ · API docs: http://127.0.0.1:8000/docs (development only).
Configuration: copy `.env.example` to `.env` (optional for local SQLite).

Development demo accounts (created only when `ENABLE_DEMO_LOGIN=true`, never in production):
`candidate@talentlens.demo`, `recruiter@talentlens.demo`, `admin@talentlens.demo`, password `demo1234`.

## Tests

```bash
python run_tests.py                     # 5 suites on throwaway SQLite files
pytest                                  # same suites via pytest
python run_tests.py --postgres postgresql://user@127.0.0.1:5432/postgres
                                        # each suite on a fresh database on a LOCAL Postgres
```

The tests never read `backend/.env`, refuse non-localhost databases and never touch
`talentlens.db`. Browser tests: `../e2e/README.md`.

## Privacy, auth and e-mail (2026-12-20)

* Candidates are private by default. Recruiters see applicants to their own postings, candidates
  who opted in (Settings → "Visible in recruiter searches"), and synthetic samples only when
  `SHOW_SAMPLE_CANDIDATES` (demo mode).
* Tokens carry a `ver` claim; logout, password change/reset and role changes revoke them.
* E-mail (`EMAIL_BACKEND` = console | resend | smtp | none) delivers verification codes, password
  reset codes and notifications. Production refuses `console`.
* Schema: run `alembic upgrade head` (head = 0002) before starting a PostgreSQL deployment.
* Details: `../BACKEND_AUDIT.md`, `../API_DOCUMENTATION.md`, `../DATABASE_REPORT.md`.
