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
import smtplib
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


def send(to: str, subject: str, text: str, idempotency_key: Optional[str] = None) -> bool:
    backend = config.EMAIL_BACKEND
    if not to or not configured():
        return False
    try:
        if backend == "console":
            OUTBOX.append({"to": to, "subject": subject, "text": text})
            del OUTBOX[:-50]
            log.info("E-mail (console backend) to=%s subject=%r", _mask(to), subject)
            return True
        if backend == "resend":
            headers = {"Authorization": f"Bearer {config.RESEND_API_KEY}", "Content-Type": "application/json"}
            if idempotency_key:
                headers["Idempotency-Key"] = idempotency_key[:256]
            resp = requests.post(
                "https://api.resend.com/emails",
                headers=headers,
                json={"from": config.EMAIL_FROM, "to": [to], "subject": subject, "text": text, "html": _html(text)},
                timeout=(5, config.EMAIL_TIMEOUT_SECONDS),
            )
            if not resp.ok:
                try:
                    reason = str(resp.json().get("name") or resp.json().get("message") or "")[:120]
                except ValueError:
                    reason = ""
                log.warning("E-mail not sent (resend HTTP %s %s) to=%s", resp.status_code, reason, _mask(to))
                return False
            try:
                msg_id = str(resp.json().get("id", ""))[:64]
            except ValueError:
                msg_id = ""
            log.info("E-mail accepted by resend id=%s to=%s subject=%r", msg_id, _mask(to), subject)
            return True
        if backend == "smtp":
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
            return True
    except Exception as exc:  # network, auth, TLS... never propagate, never log secrets
        log.warning("E-mail not sent (%s: %s) to=%s", backend, type(exc).__name__, _mask(to))
    return False


def _mask(addr: str) -> str:
    local, _, domain = (addr or "").partition("@")
    return (local[:1] + "***@" + domain) if domain else "***"
