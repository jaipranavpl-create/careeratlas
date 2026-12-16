from typing import Optional
import requests

from ..config import LLM_API_KEY, LLM_MODEL, LLM_PROVIDER
from .ats_engine import ats_check
from .catalog import get_bundle, get_degrees_map
from .matcher import eval_govt, eval_private, match_all_jobs
from .nlp_parser import cand_level


def build_private_roadmap(profile: dict, role_title: Optional[str] = None) -> dict:
    bundle = get_bundle()
    roles = bundle["ROLES"]
    companies = bundle["COMPANIES"]
    resources = bundle["RESOURCES"]

    role = next((r for r in roles if r["t"] == role_title), None) if role_title else None
    if role is None:
        role = roles[0]

    job_proxy = {
        "id": "roadmap_target",
        "title": role["t"],
        "level": role["lv"],
        "minExp": role["x"],
        "degrees": role["d"],
        "skills": role["s"],
        "salary": role["sal"],
        "dept": role["dept"],
    }
    ev = eval_private(profile, job_proxy)
    detail = ev["sm"]["detail"]
    gaps = [d for d in detail if d["st"] == "miss"] + [d for d in detail if d["st"] == "partial"]

    def res_for(skill: str) -> list[str]:
        return resources.get(skill, resources["default"])

    def enrich(items: list[dict]) -> list[dict]:
        return [{**d, "resources": res_for(d["s"])} for d in items]

    g1, g2, g3 = gaps[:2], gaps[2:4], gaps[4:]
    phases = []
    if not gaps:
        phases.append({
            "title": "You already have every core skill 🎉",
            "window": "now",
            "skills": [],
            "notes": ["Focus on proof: 2 strong portfolio projects, quantified resume bullets, and interview practice."],
        })
    if g1:
        phases.append({"title": "Phase 1 — Foundations", "window": "Weeks 1–4", "skills": enrich(g1), "notes": []})
    if g2:
        phases.append({
            "title": "Phase 2 — Core skills + project",
            "window": "Weeks 5–8",
            "skills": enrich(g2),
            "notes": [f"Project: build one end-to-end project using {', '.join(d['s'] for d in g1 + g2)} and publish it on GitHub / portfolio."],
        })
    if g3:
        phases.append({
            "title": "Phase 3 — Advanced & certification",
            "window": "Weeks 9–12",
            "skills": enrich(g3),
            "notes": [f"Certify: one recognised certification related to {role['dept']}."],
        })

    comp_names = [companies[c]["name"] if c in companies else c for c in role["c"]]
    phases.append({
        "title": f"Phase {len(phases) + 1} — Apply & interview",
        "window": "Final 4 weeks",
        "skills": [],
        "notes": [
            f"Raise ATS score to 80%+ for “{role['t']}”",
            f"Apply to {len(role['c']) * 3}+ openings incl. {', '.join(comp_names[:3])}",
            "Prepare leadership stories (STAR), a 90-day plan and business-case presentations"
            if role["lv"] >= 4
            else "Practise 2 mock interviews per week (technical + HR)",
        ],
    })

    ladder_raw = [
        r for r in roles
        if r["dept"] == role["dept"]
        or (role["dept"] in ("Leadership", "C-Suite") and r["dept"] in ("Leadership", "C-Suite"))
    ]
    ladder_raw.sort(key=lambda r: (r["lv"], r["x"]))
    ladder = []
    for r in ladder_raw:
        e = eval_private(profile, {
            "id": "ladder", "title": r["t"], "level": r["lv"], "minExp": r["x"],
            "degrees": r["d"], "skills": r["s"], "salary": r["sal"], "dept": r["dept"],
        })
        ladder.append({
            "title": r["t"],
            "level": r["lv"],
            "minExp": r["x"],
            "status": "Ready" if e["bucket"] == "fit" else ("Next" if e["bucket"] == "stretch" else "Later"),
            "score": e["score"],
        })

    return {
        "role": role,
        "companies": comp_names,
        "evaluation": ev,
        "phases": phases,
        "ladder": ladder,
    }


