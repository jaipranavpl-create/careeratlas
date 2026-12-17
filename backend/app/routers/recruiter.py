import json
import re
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Application, CandidateProfile, PrivateJob, RecruiterCandidateStatus, User
from ..schemas import (
    CandidateCompareRequest,
    PrivateJobCreateRequest,
    PrivateJobUpdateRequest,
    RecruiterStatusUpdateRequest,
)
from ..security import require_role
from ..serializers import private_job_to_dict, profile_to_dict
from ..services.catalog import get_bundle, normalize_skill
from ..services.matcher import batch_semantic_similarity, eval_private, private_job_text, profile_semantic_text

router = APIRouter(prefix="/api", tags=["Recruiter"])


@router.get("/recruiter/jobs")
def recruiter_jobs(
    user: User = Depends(require_role("recruiter", "admin")),
    db: Session = Depends(get_db),
):
    custom = [private_job_to_dict(j) for j in db.query(PrivateJob).filter(PrivateJob.custom.is_(True)).order_by(PrivateJob.created_at.desc()).all()]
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


@router.post("/jobs/private", status_code=status.HTTP_201_CREATED)
def create_private_job(
    payload: PrivateJobCreateRequest,
    user: User = Depends(require_role("recruiter", "admin")),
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
    db.query(RecruiterCandidateStatus).filter(RecruiterCandidateStatus.job_id == job_id).delete()
    db.delete(job)
    db.commit()
    return {"deleted": True, "id": job_id}


def _ranked_candidates(db: Session, job_dict: dict) -> list[dict]:
    profiles = db.query(CandidateProfile).all()
    status_rows = {
        r.candidate_profile_id: r.status
        for r in db.query(RecruiterCandidateStatus).filter(RecruiterCandidateStatus.job_id == job_dict["id"]).all()
    }
    j_text = private_job_text(job_dict)
    prof_dicts = [profile_to_dict(p) for p in profiles]
    sims, engine = batch_semantic_similarity(j_text, [profile_semantic_text(p) for p in prof_dicts])

    ranked = []
    for p, sim in zip(prof_dicts, sims):
        ev = eval_private(p, job_dict, sim)
        ranked.append({
            "profile": p,
            "evaluation": ev,
            "status": status_rows.get(p["id"], "New"),
            "engine": engine,
        })
    ranked.sort(key=lambda x: x["evaluation"]["score"], reverse=True)
    return ranked


@router.get("/recruiter/jobs/{job_id}/candidates")
def get_job_candidates(
    job_id: str,
    user: User = Depends(require_role("recruiter", "admin")),
    db: Session = Depends(get_db),
):
    job = db.query(PrivateJob).filter(PrivateJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    job_dict = private_job_to_dict(job)
    ranked = _ranked_candidates(db, job_dict)
    shortlisted_count = sum(1 for r in ranked if r["status"] in ("Shortlisted", "Interview", "Offer"))
    avg_score = round(sum(r["evaluation"]["score"] for r in ranked) / len(ranked)) if ranked else 0
    return {
        "job": job_dict,
        "candidates": ranked,
        "stats": {
            "total": len(ranked),
            "avgScore": avg_score,
            "shortlisted": shortlisted_count,
            "timeSavedMinutes": len(ranked) * 6,
        },
    }


@router.post("/recruiter/jobs/{job_id}/compare")
def compare_candidates(
    job_id: str,
    payload: CandidateCompareRequest,
    user: User = Depends(require_role("recruiter", "admin")),
    db: Session = Depends(get_db),
):
    job = db.query(PrivateJob).filter(PrivateJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    job_dict = private_job_to_dict(job)
    ranked = _ranked_candidates(db, job_dict)
    id_set = set(payload.profileIds)
    selected = [item for item in ranked if item["profile"]["id"] in id_set]
    return {"job": job_dict, "candidates": selected}


def _sync_candidate_application(db: Session, prof: CandidateProfile, job: PrivateJob, new_status: str, score: int):
    if not prof.user_id:
        return
    app_row = (
        db.query(Application)
        .filter(Application.user_id == prof.user_id, Application.job_id == job.id)
        .first()
    )
    if not app_row and new_status != "New":
        app_row = Application(
            id="app_" + uuid.uuid4().hex[:10],
            user_id=prof.user_id,
            kind="private",
            job_id=job.id,
            title=job.title,
            company=job.company_name,
            score=score,
            applied_date=datetime.now().strftime("%d/%m/%Y"),
            status=new_status,
        )
        db.add(app_row)
    elif app_row:
        app_row.status = "Under Review" if new_status == "New" else new_status


@router.post("/recruiter/jobs/{job_id}/auto-shortlist")
def auto_shortlist(
    job_id: str,
    user: User = Depends(require_role("recruiter", "admin")),
    db: Session = Depends(get_db),
):
    job = db.query(PrivateJob).filter(PrivateJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    job_dict = private_job_to_dict(job)
    ranked = _ranked_candidates(db, job_dict)

    count = 0
    for item in ranked:
        if count >= 3:
            break
        if item["evaluation"]["score"] >= 60 and item["status"] == "New":
            pid = item["profile"]["id"]
            rec = (
                db.query(RecruiterCandidateStatus)
                .filter(RecruiterCandidateStatus.job_id == job_id, RecruiterCandidateStatus.candidate_profile_id == pid)
                .first()
            )
            if not rec:
                rec = RecruiterCandidateStatus(job_id=job_id, candidate_profile_id=pid, status="Shortlisted")
                db.add(rec)
            else:
                rec.status = "Shortlisted"
            prof_row = db.query(CandidateProfile).filter(CandidateProfile.id == pid).first()
            if prof_row:
                _sync_candidate_application(db, prof_row, job, "Shortlisted", item["evaluation"]["score"])
            count += 1

    db.commit()
    return {"shortlistedCount": count}


@router.patch("/recruiter/jobs/{job_id}/candidates/{profile_id}/status")
def update_candidate_status(
    job_id: str,
    profile_id: int,
    payload: RecruiterStatusUpdateRequest,
    user: User = Depends(require_role("recruiter", "admin")),
    db: Session = Depends(get_db),
):
    job = db.query(PrivateJob).filter(PrivateJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    prof = db.query(CandidateProfile).filter(CandidateProfile.id == profile_id).first()
    if not prof:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Candidate profile not found")

    rec = (
        db.query(RecruiterCandidateStatus)
        .filter(RecruiterCandidateStatus.job_id == job_id, RecruiterCandidateStatus.candidate_profile_id == profile_id)
        .first()
    )
    if not rec:
        rec = RecruiterCandidateStatus(job_id=job_id, candidate_profile_id=profile_id, status=payload.status)
        db.add(rec)
    else:
        rec.status = payload.status

    score = eval_private(profile_to_dict(prof), private_job_to_dict(job))["score"]
    _sync_candidate_application(db, prof, job, payload.status, score)

    db.commit()
    return {"jobId": job_id, "profileId": profile_id, "status": payload.status}
