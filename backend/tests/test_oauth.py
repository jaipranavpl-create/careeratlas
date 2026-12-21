"""
Google / GitHub sign-in: initiation, callback, ID-token checks, account linking, takeover
protection, sessions, failure handling, and that password / e-mail-code sign-in still work.

Offline: the providers are mocked at the HTTP boundary (oauth._request) and Google's signing key
is a throwaway RSA key, so signature, audience, issuer, expiry and nonce checks run for real.

    python tests/test_oauth.py
"""
import hashlib
import base64
import logging
import os
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _testdb  # noqa: E402

TEST_DB = _testdb.configure("test_oauth")
SECRET = "test-client-secret-value"
os.environ.update({
    "STORAGE_BACKEND": "local", "LOCAL_UPLOAD_DIR": tempfile.mkdtemp(prefix="ca-oauth-"), "ENABLE_SBERT": "false",
    "ENABLE_SPACY": "false", "EMAIL_BACKEND": "console", "AI_PROVIDER": "mock", "AI_FALLBACK_PROVIDER": "",
    "GOOGLE_CLIENT_ID": "google-client", "GOOGLE_CLIENT_SECRET": SECRET,
    "GOOGLE_REDIRECT_URI": "http://testserver/api/auth/oauth/google/callback",
    "GITHUB_CLIENT_ID": "github-client", "GITHUB_CLIENT_SECRET": SECRET,
    "GITHUB_REDIRECT_URI": "http://testserver/api/auth/oauth/github/callback",
})
os.environ.pop("APP_ENV", None)

import jwt  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import rsa  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import config  # noqa: E402
from app.database import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import AuthCode, OAuthIdentity, User  # noqa: E402
from app.security import create_access_token  # noqa: E402
from app.services import oauth, ratelimit  # noqa: E402
from app.services.observability import OAuthQueryFilter  # noqa: E402

PW = "Lantern-Orbit-57"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
RESULTS: list[tuple[str, bool]] = []
CALLS: list[tuple] = []          # what the backend sent to the "provider"
PROVIDER: dict = {}              # what the "provider" answers


def check(name: str, cond, info="") -> None:
    RESULTS.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  -> {str(info)[:300]}"))


def fake_request(method, url, **kw):
    CALLS.append((method, url, kw))
    if PROVIDER.get("down"):
        raise oauth.OAuthError("provider_error")
    if url in (oauth.GOOGLE_TOKEN_URL, oauth.GITHUB_TOKEN_URL):
        return PROVIDER["token"]
    return PROVIDER["emails" if url.endswith("/emails") else "user"]


oauth._request = fake_request
oauth._google_signing_key = lambda _t: KEY.public_key()


def H(t):
    return {"Authorization": f"Bearer {t}"}


def begin(c, provider, role="candidate"):
    """-> (response, authorization query parameters)"""
    ratelimit.reset_all()
    r = c.post(f"/api/auth/oauth/{provider}/start", json={"role": role})
    q = {k: v[0] for k, v in parse_qs(urlsplit(r.json().get("authorizationUrl", "")).query).items()}
    return r, q


def google_token(real_nonce, real_email, sub, key=KEY, **over):
    claims = {"iss": "https://accounts.google.com", "aud": "google-client", "azp": "google-client", "sub": sub, "email": real_email,
              "email_verified": True, "name": "Gita Rao", "picture": "https://lh3.googleusercontent.com/a/x",
              "iat": int(time.time()), "exp": int(time.time()) + 3600, "nonce": real_nonce, **over}
    return jwt.encode({k: v for k, v in claims.items() if v is not None}, key, algorithm="RS256")


def outcome(r):
    """The app-side result of a callback redirect: ok | linked | <error reason>"""
    u = urlsplit(r.headers.get("location", ""))
    q = parse_qs(u.query)
    if r.status_code != 303 or u.netloc or u.path != "/":
        return f"unexpected {r.status_code} {r.headers.get('location')}"
    return q["reason"][0] if q["oauth"][0] == "error" else q["oauth"][0]


