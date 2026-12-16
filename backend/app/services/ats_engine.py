import re
from typing import Optional

from .catalog import get_bundle
from .matcher import skill_match
from .nlp_parser import parse_resume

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

IRREG = {
    "making": "Made", "writing": "Wrote", "building": "Built", "leading": "Led",
    "running": "Ran", "creating": "Created", "handling": "Handled", "testing": "Tested",
    "coordinating": "Coordinated", "preparing": "Prepared", "managing": "Managed",
    "designing": "Designed", "fixing": "Fixed", "developing": "Developed",
    "maintaining": "Maintained", "supporting": "Supported", "analysing": "Analysed",
    "analyzing": "Analyzed", "improving": "Improved", "writting": "Wrote",
}

ACTION_VERBS = [
    "built", "developed", "led", "managed", "designed", "implemented", "created", "improved",
    "reduced", "increased", "automated", "deployed", "launched", "drove", "owned", "delivered",
    "optimized", "optimised", "achieved", "grew", "ran", "spearheaded", "streamlined",
    "negotiated", "mentored", "analysed", "analyzed", "established",
]


def _cap_word(w: str) -> str:
    return w[0].upper() + w[1:] if w else w


def improve_text(text: str) -> dict:
    changes = []
    out_lines = []
    for line in text.split("\n"):
        l = line
        l = re.sub(
            r"\b(i was |i am )?responsible for (\w+ing)\b",
            lambda m: IRREG.get(m.group(2).lower(), _cap_word(re.sub(r"ing$", "ed", m.group(2).lower()))),
            l,
            flags=re.IGNORECASE,
        )
        l = re.sub(r"\b(i was |i am )?responsible for\b", "Led", l, flags=re.IGNORECASE)
        l = re.sub(r"\bmaking the (\w+) better\b", r"improved \1 usability", l, flags=re.IGNORECASE)
        l = re.sub(r"\b(i )?worked on\b", "Developed", l, flags=re.IGNORECASE)
        l = re.sub(r"\b(i )?helped (to )?", "Supported ", l, flags=re.IGNORECASE)
        l = re.sub(r"\bduties included\b", "Delivered", l, flags=re.IGNORECASE)
        l = re.sub(r"^(\s*[-•*]?\s*)i\s+(\w)", lambda m: m.group(1) + m.group(2).upper(), l, flags=re.IGNORECASE)

        def _fix_word(m: re.Match) -> str:
            w = m.group(0)
            fixed = MISSPELL.get(w.lower())
            if not fixed:
                return w
            return _cap_word(fixed) if w[0].isupper() else fixed

        l = re.sub(r"\b\w+\b", _fix_word, l)
        l = re.sub(r" {2,}", " ", l)
        if l != line:
            changes.append({"from": line, "to": l})
        out_lines.append(l)

    return {"text": "\n".join(out_lines), "changes": changes}


