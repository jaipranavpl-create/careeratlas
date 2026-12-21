"""
Administrator operations: system health, audit trail, e-mail delivery log. Admin only.

Health checks never call a paid AI provider: AI health is reported from configuration and the
recorded outcome of real calls in the last 24 hours (ai_usage), so opening this page costs nothing.
"""
from __future__ import annotations

import json
import platform
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, inspect, text
from sqlalchemy.orm import Session

from .. import config
from ..database import engine, get_db
from ..models import AdminAuditLog, AIUsage, EmailEvent, User
from ..security import require_role
from ..services import mailer, ratelimit, storage
from ..services.ai import service as ai_service
from ..services.observability import METRICS, process_memory_mb

router = APIRouter(prefix="/api/admin", tags=["Admin operations"])


def _iso(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).isoformat()


def _db_health() -> dict:
    t0 = time.perf_counter()
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            revision = None
            if inspect(conn).has_table("alembic_version"):
                revision = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
        return {"ok": True, "dialect": engine.dialect.name, "latencyMs": round((time.perf_counter() - t0) * 1000, 1),
                "migration": revision or ("create_all (SQLite development)" if engine.dialect.name == "sqlite" else None),
                "pool": engine.pool.status() if hasattr(engine.pool, "status") else None}
    except Exception as exc:
        return {"ok": False, "dialect": engine.dialect.name, "error": type(exc).__name__}


@router.get("/system-health")
def system_health(user: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    since_day = datetime.now(timezone.utc) - timedelta(days=1)
    since_week = datetime.now(timezone.utc) - timedelta(days=7)
    ai_rows = dict(db.query(AIUsage.status, func.count(AIUsage.id)).filter(AIUsage.created_at >= since_day)
                   .group_by(AIUsage.status).all())
    ai_total = sum(ai_rows.values())
    mail_rows = dict(db.query(EmailEvent.status, func.count(EmailEvent.id)).filter(EmailEvent.created_at >= since_week)
                     .group_by(EmailEvent.status).all())
    chain = ai_service.provider_chain()
    try:
        store_ok = storage.get_storage() is not None or config.STORAGE_BACKEND == "none"
    except Exception:
        store_ok = False
    db_h = _db_health()
    problems = []
    if not db_h["ok"]:
        problems.append("database unreachable")
    if ai_total >= 5 and ai_rows.get("ok", 0) / ai_total < 0.8:
        problems.append("AI success rate below 80% in the last 24 h")
    if mail_rows.get("failed", 0) or mail_rows.get("bounced", 0):
        problems.append("e-mail failures or bounces in the last 7 days")
    return {
        "status": "ok" if not problems else ("down" if not db_h["ok"] else "degraded"),
        "problems": problems,
        "checkedAt": datetime.now(timezone.utc).isoformat(),
        "database": db_h,
        "ai": {
            "providers": [p.name for p in chain], "configured": bool(chain),
            "last24h": {"calls": ai_total, "byStatus": ai_rows,
                        "successRate": round(ai_rows.get("ok", 0) / ai_total, 3) if ai_total else None},
            "note": "No live provider call is made by this check.",
        },
        "email": {
            "backend": config.EMAIL_BACKEND, "configured": mailer.configured(),
            "deliveryWebhook": bool(config.RESEND_WEBHOOK_SECRET),
            "last7days": mail_rows,
            "note": "'accepted' means the provider took the message; only 'delivered' (via webhook) confirms delivery.",
        },
        "storage": {"backend": config.STORAGE_BACKEND, "ok": store_ok},
        "backgroundJobs": {"engine": "in-process (FastAPI background tasks + thread pool)", "queue": None,
                           "note": "No job queue is deployed; e-mail runs after the response, AI and parsing run in the request."},
        "process": {"python": platform.python_version(), "memoryPeakMb": process_memory_mb(),
                    "rateLimiterKeys": len(ratelimit._windows)},
        "api": METRICS.snapshot(),
    }


@router.get("/audit-log")
def audit_log(
    action: str = Query(default="", max_length=64),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    q = db.query(AdminAuditLog)
    if action:
        q = q.filter(AdminAuditLog.action == action)
    total = q.count()
    rows = q.order_by(AdminAuditLog.id.desc()).offset(offset).limit(limit).all()
    return {"total": total, "entries": [{
        "id": r.id, "actorId": r.actor_id, "action": r.action, "targetType": r.target_type, "targetId": r.target_id,
        "detail": json.loads(r.detail_json or "{}"), "createdAt": _iso(r.created_at)} for r in rows]}


@router.get("/email-events")
def email_events(
    status_filter: str = Query(default="", alias="status", pattern="^(|accepted|delivered|delayed|bounced|complained|rejected|failed|logged|disabled)$"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    q = db.query(EmailEvent)
    if status_filter:
        q = q.filter(EmailEvent.status == status_filter)
    total = q.count()
    rows = q.order_by(EmailEvent.id.desc()).offset(offset).limit(limit).all()
    return {"total": total, "events": [{
        "id": r.id, "userId": r.user_id, "kind": r.kind, "recipient": r.recipient_masked, "backend": r.backend,
        "status": r.status, "error": r.error, "attempts": r.attempts, "createdAt": _iso(r.created_at),
        "updatedAt": _iso(r.updated_at)} for r in rows]}
