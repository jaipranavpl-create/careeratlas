"""
Education-to-career knowledge base suite: dataset validation, importer, API, eligibility engine and
admin permissions. Offline; uses a throwaway database (see _testdb).

    python tests/test_kb.py
"""
import copy
import json
import os
import sys
import tempfile
from datetime import date
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _testdb  # noqa: E402

TEST_DB = _testdb.configure("test_kb")
os.environ["STORAGE_BACKEND"] = "local"
os.environ["LOCAL_UPLOAD_DIR"] = tempfile.mkdtemp(prefix="ca-kb-")
os.environ["ENABLE_SBERT"] = "false"
os.environ["EMAIL_BACKEND"] = "console"
os.environ["AI_PROVIDER"] = "mock"
os.environ["KB_AUTO_IMPORT"] = "true"
for k in ("GEMINI_API_KEY", "OPENAI_API_KEY", "LLM_API_KEY", "APP_ENV"):
    os.environ.pop(k, None)

from fastapi.testclient import TestClient  # noqa: E402

from app.database import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (KBAuditLog, KBDatasetVersion, KBOccupationQualification, KBRecordSource,  # noqa: E402
                        KBRecruitment, KBRecruitmentQualification)
from app.services import kb_data  # noqa: E402
from app.services.kb_import import import_dataset  # noqa: E402

RESULTS: list[tuple[str, bool]] = []


def check(name, cond, info=""):
    RESULTS.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  -> {str(info)[:300]}"))


def H(tok):
    return {"Authorization": f"Bearer {tok}"}


# ----------------------------------------------------------------------------- dataset
def dataset_tests():
    ds = kb_data.build_dataset()
    c = kb_data.counts(ds)
    check("dataset builds with no rejected records", not ds["rejected"], ds["rejected"][:3])
    check("dataset has qualifications, occupations, recruitments, skills, sources",
          all(c[k] > 0 for k in ("qualifications", "occupations", "recruitments", "skills", "sources")), c)
    ids = [q.id for q in ds["qualifications"]]
    check("qualification ids are unique", len(ids) == len(set(ids)))
    check("44 DGT ITI trades are present and officially sourced",
          sum(1 for q in ds["qualifications"] if q.id.startswith("iti_") and q.verification_status == "official") == 44)
    check("every 'official' record cites an official source",
          all(any(s in {x.id for x in ds["sources"] if x.source_type == "official"} for s in r.source_ids)
              for r in ds["qualifications"] + ds["recruitments"] if r.verification_status == "official"))
    check("legacy records are never marked verified",
          all(r.verification_status == "unverified" for r in ds["recruitments"] if r.id.startswith("legacy-")) and
          all(o.verification_status == "unverified" for o in ds["occupations"]))
    check("no occupation carries an invented salary", all(o.salary_text == "Not verified" for o in ds["occupations"]))
    check("skill alias conflict detected (gcp)", any(x["alias"] == "gcp" for x in ds["skill_alias_conflicts"]))

    # validation rejects bad records
    rej = []
    kb_data._validate(kb_data.QualificationIn, [{"id": "Bad Id!", "name": "x", "level": "ug", "category": "c", "verification_status": "official"}], "q", rej)
    check("schema rejects malformed id", rej and rej[0]["id"] == "Bad Id!", rej)
    rej = []
    kb_data._validate(kb_data.QualificationIn, [{"id": "dup", "name": "Alpha", "level": "ug", "category": "c", "verification_status": "unverified"}] * 2, "q", rej)
    check("duplicate ids are rejected", any(r["reason"] == "duplicate id" for r in rej), rej)
    rej = []
    kb_data._validate(kb_data.RecruitmentIn, [{"id": "r-x", "title": "Test post", "organisation": "X", "level": "state",
                                                "verification_status": "verified"}], "r", rej)
    check("unknown verification status is rejected", rej, rej)
    rej = []
    kb_data._validate(kb_data.RecruitmentIn, [{"id": "r-y", "title": "Test post", "organisation": "X", "level": "state",
                                                "verification_status": "secondary", "last_date": "02.09.2026"}], "r", rej)
    check("non-ISO dates are rejected", rej, rej)
    rej = []
    kb_data._validate(kb_data.SourceIn, [{"id": "s-x", "organisation": "X", "title": "Title", "url": "http://insecure.example",
                                           "source_type": "official", "accessed_date": "2026-12-20"}], "s", rej)
    check("non-https source URL is rejected", rej, rej)

    # official without an official source is refused by build_dataset's source check
    orig = kb_data._load

    def fake_load(name):
        data = orig(name)
        if name == "qualifications.json":
            data = copy.deepcopy(data) + [{"id": "fake_degree", "name": "Fake", "level": "ug", "rank": 15, "category": "X",
                                           "verification_status": "official", "source_ids": ["careeratlas-legacy"]}]
        return data
    kb_data._load = fake_load
    try:
        ds2 = kb_data.build_dataset()
    finally:
        kb_data._load = orig
    check("'official' with only an internal source is rejected",
          any(r["id"] == "fake_degree" and "official" in r["reason"] for r in ds2["rejected"]), ds2["rejected"])
    return ds


