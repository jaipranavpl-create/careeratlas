import io
import os
import sys
from pathlib import Path

from docx import Document
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

# Use an isolated test SQLite database
import _testdb  # noqa: E402

TEST_DB = _testdb.configure("test_talentlens")  # SQLite by default; TEST_DATABASE_URL for local PostgreSQL
import tempfile  # noqa: E402

os.environ.setdefault("LOCAL_UPLOAD_DIR", tempfile.mkdtemp(prefix="careeratlas-test-uploads-"))

from app.database import engine  # noqa: E402
from app.main import app  # noqa: E402


def run_all_tests():
    with TestClient(app) as client:
        # 1. Health & Static frontend
        r = client.get("/api/health")
        assert r.status_code == 200, r.text
        health = r.json()
        assert health["status"] == "ok"
        assert client.get("/").status_code == 200
        assert client.get("/app.js").status_code == 200
        assert client.get("/views.js").status_code == 200
        assert client.get("/styles.css").status_code == 200

        # 2. Auth: register, login, demo-login, RBAC
        reg = client.post(
            "/api/auth/register",
            json={
                "name": "Test Candidate",
                "email": "testcand@example.com",
                "password": "Lantern-Orbit-57",
                "role": "candidate",
            },
        )
        assert reg.status_code == 201, reg.text
        cand_token = reg.json()["access_token"]
        cand_hdr = {"Authorization": f"Bearer {cand_token}"}

        # Duplicate email fails with 409
        dup = client.post(
            "/api/auth/register",
            json={
                "name": "Test Candidate",
                "email": "testcand@example.com",
                "password": "Lantern-Orbit-57",
                "role": "candidate",
            },
        )
        assert dup.status_code == 409

        login = client.post("/api/auth/login", json={"email": "testcand@example.com", "password": "Lantern-Orbit-57"})
        assert login.status_code == 200
        me = client.get("/api/auth/me", headers=cand_hdr)
        assert me.status_code == 200 and me.json()["role"] == "candidate"

        # Candidate cannot access recruiter or admin endpoints
        assert client.get("/api/recruiter/jobs", headers=cand_hdr).status_code == 403
        assert client.get("/api/admin/stats", headers=cand_hdr).status_code == 403

        # 3. Resume upload (.docx) & sample loading & matching
        doc = Document()
        doc.add_paragraph("Priya Sharma")
        doc.add_paragraph("Email: priya@example.com | Phone: +91 98765 43210 | LinkedIn: linkedin.com/in/priya")
        doc.add_paragraph("DOB: 14/03/2003 | Category: OBC")
        doc.add_paragraph("EDUCATION\nB.Tech in Computer Science and Engineering, 2021 - 2025")
        doc.add_paragraph("SKILLS\nPython, Java, JavaScript, React, SQL, Git, Machine Learning")
        doc.add_paragraph("INTERNSHIP\nI was responsible for fixing bugs and making the UI better.")
        buf = io.BytesIO()
        doc.save(buf)
        buf.seek(0)

        up = client.post(
            "/api/resumes/upload",
            headers=cand_hdr,
            files={"file": ("priya_resume.docx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert up.status_code == 200, up.text
        prof = up.json()["profile"]
        assert "python" in prof["skills"]
        assert "btech_cse" in prof["degrees"]
        assert prof["category"] == "OBC"

        # Matches for fresher: must NOT contain CEO or Managing Director in fit
        m = client.get("/api/matches", headers=cand_hdr)
        assert m.status_code == 200, m.text
        m_data = m.json()
        fit_titles = [item["job"]["title"] for item in m_data["fit"]]
        assert len(fit_titles) > 0
        assert not any("CEO" in t or "Managing Director" in t for t in fit_titles), f"Fresher matched senior role: {fit_titles}"
        assert len(m_data["govOk"]) > 0

        # Profile update
        upd = client.put("/api/profile", headers=cand_hdr, json={"skills": prof["skills"] + ["docker"]})
        assert upd.status_code == 200
        assert "docker" in upd.json()["profile"]["skills"]

        # 4. Senior sample check
        # a sample replaces a real resume only after confirmation
        assert client.post("/api/resumes/sample/senior", headers=cand_hdr).status_code == 409
        sen = client.post("/api/resumes/sample/senior?replace=true", headers=cand_hdr)
        assert sen.status_code == 200
        m_sen = client.get("/api/matches", headers=cand_hdr).json()
        sen_titles = [item["job"]["title"] for item in m_sen["fit"]]
        assert any("CEO" in t or "COO" in t or "Managing Director" in t for t in sen_titles), f"Senior missed C-suite: {sen_titles}"

        # Reset back to fresher sample for remaining tests
        client.post("/api/resumes/sample/fresher", headers=cand_hdr)

        # 5. Catalog, Companies, Degrees, Jobs
        assert client.get("/api/companies").status_code == 200
        assert client.get("/api/degrees/btech_cse/jobs").status_code == 200
        priv = client.get("/api/jobs/private?q=python", headers=cand_hdr)
        assert priv.status_code == 200 and priv.json()["matched"] is True

        # 6. ATS check & apply fixes
        ats = client.post("/api/ats/check", headers=cand_hdr, json={"role": "Full Stack Developer"})
        assert ats.status_code == 200
        assert len(ats.json()["improved"]["changes"]) > 0
        fix = client.post("/api/ats/apply-fixes", headers=cand_hdr, json={"role": "Full Stack Developer"})
        assert fix.status_code == 200
        assert len(fix.json()["changes"]) > 0

        # 7. Roadmap & AI Assistant
        rm = client.get("/api/roadmap/private", headers=cand_hdr, params={"role": "Full Stack Developer"})
        assert rm.status_code == 200 and len(rm.json()["phases"]) >= 2
        g_id = m_data["govOk"][0]["g"]["id"]
        rm_gov = client.get("/api/roadmap/govt", headers=cand_hdr, params={"govt_id": g_id})
        assert rm_gov.status_code == 200 and len(rm_gov.json()["phases"]) == 4

        hist = client.get("/api/assistant/history", headers=cand_hdr)
        assert hist.status_code == 200 and len(hist.json()["messages"]) == 1
        chat = client.post("/api/assistant/chat", headers=cand_hdr, json={"message": "Which government exams am I eligible for?"})
        assert chat.status_code == 200 and "eligible" in chat.json()["reply"].lower()

        # 8. Applications
        top_job_id = client.get("/api/matches", headers=cand_hdr).json()["fit"][0]["job"]["id"]
        app_create = client.post("/api/applications", headers=cand_hdr, json={"kind": "private", "jobId": top_job_id})
        assert app_create.status_code == 201, app_create.text
        app_id = app_create.json()["application"]["id"]
        adv = client.patch(f"/api/applications/{app_id}/advance", headers=cand_hdr)
        assert adv.status_code == 200 and adv.json()["application"]["status"] == "Under Review"

        # 9. Recruiter flow & status sync
        rec_login = client.post("/api/auth/demo-login", json={"role": "recruiter"})
        assert rec_login.status_code == 200
        rec_hdr = {"Authorization": f"Bearer {rec_login.json()['access_token']}"}

        new_job = client.post(
            "/api/jobs/private",
            headers=rec_hdr,
            json={
                "title": "FastAPI Backend Engineer",
                "companyName": "TalentLens Labs",
                "dept": "Software",
                "location": "Bengaluru",
                "level": 1,
                "minExp": 0,
                "salary": [6, 12],
                "skills": ["python", "fastapi", "sql", "docker"],
                "degrees": ["btech_cse", "btech_it"],
                "desc": "Build NLP APIs with FastAPI.",
            },
        )
        assert new_job.status_code == 201, new_job.text
        custom_job_id = new_job.json()["job"]["id"]

        cands = client.get(f"/api/recruiter/jobs/{custom_job_id}/candidates", headers=rec_hdr)
        assert cands.status_code == 200 and len(cands.json()["candidates"]) >= 10
        auto_sl = client.post(f"/api/recruiter/jobs/{custom_job_id}/auto-shortlist", headers=rec_hdr)
        assert auto_sl.status_code == 200

        # Update candidate's status as recruiter and verify candidate's application tracker updates.
        # Privacy model: a recruiter only sees (and can move) candidates who applied to their job
        # or opted in to discovery, so the candidate applies first.
        cand_prof_id = client.get("/api/profile", headers=cand_hdr).json()["profile"]["id"]
        hidden = client.patch(f"/api/recruiter/jobs/{custom_job_id}/candidates/{cand_prof_id}/status",
                              headers=rec_hdr, json={"status": "Interview"})
        assert hidden.status_code == 404, hidden.text  # not an applicant, not discoverable
        assert client.post("/api/applications", headers=cand_hdr, json={"kind": "private", "jobId": custom_job_id}).status_code == 201
        st_upd = client.patch(
            f"/api/recruiter/jobs/{custom_job_id}/candidates/{cand_prof_id}/status",
            headers=rec_hdr,
            json={"status": "Interview"},
        )
        assert st_upd.status_code == 200
        cand_apps = client.get("/api/applications", headers=cand_hdr).json()["applications"]
        assert any(a["jobId"] == custom_job_id and a["status"] == "Interview" for a in cand_apps)

        assert client.delete(f"/api/jobs/private/{custom_job_id}", headers=rec_hdr).status_code == 200

        # 10. Admin flow
        adm_login = client.post("/api/auth/demo-login", json={"role": "admin"})
        assert adm_login.status_code == 200
        adm_hdr = {"Authorization": f"Bearer {adm_login.json()['access_token']}"}

        assert client.get("/api/admin/stats", headers=adm_hdr).status_code == 200
        gov_create = client.post(
            "/api/admin/govt",
            headers=adm_hdr,
            json={
                "name": "SSC Stenographer Grade C",
                "org": "SSC",
                "posts": ["Stenographer Grade C"],
                "sector": "Central Govt",
                "qual": {"min": 2, "text": "12th pass"},
                "age": [18, 30],
                "noRelax": False,
                "skills": ["english", "reasoning"],
                "pay": "Level 6",
                "vac": 250,
            },
        )
        assert gov_create.status_code == 201, gov_create.text
        gid = gov_create.json()["govtJob"]["id"]
        assert client.put(f"/api/admin/govt/{gid}", headers=adm_hdr, json={"age": [18, 32]}).status_code == 200
        assert client.delete(f"/api/admin/govt/{gid}", headers=adm_hdr).status_code == 200

        # Clean up application
        assert client.delete(f"/api/applications/{app_id}", headers=cand_hdr).status_code == 200

        # 11. CareerAtlas New Features: Career Directory, Settings, Password Reset, Recruiter Edit/Compare, Admin Extensions
        # Career Directory checks (SSLC, B.Com, B.Tech CSE, B.Sc Nursing)
        dir_sslc = client.get("/api/directory?category=sslc")
        assert dir_sslc.status_code == 200 and dir_sslc.json()["total"] > 0
        dir_bcom = client.get("/api/directory?degree_id=bcom")
        assert dir_bcom.status_code == 200 and any("Accountant" in it["designation"] for it in dir_bcom.json()["items"])
        dir_cse = client.get("/api/directory?degree_id=btech_cse", headers=cand_hdr)
        assert dir_cse.status_code == 200
        statuses = {it["eligibilityStatus"] for it in dir_cse.json()["items"]}
        assert statuses.issubset({"DIRECT", "CONDITIONAL", "VERIFY", "NOT ELIGIBLE"})

        # Settings & Theme persistence
        s_get = client.get("/api/settings", headers=cand_hdr)
        assert s_get.status_code == 200 and s_get.json()["settings"]["theme"] == "light"
        s_put = client.put("/api/settings", headers=cand_hdr, json={"theme": "dark", "job_alerts": False})
        assert s_put.status_code == 200 and s_put.json()["settings"]["theme"] == "dark"

        # Account update & Password change & Forgot/Reset password
        acc = client.put("/api/auth/account", headers=cand_hdr, json={"name": "Updated Candidate"})
        assert acc.status_code == 200 and acc.json()["user"]["name"] == "Updated Candidate"
        chp = client.post("/api/auth/change-password", headers=cand_hdr, json={"current_password": "Lantern-Orbit-57", "new_password": "NewLantern-Orbit-57"})
        assert chp.status_code == 200
        fp = client.post("/api/auth/forgot-password", json={"email": "testcand@example.com"})
        assert fp.status_code == 200 and "verificationCode" in fp.json()
        rp = client.post("/api/auth/reset-password", json={"email": "testcand@example.com", "reset_code": fp.json()["verificationCode"], "new_password": "ResetPass456"})
        assert rp.status_code == 200
        assert client.post("/api/auth/login", json={"email": "testcand@example.com", "password": "ResetPass456"}).status_code == 200

        # Recruiter edit job & compare candidates
        ed_job = client.post("/api/jobs/private", headers=rec_hdr, json={"title": "Temp Role", "companyName": "AtlasCorp", "skills": ["python", "sql"], "degrees": ["btech_cse"]})
        assert ed_job.status_code == 201
        ed_id = ed_job.json()["job"]["id"]
        assert client.put(f"/api/jobs/private/{ed_id}", headers=rec_hdr, json={"title": "Updated Temp Role"}).status_code == 200
        cand_list = client.get(f"/api/recruiter/jobs/{ed_id}/candidates", headers=rec_hdr).json()["candidates"]
        cmp_res = client.post(f"/api/recruiter/jobs/{ed_id}/compare", headers=rec_hdr, json={"profileIds": [cand_list[0]["profile"]["id"], cand_list[1]["profile"]["id"]]})
        assert cmp_res.status_code == 200 and len(cmp_res.json()["candidates"]) == 2
        assert client.delete(f"/api/jobs/private/{ed_id}", headers=rec_hdr).status_code == 200

        # Admin users, degrees, skills, rules, sources
        assert client.get("/api/admin/users", headers=adm_hdr).status_code == 200
        assert client.get("/api/admin/jobs/private", headers=adm_hdr).status_code == 200
        assert client.post("/api/admin/degrees", headers=adm_hdr, json={"id": "bsc_test", "name": "B.Sc Test", "level": 3, "categoryBucket": "ug"}).status_code == 201
        assert client.delete("/api/admin/degrees/bsc_test", headers=adm_hdr).status_code == 200
        assert client.post("/api/admin/skills", headers=adm_hdr, json={"id": "testskill", "synonyms": ["testskill"], "category": "Technical"}).status_code == 201
        assert client.delete("/api/admin/skills/testskill", headers=adm_hdr).status_code == 200
        assert client.get("/api/admin/rules", headers=adm_hdr).status_code == 200
        src_c = client.post("/api/admin/sources", headers=adm_hdr, json={"name": "Test Portal", "sector": "Government", "url": "https://example.gov"})
        assert src_c.status_code == 201
        assert client.delete(f"/api/admin/sources/{src_c.json()['source']['id']}", headers=adm_hdr).status_code == 200

    engine.dispose()
    _testdb.cleanup(TEST_DB)
    print("ALL_BACKEND_TESTS_PASSED")


if __name__ == "__main__":
    run_all_tests()
