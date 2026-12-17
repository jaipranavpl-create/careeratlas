from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import CORS_ORIGINS, ENABLE_SBERT, FRONTEND_DIR, SBERT_MODEL
from .database import Base, SessionLocal, engine
from .models import ensure_sqlite_columns
from .routers import ai as ai_router, admin, applications, ats, auth, career, jobs, recruiter, resumes
from .seed_data import seed_database
from .services.ai import service as ai_service
from .services import semantic
from .services.matcher import get_sbert_model
from .services.nlp_parser import get_spacy_nlp


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    ensure_sqlite_columns(engine)
    db = SessionLocal()
    try:
        seed_database(db)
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
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS if CORS_ORIGINS != ["*"] else ["*"],
    allow_credentials=True,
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


@app.get("/api/health", tags=["Health"])
def health():
    nlp = get_spacy_nlp()
    sbert = get_sbert_model() if ENABLE_SBERT else None
    return {
        "status": "ok",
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
