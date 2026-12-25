"""
Qualification short forms (BE, MS, BA, Plus Two...) and the ATS score.

    python tests/test_ats_and_degrees.py
"""
import io
import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
os.environ.update(CAREERATLAS_SKIP_DOTENV="1", ENABLE_SPACY="false", ENABLE_SBERT="false", DATABASE_URL="sqlite://")
sys.stdout.reconfigure(encoding="utf-8")

from docx import Document  # noqa: E402

from app.services.ats_engine import ats_check  # noqa: E402
from app.services.catalog import get_bundle  # noqa: E402
from app.services.nlp_parser import extract_text_from_file, line_degrees, parse_resume  # noqa: E402

RESULTS: list[tuple[str, bool]] = []


def check(name: str, cond: bool, info="") -> None:
    RESULTS.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  -> {str(info)[:300]}"))


FOUND = {
    "BE Computer Science, Anna University, 2021": "btech_cse", "BE (Mechanical), Mumbai University": "btech_mech", "BE - ECE, 2019": "btech_ece",
    "Completed BE in Civil Engineering from GTU": "btech_civil", "2016 - 2020 BE Mechanical, VTU": "btech_mech", "BE, Anna University, 2019": "eng_generic",
    "B.E Computer Science, Anna University": "btech_cse", "B-Tech in Information Technology": "btech_it", "B.Tech in Information Science, VTU": "btech_it",
    "Bachelor's in Engineering (Mechanical)": "btech_mech", "B.Tech + M.Tech Dual Degree Computer Science IIT": "btech_cse,mtech",
    "M.E Structural Engineering": "mtech", "ME (VLSI Design), PSG College of Technology": "mtech",
    "MS in Computer Science, Arizona State University": "msc", "MS Data Science, 2022": "msc", "M.S. Computer Science": "msc",
    "BA, Delhi University 2019": "ba", "BA (Hons) Economics": "ba", "MA (Malayalam)": "ma", "BEd Calicut University": "bed", "BED, Calicut University, 2018": "bed",
    "M.B.A., IIM Kozhikode": "mba", "M.B.B.S, Govt Medical College": "mbbs", "B.C.A, Mahatma Gandhi University": "bca",
    "Plus Two (Science), Kerala State Board, 2018": "12th_sci", "Plus Two - Commerce, 2018": "12th_com", "Plus Two Humanities": "12th_arts",
    "Plus Two, GHSS Kollam, 2016": "12th_any", "+2 Commerce, 2018": "12th_com", "10+2 (PCM) 88%": "12th_sci", "10+2, CBSE, 2018": "12th_any",
    "HSE Science 2018": "12th_sci", "VHSE, Kerala": "12th_any",
}
NOT_A_DEGREE = (
    "I want to be computer literate", "TO BE A MECHANICAL DESIGN LEAD", "WILL BE IN CHARGE, ABC COLLEGE", "About me: engineering leader", "CONTACT ME, CIVIL LINES",
    "MS Excel, MS Word, MS Office", "MS SQL Server, MS Project, MS Teams", "Response time cut to 200 MS in production", "Head nurse in a 100-bed hospital",
    "BED CAPACITY 200, MEDICAL COLLEGE HOSPITAL", "BA at Infosys working on requirements", "BA, Infosys Ltd, 2019", "M. S. Swaminathan Research Foundation",
    "Java, Python +2 years", "+2 years of experience", "10+2 years of combined work", "HSE Officer, Reliance Industries", "HSE Manager - Science City project",
    "Salary plus two bonuses", "Grew the team by plus two engineers", "Boston, MA, 02110", "Phone: +2 0123 456",
)


