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
    # Google / GitHub sign-in against the offline stand-in below (never real credentials)
    **{f"{p}_{k}": v for p in ("GOOGLE", "GITHUB") for k, v in (
        ("CLIENT_ID", f"e2e-{p.lower()}"), ("CLIENT_SECRET", "e2e-only"),
        ("REDIRECT_URI", f"http://127.0.0.1:{port}/api/auth/oauth/{p.lower()}/callback"))},
})
for k in ("GEMINI_API_KEY", "OPENAI_API_KEY", "LLM_API_KEY", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "TARGET_DATABASE_URL"):
    os.environ.pop(k, None)

os.chdir(BACKEND)
sys.path.insert(0, str(BACKEND))
print(f"e2e server: temp data in {work}", flush=True)

import base64  # noqa: E402
import json  # noqa: E402
import time  # noqa: E402

import jwt  # noqa: E402
import uvicorn  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import rsa  # noqa: E402

from app.services import oauth  # noqa: E402

# Offline provider: tests/social.spec.ts puts the test identity into the authorization code.
# Only the HTTP call and the signing key are replaced; every check in the app runs for real.
_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _fake_provider(method, url, **kw):
    if "code" in kw.get("data", {}):
        code = kw["data"]["code"]
        who = json.loads(base64.urlsafe_b64decode(code + "=" * (-len(code) % 4)))
        now = int(time.time())
        return {"access_token": code, "id_token": jwt.encode(
            {"iss": "https://accounts.google.com", "aud": "e2e-google", "iat": now, "exp": now + 600, "sub": who["id"], "name": who["name"],
             "email": who["email"], "email_verified": who["verified"], "nonce": who.get("nonce")}, _key, algorithm="RS256")}
    code = kw["headers"]["Authorization"].split(" ", 1)[1]
    who = json.loads(base64.urlsafe_b64decode(code + "=" * (-len(code) % 4)))
    if url.endswith("/emails"):
        return [{"email": who["email"], "primary": True, "verified": who["verified"]}]
    return {"id": int(who["id"]), "login": "e2e", "name": who["name"]}


oauth._request = _fake_provider
oauth._google_signing_key = lambda _token: _key.public_key()

uvicorn.run("app.main:app", host="127.0.0.1", port=int(port), log_level="warning")
