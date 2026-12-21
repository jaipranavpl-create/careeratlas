"""
Notifications: an in-app row (always) plus an e-mail when the recipient's preferences allow it.

E-mail is sent from a FastAPI BackgroundTask so the API response is not delayed by the provider.
Message bodies contain job titles and statuses only, never resume content.
"""
from __future__ import annotations

import logging
from datetime import timezone
from typing import Optional

from fastapi import BackgroundTasks
from sqlalchemy.orm import Session

from .. import config
from ..models import Notification, User, UserPreference
from . import mailer

log = logging.getLogger("careeratlas.notify")


def _wants_email(db: Session, user: User, kind: str) -> bool:
    if not user.is_active or not user.email or user.email.endswith("@talentlens.demo"):
        return False
    pref = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    if pref is None:
        return True
    if not pref.email_notifications:
        return False
    if kind.startswith("application") and not pref.application_updates:
        return False
    return True


def notify(db: Session, background: Optional[BackgroundTasks], user: User, kind: str, title: str, body: str = "", link: str = "") -> None:
    """Add an in-app notification (caller commits) and queue an e-mail if wanted."""
    db.add(Notification(user_id=user.id, kind=kind, title=title[:200], body=body[:2000], link=link[:200]))
    if _wants_email(db, user, kind):
        footer = "\n\nYou can change e-mail notifications in CareerAtlas Settings."
        url = f"\n\n{config.PUBLIC_APP_URL}" if config.PUBLIC_APP_URL else ""
        if background is not None:
            background.add_task(mailer.send, user.email, title, body + url + footer, kind=f"notify:{kind}"[:32], user_id=user.id)
        else:
            mailer.send(user.email, title, body + url + footer, kind=f"notify:{kind}"[:32], user_id=user.id)


def _utc_iso(dt):
    """ISO time with an explicit UTC offset. SQLite returns naive datetimes (stored as UTC);
    without the offset browsers read them as local time."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


def notification_to_dict(n: Notification) -> dict:
    return {
        "id": n.id,
        "kind": n.kind,
        "title": n.title,
        "body": n.body,
        "link": n.link,
        "read": n.read_at is not None,
        "createdAt": _utc_iso(n.created_at),
    }