def degree_tests():
    for line, want in FOUND.items():
        got = line_degrees(line, line.lower())
        check(f"degree found: {line}", set(got) == set(want.split(",")), got)
    for line in NOT_A_DEGREE:
        got = line_degrees(line, line.lower())
        check(f"not a degree: {line}", got == [], got)
    p = parse_resume("Asha Nair\nEDUCATION\nBE Computer Science, Anna University, 2021\nPlus Two (Science), Kerala State Board, 2017\nSKILLS\nMS Excel, Python\n")
    check("whole resume: degrees, level and skills", p["degrees"] == ["btech_cse", "12th_sci"] and p["level"] == 3 and {"excel", "python"} <= set(p["skills"]),
          (p["degrees"], p["level"], p["skills"]))
    check("the education entry is listed too", [e["degreeIds"] for e in p["details"]["education"]] == [["btech_cse"], ["12th_sci"]], p["details"]["education"])


GOOD = """Asha Nair
asha.nair@example.com | +91 98765 43210 | linkedin.com/in/ashanair
SUMMARY
Backend developer with 4 years building payment and logistics platforms for Indian retail companies.
EXPERIENCE
Backend Developer, Infosys Ltd, Jan 2022 - Present
- Built REST APIs in Python and Node.js serving 2 million requests per day
- Reduced checkout latency by 40% by redesigning SQL queries and adding caching
- Led a team of 4 engineers moving 12 services to Docker
Software Engineer, Wipro, Jul 2020 - Dec 2021
- Automated invoice reports in Python, saving 10 hours every week
EDUCATION
B.Tech Computer Science, NIT Calicut, 2020, CGPA 8.4
SKILLS
Python, Node.js, REST API, SQL, MongoDB, Docker, Git
PROJECTS
Bus tracker - Designed an app used by 1,500 students across 3 campuses
"""
NONSENSE = ("Asha Nair asha@x.com 9876543210 linkedin\nprofile education experience skills projects\n12th 92% 10th 95% B.Tech 81%\nMarks 90%\n"
            "score 88%\nbuilt led managed designed created\n" + "word " * 260)


def item(report: dict, title: str) -> dict:
    return next(c for c in report["checks"] if c["t"].startswith(title))


def score_tests():
    good, wrong = ats_check(GOOD, "Backend Developer"), ats_check(GOOD, "Staff Nurse")
    check("a good resume scores 90+ for its own role", good["score"] >= 90, good["score"])
    check("the same resume stays below 60 for an unrelated role", wrong["score"] < 60, wrong["score"])
    check("missing keywords are named", "patient care" in item(wrong, "Keywords")["d"], item(wrong, "Keywords"))
    for role in (None, "Staff Nurse"):
        s = ats_check(NONSENSE, role)["score"]
        check(f"nonsense with the right words fails (role: {role})", s < 40, s)
    bare = ats_check("Asha Nair\nasha@x.com 9876543210\nSUMMARY\nEXPERIENCE\nEDUCATION\nSKILLS\nPROJECTS\n" + "word " * 260)
    check("headings without content earn nothing", item(bare, "Standard section")["ok"] is not True and bare["score"] < 50, bare["score"])
    sample = get_bundle()["SAMPLE_RESUMES"]
    for key, own in (("fresher", "Software Engineer Intern"), ("mid", "Data Scientist"), ("senior", "Chief Operating Officer (COO)")):
        a, b = ats_check(sample[key], own)["score"], ats_check(sample[key], "Staff Nurse")["score"]
        check(f"{key} sample: own role clearly above an unrelated one", a >= 80 and a - b >= 20, (a, b))

    unknown = ats_check(GOOD, "Senior Wizard")
    check("an unknown role is reported, not silently ignored", unknown["km"] is None and "no keyword list" in item(unknown, "Target role")["d"], unknown["checks"][-1])
    for text in ("", " ", "\n\n", "x"):
        r = ats_check(text, "Backend Developer")
        check(f"does not fail on {text!r}", 0 <= r["score"] < 40, r["score"])


