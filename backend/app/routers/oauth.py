"""
Google / GitHub sign-in endpoints. They end in the SAME session as password sign-in
(routers/auth._auth_payload); there is no second token type or session store.

    POST /start     -> provider URL + signed transaction cookie
    GET  /callback  -> validates, finds/creates/links the user, sets a one-time ticket cookie,
                       redirects to the app
    POST /exchange  -> the app swaps the ticket for the normal access token, so a token never
                       appears in a URL, browser history or access log
"""
import logging
import secrets
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urlencode, urlsplit

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import config
from ..database import get_db
from ..models import OAuthIdentity, User, UserPreference
from ..schemas import AuthResponse, OAuthStartRequest, normalize_email
from ..security import UNUSABLE_PASSWORD, get_current_user, has_usable_password, is_demo_account, recent_sign_in
from ..services import mailer, oauth, ratelimit
from ..services.oauth import LABELS, OAuthError, VerifiedIdentity
from .auth import _auth_payload, _check_code, _issue_code

log = logging.getLogger("careeratlas.oauth")

router = APIRouter(prefix="/api/auth/oauth", tags=["Social sign-in"])

COOKIE_PATH = "/api/auth/oauth"
TX_COOKIE = "ca_oauth_tx"
TICKET_COOKIE = "ca_oauth_ticket"
TICKET_TTL_SECONDS = 120


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _secure(provider: str) -> bool:
    s = oauth.settings(provider)
    return config.IS_PRODUCTION or bool(s and s.redirect_uri.startswith("https://"))


def _known(provider: str) -> str:
    if provider not in oauth.PROVIDERS:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown sign-in provider")
    return provider


def _begin(request: Request, provider: str, **extra) -> JSONResponse:
    ratelimit.hit("oauth-start:ip", ratelimit.client_ip(request), 30, 600, "Too many sign-in attempts. Try again in a few minutes.")
    s = oauth.settings(_known(provider))
    if not s:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                            detail=f"{LABELS[provider]} sign-in is not set up on this server yet.")
    # The transaction cookie belongs to the host the visitor is on; the provider always returns to
    # the configured host. If they differ the callback could never succeed, so say so now.
    want = urlsplit(s.redirect_uri)
    default = 443 if want.scheme == "https" else 80
    try:
        here = urlsplit("//" + request.headers.get("host", ""))
        same = (here.hostname, here.port or default) == (want.hostname, want.port or default)
    except ValueError:
        same = False
    if not same:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail=f"{LABELS[provider]} sign-in works only at {want.scheme}://{want.netloc} - open the site there and try again.")
    url, tx = oauth.begin(provider, **extra)
    resp = JSONResponse({"authorizationUrl": url})
    # Lax: the provider's redirect back is a cross-site top-level GET, which Strict would drop
    resp.set_cookie(TX_COOKIE, tx, max_age=oauth.TX_TTL_SECONDS, path=COOKIE_PATH, httponly=True,
                    secure=_secure(provider), samesite="lax")
    return resp


@router.post("/{provider}/start")
def start(provider: str, payload: OAuthStartRequest, request: Request):
    """Begin sign-in / sign-up. `role` only matters if this turns out to be a new account."""
    if payload.role == "recruiter" and not config.ALLOW_RECRUITER_SIGNUP:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Recruiter accounts are created by an administrator on this server. Register as a candidate or contact the site admin.")
    return _begin(request, provider, role=payload.role)


@router.post("/{provider}/link")
def link(provider: str, request: Request, user: User = Depends(get_current_user), recent: bool = Depends(recent_sign_in)):
    """Connect a provider to the signed-in account."""
    if is_demo_account(user.email):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Demo accounts cannot be connected to Google or GitHub")
    if not recent:
        # a stolen token must not be enough to add a permanent way into the account
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="For your security, sign out and sign in again, then connect within 15 minutes.")
    return _begin(request, provider, link_uid=user.id, link_ver=int(user.token_version or 0))


# ---- which account may this identity use? -------------------------------------------------------

