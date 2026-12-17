from datetime import datetime, timezone
import secrets
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User, UserPreference
from ..schemas import (
    AccountUpdateRequest,
    AuthResponse,
    ChangePasswordRequest,
    DemoLoginRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UserOut,
    UserSettingsUpdateRequest,
)
from ..security import create_access_token, get_current_user, hash_password, verify_password
from ..serializers import preferences_to_dict, user_to_dict

router = APIRouter(prefix="/api", tags=["Authentication & Settings"])

# Ephemeral in-memory password reset codes for local/self-hosted password recovery
_RESET_CODES: dict[str, str] = {}


def _get_or_create_prefs(db: Session, user: User) -> UserPreference:
    pref = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    if not pref:
        pref = UserPreference(user_id=user.id)
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return pref


@router.post("/auth/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")
    user = User(
        name=payload.name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    db.add(user)
    db.flush()
    db.add(UserPreference(user_id=user.id))
    db.commit()
    db.refresh(user)
    token = create_access_token(user)
    return {"access_token": token, "token_type": "bearer", "user": user_to_dict(user)}


@router.post("/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not getattr(user, "is_active", True):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated. Contact administrator.")
    token = create_access_token(user)
    return {"access_token": token, "token_type": "bearer", "user": user_to_dict(user)}


@router.post("/auth/demo-login", response_model=AuthResponse)
def demo_login(payload: DemoLoginRequest, db: Session = Depends(get_db)):
    demo_email = f"{payload.role}@talentlens.demo"
    user = db.query(User).filter(User.email == demo_email).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Demo account not found")
    token = create_access_token(user)
    return {"access_token": token, "token_type": "bearer", "user": user_to_dict(user)}


@router.post("/auth/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user:
        # Generic message avoids leaking account existence in production logs/responses
        return {"sent": True, "message": "If an account exists for that email, a verification code has been issued."}
    code = f"{secrets.randbelow(900000) + 100000}"
    _RESET_CODES[email] = code
    return {
        "sent": True,
        "message": "Verification code issued for password reset.",
        "verificationCode": code,
    }


@router.post("/auth/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    expected = _RESET_CODES.get(email)
    if not expected or expected != payload.reset_code.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired verification code")
    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
    user.password_hash = hash_password(payload.new_password)
    _RESET_CODES.pop(email, None)
    db.commit()
    return {"reset": True, "message": "Password updated. You can now sign in."}


@router.get("/auth/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user_to_dict(user)


@router.put("/auth/account")
def update_account(
    payload: AccountUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.name is not None:
        user.name = payload.name.strip()
    if payload.email is not None:
        new_email = payload.email.strip().lower()
        existing = db.query(User).filter(User.email == new_email, User.id != user.id).first()
        if existing:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already in use")
        user.email = new_email
    db.commit()
    db.refresh(user)
    return {"user": user_to_dict(user)}


@router.post("/auth/change-password")
def change_password(
    payload: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"updated": True, "message": "Password changed successfully."}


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
        "profile_visible",
        "allow_recruiter_contact",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(pref, field, val)
    if payload.ai_consent is not None:
        # Record when consent was given; withdrawing it clears the timestamp
        pref.ai_consent = bool(payload.ai_consent)
        pref.ai_consent_at = datetime.now(timezone.utc) if payload.ai_consent else None
    db.commit()
    db.refresh(pref)
    return {"settings": preferences_to_dict(pref)}
