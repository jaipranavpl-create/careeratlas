"""
AI integration tests — run entirely offline with the mock provider (no API keys, no network).

    python tests/test_ai.py
"""
import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _testdb  # noqa: E402

TEST_DB = _testdb.configure("test_ai")  # SQLite by default; TEST_DATABASE_URL for local PostgreSQL
os.environ["AI_PROVIDER"] = "mock"
os.environ["AI_CACHE_TTL_SECONDS"] = "0"  # provider-behaviour tests swap the mock between identical calls; the cache is tested in test_phase4.py
os.environ["AI_FALLBACK_PROVIDER"] = ""
os.environ["AI_USER_PER_MINUTE"] = "100"
os.environ["AI_USER_DAILY_LIMIT"] = "8"
os.environ["AI_PRICING_JSON"] = '{"mock-1": [1.0, 2.0]}'
os.environ["ENABLE_SBERT"] = "false"
for k in ("GEMINI_API_KEY", "OPENAI_API_KEY", "LLM_API_KEY", "LLM_PROVIDER"):
    os.environ.pop(k, None)

from fastapi.testclient import TestClient  # noqa: E402

from app import config  # noqa: E402
from app.database import engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services.ai import providers, service  # noqa: E402
from app.services.ai.guard import no_invented_facts, parse_json, redact_pii  # noqa: E402

RESUME = """Asha Verma
asha.verma@example.com | +91 98450 11201 | DOB: 14/03/2001 | Category: OBC
Backend developer with 3 years of experience.
EXPERIENCE
Backend Developer, Freshworks Technologies Pvt Ltd, Jun 2023 - Present
- Reduced API latency by 35% through PostgreSQL query tuning
EDUCATION
B.Tech Information Technology, 2022
Skills: Python, Django, PostgreSQL, Docker, AWS, Git
"""


def unit_tests():
    red = redact_pii(RESUME, "Asha Verma")
    for leak in ("asha.verma@example.com", "98450", "14/03/2001", "OBC", "Asha", "Verma"):
        assert leak not in red, (leak, red)
    assert "Freshworks" in red and "35%" in red  # work content is kept

    txt, changed = no_invented_facts("Cut latency by 35% and grew revenue 340% for 12 clients", RESUME)
    assert changed and "35%" in txt and "340" not in txt and "12 clients" not in txt, txt

    assert parse_json('Sure!\n```json\n{"a": 1}\n```') == {"a": 1}
    assert service.estimate_cost("mock-1", 1_000_000, 500_000) == 2.0
    assert service.estimate_cost("unknown-model", 10, 10) is None

    # key never placed in the URL
    calls = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        calls["url"], calls["headers"] = url, headers

        class R:
            ok, status_code, headers_ = True, 200, {}

            def json(self):
                return {"candidates": [{"content": {"parts": [{"text": "{}"}]}}], "usageMetadata": {"promptTokenCount": 7, "candidatesTokenCount": 3}}

        return R()

    real = providers.requests.post
    providers.requests.post = fake_post
    try:
        res = providers.GeminiProvider("SECRET-KEY-123", "gemini-test").generate("s", "u", schema={})
    finally:
        providers.requests.post = real
    assert "SECRET-KEY-123" not in calls["url"] and calls["headers"]["x-goog-api-key"] == "SECRET-KEY-123"
    assert (res.input_tokens, res.output_tokens) == (7, 3)

    # retries on retryable errors, then gives up with a key-free reason
    attempts = {"n": 0}

    class Flaky(providers.BaseProvider):
        name = "flaky"

        def _request(self, *a):
            attempts["n"] += 1
            raise providers.ProviderError("HTTP 503 server error", retryable=True)

    try:
        Flaky("k", "m", max_retries=2).generate("s", "u")
        raise AssertionError("should fail")
    except providers.ProviderError as exc:
        assert attempts["n"] == 3 and "k" != exc.reason


