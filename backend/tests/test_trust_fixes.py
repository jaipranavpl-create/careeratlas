"""
Results people rely on: eligibility, one match score everywhere, the recruiter flow, admin skills.

    python tests/test_trust_fixes.py
"""
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _testdb  # noqa: E402

TEST_DB = _testdb.configure("test_trust_fixes")
os.environ.update(STORAGE_BACKEND="none", ENABLE_SBERT="false", ENABLE_SPACY="false", EMAIL_BACKEND="console",
                  AI_PROVIDER="mock", AI_FALLBACK_PROVIDER="", RATE_LIMIT_ENABLED="false")
os.environ.pop("APP_ENV", None)
sys.stdout.reconfigure(encoding="utf-8")

from fastapi.testclient import TestClient  # noqa: E402

from app.database import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import CandidateProfile  # noqa: E402
from app.services.ai.guard import redact_pii  # noqa: E402
from app.services.nlp_parser import line_degrees, parse_resume  # noqa: E402

RESULTS: list[tuple[str, bool]] = []
TODAY = date.today()


def check(name: str, cond: bool, info="") -> None:
    RESULTS.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  -> {str(info)[:300]}"))


def group(fn, *args):
    try:
        fn(*args)
    except Exception as exc:  # one broken group must not hide the others
        check(f"{fn.__name__} ran to the end", False, f"{type(exc).__name__}: {exc}")


# ---- the parser ---------------------------------------------------------------------------------
def whose_degree():
    for line in ("Mentored 5 MBA interns and B.Tech trainees", "Taught class 10 and class 12 students", "Managed physiotherapy clinic operations",
                 "Hotel Management software developer", "Recruited B.Tech graduates from 12 colleges", "Lecturer, Government Polytechnic, Kollam",
                 "Assistant to Chartered Accountant", "Worked with chartered accountants on audits", "PhD supervisor for 3 scholars"):
        check(f"not the candidate's: {line}", line_degrees(line, line.lower()) == [], line_degrees(line, line.lower()))
    for line, want in (("Trained Graduate Teacher, B.Ed, Kerala University", "bed"), ("Bachelor of Physiotherapy, 2015", "bpt"), ("Diploma in Hotel Management, IHM Kovalam", "bhm"),
                       ("B.Tech CSE, NIT Calicut, ranked 3rd of 120 students", "btech_cse"), ("Completed MBA from IIM Kozhikode", "mba"), ("Government Polytechnic College, Kannur", "diploma_eng")):
        check(f"the candidate's: {line}", want in line_degrees(line, line.lower()), line_degrees(line, line.lower()))


def unfinished_degree():
    y = TODAY.year
    for text in ("B.Tech Computer Science (pursuing)", f"B.Tech Computer Science, {y - 2} - {y + 2}", f"B.Tech Computer Science\nNIT Calicut, {y - 2} - {y + 2}",
                 f"B.Tech Computer Science, {y - 1} - Present", "Final year B.Tech Computer Science student"):
        check(f"still studying: {text!r}", parse_resume("Asha Nair\nEDUCATION\n" + text + "\n").get("pursuing") == ["btech_cse"], parse_resume("Asha Nair\nEDUCATION\n" + text)["degrees"])
    for text in (f"B.Tech Computer Science, {y - 5} - {y - 1}", "B.Tech Computer Science", f"B.Tech Computer Science, best final year project, {y - 4}",
                 f"B.Tech Computer Science, {y - 3}\nSoftware Engineer, Infosys, Jan {y - 2} - Present"):
        p = parse_resume("Asha Nair\nEDUCATION\n" + text + "\n")
        check(f"finished: {text!r}", p["degrees"] == ["btech_cse"] and p.get("pursuing") == [], p.get("pursuing"))


