"""
E-mail provider webhooks: the only source of 'delivered', 'bounced', 'complained', 'delayed'.

Resend signs webhooks with Svix: HMAC-SHA256 over "<svix-id>.<svix-timestamp>.<raw body>" with the
base64 secret after "whsec_"; header svix-signature holds one or more "v1,<base64 sig>". Requests
with a bad or missing signature, or a timestamp more than 5 minutes off, are rejected, so nobody
can forge delivery states. Disabled (404) unless RESEND_WEBHOOK_SECRET is set.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import time
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request, status

from .. import config
from ..database import SessionLocal
from ..models import EmailEvent
from ..services import ratelimit

log = logging.getLogger("careeratlas.webhooks")
router = APIRouter(prefix="/api/webhooks", tags=["Webhooks"])

TOLERANCE_SECONDS = 300
# Resend event -> our status. opened/clicked/scheduled carry no delivery information.
EVENT_STATUS = {
    "email.sent": "accepted",
    "email.delivery_delayed": "delayed",
    "email.delivered": "delivered",
    "email.bounced": "bounced",
    "email.complained": "complained",
    "email.failed": "rejected",
    "email.suppressed": "rejected",
}
# Events can arrive out of order: never move a record back to an earlier state.
RANK = {"accepted": 1, "delayed": 2, "delivered": 3, "bounced": 4, "complained": 4, "rejected": 4}


def verify_svix(secret: str, msg_id: str, timestamp: str, body: bytes, signature_header: str, now: float | None = None) -> bool:
    if not (secret and msg_id and timestamp and signature_header):
        return False
    try:
        ts = int(timestamp)
    except ValueError:
        return False
    if abs((now if now is not None else time.time()) - ts) > TOLERANCE_SECONDS:
        return False
    try:
        key = base64.b64decode(secret.split("_", 1)[1] if secret.startswith("whsec_") else secret)
    except (ValueError, IndexError):
        return False
    signed = f"{msg_id}.{timestamp}.".encode() + body
    expected = base64.b64encode(hmac.new(key, signed, hashlib.sha256).digest()).decode()
    for part in signature_header.split():
        version, _, sig = part.partition(",")
        if version == "v1" and hmac.compare_digest(sig, expected):
            return True
    return False


@router.post("/resend", include_in_schema=False)
async def resend_webhook(request: Request):
    secret = config.RESEND_WEBHOOK_SECRET
    if not secret:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    ratelimit.hit("webhook:ip", ratelimit.client_ip(request), 600, 60)
    body = await request.body()
    if len(body) > 256 * 1024:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Payload too large")
    h = request.headers
    if not verify_svix(secret, h.get("svix-id", ""), h.get("svix-timestamp", ""), body, h.get("svix-signature", "")):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid signature")
    try:
        event = json.loads(body)
        etype = str(event.get("type", ""))
        email_id = str((event.get("data") or {}).get("email_id", ""))[:80]
    except (ValueError, AttributeError):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid payload")
    new = EVENT_STATUS.get(etype)
    if not new or not email_id:
        return {"ok": True, "ignored": etype or "unknown"}
    db = SessionLocal()
    try:
        row = db.query(EmailEvent).filter(EmailEvent.provider_message_id == email_id).first()
        if not row:
            return {"ok": True, "ignored": "unknown email id"}  # 200: a retry would not help
        if RANK.get(new, 0) >= RANK.get(row.status, 0):
            row.status = new
            if new in ("bounced", "rejected"):
                bounce = (event.get("data") or {}).get("bounce") or {}
                row.error = str(bounce.get("type") or etype)[:40] + (": " + str(bounce.get("subType"))[:60] if bounce.get("subType") else "")
            row.updated_at = datetime.now(timezone.utc)
            db.commit()
        return {"ok": True, "status": row.status}
    finally:
        db.close()
