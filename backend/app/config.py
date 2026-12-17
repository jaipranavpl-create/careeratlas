import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR.parent

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(BASE_DIR / 'talentlens.db').as_posix()}")
JWT_SECRET = os.getenv("JWT_SECRET", "talentlens-dev-secret-key-change-in-production")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_HOURS = int(os.getenv("JWT_EXPIRE_HOURS", "72"))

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
GEMINI_MODEL = os.getenv("GEMINI_MODEL", LLM_MODEL if LLM_PROVIDER == "gemini" and LLM_MODEL else "gemini-2.5-flash").strip()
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
