import re
from typing import Optional

from .catalog import get_bundle
from .matcher import skill_match
from .nlp_parser import MAX_RESUME_LINES, line_degrees, parse_resume
from .resume_entities import heading_of, split_sections

MISSPELL = {
    "recieve": "receive", "acheive": "achieve", "acheived": "achieved", "managment": "management",
    "responsibilty": "responsibility", "experiance": "experience", "expirience": "experience",
    "sucessful": "successful", "succesful": "successful", "enviroment": "environment",
    "devlopment": "development", "developement": "development", "knowlege": "knowledge",
    "profesional": "professional", "comunication": "communication", "analysys": "analysis",
    "seperate": "separate", "occured": "occurred", "untill": "until", "teh": "the",
    "adress": "address", "begining": "beginning", "definately": "definitely",
    "goverment": "government", "independant": "independent", "maintainance": "maintenance",
    "neccessary": "necessary", "oppurtunity": "opportunity", "recomend": "recommend",
    "techincal": "technical", "proficent": "proficient", "databse": "database",
    "pyhton": "python", "javascipt": "javascript", "leadeship": "leadership",
    "accomplised": "accomplished",
}

# Past tense of the -ing verbs the auto-fix may rewrite. Only listed verbs are changed: guessing the
# form of an unknown word is how "driving" once became "Drived".
_IRREGULAR = {
    "bringing": "brought", "building": "built", "buying": "bought", "choosing": "chose", "cutting": "cut",
    "dealing": "dealt", "doing": "did", "drawing": "drew", "driving": "drove", "finding": "found", "giving": "gave",
    "growing": "grew", "holding": "held", "keeping": "kept", "leading": "led", "making": "made", "meeting": "met",
    "overseeing": "oversaw", "rebuilding": "rebuilt", "rewriting": "rewrote", "running": "ran", "seeking": "sought",
    "selling": "sold", "sending": "sent", "setting": "set", "speaking": "spoke", "spending": "spent", "taking": "took",
    "teaching": "taught", "troubleshooting": "troubleshot", "undertaking": "undertook", "winning": "won", "writing": "wrote",
}
_REGULAR = set("""
administering allocating analysing analyzing answering applying approving arranging assembling assessing assisting
attending automating calculating carrying checking collecting compiling completing conducting configuring controlling
converting coordinating counselling creating debugging delivering demonstrating deploying designing developing diagnosing
directing documenting enforcing ensuring establishing estimating evaluating examining executing expanding facilitating
fixing formulating gathering generating guiding handling helping identifying implementing improving increasing initiating
inspecting installing integrating introducing investigating launching liaising maintaining managing measuring mentoring
migrating modernising modernizing motivating negotiating onboarding optimising optimizing organising organizing owning
performing preparing presenting producing promoting providing publishing receiving reconciling redesigning reducing
refactoring registering removing repairing replacing resolving responding reviewing selecting serving simplifying solving
sorting standardising standardizing streamlining submitting supervising supporting transforming translating transporting
updating upgrading using utilising utilizing validating verifying
""".split())
# Often a noun or adjective ("training materials", "building maintenance"): a verb only before one of
# the words in _DETERMINER_RE ("training 5 interns", "building the API")
_AMBIGUOUS = {
    "building", "meeting", "accounting", "auditing", "cleaning", "coaching", "editing", "hiring", "monitoring", "operating",
    "planning", "processing", "programming", "recording", "recruiting", "reporting", "researching", "scheduling", "testing",
    "tracking", "training",
}
_DETERMINER_RE = re.compile(r"(?:the|a|an|all|new|our|their|its|multiple|various|several|over|\d[\d,]*\+?)\b", re.IGNORECASE)

ACTION_VERBS = """
achieved administered analysed analyzed arranged automated built coached completed conducted configured coordinated created
cut delivered deployed designed developed directed drove established evaluated executed expanded fixed generated grew
handled implemented improved increased installed integrated introduced investigated launched led maintained managed mentored
migrated monitored negotiated operated optimised optimized organised organized oversaw owned performed planned prepared
presented produced ran redesigned reduced refactored resolved restructured reviewed saved scaled secured shipped simplified
sold spearheaded streamlined supervised supported taught tested trained transformed treated upgraded won wrote
""".split()


def _cap_word(w: str) -> str:
    return w[0].upper() + w[1:] if w else w


