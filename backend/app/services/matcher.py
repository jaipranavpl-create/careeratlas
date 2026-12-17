from typing import Iterable, Optional

from . import semantic
from .catalog import PROF_DEGREES, get_degrees_map, get_family_map
from .nlp_parser import cand_level

# Weights of the private-job match score (eligibility/buckets are rule-based and unaffected).
# Chosen on eval/dataset.py and checked on eval/holdout.py with eval/run_match_eval.py:
# raising the semantic share from 12% (old formula 0.52/0.12/0.18/0.18) to 50% improved
# nDCG@10 of the score ranking for both TF-IDF and SBERT on the dev and hold-out sets.
W_SKILL, W_SEM, W_DEG, W_EXP = 0.30, 0.50, 0.10, 0.10
SENIORITY_PENALTY = 8


def get_sbert_model():
    """Backward-compatible accessor used by /api/health."""
    return semantic.get_model()


def skill_match(have: set[str], req: list[str]) -> dict:
    fam = get_family_map()
    tot = 0.0
    detail = []
    for s in req:
        if s in have:
            tot += 1.0
            detail.append({"s": s, "st": "have"})
        else:
            sib = next((h for h in have if s in fam and h in fam[s]), None)
            if sib:
                tot += 0.5
                detail.append({"s": s, "st": "partial", "via": sib})
            else:
                detail.append({"s": s, "st": "miss"})
    score = tot / len(req) if req else 0.0
    return {"score": score, "detail": detail}


def batch_semantic_similarity(query_text: str, doc_texts: list[str], force_engine: Optional[str] = None) -> tuple[list[float], str]:
    """
    Semantic fit (0..1) between one text and many, plus the engine used.
    Sentence-BERT when enabled & installed (embeddings cached), TF-IDF cosine otherwise.
    Values are calibrated per engine (see semantic.CALIBRATION) so they are comparable.
    """
    raw, engine = semantic.similarities(query_text, doc_texts, force_engine)
    return [semantic.calibrate(r, engine) for r in raw], engine


def _degree_names(ids: list[str], limit: int = 4) -> str:
    dm = get_degrees_map()
    return ", ".join(dm.get(d, {}).get("name", d) for d in ids[:limit])


def profile_semantic_text(profile: dict) -> str:
    """Compact, information-dense profile text. The most discriminative fields come first
    because MiniLM truncates input at 256 word-pieces."""
    det = profile.get("details") or {}
    titles = det.get("jobTitles") or []
    parts = []
    if titles:
        parts.append("Roles: " + "; ".join(titles[:5]) + ".")
    if profile.get("skills"):
        parts.append("Skills: " + ", ".join(profile["skills"][:40]) + ".")
    if profile.get("degrees"):
        parts.append("Education: " + _degree_names(profile["degrees"]) + ".")
    parts.append((profile.get("resume_text", "") or "")[:1500])
    return " ".join(p for p in parts if p).strip()


def private_job_text(job: dict) -> str:
    return " ".join(p for p in [
        "Role: " + job.get("title", "") + ".",
        "Department: " + job.get("dept", "") + "." if job.get("dept") else "",
        "Skills: " + ", ".join(job.get("skills", [])) + "." if job.get("skills") else "",
        "Education: " + _degree_names(job.get("degrees", [])) + "." if job.get("degrees") else "",
        job.get("desc", "") or job.get("description", ""),
    ] if p)


def govt_job_text(g: dict) -> str:
    return " ".join([
        g.get("name", ""),
        g.get("org", ""),
        g.get("sector", ""),
        " ".join(g.get("posts", [])),
        g.get("qual", {}).get("text", ""),
        " ".join(g.get("skills", [])),
    ])


def eval_private(profile: dict, job: dict, semantic_sim: Optional[float] = None) -> dict:
    have = set(profile.get("skills", []))
    sm = skill_match(have, job.get("skills", []))
    job_degrees = job.get("degrees", [])
    cand_degrees = set(profile.get("degrees", []))
    deg_ok = any(d in cand_degrees for d in job_degrees) if job_degrees else True
    strict = bool(job_degrees) and all(d in PROF_DEGREES for d in job_degrees)
    cand_deg_level = float(profile.get("level", 0) or 0)
    df = 1.0 if deg_ok else (0.45 if cand_deg_level >= 3 else (0.3 if cand_deg_level >= 2.5 else 0.1))

    y = float(profile.get("years", 0) or 0)
    need = float(job.get("minExp", 0) or 0)
    cl = cand_level(y, bool(profile.get("exec", False)))
    if y < need:
        ef = max(0.0, 1.0 - (need - y) / 3.0)
    else:
        over = y - need
        ef = 1.0 if over <= 6 else max(0.5, 1.0 - (over - 6) / 20.0)

    sem = float(semantic_sim) if semantic_sim is not None else 0.0
    # Blend skill overlap, calibrated semantic similarity, degree fit and experience fit
    if semantic_sim is not None:
        weights = {"skills": W_SKILL, "semantic": W_SEM, "degree": W_DEG, "experience": W_EXP}
    else:
        weights = {"skills": 0.6, "semantic": 0.0, "degree": 0.2, "experience": 0.2}
    values = {"skills": sm["score"], "semantic": sem, "degree": df, "experience": ef}
    raw_score = 100.0 * sum(weights[k] * values[k] for k in weights)

    score = round(raw_score)
    gap = cl - int(job.get("level", 1))
    penalty = SENIORITY_PENALTY if gap >= 2 else 0
    score = max(1, min(98, score - penalty))

    missing = [d["s"] for d in sm["detail"] if d["st"] == "miss"]
    partial = [d for d in sm["detail"] if d["st"] == "partial"]
    have = [d["s"] for d in sm["detail"] if d["st"] == "have"]
    explanation = [f"Skills: {len(have)} of {len(sm['detail'])} required skills matched" + (f" ({', '.join(have[:4])})" if have else "")]
    if partial:
        explanation.append("Related skills: " + ", ".join(f"{d['s']} via {d['via']}" for d in partial[:3]))
    if missing:
        explanation.append("Missing: " + ", ".join(missing[:6]))
    explanation.append("Degree: " + ("matches the preferred qualifications" if deg_ok else ("required professional degree not found" if strict else "not in the preferred list (adjacent credit given)")))
    explanation.append(f"Experience: {y:g} yrs vs {need:g} required" + ("" if y >= need else f" (short by {need - y:g})"))
    if gap >= 2:
        explanation.append(f"Seniority: role is {gap} levels below your profile (-{penalty})")
    elif gap <= -2:
        explanation.append(f"Seniority: role is {-gap} levels above your current profile")
    if semantic_sim is not None:
        explanation.append(f"Semantic similarity of resume and role text: {round(sem * 100)}%")
    components = {
        k: {"value": round(values[k], 3), "weight": weights[k], "points": round(100 * weights[k] * values[k], 1)}
        for k in weights
    }
    components["seniority"] = {"gap": gap, "penalty": -penalty}

    bucket = "none"
    if strict and not deg_ok:
        bucket = "none"
    elif y >= need - 0.5 and cl - int(job.get("level", 1)) < 3:
        bucket = "fit"
    elif y < need - 0.5 and need - y <= 4:
        bucket = "stretch"

    return {
        "job": job,
        "score": score,
        "semanticScore": round(sem * 100),
        "sm": sm,
        "degOk": deg_ok,
        "strict": strict,
        "bucket": bucket,
        "need": need,
        "y": y,
        "components": components,
        "missingSkills": missing,
        "explanation": explanation,
    }


