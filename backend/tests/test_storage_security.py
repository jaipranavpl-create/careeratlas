"""
Storage (local + Cloudflare R2 via S3 mock) and security-hardening tests. Offline.

    python tests/test_storage_security.py      (needs boto3 + moto for the R2 part)
"""
import io
import os
import sys
import tempfile
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _testdb  # noqa: E402

TEST_DB = _testdb.configure("test_storage")  # SQLite by default; TEST_DATABASE_URL for local PostgreSQL
os.environ["STORAGE_BACKEND"] = "local"
os.environ["LOCAL_UPLOAD_DIR"] = tempfile.mkdtemp(prefix="ca-store-")
os.environ["MAX_UPLOAD_MB"] = "1"
os.environ["ENABLE_SBERT"] = "false"

from docx import Document  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import config  # noqa: E402
from app.database import engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services import storage  # noqa: E402

RESUME = b"Ravi Kumar\nravi@example.com\nEXPERIENCE\nData Analyst, Mu Sigma, Jul 2020 - Jan 2022\nSkills: Python, SQL, Excel\n"


def docx_bytes() -> bytes:
    d = Document()
    for line in RESUME.decode().split("\n"):
        d.add_paragraph(line)
    b = io.BytesIO()
    d.save(b)
    return b.getvalue()


def unit_tests():
    assert storage.sniff_extension("x.pdf", b"%PDF-1.7 ...") == "pdf"
    assert storage.sniff_extension("x.docx", docx_bytes()) == "docx"
    assert storage.sniff_extension("x.txt", RESUME) == "txt"
    assert storage.sniff_extension("evil.pdf", b"MZ\x90\x00\x03\x00\x00\x00") is None  # exe renamed to .pdf
    assert storage.sniff_extension("a.zip", b"PK\x03\x04" + b"\x00" * 50) is None
    k = storage.new_key(7, "pdf")
    assert k.startswith("resumes/7/") and k.endswith(".pdf") and "ravi" not in k.lower()
    ls = storage.LocalStorage(os.environ["LOCAL_UPLOAD_DIR"])
    try:
        ls.put("../../escape.txt", b"x", "text/plain")
        raise AssertionError("path traversal not blocked")
    except storage.StorageError:
        pass

    # production refuses unsafe settings
    old = (config.DATABASE_URL, config.JWT_SECRET, config.CORS_ORIGINS, config.STORAGE_BACKEND)
    config.DATABASE_URL, config.JWT_SECRET, config.CORS_ORIGINS, config.STORAGE_BACKEND = "sqlite:///x.db", "short", ["*"], "local"
    probs = " | ".join(config.production_problems())
    for needle in ("SQLite", "JWT_SECRET", "CORS_ORIGINS", "STORAGE_BACKEND=local", "ENABLE_DEMO_LOGIN"):
        assert needle in probs, (needle, probs)
    old_demo = (config.ENABLE_DEMO_LOGIN, config.SHOW_SAMPLE_CANDIDATES, config.EMAIL_BACKEND)
    config.DATABASE_URL, config.JWT_SECRET, config.CORS_ORIGINS, config.STORAGE_BACKEND = (
        "postgresql+psycopg://u:p@ep-x.neon.tech/db", "x" * 40, ["https://careeratlas.example"], "none")
    config.ENABLE_DEMO_LOGIN, config.SHOW_SAMPLE_CANDIDATES, config.EMAIL_BACKEND = False, False, "none"
    assert config.production_problems() == [], config.production_problems()
    config.EMAIL_BACKEND = "console"
    assert any("EMAIL_BACKEND=console" in p for p in config.production_problems())
    config.EMAIL_BACKEND, config.SHOW_SAMPLE_CANDIDATES = "none", True
    assert any("SHOW_SAMPLE_CANDIDATES" in p for p in config.production_problems())
    config.DATABASE_URL, config.JWT_SECRET, config.CORS_ORIGINS, config.STORAGE_BACKEND = old
    config.ENABLE_DEMO_LOGIN, config.SHOW_SAMPLE_CANDIDATES, config.EMAIL_BACKEND = old_demo

    assert config.normalize_database_url("postgres://u:p@h/db?sslmode=require") == "postgresql+psycopg://u:p@h/db?sslmode=require"
    masked = config.mask_database_url("postgresql+psycopg://user:s3cret@ep-cool.neon.tech/neondb?sslmode=require")
    assert "s3cret" not in masked and "user" not in masked and "ep-cool.neon.tech" in masked


