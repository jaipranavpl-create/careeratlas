"""
One test group per critical bug found in the 2026-12-25 review, so none can come back unnoticed.

  1. a small request could keep the whole server busy for minutes
  2. "Python (Intermediate)" was read as a Class 12 pass and its skills were dropped
  3. an employer called "PWD" marked the candidate as a person with disability
  4. the ATS auto-fix produced wrong words ("Drived") and changed meanings
  5. samples, uploads and auto-fix overwrote what the candidate had entered

    python tests/test_critical_fixes.py
"""
import os
import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _testdb  # noqa: E402

TEST_DB = _testdb.configure("test_critical_fixes")
os.environ.update(STORAGE_BACKEND="none", ENABLE_SBERT="false", ENABLE_SPACY="false", EMAIL_BACKEND="console",
                  AI_PROVIDER="mock", AI_FALLBACK_PROVIDER="")
os.environ.pop("APP_ENV", None)

from fastapi.testclient import TestClient  # noqa: E402

from app.database import engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services import ratelimit  # noqa: E402
from app.services.ats_engine import improve_text  # noqa: E402
from app.services.catalog import get_bundle  # noqa: E402
from app.services.nlp_parser import line_degrees, parse_resume  # noqa: E402

RESULTS: list[tuple[str, bool]] = []
HEAD = "Asha Nair\nasha@example.com | 9876543210\n"
RESUME = HEAD + ("EDUCATION\nB.Tech Computer Science, NIT Calicut, 2020\nSKILLS\npython, sql, docker, react, git\n"
                 "EXPERIENCE\nSoftware Engineer, Infosys Ltd\nJan 2021 - Dec 2023\n- Responsible for managing APIs for 200 users\n")


def check(name: str, cond: bool, info="") -> None:
    RESULTS.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  -> {str(info)[:300]}"))


# ---- 1. slow input ------------------------------------------------------------------------------
_SLOW = """
import sys
from app.services.ats_engine import ats_check
from app.services.ai.guard import redact_pii
for unit in ("a", "9", " ", "\\n", "\\n ", "!", "@", "a.", "((", "- ", "2019 - ", "x\\n"):
    text = "a" + (unit * 20000)[:20000]
    ats_check(text, "Staff Nurse")
    redact_pii(text, "Asha Nair")
print("FINISHED")
"""


def slow_input_tests(client):
    # A separate process, because a pattern that has gone wrong cannot be interrupted. All twelve
    # texts take a few seconds together; before the fix the first one alone took five.
    try:
        r = subprocess.run([sys.executable, "-c", _SLOW], cwd=BACKEND_DIR, capture_output=True, text=True, timeout=30)
        check("hostile 20 KB texts are analysed quickly", "FINISHED" in r.stdout, r.stderr[-300:])
    except subprocess.TimeoutExpired:
        check("hostile 20 KB texts are analysed quickly", False, "still running after 30 s")
    for text, want in (("Mail asha.n+cv@mail.example.co.in.", "asha.n+cv@mail.example.co.in"), ("Asha\nasha@example.com|98", "asha@example.com")):
        check(f"e-mail still found: {want}", parse_resume(text)["email"] == want, parse_resume(text)["email"])

    ratelimit.reset_all()
    codes = [client.post("/api/ats/check", json={"text": "Asha Nair\npython"}).status_code for _ in range(31)]
    check("anonymous ATS checks are rate limited", codes[:30] == [200] * 30 and codes[30] == 429, codes)
    token = register(client, "limits@example.com", reset=False)
    check("a signed-in user is not blocked by the shared address",
          client.post("/api/ats/check", headers=token, json={"text": "Asha Nair\npython"}).status_code == 200)


# ---- 2. "intermediate" --------------------------------------------------------------------------
def intermediate_tests():
    p = parse_resume(HEAD + "SKILLS\nPython (Intermediate), SQL (Advanced), Docker, React\n")
    check("skills with a level are kept", {"python", "sql", "docker", "react"} <= set(p["skills"]), p["skills"])
    check("a skill level is not a qualification", p["degrees"] == [] and p["level"] == 0, p["degrees"])
    for line in ("Languages: English (Fluent), Hindi (Intermediate)", "Java - Intermediate", "Data Science (Intermediate)",
                 "Intermediate: Python, SQL", "Excel: intermediate level", "Intermediate proficiency in Tamil", "SQL (Intermediate), 2019"):
        check(f"not Class 12: {line}", not any(d.startswith("12th") for d in line_degrees(line.lower(), line.lower())), line_degrees(line.lower(), line.lower()))
    for line, want in (("Intermediate (PCM), UP Board, 2019", "12th_sci"), ("Intermediate (Arts), UP Board, 2018", "12th_arts"),
                       ("- Intermediate (PCM), UP Board, 2021 - 78%", "12th_sci"), ("Board of Intermediate Education, AP, 2018", "12th_any"),
                       ("Intermediate, Narayana College, 2018, 92%", "12th_any"), ("Class 12 (Commerce), CBSE", "12th_com")):
        check(f"still Class 12: {line}", want in line_degrees(line.lower(), line.lower()), line_degrees(line.lower(), line.lower()))


