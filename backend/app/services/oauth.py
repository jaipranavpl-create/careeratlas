"""
Google (OpenID Connect) and GitHub (OAuth 2.0) sign-in: the provider side only.

This module talks to the providers and returns a VerifiedIdentity; deciding which CareerAtlas
account that identity may use lives in routers/oauth.py. Nothing here comes from the browser
except the one-time authorization code and the state, both checked server-side.

* Authorization Code flow with PKCE (S256), state, and a nonce for Google's ID token.
* The per-attempt secrets travel in one short-lived, signed, HttpOnly cookie, so a callback is
  accepted only in the browser that started it.
* Provider access tokens are used once to read the identity and are never stored or logged.
  Log lines carry the exception type or HTTP status only.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import re
import secrets
import time
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlencode, urlsplit

import jwt
import requests

from .. import config

log = logging.getLogger("careeratlas.oauth")

PROVIDERS = ("google", "github")
LABELS = {"google": "Google", "github": "GitHub"}
TX_TTL_SECONDS = 10 * 60
HTTP_TIMEOUT = 10

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ("https://accounts.google.com", "accounts.google.com")
GITHUB_AUTH_URL = "https://github.com/login/oauth/authorize"
GITHUB_TOKEN_URL = "https://github.com/login/oauth/access_token"
GITHUB_API = "https://api.github.com"

_jwks = jwt.PyJWKClient(GOOGLE_JWKS_URL, cache_keys=True, timeout=HTTP_TIMEOUT)


class OAuthError(Exception):
    """`code` is a fixed identifier the frontend maps to a message; never provider text."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class ProviderSettings:
    client_id: str
    client_secret: str
    redirect_uri: str


@dataclass(frozen=True)
class VerifiedIdentity:
    provider: str
    subject: str        # stable provider user id; e-mail addresses and logins can change
    email: str          # verified by the provider, lower-cased
    name: str
    avatar_url: str = ""


def settings(provider: str) -> Optional[ProviderSettings]:
    """The provider's settings, or None when it is not (correctly) configured."""
    cid, secret, uri = config.oauth_settings(provider)
    if not (cid and secret and uri) or config.oauth_redirect_problem(provider, uri):
        return None
    return ProviderSettings(cid, secret, uri)


def enabled(provider: str) -> bool:
    return settings(provider) is not None


# ---- per-attempt transaction (signed cookie) ----------------------------------------------------

def _tx_key() -> bytes:
    # A separate key: a transaction can never be replayed as an access token, or the reverse
    return hmac.new(config.JWT_SECRET.encode(), b"careeratlas-oauth-transaction", hashlib.sha256).digest()


def seal_tx(data: dict) -> str:
    return jwt.encode({**data, "exp": int(time.time()) + TX_TTL_SECONDS}, _tx_key(), algorithm="HS256")


def open_tx(cookie: Optional[str], provider: str, state: Optional[str]) -> dict:
    """The transaction belonging to this browser, provider and state; otherwise OAuthError."""
    if not cookie or not state:
        raise OAuthError("invalid_state")
    try:
        tx = jwt.decode(cookie, _tx_key(), algorithms=["HS256"], options={"require": ["exp"]})
    except jwt.ExpiredSignatureError:
        raise OAuthError("expired")
    except jwt.PyJWTError:
        raise OAuthError("invalid_state")
    if tx.get("provider") != provider or not hmac.compare_digest(str(tx.get("state", "")).encode(), state.encode()):
        raise OAuthError("invalid_state")
    return tx


def begin(provider: str, **extra) -> tuple[str, str]:
    """Start an attempt -> (authorization URL, transaction cookie value)."""
    s = settings(provider)
    if not s:
        raise OAuthError("not_configured")
    state, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(3))
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    params = {"client_id": s.client_id, "redirect_uri": s.redirect_uri, "state": state,
              "code_challenge": challenge, "code_challenge_method": "S256", "prompt": "select_account"}
    if provider == "google":
        params.update(response_type="code", scope="openid email profile", nonce=nonce)
        base = GOOGLE_AUTH_URL
    else:
        params.update(scope="read:user user:email")
        base = GITHUB_AUTH_URL
    tx = {"provider": provider, "state": state, "nonce": nonce, "verifier": verifier, **extra}
    return f"{base}?{urlencode(params)}", seal_tx(tx)


# ---- provider calls -----------------------------------------------------------------------------

def _request(method: str, url: str, **kw):
    """One JSON call to a fixed provider URL. The body and URL are never logged."""
    try:
        r = requests.request(method, url, timeout=HTTP_TIMEOUT, allow_redirects=False, **kw)
    except requests.RequestException as exc:
        log.warning("oauth provider unreachable (%s)", type(exc).__name__)
        raise OAuthError("provider_error")
    if r.status_code != 200:
        log.warning("oauth provider answered %s", r.status_code)
        raise OAuthError("provider_error")
    try:
        return r.json()
    except ValueError:
        raise OAuthError("provider_error")


