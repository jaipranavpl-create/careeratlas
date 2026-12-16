import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Application, CandidateProfile, GovtJob, PrivateJob, User
from ..schemas import ApplicationCreateRequest, ApplicationStatusUpdateRequest
from ..security import get_current_user
from ..serializers import application_to_dict, govt_job_to_dict, private_job_to_dict, profile_to_dict
from ..services.matcher import eval_govt, eval_private

router = APIRouter(prefix="/api/applications", tags=["Applications"])

STAGES = ["Applied", "Under Review", "Shortlisted", "Interview", "Offer"]


@router.get("")
def list_applications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(Application).filter(Application.user_id == user.id).order_by(Application.created_at.desc()).all()
    return {"applications": [application_to_dict(a) for a in rows]}


@router.post("", status_code=status.HTTP_201_CREATED)
def apply_to_job(
    payload: ApplicationCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(Application)
        .filter(Application.user_id == user.id, Application.job_id == payload.jobId)
        .first()
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Already applied")

    prof_row = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    profile = profile_to_dict(prof_row) if prof_row else None

    if payload.kind == "private":
        job = db.query(PrivateJob).filter(PrivateJob.id == payload.jobId).first()
        if not job:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Private job not found")
        title = job.title
        company = job.company_name
        score = payload.score if payload.score is not None else (
            eval_private(profile, private_job_to_dict(job))["score"] if profile else 0
        )
    else:
        gjob = db.query(GovtJob).filter(GovtJob.id == payload.jobId).first()
        if not gjob:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Government job not found")
        title = gjob.name
        company = gjob.org
        score = payload.score if payload.score is not None else (
            eval_govt(profile, govt_job_to_dict(gjob))["score"] if profile else 0
        )

    app_row = Application(
        id="app_" + uuid.uuid4().hex[:10],
        user_id=user.id,
        kind=payload.kind,
        job_id=payload.jobId,
        title=title,
        company=company,
        score=int(score),
        applied_date=datetime.now().strftime("%d/%m/%Y"),
        status="Applied",
    )
    db.add(app_row)
    db.commit()
    db.refresh(app_row)
    return {"application": application_to_dict(app_row)}


@router.patch("/{app_id}/advance")
def advance_application(
    app_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    app_row = db.query(Application).filter(Application.id == app_id, Application.user_id == user.id).first()
    if not app_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    if app_row.status in STAGES:
        idx = STAGES.index(app_row.status)
        if idx < len(STAGES) - 1:
            app_row.status = STAGES[idx + 1]
            db.commit()
            db.refresh(app_row)
    return {"application": application_to_dict(app_row)}


@router.patch("/{app_id}")
def update_application_status(
    app_id: str,
    payload: ApplicationStatusUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    app_row = db.query(Application).filter(Application.id == app_id, Application.user_id == user.id).first()
    if not app_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    app_row.status = payload.status
    db.commit()
    db.refresh(app_row)
    return {"application": application_to_dict(app_row)}


@router.delete("/{app_id}")
def withdraw_application(
    app_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    app_row = db.query(Application).filter(Application.id == app_id, Application.user_id == user.id).first()
    if not app_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    db.delete(app_row)
    db.commit()
    return {"deleted": True, "id": app_id}
