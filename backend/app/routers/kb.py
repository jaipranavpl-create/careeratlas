"""Education-to-career knowledge base API (read-only for everyone; edits are admin-only)."""
from __future__ import annotations

import json
from datetime import date
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (
    KBAuditLog, KBCountry, KBDatasetVersion, KBInternationalPathway, KBOccupation, KBOccupationQualification,
    KBOccupationSkill, KBPathway, KBQualification, KBRecordSource, KBRecruitment, KBRecruitmentQualification,
    KBRecruitmentRequirement, KBSkill, KBSkillAlias, KBSource, KBSpecialisation, User,
)
from ..security import require_role
from ..services.kb_data import STATUSES
from ..services.kb_eligibility import LABELS, effective_status, evaluate

router = APIRouter(prefix="/api/kb", tags=["Knowledge base"])
admin_router = APIRouter(prefix="/api/admin/kb", tags=["Knowledge base admin"])

STATUS_LABELS = {"official": "Officially verified", "multi_source": "Verified using multiple reliable sources",
                 "secondary": "Secondary-source supported", "unverified": "Unverified", "outdated": "Outdated",
                 "conflicting": "Conflicting information", "rejected": "Rejected"}


def _page(q, page: int, limit: int):
    total = q.order_by(None).count()
    return total, q.offset((page - 1) * limit).limit(limit).all()


def _status_filter(q, model, st: Optional[str]):
    if st:
        q = q.filter(func.coalesce(model.admin_status, model.verification_status) == st)
    return q


def _evidence(db: Session, entity_type: str, entity_id: str) -> list[dict]:
    rows = db.query(KBRecordSource, KBSource).join(KBSource, KBSource.id == KBRecordSource.source_id).filter(
        KBRecordSource.entity_type == entity_type, KBRecordSource.entity_id == entity_id).all()
    return [{"sourceId": s.id, "organisation": s.organisation, "title": s.title, "url": s.url, "sourceType": s.source_type,
             "field": e.field, "excerpt": e.excerpt, "accessed": s.accessed_date, "published": s.publication_date} for e, s in rows]


def qual_dict(q: KBQualification) -> dict:
    st = effective_status(q)
    return {"id": q.id, "name": q.name, "shortName": q.short_name, "level": q.level, "rank": q.rank, "category": q.category,
            "parentId": q.parent_id, "duration": q.duration_text, "entryRequirement": q.entry_requirement, "nsqfLevel": q.nsqf_level,
            "sector": q.sector, "tradeType": q.trade_type, "awardingBody": q.awarding_body, "aliases": json.loads(q.aliases_json or "[]"),
            "notes": q.notes, "verificationStatus": st, "verificationLabel": STATUS_LABELS.get(st, st)}


def occ_dict(o: KBOccupation) -> dict:
    st = effective_status(o)
    return {"id": o.id, "title": o.title, "sector": o.sector, "industry": o.industry, "seniority": o.seniority,
            "minExperience": o.min_experience, "salary": o.salary_text, "notes": o.notes,
            "verificationStatus": st, "verificationLabel": STATUS_LABELS.get(st, st)}


def rec_dict(r: KBRecruitment, today: Optional[str] = None) -> dict:
    today = today or date.today().isoformat()
    st = effective_status(r)
    window = "unknown" if not r.last_date else ("closed" if r.last_date < today else "open")
    return {"id": r.id, "title": r.title, "organisation": r.organisation, "recruitingFor": r.recruiting_for, "level": r.level,
            "state": r.state, "examName": r.exam_name, "categoryNumber": r.category_number, "notificationKind": r.notification_kind,
            "restrictedTo": r.restricted_to, "pay": r.pay_text, "ageMin": r.age_min, "ageMax": r.age_max, "ageText": r.age_text,
            "qualificationText": r.qualification_text, "lastDate": r.last_date, "cycle": r.cycle, "officialPortal": r.official_portal,
            "applicationWindow": window, "notes": r.notes, "verificationStatus": st, "verificationLabel": STATUS_LABELS.get(st, st)}


