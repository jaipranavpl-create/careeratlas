"""
Job-matching (ranking) evaluation: rules-only vs TF-IDF vs Sentence-BERT.

For each synthetic resume (dev + hold-out) the parsed profile is scored against all
private jobs in the catalogue. Jobs are ordered the way the app shows them
(fit bucket by score, then stretch bucket by score) and collapsed to unique titles.
A title is relevant if it is in the resume's hand-labelled `relevant_roles`.

Usage (from backend/, with the venv that has sentence-transformers):
    ENABLE_SBERT=true python eval/run_match_eval.py --json eval/results/match.json
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("ENABLE_SBERT", "true")

from app.services import matcher, semantic  # noqa: E402
from app.services.catalog import get_bundle  # noqa: E402
from app.services.nlp_parser import parse_resume  # noqa: E402
from dataset import RESUMES as DEV  # noqa: E402
from holdout import HOLDOUT  # noqa: E402
from holdout_v2 import HOLDOUT_V2  # noqa: E402

KS = (1, 3, 5, 10)


def rank_titles(profile: dict, jobs: list[dict], mode: str, weights=None, order: str = "score") -> list[str]:
    """mode: rules | tfidf | sbert | tfidf-only | sbert-only"""
    if mode == "rules":
        sims = [None] * len(jobs)
    else:
        eng = "sbert" if mode.startswith("sbert") else "tfidf"
        sims, _ = matcher.batch_semantic_similarity(
            matcher.profile_semantic_text(profile), [matcher.private_job_text(j) for j in jobs], force_engine=eng
        )
    if mode.endswith("-only"):
        order = sorted(range(len(jobs)), key=lambda i: sims[i], reverse=True)
        ranked = [jobs[i]["title"] for i in order]
    else:
        old = (matcher.W_SKILL, matcher.W_SEM, matcher.W_DEG, matcher.W_EXP)
        if weights:
            matcher.W_SKILL, matcher.W_SEM, matcher.W_DEG, matcher.W_EXP = weights
        try:
            evs = [matcher.eval_private(profile, j, s) for j, s in zip(jobs, sims)]
        finally:
            matcher.W_SKILL, matcher.W_SEM, matcher.W_DEG, matcher.W_EXP = old
        if order == "buckets":  # as concatenated in the app: fit list, then stretch list
            fit = sorted([e for e in evs if e["bucket"] == "fit"], key=lambda e: e["score"], reverse=True)
            stretch = sorted([e for e in evs if e["bucket"] == "stretch"], key=lambda e: e["score"], reverse=True)
            evs = fit + stretch
        else:  # pure match-score ranking
            evs = sorted(evs, key=lambda e: e["score"], reverse=True)
        ranked = [e["job"]["title"] for e in evs]
    seen, out = set(), []
    for t in ranked:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out


def metrics(ranked: list[str], relevant: set[str]) -> dict:
    m = {}
    for k in KS:
        top = ranked[:k]
        hits = sum(1 for t in top if t in relevant)
        m[f"P@{k}"] = hits / k
        m[f"R@{k}"] = hits / len(relevant) if relevant else 0.0
        m[f"Hit@{k}"] = 1.0 if hits else 0.0
    rr = next((1.0 / (i + 1) for i, t in enumerate(ranked) if t in relevant), 0.0)
    m["MRR"] = rr
    dcg = sum(1.0 / math.log2(i + 2) for i, t in enumerate(ranked[:10]) if t in relevant)
    idcg = sum(1.0 / math.log2(i + 2) for i in range(min(10, len(relevant))))
    m["nDCG@10"] = dcg / idcg if idcg else 0.0
    return m


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    jobs = get_bundle()["PRIVATE_JOBS"]
    titles = {j["title"] for j in jobs}
    data = DEV + HOLDOUT + HOLDOUT_V2
    for r in data:
        unknown = set(r["gt"]["relevant_roles"]) - titles
        assert not unknown, (r["id"], unknown)

    profiles = []
    for r in data:
        p = parse_resume(r["text"])
        p["resume_text"] = r["text"]
        profiles.append(p)

    sbert_ok = semantic.get_model() is not None
    OLD = (0.52, 0.12, 0.18, 0.18)
    NEW = (matcher.W_SKILL, matcher.W_SEM, matcher.W_DEG, matcher.W_EXP)
    configs = [
        ("rules-only (skills+degree+experience)", "rules", None),
        ("TF-IDF only", "tfidf-only", None),
        ("hybrid TF-IDF, old weights (12% sem)", "tfidf", OLD),
        ("hybrid TF-IDF, current weights (50% sem)", "tfidf", NEW),
    ]
    if sbert_ok:
        configs += [
            ("SBERT only", "sbert-only", None),
            ("hybrid SBERT, old weights (12% sem)", "sbert", OLD),
            ("hybrid SBERT, current weights (50% sem)", "sbert", NEW),
        ]

    results = {}
    per_resume = {}
    for order in ("score", "buckets"):
        for name, mode, w in configs:
            if order == "buckets" and mode.endswith("-only"):
                continue
            n1, n2 = len(DEV), len(DEV) + len(HOLDOUT)
            for split, idx in (("dev", range(n1)), ("tuning_v1", range(n1, n2)), ("holdout_v2", range(n2, len(data))),
                               ("dev+tuning", range(n2))):
                t0 = time.perf_counter()
                rows = []
                for i in idx:
                    r, p = data[i], profiles[i]
                    ranked = rank_titles(p, jobs, mode, w, order)
                    m = metrics(ranked, set(r["gt"]["relevant_roles"]))
                    rows.append(m)
                    if split in ("dev+tuning", "holdout_v2") and order == "score":
                        per_resume.setdefault(r["id"], {})[name] = {"top5": ranked[:5], "MRR": round(m["MRR"], 3)}
                dt = (time.perf_counter() - t0) / len(rows)
                agg = {k: round(sum(x[k] for x in rows) / len(rows), 4) for k in rows[0]}
                agg["msPerResume"] = round(dt * 1000, 1)
                results.setdefault(order, {}).setdefault(name, {})[split] = agg

    # cache effect: cold vs warm SBERT for one resume against all jobs
    cache = None
    if sbert_ok:
        semantic._MEM.clear()
        t0 = time.perf_counter()
        rank_titles(profiles[0], jobs, "sbert")
        cold = time.perf_counter() - t0
        t0 = time.perf_counter()
        rank_titles(profiles[1], jobs, "sbert")  # job embeddings now cached; only the new resume is encoded
        warm = time.perf_counter() - t0
        cache = {"coldMs": round(cold * 1000, 1), "warmJobsCachedMs": round(warm * 1000, 1), **semantic.cache_stats()}

    out = {
        "resumes": len(data),
        "jobs": len(jobs),
        "uniqueTitles": len(titles),
        "avgRelevantPerResume": round(sum(len(r["gt"]["relevant_roles"]) for r in data) / len(data), 2),
        "sbertAvailable": sbert_ok,
        "results": results,
        "embeddingCache": cache,
    }
    print(json.dumps(out, indent=2))
    if args.json:
        Path(args.json).write_text(json.dumps({**out, "perResume": per_resume}, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
