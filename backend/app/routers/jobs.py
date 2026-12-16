from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import CandidateProfile, GovtJob, PrivateJob, User
from ..security import get_current_user, get_optional_user
from ..serializers import govt_job_to_dict, private_job_to_dict, profile_to_dict
from ..services.catalog import get_bundle, get_degrees_map
from ..services.matcher import (
    batch_semantic_similarity,
    eval_govt,
    eval_private,
    govt_job_text,
    match_all_jobs,
    private_job_text,
    profile_semantic_text,
)

router = APIRouter(prefix="/api", tags=["Jobs & Matching"])


@router.get("/catalog")
def get_catalog():
    bundle = get_bundle()
    return {
        "levels": bundle["LEVELS"],
        "degrees": bundle["DEGREES"],
        "skills": list(bundle["SKILLS"].keys()),
        "companies": bundle["COMPANIES"],
        "roles": bundle["ROLES"],
    }


@router.get("/companies")
def list_companies(db: Session = Depends(get_db)):
    bundle = get_bundle()
    companies = bundle["COMPANIES"]
    jobs = db.query(PrivateJob).all()
    counts: dict[str, dict] = {}
    for j in jobs:
        if j.company not in counts:
            co = companies.get(j.company, {"name": j.company_name, "color": j.company_color, "hq": j.location, "sector": j.dept})
            counts[j.company] = {"id": j.company, **co, "count": 0}
        counts[j.company]["count"] += 1
    ordered = sorted(counts.values(), key=lambda c: c["count"], reverse=True)
    return {"companies": ordered}


@router.get("/degrees")
def list_degrees():
    return {"degrees": get_bundle()["DEGREES"]}


@router.get("/degrees/{degree_id}/jobs")
def degree_to_jobs(degree_id: str, db: Session = Depends(get_db)):
    deg_map = get_degrees_map()
    if degree_id not in deg_map:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Degree not found")
    deg = deg_map[degree_id]
    roles = [r for r in get_bundle()["ROLES"] if degree_id in r["d"]]
    govt_rows = [govt_job_to_dict(g) for g in db.query(GovtJob).all()]

    eligible_gov = []
    cond_gov = []
    for g in govt_rows:
        qual = g["qual"]
        qual_any = qual.get("any")
        has_any = (degree_id in qual_any) if qual_any else True
        need_all = bool(g.get("needAll", False))
        ok = (has_any and (not need_all or deg["level"] >= qual["min"])) if qual_any else (deg["level"] >= qual["min"])
        needs_more = bool(qual_any and has_any and need_all and deg["level"] < qual["min"])
        if ok:
            eligible_gov.append(g)
        elif needs_more:
            cond_gov.append(g)

    return {
        "degree": deg,
        "roles": roles,
        "govtEligible": eligible_gov,
        "govtConditional": cond_gov,
    }


@router.get("/jobs/private")
def list_private_jobs(
    q: str = Query(default=""),
    company: str = Query(default=""),
    dept: str = Query(default=""),
    level: Optional[int] = Query(default=None),
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    rows = [private_job_to_dict(j) for j in db.query(PrivateJob).all()]
    ql = q.strip().lower()
    filtered = []
    for j in rows:
        if ql and ql not in f"{j['title']} {j['companyName']} {' '.join(j['skills'])} {j['location']}".lower():
            continue
        if company and j["company"] != company:
            continue
        if dept and j["dept"] != dept:
            continue
        if level is not None and j["level"] != level:
            continue
        filtered.append(j)

    prof_row = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first() if user else None
    if prof_row:
        profile = profile_to_dict(prof_row)
        sims, engine = batch_semantic_similarity(
            profile_semantic_text(profile),
            [private_job_text(j) for j in filtered],
        )
        results = [eval_private(profile, j, s) for j, s in zip(filtered, sims)]
        results.sort(key=lambda r: r["score"], reverse=True)
        return {"jobs": results, "total": len(results), "matched": True, "engine": engine}

    filtered.sort(key=lambda j: j["posted"])
    return {"jobs": filtered, "total": len(filtered), "matched": False}


@router.get("/jobs/govt")
def list_govt_jobs(
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    govt_rows = [govt_job_to_dict(g) for g in db.query(GovtJob).all()]
    prof_row = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first() if user else None
    if prof_row:
        profile = profile_to_dict(prof_row)
        sims, engine = batch_semantic_similarity(
            profile_semantic_text(profile),
            [govt_job_text(g) for g in govt_rows],
        )
        evals = [eval_govt(profile, g, s) for g, s in zip(govt_rows, sims)]
        return {"jobs": govt_rows, "evaluations": evals, "matched": True, "engine": engine}
    return {"jobs": govt_rows, "evaluations": None, "matched": False}


@router.get("/matches")
def get_matches(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prof_row = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    if not prof_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Upload or analyze a resume first")

    profile = profile_to_dict(prof_row)
    priv_jobs = [private_job_to_dict(j) for j in db.query(PrivateJob).all()]
    govt_jobs = [govt_job_to_dict(g) for g in db.query(GovtJob).all()]
    res = match_all_jobs(profile, priv_jobs, govt_jobs)
    return {"profile": profile, **res}
