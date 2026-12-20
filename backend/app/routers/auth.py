import hashlib
import hmac
import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import config
from ..config import ENABLE_DEMO_LOGIN, IS_PRODUCTION
from ..database import get_db
from ..models import (
    AIUsage,
    Application,
    AuthCode,
    CandidateProfile,
    ChatMessage,
    Notification,
    PrivateJob,
    RecruiterCandidateStatus,
    User,
    UserPreference,
)
from ..schemas import (
    AccountUpdateRequest,
    AuthResponse,
    ChangePasswordRequest,
    DeleteAccountRequest,
    DemoLoginRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UserOut,
    UserSettingsUpdateRequest,
    VerifyEmailRequest,
)
from ..security import create_access_token, get_current_user, hash_password, is_demo_account, verify_password
from ..serializers import preferences_to_dict, user_to_dict
from ..services import mailer, ratelimit, storage

log = logging.getLogger("careeratlas.auth")

router = APIRouter(prefix="/api", tags=["Authentication & Settings"])

RESET_CODE_TTL_SECONDS = 15 * 60
VERIFY_CODE_TTL_SECONDS = 24 * 3600
CODE_ATTEMPTS = 5
_GENERIC_RESET_MSG = "If an account exists for that email, a verification code has been issued."
# A fixed hash used to equalise timing when the account does not exist
_DUMMY_HASH = hash_password(secrets.token_hex(8))


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(dt: datetime) -> datetime:
    # SQLite returns naive datetimes; values are always written in UTC
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _dev_codes_visible() -> bool:
    """Codes are echoed in API responses only in development without a real e-mail provider."""
    return not IS_PRODUCTION and config.EMAIL_BACKEND in ("console", "none")


def _code_hash(purpose: str, user_id: int, code: str) -> str:
    return hmac.new(config.JWT_SECRET.encode(), f"{purpose}:{user_id}:{code}".encode(), hashlib.sha256).hexdigest()


def _issue_code(db: Session, user: User, purpose: str, ttl: int) -> str:
    """Create a 6-digit one-time code; any earlier unused code for the same purpose is voided."""
    db.query(AuthCode).filter(AuthCode.user_id == user.id, AuthCode.purpose == purpose,
                              AuthCode.used_at.is_(None)).update({AuthCode.used_at: _now()}, synchronize_session=False)
    code = f"{secrets.randbelow(900000) + 100000}"
    db.add(AuthCode(user_id=user.id, purpose=purpose, code_hash=_code_hash(purpose, user.id, code),
                    attempts_left=CODE_ATTEMPTS, expires_at=_now() + timedelta(seconds=ttl)))
    db.commit()
    return code


def _check_code(db: Session, user: Optional[User], purpose: str, code: str) -> tuple[str, int]:
    """Check `code` against the user's current code -> (outcome, attempts left).
    outcome: ok | wrong | expired | missing. Wrong guesses burn attempts; 5 wrong = void."""
    if not user:
        return "missing", 0
    row = (db.query(AuthCode)
           .filter(AuthCode.user_id == user.id, AuthCode.purpose == purpose, AuthCode.used_at.is_(None))
           .order_by(AuthCode.id.desc()).first())
    if not row or row.attempts_left <= 0:
        return "missing", 0
    if _aware(row.expires_at) < _now():
        return "expired", 0
    if not hmac.compare_digest(row.code_hash, _code_hash(purpose, user.id, code.strip())):
        row.attempts_left -= 1
        if row.attempts_left <= 0:
            row.used_at = _now()
        db.commit()
        return "wrong", row.attempts_left
    row.used_at = _now()
    return "ok", row.attempts_left


def _consume_code(db: Session, user: Optional[User], purpose: str, code: str) -> bool:
    """True if `code` is the current valid code (used for password reset: no detail is revealed)."""
    return _check_code(db, user, purpose, code)[0] == "ok"


def _get_or_create_prefs(db: Session, user: User) -> UserPreference:
    pref = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    if not pref:
        pref = UserPreference(user_id=user.id)
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return pref


def _send_verification(db: Session, user: User, background: BackgroundTasks) -> Optional[str]:
    code = _issue_code(db, user, "verify_email", VERIFY_CODE_TTL_SECONDS)
    background.add_task(
        mailer.send, user.email, "Verify your CareerAtlas e-mail address",
        f"Hello {user.name},\n\nYour CareerAtlas verification code is: {code}\n\n"
        "It expires in 24 hours. If you did not create an account, you can ignore this e-mail.",
    )
    return code if _dev_codes_visible() else None


def _auth_payload(user: User) -> dict:
    return {"access_token": create_access_token(user), "token_type": "bearer", "user": user_to_dict(user)}