def ats_check(text: str, role: Optional[str] = None) -> dict:
    low = text.lower()
    p = parse_resume(text)
    words = p["words"]

    bullets_with_nums = sum(
        1
        for line in text.split("\n")
        if re.search(r"\d", line)
        and re.search(r"(%|\d+\+|₹|\$|cr\b|lakh|users|students|requests|hrs|hours|people|million|\dm\b|\dk\b)", line, re.IGNORECASE)
    )
    verbs = [v for v in ACTION_VERBS if re.search(rf"\b{v}\b", text, re.IGNORECASE)]
    weak = re.findall(r"\b(responsible for|worked on|helped|duties included|making the \w+ better)\b", text, re.IGNORECASE)
    pron = re.findall(r"(?:^|\n)\s*[-•*]?\s*(?:i|my|me)\b|\b(?:i was|i am|i have|my role)\b", text, re.IGNORECASE)
    miss = [w for w in re.findall(r"\b\w+\b", text) if w.lower() in MISSPELL]
    fancy = bool(re.search(r"[│┃■◆★✓✔❖►▪]|\t", text))

    secs = {
        "Summary": r"(summary|objective|profile)",
        "Education": r"(education|academic|qualification)",
        "Experience": r"(experience|employment|work history|internship)",
        "Skills": r"(skills|technical skills|competencies)",
        "Projects / Certifications": r"(projects?|certifications?|achievements)",
    }
    missing_secs = [name for name, rx in secs.items() if not re.search(rx, low)]

    roles = get_bundle()["ROLES"]
    role_obj = next((r for r in roles if r["t"] == role), None) if role else None
    km = skill_match(set(p["skills"]), role_obj["s"]) if role_obj else None

    has_links = bool(re.search(r"linkedin|github|portfolio|behance", low))

    checks = [
        {
            "ok": bool(p["email"] and p["phone"]),
            "w": 10,
            "t": "Contact details",
            "d": f"Found {p['email']} and {p['phone']}."
            if (p["email"] and p["phone"])
            else "Add a professional email and a 10-digit phone number at the top.",
        },
        {
            "ok": True if has_links else "warn",
            "w": 4,
            "t": "Professional links",
            "d": "LinkedIn / GitHub / portfolio link found."
            if has_links
            else "Add a LinkedIn or GitHub/portfolio link.",
        },
        {
            "ok": True if not missing_secs else ("warn" if len(missing_secs) <= 1 else False),
            "w": 14,
            "t": "Standard section headings",
            "d": f"Missing: {', '.join(missing_secs)}. ATS parsers look for these exact headings."
            if missing_secs
            else "All standard sections present.",
        },
        {
            "ok": True if 250 <= words <= 900 else ("warn" if words >= 120 else False),
            "w": 8,
            "t": "Resume length",
            "d": f"{words} words. Aim for 300–800 words (1 page for freshers, max 2 pages for experienced).",
        },
        {
            "ok": True if bullets_with_nums >= 3 else ("warn" if bullets_with_nums >= 1 else False),
            "w": 14,
            "t": "Quantified achievements",
            "d": f"{bullets_with_nums} line(s) with measurable impact. Add numbers: %, ₹, users, time saved.",
        },
        {
            "ok": True if len(verbs) >= 5 else ("warn" if len(verbs) >= 2 else False),
            "w": 10,
            "t": "Action verbs",
            "d": (
                f"Using: {', '.join(verbs[:8])}."
                + (" Use more strong verbs (Built, Led, Automated…)." if len(verbs) < 5 else "")
            )
            if verbs
            else "Start bullets with strong verbs like Built, Led, Automated, Reduced.",
        },
        {
            "ok": True if not weak else "warn",
            "w": 8,
            "t": "Weak / passive phrases",
            "d": f"Found: “{'”, “'.join(dict.fromkeys(w.lower() for w in weak))}”. Replace with results-oriented verbs."
            if weak
            else "No weak phrases detected.",
        },
        {
            "ok": True if not pron else "warn",
            "w": 5,
            "t": "First-person pronouns",
            "d": "Avoid “I / my / me” in a resume — write in implied first person."
            if pron
            else "No first-person pronouns.",
        },
        {
            "ok": len(miss) == 0,
            "w": 10,
            "t": "Spelling mistakes",
            "d": "Possible mistakes: "
            + ", ".join(f"{w} → {MISSPELL[w.lower()]}" for w in dict.fromkeys(miss))
            if miss
            else "No common misspellings found.",
        },
        {
            "ok": True if not fancy else "warn",
            "w": 5,
            "t": "ATS-safe formatting",
            "d": "Special symbols / tabs / table characters found — many ATS cannot read them. Use plain bullets."
            if fancy
            else "Plain, parseable formatting.",
        },
    ]

    if km is not None:
        checks.append({
            "ok": True if km["score"] >= 0.7 else ("warn" if km["score"] >= 0.4 else False),
            "w": 12,
            "t": f"Keywords for “{role}”",
            "d": f"{round(km['score'] * 100)}% of core keywords present.",
            "km": km,
        })

    total = sum(c["w"] for c in checks)
    got = sum(c["w"] if c["ok"] is True else (c["w"] / 2.0 if c["ok"] == "warn" else 0.0) for c in checks)
    return {
        "score": round(got / total * 100) if total else 0,
        "checks": checks,
        "p": p,
        "km": km,
        "improved": improve_text(text),
    }
