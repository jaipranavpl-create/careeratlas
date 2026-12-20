"""Rule-based eligibility against kb_recruitments. No AI, no similarity scores: only stored rules.

Result categories (the API returns the code and a label):
  eligible                      - every recorded rule is met
  eligible_with_certification   - education level met; a named certificate/licence is not declared
  eligible_with_experience      - education level met; required experience is not declared
  eligible_with_subject         - met, but a subject/language/specialisation condition must be confirmed
  not_eligible                  - a recorded rule is clearly not met (education, upper/lower age, 'must not hold')
  insufficient_information      - the rule is missing, the qualification equivalence is not established, or
                                  the record itself is unverified (a provisional outcome is still shown)
"""
from __future__ import annotations

from datetime import date
from typing import Optional

from sqlalchemy.orm import Session

from ..models import KBQualification, KBRecordSource, KBRecruitment, KBRecruitmentQualification, KBRecruitmentRequirement, KBSource

LABELS = {
    "eligible": "Eligible",
    "eligible_with_certification": "Eligible with additional certification",
    "eligible_with_experience": "Eligible with additional experience",
    "eligible_with_subject": "Eligible only with a specific subject, language or specialisation",
    "not_eligible": "Not eligible",
    "insufficient_information": "Insufficient information to determine eligibility",
}
LEVEL_NAMES = {7: "Standard VII", 8: "Class 8", 10: "Class 10 / SSLC", 11: "ITI", 12: "Class 12 / Plus Two", 13: "Diploma",
               15: "a bachelor's degree", 17: "a master's degree", 19: "a doctorate"}


def effective_status(obj) -> str:
    return getattr(obj, "admin_status", None) or obj.verification_status


def _ancestors(q: KBQualification, by_id: dict) -> list[str]:
    out, cur, seen = [], q, set()
    while cur is not None and cur.id not in seen:
        seen.add(cur.id)
        out.append(cur.id)
        cur = by_id.get(cur.parent_id) if cur.parent_id else None
    return out


def _meets_min(q: KBQualification, min_rank: int) -> str:
    """ok | fail | unknown for one qualification against a minimum level."""
    if q.rank is None:
        return "unknown"  # professional qualifications, certificates: not on the ladder
    if min_rank <= 8:
        return "ok"
    if q.level == "iti":
        if min_rank <= 10:
            entry = (q.entry_requirement or "").lower()
            return "ok" if "10th" in entry else "unknown"
        return "unknown"  # ITI vs Plus Two / degree equivalence is post-specific
    if q.level == "diploma" and min_rank == 12:
        return "unknown"  # diploma-for-Plus-Two equivalence is post-specific
    return "ok" if q.rank >= min_rank else "fail"


