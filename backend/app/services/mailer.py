"""
Transactional e-mail.

  EMAIL_BACKEND=resend  HTTPS API (api.resend.com); works on hosts that block outbound SMTP
  EMAIL_BACKEND=smtp    any SMTP relay (STARTTLS on 587 by default)
  EMAIL_BACKEND=console development: logs recipient + subject only (never the body, which may
                        hold a one-time code)
  EMAIL_BACKEND=none    e-mail disabled; send() returns False

send() never raises: a failed e-mail must not fail the request that triggered it. Keys and
passwords are never logged. Callers pass plain text; HTML is built from it with escaping.
"""
from __future__ import annotations

import html
import logging
import re
import secrets
import smtplib
import time
from email.message import EmailMessage
from typing import Optional

import requests

from .. import config

log = logging.getLogger("careeratlas.email")

# Tests read this to check what would have been sent (console backend only).
OUTBOX: list[dict] = []


def configured() -> bool:
    b = config.EMAIL_BACKEND
    if b == "console":
        return True
    if b == "resend":
        return bool(config.RESEND_API_KEY and config.EMAIL_FROM)
    if b == "smtp":
        return bool(config.SMTP_HOST and config.EMAIL_FROM)
    return False


def _html(text: str) -> str:
    paras = "".join(f"<p>{html.escape(p).replace(chr(10), '<br>')}</p>" for p in text.split("\n\n"))
    return f'<div style="font-family:system-ui,sans-serif;font-size:15px;line-height:1.5;color:#172C49">{paras}</div>'


_RETRY_STATUS = {429, 500, 502, 503, 504}


def _record(kind: str, to: str, user_id: Optional[int], status: str, error: str = "",
            message_id: str = "", attempts: int = 1) -> None:
    """Store the delivery outcome (masked recipient, no body). Never raises."""
    try:
        from ..database import SessionLocal
        from ..models import EmailEvent

        db = SessionLocal()
        try:
            db.add(EmailEvent(user_id=user_id, kind=(kind or "other")[:32], recipient_masked=_mask(to)[:120],
                              backend=config.EMAIL_BACKEND[:16], provider_message_id=(message_id or None),
                              status=status, error=(error or "")[:160], attempts=attempts))
            db.commit()
        finally:
            db.close()
    except Exception as exc:  # the log must never break e-mail sending
        log.warning("E-mail event not recorded (%s)", type(exc).__name__)


def send(to: str, subject: str, text: str, idempotency_key: Optional[str] = None,
         kind: str = "other", user_id: Optional[int] = None) -> bool:
    """Send one e-mail. Returns True when the provider ACCEPTED it (not proof of delivery:
    delivery/bounce status arrives later through the provider webhook, see routers/webhooks.py)."""
    backend = config.EMAIL_BACKEND
    if not to:
        return False
    if not configured():
        _record(kind, to, user_id, "disabled", "no e-mail backend configured")
        return False
    attempts = 0
    try:
        if backend == "console":
            OUTBOX.append({"to": to, "subject": subject, "text": text, "kind": kind})
            del OUTBOX[:-50]
            log.info("E-mail (console backend) kind=%s to=%s subject=%r", kind, _mask(to), subject)
            _record(kind, to, user_id, "logged")
            return True
        if backend == "resend":
            headers = {"Authorization": f"Bearer {config.RESEND_API_KEY}", "Content-Type": "application/json",
                       # the same key on a retry makes Resend send at most one e-mail
                       "Idempotency-Key": (idempotency_key or secrets.token_hex(16))[:256]}
            body = {"from": config.EMAIL_FROM, "to": [to], "subject": subject, "text": text, "html": _html(text),
                    "tags": [{"name": "kind", "value": re.sub(r"[^A-Za-z0-9_-]", "_", kind or "other")[:64]}]}
            reason = ""
            for attempts in (1, 2, 3):
                try:
                    resp = requests.post("https://api.resend.com/emails", headers=headers, json=body,
                                         timeout=(5, config.EMAIL_TIMEOUT_SECONDS))
                except requests.RequestException as exc:
                    reason = f"network: {type(exc).__name__}"
                else:
                    if resp.ok:
                        try:
                            msg_id = str(resp.json().get("id", ""))[:64]
                        except ValueError:
                            msg_id = ""
                        log.info("E-mail accepted by resend id=%s kind=%s to=%s", msg_id, kind, _mask(to))
                        _record(kind, to, user_id, "accepted", message_id=msg_id, attempts=attempts)
                        return True
                    try:
                        reason = f"HTTP {resp.status_code} " + str(resp.json().get("name") or resp.json().get("message") or "")[:100]
                    except ValueError:
                        reason = f"HTTP {resp.status_code}"
                    if resp.status_code not in _RETRY_STATUS:
                        break  # 4xx (bad sender, unverified domain, invalid address): retrying cannot help
                if attempts < 3:
                    time.sleep(0.5 * (2 ** (attempts - 1)))  # 0.5 s, 1 s (runs in a background task)
            log.warning("E-mail not sent (resend %s) kind=%s to=%s", reason, kind, _mask(to))
            _record(kind, to, user_id, "failed", reason, attempts=attempts)
            return False
        if backend == "smtp":
            attempts = 1
            msg = EmailMessage()
            msg["From"], msg["To"], msg["Subject"] = config.EMAIL_FROM, to, subject
            msg.set_content(text)
            msg.add_alternative(_html(text), subtype="html")
            with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=config.EMAIL_TIMEOUT_SECONDS) as s:
                if config.SMTP_STARTTLS:
                    s.starttls()
                if config.SMTP_USERNAME:
                    s.login(config.SMTP_USERNAME, config.SMTP_PASSWORD)
                s.send_message(msg)
            # the relay accepted it; SMTP gives no delivery confirmation
            _record(kind, to, user_id, "accepted")
            return True
    except Exception as exc:  # network, auth, TLS... never propagate, never log secrets
        log.warning("E-mail not sent (%s: %s) kind=%s to=%s", backend, type(exc).__name__, kind, _mask(to))
        _record(kind, to, user_id, "failed", type(exc).__name__, attempts=max(1, attempts))
    return False


def _mask(addr: str) -> str:
    local, _, domain = (addr or "").partition("@")
    return (local[:1] + "***@" + domain) if domain else "***"