def back(c, provider, q, **params):
    return c.get(f"/api/auth/oauth/{provider}/callback", params={"code": "the-code", "state": q.get("state", ""), **params},
                 follow_redirects=False)


def google(c, address, sub, role="candidate", key=KEY, **over):
    _, q = begin(c, "google", role)
    PROVIDER.clear()
    PROVIDER["token"] = {"access_token": "provider-token", "id_token": google_token(q["nonce"], address, sub, key, **over)}
    return back(c, "google", q)


def github_answers(email, uid, verified=True, **user):
    PROVIDER.clear()
    PROVIDER.update(token={"access_token": "provider-token"}, user={"id": uid, "login": "gita-dev", "name": "Gita Rao",
                    "email": "public@profile.test", "avatar_url": "https://avatars.githubusercontent.com/u/1", **user},
                    emails=[{"email": "second@example.test", "primary": False, "verified": True},
                            {"email": email, "primary": True, "verified": verified}])


def github(c, email, uid, verified=True, role="candidate", **user):
    _, q = begin(c, "github", role)
    github_answers(email, uid, verified, **user)
    return back(c, "github", q)


def exchange(c):
    return c.post("/api/auth/oauth/exchange")


def register(c, email, role="candidate", verified=False):
    ratelimit.reset_all()
    r = c.post("/api/auth/register", json={"name": "Asha Verma", "email": email, "password": PW, "role": role})
    assert r.status_code == 201, r.text
    if verified:
        with SessionLocal() as db:
            db.query(User).filter(User.email == email).update({"email_verified": True})
            db.commit()
    return r.json()["access_token"]


def row(email):
    with SessionLocal() as db:
        u = db.query(User).filter(User.email == email).first()
        return u and {"id": u.id, "role": u.role, "hash": u.password_hash, "name": u.name, "verified": u.email_verified,
                      "providers": sorted(i.provider for i in u.oauth_identities)}


def count(model):
    with SessionLocal() as db:
        return db.query(model).count()


def initiation(c):
    r, q = begin(c, "google")
    u = urlsplit(r.json()["authorizationUrl"])
    check("google start: official endpoint", r.status_code == 200 and f"{u.scheme}://{u.netloc}{u.path}" == oauth.GOOGLE_AUTH_URL, r.text)
    check("google start: OIDC scope, code flow, state, nonce, PKCE",
          q["scope"] == "openid email profile" and q["response_type"] == "code" and len(q["state"]) >= 40
          and len(q["nonce"]) >= 40 and q["code_challenge_method"] == "S256", q)
    check("google start: configured redirect URI", q["redirect_uri"] == config.GOOGLE_REDIRECT_URI, q)
    cookie = r.headers["set-cookie"]
    check("transaction cookie is HttpOnly, Lax, path-scoped, short-lived",
          all(x in cookie for x in ("HttpOnly", "SameSite=lax", "Path=/api/auth/oauth", "Max-Age=600")), cookie)
    check("client secret is not in the response", SECRET not in r.text + str(r.headers))
    r2, q2 = begin(c, "google")
    check("state is new for every attempt", q["state"] != q2["state"])
    r, q = begin(c, "github")
    u = urlsplit(r.json()["authorizationUrl"])
    check("github start: official endpoint, e-mail scope, state, PKCE",
          f"{u.scheme}://{u.netloc}{u.path}" == oauth.GITHUB_AUTH_URL and "user:email" in q["scope"] and len(q["state"]) >= 40
          and q["code_challenge_method"] == "S256" and SECRET not in r.text, r.text)
    check("unknown provider -> 404", c.post("/api/auth/oauth/evil/start", json={}).status_code == 404)
    check("admin role cannot be requested -> 422", c.post("/api/auth/oauth/google/start", json={"role": "admin"}).status_code == 422)
    r = c.post("/api/auth/oauth/google/start", json={}, headers={"host": "192.168.1.5:8000"})
    check("start on a different host is refused with the right address", r.status_code == 409 and "http://testserver" in r.json()["detail"], r.text)
    check("health reports both providers without secrets",
          c.get("/api/health").json()["socialLogin"] == {"google": True, "github": True} and SECRET not in c.get("/api/health").text)

    saved = config.GOOGLE_CLIENT_SECRET
    config.GOOGLE_CLIENT_SECRET = ""
    r = c.post("/api/auth/oauth/google/start", json={})
    check("unconfigured provider -> 503 with a clear message", r.status_code == 503 and "not set up" in r.json()["detail"], r.text)
    check("health shows it as off", c.get("/api/health").json()["socialLogin"]["google"] is False)
    config.GOOGLE_CLIENT_SECRET = saved

    ratelimit.reset_all()
    codes = [c.post("/api/auth/oauth/google/start", json={}).status_code for _ in range(31)]
    check("initiation is rate limited", codes[:30] == [200] * 30 and codes[30] == 429, codes)
    ratelimit.reset_all()
    outs = [outcome(back(c, "google", {"state": "x"})) for _ in range(31)]
    check("callback is rate limited", outs[29] == "invalid_state" and outs[30] == "rate_limited", outs[-3:])