def detail_tests():
    marks = ats_check(GOOD.split("EXPERIENCE")[0] + "EDUCATION\nB.Tech Computer Science, 2020, 81%\n12th CBSE 92%\n10th CBSE 95%\nAggregate marks 90% in all semesters\n")
    check("exam marks are not achievements", item(marks, "Quantified")["pts"] == 0, item(marks, "Quantified"))
    check("real results are", item(ats_check(GOOD), "Quantified")["ok"] is True, item(ats_check(GOOD), "Quantified"))
    check("the word 'linkedin' is not a link", item(ats_check(GOOD.replace("linkedin.com/in/ashanair", "LinkedIn")), "Professional")["ok"] == "warn")
    check("LED lighting is not leadership", "led" not in item(ats_check("EXPERIENCE\nInstalled LED lights in many homes and offices\n"), "Action")["d"].lower().split("using: ")[1].split(". ")[0].split(", "))
    two = "Asha Nair EXPERIENCE\nasha@x.com Software Engineer, Infosys Ltd\nSKILLS Jan 2020 - Dec 2022\npython EDUCATION\nsql B.Tech Computer Science\ndocker NIT Calicut 2019\n"
    c = item(ats_check(two), "ATS-safe")
    check("a scrambled two-column page is reported", c["ok"] is False and "two columns" in c["d"], c)
    check("such jobs are not counted as readable", item(ats_check(two), "Readable")["ok"] is not True, item(ats_check(two), "Readable"))
    check("normal headings are not mistaken for columns", item(ats_check(GOOD), "ATS-safe")["ok"] is True, item(ats_check(GOOD), "ATS-safe"))
    fresher = ats_check("Asha Nair\nasha@x.com 9876543210\nEDUCATION\nB.Tech Computer Science, NIT Calicut, 2025\nSKILLS\nPython, SQL\nPROJECTS\nBus tracker - Built an app used by 1,500 students\n")
    check("a fresher with projects is not marked down for having no job", item(fresher, "Readable")["ok"] is True and "Experience" not in item(fresher, "Standard section")["d"],
          [c["d"] for c in fresher["checks"]][:4])


def word_file_tests():
    d = Document()
    d.sections[0].header.paragraphs[0].text = "Asha Nair\nasha@example.com | 9876543210"
    d.add_paragraph("EXPERIENCE")
    t = d.add_table(rows=1, cols=2)
    t.cell(0, 0).text, t.cell(0, 1).text = "Software Engineer, Infosys Ltd", "Jan 2020 - Dec 2022"
    d.add_paragraph("EDUCATION")
    d.add_paragraph("BE Computer Science, Anna University, 2019")
    side = d.add_table(rows=1, cols=2)
    side.cell(0, 0).text, side.cell(0, 1).text = "SKILLS\nPython\nSQL", "LANGUAGES\nEnglish\nHindi"
    buf = io.BytesIO()
    d.save(buf)
    text = extract_text_from_file("cv.docx", buf.getvalue())
    p = parse_resume(text)
    check("Word: name and contact details in the page header are read", (p["name"], p["email"], p["phone"]) == ("Asha Nair", "asha@example.com", "9876543210"), text)
    check("Word: a job in a table stays under its heading", [(e["title"], e["company"]) for e in p["details"]["experience"]] == [("Software Engineer", "Infosys Ltd")], text)
    check("Word: side-by-side cells are read one after the other", "SKILLS\nPython\nSQL\nLANGUAGES\nEnglish\nHindi" in text, text)
    plain = Document()
    plain.add_paragraph("Asha Nair")
    buf = io.BytesIO()
    plain.save(buf)
    check("Word: a file without a header still opens", extract_text_from_file("cv.docx", buf.getvalue()) == "Asha Nair")


def main():
    degree_tests()
    score_tests()
    detail_tests()
    word_file_tests()
    failed = [n for n, ok in RESULTS if not ok]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} checks passed")
    if failed:
        print("FAILED:\n  " + "\n  ".join(failed))
        sys.exit(1)
    print("ALL_ATS_AND_DEGREE_TESTS_PASSED")


if __name__ == "__main__":
    main()