def r2_tests():
    try:
        from moto import mock_aws
    except ImportError:
        print("SKIP r2 tests (moto not installed)")
        return
    import boto3

    with mock_aws():
        config.R2_ENDPOINT, config.R2_ACCESS_KEY_ID, config.R2_SECRET_ACCESS_KEY, config.R2_BUCKET = (
            None, "test", "test", "careeratlas-resumes")
        boto3.client("s3", region_name="us-east-1").create_bucket(Bucket="careeratlas-resumes")
        r2 = storage.R2Storage()
        r2.put("resumes/1/abc.pdf", b"%PDF-1.4 data", "application/pdf")
        assert r2.get("resumes/1/abc.pdf") == b"%PDF-1.4 data"
        url = r2.download_url("resumes/1/abc.pdf", "My CV.pdf")
        assert "X-Amz-Signature" in url and "X-Amz-Expires=300" in url, url
        r2.delete("resumes/1/abc.pdf")
        try:
            r2.get("resumes/1/abc.pdf")
            raise AssertionError("object should be gone")
        except storage.StorageError:
            pass

        # End-to-end through the API with STORAGE_BACKEND=r2 (bucket mocked by moto)
        old_backend = config.STORAGE_BACKEND
        config.STORAGE_BACKEND = "r2"
        storage.reset_storage_cache()
        try:
            assert isinstance(storage.get_storage(), storage.R2Storage)
            s3 = boto3.client("s3", region_name="us-east-1")
            with TestClient(app) as c:
                h = {"Authorization": "Bearer " + c.post("/api/auth/register", json={
                    "name": "Asha R2", "email": "asha.r2@example.com", "password": "Lantern-Orbit-57", "role": "candidate"}).json()["access_token"]}
                r = c.post("/api/resumes/upload", headers=h, files={"file": ("Asha CV.docx", docx_bytes(), "application/octet-stream")})
                assert r.status_code == 200, r.text
                keys = [o["Key"] for o in s3.list_objects_v2(Bucket="careeratlas-resumes").get("Contents", [])]
                assert len(keys) == 1 and keys[0].startswith("resumes/") and keys[0].endswith(".docx"), keys
                assert "asha" not in keys[0].lower(), "object key must not contain personal data"
                head = s3.head_object(Bucket="careeratlas-resumes", Key=keys[0])
                assert head["ContentType"].startswith("application/vnd.openxmlformats"), head["ContentType"]
                d = c.get("/api/resumes/file", headers=h).json()
                assert d["expiresInSeconds"] == 300 and "X-Amz-Signature" in d["url"], d
                # re-upload replaces (old object deleted), delete removes it
                assert c.post("/api/resumes/upload", headers=h, files={"file": ("cv.txt", RESUME, "text/plain")}).status_code == 200
                keys2 = [o["Key"] for o in s3.list_objects_v2(Bucket="careeratlas-resumes").get("Contents", [])]
                assert len(keys2) == 1 and keys2 != keys, keys2
                assert c.delete("/api/resumes/file", headers=h).json()["deleted"] is True
                assert not s3.list_objects_v2(Bucket="careeratlas-resumes").get("Contents"), "object not deleted from bucket"
        finally:
            config.STORAGE_BACKEND = old_backend
            storage.reset_storage_cache()

    # Real R2 endpoint shape, fully offline: presigning needs no network, Stubber checks requests
    from botocore.stub import Stubber

    acct = "0123456789abcdef0123456789abcdef"
    config.R2_ENDPOINT, config.R2_ACCESS_KEY_ID, config.R2_SECRET_ACCESS_KEY, config.R2_BUCKET = (
        f"https://{acct}.r2.cloudflarestorage.com", "AKIDEXAMPLE", "SECRET-should-never-leak", "careeratlas-resumes")
    r2 = storage.R2Storage()
    url = r2.download_url("resumes/9/k.pdf", 'bad"name\r\n.pdf')
    assert url.startswith(f"https://{acct}.r2.cloudflarestorage.com/careeratlas-resumes/resumes/9/k.pdf?"), url
    assert "%2Fauto%2Fs3%2Faws4_request" in url, "R2 needs SigV4 with region 'auto'"
    assert "SECRET-should-never-leak" not in url and "%0D" not in url and "%0A" not in url
    with Stubber(r2.client) as stub:
        stub.add_response("put_object", {}, {"Bucket": "careeratlas-resumes", "Key": "resumes/9/k.pdf",
                                             "Body": b"%PDF-1.4", "ContentType": "application/pdf"})
        r2.put("resumes/9/k.pdf", b"%PDF-1.4", "application/pdf")
        stub.add_client_error("get_object", service_error_code="AccessDenied", http_status_code=403)
        try:
            r2.get("resumes/9/k.pdf")
            raise AssertionError("expected StorageError")
        except storage.StorageError as exc:
            assert "SECRET" not in str(exc) and "AKID" not in str(exc), str(exc)
        stub.assert_no_pending_responses()
    # production refuses r2 without credentials
    old = (config.STORAGE_BACKEND, config.R2_ACCESS_KEY_ID)
    config.STORAGE_BACKEND, config.R2_ACCESS_KEY_ID = "r2", ""
    assert any("STORAGE_BACKEND=r2" in p for p in config.production_problems())
    config.STORAGE_BACKEND, config.R2_ACCESS_KEY_ID = old


