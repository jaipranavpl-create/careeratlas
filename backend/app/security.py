import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from . import config
from .config import ENABLE_DEMO_LOGIN, JWT_ALGORITHM, JWT_EXPIRE_HOURS, JWT_SECRET
from .database import get_db
from .models import User

bearer_scheme = HTTPBearer(auto_error=False)


# PBKDF2-HMAC-SHA256. OWASP Password Storage Cheat Sheet (2023+) recommends 600 000 iterations.
# Hashes are self-describing ("pbkdf2_sha256$<iterations>$<salt>$<hex>") so the cost can be raised
# later; older hashes (3 fields, 150 000 iterations) still verify and are upgraded at next login.
PBKDF2_ITERATIONS = 600_000
_LEGACY_ITERATIONS = 150_000


def hash_password(password: str, iterations: int = PBKDF2_ITERATIONS) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations)
    return f"pbkdf2_sha256${iterations}${salt}${dk.hex()}"


def _parse_hash(stored_hash: str) -> Optional[tuple[int, str, str]]:
    parts = (stored_hash or "").split("$")
    if len(parts) == 4 and parts[0] == "pbkdf2_sha256" and parts[1].isdigit():
        return int(parts[1]), parts[2], parts[3]
    if len(parts) == 3 and parts[0] == "pbkdf2_sha256":
        return _LEGACY_ITERATIONS, parts[1], parts[2]
    return None


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        parsed = _parse_hash(stored_hash)
        if not parsed:
            return False
        iterations, salt, hex_digest = parsed
        if not 10_000 <= iterations <= 5_000_000:  # refuse absurd values from a tampered row
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations)
        return hmac.compare_digest(dk.hex(), hex_digest)
    except Exception:
        return False


# Stored for accounts created through Google/GitHub: it can never verify, so password sign-in is
# impossible until the owner sets a password (Settings or the reset flow).
UNUSABLE_PASSWORD = "!oauth"


def has_usable_password(user: User) -> bool:
    return _parse_hash(user.password_hash) is not None


def needs_rehash(stored_hash: str) -> bool:
    """True if the hash uses fewer iterations than the current policy (upgrade after a good login)."""
    parsed = _parse_hash(stored_hash)
    return parsed is not None and parsed[0] < PBKDF2_ITERATIONS


# Most common passwords of 8+ characters in public breach corpora (NCSC / SecLists top lists),
# plus product-specific ones. NIST SP 800-63B: reject commonly used or compromised passwords.
_COMMON_PASSWORDS = frozenset("""
password password1 password12 password123 password1234 password@123 password!
12345678 123456789 1234567890 0123456789 987654321 87654321 12341234 11223344 123123123 12121212
11111111 00000000 88888888 99999999 66666666 55555555 22222222 77777777 123456123
qwerty123 qwertyuiop qwerty12 qwerty1234 qwertyui qwe12345 qweasdzxc 123qweasd 1q2w3e4r 1q2w3e4r5t
1qaz2wsx zaq12wsx zaq1zaq1 asdfghjk asdf1234 asdfasdf zxcvbnm1 zxcvbnmm
iloveyou iloveyou1 sunshine sunshine1 football football1 baseball baseball1 princess princess1
superman starwars trustno1 computer internet whatever welcome1 welcome123 welcome@123 letmein1 letmein123
passw0rd p@ssw0rd p@ssword p@ssw0rd1 changeme changeme1 abc12345 abcd1234 abcdefgh a1234567 aa123456
admin123 admin@123 administrator test1234 test@123 testing123 demo1234 secret123 monkey123 dragon123
master123 login123 hello123 pass1234 pass@123 india123 india@123 bharat123 careeratlas talentlens
""".split())


def password_problem(password: str, email: str = "", name: str = "") -> Optional[str]:
    """Why `password` is unacceptable, or None. Length (8-128) is enforced by the request schema."""
    pw = password or ""
    low = pw.lower()
    if low in _COMMON_PASSWORDS or low.rstrip("!@#$.") in _COMMON_PASSWORDS:
        return "This password is too common. Choose a less predictable one."
    if len(set(pw)) < 5:
        return "Use a password with more variety (at least 5 different characters)."
    local = (email or "").split("@")[0].lower()
    if len(local) >= 4 and local in low:
        return "Your password must not contain your e-mail address."
    first = (name or "").strip().split(" ")[0].lower()
    if len(first) >= 4 and low.startswith(first) and len(low) - len(first) <= 4:
        return "Your password is too close to your name."
    return None


def create_access_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "role": user.role,  # informational only: authorisation always reads the role from the DB
        "ver": int(user.token_version or 0),
        "typ": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=JWT_EXPIRE_HOURS)).timestamp()),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM],
                             options={"require": ["exp", "iat", "sub"]})
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    if payload.get("typ", "access") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    return payload


def get_optional_user(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Optional[User]:
    if not creds:
        return None
    payload = decode_token(creds.credentials)
    try:
        user_id = int(payload.get("sub", 0))
    except (TypeError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    # A token issued before this account existed belongs to a deleted account whose id was
    # reused (SQLite can reuse the highest rowid); never let it act as the new account.
    created = user.created_at
    if created is not None:
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        if int(payload.get("iat", 0)) < int(created.timestamp()):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    # Revoked by logout / password change: tokens issued before carry an older version
    if int(payload.get("ver", 0)) != int(user.token_version or 0):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session has ended. Please sign in again.")
    if not getattr(user, "is_active", True):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated. Contact administrator.")
    if is_demo_account(user.email) and not ENABLE_DEMO_LOGIN:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Demo accounts are disabled on this server")
    return user


DEMO_EMAIL_DOMAIN = "@talentlens.demo"


def is_demo_account(email: str) -> bool:
    return (email or "").lower().endswith(DEMO_EMAIL_DOMAIN)


def get_current_user(user: Optional[User] = Depends(get_optional_user)) -> User:
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    return user


RECENT_SIGN_IN_SECONDS = 15 * 60


def recent_sign_in(creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme)) -> bool:
    """True if the caller's token was issued in the last 15 minutes (tokens are never renewed
    silently, so this means they just proved who they are)."""
    if not creds:
        return False
    return datetime.now(timezone.utc).timestamp() - int(decode_token(creds.credentials)["iat"]) <= RECENT_SIGN_IN_SECONDS


def require_role(*roles: str):
    def _guard(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role: {', '.join(roles)}",
            )
        return user

    return _guard


def require_verified(user: User = Depends(get_current_user)) -> User:
    """Blocks unverified accounts from actions others can see (applying, posting jobs) when
    REQUIRE_EMAIL_VERIFICATION is on. Demo accounts are treated as verified."""
    if config.REQUIRE_EMAIL_VERIFICATION and not user.email_verified and not is_demo_account(user.email):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Please verify your e-mail address first (Settings → Verify e-mail).")
    return user


def require_verified_role(*roles: str):
    def _guard(user: User = Depends(require_role(*roles))) -> User:
        return require_verified(user)

    return _guard