def build_govt_roadmap(profile: dict, govt_job: dict) -> dict:
    resources = get_bundle()["RESOURCES"]
    ev = eval_govt(profile, govt_job)
    miss = [d for d in ev["sm"]["detail"] if d["st"] != "have"]
    age_left = (ev["maxAge"] - int(profile["age"])) if ev["ageKnown"] else None

    docs_note = "Prepare documents: degree certificates"
    cat = profile.get("category", "General")
    if cat != "General":
        docs_note += f", {cat} certificate (current financial year)"
    if profile.get("pwd"):
        docs_note += ", disability certificate"
    docs_note += ", ID proof, photos"

    phases = [
        {
            "title": "Month 1 — Understand the exam",
            "window": "Weeks 1–4",
            "skills": [],
            "notes": [
                "Read the latest official notification: eligibility, syllabus, exam pattern, cut-offs",
                "Solve one previous-year paper to find your baseline",
                docs_note,
            ],
        },
        {
            "title": "Months 2–3 — Build core subjects",
            "window": "Weeks 5–12",
            "skills": [{**d, "resources": resources.get(d["s"], resources["default"])} for d in miss],
            "notes": [] if miss else ["You already show the core skills — focus on speed and accuracy."],
        },
        {
            "title": "Month 4 — Mocks & revision",
            "window": "Weeks 13–16",
            "skills": [],
            "notes": [
                "2–3 full-length mock tests per week, analyse every mistake",
                "Daily current-affairs revision (last 12 months)",
                "Practise descriptive / interview stage if applicable",
            ],
        },
        {
            "title": "Apply & appear",
            "window": "As per notification",
            "skills": [],
            "notes": [
                "Apply on the official portal before the last date",
                "Track admit card, exam date and results in Applications",
            ],
        },
    ]

    return {
        "govtJob": govt_job,
        "evaluation": ev,
        "ageLeft": age_left,
        "phases": phases,
    }


def _call_external_llm(system_prompt: str, user_prompt: str) -> Optional[str]:
    if not LLM_API_KEY:
        return None
    provider = LLM_PROVIDER or "openai"
    try:
        if provider == "gemini":
            model = LLM_MODEL or "gemini-2.0-flash"
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={LLM_API_KEY}"
            resp = requests.post(
                url,
                json={"contents": [{"parts": [{"text": f"{system_prompt}\n\nUser: {user_prompt}"}]}]},
                timeout=12,
            )
            if resp.ok:
                data = resp.json()
                return data["candidates"][0]["content"]["parts"][0]["text"].strip()
        else:
            model = LLM_MODEL or "gpt-4o-mini"
            resp = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {LLM_API_KEY}", "Content-Type": "application/json"},
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.4,
                },
                timeout=12,
            )
            if resp.ok:
                return resp.json()["choices"][0]["message"]["content"].strip()
    except Exception:
        return None
    return None


def _lpa_str(sal: list) -> str:
    if sal[1] >= 100:
        return f"₹{sal[0] / 100:.1f}–{sal[1] / 100:.1f} Cr"
    return f"₹{sal[0]}–{sal[1]} LPA"