def api_tests():
    with TestClient(app) as c:
        h = {"Authorization": "Bearer " + c.post("/api/auth/register", json={"name": "Asha Verma", "email": "asha.ai@example.com", "password": "Lantern-Orbit-57", "role": "candidate"}).json()["access_token"]}

        st = c.get("/api/ai/status", headers=h).json()
        assert st["configured"] and st["providers"][0]["name"] == "mock" and st["consent"] is False

        # profile required
        assert c.post("/api/ai/resume-review", headers=h).status_code == 404
        assert c.post("/api/resumes/analyze", headers=h, json={"text": RESUME}).status_code == 200

        # consent required before anything is sent
        r = c.post("/api/ai/resume-review", headers=h)
        assert r.status_code == 403 and r.json()["code"] == "consent_required", r.text
        chat = c.post("/api/assistant/chat", headers=h, json={"message": "Which jobs suit me?"}).json()
        assert not chat["engine"].startswith("llm:"), chat["engine"]  # rule-based fallback, nothing sent

        s = c.put("/api/settings", headers=h, json={"ai_consent": True}).json()["settings"]
        assert s["ai_consent"] is True and s["ai_consent_at"]

        r = c.post("/api/ai/resume-review", headers=h)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["provider"] == "mock" and body["result"]["strengths"] and "disclaimer" in body

        r = c.post("/api/ai/match-explanation", headers=h, json={"role": "Backend Developer"})
        assert r.status_code == 200, r.text
        assert "components" in r.json()["computedMatch"]

        assert c.post("/api/ai/skill-gap-roadmap", headers=h, json={"role": "Data Scientist"}).status_code == 200
        assert c.post("/api/ai/interview-prep", headers=h, json={"role": "Backend Developer"}).status_code == 200
        assert c.post("/api/ai/interview-prep", headers=h, json={"role": "Not A Real Role"}).status_code == 400

        chat = c.post("/api/assistant/chat", headers=h, json={"message": "Which jobs suit me?"}).json()
        assert chat["engine"] == "llm:mock", chat["engine"]
        # source references: only ids the server offered survive, and only cited ones are listed
        from app.services.ai.service import _with_sources, chat_sources
        src = chat_sources({"topPrivateMatches": [{"title": "Dev", "company": "Acme", "score": 80}]})
        cited = _with_sources("You know SQL [S1]. Invented [S9]. Fits [S2, S7].", src)
        assert "S9" not in cited and "S7" not in cited, cited
        assert cited.endswith("- [S1] Your resume and profile\n- [S2] CareerAtlas job match: Dev, Acme (80%)"), cited
        assert _with_sources("Hello!", src) == "Hello!"

        # invented-number guard on AI resume suggestions
        real = providers.MockProvider._request

        def inventing(self, system, user, schema, mt, temp):
            return real(self, system, user + "\n[[mock:invent]]", schema, mt, temp)

        providers.MockProvider._request = inventing
        try:
            body = c.post("/api/ai/resume-review", headers=h).json()
        finally:
            providers.MockProvider._request = real
        sug = body["result"]["improvements"][0]["suggested"]
        assert "340" not in sug and "[X]" in sug and body["guardedNumbers"] >= 1, sug

        # invalid structured output -> clean error, logged
        def invalid(self, system, user, schema, mt, temp):
            return real(self, system, user + "\n[[mock:invalid]]", schema, mt, temp)

        providers.MockProvider._request = invalid
        try:
            r = c.post("/api/ai/interview-prep", headers=h, json={"role": "Backend Developer"})
        finally:
            providers.MockProvider._request = real
        assert r.status_code == 502 and r.json()["code"] == "failed", r.text

        # per-user daily limit (8): 7 used so far (5 ok + 1 invalid + 1 chat) -> 1 more allowed
        assert c.post("/api/ai/interview-prep", headers=h, json={"role": "Backend Developer"}).status_code == 200
        r = c.post("/api/ai/interview-prep", headers=h, json={"role": "Backend Developer"})
        assert r.status_code == 429 and r.json()["code"] == "quota_exceeded", r.text

        # admin usage report with token and cost tracking
        ah = {"Authorization": "Bearer " + c.post("/api/auth/demo-login", json={"role": "admin"}).json()["access_token"]}
        assert c.get("/api/admin/ai-usage", headers=h).status_code == 403
        rep = c.get("/api/admin/ai-usage", headers=ah).json()
        assert rep["totalCalls"] >= 8 and rep["costKnown"] and rep["totalCostUsd"] > 0, rep
        assert any(i["status"] == "invalid_output" for i in rep["items"])

        # withdrawing consent stops AI immediately
        c.put("/api/settings", headers=h, json={"ai_consent": False})
        assert c.post("/api/ai/resume-review", headers=h).json()["code"] == "consent_required"

    # not configured: no providers
    config.AI_PROVIDER, config.AI_FALLBACK_PROVIDER = "gemini", ""
    assert service.provider_chain() == [] and service.status()["configured"] is False


if __name__ == "__main__":
    try:
        unit_tests()
        api_tests()
    finally:
        engine.dispose()
        _testdb.cleanup(TEST_DB)
    print("ALL_AI_TESTS_PASSED")