def _by_identity(db: Session, ident: VerifiedIdentity) -> Optional[OAuthIdentity]:
    return db.query(OAuthIdentity).filter(OAuthIdentity.provider == ident.provider,
                                          OAuthIdentity.subject == ident.subject).first()


def _attach(db: Session, user: User, ident: VerifiedIdentity) -> None:
    db.add(OAuthIdentity(user_id=user.id, provider=ident.provider, subject=ident.subject,
                         email=ident.email, avatar_url=ident.avatar_url, last_login_at=_now()))


def _notify_linked(background: BackgroundTasks, user: User, provider: str) -> None:
    label = LABELS[provider]
    background.add_task(mailer.send, user.email, f"{label} sign-in was connected to your CareerAtlas account",
                        f"Hello {user.name},\n\n{label} can now be used to sign in to your CareerAtlas account. If this was "
                        "not you, reset your password, disconnect it under Settings and contact the site administrator.",
                        kind="oauth_linked", user_id=user.id)


def _usable(user: User) -> User:
    if not user.is_active:
        raise OAuthError("inactive")
    if is_demo_account(user.email):
        raise OAuthError("email_not_allowed")
    return user


def _sign_in(db: Session, ident: VerifiedIdentity, role: str, request: Request, background: BackgroundTasks) -> User:
    row = _by_identity(db, ident)
    if row:  # the provider's stable id decides, even if the e-mail address changed since
        user = _usable(row.user)
        row.last_login_at, row.email, row.avatar_url = _now(), ident.email, ident.avatar_url
        db.commit()
        return user

    try:
        email = normalize_email(ident.email)
    except ValueError:
        raise OAuthError("email_not_allowed")
    if is_demo_account(email):
        raise OAuthError("email_not_allowed")

    user = db.query(User).filter(User.email == email).first()
    if user:
        _usable(user)
        if not user.email_verified:
            # Someone may have registered this address without owning it and still know the
            # password; linking would let the real owner fill an account an attacker can open.
            raise OAuthError("verify_first")
        if user.role == "admin" or any(i.provider == ident.provider for i in user.oauth_identities):
            raise OAuthError("link_from_settings")
        _attach(db, user, ident)
        db.commit()
        _notify_linked(background, user, ident.provider)
        return user

    ratelimit.hit("register", ratelimit.client_ip(request), 10, 3600)  # shared with e-mail sign-up
    if role != "recruiter" or not config.ALLOW_RECRUITER_SIGNUP:
        role = "candidate"
    user = User(name=ident.name, email=email, password_hash=UNUSABLE_PASSWORD, role=role, is_active=True,
                email_verified=True, email_verified_at=_now())
    db.add(user)
    db.flush()
    db.add(UserPreference(user_id=user.id))
    _attach(db, user, ident)
    db.commit()
    return user


def _link(db: Session, ident: VerifiedIdentity, tx: dict, background: BackgroundTasks) -> None:
    user = db.query(User).filter(User.id == tx["link_uid"]).first()
    if not user or int(user.token_version or 0) != tx.get("link_ver"):
        raise OAuthError("session_ended")
    _usable(user)
    row = _by_identity(db, ident)
    if row:
        if row.user_id != user.id:
            raise OAuthError("already_linked")
        return
    if any(i.provider == ident.provider for i in user.oauth_identities):
        raise OAuthError("provider_in_use")
    if not user.email_verified:
        if ident.email != user.email:
            # otherwise an address the account holder never proved could collect sign-in methods
            raise OAuthError("verify_first")
        user.email_verified, user.email_verified_at = True, _now()
    _attach(db, user, ident)
    db.commit()
    _notify_linked(background, user, ident.provider)


def _return_to_app(provider: str, *, error: str = "", linked: bool = False) -> RedirectResponse:
    q = {"oauth": "error" if error else "linked" if linked else "ok", "provider": provider}
    if error:
        q["reason"] = error
    # Always this fixed, relative target: nothing from the request can choose where we redirect
    resp = RedirectResponse(f"/?{urlencode(q)}", status_code=status.HTTP_303_SEE_OTHER)
    resp.delete_cookie(TX_COOKIE, path=COOKIE_PATH, httponly=True, secure=_secure(provider), samesite="lax")
    resp.headers["Referrer-Policy"] = "no-referrer"
    return resp