def google_callback(c):
    _, q = begin(c, "google")
    CALLS.clear()
    PROVIDER.clear()
    PROVIDER["token"] = {"access_token": "provider-token", "id_token": google_token(q["nonce"], "Gita@Example.test", "g-1")}
    r = back(c, "google", q)
    check("google callback success", outcome(r) == "ok", r.headers)
    check("no token, code or e-mail in the redirect", not any(x in r.headers["location"] for x in ("token", "the-code", "@")), r.headers["location"])
    sent = CALLS[0][2]["data"]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(sent["code_verifier"].encode()).digest()).rstrip(b"=").decode()
    check("code exchanged on the backend with secret and matching PKCE verifier",
          sent["client_secret"] == SECRET and sent["code"] == "the-code" and challenge == q["code_challenge"])
    ticket = [v for v in r.headers.get_list("set-cookie") if v.startswith("ca_oauth_ticket=")][0]
    check("ticket cookie is HttpOnly, Strict, 2 minutes", all(x in ticket for x in ("HttpOnly", "SameSite=strict", "Max-Age=120")), ticket)
    r = exchange(c)
    body = r.json()
    check("exchange returns the normal session", r.status_code == 200 and body["user"]["email"] == "gita@example.test"
          and body["user"]["role"] == "candidate" and body["user"]["email_verified"] and body["user"]["has_password"] is False, r.text)
    claims = jwt.decode(body["access_token"], config.JWT_SECRET, algorithms=["HS256"])
    check("same JWT format and expiry as password sign-in", claims["typ"] == "access" and claims["sub"] == str(body["user"]["id"])
          and claims["exp"] - claims["iat"] == config.JWT_EXPIRE_HOURS * 3600, claims)
    check("the JWT works on a protected endpoint", c.get("/api/auth/me", headers=H(body["access_token"])).status_code == 200)
    check("ticket is single use", exchange(c).status_code == 401)
    c.cookies.set("ca_oauth_ticket", f"{body['user']['id']}.guess", domain="testserver.local", path="/api/auth/oauth")
    check("a guessed ticket is refused", exchange(c).status_code == 401)
    c.cookies.clear()
    check("new user stored once with the provider id", row("gita@example.test")["providers"] == ["google"])
    with SessionLocal() as db:
        i = db.query(OAuthIdentity).filter(OAuthIdentity.subject == "g-1").one()
        check("picture stored; no provider token stored", i.avatar_url.startswith("https://lh3.") and "provider-token" not in str(vars(i)))

    before = count(User)
    check("second sign-in reuses the account", outcome(google(c, "gita@example.test", "g-1")) == "ok" and count(User) == before)
    check("changed provider e-mail still opens the same account", outcome(google(c, "gita.new@example.test", "g-1")) == "ok"
          and exchange(c).json()["user"]["email"] == "gita@example.test" and count(User) == before)

    now = int(time.time())
    for name, kw, want in (
        ("wrong signature", {"key": OTHER_KEY}, "invalid_token"),
        ("expired", {"iat": now - 7200, "exp": now - 3600}, "invalid_token"),
        ("wrong audience", {"aud": "someone-else"}, "invalid_token"),
        ("wrong authorised party", {"azp": "someone-else"}, "invalid_token"),
        ("wrong issuer", {"iss": "https://evil.example"}, "invalid_token"),
        ("wrong nonce", {"nonce": "replayed"}, "invalid_token"),
        ("missing nonce", {"nonce": None}, "invalid_token"),
        ("unverified e-mail", {"email_verified": False}, "email_unverified"),
        ("missing e-mail", {"email": None}, "email_unverified"),
    ):
        r = google(c, "bad@example.test", "g-bad", **kw)
        check(f"google token rejected: {name}", outcome(r) == want and "ca_oauth_ticket" not in str(r.headers), outcome(r))
    _, q = begin(c, "google")
    PROVIDER["token"] = {"id_token": jwt.encode({"sub": "g-bad", "email": "bad@example.test", "email_verified": True, "nonce": q["nonce"]}, "", algorithm="none")}
    check("google token rejected: unsigned (alg none)", outcome(back(c, "google", q)) == "invalid_token")
    _, q = begin(c, "google")
    PROVIDER["token"] = {"id_token": "garbage"}
    check("google token rejected: malformed", outcome(back(c, "google", q)) == "invalid_token")
    check("no rejected token created an account", row("bad@example.test") is None)

    r = google(c, "noname@example.test", "g-2", name=None, picture="javascript:alert(1)")
    check("missing name and bad picture are handled", outcome(r) == "ok" and row("noname@example.test")["name"] == "Noname", row("noname@example.test"))


