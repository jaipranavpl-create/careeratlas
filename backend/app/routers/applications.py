import uuid
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Application, CandidateProfile, GovtJob, PrivateJob, RecruiterCandidateStatus, User
from ..schemas import ApplicationCreateRequest, ApplicationStatusUpdateRequest
from ..security import get_current_user, require_verified
from ..serializers import application_to_dict, govt_job_to_dict, private_job_to_dict, profile_to_dict
from ..services.matcher import score_govt, score_private
from ..services.notify import notify

router = APIRouter(prefix="/api/applications", tags=["Applications"])

STAGES = ["Applied", "Under Review", "Shortlisted", "Interview", "Offer"]


def _recruiter_controlled(db: Session, app_row: Application) -> bool:
    """Applications to a recruiter's own posting are moved through the pipeline by that
    recruiter only. Government jobs and catalogue roles are external, so the candidate tracks
    their progress personally."""
    if app_row.kind != "private":
        return False
    job = db.query(PrivateJob).filter(PrivateJob.id == app_row.job_id).first()
    return bool(job and job.recruiter_id is not None)


@router.get("")
def list_applications(
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Application).filter(Application.user_id == user.id)
    total = q.count()
    rows = q.order_by(Application.created_at.desc(), Application.id).offset(offset).limit(limit).all()
    out = []
    for a in rows:
        d = application_to_dict(a)
        d["recruiterManaged"] = _recruiter_controlled(db, a)
        out.append(d)
    return {"applications": out, "total": total}


@router.post("", status_code=status.HTTP_201_CREATED)
def apply_to_job(
    payload: ApplicationCreateRequest,
    background: BackgroundTasks,
    user: User = Depends(require_verified),
    db: Session = Depends(get_db),
):
    if user.role != "candidate":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only candidate accounts can apply to jobs")
    existing = (
        db.query(Application)
        .filter(Application.user_id == user.id, Application.job_id == payload.jobId)
        .first()
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Already applied")

    prof_row = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    profile = profile_to_dict(prof_row) if prof_row else None

    # payload.score is ignored on purpose: the score shown to recruiters is computed here
    owner = None
    if payload.kind == "private":
        job = db.query(PrivateJob).filter(PrivateJob.id == payload.jobId).first()
        if not job:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Private job not found")
        title, company = job.title, job.company_name
        if job.recruiter_id and not profile:
            # the recruiter's list shows profiles, so an application without one would be invisible
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                                detail="Please add your resume before you apply: the recruiter sees your profile, and it is still empty.")
        score = score_private(profile, private_job_to_dict(job))["score"] if profile else 0
        if job.recruiter_id:
            owner = db.query(User).filter(User.id == job.recruiter_id, User.is_active.is_(True)).first()
    else:
        gjob = db.query(GovtJob).filter(GovtJob.id == payload.jobId).first()
        if not gjob:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Government job not found")
        title, company = gjob.name, gjob.org
        score = score_govt(profile, govt_job_to_dict(gjob))["score"] if profile else 0

    first_status = "Applied"
    if payload.kind == "private" and job.recruiter_id:
        # The recruiter may already have decided about this person (found in a search, or an earlier
        # application that was withdrawn): both sides must see the same status from the start
        decided = db.query(RecruiterCandidateStatus).filter(RecruiterCandidateStatus.job_id == job.id,
                                                            RecruiterCandidateStatus.candidate_profile_id == prof_row.id).first()
        if decided and decided.status == "Rejected":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="The recruiter has already closed your earlier application for this job.")
        if decided and decided.status in STAGES:
            first_status = decided.status

    app_row = Application(
        id="app_" + uuid.uuid4().hex[:10],
        user_id=user.id,
        kind=payload.kind,
        job_id=payload.jobId,
        title=title,
        company=company,
        score=int(score),
        applied_date=datetime.now().strftime("%d/%m/%Y"),
        status=first_status,
    )
    db.add(app_row)
    if owner is not None:
        notify(db, background, owner, "recruiter_new_applicant", f"New applicant for {title}",
               f"A candidate applied to your posting \"{title}\" (match score {int(score)}%). "
               "Open the Recruiter workspace to review the application.", "#/recruiter")
    if payload.kind == "private":
        if job.recruiter_id:
            notify(db, background, user, "application_submitted", f"Application submitted: {title}",
                   f"Your application for {title} at {company} was submitted.", "#/tracker")
        else:  # a catalogue record has no recruiter here: nothing was sent to an employer
            notify(db, background, user, "application_submitted", f"Added to your tracker: {title}",
                   f"{title} at {company} is saved in your tracker. Nothing was sent to the employer: apply on their own site.", "#/tracker")
    try:
        db.commit()
    except IntegrityError:
        # a concurrent duplicate request won the unique (user_id, job_id) constraint
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Already applied")
    db.refresh(app_row)
    out = application_to_dict(app_row)
    out["recruiterManaged"] = _recruiter_controlled(db, app_row)
    return {"application": out}


def _own_app(db: Session, app_id: str, user: User) -> Application:
    app_row = db.query(Application).filter(Application.id == app_id, Application.user_id == user.id).first()
    if not app_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    return app_row


def _self_tracked(db: Session, app_row: Application) -> None:
    if _recruiter_controlled(db, app_row):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="The recruiter updates the status of this application. You can withdraw it at any time.")


@router.patch("/{app_id}/advance")
def advance_application(
    app_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    app_row = _own_app(db, app_id, user)
    _self_tracked(db, app_row)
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
    app_row = _own_app(db, app_id, user)
    _self_tracked(db, app_row)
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
    app_row = _own_app(db, app_id, user)
    db.delete(app_row)
    db.commit()
    return {"deleted": True, "id": app_id}
