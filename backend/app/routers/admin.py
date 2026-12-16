import json
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Application, CandidateProfile, GovtJob, PrivateJob, User
from ..schemas import GovtJobCreateRequest, GovtJobUpdateRequest
from ..security import require_role
from ..seed_data import seed_govt_jobs
from ..serializers import govt_job_to_dict

router = APIRouter(prefix="/api/admin", tags=["Admin"])


@router.get("/stats")
def admin_stats(
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    return {
        "govtJobs": db.query(GovtJob).count(),
        "privateJobs": db.query(PrivateJob).count(),
        "candidates": db.query(CandidateProfile).count(),
        "customJobs": db.query(PrivateJob).filter(PrivateJob.custom.is_(True)).count(),
        "applications": db.query(Application).count(),
        "users": db.query(User).count(),
    }


@router.post("/govt", status_code=status.HTTP_201_CREATED)
def create_govt_job(
    payload: GovtJobCreateRequest,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    g = GovtJob(
        id="g_" + uuid.uuid4().hex[:8],
        name=payload.name.strip(),
        org=payload.org.strip(),
        posts_json=json.dumps([p.strip() for p in payload.posts if p.strip()]),
        qual_min=float(payload.qual.min),
        qual_any_json=json.dumps(payload.qual.any) if payload.qual.any else None,
        qual_text=payload.qual.text.strip(),
        need_all=payload.needAll,
        age_min=int(payload.age[0]),
        age_max=int(payload.age[1]),
        no_relax=payload.noRelax,
        skills_json=json.dumps([s.strip().lower() for s in payload.skills if s.strip()]),
        pay=payload.pay.strip(),
        sector=payload.sector.strip() or "Govt",
        vac=int(payload.vac),
    )
    db.add(g)
    db.commit()
    db.refresh(g)
    return {"govtJob": govt_job_to_dict(g)}


@router.put("/govt/{govt_id}")
def update_govt_job(
    govt_id: str,
    payload: GovtJobUpdateRequest,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    g = db.query(GovtJob).filter(GovtJob.id == govt_id).first()
    if not g:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Government notification not found")

    if payload.name is not None:
        g.name = payload.name.strip()
    if payload.org is not None:
        g.org = payload.org.strip()
    if payload.posts is not None:
        g.posts_json = json.dumps(payload.posts)
    if payload.sector is not None:
        g.sector = payload.sector.strip()
    if payload.qual is not None:
        g.qual_min = float(payload.qual.min)
        g.qual_any_json = json.dumps(payload.qual.any) if payload.qual.any else None
        g.qual_text = payload.qual.text.strip()
    if payload.needAll is not None:
        g.need_all = payload.needAll
    if payload.age is not None and len(payload.age) == 2:
        g.age_min = int(payload.age[0])
        g.age_max = int(payload.age[1])
    if payload.noRelax is not None:
        g.no_relax = payload.noRelax
    if payload.skills is not None:
        g.skills_json = json.dumps([s.strip().lower() for s in payload.skills if s.strip()])
    if payload.pay is not None:
        g.pay = payload.pay.strip()
    if payload.vac is not None:
        g.vac = int(payload.vac)

    db.commit()
    db.refresh(g)
    return {"govtJob": govt_job_to_dict(g)}


@router.delete("/govt/{govt_id}")
def delete_govt_job(
    govt_id: str,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    g = db.query(GovtJob).filter(GovtJob.id == govt_id).first()
    if not g:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Government notification not found")
    db.delete(g)
    db.commit()
    return {"deleted": True, "id": govt_id}


@router.post("/govt/reset")
def reset_govt_jobs(
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    db.query(GovtJob).delete()
    db.flush()
    seed_govt_jobs(db)
    db.commit()
    rows = [govt_job_to_dict(g) for g in db.query(GovtJob).all()]
    return {"reset": True, "count": len(rows), "jobs": rows}
