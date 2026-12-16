import json
from .models import Application, CandidateProfile, GovtJob, PrivateJob, User
from .services.nlp_parser import cand_level


def user_to_dict(u: User) -> dict:
    return {"id": u.id, "name": u.name, "email": u.email, "role": u.role}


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
        "level": p.level,
        "years": p.years,
        "age": p.age,
        "category": p.category,
        "pwd": p.pwd,
        "exec": p.exec_flag,
        "words": p.words,
        "seniority": cand_level(p.years, p.exec_flag),
    }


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
