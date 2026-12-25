"""
Saving a parsed resume without losing what the candidate entered by hand.

Every correction made on the Profile page is remembered in details_json["userEdits"]:
    {"fields": ["age", "category"], "skillsAdded": [...], "skillsRemoved": [...],
     "degreesAdded": [...], "degreesRemoved": [...], "studying": {"btech_cse": false}}
A later upload replaces everything the parser found, but never these entries; the API returns
their names ("keptEdits") so the page can say what was kept. Sample resumes and the shared demo
accounts always start clean: their values belong to nobody.
"""
from __future__ import annotations

import json
from datetime import date
from typing import Optional

from sqlalchemy.orm import Session

from ..models import CandidateProfile, CatalogDegree, User
from ..security import is_demo_account
from .catalog import get_bundle, get_degrees_map
from .nlp_parser import full_years

EDITABLE_FIELDS = ("name", "email", "phone", "years", "age", "category", "pwd")
LABELS = {"years": "experience", "pwd": "PwBD status"}


def details_of(prof: CandidateProfile) -> dict:
    return json.loads(prof.details_json or "{}")


def is_sample(prof: CandidateProfile) -> bool:
    return bool(details_of(prof).get("sample")) or prof.resume_text in get_bundle()["SAMPLE_RESUMES"].values()


def current_age(prof: CandidateProfile, today: Optional[date] = None) -> Optional[int]:
    """The age today. With a date of birth it is exact; a bare age grows by the full years since it
    was entered, so a profile made two years ago does not keep passing an age limit."""
    if prof.age is None:
        return None
    details = details_of(prof)
    if details.get("dob"):
        return full_years(date.fromisoformat(details["dob"]), today)
    entered = date.fromisoformat(details["ageAsOf"]) if details.get("ageAsOf") else prof.updated_at.date() if prof.updated_at else None
    return prof.age + (max(0, full_years(entered, today)) if entered else 0)


def set_age(prof: CandidateProfile, age: Optional[int]) -> None:
    """An age typed by the candidate replaces whatever the resume said, date of birth included."""
    if age == current_age(prof):
        return
    details = details_of(prof)
    details.pop("dob", None)
    details["ageAsOf"] = date.today().isoformat()
    prof.age, prof.details_json = age, json.dumps(details)


def pursuing_of(prof: CandidateProfile) -> list[str]:
    """Qualifications on the profile that are still being studied."""
    degrees = json.loads(prof.degrees_json or "[]")
    return [d for d in details_of(prof).get("pursuing") or [] if d in degrees]


def set_pursuing(prof: CandidateProfile, pursuing: list[str]) -> None:
    degrees, before = json.loads(prof.degrees_json or "[]"), pursuing_of(prof)
    after = [d for d in degrees if d in pursuing]
    details = details_of(prof)
    changed = {d: d in after for d in degrees if (d in after) != (d in before)}
    if changed:
        details.setdefault("userEdits", {}).setdefault("studying", {}).update(changed)
        details["pursuing"] = after
        prof.details_json = json.dumps(details)


def degree_level(db: Session, degrees: list[str]) -> float:
    deg_map = get_degrees_map()
    # degrees added in the admin console exist only in the database
    unknown = [d for d in degrees if d not in deg_map]
    added = {r.id: r.level for r in db.query(CatalogDegree).filter(CatalogDegree.id.in_(unknown)).all()} if unknown else {}
    return max([0.0] + [float(deg_map[d]["level"] if d in deg_map else added.get(d, 0)) for d in degrees])


def record_edit(prof: CandidateProfile, field: str, before, after) -> None:
    """Remember a manual correction. Clearing the age hands the field back to the resume."""
    if before == after:
        return
    details = details_of(prof)
    edits = details.setdefault("userEdits", {})
    if field in ("skills", "degrees"):
        added = [x for x in after if x in edits.get(field + "Added", []) or x not in before]
        removed = [x for x in dict.fromkeys(edits.get(field + "Removed", []) + before) if x not in after]
        edits[field + "Added"], edits[field + "Removed"] = added, removed
    else:
        fields = [f for f in edits.get("fields", []) if f != field]
        edits["fields"] = fields + ([field] if after is not None else [])
    prof.details_json = json.dumps(details)


def _merge(parsed: list[str], edits: dict, key: str) -> list[str]:
    removed = set(edits.get(key + "Removed", []))
    return list(dict.fromkeys([x for x in parsed if x not in removed] + edits.get(key + "Added", [])))


def save_parsed(db: Session, prof: CandidateProfile, user: User, text: str, parsed: dict, sample: str = "",
                reworded: bool = False) -> list[str]:
    """Copy a parse result into `prof` (the caller commits). Returns the names of the kept entries.
    reworded: the same resume with corrected wording, so entries made by hand always stay."""
    old = details_of(prof)
    if reworded:
        sample = old.get("sample", "")
    clean = not reworded and (bool(sample) or is_demo_account(user.email) or is_sample(prof))
    edits = {} if clean else old.get("userEdits") or {}
    details = dict(parsed.get("details") or {})

    if prof.age is not None and not old.get("dob") and not old.get("ageAsOf") and prof.updated_at:
        old["ageAsOf"] = prof.updated_at.date().isoformat()  # saved before this date was recorded

    values = {f: parsed[f] for f in EDITABLE_FIELDS}
    values["email"] = values["email"] or user.email
    kept = [f for f in edits.get("fields", []) if f in values]
    if not clean:
        # the new resume does not say: the value already on the profile is better than a default
        stated = (details.get("quality") or {}).get("fields", {}).get("category", {}).get("status") == "found"
        if values["age"] is None and prof.age is not None and "age" not in kept:
            kept.append("age")
        if not stated and (prof.category or "General") != "General" and "category" not in kept:
            kept.append("category")
    for f, v in values.items():
        if f not in kept:
            setattr(prof, f, v)
    if "age" in kept:
        for k in ("dob", "ageAsOf"):  # these two explain the age, so they stay with it
            details.pop(k, None)
            if old.get(k):
                details[k] = old[k]

    skills, degrees = _merge(parsed["skills"], edits, "skills"), _merge(parsed["degrees"], edits, "degrees")
    kept += [k for k, new in (("skills", skills), ("degrees", degrees)) if set(new) != set(parsed[k])]
    studying = edits.get("studying") or {}
    details["pursuing"] = [d for d in degrees if studying.get(d, d in parsed["pursuing"])]
    prof.resume_text = text
    prof.skills_json, prof.degrees_json = json.dumps(skills), json.dumps(degrees)
    prof.level = degree_level(db, degrees)
    prof.exec_flag, prof.words = bool(parsed["exec"]), int(parsed["words"])
    if edits:
        details["userEdits"] = edits
    if sample:
        details["sample"] = sample
    prof.details_json = json.dumps(details)
    prof.resume_sha256 = None  # set again by the upload path when a file is stored
    return [LABELS.get(f, f) for f in kept]