def _past(gerund: str) -> str:
    if gerund in _IRREGULAR:
        return _IRREGULAR[gerund]
    stem = gerund[:-3]
    return stem[:-1] + "ied" if stem.endswith("y") and stem[-2] not in "aeiou" else stem + "ed"


def _verb_past(gerund: str, following: str) -> Optional[str]:
    """Past tense of an -ing word that is clearly a verb with an object, else None."""
    g = gerund.lower()
    if not re.match(r"\s+(?!(?:and|or|of|for|in|at|on|as|with|by)\b)\w", following):
        return None
    if g in _AMBIGUOUS and not _DETERMINER_RE.match(following.lstrip()):
        return None
    return _past(g) if g in _IRREGULAR or g in _REGULAR or g in _AMBIGUOUS else None


_AND_ING_RE = re.compile(r"(,\s*(?:and\s+)?|\s(?:and|&)\s+)([a-z]+ing)\b", re.IGNORECASE)


def _coordinated(rest: str) -> Optional[str]:
    """Give the later verbs of a list the same tense: "bugs and making reports" -> "bugs and made
    reports". None when it is unclear whether one of them is a verb or a noun."""
    found = list(_AND_ING_RE.finditer(rest))
    last_and = max((m.start() for m in found if re.search(r"and|&", m.group(1), re.IGNORECASE)), default=-1)
    out, pos = [], 0
    for m in found:
        if m.start() > last_and:
            break  # ", ensuring quality" is correct after a past-tense verb
        after = rest[m.end():]
        past = _verb_past(m.group(2), after)
        if past is None:
            if re.match(r"\s*(?:$|[.,;:)]|(?:and|or|&)\s)", after):
                continue  # a noun in a list: "inventory, billing and reporting"
            return None
        out.append(rest[pos:m.start()] + m.group(1) + past)
        pos = m.end()
    return "".join(out) + rest[pos:]


_DUTY_RE = re.compile(r"(?:i(?:\s+was|\s+am|'m)\s+|was\s+)?responsible\s+for\s+(?=\w)", re.IGNORECASE)
_DUTIES_LIST_RE = re.compile(r"(?:my\s+)?(?:duties|responsibilities)\s+includ(?:ed?|ing)\s+(?=\w)", re.IGNORECASE)
_WORKED_ON_RE = re.compile(
    r"(?:i\s+)?worked\s+on\s+(?!(?:and|my|his|her|their|our|site|call|contract|commission|rotation(?:al)?|public|alternate|weekends?"
    r"|holidays?|(?:night|day|morning|evening)s?|shifts?|(?:mon|tues|wednes|thurs|fri|satur|sun)days?)\b)(?=\w)", re.IGNORECASE)
_HELPED_RE = re.compile(
    r"helped\s+(?=(?:the|our|a|an)\s+[\w-]+\s*[.;]?\s*$|(?:(?:the|our|a|an)\s+)?(?!(?:to|out|with|in|me|us)\b)[\w-]+\s+(?:with|in|during|through)\s)",
    re.IGNORECASE)
_I_VERB_RE = re.compile(r"i\s+([a-z]+)\b", re.IGNORECASE)
_PAST_FORMS = set(_IRREGULAR.values())
_WORD_RE = re.compile(r"\S{1,64}@\S{0,255}|https?://\S+|www\.\S+|\w+")
_CLAUSE_RE = re.compile(r"^([-•*▪●–]?\s*)(.*)$", re.DOTALL)


def _improve_clause(clause: str) -> str:
    """Rewrite one clause, only when the result is certain to be correct English with the same
    meaning. Anything else is returned unchanged: the ATS report still points it out."""
    m = _DUTY_RE.match(clause) or _DUTIES_LIST_RE.match(clause)
    if m:
        rest = re.sub(r"\bmaking the (\w+) better\b", r"improving the \1", clause[m.end():], flags=re.IGNORECASE)
        ing = re.match(r"[a-z]+ing\b", rest, re.IGNORECASE)
        if ing:
            tail = rest[ing.end():]
            joined = re.match(r"\s+(?:and|&)\s+([a-z]+ing)\b", tail, re.IGNORECASE)  # "designing and developing APIs"
            g = ing.group(0).lower()
            if joined and g not in _AMBIGUOUS and (g in _IRREGULAR or g in _REGULAR) and _verb_past(joined.group(1), tail[joined.end():]):
                past = _past(g)
            else:
                past = _verb_past(g, tail)
            tail = _coordinated(tail) if past else None
            return _cap_word(past) + tail if tail is not None else clause
        if m.re is _DUTY_RE:
            tail = _coordinated(rest)
            return "Managed " + tail if tail is not None else clause
        return clause
    m = _I_VERB_RE.match(clause)
    if m and (m.group(1).lower() in _PAST_FORMS or re.search(r"[a-z]{2}ed$", m.group(1).lower())) and m.group(1).lower() != "need":
        clause = _cap_word(clause[m.start(1):])  # "I led a team" -> "Led a team"; "I am / I have" stay
    m = _WORKED_ON_RE.match(clause)
    if m and not re.search(r"\b(?:basis|shifts?)\b", clause, re.IGNORECASE):
        return "Contributed to " + clause[m.end():]
    m = _HELPED_RE.match(clause)
    return "Supported " + clause[m.end():] if m else clause