# ---- 3. PWD -------------------------------------------------------------------------------------
def pwd_tests():
    def pwd(line):
        return parse_resume(HEAD + line + "\nSKILLS\nautocad, excel\n")["pwd"]

    for line in ("Junior Engineer, Kerala PWD", "Junior Engineer | PWD | Kochi", "PWD - road works, Kollam", "PWD contractor (Class A)",
                 "Used ls, cd and pwd in Linux", "Taught differently abled children", "Volunteer for people with disabilities - 40% growth",
                 "Processed 20% disability claims faster", "PwD: No", "PwBD: No", "Person with disability: None",
                 "Age: 23    Category: ST    PwD: No", "Disability: Nil", "Marital status: Single, Disability: No"):
        check(f"not declared: {line}", pwd(line) is False)
    for line in ("PwD: Yes", "PWD: Yes", "PwBD", "Category: OBC | PwD", "Category: PWD", "OBC (NCL) / PwD", "Person with Disability (locomotor, 45%)",
                 "Differently abled", "Age: 31 | Category: General | Person with Disability (locomotor, 45%)", "Disability: 45% locomotor",
                 "Physically challenged: Yes"):
        check(f"declared: {line}", pwd(line) is True)


# ---- 4. auto-fix --------------------------------------------------------------------------------
def auto_fix_tests():
    for before, after in {
        "Responsible for driving sales": "Drove sales",
        "- Responsible for overseeing 12 stores": "- Oversaw 12 stores",
        "Responsible for teaching maths": "Taught maths",
        "Responsible for applying patches": "Applied patches",
        "Responsible for designing and developing APIs": "Designed and developed APIs",
        "Responsible for training 5 interns": "Trained 5 interns",
        "Responsible for the marketing budget": "Managed the marketing budget",
        "Responsible for managing stock, ensuring accuracy": "Managed stock, ensuring accuracy",
        "Responsible for managing staff, preparing reports and handling calls": "Managed staff, prepared reports and handled calls",
        "I was responsible for fixing bugs and making the UI better.": "Fixed bugs and improved the UI.",
        "I led a team": "Led a team",
        "Worked on REST APIs": "Contributed to REST APIs",
        "Helped the team with testing": "Supported the team with testing",
        "Good comunication, recieve mail at adress@goverment.example": "Good communication, receive mail at adress@goverment.example",
    }.items():
        got = improve_text(before)["text"]
        check(f"fixed: {before}", got == after, got)
    # not certain to be correct English with the same meaning: left for the candidate
    for line in ("Not responsible for payroll", "Worked on weekends to support customers", "Worked on a contract basis", "Never worked on production systems",
                 "Collaborated and worked on APIs", "I am a software developer", "I have 5 years of experience", "She helped to design it", "Helped design the app",
                 "Responsible for training materials", "Responsible for marketing campaigns", "Responsible for managing staff and training materials",
                 "Duties included filing, typing", "Name      Date      Place"):
        r = improve_text(line)
        check(f"left alone: {line}", r["text"] == line and r["changes"] == [], r["text"])
    # applying the fixes twice must not change the text again
    for key, text in get_bundle()["SAMPLE_RESUMES"].items():
        once = improve_text(text)["text"]
        check(f"fixing the {key} sample twice changes nothing more", improve_text(once)["changes"] == [], improve_text(once)["changes"])