def github_callback(c):
    r = github(c, "octo@example.test", 501)
    check("github callback success", outcome(r) == "ok", r.headers)
    api = [x for x in CALLS if x[1].startswith(oauth.GITHUB_API)][-2:]
    check("provider token goes in a header, never a URL", all("provider-token" in x[2]["headers"]["Authorization"] and "?" not in x[1] for x in api))
    u = exchange(c).json()["user"]
    check("verified primary e-mail is used, not the public profile e-mail", u["email"] == "octo@example.test", u)
    before = count(User)
    check("unverified github e-mail refused", outcome(github(c, "unv@example.test", 502, verified=False)) == "email_unverified")
    _, q = begin(c, "github")
    github_answers("x@example.test", 503)
    PROVIDER["emails"] = []
    check("missing github e-mail refused", outcome(back(c, "github", q)) == "email_unverified")
    check("neither created an account", count(User) == before)
    check("missing github name falls back to the login", outcome(github(c, "nn@example.test", 504, name=None)) == "ok" and row("nn@example.test")["name"] == "gita-dev")

    for name, state in (("wrong", "attacker-state"), ("missing", "")):
        _, q = begin(c, "github")
        github_answers("victim@example.test", 505)
        CALLS.clear()
        r = back(c, "github", {"state": state})
        check(f"github {name} state refused before any provider call", outcome(r) == "invalid_state" and not CALLS, outcome(r))
    _, q = begin(c, "github")
    c.cookies.clear()
    check("callback in another browser (no cookie) refused", outcome(back(c, "github", q)) == "invalid_state")
    _, q = begin(c, "google")
    check("google state is not accepted by the github callback", outcome(back(c, "github", q)) == "invalid_state")
    _, q = begin(c, "github")
    github_answers("replay@example.test", 506)
    check("state works once", outcome(back(c, "github", q)) == "ok" and outcome(back(c, "github", q)) == "invalid_state")
    c.cookies.clear()
    old = oauth.TX_TTL_SECONDS
    oauth.TX_TTL_SECONDS = -5
    expired = oauth.begin("github")[1]
    oauth.TX_TTL_SECONDS = old
    c.cookies.set("ca_oauth_tx", expired, domain="testserver.local", path="/api/auth/oauth")
    check("expired attempt refused", outcome(back(c, "github", {"state": "x"})) == "expired")
    c.cookies.clear()