def generate_assistant_reply(
    profile: Optional[dict],
    message: str,
    private_jobs: list[dict],
    govt_jobs: list[dict],
) -> tuple[str, str]:
    if not profile:
        return "Please upload your resume first (Upload Resume tab) so I can give personalised advice.", "local-nlp"

    bundle = get_bundle()
    degrees_map = get_degrees_map()
    levels = bundle["LEVELS"]
    roles = bundle["ROLES"]
    resources = bundle["RESOURCES"]
    companies = bundle["COMPANIES"]

    res = match_all_jobs(profile, private_jobs, govt_jobs)
    top = res["fit"][:5]

    def comp_name(job: dict) -> str:
        cid = job.get("company", "")
        return companies[cid]["name"] if cid in companies else job.get("companyName", "Company")

    # Try external LLM if configured
    if LLM_API_KEY:
        context_summary = (
            f"Candidate: {profile.get('name')}, {profile.get('years')} yrs exp, "
            f"age={profile.get('age')}, category={profile.get('category')}, "
            f"degrees={profile.get('degrees')}, skills={profile.get('skills')[:20]}. "
            f"Top private matches: {[(r['job']['title'], comp_name(r['job']), r['score']) for r in top]}. "
            f"Eligible govt jobs count: {len(res['govOk'])}, top 3: {[(r['g']['name'], r['score']) for r in res['govOk'][:3]]}."
        )
        llm_reply = _call_external_llm(
            "You are TalentLens AI Career Assistant. Give concise, practical, accurate guidance based strictly on this candidate context:\n"
            + context_summary,
            message,
        )
        if llm_reply:
            return llm_reply, f"llm:{LLM_PROVIDER or 'openai'}"

    s = message.lower().strip()
    import re

    if re.match(r"^(hi|hello|hey|namaste)\b", s):
        deg_names = ", ".join(degrees_map.get(d, {}).get("name", d) for d in profile.get("degrees", [])) or "no degree detected"
        first_name = (profile.get("name") or "there").split()[0]
        return (
            f"Hi {first_name}! 👋 I've read your resume: {len(profile.get('skills', []))} skills, "
            f"{profile.get('years', 0)} yrs experience, {deg_names}.\n"
            "Ask me about suitable jobs, government exams, skills to learn, ATS tips, salary or interviews.",
            "local-nlp",
        )

    if re.search(r"gov|sarkari|upsc|ssc|bank|railway|psu|exam|ias", s):
        if not res["govOk"]:
            return (
                "With your current profile I couldn't find eligible government recruitments. "
                "Check that your age, category and degree are correct in the profile panel.",
                "local-nlp",
            )
        lines = [
            f"{i + 1}. {r['g']['name']} ({r['g']['org']}) — {r['score']}% match · age limit {r['g']['age'][0]}–{r['maxAge']}"
            for i, r in enumerate(res["govOk"][:5])
        ]
        return (
            f"You're eligible for {len(res['govOk'])} government recruitments. Top picks:\n"
            + "\n".join(lines)
            + "\n\nTip: open Roadmap → Government exam prep for a month-by-month plan.",
            "local-nlp",
        )

    if re.search(r"skill|learn|gap|improve my profile|upskill|course", s):
        cnt: dict[str, int] = {}
        for r in top + res["stretch"][:5]:
            for d in r["sm"]["detail"]:
                if d["st"] != "have":
                    cnt[d["s"]] = cnt.get(d["s"], 0) + 1
        top_gaps = sorted(cnt.items(), key=lambda x: x[1], reverse=True)[:6]
        if not top_gaps:
            return "You already cover the core skills of your top matches. Focus on projects and quantified achievements.", "local-nlp"
        lines = [
            f"{i + 1}. {k} — appears in {n} of your top/next-level roles · start with: {resources.get(k, resources['default'])[0]}"
            for i, (k, n) in enumerate(top_gaps)
        ]
        return "Skills that would unlock the most jobs for you:\n" + "\n".join(lines), "local-nlp"

    if re.search(r"ats|resume|cv|mistake|keyword", s):
        target_role = top[0]["job"]["title"] if top else roles[0]["t"]
        ats = ats_check(profile.get("resume_text", ""), target_role)
        bad = [c for c in ats["checks"] if c["ok"] is not True][:4]
        reply = f"Your ATS score is {ats['score']}%."
        if bad:
            reply += "\nFix these first:\n" + "\n".join(f"• {c['t']}: {c['d']}" for c in bad)
        else:
            reply += " Looks great!"
        return reply + "\nOpen the ATS Check tab to apply automatic corrections.", "local-nlp"

    if re.search(r"salary|pay|package|ctc|lpa", s):
        if not top:
            return "No matches yet to estimate salary.", "local-nlp"
        lines = [f"• {r['job']['title']} @ {comp_name(r['job'])}: {_lpa_str(r['job']['salary'])}" for r in top]
        return "Indicative salary ranges for your best matches:\n" + "\n".join(lines) + "\n(Ranges are sample data for the demo.)", "local-nlp"

    if re.search(r"interview|prepare|hr round", s):
        dept = top[0]["job"]["dept"] if top else "your field"
        prep = (
            "Practise DSA / SQL problems and one system-design question per day"
            if re.search(r"Software|Data|Cloud|Security", dept)
            else "Prepare 5 STAR stories: leadership, conflict, failure, impact, teamwork"
        )
        return (
            f"Interview prep for {dept} roles:\n"
            "• Revise every project on your resume — be ready to explain decisions and numbers\n"
            f"• {prep}\n"
            "• Research the company's products and recent news\n"
            "• Prepare 3 smart questions for the interviewer\n"
            "• Do at least 2 mock interviews before the real one",
            "local-nlp",
        )

    if re.search(r"ceo|md\b|managing director|manager|promotion|senior|grow|next level|career", s):
        cl = cand_level(float(profile.get("years", 0) or 0), bool(profile.get("exec", False)))
        nxt = res["stretch"][:4]
        base = (
            f"Your current level is \"{levels[cl]}\" ({profile.get('years', 0)} yrs). "
            "Typical thresholds: Manager ≈ 8+ yrs, Director/GM ≈ 12+ yrs, MD/CEO ≈ 18–20+ yrs with P&L and board experience.\n"
        )
        if nxt:
            lines = [
                f"• {r['job']['title']} @ {comp_name(r['job'])} — needs {r['need']} yrs, missing: {', '.join(d['s'] for d in r['sm']['detail'] if d['st'] == 'miss') or 'none'}"
                for r in nxt
            ]
            return base + "Next-level roles within reach:\n" + "\n".join(lines), "local-nlp"
        return base + "You're already matched at the top seniority level.", "local-nlp"

    if re.search(r"degree|master|mba|m\.?tech|study|higher education|qualification", s):
        cl = cand_level(float(profile.get("years", 0) or 0), bool(profile.get("exec", False)))
        have_degs = set(profile.get("degrees", []))
        gains = []
        for d in bundle["DEGREES"]:
            if d["id"] not in have_degs and d["level"] >= 3:
                cnt = sum(1 for r in roles if d["id"] in r["d"] and r["lv"] >= cl - 1)
                gains.append((d, cnt))
        gains.sort(key=lambda x: x[1], reverse=True)
        lines = [f"• {d['name']} — {cnt} more role types" for d, cnt in gains[:4]]
        return "Degrees that would open the most additional roles at your level:\n" + "\n".join(lines) + "\nSee Degrees → Jobs for the full map.", "local-nlp"

    if re.search(r"job|suit|recommend|match|apply|role|position|company", s):
        if not top:
            return "I couldn't find strong private matches — try adding more skills to your profile.", "local-nlp"
        lines = [f"{i + 1}. {r['job']['title']} @ {comp_name(r['job'])} — {r['score']}% ({levels[r['job']['level']]})" for i, r in enumerate(top)]
        extra = f"\n\nBest government option: {res['govOk'][0]['g']['name']} — {res['govOk'][0]['score']}%" if res["govOk"] else ""
        return "Your best private-sector matches:\n" + "\n".join(lines) + extra, "local-nlp"

    return (
        "I can help with: \n"
        "• “Which jobs suit me?”\n"
        "• “Which government exams am I eligible for?”\n"
        "• “What skills should I learn?”\n"
        "• “How do I improve my ATS score?”\n"
        "• “How do I become a manager / CEO?”\n"
        "• “Should I do an MBA?”\n"
        "• “Salary for my profile?”",
        "local-nlp",
    )