# ---- 5. the candidate's own entries -------------------------------------------------------------
def register(client, email, role="candidate", reset=True) -> dict:
    if reset:
        ratelimit.reset_all()
    r = client.post("/api/auth/register", json={"name": "Test Person", "email": email, "password": "Lantern-Orbit-57", "role": role})
    assert r.status_code == 201, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def overwrite_tests(client):
    def upload(h, text):
        r = client.post("/api/resumes/upload", headers=h, files={"file": ("cv.txt", text.encode(), "text/plain")})
        assert r.status_code == 200, r.text
        return r.json()

    def edit(h, **fields):
        r = client.put("/api/profile", headers=h, json=fields)
        assert r.status_code == 200, r.text
        return r.json()["profile"]

    def profile(h):
        return client.get("/api/profile", headers=h).json()["profile"]

    a = register(client, "edits@example.com")
    upload(a, RESUME)
    edit(a, age=27, category="OBC", pwd=True)
    edit(a, skills=["python", "sql", "docker", "git", "kubernetes"])  # react removed, kubernetes added
    res = upload(a, RESUME + "- Added a line\nSKILLS\njava\n")
    p = res["profile"]
    check("upload keeps age, category and PwBD status", (p["age"], p["category"], p["pwd"]) == (27, "OBC", True), (p["age"], p["category"], p["pwd"]))
    check("upload keeps an added skill and a removed one stays removed", "kubernetes" in p["skills"] and "react" not in p["skills"], p["skills"])
    check("upload still brings in new skills", "java" in p["skills"], p["skills"])
    check("the answer names what was kept", {"age", "category", "PwBD status", "skills"} <= set(res.get("keptEdits", [])), res.get("keptEdits"))
    p = upload(a, RESUME + "Age: 30\nCategory: SC\n")["profile"]
    check("a manual correction wins over the resume text", (p["age"], p["category"]) == (27, "OBC"), (p["age"], p["category"]))
    edit(a, age=None)
    check("clearing the age hands it back to the resume", upload(a, RESUME + "Age: 31\n")["profile"]["age"] == 31)

    b = register(client, "fixes@example.com")
    upload(b, RESUME)
    edit(b, years=8, skills=["python", "kubernetes"])
    f = client.post("/api/ats/apply-fixes", headers=b, json={"role": "Backend Developer"}).json()
    check("auto-fix changes the wording only", f["changes"] and f["profile"]["years"] == 8 and set(f["profile"]["skills"]) == {"python", "kubernetes"},
          (f["profile"]["years"], f["profile"]["skills"]))
    again = upload(b, RESUME)
    check("the original file can be uploaded again after a fix", again["duplicate"] is False and again["text"].strip() == RESUME.strip(), again["duplicate"])

    c = register(client, "sample@example.com")
    check("a new account can load a sample", client.post("/api/resumes/sample/fresher", headers=c).status_code == 200)
    edit(c, category="ST", age=40)
    check("samples can be switched freely", client.post("/api/resumes/sample/mid", headers=c).status_code == 200)
    edit(c, category="ST", age=40)
    p = upload(c, RESUME)["profile"]
    check("nothing entered on a sample reaches the real profile", (p["category"], p["age"]) == ("General", None), (p["category"], p["age"]))
    r = client.post("/api/resumes/sample/senior", headers=c)
    check("a sample does not replace a real resume without confirmation", r.status_code == 409 and profile(c)["name"] == "Asha Nair", (r.status_code, profile(c)["name"]))
    r = client.post("/api/resumes/sample/senior?replace=true", headers=c)
    check("it does after confirmation", r.status_code == 200 and profile(c)["name"] == "Anita Krishnan")

    d = {"Authorization": "Bearer " + client.post("/api/auth/demo-login", json={"role": "candidate"}).json()["access_token"]}
    upload(d, RESUME)
    edit(d, age=44, category="SC", name="Earlier Visitor")
    p = upload(d, RESUME + "- Next visitor\n")["profile"]
    check("the shared demo account keeps nothing from the visitor before", (p["name"], p["age"], p["category"]) == ("Asha Nair", None, "General"), (p["name"], p["age"], p["category"]))

    rec = register(client, "rec@example.com", role="recruiter")
    job = client.post("/api/jobs/private", headers=rec, json={"title": "Python Engineer", "companyName": "Acme", "skills": ["python"]}).json()["job"]
    client.post("/api/applications", headers=a, json={"kind": "private", "jobId": job["id"]})
    seen = [x["profile"] for x in client.get(f"/api/recruiter/jobs/{job['id']}/candidates", headers=rec).json()["candidates"] if x["profile"]["relation"] == "applicant"]
    check("recruiters never see which entries were corrected", len(seen) == 1 and "userEdits" not in seen[0]["details"], seen)


def main():
    try:
        with TestClient(app) as client:
            slow_input_tests(client)
            overwrite_tests(client)
        intermediate_tests()
        pwd_tests()
        auto_fix_tests()
    finally:
        engine.dispose()
        _testdb.cleanup(TEST_DB)
    failed = [n for n, ok in RESULTS if not ok]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} checks passed")
    if failed:
        print("FAILED:\n  " + "\n  ".join(failed))
        sys.exit(1)
    print("ALL_CRITICAL_FIX_TESTS_PASSED")


if __name__ == "__main__":
    main()
