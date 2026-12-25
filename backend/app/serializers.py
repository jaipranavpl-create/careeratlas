import json
from .models import (
    Application,
    CandidateProfile,
    CatalogDegree,
    CatalogSkill,
    DataSource,
    EligibilityRule,
    GovtJob,
    PrivateJob,
    User,
    UserPreference,
)
from .security import has_usable_password
from .services.nlp_parser import cand_level
from .services.profile_store import current_age, pursuing_of


def user_to_dict(u: User) -> dict:
    return {
        "id": u.id,
        "name": u.name,
        "email": u.email,
        "role": u.role,
        "is_active": bool(getattr(u, "is_active", True)),
        "email_verified": bool(getattr(u, "email_verified", False)),
        "has_password": has_usable_password(u),
        "created_at": u.created_at.isoformat() if u.created_at else None,
    }


def preferences_to_dict(pref: UserPreference) -> dict:
    return {
        "theme": pref.theme,
        "email_notifications": pref.email_notifications,
        "job_alerts": pref.job_alerts,
        "application_updates": pref.application_updates,
        # discoverable only with a recorded opt-in (see models.UserPreference)
        "profile_visible": bool(pref.profile_visible and pref.discoverable_at),
        "discoverable_at": pref.discoverable_at.isoformat() if getattr(pref, "discoverable_at", None) else None,
        "allow_recruiter_contact": pref.allow_recruiter_contact,
        "ai_consent": bool(getattr(pref, "ai_consent", False)),
        "ai_consent_at": pref.ai_consent_at.isoformat() if getattr(pref, "ai_consent_at", None) else None,
    }


def profile_to_dict(p: CandidateProfile) -> dict:
    skills = json.loads(p.skills_json or "[]")
    degrees = json.loads(p.degrees_json or "[]")
    return {
        "id": p.id,
        "userId": p.user_id,
        "isPool": p.is_pool,
        "resume_text": p.resume_text,
        "name": p.name,
        "email": p.email,
        "phone": p.phone,
        "skills": skills,
        "degrees": degrees,
        "pursuing": pursuing_of(p),
        "level": p.level,
        "years": p.years,
        "age": current_age(p),
        "category": p.category,
        "pwd": p.pwd,
        "exec": p.exec_flag,
        "words": p.words,
        "details": json.loads(getattr(p, "details_json", None) or "{}"),
        "resumeFile": ({"name": p.resume_file_name, "type": p.resume_file_type, "size": p.resume_file_size}
                       if getattr(p, "resume_file_key", None) else None),
        "seniority": cand_level(p.years, p.exec_flag),
    }


# Fields a recruiter never receives: protected characteristics that must not influence private
# hiring decisions (age, reservation category, disability) and the internal user id.
_RECRUITER_HIDDEN = ("age", "category", "pwd", "userId")


def recruiter_profile_view(p: CandidateProfile, relation: str, contact_allowed: bool) -> dict:
    """What a recruiter may see of one candidate.

    relation: "applicant" (applied to this recruiter's job), "discoverable" (opted in to
    discovery) or "sample" (synthetic demo profile). Contact details are shown for applicants,
    and for discoverable candidates only if they allow recruiter contact."""
    d = profile_to_dict(p)
    for k in _RECRUITER_HIDDEN:
        d.pop(k, None)
    if relation == "discoverable":
        # opted in to discovery, not to sharing the full resume: parsed summary only
        d["resume_text"] = ""
        if not contact_allowed:
            d["email"] = ""
            d["phone"] = ""
    det = d.get("details") or {}
    # userEdits names the fields the candidate corrected, which would reveal e.g. a category or disability entry
    for k in ("dob", "ageAsOf", "address", "contact", "links", "userEdits", "sample"):
        det.pop(k, None)
    d["relation"] = relation
    d["contactVisible"] = bool(d.get("email") or d.get("phone"))
    if relation != "applicant":
        d["resumeFile"] = None
    return d


def private_job_to_dict(j: PrivateJob) -> dict:
    return {
        "id": j.id,
        "title": j.title,
        "company": j.company,
        "companyName": j.company_name,
        "companyColor": j.company_color,
        "level": j.level,
        "minExp": j.min_exp,
        "degrees": json.loads(j.degrees_json or "[]"),
        "skills": json.loads(j.skills_json or "[]"),
        "preferredSkills": json.loads(getattr(j, "preferred_skills_json", None) or "[]"),
        "salary": [j.salary_min, j.salary_max],
        "dept": j.dept,
        "location": j.location,
        "type": j.job_type,
        "posted": j.posted_days,
        "openings": j.openings,
        "desc": j.description,
        "custom": j.custom,
    }


def govt_job_to_dict(g: GovtJob) -> dict:
    qual: dict = {"min": g.qual_min, "text": g.qual_text}
    if g.qual_any_json:
        qual["any"] = json.loads(g.qual_any_json)
    out = {
        "id": g.id,
        "name": g.name,
        "org": g.org,
        "posts": json.loads(g.posts_json or "[]"),
        "qual": qual,
        "age": [g.age_min, g.age_max],
        "skills": json.loads(g.skills_json or "[]"),
        "pay": g.pay,
        "sector": g.sector,
        "vac": g.vac,
    }
    if g.need_all:
        out["needAll"] = True
    if g.no_relax:
        out["noRelax"] = True
    return out


def application_to_dict(a: Application) -> dict:
    return {
        "id": a.id,
        "kind": a.kind,
        "jobId": a.job_id,
        "title": a.title,
        "company": a.company,
        "score": a.score,
        "date": a.applied_date,
        "status": a.status,
    }


def degree_to_dict(d: CatalogDegree) -> dict:
    return {
        "id": d.id,
        "name": d.name,
        "level": d.level,
        "group": d.group_name,
        "categoryBucket": d.category_bucket,
        "active": d.active,
    }


def skill_to_dict(s: CatalogSkill) -> dict:
    return {
        "id": s.id,
        "synonyms": json.loads(s.synonyms_json or "[]"),
        "category": s.category,
        "active": s.active,
    }


def rule_to_dict(r: EligibilityRule) -> dict:
    return {
        "ruleKey": r.rule_key,
        "name": r.name,
        "description": r.description,
        "value": json.loads(r.value_json or "{}"),
    }


def source_to_dict(s: DataSource) -> dict:
    return {
        "id": s.id,
        "name": s.name,
        "sector": s.sector,
        "url": s.url,
        "syncMode": s.sync_mode,
        "status": s.status,
    }