def failures(c):
    for p in oauth.PROVIDERS:
        _, q = begin(c, p)
        CALLS.clear()
        r = c.get(f"/api/auth/oauth/{p}/callback", params={"error": "access_denied", "state": q["state"]}, follow_redirects=False)
        check(f"{p}: cancelled by the user", outcome(r) == "cancelled" and not CALLS, outcome(r))
        _, q = begin(c, p)
        r = c.get(f"/api/auth/oauth/{p}/callback", params={"error": "<script>", "error_description": "secret-detail", "state": q["state"]}, follow_redirects=False)
        check(f"{p}: provider error text is not echoed", outcome(r) == "provider_error" and "script" not in str(r.headers) and "secret-detail" not in str(r.headers))
        _, q = begin(c, p)
        PROVIDER.clear()
        PROVIDER["down"] = True
        check(f"{p}: provider unavailable", outcome(back(c, p, q)) == "provider_error")
        _, q = begin(c, p)
        PROVIDER.clear()
        PROVIDER["token"] = {"error": "bad_verification_code"}
        check(f"{p}: refused code", outcome(back(c, p, q)) == "invalid_token")
    _, q = begin(c, "github")
    PROVIDER.clear()  # KeyError inside the callback
    r = back(c, "github", q)
    check("unexpected failure lands in the app without details", outcome(r) == "server_error" and r.text == "", r.text)
    check("callback without parameters", outcome(c.get("/api/auth/oauth/google/callback", follow_redirects=False)) == "invalid_state")