# ----------------------------------------------------------------------------- public
@router.get("/stats")
def stats(db: Session = Depends(get_db)):
    last = db.query(KBDatasetVersion).order_by(KBDatasetVersion.id.desc()).first()

    def by_status(model):
        rows = db.query(func.coalesce(model.admin_status, model.verification_status), func.count()).group_by(
            func.coalesce(model.admin_status, model.verification_status)).all()
        return {k: n for k, n in rows}

    return {
        "datasetChecksum": last.checksum if last else None,
        "importedAt": last.imported_at.isoformat() if last and last.imported_at else None,
        "counts": {"qualifications": db.query(KBQualification).count(), "specialisations": db.query(KBSpecialisation).count(),
                   "pathways": db.query(KBPathway).count(), "occupations": db.query(KBOccupation).count(),
                   "recruitments": db.query(KBRecruitment).count(), "skills": db.query(KBSkill).count(),
                   "skillAliases": db.query(KBSkillAlias).count(), "sources": db.query(KBSource).count(),
                   "countries": db.query(KBCountry).count(), "evidence": db.query(KBRecordSource).count(),
                   "occupationQualificationLinks": db.query(KBOccupationQualification).count()},
        "byStatus": {"qualifications": by_status(KBQualification), "occupations": by_status(KBOccupation),
                     "recruitments": by_status(KBRecruitment)},
        "statusLabels": STATUS_LABELS,
        "resultLabels": LABELS,
    }


@router.get("/qualifications")
def list_qualifications(level: Optional[str] = None, category: Optional[str] = None, parent_id: Optional[str] = None,
                        q: str = Query(default="", max_length=100), verification_status: Optional[str] = None,
                        page: int = Query(default=1, ge=1), limit: int = Query(default=50, ge=1, le=200),
                        db: Session = Depends(get_db)):
    query = db.query(KBQualification)
    if level:
        query = query.filter(KBQualification.level == level)
    if category:
        query = query.filter(KBQualification.category == category)
    if parent_id:
        query = query.filter(KBQualification.parent_id == parent_id)
    if q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(or_(KBQualification.name.ilike(like), KBQualification.short_name.ilike(like),
                                 KBQualification.aliases_json.ilike(like), KBQualification.sector.ilike(like)))
    query = _status_filter(query, KBQualification, verification_status)
    total, rows = _page(query.order_by(KBQualification.rank.is_(None), KBQualification.rank, KBQualification.name), page, limit)
    levels = db.query(KBQualification.level, func.count()).group_by(KBQualification.level).all()
    return {"items": [qual_dict(x) for x in rows], "total": total, "page": page, "limit": limit,
            "levels": {k: n for k, n in levels}}


@router.get("/qualifications/{qid}")
def get_qualification(qid: str, db: Session = Depends(get_db)):
    q = db.get(KBQualification, qid)
    if not q:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Qualification not found")
    by_id = {x.id: x for x in db.query(KBQualification).all()}
    children = [qual_dict(x) for x in by_id.values() if x.parent_id == qid]
    specs = db.query(KBSpecialisation).filter(KBSpecialisation.qualification_id == qid).order_by(KBSpecialisation.name).all()

    def path_dict(p: KBPathway, other: str):
        o = by_id.get(other)
        return {"id": other, "name": o.name if o else other, "kind": p.kind, "condition": p.condition_text,
                "verificationStatus": p.verification_status, "verificationLabel": STATUS_LABELS.get(p.verification_status)}

    # pathways from this qualification or its parent (a branch inherits the parent's progression)
    ids = [qid] + ([q.parent_id] if q.parent_id else [])
    nxt = [path_dict(p, p.to_id) for p in db.query(KBPathway).filter(KBPathway.from_id.in_(ids)).all()]
    prev = [path_dict(p, p.from_id) for p in db.query(KBPathway).filter(KBPathway.to_id.in_(ids)).all()]
    occ_rows = db.query(KBOccupation, KBOccupationQualification.relation).join(
        KBOccupationQualification, KBOccupationQualification.occupation_id == KBOccupation.id).filter(
        KBOccupationQualification.qualification_id.in_(ids)).order_by(KBOccupation.industry, KBOccupation.title).all()
    occs = list({o.id: dict(occ_dict(o), relation=rel) for o, rel in occ_rows}.values())

    results = [evaluate(db, r, [qid], by_id=by_id) for r in db.query(KBRecruitment).all()]
    govt = {"eligible": [], "conditional": [], "insufficient": []}
    for r in results:
        if r["result"] == "not_eligible":
            continue
        bucket = "eligible" if r["result"] == "eligible" else "insufficient" if r["result"] == "insufficient_information" else "conditional"
        govt[bucket].append({k: r[k] for k in ("recruitmentId", "title", "organisation", "level", "state", "result", "resultLabel",
                                                "provisionalResult", "provisionalLabel", "verificationStatus", "applicationWindow",
                                                "lastDate", "missing", "conditions")})
    intl = []
    for p in db.query(KBInternationalPathway).all():
        quals = json.loads(p.qualification_ids_json or "[]")
        if any(i in quals for i in ids):
            c = db.get(KBCountry, p.country_code)
            intl.append({"id": p.id, "country": c.name if c else p.country_code, "occupation": p.occupation,
                         "regulator": json.loads(p.regulator_json or "{}"), "notes": p.notes, "verificationStatus": p.verification_status})
    return {"qualification": qual_dict(q), "parent": qual_dict(by_id[q.parent_id]) if q.parent_id in by_id else None,
            "children": children,
            "specialisations": [{"id": s.id, "name": s.name, "field": s.field, "legacyDegreeId": s.legacy_degree_id,
                                 "verificationStatus": effective_status(s)} for s in specs],
            "nextSteps": nxt, "previousSteps": prev, "occupations": occs, "government": govt,
            "governmentNote": "Checked without age or certificates. Open a record to see every condition. Closed notifications are references, not vacancies.",
            "international": intl, "evidence": _evidence(db, "qualification", qid)}