@router.post("/auth/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, background: BackgroundTasks, db: Session = Depends(get_db)):
    ratelimit.hit("register", ratelimit.client_ip(request), 10, 3600, "Too many sign-ups from this network. Try again later.")
    email = payload.email  # validated + lower-cased by the schema
    if payload.role == "recruiter" and not config.ALLOW_RECRUITER_SIGNUP:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Recruiter accounts are created by an administrator on this server. Register as a candidate or contact the site admin.")
    if email.endswith("@talentlens.demo"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This e-mail domain is reserved")
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")
    user = User(
        name=payload.name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=True,
        email_verified=False,
    )
    try:
        db.add(user)
        db.flush()
        db.add(UserPreference(user_id=user.id))
        db.commit()
    except IntegrityError:
        db.rollback()  # lost a race with an identical concurrent registration
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")
    db.refresh(user)
    _send_verification(db, user, background)
    return _auth_payload(user)


@router.post("/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    ip = ratelimit.client_ip(request)
    msg = "Too many sign-in attempts. Try again in 15 minutes."
    ratelimit.hit("login:email+ip", f"{email}|{ip}", 10, 900, msg)
    # IP can be spoofed via X-Forwarded-For, so also cap attempts per account regardless of IP
    ratelimit.hit("login:email", email, 30, 900, msg)
    user = db.query(User).filter(User.email == email).first()
    if user and is_demo_account(user.email) and not ENABLE_DEMO_LOGIN:
        user = None  # demo accounts have a published password; never usable when demo mode is off
    if not user:
        verify_password(payload.password, _DUMMY_HASH)  # same work as a real check (timing)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not getattr(user, "is_active", True):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated. Contact administrator.")
    return _auth_payload(user)


@router.post("/auth/demo-login", response_model=AuthResponse)
def demo_login(payload: DemoLoginRequest, db: Session = Depends(get_db)):
    if not ENABLE_DEMO_LOGIN:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Demo workspaces are disabled on this server")
    demo_email = f"{payload.role}@talentlens.demo"
    user = db.query(User).filter(User.email == demo_email).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Demo account not found")
    return _auth_payload(user)


@router.post("/auth/logout")
def logout(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Revoke the caller's tokens. Tokens are stateless, so this ends every session of the account."""
    if is_demo_account(user.email):
        return {"loggedOut": True}  # shared demo accounts: one visitor must not sign out the others
    user.token_version = int(user.token_version or 0) + 1
    db.commit()
    return {"loggedOut": True}


@router.post("/auth/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, request: Request, background: BackgroundTasks, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    ratelimit.hit("forgot:ip", ratelimit.client_ip(request), 20, 3600)
    ratelimit.hit("forgot:email", email, 5, 3600, "Too many reset requests for this address. Try again in an hour.")
    user = db.query(User).filter(User.email == email).first()
    if not user or not user.is_active or is_demo_account(user.email):
        return {"sent": True, "message": _GENERIC_RESET_MSG}
    code = _issue_code(db, user, "password_reset", RESET_CODE_TTL_SECONDS)
    background.add_task(
        mailer.send, user.email, "Your CareerAtlas password reset code",
        f"Hello {user.name},\n\nYour password reset code is: {code}\n\nIt expires in 15 minutes. "
        "If you did not ask to reset your password, ignore this e-mail; your password is unchanged.",
    )
    if _dev_codes_visible():
        return {"sent": True, "message": "Verification code issued for password reset (shown here only in development).",
                "verificationCode": code}
    return {"sent": True, "message": _GENERIC_RESET_MSG}


@router.post("/auth/reset-password")
def reset_password(payload: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)):
    ratelimit.hit("reset:ip", ratelimit.client_ip(request), 30, 3600)
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not user.is_active or not _consume_code(db, user, "password_reset", payload.reset_code):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired verification code")
    user.password_hash = hash_password(payload.new_password)
    user.token_version = int(user.token_version or 0) + 1  # sign out every existing session
    if not user.email_verified:
        # receiving the code proves control of the mailbox
        user.email_verified, user.email_verified_at = True, _now()
    db.commit()
    return {"reset": True, "message": "Password updated. You can now sign in."}


@router.post("/auth/verify-email/request")
def request_email_verification(request: Request, background: BackgroundTasks,
                               user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.email_verified:
        return {"sent": False, "verified": True}
    ratelimit.hit("verify:user", str(user.id), 5, 3600, "Too many verification e-mails. Try again in an hour.")
    code = _send_verification(db, user, background)
    out = {"sent": True, "verified": False, "emailConfigured": mailer.configured()}
    if code:
        out["verificationCode"] = code
    return out


@router.post("/auth/verify-email/confirm")
def confirm_email_verification(payload: VerifyEmailRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.email_verified:
        return {"verified": True, "user": user_to_dict(user)}
    ratelimit.hit("verify-confirm:user", str(user.id), 20, 3600)
    # The caller is signed in and the code is their own, so a specific reason is safe to show.
    outcome, left = _check_code(db, user, "verify_email", payload.code)
    if outcome != "ok":
        detail = {
            "expired": "This code has expired. Send a new code and try again.",
            "missing": "This code can no longer be used. Send a new code and try again.",
        }.get(outcome) or (f"That code is not correct. {left} attempt{'s' if left != 1 else ''} left."
                           if left > 0 else "That code is not correct and has now been cancelled. Send a new code.")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)
    user.email_verified, user.email_verified_at = True, _now()
    db.commit()
    db.refresh(user)
    return {"verified": True, "user": user_to_dict(user)}


@router.get("/auth/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user_to_dict(user)


@router.put("/auth/account")
def update_account(
    payload: AccountUpdateRequest,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.name is not None:
        user.name = payload.name.strip()
    if payload.email is not None and payload.email != user.email:
        new_email = payload.email
        if is_demo_account(user.email) or new_email.endswith("@talentlens.demo"):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Demo account e-mail addresses cannot be changed")
        # Changing the login e-mail is an account-takeover vector: require the password
        if not payload.current_password or not verify_password(payload.current_password, user.password_hash):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                                detail="Enter your current password to change your e-mail address")
        existing = db.query(User).filter(User.email == new_email, User.id != user.id).first()
        if existing:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already in use")
        old_email = user.email
        user.email = new_email
        user.email_verified, user.email_verified_at = False, None
        background.add_task(mailer.send, old_email, "Your CareerAtlas e-mail address was changed",
                            f"Hello {user.name},\n\nThe sign-in e-mail of your CareerAtlas account was changed to "
                            f"{new_email[:1]}***@{new_email.split('@')[-1]}. If this was not you, reset your password "
                            "immediately and contact the site administrator.")
    db.commit()
    db.refresh(user)
    if not user.email_verified and payload.email is not None:
        _send_verification(db, user, background)
    return {"user": user_to_dict(user)}


@router.post("/auth/change-password")
def change_password(
    payload: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ratelimit.hit("change-password:user", str(user.id), 10, 900, "Too many attempts. Try again in 15 minutes.")
    if is_demo_account(user.email):
        # shared account with a published password: one visitor must not lock out the others
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Demo account passwords cannot be changed")
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
    user.password_hash = hash_password(payload.new_password)
    user.token_version = int(user.token_version or 0) + 1  # other sessions end; this one gets a new token
    db.commit()
    db.refresh(user)
    return {"updated": True, "message": "Password changed successfully.", "access_token": create_access_token(user)}


@router.delete("/auth/account")
def delete_account(
    payload: DeleteAccountRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Permanently delete the caller's account and personal data (profile, resume file,
    applications, chats, notifications, codes). AI usage rows are kept without the user id."""
    if is_demo_account(user.email):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Demo accounts cannot be deleted")
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
    if user.role == "admin" and db.query(User).filter(User.role == "admin", User.is_active.is_(True)).count() <= 1:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The last active administrator cannot be deleted")

    prof = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    if prof and prof.resume_file_key:
        backend = storage.get_storage()
        if backend is not None:
            try:
                backend.delete(prof.resume_file_key)
            except storage.StorageError as exc:
                log.warning("account deletion: stored file delete failed (%s)", type(exc).__name__)
                raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY,
                                    detail="Could not delete your stored resume file. Nothing was deleted; please try again later.")
    if prof:
        db.query(RecruiterCandidateStatus).filter(RecruiterCandidateStatus.candidate_profile_id == prof.id).delete(synchronize_session=False)
    own_jobs = [j.id for j in db.query(PrivateJob.id).filter(PrivateJob.recruiter_id == user.id).all()]
    if own_jobs:
        db.query(RecruiterCandidateStatus).filter(RecruiterCandidateStatus.job_id.in_(own_jobs)).delete(synchronize_session=False)
        db.query(PrivateJob).filter(PrivateJob.id.in_(own_jobs)).delete(synchronize_session=False)
    db.query(AuthCode).filter(AuthCode.user_id == user.id).delete(synchronize_session=False)
    db.query(Notification).filter(Notification.user_id == user.id).delete(synchronize_session=False)
    db.query(ChatMessage).filter(ChatMessage.user_id == user.id).delete(synchronize_session=False)
    db.query(Application).filter(Application.user_id == user.id).delete(synchronize_session=False)
    db.query(AIUsage).filter(AIUsage.user_id == user.id).update({AIUsage.user_id: None}, synchronize_session=False)
    db.delete(user)  # cascades to profile and preferences
    db.commit()
    return {"deleted": True}


@router.get("/settings")
def get_settings(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    pref = _get_or_create_prefs(db, user)
    return {"settings": preferences_to_dict(pref)}


@router.put("/settings")
def update_settings(
    payload: UserSettingsUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pref = _get_or_create_prefs(db, user)
    for field in (
        "theme",
        "email_notifications",
        "job_alerts",
        "application_updates",
        "allow_recruiter_contact",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(pref, field, val)
    if payload.profile_visible is not None:
        # Discovery consent: record when it was given; withdrawing it takes effect immediately
        # (the candidate disappears from every recruiter's discovery list on the next request)
        pref.profile_visible = bool(payload.profile_visible)
        pref.discoverable_at = _now() if payload.profile_visible else None
    if payload.ai_consent is not None:
        # Record when consent was given; withdrawing it clears the timestamp
        pref.ai_consent = bool(payload.ai_consent)
        pref.ai_consent_at = _now() if payload.ai_consent else None
    db.commit()
    db.refresh(pref)
    return {"settings": preferences_to_dict(pref)}