# ----------------------------------------------------------------------------- importer
def importer_tests():
    db = SessionLocal()
    try:
        v1 = db.query(KBDatasetVersion).count()
        check("startup imported the dataset once", v1 == 1, v1)
        rep = import_dataset(db)
        check("re-import with unchanged checksum is skipped", rep["skipped"])
        links = db.query(KBOccupationQualification).count()
        ev = db.query(KBRecordSource).count()
        rep = import_dataset(db, force=True)
        changed = {k: v for k, v in rep["changes"].items() if any(v.values())}
        check("forced re-import changes nothing and duplicates nothing",
              not changed and db.query(KBOccupationQualification).count() == links and db.query(KBRecordSource).count() == ev, changed)
    finally:
        db.close()


# ----------------------------------------------------------------------------- API
def api_tests(client):
    s = client.get("/api/kb/stats").json()
    check("stats returns counts and status breakdown", s["counts"]["qualifications"] > 100 and "official" in s["byStatus"]["recruitments"], s["counts"])
    r = client.get("/api/kb/qualifications?level=iti&limit=10").json()
    check("qualification filter by level + pagination", r["total"] == 45 and len(r["items"]) == 10 and all(x["level"] == "iti" for x in r["items"]), r["total"])
    p2 = client.get("/api/kb/qualifications?level=iti&limit=10&page=2").json()
    check("page 2 differs from page 1", {x["id"] for x in p2["items"]}.isdisjoint({x["id"] for x in r["items"]}))
    r = client.get("/api/kb/qualifications?q=SSLC").json()
    check("search matches aliases (SSLC -> Class 10)", any(x["id"] == "10th" for x in r["items"]), [x["id"] for x in r["items"]])
    check("unknown qualification -> 404", client.get("/api/kb/qualifications/nope").status_code == 404)

    d = client.get("/api/kb/qualifications/bsc_cs").json()
    check("degree detail lists occupations", len(d["occupations"]) > 0 and all(o["relation"] for o in d["occupations"]))
    check("degree detail lists next study steps", any(x["id"] == "mca" for x in d["nextSteps"]), d["nextSteps"])
    gov_ids = {g["recruitmentId"] for b in d["government"].values() for g in b}
    check("graduate is not offered the 'must not hold graduation' post", "kpsc-91-2026" not in gov_ids)
    check("government list for a degree never claims eligibility from an unverified rule",
          all(g["verificationStatus"] not in ("unverified",) for g in d["government"]["eligible"]))
    d10 = client.get("/api/kb/qualifications/10th").json()
    check("Class 10 shows ITI and Plus Two as next steps", {"iti", "12th_sci"} <= {x["id"] for x in d10["nextSteps"]})
    di = client.get("/api/kb/qualifications/iti_electrician").json()
    check("ITI trade inherits the ITI progression and evidence", di["parent"]["id"] == "iti" and di["evidence"] and di["evidence"][0]["sourceType"] == "official")
    dn = client.get("/api/kb/qualifications/bsc_nursing").json()
    check("international pointers shown for nursing", len(dn["international"]) >= 2)

    o = client.get("/api/kb/occupations?qualification_id=bsc_cs").json()
    check("occupations filtered by qualification", o["total"] > 0)
    occ_id = o["items"][0]["id"]
    alias = client.get("/api/kb/skills?q=javascript").json()["items"]
    js_alias = next((a for x in alias for a in x["aliases"]), None)
    if js_alias:
        rs = client.get(f"/api/kb/skills/resolve?name={js_alias}").json()
        check("skill alias resolves to canonical skill", rs["skillId"] == "javascript", rs)
    fit = client.get(f"/api/kb/occupations/{occ_id}?qualification_ids=bsc_cs&skills=python,sql").json()
    check("occupation fit explains qualification and missing skills",
          "fit" in fit and fit["fit"]["qualificationMatch"] == ["bsc_cs"] and isinstance(fit["fit"]["skillsMissing"], list), fit.get("fit"))
    check("occupation salary is 'Not verified'", fit["occupation"]["salary"] == "Not verified")

    r = client.get("/api/kb/recruitments?state=Kerala&verification_status=official&limit=100").json()
    check("Kerala official notifications listed", r["total"] == 18, r["total"])
    today = date.today().isoformat()
    check("closed notifications are flagged closed, never open",
          all(x["applicationWindow"] == ("closed" if x["lastDate"] < today else "open") for x in r["items"] if x["lastDate"]))
    rd = client.get("/api/kb/recruitments/kpsc-631-2025").json()
    check("recruitment detail has quoted evidence with official URL",
          any(e["field"] == "qualification" and "SSLC" in e["excerpt"] and e["url"].startswith("https://keralapsc.gov.in") for e in rd["evidence"]))
    intl = client.get("/api/kb/international").json()
    check("international lists countries with a no-automatic-recognition disclaimer",
          len(intl["countries"]) >= 10 and "automatically recognised" in intl["disclaimer"] and intl["disclaimer"].startswith("No Indian"))
    src = client.get("/api/kb/sources").json()["items"]
    check("source register lists official sources with access dates", any(x["sourceType"] == "official" and x["accessed"] for x in src))
    check("existing career directory still works", client.get("/api/directory").status_code == 200)


