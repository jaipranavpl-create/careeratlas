"""
Structured resume entity extraction (rule-based + spaCy NER).

Adds, alongside the existing lexicon parser in nlp_parser.py:
  - section segmentation (experience / education / certifications / ...)
  - employment entries: job title, company, start/end dates, duration
  - education entries: qualification, institution, year, score
  - certifications
  - job titles and organisations (rules first, spaCy ORG entities as support)

Rules are primary because they are predictable and explainable; spaCy only
adds organisations the rules did not already find. Everything degrades
gracefully when spaCy (or its English model) is not installed.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Optional

# --------------------------------------------------------------- sections ---
SECTION_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("experience", re.compile(r"^((work|professional|relevant|teaching|research|industry|clinical|industrial|job|employment) experience|experience|employment( history| record)?|work( history)?|career( history| record)?|internships?( & training| and training)?|apprenticeships?|professional background|positions held)$")),
    ("education", re.compile(r"^(education( details| & qualifications| and qualifications)?|academic( qualifications?| background| details| profile)?|educational qualifications?|qualifications?)$")),
    ("certifications", re.compile(r"^(certifications?( & courses| and courses| & licen[cs]es| and licen[cs]es)?|licen[cs]es( & certifications)?|courses|trainings?( & certifications)?|professional certifications?)$")),
    ("skills", re.compile(r"^((technical |key |core |professional )?skills( & tools| and tools)?|technologies|tools|competencies|core competencies|tech stack)$")),
    ("projects", re.compile(r"^((academic |personal |key )?projects?)$")),
    ("summary", re.compile(r"^((professional |career |executive )?(summary|profile|objective)|about me)$")),
    ("other", re.compile(r"^(achievements|awards|honou?rs|languages|personal (details|information)|hobbies|interests|references|declaration|publications|extra[- ]curricular( activities)?|volunteering|activities)$")),
]


def _norm_heading(line: str) -> str:
    s = re.sub(r"^[\s#*•\-–—>|]+|[\s:*•\-–—|]+$", "", line.strip()).lower()
    return re.sub(r"\s+", " ", s)


def heading_of(line: str) -> Optional[str]:
    if len(line.strip()) > 45:
        return None
    h = _norm_heading(line)
    for name, rx in SECTION_PATTERNS:
        if rx.match(h):
            return name
    if len(h.split()) <= 3 and re.search(r"\bexperience\b", h) and not re.search(r"\d", h):
        return "experience"
    return None


def split_sections(lines: list[str]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {"header": []}
    cur = "header"
    for line in lines:
        h = heading_of(line)
        if h:
            cur = h
            out.setdefault(cur, [])
            continue
        # Inline label: "Skills: Python, SQL" / "Professional Experience: ..." starts a section too
        m = re.match(r"^\s*([A-Za-z &]{3,40}?)\s*[:\-–]\s+(\S.*)$", line)
        if m and heading_of(m.group(1)):
            cur = heading_of(m.group(1))
            out.setdefault(cur, []).append(m.group(2))
            continue
        out.setdefault(cur, []).append(line)
    return out


# ------------------------------------------------------------------ dates ---
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}
_MON = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
_POINT = rf"(?:{_MON}\s*,?\s*(?:19|20)\d{{2}}|{_MON}\s*['’‘]\s*\d{{2}}|(?:0?[1-9]|1[0-2])\s*[/\-.]\s*(?:19|20)\d{{2}}|(?:19|20)\d{{2}})"
_END = rf"(?:{_POINT}|present|current|now|till date|to date|ongoing|date)"
DATE_RANGE_RE = re.compile(
    rf"({_POINT})\s*(?:-|–|—|to|till|until)\s*({_END})"
    rf"|(?:since|from)\s+({_POINT})(?!\s*(?:-|–|—|to|till|until)\s*\w)"   # "Since Jan 2023" = until now
    rf"|((?:19|20)\d{{2}})\s*[-–—/]\s*(\d{{2}})\b(?![/\-.]?\d)",          # "2021-22"
    re.IGNORECASE,
)


def _point_to_ym(s: str, is_end: bool) -> Optional[tuple[int, int]]:
    s = s.strip().lower()
    if re.match(r"^(present|current|now|till date|to date|ongoing|date)$", s):
        t = date.today()
        return (t.year, t.month)
    m = re.match(rf"^({_MON})\s*,?\s*((?:19|20)\d{{2}})$", s, re.IGNORECASE)
    if m:
        return (int(m.group(2)), MONTHS[m.group(1)[:3].lower()])
    m = re.match(rf"^({_MON})\s*['’‘]\s*(\d{{2}})$", s, re.IGNORECASE)
    if m:
        yy = int(m.group(2))
        return (2000 + yy if yy <= (date.today().year % 100) + 1 else 1900 + yy, MONTHS[m.group(1)[:3].lower()])
    m = re.match(r"^(0?[1-9]|1[0-2])\s*[/\-.]\s*((?:19|20)\d{2})$", s)
    if m:
        return (int(m.group(2)), int(m.group(1)))
    m = re.match(r"^((?:19|20)\d{2})$", s)
    if m:
        # Year-only: treat start as January and end as December to avoid zero-length ranges
        return (int(m.group(1)), 12 if is_end else 1)
    return None


def find_date_ranges(text: str, rejected: Optional[list] = None) -> list[dict]:
    """Employment-style date ranges in `text`. Ranges that cannot be right are skipped; when a
    `rejected` list is given, each skipped range is appended as {text, reason} (quality report)."""
    out = []
    for m in DATE_RANGE_RE.finditer(text):
        if m.group(1):
            start_s, end_s = m.group(1), m.group(2)
        elif m.group(3):
            start_s, end_s = m.group(3), "present"
        else:
            y1 = int(m.group(4))
            y2 = (y1 // 100) * 100 + int(m.group(5))
            if y2 < y1 or y2 - y1 > 10:
                if rejected is not None:
                    rejected.append({"text": m.group(0).strip(), "reason": "ends before it starts" if y2 < y1 else "implausible range"})
                continue
            start_s, end_s = str(y1), str(y2)
        a, b = _point_to_ym(start_s, False), _point_to_ym(end_s, True)
        if not a or not b:
            continue
        today = date.today()
        future = a > (today.year, today.month)
        open_end = b[0] > today.year  # a contract that runs on: still employed, counted up to today
        if not future:
            b = min(b, (today.year, today.month))
        months = (b[0] - a[0]) * 12 + (b[1] - a[1])
        if future or months < 0 or months > 50 * 12:
            if rejected is not None:
                reason = "starts in the future" if future else ("ends before it starts" if months < 0 else "longer than 50 years")
                rejected.append({"text": m.group(0).strip(), "reason": reason})
            continue
        out.append({
            "text": m.group(0).strip(),
            "start": f"{a[0]:04d}-{a[1]:02d}",
            "end": "present" if open_end or re.match(r"(?i)present|current|now|till|to date|ongoing|date", end_s.strip()) else f"{b[0]:04d}-{b[1]:02d}",
            "months": months,
            "span": (m.start(), m.end()),
        })
    return out


# --------------------------------------------------------- titles & orgs ---
TITLE_WORDS = (
    "engineer|developer|programmer|analyst|scientist|manager|consultant|designer|architect|lead|director|officer|"
    "executive|associate|specialist|administrator|admin|teacher|lecturer|professor|accountant|nurse|technician|"
    "coordinator|head|president|vice president|vp|ceo|cto|cfo|coo|founder|co-founder|intern|trainee|apprentice|"
    "assistant|clerk|representative|supervisor|tester|devops|auditor|advocate|lawyer|pharmacist|doctor|physician|"
    "researcher|fellow|instructor|tutor|editor|writer|journalist|marketer|recruiter|partner|resident|registrar|"
    "operator|foreman|electrician|fitter|welder|mechanic|draughtsman|draftsman|surveyor|chemist|economist|"
    "strategist|planner|controller|underwriter|banker|cashier|agent|steward|chef|receptionist|secretary|"
    "sre|qa|sde|swe|mts|tgt|pgt|prt|senior|counsel|attorney|paralegal|therapist|physiotherapist|dentist|surgeon"
)
TITLE_RE = re.compile(rf"\b({TITLE_WORDS})s?\b", re.IGNORECASE)
TITLE_END_RE = re.compile(rf"\b({TITLE_WORDS})s?\W*$", re.IGNORECASE)
# Strong organisation markers: legal suffixes and institution nouns
ORG_STRONG_RE = re.compile(
    r"\b(pvt\.?|private|ltd\.?|limited|inc\.?|llc|llp|plc|corp\.?|corporation|company|co\.|& co|gmbh|"
    r"technologies|solutions|infotech|industries|enterprises|bank|hospital|university|college|institute|school|"
    r"academy|foundation|ministry|department|council|authority|agency|pharmacy|medcity|resort|hotel|palace)\b",
    re.IGNORECASE,
)
# Weak markers also occur inside job titles ("Software Engineer", "Systems Engineer")
ORG_WEAK_RE = re.compile(
    r"\b(technology|systems|services|labs?|software|consult(ing|ancy)|group|board|studios?|networks?|analytics|"
    r"global|international|communications|capital|securities|associates|partners|realty|motors|electric|"
    r"internet|research|digital|media|health|healthcare|retail|logistics|finance|financial)\b",
    re.IGNORECASE,
)
EDU_ORG_RE = re.compile(r"\b(university|college|institute|school|academy|iit|nit|iiit|iim|vidyalaya|polytechnic|iti)\b", re.IGNORECASE)
BULLET_RE = re.compile(r"^[\s•●▪◦\-–—*>·]+")
STRONG_SPLIT_RE = re.compile(r"\s+(?:at|@)\s+|\s*[|•·]\s*|\s*,\s+|\s*\t+\s*", re.IGNORECASE)
DASH_SPLIT_RE = re.compile(r"\s+[-–—]\s+")
SCORE_RE = re.compile(r"\b(?:cgpa|gpa|cpi|sgpa)\s*[:\-]?\s*(\d{1,2}(?:\.\d{1,2})?)(?:\s*/\s*10)?|\b(\d{2}(?:\.\d{1,2})?)\s*%", re.IGNORECASE)
YEAR_RE = re.compile(r"\b(19[5-9]\d|20\d{2})\b")
# Words that qualify a title after a dash: "Vice President - Operations", "Security Analyst – SOC"
DEPT_WORDS = {
    "operations", "electronics", "electrical", "mechanical", "civil", "talent", "acquisition", "soc", "sales",
    "marketing", "finance", "hr", "it", "engineering", "product", "design", "research", "analytics", "accounts",
    "admin", "legal", "quality", "production", "maintenance", "software", "data", "security", "cloud", "devops",
    "strategy", "technology", "infrastructure", "support", "development", "testing", "qa", "risk", "compliance",
    "audit", "tax", "taxation", "treasury", "procurement", "logistics", "supply", "chain", "training", "&", "and",
}
LOCATION_RE = re.compile(
    r"^(remote|hybrid|on-?site|full[- ]time|part[- ]time|contract|freelance|india|usa|uk|"
    r"bengaluru|bangalore|mumbai|delhi|new delhi|ncr|pune|hyderabad|chennai|kolkata|kochi|cochin|gurugram|gurgaon|"
    r"noida|ahmedabad|jaipur|lucknow|patna|ranchi|bhubaneswar|nagpur|indore|bhopal|chandigarh|coimbatore|"
    r"thiruvananthapuram|trivandrum|vizag|visakhapatnam|mysuru|mysore|nashik|surat|vadodara|dehradun|varanasi|"
    r"kottayam|thrissur|mangaluru|mangalore|madurai|guwahati)(\s*,\s*[a-z ]+)?$",
    re.IGNORECASE,
)

CERT_LINE_RE = re.compile(
    r"\b(certified|certification|certificate|certificat|accredited|licen[cs]ed)\b|"
    r"\b(pmp|ccna|ccnp|cissp|cisa|cism|ceh|comptia|itil|prince2|csm|psm|six sigma|aws certified|azure (fundamentals|administrator|developer)|"
    r"az-\d{3}|dp-\d{3}|gcp (associate|professional)|google cloud (certified|associate|professional)|oracle certified|ocjp|scjp|"
    r"red hat certified|rhce|rhcsa|cka|ckad|tensorflow developer|nptel|coursera|udemy|edx)\b",
    re.IGNORECASE,
)


def _clean(s: str) -> str:
    s = BULLET_RE.sub("", (s or "")[:2000])  # names and titles are short; bounds the loops below
    s = re.sub(r"\(\s*~?\d+(?:\.\d+)?\+?\s*(?:yrs?|years?|months?|mos?)\.?\s*\)", " ", s, flags=re.IGNORECASE)
    s = re.sub(r"^(?:teaching|work|role|position|designation|employer|company|organi[sz]ation)\s*:\s*", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\s{2,}", " ", s).strip(" ,;:|-–—")
    # strip parentheses only when unbalanced
    while s.endswith(")") and s.count(")") > s.count("("):
        s = s[:-1].rstrip()
    while s.startswith("(") and s.count("(") > s.count(")"):
        s = s[1:].lstrip()
    if s.count("(") > s.count(")"):
        s = s + ")"
    return s.strip(" ,;:|-–—")


def title_score(s: str) -> float:
    if not s or len(s.split()) > 8 or YEAR_RE.search(s):
        return 0.0
    sc = 0.0
    if TITLE_RE.search(s):
        sc += 1.0
    if TITLE_END_RE.search(s):
        sc += 1.5
    if ORG_STRONG_RE.search(s):
        sc -= 2.0
    return sc


def org_score(s: str) -> float:
    if not s or len(s.split()) > 10 or YEAR_RE.search(s) or LOCATION_RE.match(s):
        return 0.0
    sc = 0.0
    if ORG_STRONG_RE.search(s):
        sc += 2.0
    if ORG_WEAK_RE.search(s):
        sc += 1.0
    if TITLE_END_RE.search(s):
        sc -= 2.0
    return sc


def _is_title(s: str) -> bool:
    return title_score(s) >= 1.0


def _is_org(s: str) -> bool:
    return org_score(s) >= 1.0


def _fragments(text: str) -> list[str]:
    """Split a header line into fragments; keep 'Title - Dept' qualifiers attached."""
    out: list[str] = []
    for piece in STRONG_SPLIT_RE.split(text):
        piece = _clean(piece)
        if not piece:
            continue
        subs = [_clean(x) for x in DASH_SPLIT_RE.split(piece) if _clean(x)]
        i = 0
        while i < len(subs):
            cur = subs[i]
            while (
                i + 1 < len(subs)
                and _is_title(cur)
                and len(subs[i + 1].split()) <= 3
                and (set(re.findall(r"[a-z&]+", subs[i + 1].lower())) <= DEPT_WORDS or re.fullmatch(r"[A-Z]{2,4}", subs[i + 1]))
            ):
                cur = f"{cur} – {subs[i + 1]}"
                i += 1
            out.append(cur)
            i += 1
    return out


def _split_title_company(text: str) -> tuple[str, str]:
    """Return (title, company) from a fragment like 'Senior Engineer at Infosys Ltd'."""
    text = _clean(text)
    if not text:
        return "", ""
    m = re.match(r"^(.*?)\s+(?:at|@)\s+(.+)$", text, re.IGNORECASE)
    if m and _is_title(m.group(1)):
        return _clean(m.group(1)), _fragments(m.group(2))[0] if _fragments(m.group(2)) else ""
    parts = [p for p in _fragments(text) if not LOCATION_RE.match(p)]
    if not parts:
        return "", ""
    ranked_t = sorted(((title_score(p) - org_score(p) * 0.5, -k, p) for k, p in enumerate(parts)), reverse=True)
    title = ranked_t[0][2] if ranked_t[0][0] >= 1.0 else ""
    rest = [p for p in parts if p != title]
    ranked_o = sorted(((org_score(p), -k, p) for k, p in enumerate(rest)), reverse=True)
    company = ranked_o[0][2] if ranked_o and ranked_o[0][0] >= 1.0 else ""
    if not company:
        company = next((p for p in rest if p[:1].isupper() and len(p.split()) <= 6 and title_score(p) < 1.0), "")
    return title, company


# ------------------------------------------------------------- extractors ---
def extract_experience(sections: dict[str, list[str]], all_lines: list[str], nlp=None) -> list[dict]:
    lines = sections.get("experience")
    scope = "section"
    if not lines:
        # No explicit heading: scan non-education/certification lines that carry a date range
        skip = set(sections.get("education", [])) | set(sections.get("certifications", [])) | set(sections.get("projects", []))
        lines = [l for l in all_lines if l not in skip]
        scope = "fallback"
    entries: list[dict] = []
    for i, line in enumerate(lines):
        ranges = find_date_ranges(line)
        if not ranges:
            continue
        r = ranges[0]
        a, b = r["span"]
        rest = _clean(re.sub(r"\(\s*\)|\[\s*\]", " ", line[:a] + " " + line[b:]))
        title, company = _split_title_company(rest)
        # Title/company often sit on the line(s) just above the dates
        for back in (1, 2):
            if (title and company) or i - back < 0:
                break
            prev = lines[i - back]
            if find_date_ranges(prev) or len(prev) > 120:
                break
            t2, c2 = _split_title_company(prev)
            title = title or t2
            company = company or c2
            if not title and _is_title(_clean(prev)):
                title = _clean(prev)
            elif not company and _is_org(_clean(prev)):
                company = _clean(prev)
        company_source = "rules" if company else ""
        if not company and nlp is not None:
            company = ner_company(nlp, rest or line, title)
            company_source = "spacy-ner" if company else ""
        if scope == "fallback" and not (title or company):
            continue  # a bare date range outside an experience section is not an employment entry
        entries.append({
            "title": title[:120],
            "company": company[:160],
            "start": r["start"],
            "end": r["end"],
            "durationMonths": r["months"],
            "dates": r["text"],
            "companySource": company_source,
        })
    # De-duplicate identical entries
    seen, out = set(), []
    for e in entries:
        k = (e["title"].lower(), e["company"].lower(), e["start"])
        if k not in seen:
            seen.add(k)
            out.append(e)
    return out


def extract_education(sections: dict[str, list[str]], all_lines: list[str], line_degrees) -> list[dict]:
    lines = sections.get("education") or all_lines
    out: list[dict] = []
    for i, line in enumerate(lines):
        low = line.lower()
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        degs = line_degrees(line, (low + " " + nxt.lower()))
        if not degs:
            continue
        inst = ""
        for cand in (line, nxt):
            for p in [_clean(x) for x in _fragments(cand)]:
                if EDU_ORG_RE.search(p) and len(p.split()) <= 12:
                    inst = p
                    break
            if inst:
                break
        years = YEAR_RE.findall(line) or YEAR_RE.findall(nxt)
        score_m = SCORE_RE.search(line) or SCORE_RE.search(nxt)
        score = ""
        if score_m:
            score = (score_m.group(1) + " CGPA") if score_m.group(1) else (score_m.group(2) + "%")
        out.append({
            "degreeIds": degs,
            "text": _clean(line)[:200],
            "institution": inst[:160],
            "year": int(years[-1]) if years else None,
            "score": score,
        })
    return out


def extract_certifications(sections: dict[str, list[str]], all_lines: list[str]) -> list[str]:
    found: list[str] = []
    for line in sections.get("certifications", []):
        c = _clean(line)
        if 3 <= len(c) <= 160:
            found.append(c)
    skip = set(sections.get("certifications", [])) | set(sections.get("skills", []))
    for line in all_lines:
        if line in skip:
            continue
        c = _clean(line)
        if c.count(",") >= 3 or re.match(r"(?i)^(skills|technical skills|key skills)\s*:", c):
            continue  # a skills list that happens to mention "six sigma" etc.
        if CERT_LINE_RE.search(c) and len(c) <= 160 and not heading_of(line):
            found.append(c)
    seen, out = set(), []
    for c in found:
        k = c.lower()
        if k not in seen:
            seen.add(k)
            out.append(c)
    return out[:30]


def extract_header_title(sections: dict[str, list[str]]) -> str:
    """Current headline title, e.g. the line under the candidate's name."""
    for line in sections.get("header", [])[1:6]:
        c = _clean(line)
        if c and not re.search(r"[@\d]", c) and _is_title(c):
            return c[:120]
    return ""


