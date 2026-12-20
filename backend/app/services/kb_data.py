"""Builds and validates the education-to-career knowledge-base dataset.

Two inputs:
* backend/data/kb/curated/*.json - researched records with source ids and evidence.
* backend/app/data_bundle.json   - the legacy curated bundle; converted here and always marked
  'unverified' (it has no recorded sources).

Nothing here touches the database. ``build_dataset()`` returns the validated records, the list of
rejected records (with reasons) and a checksum used to decide whether a re-import is needed.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, ValidationError, field_validator

from .catalog import get_bundle

DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "kb" / "curated"

STATUSES = ("official", "multi_source", "secondary", "unverified", "outdated", "conflicting", "rejected")
Status = Literal["official", "multi_source", "secondary", "unverified", "outdated", "conflicting", "rejected"]
LEVELS = ("school", "higher_secondary", "iti", "diploma", "ug", "pg", "doctorate", "professional", "certificate")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


# ----------------------------------------------------------------------------- schemas
class SourceIn(BaseModel):
    id: str = Field(min_length=2, max_length=64)
    organisation: str = Field(min_length=2)
    title: str = Field(min_length=3)
    url: str = ""
    source_type: Literal["official", "secondary", "internal"]
    publication_date: Optional[str] = None
    accessed_date: str
    content_sha256_prefix: Optional[str] = None
    notes: str = ""

    @field_validator("url")
    @classmethod
    def _url(cls, v: str, info):  # internal sources may have no URL; others must be https
        if v and not v.startswith("https://"):
            raise ValueError("source URL must be https")
        return v

    @field_validator("publication_date", "accessed_date")
    @classmethod
    def _date(cls, v):
        if v is not None and not DATE_RE.match(v):
            raise ValueError("dates must be YYYY-MM-DD")
        return v


class QualificationIn(BaseModel):
    id: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9_]+$")
    name: str = Field(min_length=2, max_length=240)
    level: Literal[LEVELS]  # type: ignore[valid-type]
    rank: Optional[int] = Field(default=None, ge=0, le=25)
    category: str
    verification_status: Status
    source_ids: list[str] = []
    short_name: Optional[str] = None
    parent_id: Optional[str] = None
    duration_text: Optional[str] = None
    entry_requirement: Optional[str] = None
    nsqf_level: Optional[float] = None
    sector: Optional[str] = None
    trade_type: Optional[str] = None
    awarding_body: Optional[str] = None
    aliases: list[str] = []
    notes: str = ""


class SpecialisationIn(BaseModel):
    id: str
    qualification_id: str
    name: str = Field(min_length=2)
    field: Optional[str] = None
    legacy_degree_id: Optional[str] = None
    verification_status: Status


class PathwayIn(BaseModel):
    from_id: str
    to_id: str
    kind: Literal["next_study", "lateral_entry"]
    condition_text: str = ""
    verification_status: Status
    source_ids: list[str] = []


class RequirementIn(BaseModel):
    kind: Literal["certificate", "licence", "experience", "language", "subject", "physical", "nationality", "degree", "other"]
    text: str = Field(min_length=3)
    ref: Optional[Any] = None  # qualification id (certificate/licence) or years (experience)


class QualRuleIn(BaseModel):
    min_rank: Optional[int] = None
    max_rank: Optional[int] = None
    accepted: list[str] = []
    requirements: list[RequirementIn] = []


class EvidenceIn(BaseModel):
    source_id: str
    field: str = "record"
    excerpt: str = ""


class RecruitmentIn(BaseModel):
    id: str = Field(min_length=3, max_length=64)
    title: str = Field(min_length=3)
    organisation: str
    level: Literal["central", "state", "bank", "psu"]
    verification_status: Status
    source_ids: list[str] = []
    recruiting_for: Optional[str] = None
    state: Optional[str] = None
    exam_name: Optional[str] = None
    category_number: Optional[str] = None
    notification_kind: Optional[str] = None
    restricted_to: Optional[str] = None
    pay_text: Optional[str] = None
    age_min: Optional[int] = Field(default=None, ge=14, le=70)
    age_max: Optional[int] = Field(default=None, ge=14, le=70)
    age_text: Optional[str] = None
    qualification_text: Optional[str] = None
    qual_rule: QualRuleIn = QualRuleIn()
    last_date: Optional[str] = None
    cycle: Optional[str] = None
    official_portal: Optional[str] = None
    evidence: list[EvidenceIn] = []
    notes: str = ""

    @field_validator("last_date")
    @classmethod
    def _date(cls, v):
        if v is not None and not DATE_RE.match(v):
            raise ValueError("last_date must be YYYY-MM-DD")
        return v


class OccupationIn(BaseModel):
    id: str
    title: str = Field(min_length=2)
    sector: Literal["private"]
    industry: str
    seniority: Optional[str] = None
    min_experience: Optional[float] = None
    qualifications: dict[str, Literal["mandatory", "accepted", "commonly_preferred", "substitutable"]] = {}
    skills: list[str] = []
    salary_text: str = "Not verified"
    verification_status: Status
    source_ids: list[str] = []
    notes: str = ""


class SkillIn(BaseModel):
    id: str
    name: str
    category: str
    aliases: list[str] = []
    verification_status: Status


# ----------------------------------------------------------------------------- legacy conversion
_LEGACY_LEVEL = {1: ("school", 10), 2: ("higher_secondary", 12), 2.5: ("diploma", 13), 3: ("ug", 15), 3.5: ("ug", 15),
                 4: ("pg", 17), 4.5: ("pg", 17), 5: ("doctorate", 19)}
_PROFESSIONAL = {"ca", "cs", "cma"}  # professional qualifications: not a degree, no rank on the degree ladder

_SKILL_CATEGORIES = [
    ("Programming", r"^(python|java|javascript|typescript|c|c\+\+|c#|go|golang|rust|kotlin|swift|php|ruby|scala|r|sql|bash|dart|matlab)$"),
    ("Web & Mobile", r"react|angular|vue|html|css|node|django|flask|spring|android|ios|flutter|frontend|backend|rest|graphql"),
    ("Data & AI", r"machine learning|deep learning|data|nlp|computer vision|tensorflow|pytorch|statistics|pandas|tableau|power bi|analytics|spark|hadoop|excel"),
    ("Cloud & DevOps", r"aws|azure|gcp$|cloud|docker|kubernetes|devops|ci/cd|linux|terraform|git"),
    ("Security", r"security|penetration|siem|network"),
    ("Engineering", r"autocad|cad|solidworks|catia|ansys|plc|scada|embedded|vlsi|circuit|structural|thermo|manufacturing|electrical|mechanical|civil|surveying|revit|staad"),
    ("Healthcare", r"clinical|patient|nursing|pharmac|diagnos|medical|surgery|physiotherapy"),
    ("Finance & Accounting", r"accounting|tally|gst|tax|audit|financ|banking|investment|valuation|risk|ifrs"),
    ("Management & Business", r"management|strategy|operations|supply chain|procurement|product|agile|scrum|stakeholder|business|consult|sales|marketing|seo|crm|negotiation|recruit|hr"),
    ("Design", r"design|figma|photoshop|illustrator|ux|ui|adobe|video"),
    ("Communication & Soft skills", r"communication|leadership|teamwork|problem solving|presentation|writing|english|teaching|critical thinking|time management"),
    ("Government exam preparation", r"general awareness|current affairs|reasoning|quantitative aptitude|general knowledge"),
]


def _skill_category(s: str) -> str:
    for cat, pat in _SKILL_CATEGORIES:
        if re.search(pat, s):
            return cat
    return "Other"


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:100]


def _legacy_records(curated_ids: set[str]) -> dict[str, list]:
    b = get_bundle()
    quals = []
    for d in b["DEGREES"]:
        if d["id"] in curated_ids:
            continue
        if d["id"] in _PROFESSIONAL:
            level, rank = "professional", None
        elif d["id"] == "iti":
            level, rank = "iti", 11
        else:
            level, rank = _LEGACY_LEVEL[d["level"]]
        parent = None
        if d["id"].startswith("12th_"):
            parent = "12th_any"
        elif d["id"].startswith("btech_"):
            parent = "btech_generic"
        quals.append({"id": d["id"], "name": d["name"], "level": level, "rank": rank, "category": d["group"],
                      "verification_status": "unverified", "source_ids": ["careeratlas-legacy"], "parent_id": parent,
                      "notes": "Legacy CareerAtlas catalogue entry (no recorded source)."})
    quals.append({"id": "btech_generic", "name": "B.E. / B.Tech (any branch)", "level": "ug", "rank": 15, "category": "Engineering",
                  "verification_status": "unverified", "source_ids": [], "short_name": "B.E./B.Tech",
                  "notes": "Grouping record for engineering branches; programme names not verified against the UGC list in this dataset."})

    levels = b["LEVELS"]
    occs = []
    for r in b["ROLES"]:
        occs.append({"id": "occ-" + _slug(r["t"]), "title": r["t"], "sector": "private", "industry": r.get("dept", "General"),
                     "seniority": levels[r["lv"]] if 0 <= r["lv"] < len(levels) else None, "min_experience": float(r.get("x", 0)),
                     "qualifications": {d: "commonly_preferred" for d in r["d"]}, "skills": list(r["s"]),
                     "salary_text": "Not verified", "verification_status": "unverified", "source_ids": ["careeratlas-legacy"],
                     "notes": "Reference occupation from the legacy catalogue. Qualifications are commonly preferred, not legal requirements. Not a live vacancy."})

    skills, alias_owner, conflicts = [], {}, []
    for sid, syns in b["SKILLS"].items():
        for a in {sid.lower(), *[s.lower() for s in syns]}:
            alias_owner.setdefault(a, set()).add(sid)
    for sid, syns in b["SKILLS"].items():
        aliases = sorted(a for a in {s.lower() for s in syns} if a != sid and len(alias_owner[a]) == 1)
        skills.append({"id": sid, "name": sid, "category": _skill_category(sid), "aliases": aliases,
                       "verification_status": "unverified"})
    for a, owners in alias_owner.items():
        if len(owners) > 1:
            conflicts.append({"alias": a, "skills": sorted(owners)})

    recs = []
    level_rank = {1: 10, 2: 12, 2.5: 13, 3: 15, 3.5: 15, 4: 17, 4.5: 17, 5: 19}
    for g in b["GOVT_JOBS"]:
        q = g.get("qual", {})
        org = g.get("org", "")
        lv = "bank" if re.search(r"ibps|sbi|rbi|bank|nabard", org, re.I) else "psu" if re.search(r"psu|ongc|ntpc|bhel|iocl|gail|sail|coal india|hal|bel", org, re.I) else "central"
        recs.append({"id": "legacy-" + g["id"], "title": g["name"], "organisation": org, "level": lv,
                     "verification_status": "unverified", "source_ids": ["careeratlas-legacy"],
                     "recruiting_for": ", ".join(g.get("posts", [])) or None, "pay_text": g.get("pay") or None,
                     "age_min": g["age"][0] if g.get("age") else None, "age_max": g["age"][1] if g.get("age") else None,
                     "age_text": "Legacy reference value; not verified against a notification.",
                     "qualification_text": q.get("text"),
                     "qual_rule": {"min_rank": None if q.get("any") else level_rank.get(q.get("min")), "max_rank": None,
                                   "accepted": list(q.get("any") or []), "requirements": []},
                     "notes": "Legacy reference entry without a recorded source or notification date. Vacancy figures from the legacy bundle are not imported."})
    return {"qualifications": quals, "occupations": occs, "skills": skills, "recruitments": recs, "skill_alias_conflicts": conflicts}


# ----------------------------------------------------------------------------- build
def _load(name: str):
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def _validate(model, rows, kind, rejected, key="id"):
    out = []
    seen = set()
    for r in rows:
        rid = r.get(key) if isinstance(r, dict) else None
        try:
            obj = model.model_validate(r)
        except ValidationError as e:
            rejected.append({"kind": kind, "id": rid, "reason": "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors())[:400]})
            continue
        k = getattr(obj, key) if key else None
        if key and k in seen:
            rejected.append({"kind": kind, "id": k, "reason": "duplicate id"})
            continue
        if key:
            seen.add(k)
        out.append(obj)
    return out


def build_dataset() -> dict:
    rejected: list[dict] = []
    sources = _validate(SourceIn, _load("sources.json"), "source", rejected)
    source_ids = {s.id for s in sources}
    official_ids = {s.id for s in sources if s.source_type == "official"}

    cur_q = _load("qualifications.json")
    legacy = _legacy_records({q["id"] for q in cur_q})
    quals = _validate(QualificationIn, cur_q + legacy["qualifications"], "qualification", rejected)
    qids = {q.id for q in quals}

    def check_refs(objs, kind, fields, ids):
        keep = []
        for o in objs:
            bad = [f"{f}={getattr(o, f)}" for f in fields if getattr(o, f) is not None and getattr(o, f) not in ids]
            if bad:
                rejected.append({"kind": kind, "id": getattr(o, "id", None) or f"{getattr(o, 'from_id', '')}->{getattr(o, 'to_id', '')}", "reason": "unknown reference " + ", ".join(bad)})
            else:
                keep.append(o)
        return keep

    def check_sources(objs, kind):
        keep = []
        for o in objs:
            missing = [s for s in o.source_ids if s not in source_ids]
            if missing:
                rejected.append({"kind": kind, "id": getattr(o, "id", None), "reason": "unknown source ids " + ", ".join(missing)})
                continue
            if o.verification_status == "official" and not any(s in official_ids for s in o.source_ids):
                rejected.append({"kind": kind, "id": getattr(o, "id", None), "reason": "marked official without an official source"})
                continue
            keep.append(o)
        return keep

    quals = check_sources(check_refs(quals, "qualification", ["parent_id"], qids), "qualification")
    qids = {q.id for q in quals}
    specs = check_refs(_validate(SpecialisationIn, _load("specialisations.json"), "specialisation", rejected),
                       "specialisation", ["qualification_id", "legacy_degree_id"], qids)
    paths = check_sources(check_refs(_validate(PathwayIn, _load("pathways.json"), "pathway", rejected, key=None),
                                     "pathway", ["from_id", "to_id"], qids), "pathway")
    # de-duplicate pathways
    seen, upaths = set(), []
    for p in paths:
        k = (p.from_id, p.to_id, p.kind)
        if k in seen:
            rejected.append({"kind": "pathway", "id": "->".join(k[:2]), "reason": "duplicate pathway"})
            continue
        seen.add(k)
        upaths.append(p)

    skills = _validate(SkillIn, legacy["skills"], "skill", rejected)
    skill_ids = {s.id for s in skills}
    occs = []
    for o in check_sources(_validate(OccupationIn, legacy["occupations"], "occupation", rejected), "occupation"):
        bad = [q for q in o.qualifications if q not in qids] + [s for s in o.skills if s not in skill_ids]
        if bad:
            rejected.append({"kind": "occupation", "id": o.id, "reason": "unknown references " + ", ".join(bad)})
            continue
        occs.append(o)

    recs = []
    for r in check_sources(_validate(RecruitmentIn, _load("recruitments.json") + legacy["recruitments"], "recruitment", rejected), "recruitment"):
        refs = list(r.qual_rule.accepted) + [q.ref for q in r.qual_rule.requirements if q.kind in ("certificate", "licence") and q.ref]
        bad = [x for x in refs if x not in qids] + [e.source_id for e in r.evidence if e.source_id not in source_ids]
        if bad:
            rejected.append({"kind": "recruitment", "id": r.id, "reason": "unknown references " + ", ".join(map(str, bad))})
            continue
        if r.age_min is not None and r.age_max is not None and r.age_min > r.age_max:
            rejected.append({"kind": "recruitment", "id": r.id, "reason": "age_min greater than age_max"})
            continue
        recs.append(r)

    intl = _load("international.json")
    for p in intl["pathways"]:
        unknown = [q for q in p["indian_qualifications"] if q not in qids]
        if unknown:
            rejected.append({"kind": "international", "id": p["id"], "reason": "unknown qualification " + ", ".join(unknown)})
    intl["pathways"] = [p for p in intl["pathways"] if all(q in qids for q in p["indian_qualifications"])]

    ds = {"sources": sources, "qualifications": quals, "specialisations": specs, "pathways": upaths, "skills": skills,
          "occupations": occs, "recruitments": recs, "countries": intl["countries"], "international": intl["pathways"],
          "skill_alias_conflicts": legacy["skill_alias_conflicts"]}
    blob = json.dumps({k: [x.model_dump() if hasattr(x, "model_dump") else x for x in v] for k, v in ds.items()},
                      sort_keys=True, ensure_ascii=False, default=str)
    ds["checksum"] = hashlib.sha256(blob.encode("utf-8")).hexdigest()
    ds["rejected"] = rejected
    return ds


def counts(ds: dict) -> dict:
    c = {k: len(ds[k]) for k in ("sources", "qualifications", "specialisations", "pathways", "skills", "occupations",
                                 "recruitments", "countries", "international")}
    by_status: dict[str, dict[str, int]] = {}
    for k in ("qualifications", "specialisations", "pathways", "occupations", "recruitments"):
        d: dict[str, int] = {}
        for x in ds[k]:
            d[x.verification_status] = d.get(x.verification_status, 0) + 1
        by_status[k] = d
    c["by_status"] = by_status
    c["occupation_qualification_links"] = sum(len(o.qualifications) for o in ds["occupations"])
    c["occupation_skill_links"] = sum(len(o.skills) for o in ds["occupations"])
    c["skill_aliases"] = sum(len(s.aliases) for s in ds["skills"])
    c["skill_alias_conflicts"] = len(ds["skill_alias_conflicts"])
    c["evidence_records"] = sum(len(r.evidence) for r in ds["recruitments"])
    c["rejected"] = len(ds["rejected"])
    return c