def dates_and_names():
    job = "Asha Nair\nEXPERIENCE\nEngineer, Infosys Ltd\n"
    y = TODAY.year
    p = parse_resume(job + f"Jan {y - 1} - Dec {y + 9}\n")
    check("a contract into the future counts up to today", p["years"] <= 2.0 and p["details"]["experience"][0]["end"] == "present", (p["years"], p["details"]["experience"]))
    check("a job that has not started counts nothing", parse_resume(job + f"Jan {y + 2} - Dec {y + 5}\n")["years"] == 0, parse_resume(job + f"Jan {y + 2} - Dec {y + 5}\n")["years"])
    want = TODAY.year - 2001 - ((TODAY.month, TODAY.day) < (3, 15))
    for dob in ("DOB: 15 March 2001", "Date of Birth: 15th Mar 2001", "DOB: March 15, 2001", "DOB: 2001-03-15", "D.O.B : 15/03/01", "Date of Birth: 15.03.2001"):
        check(f"age from {dob}", parse_resume("Asha Nair\n" + dob + "\n")["age"] == want, parse_resume("Asha Nair\n" + dob)["age"])
        check(f"hidden from the AI provider: {dob}", not any(c.isdigit() for c in redact_pii(dob)), redact_pii(dob))
    for head in ("RESUME\nAsha Nair", "CURRICULUM VITAE\nAsha Nair", "Curriculum Vitae of Asha Nair", "Bio Data\nAsha Nair", "Asha Nair | Data Analyst", "Name: Asha Nair",
                 "Kochi, Kerala\nAsha Nair", "Asha Nair, B.Tech"):
        check(f"name from {head!r}", parse_resume(head + "\nasha@example.com\n")["name"] == "Asha Nair", parse_resume(head + "\nasha@example.com\n")["name"])
    check("no name is not guessed", parse_resume("RESUME\nEXPERIENCE\nSKILLS\nasha@example.com\n")["name"] == "Candidate")


# ---- through the API ----------------------------------------------------------------------------
RESUME = ("Asha Nair\nasha@example.com | 9876543210\nAge: 24\nEDUCATION\nB.Tech Computer Science, NIT Calicut, 2022\nSKILLS\npython, sql, docker, react, git, java, rest api\n"
          "EXPERIENCE\nSoftware Engineer, Infosys Ltd\nJan 2023 - Present\n- Built APIs for 200 users\n")


def register(client, email, role="candidate") -> dict:
    r = client.post("/api/auth/register", json={"name": "Test Person", "email": email, "password": "Lantern-Orbit-57", "role": role})
    assert r.status_code == 201, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def analyse(client, h, text=RESUME) -> dict:
    r = client.post("/api/resumes/analyze", headers=h, json={"text": text})
    assert r.status_code == 200, r.text
    return r.json()["profile"]


def studying_and_eligibility(client):
    h = register(client, "study@example.com")
    p = analyse(client, h, RESUME.replace("NIT Calicut, 2022", f"NIT Calicut, {TODAY.year - 2} - {TODAY.year + 2}"))
    check("the profile lists the course as studying", p["degrees"] == ["btech_cse"] and p["pursuing"] == ["btech_cse"], (p["degrees"], p.get("pursuing")))
    m = client.get("/api/matches", headers=h).json()
    cgl = next(r for r in m["govNo"] + m["govOk"] if r["g"]["id"] == "g7")
    check("an unfinished degree is not a graduate's", cgl["eligible"] is False and any("not finished yet" in x for x in cgl["reasons"]), cgl["reasons"])
    check("private jobs still count it", any(r["degOk"] for r in m["fit"]))
    p = client.put("/api/profile", headers=h, json={"pursuing": []}).json()["profile"]
    m = client.get("/api/matches", headers=h).json()
    check("marking it finished opens the graduate posts", p["pursuing"] == [] and any(r["g"]["id"] == "g7" for r in m["govOk"]))
    p = analyse(client, h, RESUME.replace("NIT Calicut, 2022", f"NIT Calicut, {TODAY.year - 2} - {TODAY.year + 2}"))
    check("a later upload keeps that correction", p["pursuing"] == [], p["pursuing"])

    y = register(client, "doctor@example.com")
    analyse(client, y, f"Asha Nair\nEDUCATION\nMBBS, Medical College, {TODAY.year - 3} - {TODAY.year + 2}\nSKILLS\npatient care, diagnosis\n")
    m = client.get("/api/jobs/private?q=Medical Officer", headers=y).json()["jobs"]
    check("a regulated job needs the finished degree", m and all(not r["eligibility"]["eligible"] for r in m), [r["eligibility"] for r in m][:1])


def age_over_time(client):
    h = register(client, "age@example.com")

    def rewind(**details):
        with SessionLocal() as db:
            prof = db.query(CandidateProfile).filter(CandidateProfile.email == "asha@example.com").order_by(CandidateProfile.id.desc()).first()
            d = json.loads(prof.details_json)
            for k, v in details.items():
                d.pop(k, None) if v is None else d.update({k: v})
            prof.details_json = json.dumps(d)
            db.commit()
            if details.get("ageAsOf") is None:
                db.query(CandidateProfile).filter(CandidateProfile.id == prof.id).update({"updated_at": datetime.now(timezone.utc) - timedelta(days=800)})
                db.commit()

    def age():
        return client.get("/api/profile", headers=h).json()["profile"]["age"]

    analyse(client, h)
    check("age as written", age() == 24, age())
    rewind(ageAsOf=(TODAY - timedelta(days=800)).isoformat())
    check("a saved age grows with time", age() == 26, age())
    r = client.put("/api/profile", headers=h, json={"age": 30}).json()["profile"]
    check("a typed age starts from today", r["age"] == 30, r["age"])
    rewind(ageAsOf=None)
    check("a profile saved before this was recorded grows too", age() == 32, age())
    analyse(client, h, RESUME.replace("Age: 24", "DOB: 15 March 2001"))
    client.put("/api/profile", headers=h, json={"age": None})
    analyse(client, h, RESUME.replace("Age: 24", "DOB: 15 March 2001"))
    check("with a date of birth the age is exact", age() == TODAY.year - 2001 - ((TODAY.month, TODAY.day) < (3, 15)), age())