_NER_STOP_RE = re.compile(
    r"(?i)\b(skills?|education|experience|certifications?|projects?|summary|b\.?\s?tech|b\.?e\.?|b\.?sc|m\.?sc|"
    r"bachelor|master|engineering|science|management|analysis|design|testing|marketing|research)\b"
)


def ner_company(nlp, text: str, title: str = "") -> str:
    """Use spaCy NER only to fill a missing employer on a dated employment line.
    Measured on eval/dataset.py: en_core_web_sm labels many skills and degree names as ORG,
    so candidates overlapping the skill lexicon, titles or degree vocabulary are rejected."""
    if nlp is None or not nlp.has_pipe("ner") or not text.strip():
        return ""
    from .catalog import get_skill_regexes

    doc = nlp(text[:300])
    for ent in doc.ents:
        if ent.label_ not in ("ORG", "GPE", "FAC"):
            continue
        t = _clean(ent.text.replace("\n", " "))
        if len(t) < 2 or (title and t.lower() in title.lower()) or _is_title(t) or LOCATION_RE.match(t):
            continue
        if _NER_STOP_RE.search(t) or any(rx.fullmatch(" " + t.lower()) or rx.fullmatch(t.lower()) for _, rx in get_skill_regexes()):
            continue
        return t
    return ""


