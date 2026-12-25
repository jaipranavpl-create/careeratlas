import json
import logging
import re
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from .. import config
from ..database import get_db
from ..models import Application, CandidateProfile, PrivateJob, RecruiterCandidateStatus, User, UserPreference
from ..schemas import (
    CandidateCompareRequest,
    PrivateJobCreateRequest,
    PrivateJobUpdateRequest,
    RecruiterStatusUpdateRequest,
)
from ..security import require_role, require_verified_role
from ..serializers import private_job_to_dict, profile_to_dict, recruiter_profile_view
from ..services import storage
from ..services.catalog import get_bundle, normalize_skill
from ..services.matcher import batch_semantic_similarity, eval_private, private_job_text, profile_semantic_text
from ..services.notify import notify

log = logging.getLogger("careeratlas.recruiter")

router = APIRouter(prefix="/api", tags=["Recruiter"])


def _require_owner(job: PrivateJob, user: User) -> None:
    """Recruiters may change only the postings they created; admins may change any."""
    if user.role != "admin" and job.recruiter_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only change job posts you created")


@router.get("/recruiter/jobs")
def recruiter_jobs(
    user: User = Depends(require_role("recruiter", "admin")),
    db: Session = Depends(get_db),
):
    """A recruiter's own postings (admins: every recruiter posting). In demo deployments the
    catalogue's representative roles are added so the sample workspace has data."""
    q = db.query(PrivateJob).filter(PrivateJob.custom.is_(True))
    if user.role != "admin":
        q = q.filter(PrivateJob.recruiter_id == user.id)
    custom = [private_job_to_dict(j) for j in q.order_by(PrivateJob.created_at.desc()).all()]
    if not (config.SHOW_SAMPLE_CANDIDATES or user.role == "admin"):
        return {"jobs": custom}
    roles_count = len(get_bundle()["ROLES"])
    rep_ids = [f"p{i}_0" for i in range(roles_count)]
    reps = [private_job_to_dict(j) for j in db.query(PrivateJob).filter(PrivateJob.id.in_(rep_ids)).all()]
    rep_map = {j["id"]: j for j in reps}
    ordered_reps = [rep_map[rid] for rid in rep_ids if rid in rep_map]
    return {"jobs": custom + ordered_reps}


def _normalize_skills(raw_skills: list[str]) -> list[str]:
    norm_skills = []
    seen = set()
    for raw in raw_skills:
        s = normalize_skill(raw)
        if s and s not in seen:
            seen.add(s)
            norm_skills.append(s)
    return norm_skills


def _preferred(raw_pref: list[str], required: list[str]) -> list[str]:
    """Normalised preferred skills, minus any that are already required (required wins)."""
    req = set(_normalize_skills(required))
    return [x for x in _normalize_skills(raw_pref or []) if x not in req]