def one_score_one_verdict(client):
    h, rec = register(client, "score@example.com"), register(client, "score.rec@example.com", "recruiter")
    analyse(client, h)
    m = client.get("/api/matches", headers=h).json()
    top = m["fit"][0]
    jid, title, score = top["job"]["id"], top["job"]["title"], top["score"]
    directory = client.get("/api/directory", headers=h).json()["items"]
    seen = {
        "search": next(r["score"] for r in client.get("/api/jobs/private", headers=h, params={"q": title}).json()["jobs"] if r["job"]["id"] == jid),
        "directory": next(i["matchScore"] for i in directory if i["designation"] == title),
        "roadmap": client.get("/api/roadmap/private", headers=h, params={"role": title}).json()["evaluation"]["score"],
        "application": client.post("/api/applications", headers=h, json={"kind": "private", "jobId": jid}).json()["application"]["score"],
    }
    ladder = client.get("/api/roadmap/private", headers=h, params={"role": title}).json()["ladder"]
    seen["career ladder"] = next(x["score"] for x in ladder if x["title"] == title)
    check(f"{title}: the Matches score everywhere", set(seen.values()) == {score}, (score, seen))

    job = client.post("/api/jobs/private", headers=rec, json={"title": "Graph Platform Engineer", "companyName": "Acme", "skills": ["python", "docker"], "desc": "Neo4j knowledge graphs"}).json()["job"]
    own = next(r["score"] for r in client.get("/api/jobs/private", headers=h, params={"q": "Graph Platform"}).json()["jobs"])
    app_score = client.post("/api/applications", headers=h, json={"kind": "private", "jobId": job["id"]}).json()["application"]["score"]
    ranked = client.get(f"/api/recruiter/jobs/{job['id']}/candidates", headers=rec).json()["candidates"]
    theirs = next(c["evaluation"]["score"] for c in ranked if c["profile"]["relation"] == "applicant")
    check("candidate, application and recruiter see one score", own == app_score == theirs, (own, app_score, theirs))
    check("a new posting changes nobody's other scores", next(r["score"] for r in client.get("/api/matches", headers=h).json()["fit"] if r["job"]["id"] == jid) == score)

    by_id = {i["id"]: i for i in directory if i["kind"] == "govt"}
    rows = m["govOk"] + m["govNo"]
    check("Matches and Directory give the same verdict and score for every government job",
          rows and all((r["status"], r["score"]) == (by_id[r["g"]["id"]]["eligibilityStatus"], by_id[r["g"]["id"]]["matchScore"]) for r in rows),
          [(r["g"]["name"], r.get("status"), by_id[r["g"]["id"]]["eligibilityStatus"]) for r in rows if r.get("status") != by_id[r["g"]["id"]]["eligibilityStatus"]][:3])
    g = {r["g"]["id"]: r for r in rows}
    check("a GATE post is conditional and says why", g["g28"]["status"] == "CONDITIONAL" and "Valid GATE score" in g["g28"]["conditions"], g["g28"].get("conditions"))
    check("SSC CHSL asks for no fitness test ('Secondary' contains 'nda')", not any("fitness" in c for c in g["g8"]["conditions"]), g["g8"]["conditions"])
    check("NDA and police posts still do", all(any("fitness" in c for c in g[i]["conditions"]) for i in ("g29", "g34")))