def elig(client, quals, rid=None, **kw):
    body = {"qualification_ids": quals, **kw}
    r = client.post("/api/kb/eligibility", json=body)
    assert r.status_code == 200, r.text
    res = r.json()["results"]
    return next((x for x in res if x["recruitmentId"] == rid), None) if rid else r.json()


def eligibility_tests(client):
    x = elig(client, ["10th"], "kpsc-631-2025", age=25)
    check("SSLC without typing certificates -> eligible with additional certification",
          x["result"] == "eligible_with_certification" and len(x["missing"]) == 2, x)
    x = elig(client, ["10th"], "kpsc-631-2025", age=25, held=["kgte_typewriting_mal_lower", "kgte_typewriting_eng_lower"])
    check("SSLC with declared certificates -> eligible", x["result"] == "eligible", x)
    x = elig(client, ["10th"], "kpsc-631-2025", age=40)
    check("over the upper age limit -> not eligible, with relaxation note", x["result"] == "not_eligible" and any("relaxation" in u for u in x["unmet"]), x)
    x = elig(client, ["btech_civil"], "kpsc-91-2026", age=25)
    check("graduate for a 'must not hold graduation' post -> not eligible", x["result"] == "not_eligible", x)
    x = elig(client, ["10th"], "kpsc-831-2025", age=25)
    check("Class 10 for a degree-level post -> not eligible", x["result"] == "not_eligible", x)
    x = elig(client, ["ba"], "kpsc-831-2025", age=30)
    check("graduate for degree post -> eligible, with community restriction shown",
          x["result"] == "eligible" and any("Open only to" in c for c in x["conditions"]), x)
    check("closed notification labelled reference-only", x["applicationWindow"] == "closed" and "not a current vacancy" in x["applicationWindowLabel"])
    x = elig(client, ["iti_electrician"], "kpsc-121-2026", age=25)
    check("ITI (10th-entry trade) for SSLC post with language rule -> eligible only with language", x["result"] == "eligible_with_subject", x)
    x = elig(client, ["iti_welder"], "kpsc-121-2026", age=25)
    check("ITI (8th-entry trade) for SSLC post -> insufficient information", x["result"] == "insufficient_information", x)
    x = elig(client, ["diploma_eng"], "kpsc-182-2026", age=25)
    check("diploma vs Plus Two requirement -> insufficient information (equivalence not assumed)", x["result"] == "insufficient_information", x)
    x = elig(client, ["btech_civil"], "kpsc-02-2026", age=30)
    check("higher degree for a named-diploma post -> insufficient, not assumed eligible", x["result"] == "insufficient_information", x)
    x = elig(client, ["mba"], "kpsc-02-2026", age=30)
    check("unrelated lower-ranked-list mismatch handled (MBA vs Diploma Civil) -> not eligible or insufficient",
          x["result"] in ("not_eligible", "insufficient_information"), x)
    x = elig(client, ["ba"], "upsc-cse-2026", age=25)
    check("secondary/conflicting rules carry a confirm-officially note", any("secondary sources" in n for n in x["notes"]), x)
    x = elig(client, ["ca"], "kpsc-831-2025", age=30)
    check("professional qualification (CA) vs 'degree' -> insufficient, not assumed graduate", x["result"] == "insufficient_information", x)
    x = elig(client, ["ba"], "ibps-po-xvi-2026", age=25)
    check("missing education rule -> insufficient information", x["result"] == "insufficient_information", x)

    all_res = elig(client, ["btech_cse"], age=26)
    check("unverified legacy records excluded by default", all(not r["recruitmentId"].startswith("legacy-") for r in all_res["results"]))
    all_res = elig(client, ["btech_cse"], age=26, include_unverified=True)
    legacy = [r for r in all_res["results"] if r["recruitmentId"].startswith("legacy-")]
    check("unverified legacy rules never yield a verdict (provisional only)",
          legacy and all(r["result"] in ("insufficient_information", "not_eligible") for r in legacy)
          and any(r["provisionalResult"] for r in legacy))
    check("summary counts match results", sum(all_res["summary"].values()) == len(all_res["results"]))
    check("eligibility input validated (empty qualification list -> 422)",
          client.post("/api/kb/eligibility", json={"qualification_ids": []}).status_code == 422)
    check("eligibility input validated (age 200 -> 422)",
          client.post("/api/kb/eligibility", json={"qualification_ids": ["ba"], "age": 200}).status_code == 422)


