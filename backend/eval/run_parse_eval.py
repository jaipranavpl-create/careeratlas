"""
Resume-parsing evaluation.

Each synthetic resume in eval/dataset.py is rendered to its declared file format
(TXT / DOCX / PDF), pushed through the SAME code path as the upload endpoint
(extract_text_from_file -> parse_resume) and compared with hand-written labels.

Usage (from backend/):
    python eval/run_parse_eval.py                 # spaCy on if installed
    ENABLE_SPACY=false python eval/run_parse_eval.py
    python eval/run_parse_eval.py --json out.json --verbose
"""
from __future__ import annotations

import argparse
import io
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.services.catalog import get_bundle  # noqa: E402
from app.services.matcher import eval_govt  # noqa: E402
from app.services.nlp_parser import extract_text_from_file, get_spacy_nlp, parse_resume  # noqa: E402
from dataset import RESUMES as DEV  # noqa: E402
from holdout import HOLDOUT  # noqa: E402  (v1: became a TUNING set after rule changes, see EVALUATION_REPORT.md)
from holdout_v2 import HOLDOUT_V2  # noqa: E402  (independent held-out set, scored once)

BUILD = Path(__file__).resolve().parent / "build"
WIN_FONT = Path("C:/Windows/Fonts/arial.ttf")
LINUX_FONTS = [Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")]


# ------------------------------------------------------------- rendering ---
def render(res: dict) -> tuple[str, bytes]:
    fmt, text = res["format"], res["text"]
    if fmt == "txt":
        return f"{res['id']}.txt", text.encode("utf-8")
    if fmt == "docx":
        from docx import Document

        doc = Document()
        for line in text.split("\n"):
            doc.add_paragraph(line)
        buf = io.BytesIO()
        doc.save(buf)
        return f"{res['id']}.docx", buf.getvalue()
    if fmt == "pdf":
        from fpdf import FPDF

        pdf = FPDF()
        pdf.add_page()
        font = next((f for f in [WIN_FONT, *LINUX_FONTS] if f.exists()), None)
        if font:
            pdf.add_font("U", "", str(font))
            pdf.set_font("U", size=10)
        else:  # core font: strip non-latin-1
            pdf.set_font("Helvetica", size=10)
            text = text.encode("latin-1", "replace").decode("latin-1")
        for line in text.split("\n"):
            pdf.multi_cell(0, 5, line or " ", new_x="LMARGIN", new_y="NEXT")
        return f"{res['id']}.pdf", bytes(pdf.output())
    raise ValueError(fmt)


# --------------------------------------------------------------- scoring ---
def prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f, 4), "tp": tp, "fp": fp, "fn": fn}


def toks(s: str) -> set[str]:
    return set(re.findall(r"[a-z0-9&+#]+", (s or "").lower())) - {"pvt", "ltd", "private", "limited", "the", "and", "of", "india", "inc", "llp", "co"}


def fuzzy_eq(a: str, b: str) -> bool:
    ta, tb = toks(a), toks(b)
    if not ta or not tb:
        return False
    j = len(ta & tb) / len(ta | tb)
    return j >= 0.6 or ta <= tb or tb <= ta