def _fix_word(m: re.Match) -> str:
    w = m.group(0)
    fixed = MISSPELL.get(w.lower())  # e-mail addresses and links match as a whole, so never change
    return w if not fixed else _cap_word(fixed) if w[0].isupper() else fixed


MAX_LINE = 1000  # longer than any resume bullet; keeps the work per line small


def improve_text(text: str) -> dict:
    changes = []
    out_lines = []
    for line in text.split("\n"):
        body = line.lstrip()
        if not body or len(body) > MAX_LINE:
            out_lines.append(line)
            continue
        bullet, content = _CLAUSE_RE.match(body).groups()
        # clauses end at ". " or "; "; the separators are kept as they are
        parts = re.split(r"((?<=[.;])\s+)", content)
        content = "".join(p if i % 2 else _improve_clause(p) for i, p in enumerate(parts))
        l = line[:len(line) - len(body)] + bullet + _WORD_RE.sub(_fix_word, content)
        if l != line:
            changes.append({"from": line, "to": l})
        out_lines.append(l)

    return {"text": "\n".join(out_lines), "changes": changes}


# ---- ATS score ----------------------------------------------------------------------------------
# What an applicant tracking system does with a resume: split it into sections, read contact details
# and jobs out of them, then compare the words with the vacancy. So every check looks at what the
# parser could actually read; a word that merely appears somewhere in the text earns nothing.
# Points: 60 for the document, 40 for the keywords of the target role. Without a role the document
# points alone are scaled to 100.
KEYWORD_WEIGHT = 40
KEYWORD_TARGET = 0.8  # this share of a role's core keywords already earns every keyword point

_LINK_RE = re.compile(
    r"\b(?:linkedin|github|gitlab|behance|dribbble|kaggle|medium|leetcode|hackerrank)\.(?:com|net)/\w|https?://\w|(?<![@\w.])www\.\w"
    r"|\bportfolio\s*[:\-]\s*\w[\w-]*\.\w", re.IGNORECASE)
_NUM = r"\d[\d,.]{0,14}\+?"
_RESULT_RE = re.compile(
    rf"(?:₹|\$|€|£|\brs\.?|\binr)\s?\d|{_NUM}\s?(?:%|x\b|k\b|m\b|bn\b|mn\b|cr\b|crores?\b|lakhs?\b|lpa\b|million\b|billion\b)|\d\+|\bteam of (?:over )?\d"
    rf"|{_NUM}\s(?:[a-z][a-z/-]{{0,20}}\s){{0,2}}(?:users|students|pupils|customers|clients|people|members|employees|staff|interns|engineers|developers|accountants"
    r"|nurses|patients|beds|requests|hrs|hours|days|minutes|weeks|stores|shops|outlets|plants|sites|branches|cities|countries|projects|products|features|apis"
    r"|services|reports|dashboards|models|records|orders|tickets|calls|invoices|accounts|vendors|suppliers|vehicles|machines|servers|events|classes|cases|teams)\b",
    re.IGNORECASE)
_MARKS_RE = re.compile(r"\b(?:cgpa|sgpa|gpa|cpi|marks|aggregate|percentile)\b", re.IGNORECASE)
_VERB_RE = re.compile(r"\b(?:" + "|".join(ACTION_VERBS) + r")\b", re.IGNORECASE)
_WEAK_RE = re.compile(r"\b(responsible for|worked on|helped|duties included|making the \w+ better)\b", re.IGNORECASE)
_PRONOUN_RE = re.compile(r"^[ \t]*(?:[-•*][ \t]*)?(?:i|my|me)\b|\b(?:i was|i am|i have|my role)\b", re.IGNORECASE | re.MULTILINE)
_SYMBOL_RE = re.compile(r"[│┃■◆★✓✔❖►▪]|\t")
_HEAD = r"(?:EXPERIENCE|EDUCATION|SKILLS|PROJECTS|CERTIFICATIONS?|SUMMARY|PROFILE|OBJECTIVE|ACHIEVEMENTS|LANGUAGES|INTERNSHIPS?)"
_GLUED_HEADING_RE = re.compile(rf"\S\s+{_HEAD}\s*$|^\s*{_HEAD}\s+(?![:\-–—&|/])\S")