def linking(c):
    register(c, "link@example.test", role="recruiter", verified=True)
    before = row("link@example.test")
    users = count(User)
    check("verified account: google links by verified e-mail", outcome(google(c, "LINK@example.test", "g-link")) == "ok")
    u = exchange(c).json()["user"]
    check("verified account: github links to the same account", outcome(github(c, "link@example.test", 601)) == "ok" and exchange(c).json()["user"]["id"] == u["id"])
    after = row("link@example.test")
    check("linking keeps id, role, name and password", all(before[k] == after[k] for k in ("id", "role", "name", "hash")) and u["role"] == "recruiter", after)
    check("both providers on one account, no duplicate user", after["providers"] == ["github", "google"] and count(User) == users)
    ratelimit.reset_all()
    check("password still works after linking", c.post("/api/auth/login", json={"email": "link@example.test", "password": PW}).status_code == 200)

    # pre-registration takeover: an attacker registers the victim's address first
    evil = register(c, "victim@example.test")
    check("unverified account is not linked automatically", outcome(google(c, "victim@example.test", "g-victim")) == "verify_first"
          and row("victim@example.test")["providers"] == [])
    r = c.post("/api/auth/oauth/github/link", headers=H(evil))
    q = {k: v[0] for k, v in parse_qs(urlsplit(r.json()["authorizationUrl"]).query).items()}
    github_answers("attacker@example.test", 666)
    check("unverified account cannot collect a sign-in with another e-mail", outcome(back(c, "github", q)) == "verify_first")
    with SessionLocal() as db:  # e.g. linked while verified, then the e-mail was changed to the victim's
        db.add(OAuthIdentity(user_id=row("victim@example.test")["id"], provider="github", subject="666", email="attacker@example.test"))
        db.commit()
    ratelimit.reset_all()
    code = c.post("/api/auth/forgot-password", json={"email": "victim@example.test"}).json()["verificationCode"]
    r = c.post("/api/auth/reset-password", json={"email": "victim@example.test", "reset_code": code, "new_password": "Harbour-Kite-83"})
    check("owner's reset removes the attacker's connected account", r.status_code == 200 and row("victim@example.test")["providers"] == [], r.text)
    check("after proving the mailbox, google links", outcome(google(c, "victim@example.test", "g-victim")) == "ok")

    with SessionLocal() as db:
        db.query(User).filter(User.email == "link@example.test").update({"is_active": False})
        db.commit()
    check("deactivated account cannot sign in socially", outcome(google(c, "link@example.test", "g-link")) == "inactive")
    check("reserved demo address refused", outcome(google(c, "admin@talentlens.demo", "g-demo")) == "email_not_allowed")

    # admin: never linked silently, but works after an explicit connect
    tok = register(c, "boss@example.test", verified=True)
    with SessionLocal() as db:
        db.query(User).filter(User.email == "boss@example.test").update({"role": "admin"})
        db.commit()
    check("admin account is not linked by e-mail alone", outcome(google(c, "boss@example.test", "g-boss")) == "link_from_settings")
    ratelimit.reset_all()

    def connect(token, provider="google"):
        r = c.post(f"/api/auth/oauth/{provider}/link", headers=H(token))
        assert r.status_code == 200, r.text
        return {k: v[0] for k, v in parse_qs(urlsplit(r.json()["authorizationUrl"]).query).items()}

    q = connect(tok)
    PROVIDER.clear()
    PROVIDER["token"] = {"id_token": google_token(q["nonce"], "boss.private@example.test", "g-boss")}
    r = back(c, "google", q)
    check("signed-in admin connects google explicitly", outcome(r) == "linked" and "ca_oauth_ticket" not in str(r.headers), outcome(r))
    check("admin then signs in with google and keeps the admin role", outcome(google(c, "boss.private@example.test", "g-boss")) == "ok"
          and exchange(c).json()["user"]["role"] == "admin")

    q = connect(tok, "github")
    github_answers("nn@example.test", 504)
    check("a provider account of another user cannot be connected", outcome(back(c, "github", q)) == "already_linked")
    q = connect(tok)
    PROVIDER.clear()
    PROVIDER["token"] = {"id_token": google_token(q["nonce"], "second@example.test", "g-second")}
    check("a second google account is refused", outcome(back(c, "google", q)) == "provider_in_use")
    q = connect(tok, "github")
    c.post("/api/auth/logout", headers=H(tok))
    github_answers("boss@example.test", 700)
    check("connect fails if the session ended meanwhile", outcome(back(c, "github", q)) == "session_ended")
    check("connect needs a session", c.post("/api/auth/oauth/google/link").status_code == 401)

    fresh = register(c, "own@example.test")
    q = connect(fresh)
    PROVIDER.clear()
    PROVIDER["token"] = {"id_token": google_token(q["nonce"], "own@example.test", "g-own")}
    check("connecting the account's own address verifies it", outcome(back(c, "google", q)) == "linked" and row("own@example.test")["verified"])
    r = c.get("/api/auth/oauth/identities", headers=H(fresh)).json()
    check("connected accounts are listed without provider ids", [i["provider"] for i in r["identities"]] == ["google"] and "g-own" not in str(r), r)
    check("disconnect works when a password exists", c.delete("/api/auth/oauth/google", headers=H(fresh)).status_code == 200 and row("own@example.test")["providers"] == [])

    real = time.time
    with SessionLocal() as db:
        u = db.query(User).filter(User.email == "own@example.test").first()
        stale = jwt.decode(create_access_token(u), config.JWT_SECRET, algorithms=["HS256"])
        u.created_at = u.created_at.replace(year=2020)
        db.commit()
    stale["iat"] = int(real()) - 3600
    old = jwt.encode(stale, config.JWT_SECRET, algorithm="HS256")
    check("an old token cannot connect a provider", c.post("/api/auth/oauth/google/link", headers=H(old)).status_code == 403
          and c.get("/api/auth/me", headers=H(old)).status_code == 200)


