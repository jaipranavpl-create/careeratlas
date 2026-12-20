"""Idempotent import of the knowledge-base dataset into the kb_* tables.

* Main records are upserted by id; records that disappeared from the dataset are kept but marked
  'outdated' (never deleted), so references and audit history stay valid.
* Link tables (pathways, occupation/recruitment links, requirements, evidence) are synchronised
  exactly: missing rows are inserted and stale rows removed, so re-imports never duplicate them.
* admin_status (set by an administrator) is never overwritten.
"""
from __future__ import annotations

import json
import logging

from sqlalchemy.orm import Session

from ..models import (
    KBCountry, KBDatasetVersion, KBInternationalPathway, KBOccupation, KBOccupationQualification, KBOccupationSkill,
    KBPathway, KBQualification, KBRecordSource, KBRecruitment, KBRecruitmentQualification, KBRecruitmentRequirement,
    KBSkill, KBSkillAlias, KBSource, KBSpecialisation,
)
from .kb_data import build_dataset, counts

log = logging.getLogger("careeratlas.kb")


def _upsert(db: Session, model, pk: str, rows: list[dict]) -> dict:
    existing = {getattr(o, pk): o for o in db.query(model).all()}
    added = updated = 0
    for r in rows:
        obj = existing.pop(r[pk], None)
        if obj is None:
            db.add(model(**r))
            added += 1
        else:
            changed = False
            for k, v in r.items():
                if getattr(obj, k) != v:
                    setattr(obj, k, v)
                    changed = True
            updated += changed
    stale = 0
    for obj in existing.values():  # no longer in the dataset: keep, mark outdated
        if hasattr(obj, "verification_status") and obj.verification_status != "outdated":
            obj.verification_status = "outdated"
            stale += 1
    db.flush()
    return {"added": added, "updated": updated, "marked_outdated": stale}


def _sync_links(db: Session, model, key_fields: tuple, rows: list[dict], scope_field: str, scope_ids: set) -> dict:
    """Make the link rows for the given parents exactly equal to ``rows``."""
    have = {}
    for o in db.query(model).filter(getattr(model, scope_field).in_(scope_ids)).all() if scope_ids else []:
        have[tuple(getattr(o, f) for f in key_fields)] = o
    want = {tuple(r[f] for f in key_fields): r for r in rows}
    added = removed = updated = 0
    for k, r in want.items():
        o = have.pop(k, None)
        if o is None:
            db.add(model(**r))
            added += 1
        else:
            for f, v in r.items():
                if getattr(o, f) != v:
                    setattr(o, f, v)
                    updated += 1
    for o in have.values():
        db.delete(o)
        removed += 1
    db.flush()
    return {"added": added, "updated": updated, "removed": removed}