def eval_govt(profile: dict, g: dict, semantic_sim: Optional[float] = None) -> dict:
    qual = g.get("qual", {})
    qual_any = qual.get("any")
    cand_degrees = set(profile.get("degrees", []))
    cand_deg_level = float(profile.get("level", 0) or 0)

    has_any = any(d in cand_degrees for d in qual_any) if qual_any else True
    need_all = bool(g.get("needAll", False))
    qual_min = float(qual.get("min", 0) or 0)
    q_ok = (has_any and (not need_all or cand_deg_level >= qual_min)) if qual_any else (cand_deg_level >= qual_min)

    cat_relax_map = {"OBC": 3, "SC": 5, "ST": 5}
    category = profile.get("category", "General")
    pwd = bool(profile.get("pwd", False))
    no_relax = bool(g.get("noRelax", False))
    relax = 0 if no_relax else (cat_relax_map.get(category, 0) + (10 if pwd else 0))

    age_range = g.get("age", [18, 30])
    max_age = int(age_range[1]) + relax
    age = profile.get("age")
    age_known = age is not None and str(age) != ""
    age_ok = (not age_known) or (int(age_range[0]) <= int(age) <= max_age)

    sm = skill_match(set(profile.get("skills", [])), g.get("skills", []))
    spec = (1.0 if has_any else 0.0) if qual_any else 0.7
    age_c = 0.7 if not age_known else (1.0 if max_age - int(age) >= 3 else 0.6)
    sem = float(semantic_sim) if semantic_sim is not None else 0.0

    if semantic_sim is not None:
        raw_score = 100.0 * (0.30 * sm["score"] + 0.08 * sem + 0.37 * spec + 0.25 * age_c)
    else:
        raw_score = 100.0 * (0.35 * sm["score"] + 0.40 * spec + 0.25 * age_c)

    score = max(1, min(98, round(raw_score)))
    reasons = []
    if not q_ok:
        reasons.append("Requires " + qual.get("text", "higher qualification"))
    if not age_ok:
        reasons.append(f"Age {age} is outside {age_range[0]}–{max_age}")

    return {
        "g": g,
        "eligible": q_ok and age_ok,
        "qOk": q_ok,
        "ageOk": age_ok,
        "ageKnown": age_known,
        "relax": relax,
        "maxAge": max_age,
        "sm": sm,
        "semanticScore": round(sem * 100),
        "score": score,
        "reasons": reasons,
        "missingSkills": [d["s"] for d in sm["detail"] if d["st"] == "miss"],
        "rule": "deterministic: qualification + age limit with category/PwBD relaxation",
    }


def match_all_jobs(profile: dict, private_jobs: Iterable[dict], govt_jobs: Iterable[dict]) -> dict:
    priv_list = list(private_jobs)
    gov_list = list(govt_jobs)
    q_text = profile_semantic_text(profile)

    priv_sims, engine = batch_semantic_similarity(q_text, [private_job_text(j) for j in priv_list])
    gov_sims, _ = batch_semantic_similarity(q_text, [govt_job_text(g) for g in gov_list])

    priv_evals = [eval_private(profile, j, s) for j, s in zip(priv_list, priv_sims)]
    fit = sorted([r for r in priv_evals if r["bucket"] == "fit"], key=lambda r: r["score"], reverse=True)
    stretch = sorted([r for r in priv_evals if r["bucket"] == "stretch"], key=lambda r: r["score"], reverse=True)

    gov_evals = [eval_govt(profile, g, s) for g, s in zip(gov_list, gov_sims)]
    gov_ok = sorted([r for r in gov_evals if r["eligible"]], key=lambda r: r["score"], reverse=True)
    gov_no = [r for r in gov_evals if not r["eligible"]]

    return {
        "engine": engine,
        "fit": fit,
        "stretch": stretch,
        "govOk": gov_ok,
        "govNo": gov_no,
    }