@router.get("/occupations")
def list_occupations(q: str = Query(default="", max_length=100), industry: Optional[str] = None,
                     qualification_id: Optional[str] = None, skill: Optional[str] = None,
                     page: int = Query(default=1, ge=1), limit: int = Query(default=50, ge=1, le=200),
                     db: Session = Depends(get_db)):
    query = db.query(KBOccupation)
    if q.strip():
        query = query.filter(KBOccupation.title.ilike(f"%{q.strip()}%"))
    if industry:
        query = query.filter(KBOccupation.industry == industry)
    if qualification_id:
        query = query.join(KBOccupationQualification).filter(KBOccupationQualification.qualification_id == qualification_id)
    if skill:
        sid = _resolve_skill(db, skill)
        query = query.join(KBOccupationSkill).filter(KBOccupationSkill.skill_id == (sid or skill.lower()))
    total, rows = _page(query.order_by(KBOccupation.industry, KBOccupation.title), page, limit)
    industries = [r[0] for r in db.query(KBOccupation.industry).distinct().order_by(KBOccupation.industry).all()]
    return {"items": [occ_dict(o) for o in rows], "total": total, "page": page, "limit": limit, "industries": industries}


def _resolve_skill(db: Session, name: str) -> Optional[str]:
    n = name.strip().lower()
    if db.get(KBSkill, n):
        return n
    a = db.get(KBSkillAlias, n)
    return a.skill_id if a else None


@router.get("/occupations/{oid}")
def get_occupation(oid: str, qualification_ids: str = Query(default="", max_length=600),
                   skills: str = Query(default="", max_length=2000), db: Session = Depends(get_db)):
    o = db.get(KBOccupation, oid)
    if not o:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Occupation not found")
    quals = db.query(KBQualification, KBOccupationQualification.relation).join(
        KBOccupationQualification, KBOccupationQualification.qualification_id == KBQualification.id).filter(
        KBOccupationQualification.occupation_id == oid).all()
    sk = [s for (s,) in db.query(KBOccupationSkill.skill_id).filter(KBOccupationSkill.occupation_id == oid).all()]
    out = {"occupation": occ_dict(o), "qualifications": [dict(qual_dict(q), relation=rel) for q, rel in quals],
           "skills": sk, "evidence": _evidence(db, "occupation", oid),
           "relationNote": "Qualifications are commonly preferred by employers, not legal requirements, unless marked mandatory."}
    qids = [x for x in qualification_ids.split(",") if x.strip()]
    user_sk = [x for x in skills.split(",") if x.strip()]
    if qids or user_sk:
        by_id = {x.id: x for x in db.query(KBQualification).all()}
        mine = set()
        for i in qids:
            cur = by_id.get(i.strip())
            while cur is not None and cur.id not in mine:
                mine.add(cur.id)
                cur = by_id.get(cur.parent_id) if cur.parent_id else None
        listed = {q.id for q, _ in quals}
        resolved = {r for r in (_resolve_skill(db, s) for s in user_sk) if r}
        have, miss = [s for s in sk if s in resolved], [s for s in sk if s not in resolved]
        out["fit"] = {
            "qualificationMatch": sorted(mine & listed),
            "qualificationNote": ("Your qualification is among those commonly preferred for this role." if mine & listed else
                                  "Your qualification is not among those listed; employers may still consider skills and experience."),
            "skillsMatched": have, "skillsMissing": miss,
            "skillCoverage": round(100 * len(have) / len(sk)) if sk else None,
            "experienceNote": f"Typical minimum experience: {o.min_experience:g} years." if o.min_experience is not None else "Experience requirement not recorded.",
        }
    return out