def fuzzy_prf(pred: list[str], gold: list[str]) -> tuple[int, int, int]:
    used, tp = set(), 0
    for p in pred:
        hit = next((i for i, g in enumerate(gold) if i not in used and fuzzy_eq(p, g)), None)
        if hit is not None:
            used.add(hit)
            tp += 1
    return tp, len(pred) - tp, len(gold) - tp


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", help="write full results to this file")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--set", choices=["dev", "holdout", "holdout2", "all"], default="dev",
                    help="dev = rule development; holdout = v1 (now a tuning set); holdout2 = independent held-out")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    RESUMES = {"dev": DEV, "holdout": HOLDOUT, "holdout2": HOLDOUT_V2, "all": DEV + HOLDOUT}[args.set]
    BUILD.mkdir(exist_ok=True)
    nlp = get_spacy_nlp()
    govt_by_id = {g["id"]: g for g in get_bundle()["GOVT_JOBS"]}

    agg = defaultdict(lambda: [0, 0, 0])
    by_fmt = defaultdict(lambda: [0, 0, 0])
    years_err, years_n05, years_n1 = [], 0, 0
    age_ok = age_n = cat_ok = 0
    gov_ok = gov_n = 0
    extraction_fail = []
    rows = []

    for res in RESUMES:
        gt = res["gt"]
        fname, blob = render(res)
        (BUILD / fname).write_bytes(blob)
        try:
            text = extract_text_from_file(fname, blob)
        except Exception as exc:  # pragma: no cover
            extraction_fail.append((res["id"], str(exc)))
            continue
        parsed = parse_resume(text)
        det = parsed["details"]

        # skills (exact canonical ids)
        ps, gs = set(parsed["skills"]), set(gt["skills"])
        t = (len(ps & gs), len(ps - gs), len(gs - ps))
        for i in range(3):
            agg["skills"][i] += t[i]
            by_fmt[res["format"]][i] += t[i]
        # degrees
        pd_, gd = set(parsed["degrees"]), set(gt["degrees"])
        for i, v in enumerate((len(pd_ & gd), len(pd_ - gd), len(gd - pd_))):
            agg["degrees"][i] += v
        # job titles / companies / certifications (fuzzy)
        for key, pred, gold in (
            ("jobTitles", [e["title"] for e in det["experience"] if e["title"]], [j[0] for j in gt["jobs"]]),
            ("companies", [e["company"] for e in det["experience"] if e["company"]], [j[1] for j in gt["jobs"]]),
            ("certifications", det["certifications"], gt["certifications"]),
        ):
            for i, v in enumerate(fuzzy_prf(pred, gold)):
                agg[key][i] += v
        # experience entries (title AND company both right)
        pairs_pred = [(e["title"], e["company"]) for e in det["experience"]]
        used, tp = set(), 0
        for pt, pc in pairs_pred:
            hit = next((k for k, (gt_t, gt_c) in enumerate(gt["jobs"]) if k not in used and fuzzy_eq(pt, gt_t) and fuzzy_eq(pc, gt_c)), None)
            if hit is not None:
                used.add(hit)
                tp += 1
        for i, v in enumerate((tp, len(pairs_pred) - tp, len(gt["jobs"]) - tp)):
            agg["employmentEntries"][i] += v

        # years
        err = abs(float(parsed["years"]) - float(gt["years"]))
        years_err.append(err)
        years_n05 += err <= 0.5
        years_n1 += err <= 1.0
        # age / category
        if gt["age"] is not None:
            age_n += 1
            age_ok += parsed["age"] == gt["age"]
        cat_ok += parsed["category"] == gt["category"]
        # govt eligibility (deterministic rules on the parsed profile)
        gov_detail = {}
        for gid, want in gt["govt"].items():
            got = eval_govt(parsed, govt_by_id[gid])["eligible"]
            gov_n += 1
            gov_ok += got == want
            gov_detail[gid] = {"want": want, "got": got}

        row = {
            "id": res["id"], "format": res["format"],
            "skills": {"missed": sorted(gs - ps), "extra": sorted(ps - gs)},
            "degrees": {"missed": sorted(gd - pd_), "extra": sorted(pd_ - gd)},
            "years": {"gt": gt["years"], "got": parsed["years"]},
            "age": {"gt": gt["age"], "got": parsed["age"]},
            "category": {"gt": gt["category"], "got": parsed["category"]},
            "experience": det["experience"], "gtJobs": gt["jobs"],
            "certifications": {"got": det["certifications"], "gt": gt["certifications"]},
            "govt": gov_detail,
        }
        rows.append(row)
        if args.verbose:
            print(json.dumps(row, ensure_ascii=False, indent=1))

    n = len(rows)
    summary = {
        "set": args.set,
        "resumes": n,
        "formats": {f: sum(1 for r in RESUMES if r["format"] == f) for f in ("txt", "docx", "pdf")},
        "nlpEngine": "spacy:" + ("+".join(nlp.pipe_names) if nlp is not None else "") if nlp is not None else "regex+lexicon",
        "extractionFailures": extraction_fail,
        **{k: prf(*v) for k, v in agg.items()},
        "skillsByFormat": {k: prf(*v) for k, v in by_fmt.items()},
        "years": {
            "mae": round(sum(years_err) / n, 3),
            "within0.5": round(years_n05 / n, 4),
            "within1.0": round(years_n1 / n, 4),
        },
        "ageExact": {"accuracy": round(age_ok / age_n, 4) if age_n else None, "n": age_n},
        "categoryExact": {"accuracy": round(cat_ok / n, 4), "n": n},
        "govtEligibility": {"accuracy": round(gov_ok / gov_n, 4) if gov_n else None, "n": gov_n},
        "untrackedSkillsInGT": sum(len(r["gt"]["untracked_skills"]) for r in RESUMES),
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    if args.json:
        Path(args.json).write_text(json.dumps({"summary": summary, "rows": rows}, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