def roles_and_passwordless(c):
    check("recruiter sign-up through github", outcome(github(c, "rec@example.test", 801, role="recruiter")) == "ok" and exchange(c).json()["user"]["role"] == "recruiter")
    check("existing role wins over the requested one", outcome(github(c, "octo@example.test", 501, role="recruiter")) == "ok" and exchange(c).json()["user"]["role"] == "candidate")
    config.ALLOW_RECRUITER_SIGNUP = False
    check("recruiter sign-up refused when disabled", c.post("/api/auth/oauth/github/start", json={"role": "recruiter"}).status_code == 403)
    config.ALLOW_RECRUITER_SIGNUP = True

    google(c, "nopass@example.test", "g-np")
    tok = exchange(c).json()["access_token"]
    ratelimit.reset_all()
    r1 = c.post("/api/auth/login", json={"email": "nopass@example.test", "password": "!oauth"})
    r2 = c.post("/api/auth/login", json={"email": "nobody@example.test", "password": "!oauth"})
    check("no password sign-in for a social-only account, same answer as unknown", r1.status_code == r2.status_code == 401 and r1.json() == r2.json())
    check("the only sign-in method cannot be removed", c.delete("/api/auth/oauth/google", headers=H(tok)).status_code == 400)
    with SessionLocal() as db:
        u = db.query(User).filter(User.email == "nopass@example.test").first()
        u.created_at = u.created_at.replace(year=2020)
        db.commit()
    claims = jwt.decode(tok, config.JWT_SECRET, algorithms=["HS256"])
    old = jwt.encode({**claims, "iat": claims["iat"] - 3600}, config.JWT_SECRET, algorithm="HS256")
    check("old token cannot set a password, change e-mail or delete the account",
          c.post("/api/auth/change-password", headers=H(old), json={"new_password": PW}).status_code == 403
          and c.put("/api/auth/account", headers=H(old), json={"email": "z@example.test"}).status_code == 403
          and c.request("DELETE", "/api/auth/account", headers=H(old), json={"confirm": "DELETE"}).status_code == 403)
    r = c.post("/api/auth/change-password", headers=H(tok), json={"new_password": PW})
    check("recent sign-in can set a first password", r.status_code == 200, r.text)
    tok = r.json()["access_token"]
    check("then password sign-in works", c.post("/api/auth/login", json={"email": "nopass@example.test", "password": PW}).status_code == 200)
    check("and the password is required from then on", c.request("DELETE", "/api/auth/account", headers=H(tok), json={"confirm": "DELETE"}).status_code == 400)
    ids = count(OAuthIdentity)
    r = c.request("DELETE", "/api/auth/account", headers=H(tok), json={"confirm": "DELETE", "current_password": PW})
    check("account deletion removes the provider link", r.status_code == 200 and count(OAuthIdentity) == ids - 1, r.text)
    google(c, "gone@example.test", "g-gone")
    tok = exchange(c).json()["access_token"]
    check("social-only account can be deleted after a recent sign-in", c.request("DELETE", "/api/auth/account", headers=H(tok), json={"confirm": "DELETE"}).status_code == 200)


def regressions(c):
    tok = register(c, "classic@example.test")
    check("password registration", bool(tok) and c.get("/api/auth/me", headers=H(tok)).json()["has_password"] is True)
    check("password sign-in", c.post("/api/auth/login", json={"email": "classic@example.test", "password": PW}).status_code == 200)
    check("wrong password refused", c.post("/api/auth/login", json={"email": "classic@example.test", "password": "nope-nope"}).status_code == 401)
    code = c.post("/api/auth/verify-email/request", headers=H(tok)).json()["verificationCode"]
    check("e-mail code is still 6 digits and verifies", len(code) == 6 and code.isdigit()
          and c.post("/api/auth/verify-email/confirm", headers=H(tok), json={"code": code}).json()["verified"] is True)
    code = c.post("/api/auth/forgot-password", json={"email": "classic@example.test"}).json()["verificationCode"]
    r = c.post("/api/auth/reset-password", json={"email": "classic@example.test", "reset_code": code, "new_password": "Harbour-Kite-83"})
    check("e-mail code password reset", r.status_code == 200 and c.post("/api/auth/login", json={"email": "classic@example.test", "password": "Harbour-Kite-83"}).status_code == 200, r.text)
    for role in ("candidate", "recruiter", "admin"):
        check(f"demo {role} sign-in keeps its role", c.post("/api/auth/demo-login", json={"role": role}).json()["user"]["role"] == role)
    with SessionLocal() as db:
        check("tickets are stored hashed", all(len(x.code_hash) == 64 for x in db.query(AuthCode).filter(AuthCode.purpose == "oauth_ticket")))