def admin_tests(client):
    body = {"status": "outdated", "note": "Superseded by a newer notification"}
    check("anonymous cannot edit KB status", client.patch("/api/admin/kb/records/recruitment/kpsc-631-2025", json=body).status_code == 401)
    cand = client.post("/api/auth/demo-login", json={"role": "candidate"}).json()["access_token"]
    check("candidate cannot edit KB status (403)", client.patch("/api/admin/kb/records/recruitment/kpsc-631-2025", json=body, headers=H(cand)).status_code == 403)
    check("candidate cannot view KB admin overview", client.get("/api/admin/kb/overview", headers=H(cand)).status_code == 403)
    adm = client.post("/api/auth/demo-login", json={"role": "admin"}).json()["access_token"]
    r = client.patch("/api/admin/kb/records/recruitment/kpsc-631-2025", json=body, headers=H(adm))
    check("admin marks a record outdated", r.status_code == 200 and r.json()["status"] == "outdated", r.text)
    x = elig(client, ["10th"], "kpsc-631-2025", age=25, include_unverified=True)
    check("outdated record no longer yields a verdict", x["result"] == "insufficient_information" and x["provisionalResult"], x)
    r = client.patch("/api/admin/kb/records/recruitment/legacy-g1", json={"status": "official", "note": "trying to verify"}, headers=H(adm))
    check("cannot mark a record official without an official source (422)", r.status_code == 422, r.text)
    r = client.patch("/api/admin/kb/records/recruitment/nope", json=body, headers=H(adm))
    check("unknown record -> 404", r.status_code == 404)
    r = client.patch("/api/admin/kb/records/recruitment/kpsc-631-2025", json={"status": "outdated", "note": ""}, headers=H(adm))
    check("a note is required for status changes (422)", r.status_code == 422)
    rr = client.post("/api/admin/kb/reimport", headers=H(adm))
    check("admin reimport succeeds", rr.status_code == 200 and not rr.json()["rejected"], rr.text[:200])
    d = client.get("/api/kb/recruitments/kpsc-631-2025").json()
    check("admin decision survives a forced re-import", d["recruitment"]["verificationStatus"] == "outdated", d["recruitment"]["verificationStatus"])
    ov = client.get("/api/admin/kb/overview", headers=H(adm)).json()
    check("audit trail records the change and the reimport",
          any(a["action"] == "set_status" and a["entityId"] == "kpsc-631-2025" for a in ov["audit"]) and any(a["action"] == "reimport" for a in ov["audit"]))
    recs = client.get("/api/admin/kb/records?entity=recruitment&verification_status=unverified&limit=5", headers=H(adm)).json()
    check("admin can list unverified records", recs["total"] == 48 and len(recs["items"]) == 5, recs.get("total"))
    r = client.patch("/api/admin/kb/records/recruitment/kpsc-631-2025", json={"status": None, "note": "Restore imported status"}, headers=H(adm))
    check("admin can clear an override", r.status_code == 200 and r.json()["status"] == "official", r.text)
    db = SessionLocal()
    try:
        check("audit rows written", db.query(KBAuditLog).count() >= 3)
        check("recruitment link rows not duplicated by reimport",
              db.query(KBRecruitmentQualification).count() == len({(a.recruitment_id, a.qualification_id) for a in db.query(KBRecruitmentQualification).all()}))
        check("no recruitment was deleted", db.query(KBRecruitment).count() == 70)
    finally:
        db.close()


def main():
    try:
        dataset_tests()
        with TestClient(app) as client:
            importer_tests()
            api_tests(client)
            eligibility_tests(client)
            admin_tests(client)
    finally:
        engine.dispose()
        _testdb.cleanup(TEST_DB)
    failed = [n for n, ok in RESULTS if not ok]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} checks passed")
    if failed:
        print("FAILED:\n  " + "\n  ".join(failed))
        sys.exit(1)
    print("ALL_KB_TESTS_PASSED")


if __name__ == "__main__":
    main()