# (name shown, parser sections that satisfy it, share of the section points)
_SECTIONS = (("Experience", ("experience",), 0.25), ("Education", ("education",), 0.25), ("Skills", ("skills",), 0.25),
             ("Summary", ("summary",), 0.125), ("Projects / Certifications", ("projects", "certifications"), 0.125))


def _check(weight: int, title: str, points: float, detail: str, ok=None) -> dict:
    """ok: True | "warn" | False, taken from the points (0..1) unless given."""
    points = max(0.0, min(1.0, points))
    return {"ok": (True if points >= 0.999 else "warn" if points > 0 else False) if ok is None else ok,
            "w": weight, "t": title, "d": detail, "pts": round(points, 2)}


def _achievement_lines(sections: dict[str, list[str]]) -> list[str]:
    """Sentences about work: not contact details, qualifications, exam marks or skill lists."""
    keys = [k for k in ("experience", "projects", "summary", "other") if sections.get(k)]
    if "experience" not in keys and "projects" not in keys:
        keys.append("header")  # no headings at all: everything is in here
    return [l for k in keys for l in sections.get(k, [])
            if 4 <= len(l.split()) and len(l) <= MAX_LINE and "@" not in l and not _MARKS_RE.search(l) and not line_degrees(l, l.lower())]


def _action_verbs(lines: list[str]) -> list[str]:
    found: dict[str, None] = {}
    for l in lines:
        hits = [m.group(0) for m in _VERB_RE.finditer(l) if m.group(0) != "LED" or l.isupper()]  # LED lights
        if len(hits) * 2 <= len(l.split()):  # a bare list of verbs is not a description of work
            found.update(dict.fromkeys(h.lower() for h in hits))
    return list(found)


def _sections_check(sections: dict, fresher: bool) -> dict:
    missing, points = [], 0.0
    for name, keys, share in _SECTIONS:
        if any(sections.get(k) for k in keys) or (name == "Experience" and fresher and sections.get("projects")):
            points += share
        else:
            missing.append(name)
    return _check(14, "Standard section headings", points,
                  f"Not found: {', '.join(missing)}. Put each heading on a line of its own, with its content below." if missing
                  else "All standard sections present.")


def _history_check(p: dict, sections: dict) -> dict:
    title = "Readable job history"
    jobs = p["details"].get("experience") or []
    good = [j for j in jobs if j["title"] and j["company"] and "@" not in j["title"] and not heading_of(j["company"])]
    if jobs:
        n = f"{len(good)} of {len(jobs)} job{'s' if len(jobs) != 1 else ''}"
        return _check(8, title, len(good) / len(jobs) if good else 0.25,
                      f"Job title, employer and dates were read for {n}."
                      + ("" if len(good) == len(jobs) else " Write each as: Job title, Employer, Jan 2022 - Present."))
    if not sections.get("experience") and any(e.get("year") for e in p["details"].get("education") or []):
        return _check(8, title, 1.0 if sections.get("projects") else 0.5,
                      "No jobs listed; your education dates were read." + ("" if sections.get("projects") else " Add projects or internships."))
    return _check(8, title, 0.0, "No job with a title, employer and dates could be read. Write each as: Job title, Employer, Jan 2022 - Present.")


def _length_check(text: str, words: int) -> dict:
    aim = "Aim for 300–800 words (1 page for freshers, max 2 pages for experienced)."
    if words >= 100 and len({w.lower() for w in text.split()}) < words * 0.25:
        return _check(4, "Resume length", 0.0, f"{words} words, but mostly the same ones repeated. {aim}")
    points = min(1.0, words / 250) if words <= 900 else 0.5 if words <= 1200 else 0.25
    return _check(4, "Resume length", points, f"{words} words. {aim}", ok=None if words >= 120 else False)