@router.get("/recruitments")
def list_recruitments(level: Optional[str] = None, state: Optional[str] = None, organisation: Optional[str] = None,
                      q: str = Query(default="", max_length=100), verification_status: Optional[str] = None,
                      window: Optional[Literal["open", "closed", "unknown"]] = None,
                      page: int = Query(default=1, ge=1), limit: int = Query(default=50, ge=1, le=200),
                      db: Session = Depends(get_db)):
    query = db.query(KBRecruitment)
    if level:
        query = query.filter(KBRecruitment.level == level)
    if state:
        query = query.filter(KBRecruitment.state == state)
    if organisation:
        query = query.filter(KBRecruitment.organisation.ilike(f"%{organisation}%"))
    if q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(or_(KBRecruitment.title.ilike(like), KBRecruitment.organisation.ilike(like),
                                 KBRecruitment.qualification_text.ilike(like), KBRecruitment.recruiting_for.ilike(like)))
    today = date.today().isoformat()
    if window == "closed":
        query = query.filter(KBRecruitment.last_date.isnot(None), KBRecruitment.last_date < today)
    elif window == "open":
        query = query.filter(KBRecruitment.last_date.isnot(None), KBRecruitment.last_date >= today)
    elif window == "unknown":
        query = query.filter(KBRecruitment.last_date.is_(None))
    query = _status_filter(query, KBRecruitment, verification_status)
    order = func.coalesce(KBRecruitment.admin_status, KBRecruitment.verification_status) != "official"
    total, rows = _page(query.order_by(order, KBRecruitment.level, KBRecruitment.title), page, limit)
    states = [r[0] for r in db.query(KBRecruitment.state).filter(KBRecruitment.state.isnot(None)).distinct().all()]
    return {"items": [rec_dict(r, today) for r in rows], "total": total, "page": page, "limit": limit, "states": sorted(states)}


@router.get("/recruitments/{rid}")
def get_recruitment(rid: str, db: Session = Depends(get_db)):
    r = db.get(KBRecruitment, rid)
    if not r:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Recruitment reference not found")
    accepted = db.query(KBQualification).join(KBRecruitmentQualification, KBRecruitmentQualification.qualification_id == KBQualification.id).filter(
        KBRecruitmentQualification.recruitment_id == rid).all()
    reqs = db.query(KBRecruitmentRequirement).filter_by(recruitment_id=rid).all()
    return {"recruitment": rec_dict(r), "acceptedQualifications": [qual_dict(q) for q in accepted],
            "minimumLevel": r.min_rank, "maximumLevel": r.max_rank,
            "requirements": [{"kind": x.kind, "text": x.text, "ref": x.ref, "years": x.years} for x in reqs],
            "evidence": _evidence(db, "recruitment", rid)}


class EligibilityIn(BaseModel):
    qualification_ids: list[str] = Field(min_length=1, max_length=10)
    age: Optional[int] = Field(default=None, ge=10, le=80)
    state: Optional[str] = Field(default=None, max_length=60)
    experience_years: Optional[float] = Field(default=None, ge=0, le=60)
    held: list[str] = Field(default=[], max_length=30)
    level: Optional[Literal["central", "state", "bank", "psu"]] = None
    only_state: bool = False
    include_unverified: bool = False