def extract_entities(raw: str, lines: list[str], line_degrees, nlp=None) -> dict:
    sections = split_sections(lines)
    experience = extract_experience(sections, lines, nlp)
    education = extract_education(sections, lines, line_degrees)
    certifications = extract_certifications(sections, lines)

    titles = [e["title"] for e in experience if e["title"]]
    head_title = extract_header_title(sections)
    if head_title and head_title.lower() not in {t.lower() for t in titles}:
        titles.insert(0, head_title)

    rule_orgs = [e["company"] for e in experience if e["company"]] + [e["institution"] for e in education if e["institution"]]
    orgs = list(dict.fromkeys(rule_orgs))

    total_months = 0
    spans = sorted((e["start"], e["end"]) for e in experience)
    # merge overlapping employment spans
    def ym(s):
        if s == "present":
            t = date.today()
            return t.year * 12 + t.month
        y, m = s.split("-")
        return int(y) * 12 + int(m)
    cur = None
    for a, b in spans:
        a, b = ym(a), ym(b)
        if cur is None or a > cur[1]:
            if cur:
                total_months += cur[1] - cur[0]
            cur = [a, b]
        else:
            cur[1] = max(cur[1], b)
    if cur:
        total_months += cur[1] - cur[0]

    return {
        "sections": [k for k in sections if k != "header" and sections[k]],
        "experience": experience,
        "experienceMonths": total_months,
        "education": education,
        "certifications": certifications,
        "jobTitles": list(dict.fromkeys(titles))[:10],
        "organisations": orgs[:20],
        "engine": "rules+spacy-ner" if (nlp is not None and nlp.has_pipe("ner")) else "rules",
    }
