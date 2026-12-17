import re
from typing import Optional

from .catalog import PROF_DEGREES, get_bundle, get_degrees_map
from .matcher import eval_govt, eval_private

DIRECTORY_CATEGORIES = [
    {"id": "all", "label": "All Qualifications"},
    {"id": "sslc", "label": "SSLC (10th)"},
    {"id": "plus2_sci", "label": "Plus Two Science"},
    {"id": "plus2_com", "label": "Plus Two Commerce"},
    {"id": "plus2_hum", "label": "Plus Two Humanities"},
    {"id": "iti", "label": "ITI"},
    {"id": "diploma", "label": "Diploma"},
    {"id": "ug", "label": "Undergraduate Degrees"},
    {"id": "pg", "label": "Postgraduate Degrees"},
    {"id": "phd", "label": "PhD & Research"},
]


def _bucket_for_degree(deg_id: str, level: float) -> str:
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


def _govt_additional_quals(g: dict) -> list[str]:
    text = g.get("qual", {}).get("text", "")
    notes = []
    if re.search(r"gate", text, re.IGNORECASE):
        notes.append("Valid GATE score")
    if re.search(r"ctet", text, re.IGNORECASE):
        notes.append("CTET qualification")
    if re.search(r"\b60%|\b65%|\b55%|\b50%", text):
        pct = re.findall(r"\d{2}%", text)
        notes.append(f"Minimum marks requirement ({', '.join(pct)})")
    if re.search(r"pcm", text, re.IGNORECASE):
        notes.append("PCM subjects at 12th level")
    if g.get("needAll") and g.get("qual", {}).get("any"):
        notes.append("Additional professional/teaching qualification required")
    if re.search(r"defence|police|army|navy|air force|constable|sub-inspector|capf|cds|nda", f"{g.get('sector','')} {g.get('name','')}", re.IGNORECASE):
        notes.append("Physical & medical fitness standards per official notification")
    return notes


def _govt_official_source(org: str) -> str:
    low = org.lower()
    if "upsc" in low:
        return "UPSC Official Notification (upsc.gov.in)"
    if "ssc" in low:
        return "SSC Official Portal (ssc.gov.in)"
    if "ibps" in low:
        return "IBPS Official Portal (ibps.in)"
    if "sbi" in low:
        return "SBI Careers (sbi.co.in/careers)"
    if "reserve bank" in low or "rbi" in low:
        return "RBI Opportunities (rbi.org.in)"
    if "railway" in low or "rrb" in low:
        return "Railway Recruitment Boards (indianrailways.gov.in)"
    if "isro" in low:
        return "ISRO Careers (isro.gov.in)"
    if "drdo" in low:
        return "DRDO RAC (rac.gov.in)"
    return f"{org} Official Recruitment Notification"


def _private_buckets(degree_ids: list[str], deg_map: dict) -> list[str]:
    buckets = set()
    for d in degree_ids:
        info = deg_map.get(d)
        if info:
            buckets.add(_bucket_for_degree(d, float(info.get("level", 3))))
    return sorted(buckets)


def _govt_buckets(g: dict, deg_map: dict) -> list[str]:
    qual = g.get("qual", {})
    any_degs = qual.get("any")
    if any_degs:
        return _private_buckets(any_degs, deg_map)
    min_lv = float(qual.get("min", 3.0))
    buckets = set()
    for d_id, d_info in deg_map.items():
        if float(d_info.get("level", 0)) >= min_lv and d_id not in ("eng_generic", "12th_any"):
            buckets.add(_bucket_for_degree(d_id, float(d_info.get("level", 3))))
    return sorted(buckets)


def _format_salary(sal: list) -> str:
    if not sal or len(sal) < 2:
        return "As per company norms"
    if sal[1] >= 100:
        return f"₹{sal[0] / 100:.1f}–{sal[1] / 100:.1f} Cr PA"
    return f"₹{sal[0]}–{sal[1]} LPA"


