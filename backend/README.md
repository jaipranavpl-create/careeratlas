# TalentLens AI — FastAPI Backend

Backend REST API for the **Smart Resume Screening and Job Matching Platform** (`TalentLens AI`), built with **Python + FastAPI**, **SQLAlchemy** (SQLite locally or PostgreSQL via `DATABASE_URL`), **JWT authentication**, **NLP resume parsing**, **semantic similarity matching (Sentence-BERT / TF-IDF cosine similarity)**, **ATS checking & auto-correction**, **career roadmaps**, **AI career assistant**, **recruiter ranking dashboard**, and **admin government notification management**.

## Project Structure

```text
talentlens/
├── index.html, styles.css, data.js, app.js   # Frontend web application
└── backend/
    ├── requirements.txt
    ├── .env.example
    ├── tests/
    │   └── test_api.py
    └── app/
        ├── main.py                # FastAPI entrypoint + static frontend serving
        ├── config.py              # Environment configuration
        ├── database.py            # SQLAlchemy engine & session
        ├── models.py              # ORM models (User, CandidateProfile, PrivateJob, GovtJob, Application, etc.)
        ├── schemas.py             # Pydantic request/response schemas
        ├── security.py            # PBKDF2 password hashing & JWT bearer auth + role guards
        ├── seed_data.py           # Seeds demo accounts, 316 private jobs, 48 govt jobs, 10 pool candidates
        ├── serializers.py         # ORM-to-API serializers
        ├── data_bundle.json       # Canonical dataset (skills, degrees, companies, roles, jobs, resources)
        ├── services/
        │   ├── catalog.py         # Skill/degree lexicon & normalization
        │   ├── nlp_parser.py      # PDF/DOCX/TXT extraction + spaCy/lexicon resume parser
        │   ├── matcher.py         # Sentence-BERT / TF-IDF cosine similarity + seniority & govt eligibility engine
        │   ├── ats_engine.py      # ATS compatibility scorer & mistake auto-fixer
        │   └── roadmap_assistant.py # Personalized roadmap & AI career assistant (with optional LLM API)
        └── routers/
            ├── auth.py            # /api/auth/*
            ├── resumes.py         # /api/resumes/*, /api/profile
            ├── jobs.py            # /api/jobs/*, /api/matches, /api/companies, /api/degrees/*
            ├── ats.py             # /api/ats/*
            ├── applications.py    # /api/applications/*
            ├── recruiter.py       # /api/recruiter/*, POST/DELETE /api/jobs/private
            ├── admin.py           # /api/admin/*
            └── career.py          # /api/roadmap/*, /api/assistant/*
```

## Quick Start (Localhost)

1. Install dependencies (from `talentlens/backend`):
   ```bash
   pip install -r requirements.txt
   ```
   *(Optional full transformer/spaCy NLP: `pip install spacy sentence-transformers && python -m spacy download en_core_web_sm` and set `ENABLE_SBERT=true`.)*

2. Start the server (from `talentlens/backend`):
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```

3. Open in your browser:
   - Website: `http://127.0.0.1:8000/`
   - Interactive API docs (Swagger): `http://127.0.0.1:8000/docs`

## Demo Accounts (Seeded Automatically)

- **Candidate**: `candidate@talentlens.demo` / `demo1234`
- **Recruiter**: `recruiter@talentlens.demo` / `demo1234`
- **Admin**: `admin@talentlens.demo` / `demo1234`

## Run Backend Tests

```bash
python tests/test_api.py
```
