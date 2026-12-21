"""
Extraction quality report for a parsed resume.

Deterministic and explainable: every confidence value comes from HOW a field was found (which
section, which pattern), never from a model guess. The report also lists what was NOT found and
which values were assumed, so the UI can ask the candidate to review them instead of silently
presenting a default as a fact.

    status: found | assumed | missing        confidence: 0.0 - 1.0 (only for found/assumed)
"""
from __future__ import annotations

import re

from .resume_entities import find_date_ranges

# Instruction-like phrases sometimes hidden in resumes to manipulate AI screeners. The text is
# always treated as data (it is fenced and labelled untrusted before any AI call); this only
# lets the candidate/recruiter see that such text was present.
_INJECTION_RE = re.compile(
    r"(?i)\b(ignore|disregard|forget)\s+(all\s+|any\s+|the\s+)?(previous|prior|above|earlier)\s+(instructions?|prompts?|rules?)"
    r"|\byou\s+are\s+(now\s+)?(an?\s+)?(ai|assistant|chatgpt|gpt|language model)\b"
    r"|\b(system|developer)\s+prompt\b"
    r"|\b(rate|score|rank)\s+(this|the)\s+(candidate|resume|applicant)\s+(as\s+)?(100|10/10|highly|the best|first)"
)


def _field(status: str, confidence: float = 0.0, note: str = "") -> dict:
    out = {"status": status}
    if status != "missing":
        out["confidence"] = round(confidence, 2)
    if note:
        out["note"] = note
    return out


def build_quality(raw: str, parsed: dict) -> dict:
    details = parsed.get("details") or {}
    sections = set(details.get("sections") or [])
    fields: dict[str, dict] = {}
    warnings: list[str] = []

    name = parsed.get("name") or ""
    if not name or name == "Candidate":
        fields["name"] = _field("missing")
    else:
        fields["name"] = _field("found", 0.8 if parsed.get("nlpEngine", "").startswith("spacy") else 0.7,
                                "first short line without digits or symbols")
    fields["email"] = _field("found", 0.95) if parsed.get("email") else _field("missing")
    fields["phone"] = _field("found", 0.9, "Indian mobile number pattern") if parsed.get("phone") else _field("missing")

    skills = parsed.get("skills") or []
    if not skills:
        fields["skills"] = _field("missing")
    else:
        fields["skills"] = _field("found", 0.9 if "skills" in sections else 0.65,
                                  "from a skills section" if "skills" in sections else "found in body text (no skills section)")

    degrees = parsed.get("degrees") or []
    if not degrees:
        fields["education"] = _field("missing")
    else:
        fields["education"] = _field("found", 0.9 if "education" in sections else 0.7,
                                     "from an education section" if "education" in sections else "degree names found outside an education section")

    exp = details.get("experience") or []
    src = details.get("yearsSource")
    if exp and src == "employment-dates":
        fields["experience"] = _field("found", 0.85, "sum of dated employment entries (overlaps counted once)")
    elif float(parsed.get("years") or 0) > 0:
        fields["experience"] = _field("found", 0.6, "from a stated figure or undated ranges")
    else:
        fields["experience"] = _field("missing", note="no dated employment found; treated as 0 years")

    if re.search(r"(?i)(?:category|caste)\s*[:\-]?\s*(general|gen|obc|sc|st|ews)\b", raw) or re.search(r"(?i)(?:^|[|,;•·\s])(obc|sc|st|ews)(?:[|,;•·\s]|$)", "\n".join(raw.splitlines()[:8])):
        fields["category"] = _field("found", 0.8)
    else:
        fields["category"] = _field("assumed", 0.0, "not stated; 'General' is used until you set it in your profile")
    fields["age"] = _field("found", 0.85) if parsed.get("age") else _field("missing")

    rejected: list[dict] = []
    find_date_ranges(raw, rejected=rejected)
    for r in rejected[:5]:
        warnings.append(f"Ignored the date range \"{r['text'][:40]}\" because it {r['reason']}.")
    # overlapping employment (counted once)
    spans = sorted((e.get("start", ""), e.get("end", "")) for e in exp if e.get("start"))
    for (a1, b1), (a2, _b2) in zip(spans, spans[1:]):
        if b1 == "present" or (a2 and b1 and a2 < b1):
            warnings.append("Some employment periods overlap; overlapping months were counted once.")
            break
    if "skills" not in sections and skills:
        warnings.append("No skills section was found; skills were taken from the body text. Please review them.")
    if _INJECTION_RE.search(raw or ""):
        warnings.append("The resume contains instruction-like text addressed to AI systems. It is treated as plain data "
                        "and has no effect on scoring.")
    words = int(parsed.get("words") or 0)
    if words < 80:
        warnings.append("Very little text was extracted. If this is a scanned PDF, upload a text-based PDF or DOCX.")

    core = ["name", "email", "skills", "education", "experience"]
    score = round(100 * sum(fields[k].get("confidence", 0.0) for k in core) / len(core))
    return {
        "score": score,
        "fields": fields,
        "missing": [k for k, v in fields.items() if v["status"] == "missing"],
        "assumed": [k for k, v in fields.items() if v["status"] == "assumed"],
        "warnings": warnings,
        "method": "rule-based confidence by extraction source; not a model probability",
    }