@router.post("/eligibility")
def check_eligibility(body: EligibilityIn, db: Session = Depends(get_db)):
    query = db.query(KBRecruitment)
    if body.level:
        query = query.filter(KBRecruitment.level == body.level)
    if body.only_state and body.state:
        query = query.filter(KBRecruitment.state == body.state)
    if not body.include_unverified:
        query = query.filter(func.coalesce(KBRecruitment.admin_status, KBRecruitment.verification_status).notin_(["unverified", "rejected", "outdated"]))
    by_id = {x.id: x for x in db.query(KBQualification).all()}
    results = [evaluate(db, r, body.qualification_ids, body.age, body.state, body.experience_years, body.held, by_id=by_id) for r in query.all()]
    order = list(LABELS)
    results.sort(key=lambda x: (order.index(x["result"]), x["applicationWindow"] != "open", x["title"]))
    summary = {k: sum(1 for r in results if r["result"] == k) for k in LABELS}
    return {"results": results, "summary": summary, "labels": LABELS, "checkedOn": date.today().isoformat(),
            "disclaimer": "Rule-based reading of stored notification data. It is not an official eligibility decision; "
                          "always confirm on the recruiting body's notification. Category relaxations are not applied automatically."}


@router.get("/skills")
def list_skills(q: str = Query(default="", max_length=60), category: Optional[str] = None,
                page: int = Query(default=1, ge=1), limit: int = Query(default=100, ge=1, le=300), db: Session = Depends(get_db)):
    query = db.query(KBSkill)
    if q.strip():
        n = q.strip().lower()
        alias_ids = [a.skill_id for a in db.query(KBSkillAlias).filter(KBSkillAlias.alias.ilike(f"%{n}%")).all()]
        query = query.filter(or_(KBSkill.id.ilike(f"%{n}%"), KBSkill.id.in_(alias_ids)))
    if category:
        query = query.filter(KBSkill.category == category)
    total, rows = _page(query.order_by(KBSkill.category, KBSkill.id), page, limit)
    aliases: dict[str, list[str]] = {}
    for a in db.query(KBSkillAlias).filter(KBSkillAlias.skill_id.in_([s.id for s in rows])).all():
        aliases.setdefault(a.skill_id, []).append(a.alias)
    return {"items": [{"id": s.id, "name": s.name, "category": s.category, "aliases": sorted(aliases.get(s.id, [])),
                       "verificationStatus": s.verification_status} for s in rows], "total": total, "page": page, "limit": limit}


@router.get("/skills/resolve")
def resolve_skill(name: str = Query(min_length=1, max_length=80), db: Session = Depends(get_db)):
    return {"input": name, "skillId": _resolve_skill(db, name)}


@router.get("/international")
def international(country: Optional[str] = None, db: Session = Depends(get_db)):
    cs = db.query(KBCountry)
    if country:
        cs = cs.filter(KBCountry.code == country.upper())
    countries = cs.order_by(KBCountry.name).all()
    codes = {c.code for c in countries}
    paths = [p for p in db.query(KBInternationalPathway).all() if p.country_code in codes]
    return {"countries": [{"code": c.code, "name": c.name, "links": json.loads(c.links_json or "[]"), "notes": c.notes,
                           "verificationStatus": c.verification_status} for c in countries],
            "pathways": [{"id": p.id, "country": p.country_code, "occupation": p.occupation, "regulator": json.loads(p.regulator_json or "{}"),
                          "qualificationIds": json.loads(p.qualification_ids_json or "[]"), "notes": p.notes,
                          "verificationStatus": p.verification_status} for p in paths],
            "disclaimer": "No Indian qualification is automatically recognised abroad. Education equivalence, professional registration and visas are separate decisions."}


