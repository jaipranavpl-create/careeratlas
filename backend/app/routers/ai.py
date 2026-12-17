"""AI-assisted features. Every endpoint requires sign-in and the user's explicit AI consent."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import AIUsage, CandidateProfile, PrivateJob, User
from ..schemas import AIRoleRequest
from ..security import get_current_user, require_role
from ..serializers import private_job_to_dict, profile_to_dict
from ..services.ai import service as ai
from ..services.ai.guard import redact_pii
from ..services.catalog import get_bundle, get_degrees_map
from ..services.matcher import batch_semantic_similarity, eval_private, private_job_text, profile_semantic_text
from ..services.roadmap_assistant import build_private_roadmap

router = APIRouter(prefix="/api", tags=["AI assistance"])


def _error(exc: ai.AIUnavailable) -> JSONResponse:
    return JSONResponse(status_code=exc.http_status, content={"detail": exc.message, "code": exc.code})


def _profile(db: Session, user: User) -> dict:
    row = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Upload or analyze a resume first")
    return profile_to_dict(row)


def _degree_names(ids):
    dm = get_degrees_map()
    return [dm.get(d, {}).get("name", d) for d in ids or []]


def _role_job(db: Session, req: AIRoleRequest) -> dict:
    if req.job_id:
        row = db.query(PrivateJob).filter(PrivateJob.id == req.job_id).first()
        if not row:
            raise HTTPException(status_code=404, detail="Job not found")
        return private_job_to_dict(row)
    roles = get_bundle()["ROLES"]
    role = next((r for r in roles if r["t"] == req.role), None)
    if not role:
        raise HTTPException(status_code=400, detail="Give a job_id or a role title from the catalogue")
    return {"id": "role", "title": role["t"], "level": role["lv"], "minExp": role["x"], "degrees": role["d"],
            "skills": role["s"], "dept": role["dept"]}


@router.get("/ai/status")
def ai_status(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {**ai.status(), "consent": ai.has_consent(db, user), "usedToday": ai.usage_today(db, user.id)}


@router.post("/ai/resume-review")
def resume_review(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prof = _profile(db, user)
    text = prof.get("resume_text", "")
    ctx = {"profile": ai.minimal_profile(prof), "resumeText": redact_pii(text, prof.get("name"))[:6000]}
    try:
        return ai.run_feature(db, user, "resume_review", ctx, source_text=text,
                              task="Review this resume. Give strengths, weaknesses, concrete rewrite suggestions "
                                   "(quote the original line in 'original') and ATS suggestions.")
    except ai.AIUnavailable as exc:
        return _error(exc)


@router.post("/ai/match-explanation")
def match_explanation(req: AIRoleRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prof = _profile(db, user)
    job = _role_job(db, req)
    sims, engine = batch_semantic_similarity(profile_semantic_text(prof), [private_job_text(job)])
    ev = eval_private(prof, job, sims[0])
    ctx = {
        "profile": ai.minimal_profile(prof),
        "job": {"title": job["title"], "department": job.get("dept"), "requiredSkills": job.get("skills", []),
                "preferredDegrees": _degree_names(job.get("degrees")), "minExperienceYears": job.get("minExp")},
        "computedMatch": {"score": ev["score"], "bucket": ev["bucket"], "components": ev["components"],
                          "missingSkills": ev["missingSkills"], "ruleExplanation": ev["explanation"], "semanticEngine": engine},
    }
    try:
        out = ai.run_feature(db, user, "match_explanation", ctx,
                             task="Explain in plain language why this computed match score is what it is, and the most useful next steps.")
        out["computedMatch"] = ctx["computedMatch"]
        return out
    except ai.AIUnavailable as exc:
        return _error(exc)


@router.post("/ai/skill-gap-roadmap")
def skill_gap_roadmap(req: AIRoleRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prof = _profile(db, user)
    job = _role_job(db, req)
    rm = build_private_roadmap(prof, job["title"]) if not req.job_id else None
    ev = eval_private(prof, job)
    ctx = {
        "profile": ai.minimal_profile(prof),
        "targetRole": job["title"],
        "missingSkills": ev["missingSkills"],
        "partialSkills": [d["s"] for d in ev["sm"]["detail"] if d["st"] == "partial"],
        "experienceGapYears": max(0.0, float(job.get("minExp") or 0) - float(prof.get("years") or 0)),
        "ruleBasedPhases": [p.get("title") for p in (rm or {}).get("phases", [])][:6],
    }
    try:
        return ai.run_feature(db, user, "skill_gap_roadmap", ctx,
                              task="Create a realistic week-by-week learning roadmap that closes the missing skills for the target role.")
    except ai.AIUnavailable as exc:
        return _error(exc)


@router.post("/ai/interview-prep")
def interview_prep(req: AIRoleRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prof = _profile(db, user)
    job = _role_job(db, req)
    ctx = {"profile": ai.minimal_profile(prof),
           "role": {"title": job["title"], "requiredSkills": job.get("skills", []), "minExperienceYears": job.get("minExp")}}
    try:
        return ai.run_feature(db, user, "interview_prep", ctx,
                              task="Prepare this candidate for an interview for the role: likely technical and behavioural "
                                   "questions grounded in their actual experience, topics to revise, and questions to ask.")
    except ai.AIUnavailable as exc:
        return _error(exc)


@router.get("/admin/ai-usage")
def ai_usage(days: int = 7, user: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    since = datetime.now(timezone.utc) - timedelta(days=max(1, min(days, 90)))
    rows = (
        db.query(AIUsage.feature, AIUsage.provider, AIUsage.status,
                 func.count(AIUsage.id), func.sum(AIUsage.input_tokens), func.sum(AIUsage.output_tokens),
                 func.sum(AIUsage.cost_usd), func.avg(AIUsage.latency_ms))
        .filter(AIUsage.created_at >= since)
        .group_by(AIUsage.feature, AIUsage.provider, AIUsage.status)
        .all()
    )
    items = [{"feature": f, "provider": p, "status": s, "calls": int(c), "inputTokens": int(ti or 0),
              "outputTokens": int(to or 0), "costUsd": round(float(cost), 6) if cost is not None else None,
              "avgLatencyMs": int(lat or 0)} for f, p, s, c, ti, to, cost, lat in rows]
    return {"days": days, "items": items, "status": ai.status(),
            "totalCalls": sum(i["calls"] for i in items),
            "totalCostUsd": round(sum(i["costUsd"] or 0 for i in items), 6),
            "costKnown": all(i["costUsd"] is not None for i in items if i["status"] == "ok")}
