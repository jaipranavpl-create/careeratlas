import json
import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (
    Application,
    CandidateProfile,
    CatalogDegree,
    CatalogSkill,
    DataSource,
    EligibilityRule,
    GovtJob,
    PrivateJob,
    User,
)
from ..schemas import (
    AdminUserUpdateRequest,
    CatalogDegreeCreateRequest,
    CatalogSkillCreateRequest,
    DataSourceCreateRequest,
    EligibilityRuleUpdateRequest,
    GovtJobCreateRequest,
    GovtJobUpdateRequest,
)
from ..security import require_role
from ..seed_data import READ_ONLY_RULES, seed_govt_jobs
from ..services import matcher
from ..services.audit import audit
from ..services.catalog import load_custom_skills
from ..serializers import (
    degree_to_dict,
    govt_job_to_dict,
    private_job_to_dict,
    rule_to_dict,
    skill_to_dict,
    source_to_dict,
    user_to_dict,
)

router = APIRouter(prefix="/api/admin", tags=["Admin"])
log = logging.getLogger("careeratlas.admin")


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
        "degrees": db.query(CatalogDegree).count(),
        "skills": db.query(CatalogSkill).count(),
        "sources": db.query(DataSource).count(),
    }


# ---- User Management
@router.get("/users")
def list_users(
    q: str = Query(default="", max_length=120),
    role: str = Query(default="", pattern="^(|candidate|recruiter|admin)$"),
    limit: int = Query(default=500, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    query = db.query(User)
    if role:
        query = query.filter(User.role == role)
    if q.strip():
        like = f"%{q.strip().lower()}%"  # bound parameter: no SQL injection
        query = query.filter((User.email.ilike(like)) | (User.name.ilike(like)))
    total = query.count()
    rows = query.order_by(User.id.asc()).offset(offset).limit(limit).all()
    return {"users": [user_to_dict(u) for u in rows], "total": total}


@router.patch("/users/{user_id}")
def update_user(
    user_id: int,
    payload: AdminUserUpdateRequest,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if target.id == user.id and payload.is_active is False:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot deactivate your own admin account")
    if target.id == user.id and payload.role is not None and payload.role != "admin":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot remove your own admin role; ask another administrator")
    if target.email.endswith("@talentlens.demo") and payload.role is not None and payload.role != target.role:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Demo account roles are fixed")
    old_role = target.role
    if payload.role is not None:
        target.role = payload.role
    if payload.is_active is not None:
        target.is_active = payload.is_active
    if (payload.role is not None and payload.role != old_role) or payload.is_active is False:
        # privilege change or deactivation: end the account's existing sessions
        target.token_version = int(target.token_version or 0) + 1
    changes = {}
    if target.role != old_role:
        changes["role"] = [old_role, target.role]
    if payload.is_active is not None:
        changes["is_active"] = target.is_active
    audit(db, user, "user.update", "user", target.id, **changes)
    db.commit()
    db.refresh(target)
    log.info("Admin %s changed user %s: role %s->%s active=%s", user.id, target.id, old_role, target.role, target.is_active)
    return {"user": user_to_dict(target)}


# ---- Private Job Management
@router.get("/jobs/private")
def list_admin_private_jobs(
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    rows = db.query(PrivateJob).order_by(PrivateJob.custom.desc(), PrivateJob.posted_days.asc()).all()
    return {"jobs": [private_job_to_dict(j) for j in rows]}


# ---- Government Recruitment Management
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
    audit(db, user, "govt_job.create", "govt_job", g.id)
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

    audit(db, user, "govt_job.update", "govt_job", g.id, fields=sorted(payload.model_dump(exclude_none=True)))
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
    audit(db, user, "govt_job.delete", "govt_job", govt_id)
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
    audit(db, user, "govt_job.reset", "govt_job", "*")
    db.commit()
    rows = [govt_job_to_dict(g) for g in db.query(GovtJob).all()]
    return {"reset": True, "count": len(rows), "jobs": rows}


# ---- Degree & Qualification Management
@router.get("/degrees")
def list_admin_degrees(
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    rows = db.query(CatalogDegree).order_by(CatalogDegree.level.asc(), CatalogDegree.name.asc()).all()
    return {"degrees": [degree_to_dict(d) for d in rows]}


@router.post("/degrees", status_code=status.HTTP_201_CREATED)
def create_admin_degree(
    payload: CatalogDegreeCreateRequest,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    did = payload.id.strip().lower()
    if db.query(CatalogDegree).filter(CatalogDegree.id == did).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Degree ID already exists")
    row = CatalogDegree(
        id=did,
        name=payload.name.strip(),
        level=float(payload.level),
        group_name=payload.group.strip(),
        category_bucket=payload.categoryBucket.strip(),
        active=True,
    )
    db.add(row)
    audit(db, user, "degree.create", "degree", did)
    db.commit()
    db.refresh(row)
    return {"degree": degree_to_dict(row)}


@router.delete("/degrees/{degree_id}")
def delete_admin_degree(
    degree_id: str,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    row = db.query(CatalogDegree).filter(CatalogDegree.id == degree_id).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Degree not found")
    db.delete(row)
    audit(db, user, "degree.delete", "degree", degree_id)
    db.commit()
    return {"deleted": True, "id": degree_id}


# ---- Skill Catalogue Management
@router.get("/skills")
def list_admin_skills(
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    rows = db.query(CatalogSkill).order_by(CatalogSkill.id.asc()).all()
    return {"skills": [skill_to_dict(s) for s in rows]}


@router.post("/skills", status_code=status.HTTP_201_CREATED)
def create_admin_skill(
    payload: CatalogSkillCreateRequest,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    sid = payload.id.strip().lower()
    if db.query(CatalogSkill).filter(CatalogSkill.id == sid).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Skill already exists")
    syns = [s.strip().lower() for s in payload.synonyms if s.strip()] or [sid]
    row = CatalogSkill(id=sid, synonyms_json=json.dumps(syns), category=payload.category.strip() or "Technical", active=True)
    db.add(row)
    audit(db, user, "skill.create", "skill", sid)
    db.commit()
    load_custom_skills(db)
    db.refresh(row)
    return {"skill": skill_to_dict(row)}


@router.delete("/skills/{skill_id}")
def delete_admin_skill(
    skill_id: str,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    row = db.query(CatalogSkill).filter(CatalogSkill.id == skill_id).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill not found")
    db.delete(row)
    audit(db, user, "skill.delete", "skill", skill_id)
    db.commit()
    load_custom_skills(db)
    return {"deleted": True, "id": skill_id}


# ---- Eligibility Rules
@router.get("/rules")
def list_rules(
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    rows = db.query(EligibilityRule).all()
    return {"rules": [{**rule_to_dict(r), "readOnly": r.rule_key in READ_ONLY_RULES} for r in rows]}


@router.put("/rules/{rule_key}")
def update_rule(
    rule_key: str,
    payload: EligibilityRuleUpdateRequest,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    row = db.query(EligibilityRule).filter(EligibilityRule.rule_key == rule_key).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rule not found")
    if rule_key in READ_ONLY_RULES and payload.value is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=READ_ONLY_RULES[rule_key])
    if rule_key == "category_relaxation" and payload.value is not None:
        try:
            payload.value = matcher.set_relaxation(payload.value)  # validates, then applies live
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    if payload.name is not None:
        row.name = payload.name.strip()
    if payload.description is not None:
        row.description = payload.description.strip()
    if payload.value is not None:
        row.value_json = json.dumps(payload.value)
    audit(db, user, "rule.update", "rule", rule_key, fields=sorted(payload.model_dump(exclude_none=True)))
    db.commit()
    db.refresh(row)
    return {"rule": rule_to_dict(row)}


# ---- Data Source Management
@router.get("/sources")
def list_sources(
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    rows = db.query(DataSource).order_by(DataSource.name.asc()).all()
    return {"sources": [source_to_dict(s) for s in rows]}


@router.post("/sources", status_code=status.HTTP_201_CREATED)
def create_source(
    payload: DataSourceCreateRequest,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    row = DataSource(
        id="src_" + uuid.uuid4().hex[:8],
        name=payload.name.strip(),
        sector=payload.sector.strip(),
        url=payload.url.strip(),
        sync_mode=payload.syncMode.strip(),
        status=payload.status.strip(),
    )
    db.add(row)
    audit(db, user, "source.create", "source", row.id)
    db.commit()
    db.refresh(row)
    return {"source": source_to_dict(row)}


@router.delete("/sources/{source_id}")
def delete_source(
    source_id: str,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    row = db.query(DataSource).filter(DataSource.id == source_id).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source not found")
    db.delete(row)
    audit(db, user, "source.delete", "source", source_id)
    db.commit()
    return {"deleted": True, "id": source_id}
