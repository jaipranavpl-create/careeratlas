import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR.parent

# Local convenience: read backend/.env if present. Real environment variables always win
# (override=False), so on Render the dashboard values are used and no .env file is needed.
if os.getenv("CAREERATLAS_SKIP_DOTENV", "").lower() not in ("1", "true"):
    try:
        from dotenv import load_dotenv

        load_dotenv(BASE_DIR / ".env", override=False)
    except ImportError:
        pass

# development (default) | production | test
APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
IS_PRODUCTION = APP_ENV == "production"

_DEV_JWT_SECRET = "talentlens-dev-secret-key-change-in-production"
_DEV_DB_URL = f"sqlite:///{(BASE_DIR / 'talentlens.db').as_posix()}"


def normalize_database_url(url: str) -> str:
    """Neon/Render give postgres:// or postgresql:// URLs; use the psycopg 3 driver."""
    url = (url or "").strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


def mask_database_url(url: str) -> str:
    """Safe-to-log form: scheme://host/dbname (no user, password or query)."""
    from urllib.parse import urlsplit

    try:
        parts = urlsplit(url)
        if parts.scheme.startswith("sqlite"):
            return "sqlite:///" + Path(parts.path).name
        return f"{parts.scheme}://{parts.hostname or '?'}{parts.path or ''}"
    except Exception:
        return "<unparseable database url>"


DATABASE_URL = normalize_database_url(os.getenv("DATABASE_URL", "") or ("" if IS_PRODUCTION else _DEV_DB_URL))
JWT_SECRET = os.getenv("JWT_SECRET", "" if IS_PRODUCTION else _DEV_JWT_SECRET)
JWT_ALGORITHM = "HS256"
# Bearer tokens live in localStorage, so keep them short-lived; logout / password change revoke them
JWT_EXPIRE_HOURS = int(os.getenv("JWT_EXPIRE_HOURS", "24"))

ENABLE_SPACY = os.getenv("ENABLE_SPACY", "true").lower() in ("1", "true", "yes")
SPACY_MODEL = os.getenv("SPACY_MODEL", "en_core_web_sm")

ENABLE_SBERT = os.getenv("ENABLE_SBERT", "false").lower() in ("1", "true", "yes")
SBERT_MODEL = os.getenv("SBERT_MODEL", "all-MiniLM-L6-v2")
# Optional on-disk embedding cache (empty = memory only). Local dev default: backend/.cache/embeddings
EMBED_CACHE_DIR = os.getenv("EMBED_CACHE_DIR", "").strip()

# ---- AI providers (keys only from the environment; never commit them) -------------------
# Legacy single-provider variables are still honoured.
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "").strip().lower()
LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
LLM_MODEL = os.getenv("LLM_MODEL", "").strip()

AI_PROVIDER = os.getenv("AI_PROVIDER", LLM_PROVIDER or "gemini").strip().lower()      # gemini | openai | mock
AI_FALLBACK_PROVIDER = os.getenv("AI_FALLBACK_PROVIDER", "openai").strip().lower()  # "" to disable
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", LLM_API_KEY if LLM_PROVIDER == "gemini" else "").strip()
# Model ids change over time: confirm the current id in Google AI Studio / OpenAI docs before launch
GEMINI_MODEL = os.getenv("GEMINI_MODEL", LLM_MODEL if LLM_PROVIDER == "gemini" and LLM_MODEL else "gemini-3.5-flash-lite").strip()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", LLM_API_KEY if LLM_PROVIDER == "openai" else "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", LLM_MODEL if LLM_PROVIDER == "openai" and LLM_MODEL else "gpt-4o-mini").strip()
AI_TIMEOUT_SECONDS = float(os.getenv("AI_TIMEOUT_SECONDS", "30"))
AI_MAX_RETRIES = int(os.getenv("AI_MAX_RETRIES", "2"))
AI_USER_DAILY_LIMIT = int(os.getenv("AI_USER_DAILY_LIMIT", "25"))      # successful+failed calls per user per UTC day
AI_USER_PER_MINUTE = int(os.getenv("AI_USER_PER_MINUTE", "4"))
AI_GLOBAL_DAILY_LIMIT = int(os.getenv("AI_GLOBAL_DAILY_LIMIT", "1000"))  # protects the free-tier quota / budget
# Prices are NOT hard-coded (they change); set them from the provider's pricing page, USD per 1M tokens:
#   AI_PRICING_JSON='{"<model-id>": [<input USD per 1M>, <output USD per 1M>]}'
# Without it, token counts are still recorded and cost is reported as unknown.
AI_PRICING_JSON = os.getenv("AI_PRICING_JSON", "").strip()

CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]

# ---- Social sign-in (Google OpenID Connect, GitHub OAuth) ---------------------------------------
# A provider is on only when all three of its values are set. The redirect URI must be exactly the
# one registered with the provider: <site origin>/api/auth/oauth/<provider>/callback
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
GOOGLE_REDIRECT_URI = os.getenv("GOOGLE_REDIRECT_URI", "").strip()
GITHUB_CLIENT_ID = os.getenv("GITHUB_CLIENT_ID", "").strip()
GITHUB_CLIENT_SECRET = os.getenv("GITHUB_CLIENT_SECRET", "").strip()
GITHUB_REDIRECT_URI = os.getenv("GITHUB_REDIRECT_URI", "").strip()


def oauth_settings(provider: str) -> tuple[str, str, str]:
    if provider == "google":
        return GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REDIRECT_URI
    return GITHUB_CLIENT_ID, GITHUB_CLIENT_SECRET, GITHUB_REDIRECT_URI


def oauth_redirect_problem(provider: str, uri: str) -> str:
    """Why this redirect URI is unacceptable, or ''. Production accepts https only."""
    from urllib.parse import urlsplit

    path = f"/api/auth/oauth/{provider}/callback"
    try:
        p = urlsplit(uri)
        _ = p.port  # raises on a malformed port
    except ValueError:
        return "is not a valid URL"
    if p.scheme not in (("https",) if IS_PRODUCTION else ("https", "http")):
        return "must start with https://"
    if not p.hostname or p.username or p.password or "?" in uri or "#" in uri or p.path != path:
        return f"must be exactly <site origin>{path}"
    return ""


# ---- Uploads & storage ---------------------------------------------------------------------
MAX_UPLOAD_MB = float(os.getenv("MAX_UPLOAD_MB", "5"))
# local (dev only: backend/uploads) | r2 (Cloudflare R2, S3-compatible) | none (do not keep files)
STORAGE_BACKEND = os.getenv("STORAGE_BACKEND", "none" if IS_PRODUCTION else "local").strip().lower()
LOCAL_UPLOAD_DIR = os.getenv("LOCAL_UPLOAD_DIR", str(BASE_DIR / "uploads"))
R2_ACCOUNT_ID = os.getenv("R2_ACCOUNT_ID", "").strip()
R2_ACCESS_KEY_ID = os.getenv("R2_ACCESS_KEY_ID", "").strip()
R2_SECRET_ACCESS_KEY = os.getenv("R2_SECRET_ACCESS_KEY", "").strip()
R2_BUCKET = os.getenv("R2_BUCKET", "").strip()
R2_ENDPOINT = os.getenv("R2_ENDPOINT", f"https://{R2_ACCOUNT_ID}.r2.cloudflarestorage.com" if R2_ACCOUNT_ID else "").strip()

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
# text (default) | json (one JSON object per line, for log search / drains)
LOG_FORMAT = os.getenv("LOG_FORMAT", "text").strip().lower()
ENABLE_API_DOCS = os.getenv("ENABLE_API_DOCS", "false" if IS_PRODUCTION else "true").lower() in ("1", "true", "yes")
# Recruiters can see ranked candidate profiles, so self-service recruiter sign-up is off by
# default in production; an admin can promote an account to recruiter in the Admin console.
ALLOW_RECRUITER_SIGNUP = os.getenv("ALLOW_RECRUITER_SIGNUP", "false" if IS_PRODUCTION else "true").lower() in ("1", "true", "yes")
ENABLE_DEMO_LOGIN = os.getenv("ENABLE_DEMO_LOGIN", "false" if IS_PRODUCTION else "true").lower() in ("1", "true", "yes")
# The seeded "candidate pool" is synthetic sample data. Showing it to real recruiters would
# present invented people as applicants, so it is shown only in demo deployments.
SHOW_SAMPLE_CANDIDATES = os.getenv("SHOW_SAMPLE_CANDIDATES", "true" if ENABLE_DEMO_LOGIN else "false").lower() in ("1", "true", "yes")

