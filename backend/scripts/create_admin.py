"""
Create (or promote) an administrator account. Use this in production, where the demo
accounts are disabled. The password is read interactively and never echoed or logged.

    DATABASE_URL="<neon url>" python scripts/create_admin.py --email you@yourdomain --name "Your Name"
"""
import argparse
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import mask_database_url, DATABASE_URL  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models import User, UserPreference  # noqa: E402
from app.security import hash_password, is_demo_account  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--email", required=True)
    ap.add_argument("--name", default="Administrator")
    args = ap.parse_args()
    email = args.email.strip().lower()
    if is_demo_account(email):
        raise SystemExit("Use a real e-mail address, not a demo account")
    pw = getpass.getpass("New admin password (min 12 chars): ")
    if len(pw) < 12 or pw != getpass.getpass("Repeat password: "):
        raise SystemExit("Passwords must match and be at least 12 characters")
    print(f"Database: {mask_database_url(DATABASE_URL)}")
    db = SessionLocal()
    try:
        u = db.query(User).filter(User.email == email).first()
        if u:
            u.role, u.is_active, u.password_hash = "admin", True, hash_password(pw)
            u.token_version = int(u.token_version or 0) + 1  # new password: end existing sessions
            u.email_verified = True  # set up by the server operator
            action = "promoted to admin"
        else:
            u = User(name=args.name, email=email, password_hash=hash_password(pw), role="admin", is_active=True,
                     email_verified=True)
            db.add(u)
            db.flush()
            db.add(UserPreference(user_id=u.id))
            action = "created"
        db.commit()
        print(f"Admin account {action}: {email}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