def _google_signing_key(id_token: str):
    return _jwks.get_signing_key_from_jwt(id_token).key


def verify_google_id_token(id_token: str, client_id: str, nonce: str) -> dict:
    """Signature (Google's published keys), issuer, audience, expiry and nonce. Raises OAuthError."""
    try:
        claims = jwt.decode(id_token, _google_signing_key(id_token), algorithms=["RS256"], audience=client_id,
                            leeway=30, options={"require": ["exp", "iat", "aud", "iss", "sub"]})
    except jwt.PyJWKClientConnectionError:
        log.warning("google signing keys unreachable")
        raise OAuthError("provider_error")
    except jwt.PyJWTError as exc:
        log.warning("google id token rejected (%s)", type(exc).__name__)
        raise OAuthError("invalid_token")
    if claims["iss"] not in GOOGLE_ISSUERS or claims.get("azp", client_id) != client_id:
        log.warning("google id token rejected (issuer or authorised party)")
        raise OAuthError("invalid_token")
    if not nonce or not hmac.compare_digest(str(claims.get("nonce", "")).encode(), nonce.encode()):
        log.warning("google id token rejected (nonce)")
        raise OAuthError("invalid_token")
    return claims


def clean_name(raw, email: str) -> str:
    """A name that fits users.name, whatever the provider sent (or did not send)."""
    for candidate in (raw, re.sub(r"[._+-]+", " ", email.split("@")[0]).title()):
        name = " ".join("".join(ch if ch.isprintable() else " " for ch in str(candidate or "")).split())[:120].strip()
        if len(name) >= 2:
            return name
    return "CareerAtlas user"


def _clean_avatar(url, host_suffix: str) -> str:
    try:
        p = urlsplit(str(url or ""))
        ok = p.scheme == "https" and (p.hostname or "").endswith(host_suffix) and len(str(url)) <= 500
    except ValueError:
        ok = False
    return str(url) if ok else ""


def _google_identity(s: ProviderSettings, code: str, tx: dict) -> VerifiedIdentity:
    tokens = _request("POST", GOOGLE_TOKEN_URL, data={
        "grant_type": "authorization_code", "code": code, "client_id": s.client_id,
        "client_secret": s.client_secret, "redirect_uri": s.redirect_uri, "code_verifier": tx["verifier"]})
    id_token = tokens.get("id_token") if isinstance(tokens, dict) else None
    if not isinstance(id_token, str) or not id_token:
        raise OAuthError("invalid_token")
    c = verify_google_id_token(id_token, s.client_id, tx["nonce"])
    email = str(c.get("email") or "").strip().lower()
    if not email or c.get("email_verified") not in (True, "true"):
        raise OAuthError("email_unverified")
    return VerifiedIdentity("google", str(c["sub"]), email, clean_name(c.get("name"), email),
                            _clean_avatar(c.get("picture"), ".googleusercontent.com"))


def _github_identity(s: ProviderSettings, code: str, tx: dict) -> VerifiedIdentity:
    tokens = _request("POST", GITHUB_TOKEN_URL, headers={"Accept": "application/json"}, data={
        "client_id": s.client_id, "client_secret": s.client_secret, "code": code,
        "redirect_uri": s.redirect_uri, "code_verifier": tx["verifier"]})
    # GitHub reports a bad code as HTTP 200 with an "error" field
    token = tokens.get("access_token") if isinstance(tokens, dict) else None
    if not isinstance(token, str) or not token:
        log.warning("github refused the authorization code")
        raise OAuthError("invalid_token")
    headers = {"Accept": "application/vnd.github+json", "Authorization": f"Bearer {token}",
               "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "CareerAtlas"}
    user = _request("GET", f"{GITHUB_API}/user", headers=headers)
    if not isinstance(user, dict) or not isinstance(user.get("id"), int):
        raise OAuthError("provider_error")
    # The public profile e-mail carries no verification flag, so only /user/emails is trusted
    emails = _request("GET", f"{GITHUB_API}/user/emails", headers=headers)
    email = next((str(e.get("email") or "").strip().lower() for e in (emails if isinstance(emails, list) else [])
                  if isinstance(e, dict) and e.get("primary") is True and e.get("verified") is True), "")
    if not email:
        raise OAuthError("email_unverified")
    return VerifiedIdentity("github", str(user["id"]), email, clean_name(user.get("name") or user.get("login"), email),
                            _clean_avatar(user.get("avatar_url"), ".githubusercontent.com"))


def fetch_identity(provider: str, code: str, tx: dict) -> VerifiedIdentity:
    s = settings(provider)
    if not s:
        raise OAuthError("not_configured")
    return (_google_identity if provider == "google" else _github_identity)(s, code, tx)