def build_directory_entries(
    private_jobs: list[dict],
    govt_jobs: list[dict],
    profile: Optional[dict] = None,
    category_bucket: str = "all",
    degree_id: str = "",
    sector: str = "all",
    query: str = "",
) -> list[dict]:
    bundle = get_bundle()
    deg_map = get_degrees_map()
    levels = bundle["LEVELS"]
    companies = bundle["COMPANIES"]

    # Group private jobs by designation (title) to keep directory concise while preserving live openings count
    grouped_priv: dict[str, dict] = {}
    for j in private_jobs:
        title = j["title"]
        if title not in grouped_priv:
            co = companies.get(j["company"], {})
            grouped_priv[title] = {
                "rep": j,
                "companies": [co.get("name", j.get("companyName", "Company"))],
                "totalOpenings": int(j.get("openings", 1)),
                "locations": {j.get("location", "India")},
            }
        else:
            co = companies.get(j["company"], {})
            cname = co.get("name", j.get("companyName", "Company"))
            if cname not in grouped_priv[title]["companies"]:
                grouped_priv[title]["companies"].append(cname)
            grouped_priv[title]["totalOpenings"] += int(j.get("openings", 1))
            grouped_priv[title]["locations"].add(j.get("location", "India"))

    # Effective evaluation profile: real candidate profile if available, or synthetic degree-only context when a specific degree is selected
    eval_prof = profile
    degree_only_mode = False
    if eval_prof is None and degree_id and degree_id in deg_map:
        d_info = deg_map[degree_id]
        eval_prof = {
            "skills": [],
            "degrees": [degree_id],
            "level": float(d_info.get("level", 3)),
            "years": 0.0,
            "age": None,
            "category": "General",
            "pwd": False,
            "exec": False,
        }
        degree_only_mode = True

    entries: list[dict] = []

    if sector in ("all", "private"):
        for title, grp in grouped_priv.items():
            j = grp["rep"]
            deg_ids = j.get("degrees", [])
            buckets = _private_buckets(deg_ids, deg_map)
            if category_bucket != "all" and category_bucket not in buckets:
                continue
            if degree_id and deg_ids and degree_id not in deg_ids:
                continue

            deg_names = [deg_map[d]["name"] for d in deg_ids if d in deg_map]
            strict = bool(deg_ids) and all(d in PROF_DEGREES for d in deg_ids)
            min_exp = float(j.get("minExp", 0) or 0)

            elig_status = "VERIFY"
            elig_reason = "Upload resume or select a qualification to verify fit."
            match_score = None

            if eval_prof is not None:
                ev = eval_private(eval_prof, j)
                match_score = ev["score"] if not degree_only_mode else None
                if degree_only_mode:
                    if degree_id in deg_ids and min_exp == 0:
                        elig_status = "DIRECT"
                        elig_reason = "Entry-level role matching your selected qualification."
                    elif degree_id in deg_ids:
                        elig_status = "VERIFY"
                        elig_reason = f"Requires {min_exp:g}+ yrs experience; verify with your resume."
                    elif strict:
                        elig_status = "NOT ELIGIBLE"
                        elig_reason = "Requires regulated professional degree."
                    else:
                        elig_status = "CONDITIONAL"
                        elig_reason = "Open to adjacent graduates with relevant skills."
                else:
                    if ev["bucket"] == "fit" and ev["degOk"]:
                        elig_status = "DIRECT"
                        elig_reason = f"Meets qualification & experience ({ev['y']:g}/{ev['need']:g}+ yrs)."
                    elif ev["bucket"] == "fit":
                        elig_status = "CONDITIONAL"
                        elig_reason = "Experience matches; degree stream differs from preferred list."
                    elif ev["bucket"] == "stretch":
                        elig_status = "CONDITIONAL"
                        elig_reason = f"Needs {ev['need']:g}+ yrs experience (you have {ev['y']:g} yrs)."
                    else:
                        elig_status = "NOT ELIGIBLE"
                        elig_reason = "Strict degree or seniority gap."

            entries.append({
                "id": j["id"],
                "kind": "private",
                "designation": title,
                "organisation": ", ".join(grp["companies"][:4]) + (f" +{len(grp['companies']) - 4} more" if len(grp["companies"]) > 4 else ""),
                "sector": "Private",
                "department": j.get("dept", "General"),
                "categoryBuckets": buckets,
                "suitableDegreeIds": deg_ids,
                "suitableDegrees": deg_names or ["Any relevant qualification"],
                "requiredSpecialisation": ", ".join(deg_names[:3]) + ("…" if len(deg_names) > 3 else "") if deg_names else "Open to any relevant stream",
                "requiredSkills": j.get("skills", []),
                "additionalQualifications": ["Professional licensure / registration required"] if strict else [],
                "competitiveExams": [],
                "experienceRequirements": f"{min_exp:g}+ yrs ({levels[j['level']]})" if min_exp else f"0 yrs / Fresher ({levels[j['level']]})",
                "ageRequirements": "No fixed statutory age limit (company policy applies)",
                "officialSource": "CareerAtlas Employer Network & Recruiter Portal",
                "payOrSalary": _format_salary(j.get("salary", [])),
                "openingsOrVacancies": grp["totalOpenings"],
                "eligibilityStatus": elig_status,
                "eligibilityReason": elig_reason,
                "matchScore": match_score,
            })

    if sector in ("all", "govt"):
        for g in govt_jobs:
            qual = g.get("qual", {})
            any_degs = qual.get("any")
            min_lv = float(qual.get("min", 3.0))
            buckets = _govt_buckets(g, deg_map)

            if category_bucket != "all" and category_bucket not in buckets:
                continue
            if degree_id and degree_id in deg_map:
                d_lv = float(deg_map[degree_id].get("level", 0))
                if any_degs:
                    if degree_id not in any_degs:
                        continue
                elif d_lv < min_lv:
                    continue

            deg_names = [deg_map[d]["name"] for d in any_degs if d in deg_map] if any_degs else [qual.get("text", "Specified minimum qualification")]
            add_quals = _govt_additional_quals(g)
            age_arr = g.get("age", [18, 30])
            age_txt = f"{age_arr[0]}–{age_arr[1]} years" + (" (no category relaxation)" if g.get("noRelax") else " (OBC +3, SC/ST +5, PwBD +10)")

            elig_status = "VERIFY"
            elig_reason = "Verify age, marks percentage, and official notification criteria."
            match_score = None

            if eval_prof is not None:
                ev = eval_govt(eval_prof, g)
                match_score = ev["score"] if not degree_only_mode else None
                if not ev["qOk"] or not ev["ageOk"]:
                    elig_status = "NOT ELIGIBLE"
                    elig_reason = "; ".join(ev["reasons"])
                elif not ev["ageKnown"]:
                    elig_status = "VERIFY"
                    elig_reason = f"Qualification matches ({qual.get('text')}); enter age/DOB to confirm {age_arr[0]}–{ev['maxAge']} limit."
                elif add_quals:
                    elig_status = "CONDITIONAL"
                    elig_reason = f"Meets base qualification & age; subject to: {'; '.join(add_quals)}."
                else:
                    elig_status = "DIRECT"
                    elig_reason = f"Meets qualification and age ({eval_prof['age']} within {age_arr[0]}–{ev['maxAge']})."

            entries.append({
                "id": g["id"],
                "kind": "govt",
                "designation": f"{g['name']} ({', '.join(g.get('posts', [])[:2])})" if g.get("posts") else g["name"],
                "organisation": g["org"],
                "sector": "Government",
                "department": g.get("sector", "Government"),
                "categoryBuckets": buckets,
                "suitableDegreeIds": any_degs or [],
                "suitableDegrees": deg_names,
                "requiredSpecialisation": qual.get("text", "Any graduate"),
                "requiredSkills": g.get("skills", []),
                "additionalQualifications": add_quals,
                "competitiveExams": [g["name"]],
                "experienceRequirements": "As per recruitment notification (typically fresher-eligible)",
                "ageRequirements": age_txt,
                "officialSource": _govt_official_source(g["org"]),
                "payOrSalary": g.get("pay", "As per Pay Matrix"),
                "openingsOrVacancies": g.get("vac", 0),
                "eligibilityStatus": elig_status,
                "eligibilityReason": elig_reason,
                "matchScore": match_score,
            })

    if query.strip():
        ql = query.strip().lower()
        entries = [
            e for e in entries
            if ql in (
                f"{e['designation']} {e['organisation']} {e['department']} "
                f"{e['requiredSpecialisation']} {' '.join(e['requiredSkills'])} "
                f"{' '.join(e['suitableDegrees'])}"
            ).lower()
        ]

    status_rank = {"DIRECT": 0, "CONDITIONAL": 1, "VERIFY": 2, "NOT ELIGIBLE": 3}
    entries.sort(key=lambda e: (status_rank.get(e["eligibilityStatus"], 4), -(e["matchScore"] or 0), e["designation"]))
    return entries