@router.get("/{provider}/callback")
def callback(provider: str, request: Request, background: BackgroundTasks, db: Session = Depends(get_db),
             code: Optional[str] = None, state: Optional[str] = None, error: Optional[str] = None):
    _known(provider)
    try:
        ratelimit.hit("oauth-callback:ip", ratelimit.client_ip(request), 30, 600)
        tx = oauth.open_tx(request.cookies.get(TX_COOKIE), provider, state)
        if error:
            raise OAuthError("cancelled" if error == "access_denied" else "provider_error")
        if not code or len(code) > 2048:
            raise OAuthError("provider_error")
        ident = oauth.fetch_identity(provider, code, tx)
        for attempt in (1, 2):
            try:
                if "link_uid" in tx:
                    _link(db, ident, tx, background)
                    return _return_to_app(provider, linked=True)
                user = _sign_in(db, ident, tx.get("role", "candidate"), request, background)
                break
            except IntegrityError:
                db.rollback()  # a concurrent request created the same user/link: look again once
                if attempt == 2:
                    raise
        resp = _return_to_app(provider)
        ticket = _issue_code(db, user, "oauth_ticket", TICKET_TTL_SECONDS, code=secrets.token_urlsafe(32))
        resp.set_cookie(TICKET_COOKIE, f"{user.id}.{ticket}", max_age=TICKET_TTL_SECONDS, path=COOKIE_PATH,
                        httponly=True, secure=_secure(provider), samesite="strict")
        return resp
    except OAuthError as exc:
        reason = exc.code
    except HTTPException as exc:
        reason = "rate_limited" if exc.status_code == 429 else "server_error"
    except Exception as exc:  # a browser navigation: always land back in the app, never on raw JSON
        db.rollback()
        log.error("%s callback failed (%s)", provider, type(exc).__name__)
        reason = "server_error"
    log.info("%s sign-in not completed: %s", provider, reason)
    return _return_to_app(provider, error=reason)


@router.post("/exchange", response_model=AuthResponse)
def exchange(request: Request, db: Session = Depends(get_db)):
    """Swap the one-time ticket cookie (2 minutes, single use) for the normal session."""
    ratelimit.hit("oauth-exchange:ip", ratelimit.client_ip(request), 60, 600)
    uid, _, ticket = (request.cookies.get(TICKET_COOKIE) or "").partition(".")
    user = db.query(User).filter(User.id == int(uid)).first() if uid.isascii() and uid.isdigit() and len(uid) < 10 else None
    if not user or not user.is_active or _check_code(db, user, "oauth_ticket", ticket)[0] != "ok":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="This sign-in has expired. Please try again.")
    db.commit()
    resp = JSONResponse(AuthResponse(**_auth_payload(user)).model_dump())
    resp.delete_cookie(TICKET_COOKIE, path=COOKIE_PATH, httponly=True, samesite="strict",
                       secure=config.IS_PRODUCTION or request.url.scheme == "https")
    return resp


# ---- connected accounts -------------------------------------------------------------------------

@router.get("/identities")
def identities(user: User = Depends(get_current_user)):
    return {"hasPassword": has_usable_password(user),
            "identities": [{"provider": i.provider, "email": i.email,
                            "linkedAt": i.created_at.isoformat() if i.created_at else None}
                           for i in sorted(user.oauth_identities, key=lambda i: i.provider)]}


@router.delete("/{provider}")
def unlink(provider: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _known(provider)
    row = next((i for i in user.oauth_identities if i.provider == provider), None)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{LABELS[provider]} is not connected")
    if not has_usable_password(user) and len(user.oauth_identities) == 1:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Set a password first: this is the only way to sign in to your account.")
    db.delete(row)
    db.commit()
    return {"disconnected": True}