# ---- E-mail (verification, password reset, notifications) ----------------------------------
# console (development: logged with the code masked; codes are returned by the API in dev only)
# | resend (HTTPS API, works on hosts that block SMTP) | smtp | none
EMAIL_BACKEND = os.getenv("EMAIL_BACKEND", "none" if IS_PRODUCTION else "console").strip().lower()
EMAIL_FROM = os.getenv("EMAIL_FROM", "").strip()            # e.g. "CareerAtlas <no-reply@yourdomain>"
RESEND_API_KEY = os.getenv("RESEND_API_KEY", "").strip()
# Signing secret of the Resend webhook (whsec_...); enables /api/webhooks/resend delivery updates
RESEND_WEBHOOK_SECRET = os.getenv("RESEND_WEBHOOK_SECRET", "").strip()
SMTP_HOST = os.getenv("SMTP_HOST", "").strip()
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USERNAME = os.getenv("SMTP_USERNAME", "").strip()
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "").strip()
SMTP_STARTTLS = os.getenv("SMTP_STARTTLS", "true").lower() in ("1", "true", "yes")
EMAIL_TIMEOUT_SECONDS = float(os.getenv("EMAIL_TIMEOUT_SECONDS", "10"))
PUBLIC_APP_URL = os.getenv("PUBLIC_APP_URL", "").strip().rstrip("/")
# When true, unverified accounts cannot apply to jobs or post jobs (they can still sign in,
# upload a resume and verify). Off by default so existing accounts are not locked out.
REQUIRE_EMAIL_VERIFICATION = os.getenv("REQUIRE_EMAIL_VERIFICATION", "false").lower() in ("1", "true", "yes")

# ---- Abuse limits (per process; Render free runs one instance) ------------------------------
RATE_LIMIT_ENABLED = os.getenv("RATE_LIMIT_ENABLED", "true").lower() in ("1", "true", "yes")
MAX_PDF_PAGES = int(os.getenv("MAX_PDF_PAGES", "30"))
MAX_RESUME_CHARS = int(os.getenv("MAX_RESUME_CHARS", "100000"))
# Wall-clock budget for one AI request across all retries and fallback providers
AI_TOTAL_DEADLINE_SECONDS = float(os.getenv("AI_TOTAL_DEADLINE_SECONDS", "45"))
# Identical structured AI requests within this window reuse the validated earlier result (0 = off)
AI_CACHE_TTL_SECONDS = float(os.getenv("AI_CACHE_TTL_SECONDS", "3600"))


def production_problems() -> list[str]:
    """Settings that must be fixed before the app may start with APP_ENV=production."""
    problems = []
    if not DATABASE_URL:
        problems.append("DATABASE_URL is not set")
    elif DATABASE_URL.startswith("sqlite") and os.getenv("ALLOW_SQLITE_IN_PRODUCTION", "").lower() not in ("1", "true"):
        problems.append("DATABASE_URL points to SQLite; use the Neon PostgreSQL URL")
    if not JWT_SECRET or JWT_SECRET == _DEV_JWT_SECRET or len(JWT_SECRET) < 32:
        problems.append("JWT_SECRET must be set to a random value of at least 32 characters")
    if CORS_ORIGINS == ["*"]:
        problems.append("CORS_ORIGINS must list the site's origin(s), not *")
    if ENABLE_DEMO_LOGIN:
        # shared demo accounts have a published password; the demo admin/recruiter would expose
        # the admin console and every candidate profile to anyone
        problems.append("ENABLE_DEMO_LOGIN must be false in production (run demos on a separate, non-production deployment)")
    if STORAGE_BACKEND == "local":
        problems.append("STORAGE_BACKEND=local is not persistent on Render; use r2 or none")
    if EMAIL_BACKEND == "console":
        problems.append("EMAIL_BACKEND=console only logs e-mails; use resend, smtp or none")
    if EMAIL_BACKEND == "resend" and not (RESEND_API_KEY and EMAIL_FROM):
        problems.append("EMAIL_BACKEND=resend needs RESEND_API_KEY and EMAIL_FROM")
    if EMAIL_BACKEND == "smtp" and not (SMTP_HOST and EMAIL_FROM):
        problems.append("EMAIL_BACKEND=smtp needs SMTP_HOST and EMAIL_FROM")
    for provider in ("google", "github"):
        values = oauth_settings(provider)
        name = provider.upper()
        if any(values) and not all(values):
            problems.append(f"{name}_CLIENT_ID, {name}_CLIENT_SECRET and {name}_REDIRECT_URI must be set together (or all left empty)")
        elif all(values) and oauth_redirect_problem(provider, values[2]):
            problems.append(f"{name}_REDIRECT_URI {oauth_redirect_problem(provider, values[2])}")
    if SHOW_SAMPLE_CANDIDATES:
        problems.append("SHOW_SAMPLE_CANDIDATES must be false in production (sample people would appear as real candidates)")
    if STORAGE_BACKEND == "r2" and not (R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY and R2_BUCKET and R2_ENDPOINT):
        problems.append("STORAGE_BACKEND=r2 needs R2_ACCOUNT_ID (or R2_ENDPOINT), R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY and R2_BUCKET")
    return problems
