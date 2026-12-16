from typing import Iterable, Optional

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from ..config import ENABLE_SBERT, SBERT_MODEL
from .catalog import PROF_DEGREES, get_family_map
from .nlp_parser import cand_level

_SBERT_MODEL = None
_SBERT_CHECKED = False


def get_sbert_model():
    global _SBERT_MODEL, _SBERT_CHECKED
    if _SBERT_CHECKED:
        return _SBERT_MODEL
    _SBERT_CHECKED = True
    if not ENABLE_SBERT:
        return None
    try:
        from sentence_transformers import SentenceTransformer  # type: ignore

        _SBERT_MODEL = SentenceTransformer(SBERT_MODEL)
    except Exception:
        _SBERT_MODEL = None
    return _SBERT_MODEL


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


def batch_semantic_similarity(query_text: str, doc_texts: list[str]) -> tuple[list[float], str]:
    """
    Compute cosine similarity between a candidate resume/profile text and job descriptions.
    Uses Sentence-BERT embeddings when enabled & installed, falling back to TF-IDF cosine similarity.
    """
    if not doc_texts:
        return [], "none"
    q = (query_text or "").strip()
    if not q:
        return [0.0] * len(doc_texts), "empty"

    model = get_sbert_model()
    if model is not None:
        try:
            q_emb = model.encode([q], normalize_embeddings=True)
            d_emb = model.encode(doc_texts, normalize_embeddings=True)
            sims = cosine_similarity(q_emb, d_emb)[0]
            return [float(max(0.0, min(1.0, s))) for s in sims], f"sbert:{SBERT_MODEL}"
        except Exception:
            pass

    try:
        vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english", min_df=1)
        matrix = vectorizer.fit_transform([q] + doc_texts)
        sims = cosine_similarity(matrix[0:1], matrix[1:])[0]
        return [float(max(0.0, min(1.0, s))) for s in sims], "tfidf-cosine"
    except Exception:
        return [0.0] * len(doc_texts), "fallback"


def profile_semantic_text(profile: dict) -> str:
    parts = [
        profile.get("resume_text", "")[:2000],
        " ".join(profile.get("skills", [])),
        " ".join(profile.get("degrees", [])),
    ]
    return " ".join(p for p in parts if p).strip()


def private_job_text(job: dict) -> str:
    return " ".join([
        job.get("title", ""),
        job.get("dept", ""),
        " ".join(job.get("skills", [])),
        job.get("desc", "") or job.get("description", ""),
    ])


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
    # Blend skill overlap (52%), semantic cosine similarity (12%), degree fit (18%), experience fit (18%)
    raw_score = 100.0 * (0.52 * sm["score"] + 0.12 * min(1.0, sem * 1.8) + 0.18 * df + 0.18 * ef)
    if semantic_sim is None:
        raw_score = 100.0 * (0.6 * sm["score"] + 0.2 * df + 0.2 * ef)

    score = round(raw_score)
    if cl - int(job.get("level", 1)) >= 2:
        score -= 8
    score = max(1, min(98, score))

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
        raw_score = 100.0 * (0.30 * sm["score"] + 0.08 * min(1.0, sem * 1.8) + 0.37 * spec + 0.25 * age_c)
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