def import_dataset(db: Session, ds: dict | None = None, force: bool = False) -> dict:
    ds = ds or build_dataset()
    last = db.query(KBDatasetVersion).order_by(KBDatasetVersion.id.desc()).first()
    if last and last.checksum == ds["checksum"] and not force:
        return {"skipped": True, "checksum": ds["checksum"], "counts": counts(ds)}

    rep: dict = {}
    rep["sources"] = _upsert(db, KBSource, "id", [s.model_dump() for s in ds["sources"]])

    qrows = []
    for q in ds["qualifications"]:
        d = q.model_dump(exclude={"source_ids", "aliases"})
        d["aliases_json"] = json.dumps(q.aliases, ensure_ascii=False)
        qrows.append(d)
    # insert parents before children (self-referencing FK)
    qrows.sort(key=lambda r: (r["parent_id"] is not None, r["id"]))
    rep["qualifications"] = _upsert(db, KBQualification, "id", qrows)
    rep["specialisations"] = _upsert(db, KBSpecialisation, "id", [s.model_dump() for s in ds["specialisations"]])

    all_q = {q.id for q in ds["qualifications"]}
    rep["pathways"] = _sync_links(db, KBPathway, ("from_id", "to_id", "kind"),
                                  [p.model_dump(exclude={"source_ids"}) for p in ds["pathways"]], "from_id",
                                  {r[0] for r in db.query(KBQualification.id).all()})

    rep["skills"] = _upsert(db, KBSkill, "id", [s.model_dump(exclude={"aliases"}) for s in ds["skills"]])
    alias_rows = [{"alias": a, "skill_id": s.id} for s in ds["skills"] for a in s.aliases]
    rep["skill_aliases"] = _sync_links(db, KBSkillAlias, ("alias",), alias_rows, "skill_id", {s.id for s in ds["skills"]})

    rep["occupations"] = _upsert(db, KBOccupation, "id",
                                 [o.model_dump(exclude={"qualifications", "skills", "source_ids"}) for o in ds["occupations"]])
    occ_ids = {o.id for o in ds["occupations"]}
    rep["occupation_qualifications"] = _sync_links(
        db, KBOccupationQualification, ("occupation_id", "qualification_id"),
        [{"occupation_id": o.id, "qualification_id": q, "relation": rel} for o in ds["occupations"] for q, rel in o.qualifications.items()],
        "occupation_id", occ_ids)
    rep["occupation_skills"] = _sync_links(
        db, KBOccupationSkill, ("occupation_id", "skill_id"),
        [{"occupation_id": o.id, "skill_id": s} for o in ds["occupations"] for s in dict.fromkeys(o.skills)],
        "occupation_id", occ_ids)

    rrows = []
    for r in ds["recruitments"]:
        d = r.model_dump(exclude={"qual_rule", "evidence", "source_ids"})
        d["min_rank"], d["max_rank"] = r.qual_rule.min_rank, r.qual_rule.max_rank
        rrows.append(d)
    rep["recruitments"] = _upsert(db, KBRecruitment, "id", rrows)
    rec_ids = {r.id for r in ds["recruitments"]}
    rep["recruitment_qualifications"] = _sync_links(
        db, KBRecruitmentQualification, ("recruitment_id", "qualification_id"),
        [{"recruitment_id": r.id, "qualification_id": q} for r in ds["recruitments"] for q in dict.fromkeys(r.qual_rule.accepted)],
        "recruitment_id", rec_ids)
    req_rows = []
    for r in ds["recruitments"]:
        for q in r.qual_rule.requirements:
            years = float(q.ref) if q.kind == "experience" and isinstance(q.ref, (int, float)) else None
            ref = q.ref if isinstance(q.ref, str) else None
            req_rows.append({"recruitment_id": r.id, "kind": q.kind, "text": q.text, "ref": ref, "years": years})
    rep["recruitment_requirements"] = _sync_links(db, KBRecruitmentRequirement, ("recruitment_id", "kind", "text"),
                                                  req_rows, "recruitment_id", rec_ids)

    rep["countries"] = _upsert(db, KBCountry, "code", [
        {"code": c["code"], "name": c["name"], "links_json": json.dumps(c["official_links"], ensure_ascii=False),
         "notes": c["notes"], "verification_status": c["verification_status"]} for c in ds["countries"]])
    rep["international"] = _upsert(db, KBInternationalPathway, "id", [
        {"id": p["id"], "country_code": p["country"], "occupation": p["occupation"],
         "regulator_json": json.dumps(p["regulator"], ensure_ascii=False),
         "qualification_ids_json": json.dumps(p["indian_qualifications"]), "notes": p["notes"],
         "verification_status": p["verification_status"]} for p in ds["international"]])

    ev = []
    for q in ds["qualifications"]:
        ev += [{"entity_type": "qualification", "entity_id": q.id, "source_id": s, "field": "record", "excerpt": ""} for s in q.source_ids]
    for r in ds["recruitments"]:
        cited = {(e.source_id, e.field) for e in r.evidence}
        ev += [{"entity_type": "recruitment", "entity_id": r.id, "source_id": e.source_id, "field": e.field, "excerpt": e.excerpt} for e in r.evidence]
        ev += [{"entity_type": "recruitment", "entity_id": r.id, "source_id": s, "field": "record", "excerpt": ""}
               for s in r.source_ids if (s, "record") not in cited]
    for o in ds["occupations"]:
        ev += [{"entity_type": "occupation", "entity_id": o.id, "source_id": s, "field": "record", "excerpt": ""} for s in o.source_ids]
    for p in ds["pathways"]:
        ev += [{"entity_type": "pathway", "entity_id": f"{p.from_id}>{p.to_id}>{p.kind}", "source_id": s, "field": "record", "excerpt": ""} for s in p.source_ids]
    # de-duplicate (entity, source, field)
    ev = list({(e["entity_type"], e["entity_id"], e["source_id"], e["field"]): e for e in ev}.values())
    have = {(o.entity_type, o.entity_id, o.source_id, o.field): o for o in db.query(KBRecordSource).all()}
    added = removed = 0
    want = {(e["entity_type"], e["entity_id"], e["source_id"], e["field"]): e for e in ev}
    for k, e in want.items():
        o = have.pop(k, None)
        if o is None:
            db.add(KBRecordSource(**e))
            added += 1
        elif o.excerpt != e["excerpt"]:
            o.excerpt = e["excerpt"]
    for o in have.values():
        db.delete(o)
        removed += 1
    rep["evidence"] = {"added": added, "removed": removed}

    c = counts(ds)
    db.add(KBDatasetVersion(checksum=ds["checksum"], counts_json=json.dumps(c), rejected_json=json.dumps(ds["rejected"])))
    db.commit()
    log.info("Knowledge base imported checksum=%s rejected=%d", ds["checksum"][:12], len(ds["rejected"]))
    return {"skipped": False, "checksum": ds["checksum"], "counts": c, "changes": rep, "rejected": ds["rejected"]}
