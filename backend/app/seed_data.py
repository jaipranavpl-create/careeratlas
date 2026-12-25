import json
from sqlalchemy.orm import Session

from .models import (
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
from .config import ENABLE_DEMO_LOGIN
from .security import hash_password
from .services.catalog import get_bundle, load_custom_skills
from .services.nlp_parser import parse_resume


# Rules that are shown in the Admin console but are fixed in code. Saving a new value would
# silently have no effect, so the API refuses it with this explanation instead.
READ_ONLY_RULES = {
    "matching_weights": "Match weights are fixed in code (services/matcher.py) because they were chosen and "
                        "checked on the evaluation sets. Change them there and re-run eval/run_match_eval.py.",
    "seniority_thresholds": "Seniority thresholds are fixed in code (nlp_parser.cand_level). Change them there "
                            "and re-run the tests.",
}


def sync_rules(db: Session) -> None:
    """Make the stored rules match what the engine actually uses, and load the editable ones."""
    import logging

    from .services import matcher

    log = logging.getLogger("careeratlas.seed")
    mw = db.query(EligibilityRule).filter(EligibilityRule.rule_key == "matching_weights").first()
    if mw:
        mw.value_json = json.dumps(matcher.current_weights())
        mw.description = "Read-only. Weighting of skill overlap, semantic similarity, degree fit and experience fit in the private-job match score."
    st = db.query(EligibilityRule).filter(EligibilityRule.rule_key == "seniority_thresholds").first()
    if st:
        st.description = "Read-only. Minimum years of experience used to map candidate seniority levels (Entry to MD/CEO/CXO)."
    cr = db.query(EligibilityRule).filter(EligibilityRule.rule_key == "category_relaxation").first()
    if cr:
        try:
            matcher.set_relaxation(json.loads(cr.value_json or "{}"))
        except ValueError as exc:
            log.error("Stored category_relaxation rule is invalid (%s); using defaults", exc)
            matcher.set_relaxation(matcher.DEFAULT_RELAXATION)
    db.commit()


def degree_bucket(deg_id: str, level: float) -> str:
    if deg_id == "10th":
        return "sslc"
    if deg_id == "12th_sci":
        return "plus2_sci"
    if deg_id == "12th_com":
        return "plus2_com"
    if deg_id == "12th_arts":
        return "plus2_hum"
    if deg_id == "iti":
        return "iti"
    if level == 2.5 or deg_id in ("diploma_eng", "deled", "dpharm"):
        return "diploma"
    if deg_id == "phd" or level >= 5.0:
        return "phd"
    if level >= 4.0:
        return "pg"
    return "ug"


def seed_database(db: Session) -> None:
    bundle = get_bundle()
    companies = bundle["COMPANIES"]

    # 1. Seed demo accounts for Candidate, Recruiter, Admin
    demo_users = [
        ("Demo Candidate", "candidate@talentlens.demo", "candidate"),
        ("Demo Recruiter", "recruiter@talentlens.demo", "recruiter"),
        ("Demo Admin", "admin@talentlens.demo", "admin"),
    ]
    for name, email, role in (demo_users if ENABLE_DEMO_LOGIN else []):
        u = db.query(User).filter(User.email == email).first()
        if not u:
            u = User(
                name=name,
                email=email,
                password_hash=hash_password("demo1234"),
                role=role,
                is_active=True,
                email_verified=True,
            )
            db.add(u)
            db.flush()
        if not db.query(UserPreference).filter(UserPreference.user_id == u.id).first():
            db.add(UserPreference(user_id=u.id))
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
                company_color=co.get("color", "#172C49"),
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
                details_json=json.dumps(parsed.get("details") or {}),
            ))

    # 5. Seed degree & qualification catalogue
    if db.query(CatalogDegree).count() == 0:
        for d in bundle["DEGREES"]:
            db.add(CatalogDegree(
                id=d["id"],
                name=d["name"],
                level=float(d["level"]),
                group_name=d["group"],
                category_bucket=degree_bucket(d["id"], float(d["level"])),
                active=True,
            ))

    # 6. Seed skill catalogue
    if db.query(CatalogSkill).count() == 0:
        for sid, syns in bundle["SKILLS"].items():
            db.add(CatalogSkill(
                id=sid,
                synonyms_json=json.dumps(syns),
                category="Core",
                active=True,
            ))

    # 7. Seed eligibility rules
    if db.query(EligibilityRule).count() == 0:
        rules = [
            EligibilityRule(
                rule_key="category_relaxation",
                name="Government Category Age Relaxation",
                description="Additional upper age relaxation years applied for reserved categories and PwBD unless marked noRelax.",
                value_json=json.dumps({"OBC": 3, "SC": 5, "ST": 5, "PwBD": 10}),
            ),
            EligibilityRule(
                rule_key="seniority_thresholds",
                name="Private Sector Seniority Experience Thresholds",
                description="Minimum years of experience used to map candidate seniority levels (Entry to MD/CEO/CXO).",
                value_json=json.dumps({"Entry": 0, "Mid": 2, "Senior": 5, "Manager": 8, "Director": 12, "CXO": 16}),
            ),
            EligibilityRule(
                rule_key="matching_weights",
                name="Semantic + Skill Matching Weights",
                description="Weighting across exact/family skills, semantic cosine similarity, degree fit, and experience fit.",
                value_json=json.dumps({"skills": 0.52, "semantic": 0.12, "degree": 0.18, "experience": 0.18}),
            ),
        ]
        for r in rules:
            db.add(r)

    # 8. Seed data sources
    if db.query(DataSource).count() == 0:
        sources = [
            DataSource(id="src_upsc", name="Union Public Service Commission (UPSC)", sector="Government", url="https://upsc.gov.in", sync_mode="Admin Curated", status="Active"),
            DataSource(id="src_ssc", name="Staff Selection Commission (SSC)", sector="Government", url="https://ssc.gov.in", sync_mode="Admin Curated", status="Active"),
            DataSource(id="src_ibps", name="IBPS / Public Sector Banking Notifications", sector="Government", url="https://www.ibps.in", sync_mode="Admin Curated", status="Active"),
            DataSource(id="src_rrb", name="Railway Recruitment Boards (RRB)", sector="Government", url="https://indianrailways.gov.in", sync_mode="Admin Curated", status="Active"),
            DataSource(id="src_corp", name="Recruiter & Enterprise Openings Portal", sector="Private", url="internal://private-jobs", sync_mode="Real-time Recruiter API", status="Active"),
        ]
        for s in sources:
            db.add(s)

    db.commit()
    sync_rules(db)
    load_custom_skills(db)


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