def recruiter_flow(client):
    rec, a, b = register(client, "flow.rec@example.com", "recruiter"), register(client, "flow.a@example.com"), register(client, "flow.b@example.com")
    analyse(client, a)

    def post(**kw):
        return client.post("/api/jobs/private", headers=rec, json={"companyName": "Acme", "skills": ["python", "sql", "docker"], "desc": "python sql docker react git java rest api software engineer", **kw}).json()["job"]

    def apply(h, job):
        return client.post("/api/applications", headers=h, json={"kind": "private", "jobId": job["id"]})

    def ranked(job):
        return client.get(f"/api/recruiter/jobs/{job['id']}/candidates", headers=rec).json()["candidates"]

    med = post(title="Medical Officer", degrees=["mbbs"])
    apply(a, med)
    n = client.post(f"/api/recruiter/jobs/{med['id']}/auto-shortlist", headers=rec).json()["shortlistedCount"]
    check("auto-shortlist never picks someone without the required degree", n == 0, n)
    ok = post(title="Python Engineer", degrees=["btech_cse"])
    apply(a, ok)
    client.post(f"/api/recruiter/jobs/{ok['id']}/auto-shortlist", headers=rec)
    check("it still picks a qualified applicant", any(c["profile"]["relation"] == "applicant" and c["status"] == "Shortlisted" for c in ranked(ok)), [(c["evaluation"]["score"], c["status"]) for c in ranked(ok)])

    before = client.get("/api/notifications", headers=rec).json()["total"]
    r = apply(b, ok)
    check("no application without a resume, and the reason is given", r.status_code == 400 and "resume" in r.json()["detail"], (r.status_code, r.text))
    check("the recruiter is not told about someone they cannot see", client.get("/api/notifications", headers=rec).json()["total"] == before)
    check("catalogue jobs can still be tracked without one", client.post("/api/applications", headers=b, json={"kind": "private", "jobId": "p0_0"}).status_code == 201)

    job = post(title="Backend Developer")
    app_id = apply(a, job).json()["application"]["id"]
    pid = next(c["profile"]["id"] for c in ranked(job) if c["profile"]["relation"] == "applicant")

    def decide(status):
        return client.patch(f"/api/recruiter/jobs/{job['id']}/candidates/{pid}/status", headers=rec, json={"status": status})

    decide("Interview")
    client.delete(f"/api/applications/{app_id}", headers=a)
    again = apply(a, job).json()["application"]
    check("after withdrawing and applying again both sides see one status", again["status"] == "Interview" == next(c["status"] for c in ranked(job) if c["profile"]["id"] == pid), again["status"])
    decide("Rejected")
    client.delete(f"/api/applications/{again['id']}", headers=a)
    r = apply(a, job)
    check("a rejected application cannot simply be sent again", r.status_code == 409 and "closed" in r.json()["detail"], (r.status_code, r.text))

    items = client.get("/api/directory", headers=a, params={"q": "Backend Developer"}).json()["items"]
    mine = [i for i in items if i["id"] == job["id"]]
    check("Directory lists a recruiter's job beside the sample with the same title", len(mine) == 1 and mine[0]["designation"] == "Backend Developer" and any(i["id"].startswith("p") for i in items), [i["id"] for i in items])
    hidden = post(title="Quantum Baker", salary=[0, 0])
    pay = next(i["payOrSalary"] for i in client.get("/api/directory", headers=a, params={"q": "Quantum"}).json()["items"] if i["id"] == hidden["id"])
    check("an undisclosed salary says so", pay == "Not disclosed", pay)


def admin_skills(client):
    adm = {"Authorization": "Bearer " + client.post("/api/auth/demo-login", json={"role": "admin"}).json()["access_token"]}
    text = "Asha Nair\nSKILLS\nZig-Bee (mesh), python, C++/CLI interop\n"

    def skills():
        return client.post("/api/resumes/analyze", json={"text": text}).json()["profile"]["skills"]

    check("unknown before", "zigbee" not in skills())
    client.post("/api/admin/skills", headers=adm, json={"id": "zigbee", "synonyms": ["zigbee", "zig-bee"]})
    client.post("/api/admin/skills", headers=adm, json={"id": "c++/cli", "synonyms": ["c++/cli"]})  # characters with a meaning in patterns
    check("a skill added by an admin is found in resumes", {"zigbee", "c++/cli", "python"} <= set(skills()), skills())
    client.delete("/api/admin/skills/zigbee", headers=adm)
    check("and not after it is deleted", "zigbee" not in skills(), skills())


def docker_image():
    text = (BACKEND_DIR.parent / "Dockerfile").read_text(encoding="utf-8")
    check("the Docker image contains the knowledge base", "COPY backend/data backend/data" in text)


def main():
    try:
        for fn in (whose_degree, unfinished_degree, dates_and_names, docker_image):
            group(fn)
        with TestClient(app) as client:
            for fn in (studying_and_eligibility, age_over_time, one_score_one_verdict, recruiter_flow, admin_skills):
                group(fn, client)
    finally:
        engine.dispose()
        _testdb.cleanup(TEST_DB)
    failed = [n for n, ok in RESULTS if not ok]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} checks passed")
    if failed:
        print("FAILED:\n  " + "\n  ".join(failed))
        sys.exit(1)
    print("ALL_TRUST_FIX_TESTS_PASSED")


if __name__ == "__main__":
    main()