@router.get("/sources")
def list_sources(source_type: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(KBSource)
    if source_type:
        q = q.filter(KBSource.source_type == source_type)
    used = dict(db.query(KBRecordSource.source_id, func.count()).group_by(KBRecordSource.source_id).all())
    return {"items": [{"id": s.id, "organisation": s.organisation, "title": s.title, "url": s.url, "sourceType": s.source_type,
                       "published": s.publication_date, "accessed": s.accessed_date, "notes": s.notes, "recordsCiting": used.get(s.id, 0)}
                      for s in q.order_by(KBSource.source_type, KBSource.organisation, KBSource.id).all()]}


# ----------------------------------------------------------------------------- admin
_ENTITIES = {"qualification": KBQualification, "occupation": KBOccupation, "recruitment": KBRecruitment,
             "specialisation": KBSpecialisation}


@admin_router.get("/overview")
def admin_overview(admin: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    versions = db.query(KBDatasetVersion).order_by(KBDatasetVersion.id.desc()).limit(5).all()
    audit = db.query(KBAuditLog).order_by(KBAuditLog.id.desc()).limit(30).all()
    return {"stats": stats(db),
            "versions": [{"id": v.id, "checksum": v.checksum, "importedAt": v.imported_at.isoformat() if v.imported_at else None,
                          "counts": json.loads(v.counts_json or "{}"), "rejected": json.loads(v.rejected_json or "[]")} for v in versions],
            "audit": [{"id": a.id, "userId": a.user_id, "entityType": a.entity_type, "entityId": a.entity_id, "action": a.action,
                       "detail": a.detail, "at": a.created_at.isoformat() if a.created_at else None} for a in audit]}


@admin_router.get("/records")
def admin_records(entity: Literal["qualification", "occupation", "recruitment", "specialisation"] = "recruitment",
                  verification_status: Optional[str] = None, q: str = Query(default="", max_length=100),
                  page: int = Query(default=1, ge=1), limit: int = Query(default=50, ge=1, le=200),
                  admin: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    model = _ENTITIES[entity]
    query = _status_filter(db.query(model), model, verification_status)
    name_col = model.title if hasattr(model, "title") else model.name
    if q.strip():
        query = query.filter(name_col.ilike(f"%{q.strip()}%"))
    total, rows = _page(query.order_by(name_col), page, limit)
    return {"items": [{"id": r.id, "name": getattr(r, "title", None) or r.name, "importedStatus": r.verification_status,
                       "adminStatus": r.admin_status, "status": effective_status(r)} for r in rows],
            "total": total, "page": page, "limit": limit, "statuses": list(STATUSES)}


class StatusIn(BaseModel):
    status: Optional[Literal["official", "multi_source", "secondary", "unverified", "outdated", "conflicting", "rejected"]] = None
    note: str = Field(min_length=3, max_length=500)


@admin_router.patch("/records/{entity}/{rid}")
def admin_set_status(entity: Literal["qualification", "occupation", "recruitment", "specialisation"], rid: str, body: StatusIn,
                     admin: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    model = _ENTITIES[entity]
    row = db.get(model, rid)
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Record not found")
    if body.status in ("official", "multi_source"):
        official = db.query(KBRecordSource).join(KBSource, KBSource.id == KBRecordSource.source_id).filter(
            KBRecordSource.entity_type == entity, KBRecordSource.entity_id == rid, KBSource.source_type == "official").count()
        if body.status == "official" and not official:
            raise HTTPException(422,
                                "A record can only be marked officially verified when an official source is linked to it.")
        if body.status == "multi_source":
            n = db.query(KBRecordSource.source_id).filter(KBRecordSource.entity_type == entity, KBRecordSource.entity_id == rid).distinct().count()
            if n < 2:
                raise HTTPException(422, "Multiple-source verification needs at least two linked sources.")
    before = effective_status(row)
    row.admin_status = body.status
    db.add(KBAuditLog(user_id=admin.id, entity_type=entity, entity_id=rid, action="set_status" if body.status else "clear_status",
                      detail=json.dumps({"from": before, "to": body.status or row.verification_status, "note": body.note})))
    db.commit()
    return {"id": rid, "status": effective_status(row), "adminStatus": row.admin_status}


@admin_router.post("/reimport")
def admin_reimport(admin: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    from ..services.kb_import import import_dataset

    rep = import_dataset(db, force=True)
    db.add(KBAuditLog(user_id=admin.id, entity_type="dataset", entity_id=rep["checksum"][:16], action="reimport",
                      detail=json.dumps({"rejected": len(rep.get("rejected", []))})))
    db.commit()
    return {"checksum": rep["checksum"], "counts": rep["counts"], "rejected": rep.get("rejected", [])}
