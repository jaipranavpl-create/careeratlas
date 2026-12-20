import logging
import os
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import inspect, text

from . import config
from .config import CORS_ORIGINS, ENABLE_SBERT, FRONTEND_DIR, SBERT_MODEL
from .database import IS_SQLITE, Base, SessionLocal, engine
from .models import ensure_sqlite_columns
from .routers import ai as ai_router, admin, applications, ats, auth, career, jobs, kb, notifications, recruiter, resumes
from .seed_data import seed_database
from .services import mailer
from .services.ai import service as ai_service
from .services import semantic
from .services.matcher import get_sbert_model
from .services.nlp_parser import get_spacy_nlp


logging.basicConfig(level=config.LOG_LEVEL, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("careeratlas")


@asynccontextmanager
async def lifespan(app: FastAPI):
    if config.IS_PRODUCTION:
        problems = config.production_problems()
        if problems:
            # Fail fast with actionable messages (never echo secret values)
            for p in problems:
                log.error("Production configuration problem: %s", p)
            raise RuntimeError("Refusing to start in production: " + "; ".join(problems))
    log.info("Starting CareerAtlas env=%s db=%s storage=%s", config.APP_ENV, config.mask_database_url(config.DATABASE_URL), config.STORAGE_BACKEND)
    if IS_SQLITE:
        # Local development: create tables and add new columns in place (data preserved)
        Base.metadata.create_all(bind=engine)
        ensure_sqlite_columns(engine)
    else:
        # PostgreSQL (Neon): schema is managed only by Alembic migrations
        if not inspect(engine).has_table("alembic_version"):
            raise RuntimeError("Database schema is not initialised. Run: alembic upgrade head")
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    if os.getenv("KB_AUTO_IMPORT", "true").lower() in ("1", "true", "yes"):
        # Education-to-career knowledge base: re-imported only when the dataset checksum changes.
        from .services.kb_import import import_dataset

        db = SessionLocal()
        try:
            rep = import_dataset(db)
            if not rep["skipped"]:
                log.info("Knowledge base dataset imported (%s)", rep["checksum"][:12])
        except Exception:  # never block startup on reference data; the API then reports empty results
            db.rollback()
            log.exception("Knowledge base import failed")
        finally:
            db.close()
    yield


app = FastAPI(
    title="CareerAtlas — Enterprise Career Intelligence & Recruitment API",
    description=(
        "FastAPI REST backend for CareerAtlas: NLP resume parsing (spaCy + lexicon), "
        "semantic job matching (Sentence-BERT / TF-IDF cosine similarity), Career Directory "
        "with qualification eligibility, ATS checks & auto-fix, career roadmap, "
        "AI career assistant, recruiter dashboard, and admin portal."
    ),
    version="1.0.0",
    lifespan=lifespan,
    # Interactive API docs are off in production unless ENABLE_API_DOCS=true
    docs_url="/docs" if config.ENABLE_API_DOCS else None,
    redoc_url="/redoc" if config.ENABLE_API_DOCS else None,
    openapi_url="/openapi.json" if config.ENABLE_API_DOCS else None,
)

CSP = (
    "default-src 'self'; script-src 'self' 'unsafe-inline'; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; "
    "img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; "
    "form-action 'self'; frame-ancestors 'none'"
)


@app.middleware("http")
async def limits_and_headers(request: Request, call_next):
    # Reject oversized uploads before reading the body (MAX_UPLOAD_MB, default 5)
    cl = request.headers.get("content-length")
    if cl and cl.isdigit() and int(cl) > config.MAX_UPLOAD_MB * 1024 * 1024 + 64 * 1024:
        return JSONResponse(status_code=413, content={"detail": f"File too large. Maximum upload size is {config.MAX_UPLOAD_MB:g} MB."})
    t0 = time.perf_counter()
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if not request.url.path.startswith(("/api/", "/docs", "/redoc", "/openapi.json")):
        # Frontend pages. 'unsafe-inline' is needed for the inline on* handlers in the views;
        # every script is first-party, so no other origin can inject code.
        response.headers.setdefault("Content-Security-Policy", CSP)
    if config.IS_PRODUCTION:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    if request.url.path.startswith("/api/"):
        # API responses carry personal data: never store them in shared/browser caches
        response.headers.setdefault("Cache-Control", "no-store")
        # access log without query strings (they may carry tokens/emails)
        log.info("%s %s %s %dms", request.method, request.url.path, response.status_code, (time.perf_counter() - t0) * 1000)
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,  # auth is a Bearer header, never a cookie
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(resumes.router)
app.include_router(jobs.router)
app.include_router(ats.router)
app.include_router(applications.router)
app.include_router(recruiter.router)
app.include_router(admin.router)
app.include_router(career.router)
app.include_router(ai_router.router)
app.include_router(notifications.router)
app.include_router(kb.router)
app.include_router(kb.admin_router)


@app.exception_handler(Exception)
async def unhandled_error(request: Request, exc: Exception):
    # Never leak stack traces, SQL or file paths to clients; the log keeps the type for debugging
    log.exception("Unhandled error on %s %s (%s)", request.method, request.url.path, type(exc).__name__)
    return JSONResponse(status_code=500, content={"detail": "Internal server error. Please try again."})


@app.get("/api/health", tags=["Health"])
def health():
    nlp = get_spacy_nlp()
    sbert = get_sbert_model() if ENABLE_SBERT else None
    db_ok = True
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
        log.warning("Health check: database unreachable")
    return {
        "status": "ok" if db_ok else "degraded",
        "environment": config.APP_ENV,
        "database": {"ok": db_ok, "dialect": engine.dialect.name},
        "storage": config.STORAGE_BACKEND,
        "demoLogin": config.ENABLE_DEMO_LOGIN,
        "recruiterSignup": config.ALLOW_RECRUITER_SIGNUP,
        "emailConfigured": mailer.configured(),
        "emailVerificationRequired": config.REQUIRE_EMAIL_VERIFICATION,
        "maxUploadMb": config.MAX_UPLOAD_MB,
        "nlpEngine": ("spacy+" + ("ner" if nlp.has_pipe("ner") else "blank")) if nlp else "regex+lexicon",
        "semanticEngine": f"sbert:{SBERT_MODEL}" if sbert else "tfidf-cosine",
        "llmConfigured": ai_service.status()["configured"],
        "llmProvider": (ai_service.provider_chain()[0].name if ai_service.provider_chain() else None),
        "semanticCache": semantic.cache_stats(),
    }


@app.get("/", include_in_schema=False)
def serve_index():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/styles.css", include_in_schema=False)
def serve_css():
    return FileResponse(FRONTEND_DIR / "styles.css")


@app.get("/data.js", include_in_schema=False)
def serve_data_js():
    return FileResponse(FRONTEND_DIR / "data.js")


@app.get("/app.js", include_in_schema=False)
def serve_app_js():
    return FileResponse(FRONTEND_DIR / "app.js")


@app.get("/views.js", include_in_schema=False)
def serve_views_js():
    return FileResponse(FRONTEND_DIR / "views.js")


if (FRONTEND_DIR / "assets").exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIR / "assets"), name="assets")