def api_tests():
    with TestClient(app) as c:
        h = {"Authorization": "Bearer " + c.post("/api/auth/register", json={"name": "Ravi Kumar", "email": "ravi.store@example.com", "password": "Lantern-Orbit-57", "role": "candidate"}).json()["access_token"]}

        r = c.post("/api/resumes/upload", headers=h, files={"file": ("cv.docx", docx_bytes(), "application/octet-stream")})
        assert r.status_code == 200, r.text
        rf = r.json()["profile"]["resumeFile"]
        assert rf and rf["type"] == "docx" and rf["name"] == "cv.docx", rf
        assert c.get("/api/resumes/file", headers=h).content[:2] == b"PK"

        # re-upload replaces the old object
        first = list(Path(os.environ["LOCAL_UPLOAD_DIR"]).rglob("*.docx"))
        assert c.post("/api/resumes/upload", headers=h, files={"file": ("cv.txt", RESUME, "text/plain")}).status_code == 200
        assert not any(p.exists() for p in first), "old file not deleted"

        # type sniffing and size limit
        r = c.post("/api/resumes/upload", headers=h, files={"file": ("cv.pdf", b"MZ\x90\x00binary", "application/pdf")})
        assert r.status_code == 415, r.text
        r = c.post("/api/resumes/upload", headers=h, files={"file": ("big.txt", b"a " * 700_000, "text/plain")})
        assert r.status_code == 413, r.text

        assert c.delete("/api/resumes/file", headers=h).json()["deleted"] is True
        assert c.get("/api/resumes/file", headers=h).status_code == 404
        assert c.get("/api/profile", headers=h).json()["profile"]["skills"]  # parsed profile kept

        # anonymous upload is parsed but never stored
        r = c.post("/api/resumes/upload", files={"file": ("cv.txt", RESUME, "text/plain")})
        assert r.status_code == 200 and "resumeFile" not in r.json()["profile"]

        # security headers
        hr = c.get("/api/health")
        assert hr.headers["X-Content-Type-Options"] == "nosniff" and hr.headers["X-Frame-Options"] == "DENY"
        assert hr.json()["database"]["ok"] is True
        page = c.get("/")
        csp = page.headers.get("Content-Security-Policy", "")
        assert "script-src 'self' 'unsafe-inline'" in csp and "frame-ancestors 'none'" in csp, csp
        assert "unpkg.com" not in csp and "cdnjs" not in csp
        assert c.get("/assets/vendor/lucide-0.460.0.min.js").status_code == 200
        assert "access-control-allow-credentials" not in {k.lower() for k in c.options(
            "/api/health", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"}).headers}

        # no self-service admin accounts; short passwords rejected
        r = c.post("/api/auth/register", json={"name": "Mallory", "email": "mallory@example.com", "password": "Lantern-Orbit-57", "role": "admin"})
        assert r.status_code == 422, r.text
        r = c.post("/api/auth/register", json={"name": "Shorty", "email": "short@example.com", "password": "abc1234", "role": "candidate"})
        assert r.status_code == 422, r.text
        # recruiter self-signup can be switched off (production default)
        config.ALLOW_RECRUITER_SIGNUP = False
        try:
            r = c.post("/api/auth/register", json={"name": "Rec One", "email": "rec.off@example.com", "password": "Lantern-Orbit-57", "role": "recruiter"})
            assert r.status_code == 403, r.text
            assert c.get("/api/health").json()["recruiterSignup"] is False
        finally:
            config.ALLOW_RECRUITER_SIGNUP = True
        # recruiters may change only their own postings
        def rec(email):
            return {"Authorization": "Bearer " + c.post("/api/auth/register", json={
                "name": "Recruiter", "email": email, "password": "Lantern-Orbit-57", "role": "recruiter"}).json()["access_token"]}
        ra, rb = rec("rec.a@example.com"), rec("rec.b@example.com")
        job = {"title": "Data Analyst", "companyName": "Acme Analytics", "level": 1, "minExp": 0, "degrees": [], "skills": ["sql", "excel"],
               "salary": [4, 6], "dept": "Analytics", "location": "Pune", "type": "Full-time", "openings": 1, "desc": "SQL and Excel reporting."}
        r = c.post("/api/jobs/private", headers=ra, json=job)
        assert r.status_code == 201, r.text
        jid = r.json()["job"]["id"]
        assert c.put(f"/api/jobs/private/{jid}", headers=rb, json={"title": "Hijacked"}).status_code == 403
        assert c.delete(f"/api/jobs/private/{jid}", headers=rb).status_code == 403
        assert c.put(f"/api/jobs/private/{jid}", headers=ra, json={"title": "Senior Data Analyst"}).status_code == 200
        assert c.delete(f"/api/jobs/private/{jid}", headers=ra).status_code == 200

        # login throttling: 10 attempts per 15 minutes per email+client
        codes = [c.post("/api/auth/login", json={"email": "ravi.store@example.com", "password": "wrong"}).status_code for _ in range(11)]
        assert codes[:10] == [401] * 10 and codes[10] == 429, codes

        # reset codes: development returns the code; wrong code attempts are limited
        fp = c.post("/api/auth/forgot-password", json={"email": "ravi.store@example.com"}).json()
        code = fp["verificationCode"]
        for _ in range(5):
            assert c.post("/api/auth/reset-password", json={"email": "ravi.store@example.com", "reset_code": "000000" if code != "000000" else "111111", "new_password": "NewPass123"}).status_code == 400
        r = c.post("/api/auth/reset-password", json={"email": "ravi.store@example.com", "reset_code": code, "new_password": "NewPass123"})
        assert r.status_code == 400, "code must be invalid after 5 failed attempts"

        # production behaviour: code is never returned
        from app.routers import auth as auth_router
        auth_router.IS_PRODUCTION = True
        try:
            fp = c.post("/api/auth/forgot-password", json={"email": "ravi.store@example.com"}).json()
            assert "verificationCode" not in fp, fp
        finally:
            auth_router.IS_PRODUCTION = False

        # demo accounts disabled
        from app import security
        auth_router.ENABLE_DEMO_LOGIN = False
        security.ENABLE_DEMO_LOGIN = False
        try:
            assert c.post("/api/auth/demo-login", json={"role": "admin"}).status_code == 404
            assert c.post("/api/auth/login", json={"email": "admin@talentlens.demo", "password": "demo1234"}).status_code == 401
        finally:
            auth_router.ENABLE_DEMO_LOGIN = True
            security.ENABLE_DEMO_LOGIN = True
        tok = c.post("/api/auth/demo-login", json={"role": "admin"}).json()["access_token"]
        security.ENABLE_DEMO_LOGIN = False
        try:
            assert c.get("/api/auth/me", headers={"Authorization": "Bearer " + tok}).status_code == 401  # old demo tokens stop working
        finally:
            security.ENABLE_DEMO_LOGIN = True


if __name__ == "__main__":
    try:
        unit_tests()
        r2_tests()
        api_tests()
    finally:
        engine.dispose()
        _testdb.cleanup(TEST_DB)
    print("ALL_STORAGE_SECURITY_TESTS_PASSED")