def configuration():
    ok = "https://careeratlas.example/api/auth/oauth/google/callback"
    bad = ("http://careeratlas.example/api/auth/oauth/google/callback", "https://u:p@careeratlas.example/api/auth/oauth/google/callback",
           ok + "?next=x", ok + "#x", ok + "/", "https://careeratlas.example/api/auth/oauth/github/callback", "javascript:alert(1)", "https://x:bad/")
    config.IS_PRODUCTION = True
    try:
        check("production redirect URI: exact https path only", config.oauth_redirect_problem("google", ok) == ""
              and all(config.oauth_redirect_problem("google", u) for u in bad), [u for u in bad if not config.oauth_redirect_problem("google", u)])
        problems = " ".join(config.production_problems())
        check("production refuses http redirect URIs at start-up", "GOOGLE_REDIRECT_URI" in problems and "GITHUB_REDIRECT_URI" in problems and SECRET not in problems)
        with_secret = config.GITHUB_CLIENT_SECRET
        config.GITHUB_CLIENT_SECRET = ""
        check("production refuses a half-configured provider", "must be set together" in " ".join(config.production_problems()))
        config.GITHUB_CLIENT_SECRET = with_secret
        saved, config.GOOGLE_REDIRECT_URI = config.GOOGLE_REDIRECT_URI, "https://testserver/api/auth/oauth/google/callback"
        c = TestClient(app, base_url="https://testserver")  # no lifespan: only the cookie flags matter
        r, _ = begin(c, "google")
        check("cookies are Secure over https", r.status_code == 200 and "Secure" in r.headers["set-cookie"], r.text)
        config.GOOGLE_REDIRECT_URI = saved
    finally:
        config.IS_PRODUCTION = False


def main() -> int:
    records: list[str] = []

    class Capture(logging.Handler):
        def emit(self, record):
            records.append(record.getMessage())

    logging.getLogger().addHandler(Capture())
    logging.getLogger("careeratlas").setLevel("DEBUG")
    try:
        with TestClient(app) as c:
            for part in (initiation, google_callback, github_callback, failures, linking, roles_and_passwordless, regressions):
                c.cookies.clear()
                part(c)
            configuration()
        text = "\n".join(r for r in records if not r.startswith("HTTP Request:"))  # test client's own log
        check("logs hold no code, provider token, secret or state", records and not any(x in text for x in ("the-code", "provider-token", SECRET, "state=")))
        rec = logging.LogRecord("uvicorn.access", 20, "", 0, '%s - "%s %s HTTP/%s" %d', ("1.2.3.4:5", "GET", "/api/auth/oauth/github/callback?code=abc&state=s", "1.1", 303), None)
        OAuthQueryFilter().filter(rec)
        check("uvicorn access log hides the callback query", "abc" not in rec.getMessage() and "callback?[redacted]" in rec.getMessage(), rec.getMessage())
        check("the filter is installed", any(isinstance(f, OAuthQueryFilter) for f in logging.getLogger("uvicorn.access").filters))
    finally:
        engine.dispose()
        _testdb.cleanup(TEST_DB)
    failed = [n for n, ok in RESULTS if not ok]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} checks passed")
    if failed:
        print("FAILED:", *failed, sep="\n  ")
        return 1
    print("ALL_OAUTH_TESTS_PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