@router.post("/jobs/private", status_code=status.HTTP_201_CREATED)
def create_private_job(
    payload: PrivateJobCreateRequest,
    user: User = Depends(require_verified_role("recruiter", "admin")),
    db: Session = Depends(get_db),
):
    slug = re.sub(r"\W+", "_", payload.companyName.strip().lower()).strip("_") or "company"
    job = PrivateJob(
        id="c" + uuid.uuid4().hex[:8],
        title=payload.title.strip(),
        company="custom_" + slug,
        company_name=payload.companyName.strip(),
        company_color="#172C49",
        level=payload.level,
        min_exp=float(payload.minExp),
        degrees_json=json.dumps(payload.degrees),
        skills_json=json.dumps(_normalize_skills(payload.skills)),
        preferred_skills_json=json.dumps(_preferred(payload.preferredSkills, payload.skills)),
        salary_min=float(payload.salary[0]),
        salary_max=float(payload.salary[1]),
        dept=payload.dept.strip() or "General",
        location=payload.location.strip() or "India",
        job_type=payload.type,
        posted_days=0,
        openings=payload.openings,
        description=payload.desc.strip(),
        custom=True,
        recruiter_id=user.id,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return {"job": private_job_to_dict(job)}


@router.put("/jobs/private/{job_id}")
def update_private_job(
    job_id: str,
    payload: PrivateJobUpdateRequest,
    user: User = Depends(require_role("recruiter", "admin")),
    db: Session = Depends(get_db),
):
    job = db.query(PrivateJob).filter(PrivateJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    if not job.custom and user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only custom recruiter posts can be edited by recruiters")
    _require_owner(job, user)

    if payload.title is not None:
        job.title = payload.title.strip()
    if payload.companyName is not None:
        job.company_name = payload.companyName.strip()
    if payload.dept is not None:
        job.dept = payload.dept.strip() or "General"
    if payload.location is not None:
        job.location = payload.location.strip() or "India"
    if payload.level is not None:
        job.level = int(payload.level)
    if payload.minExp is not None:
        job.min_exp = float(payload.minExp)
    if payload.salary is not None:
        job.salary_min = float(payload.salary[0])
        job.salary_max = float(payload.salary[1])
    if payload.skills is not None:
        job.skills_json = json.dumps(_normalize_skills(payload.skills))
    if payload.preferredSkills is not None or payload.skills is not None:
        pref = payload.preferredSkills if payload.preferredSkills is not None else json.loads(job.preferred_skills_json or "[]")
        job.preferred_skills_json = json.dumps(_preferred(pref, json.loads(job.skills_json or "[]")))
    if payload.degrees is not None:
        job.degrees_json = json.dumps(payload.degrees)
    if payload.desc is not None:
        job.description = payload.desc.strip()
    if payload.openings is not None:
        job.openings = int(payload.openings)
    if payload.type is not None:
        job.job_type = payload.type

    db.commit()
    db.refresh(job)
    return {"job": private_job_to_dict(job)}


@router.delete("/jobs/private/{job_id}")
def delete_private_job(
    job_id: str,
    user: User = Depends(require_role("recruiter", "admin")),
    db: Session = Depends(get_db),
):
    job = db.query(PrivateJob).filter(PrivateJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    if not job.custom and user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only custom recruiter posts can be deleted")
    _require_owner(job, user)
    db.query(RecruiterCandidateStatus).filter(RecruiterCandidateStatus.job_id == job_id).delete()
    db.delete(job)
    db.commit()
    return {"deleted": True, "id": job_id}


# ------------------------------------------------------------------ candidate access ----
#
# Who a recruiter can see for a job (Phase 2 privacy model):
#   * applicants   - candidates who applied to THIS job; only the job's owner (or an admin)
#   * discoverable - candidates who opted in to discovery (Settings -> "Visible in recruiter
#                    searches"); parsed summary only, contact details only if they allow contact
#   * sample       - synthetic seeded profiles, only when SHOW_SAMPLE_CANDIDATES (demo mode)
# Everyone else is invisible, including through direct API calls by profile id.

def _job_access(db: Session, job_id: str, user: User) -> tuple[PrivateJob, bool]:
    """Return (job, is_owner_view). 404 for unknown jobs, 403 for another recruiter's job."""
    job = db.query(PrivateJob).filter(PrivateJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    if user.role == "admin" or (job.recruiter_id is not None and job.recruiter_id == user.id):
        return job, True
    if job.recruiter_id is None and not job.custom and config.SHOW_SAMPLE_CANDIDATES:
        return job, False  # shared catalogue role in the demo workspace: no applicant access
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only view candidates for job posts you created")


def _visible_profiles(db: Session, job: PrivateJob, owner_view: bool) -> list[tuple[CandidateProfile, str, bool]]:
    seen: dict[int, tuple[CandidateProfile, str, bool]] = {}
    if owner_view:
        applicant_ids = [r[0] for r in db.query(Application.user_id)
                         .filter(Application.job_id == job.id, Application.kind == "private").all()]
        if applicant_ids:
            rows = (db.query(CandidateProfile).join(User, User.id == CandidateProfile.user_id)
                    .filter(CandidateProfile.user_id.in_(applicant_ids), User.is_active.is_(True)).all())
            for p in rows:
                seen[p.id] = (p, "applicant", True)
    disc = (db.query(CandidateProfile, UserPreference.allow_recruiter_contact)
            .join(User, User.id == CandidateProfile.user_id)
            .join(UserPreference, UserPreference.user_id == User.id)
            .filter(User.is_active.is_(True), User.role == "candidate",
                    UserPreference.profile_visible.is_(True), UserPreference.discoverable_at.isnot(None))
            .all())
    for p, contact in disc:
        seen.setdefault(p.id, (p, "discoverable", bool(contact)))
    if config.SHOW_SAMPLE_CANDIDATES:
        for p in db.query(CandidateProfile).filter(CandidateProfile.is_pool.is_(True)).all():
            seen.setdefault(p.id, (p, "sample", True))
    return list(seen.values())


def _ranked_candidates(db: Session, job: PrivateJob, owner_view: bool) -> list[dict]:
    job_dict = private_job_to_dict(job)
    visible = _visible_profiles(db, job, owner_view)
    status_rows = {
        r.candidate_profile_id: r.status
        for r in db.query(RecruiterCandidateStatus).filter(RecruiterCandidateStatus.job_id == job.id).all()
    }
    full = [profile_to_dict(p) for p, _, _ in visible]  # scoring uses the full parsed profile
    sims, engine = batch_semantic_similarity(private_job_text(job_dict), [profile_semantic_text(p) for p in full])

    ranked = []
    for (row, relation, contact), prof, sim in zip(visible, full, sims):
        ev = eval_private(prof, job_dict, sim)
        ev.pop("job", None)  # the job is returned once at the top level
        ranked.append({
            "profile": recruiter_profile_view(row, relation, contact),
            "evaluation": ev,
            "status": status_rows.get(row.id, "New"),
            "engine": engine,
        })
    ranked.sort(key=lambda x: (-x["evaluation"]["score"], x["profile"]["id"]))
    return ranked


def _visible_profile(db: Session, job: PrivateJob, owner_view: bool, profile_id: int) -> tuple[CandidateProfile, str, bool]:
    for row in _visible_profiles(db, job, owner_view):
        if row[0].id == profile_id:
            return row
    # same answer whether the profile does not exist or is private: no existence oracle
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Candidate profile not found")


@router.get("/recruiter/jobs/{job_id}/candidates")
def get_job_candidates(
    job_id: str,
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(require_role("recruiter", "admin")),
    db: Session = Depends(get_db),
):
    job, owner_view = _job_access(db, job_id, user)
    ranked = _ranked_candidates(db, job, owner_view)
    shortlisted_count = sum(1 for r in ranked if r["status"] in ("Shortlisted", "Interview", "Offer"))
    avg_score = round(sum(r["evaluation"]["score"] for r in ranked) / len(ranked)) if ranked else 0
    return {
        "job": private_job_to_dict(job),
        "candidates": ranked[offset:offset + limit],
        "stats": {
            "total": len(ranked),
            "applicants": sum(1 for r in ranked if r["profile"]["relation"] == "applicant"),
            "avgScore": avg_score,
            "shortlisted": shortlisted_count,
            "timeSavedMinutes": len(ranked) * 6,
        },
        "page": {"limit": limit, "offset": offset, "total": len(ranked)},
    }


@router.post("/recruiter/jobs/{job_id}/compare")
def compare_candidates(
    job_id: str,
    payload: CandidateCompareRequest,
    user: User = Depends(require_role("recruiter", "admin")),
    db: Session = Depends(get_db),
):
    job, owner_view = _job_access(db, job_id, user)
    ranked = _ranked_candidates(db, job, owner_view)
    id_set = set(payload.profileIds)
    selected = [item for item in ranked if item["profile"]["id"] in id_set]
    return {"job": private_job_to_dict(job), "candidates": selected}


def _sync_candidate_application(db: Session, prof: CandidateProfile, job: PrivateJob, new_status: str,
                                background: BackgroundTasks) -> None:
    """Mirror the recruiter's decision into the candidate's own tracker, but only for an
    application the candidate actually made. A recruiter can never create applications."""
    if not prof.user_id:
        return
    app_row = (
        db.query(Application)
        .filter(Application.user_id == prof.user_id, Application.job_id == job.id)
        .first()
    )
    if not app_row:
        return
    mapped = "Under Review" if new_status == "New" else new_status
    if app_row.status == mapped:
        return
    app_row.status = mapped
    cand = db.query(User).filter(User.id == prof.user_id).first()
    if cand:
        notify(db, background, cand, "application_status",
               f"Update on your application: {job.title}",
               f"Your application for {job.title} at {job.company_name} is now: {mapped}.", "#/tracker")


def _set_status(db: Session, job: PrivateJob, prof: CandidateProfile, new_status: str) -> None:
    rec = (
        db.query(RecruiterCandidateStatus)
        .filter(RecruiterCandidateStatus.job_id == job.id, RecruiterCandidateStatus.candidate_profile_id == prof.id)
        .first()
    )
    if not rec:
        db.add(RecruiterCandidateStatus(job_id=job.id, candidate_profile_id=prof.id, status=new_status))
    else:
        rec.status = new_status


@router.post("/recruiter/jobs/{job_id}/auto-shortlist")
def auto_shortlist(
    job_id: str,
    background: BackgroundTasks,
    user: User = Depends(require_role("recruiter", "admin")),
    db: Session = Depends(get_db),
):
    job, owner_view = _job_access(db, job_id, user)
    ranked = _ranked_candidates(db, job, owner_view)
    by_id = {p.id: p for p, _, _ in _visible_profiles(db, job, owner_view)}

    count = 0
    for item in ranked:
        if count >= 3:
            break
        # a high score never replaces a mandatory degree (see matcher.eval_private)
        if item["evaluation"]["score"] >= 60 and item["status"] == "New" and item["evaluation"]["eligibility"]["eligible"]:
            prof_row = by_id.get(item["profile"]["id"])
            if not prof_row:
                continue
            _set_status(db, job, prof_row, "Shortlisted")
            _sync_candidate_application(db, prof_row, job, "Shortlisted", background)
            count += 1

    db.commit()
    return {"shortlistedCount": count}


@router.patch("/recruiter/jobs/{job_id}/candidates/{profile_id}/status")
def update_candidate_status(
    job_id: str,
    profile_id: int,
    payload: RecruiterStatusUpdateRequest,
    background: BackgroundTasks,
    user: User = Depends(require_role("recruiter", "admin")),
    db: Session = Depends(get_db),
):
    job, owner_view = _job_access(db, job_id, user)
    prof, _, _ = _visible_profile(db, job, owner_view, profile_id)
    _set_status(db, job, prof, payload.status)
    _sync_candidate_application(db, prof, job, payload.status, background)
    db.commit()
    return {"jobId": job_id, "profileId": profile_id, "status": payload.status}


@router.get("/recruiter/jobs/{job_id}/candidates/{profile_id}/resume")
def download_applicant_resume(
    job_id: str,
    profile_id: int,
    user: User = Depends(require_role("recruiter", "admin")),
    db: Session = Depends(get_db),
):
    """Original resume file of a candidate who APPLIED to this recruiter's job. Never available
    for discoverable-only candidates or for other recruiters' jobs."""
    job, owner_view = _job_access(db, job_id, user)
    prof, relation, _ = _visible_profile(db, job, owner_view, profile_id)
    backend = storage.get_storage()
    if relation != "applicant" or not prof.resume_file_key or backend is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No resume file available for this candidate")
    log.info("Resume file accessed: recruiter=%s job=%s profile=%s", user.id, job.id, prof.id)  # audit trail, no PII
    url = backend.download_url(prof.resume_file_key, prof.resume_file_name or "resume")
    if url:
        return {"url": url, "expiresInSeconds": 300}
    try:
        data = backend.get(prof.resume_file_key)
    except storage.StorageError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored resume file is unavailable")
    ext = prof.resume_file_type or "txt"
    return Response(content=data, media_type=storage.CONTENT_TYPES.get(ext, "application/octet-stream"),
                    headers={"Content-Disposition": f'attachment; filename="resume.{ext}"', "Cache-Control": "no-store"})
