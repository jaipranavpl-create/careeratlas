"""
Start CareerAtlas for the browser tests on a THROWAWAY database.

Never touches backend/talentlens.db or any real database: a fresh SQLite file and upload folder
are created in the system temp directory on every run, AI uses the offline mock provider,
and any developer .env is ignored. Run by playwright.config.ts (webServer).
"""
import os
import sys
import tempfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent / "backend"
work = Path(tempfile.mkdtemp(prefix="careeratlas-e2e-"))
port = os.environ.get("E2E_PORT", "8765")

os.environ.update({
    "CAREERATLAS_SKIP_DOTENV": "1",
    "APP_ENV": "development",
    "DATABASE_URL": f"sqlite:///{(work / 'e2e.db').as_posix()}",
    "LOCAL_UPLOAD_DIR": str(work / "uploads"),
    "STORAGE_BACKEND": "local",
    "ENABLE_DEMO_LOGIN": "true",
    "ALLOW_RECRUITER_SIGNUP": "true",
    "AI_PROVIDER": "mock",
    "AI_FALLBACK_PROVIDER": "",
    "AI_USER_PER_MINUTE": "1000",
    "ENABLE_SBERT": "false",
    "ENABLE_SPACY": "false",
    "CORS_ORIGINS": f"http://127.0.0.1:{port}",
    "LOG_LEVEL": "WARNING",
    # every browser test signs up from 127.0.0.1; the per-IP abuse limits are covered by
    # backend/tests/test_backend_audit.py instead
    "RATE_LIMIT_ENABLED": "false",
})
for k in ("GEMINI_API_KEY", "OPENAI_API_KEY", "LLM_API_KEY", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "TARGET_DATABASE_URL"):
    os.environ.pop(k, None)

os.chdir(BACKEND)
sys.path.insert(0, str(BACKEND))
print(f"e2e server: temp data in {work}", flush=True)

import uvicorn  # noqa: E402

uvicorn.run("app.main:app", host="127.0.0.1", port=int(port), log_level="warning")