def evaluate(db: Session, rec: KBRecruitment, qualification_ids: list[str], age: Optional[int] = None,
             state: Optional[str] = None, experience_years: Optional[float] = None,
             held: Optional[list[str]] = None, today: Optional[date] = None, by_id: Optional[dict] = None) -> dict:
    today = today or date.today()
    held = set(held or [])
    by_id = by_id if by_id is not None else {q.id: q for q in db.query(KBQualification).all()}
    cand = [by_id[i] for i in qualification_ids if i in by_id]
    cand_ids = {a for q in cand for a in _ancestors(q, by_id)} | {q.id for q in cand}
    held_all = held | cand_ids
    unknown_input = [i for i in qualification_ids if i not in by_id]

    met, unmet, missing, conditions, notes = [], [], [], [], []
    hard_fail = qual_unknown = need_cert = need_exp = need_subject = False

    accepted = [r.qualification_id for r in db.query(KBRecruitmentQualification).filter_by(recruitment_id=rec.id).all()]
    if not cand:
        qual_unknown = True
        notes.append("No recognised qualification was given.")
    elif accepted:
        hit = [a for a in accepted if a in cand_ids]
        if hit:
            met.append(f"Holds the required qualification: {', '.join(by_id[a].name for a in hit)}.")
        else:
            names = ", ".join(by_id[a].name for a in accepted if a in by_id)
            top = max((by_id[a].rank or 0) for a in accepted if a in by_id) if any(a in by_id for a in accepted) else 0
            if rec.min_rank is None and any(q.rank is not None and q.rank > top for q in cand):
                # A higher qualification may or may not 'pre-suppose' the named one; that is decided per notification.
                qual_unknown = True
                notes.append(f"The notification names {names}. You hold a higher qualification; whether it is accepted as "
                             "equivalent or higher is decided by the recruiting body and was not established.")
            elif rec.min_rank is None:
                hard_fail = True
                unmet.append(f"The notification names {names}; your qualification is not on that list (qualifications "
                             "declared equivalent by Government order may also be accepted — check the notification).")
            else:
                notes.append(f"The notification names {names}; your qualification is not on that list.")
    if cand and rec.min_rank is not None and not (accepted and any(a in cand_ids for a in accepted)):
        results = [_meets_min(q, rec.min_rank) for q in cand]
        need = LEVEL_NAMES.get(rec.min_rank, f"level {rec.min_rank}")
        if "ok" in results:
            met.append(f"Meets the minimum education level ({need}).")
        elif "unknown" in results:
            qual_unknown = True
            notes.append(f"Requires {need}. Whether your qualification counts as equivalent is decided per notification and was not established.")
        else:
            hard_fail = True
            unmet.append(f"Requires at least {need}.")
    if cand and rec.max_rank is not None:
        over = [q.name for q in cand if q.rank is not None and q.rank > rec.max_rank]
        if over:
            hard_fail = True
            unmet.append(f"This post is closed to candidates holding {', '.join(over)} (the notification sets an upper limit on qualifications).")
        else:
            met.append("Within the maximum qualification allowed for this post.")
    if cand and rec.min_rank is None and not accepted:
        qual_unknown = True
        notes.append("The education rule for this record is not stored in a checkable form.")

    for req in db.query(KBRecruitmentRequirement).filter_by(recruitment_id=rec.id).all():
        if req.kind in ("certificate", "licence"):
            if req.ref and req.ref in held_all:
                met.append(f"Declared: {req.text}.")
            else:
                need_cert = True
                missing.append(req.text)
        elif req.kind == "experience":
            if req.years is not None and experience_years is not None and experience_years >= req.years:
                met.append(f"Declared {experience_years:g} years of experience; the notification requires: {req.text}.")
                conditions.append("Experience must be of the specific kind stated in the notification.")
            else:
                need_exp = True
                missing.append(req.text)
        elif req.kind in ("language", "subject"):
            need_subject = True
            conditions.append(req.text)
        elif req.kind == "degree":
            qual_unknown = True
            notes.append(f"Requires: {req.text} (not checkable from the level alone).")
        else:
            conditions.append(req.text)

    if age is not None:
        if rec.age_min is not None and age < rec.age_min:
            hard_fail = True
            unmet.append(f"Minimum age is {rec.age_min}.")
        elif rec.age_max is not None and age > rec.age_max:
            hard_fail = True
            unmet.append(f"Age {age} is above the recorded upper limit of {rec.age_max}. Category-based relaxations may raise this limit — see the notification.")
        elif rec.age_min is not None or rec.age_max is not None:
            met.append(f"Age {age} is within the recorded limits ({rec.age_min if rec.age_min is not None else '—'}–{rec.age_max if rec.age_max is not None else 'no upper limit'}).")
        else:
            notes.append("No age limit is recorded for this entry.")
    else:
        notes.append("Age was not checked (not provided).")
    if rec.restricted_to:
        conditions.append(f"Open only to: {rec.restricted_to}.")
    if rec.state and state and state.strip().lower() != rec.state.lower():
        notes.append(f"This is a {rec.state} recruitment; check its domicile and language rules.")
    if unknown_input:
        notes.append(f"Unrecognised qualification ids ignored: {', '.join(unknown_input)}.")

    if hard_fail:
        code = "not_eligible"
    elif qual_unknown:
        code = "insufficient_information"
    elif need_cert:
        code = "eligible_with_certification"
    elif need_exp:
        code = "eligible_with_experience"
    elif need_subject:
        code = "eligible_with_subject"
    else:
        code = "eligible"

    status = effective_status(rec)
    provisional = None
    if status in ("unverified", "outdated", "rejected") and code != "not_eligible":
        provisional, code = code, "insufficient_information"
        notes.insert(0, "This entry's rules are not verified against an official source, so no eligibility verdict is given. The provisional reading is shown for guidance only.")
    elif status in ("secondary", "conflicting"):
        notes.insert(0, "Rules come from secondary sources" + (" that disagree with each other" if status == "conflicting" else "") + "; confirm on the official notification.")

    if rec.last_date:
        open_state = "closed" if rec.last_date < today.isoformat() else "open"
    else:
        open_state = "unknown"

    ev = db.query(KBRecordSource, KBSource).join(KBSource, KBSource.id == KBRecordSource.source_id).filter(
        KBRecordSource.entity_type == "recruitment", KBRecordSource.entity_id == rec.id).all()
    return {
        "recruitmentId": rec.id, "title": rec.title, "organisation": rec.organisation, "level": rec.level, "state": rec.state,
        "result": code, "resultLabel": LABELS[code], "provisionalResult": provisional,
        "provisionalLabel": LABELS.get(provisional) if provisional else None,
        "met": met, "unmet": unmet, "missing": missing, "conditions": conditions, "notes": notes,
        "verificationStatus": status, "lastDate": rec.last_date, "applicationWindow": open_state,
        "applicationWindowLabel": {"closed": "Closed — reference only, not a current vacancy", "open": "Closing date has not passed — confirm on the official site",
                                   "unknown": "Dates not verified"}[open_state],
        "cycle": rec.cycle,
        "evidence": [{"sourceId": s.id, "title": s.title, "url": s.url, "sourceType": s.source_type, "field": e.field,
                      "excerpt": e.excerpt, "accessed": s.accessed_date} for e, s in ev],
    }
