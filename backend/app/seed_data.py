import json
from sqlalchemy.orm import Session

from .models import Application, CandidateProfile, GovtJob, PrivateJob, User
from .security import hash_password
from .services.catalog import get_bundle
from .services.nlp_parser import parse_resume


def seed_database(db: Session) -> None:
    bundle = get_bundle()
    companies = bundle["COMPANIES"]

    # 1. Seed demo accounts for Candidate, Recruiter, Admin
    demo_users = [
        ("Demo Candidate", "candidate@talentlens.demo", "candidate"),
        ("Demo Recruiter", "recruiter@talentlens.demo", "recruiter"),
        ("Demo Admin", "admin@talentlens.demo", "admin"),
    ]
    for name, email, role in demo_users:
        if not db.query(User).filter(User.email == email).first():
            db.add(User(
                name=name,
                email=email,
                password_hash=hash_password("demo1234"),
                role=role,
            ))
    db.flush()

    # 2. Seed private jobs
    if db.query(PrivateJob).count() == 0:
        for j in bundle["PRIVATE_JOBS"]:
            co = companies.get(j["company"], {})
            db.add(PrivateJob(
                id=j["id"],
                title=j["title"],
                company=j["company"],
                company_name=co.get("name", j["company"]),
                company_color=co.get("color", "#5b3df5"),
                level=int(j["level"]),
                min_exp=float(j["minExp"]),
                degrees_json=json.dumps(j["degrees"]),
                skills_json=json.dumps(j["skills"]),
                salary_min=float(j["salary"][0]),
                salary_max=float(j["salary"][1]),
                dept=j["dept"],
                location=j["location"],
                job_type=j["type"],
                posted_days=int(j["posted"]),
                openings=int(j["openings"]),
                description="",
                custom=False,
            ))

    # 3. Seed government jobs
    if db.query(GovtJob).count() == 0:
        seed_govt_jobs(db)

    # 4. Seed recruiter candidate pool
    if db.query(CandidateProfile).filter(CandidateProfile.is_pool.is_(True)).count() == 0:
        for text in bundle["CANDIDATE_POOL"]:
            parsed = parse_resume(text)
            db.add(CandidateProfile(
                user_id=None,
                is_pool=True,
                resume_text=text,
                name=parsed["name"],
                email=parsed["email"],
                phone=parsed["phone"],
                skills_json=json.dumps(parsed["skills"]),
                degrees_json=json.dumps(parsed["degrees"]),
                level=parsed["level"],
                years=parsed["years"],
                age=parsed["age"],
                category=parsed["category"],
                pwd=parsed["pwd"],
                exec_flag=parsed["exec"],
                words=parsed["words"],
            ))

    db.commit()


def seed_govt_jobs(db: Session) -> None:
    bundle = get_bundle()
    for g in bundle["GOVT_JOBS"]:
        qual = g["qual"]
        db.add(GovtJob(
            id=g["id"],
            name=g["name"],
            org=g["org"],
            posts_json=json.dumps(g["posts"]),
            qual_min=float(qual["min"]),
            qual_any_json=json.dumps(qual["any"]) if qual.get("any") else None,
            qual_text=qual["text"],
            need_all=bool(g.get("needAll", False)),
            age_min=int(g["age"][0]),
            age_max=int(g["age"][1]),
            no_relax=bool(g.get("noRelax", False)),
            skills_json=json.dumps(g["skills"]),
            pay=g["pay"],
            sector=g["sector"],
            vac=int(g["vac"]),
        ))