def _layout_check(text: str) -> dict:
    title = "ATS-safe formatting"
    glued = [l.strip() for l in text.split("\n") if len(l) <= 200 and _GLUED_HEADING_RE.search(l) and re.search(r"[a-z0-9]", l)]
    if len(glued) >= 2:
        return _check(3, title, 0.0, f"Headings are mixed into other lines (“{glued[0][:50]}”). This usually means two columns or "
                                     "a table: an ATS reads straight across and scrambles them. Use one column.")
    if _SYMBOL_RE.search(text):
        return _check(3, title, 0.5, "Special symbols / tabs / table characters found — many ATS cannot read them. Use plain bullets.")
    return _check(3, title, 1.0, "Plain, parseable formatting.")


def ats_check(text: str, role: Optional[str] = None) -> dict:
    p = parse_resume(text)
    lines = [l.strip() for l in text.replace("\r", "").split("\n")[:MAX_RESUME_LINES] if l.strip()]
    sections = {k: v for k, v in split_sections(lines).items() if v}
    work = _achievement_lines(sections)
    results = sum(1 for l in work if _RESULT_RE.search(l))
    verbs = _action_verbs(work)
    weak = list(dict.fromkeys(w.lower() for w in _WEAK_RE.findall(text)))
    pronouns = len(_PRONOUN_RE.findall(text))
    miss = list(dict.fromkeys(w for w in re.findall(r"\b\w+\b", text) if w.lower() in MISSPELL))
    links = bool(_LINK_RE.search(text))
    contact = [n for n, v in (("a professional email", p["email"]), ("a 10-digit phone number", p["phone"])) if not v]

    checks = [
        _check(8, "Contact details", 1 - len(contact) / 2,
               f"Add {' and '.join(contact)} at the top, in the page itself." if contact else f"Found {p['email']} and {p['phone']}."),
        _check(2, "Professional links", 1.0 if links else 0.0,
               "LinkedIn / GitHub / portfolio link found." if links
               else "Add the full address of your LinkedIn, GitHub or portfolio page (linkedin.com/in/your-name).", ok=True if links else "warn"),
        _sections_check(sections, fresher=not p["years"]),
        _history_check(p, sections),
        _length_check(text, p["words"]),
        _check(7, "Quantified achievements", results / 3,
               f"{results} line(s) about your work show a measurable result. "
               + ("Good." if results >= 3 else "Add numbers: %, ₹, users, time saved. Exam marks do not count.")),
        _check(6, "Action verbs", len(verbs) / 5,
               (f"Using: {', '.join(verbs[:8])}." + (" Use more strong verbs (Built, Led, Automated…)." if len(verbs) < 5 else "")) if verbs
               else "Start bullets with strong verbs like Built, Led, Automated, Reduced."),
        _check(3, "Weak / passive phrases", 1 - 0.25 * len(weak),
               f"Found: “{'”, “'.join(weak)}”. Replace with results-oriented verbs." if weak else "No weak phrases detected."),
        _check(2, "First-person pronouns", 1 - 0.25 * pronouns,
               "Avoid “I / my / me” in a resume — write in implied first person." if pronouns else "No first-person pronouns.",
               ok="warn" if pronouns else True),
        _check(3, "Spelling mistakes", 1 - 0.34 * len(miss),
               "Possible mistakes: " + ", ".join(f"{w} → {MISSPELL[w.lower()]}" for w in miss[:10]) if miss
               else "No common misspellings found.", ok=not miss),
        _layout_check(text),
    ]

    role_obj = next((r for r in get_bundle()["ROLES"] if r["t"] == role), None) if role else None
    km = skill_match(set(p["skills"]), role_obj["s"]) if role_obj else None
    if km is not None:
        gone = [d["s"] for d in km["detail"] if d["st"] != "have"]
        check = _check(KEYWORD_WEIGHT, f"Keywords for “{role}”", km["score"] / KEYWORD_TARGET,
                       f"{round(km['score'] * 100)}% of core keywords present."
                       + (f" Add the ones you really have: {', '.join(gone[:6])}." if gone else ""),
                       ok=True if km["score"] >= 0.7 else "warn" if km["score"] >= 0.4 else False)
        checks.append({**check, "km": km})
    elif role:
        checks.append(_check(0, "Target role", 0.0, f"There is no keyword list for “{role}”, so the score covers the document only.", ok="warn"))

    total = sum(c["w"] for c in checks)
    return {
        "score": round(100 * sum(c["w"] * c["pts"] for c in checks) / total),
        "checks": checks,
        "p": p,
        "km": km,
        "improved": improve_text(text),
    }
