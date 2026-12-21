import io
import re
from datetime import date
from typing import Optional

from docx import Document
from pypdf import PdfReader

from ..config import ENABLE_SPACY, SPACY_MODEL
from .catalog import get_degrees_map, get_skill_regexes
from .resume_entities import extract_entities, split_sections

_SPACY_NLP = None
_SPACY_CHECKED = False


def get_spacy_nlp():
    """Lazily load spaCy if installed with an English model; returns None otherwise."""
    global _SPACY_NLP, _SPACY_CHECKED
    if _SPACY_CHECKED:
        return _SPACY_NLP
    _SPACY_CHECKED = True
    if not ENABLE_SPACY:
        return None
    try:
        import spacy  # type: ignore

        try:
            _SPACY_NLP = spacy.load(SPACY_MODEL)
        except Exception:
            _SPACY_NLP = spacy.blank("en")
    except Exception:
        _SPACY_NLP = None
    return _SPACY_NLP


class ResumeFileError(ValueError):
    """A problem with an uploaded file. The message is safe to show to the user."""


# DOCX is a zip: bound the decompressed size so a small upload cannot expand into gigabytes
DOCX_MAX_UNCOMPRESSED = 40 * 1024 * 1024
DOCX_MAX_ENTRIES = 2000
DOCX_MAX_RATIO = 200


def _check_docx_zip(content: bytes) -> None:
    import zipfile

    try:
        zf = zipfile.ZipFile(io.BytesIO(content))
    except zipfile.BadZipFile:
        raise ResumeFileError("This DOCX file is damaged or not a real Word document.") from None
    infos = zf.infolist()
    if len(infos) > DOCX_MAX_ENTRIES:
        raise ResumeFileError("This DOCX file has too many internal parts to process safely.")
    total = sum(i.file_size for i in infos)
    packed = max(1, sum(i.compress_size for i in infos))
    if total > DOCX_MAX_UNCOMPRESSED or total / packed > DOCX_MAX_RATIO:
        raise ResumeFileError("This DOCX file expands to an unsafe size and was rejected.")
    if "word/document.xml" not in {i.filename for i in infos}:
        raise ResumeFileError("This file is not a Word document (no document body found).")


def extract_text_from_file(filename: str, content: bytes) -> str:
    """Extract plain text from a PDF, DOCX or TXT resume.

    Raises ResumeFileError (user-safe message) for encrypted, damaged, oversized or empty
    files. Output is capped at MAX_RESUME_CHARS characters."""
    from .. import config

    ext = (filename.rsplit(".", 1)[-1] if "." in filename else "").lower()
    max_chars = config.MAX_RESUME_CHARS
    if ext == "pdf":
        try:
            reader = PdfReader(io.BytesIO(content))
            if reader.is_encrypted:
                # many "protected" PDFs only restrict editing and open with an empty password
                try:
                    if not reader.decrypt(""):
                        raise ResumeFileError("This PDF is password-protected. Remove the password and upload it again.")
                except ResumeFileError:
                    raise
                except Exception:
                    raise ResumeFileError("This PDF is password-protected. Remove the password and upload it again.") from None
            n = len(reader.pages)
        except ResumeFileError:
            raise
        except Exception:
            raise ResumeFileError("This PDF is damaged or could not be read. Try exporting it again or upload a DOCX.") from None
        if n > config.MAX_PDF_PAGES:
            raise ResumeFileError(f"This PDF has {n} pages. Resumes longer than {config.MAX_PDF_PAGES} pages are not accepted.")
        pages, size = [], 0
        for page in reader.pages:
            try:
                t = page.extract_text() or ""
            except Exception:
                t = ""  # one bad page should not lose the rest
            pages.append(t)
            size += len(t)
            if size > max_chars:
                break
        text = "\n".join(pages)
        if not text.strip():
            raise ResumeFileError("No text found in this PDF. It may be a scanned image; upload a text-based PDF or DOCX.")
    elif ext == "docx":
        _check_docx_zip(content)
        try:
            doc = Document(io.BytesIO(content))
        except Exception:
            raise ResumeFileError("This DOCX file is damaged or could not be read.") from None
        parts = [p.text for p in doc.paragraphs if p.text]
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    parts.append(row_text)
        text = "\n".join(parts)
    else:
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            text = content.decode("latin-1", errors="ignore")
    text = text[:max_chars]
    text = text.replace("\r", "").replace("\x00", "")
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


BENG_RE = re.compile(r"\b(b\.?\s?tech|b\.\s?e\b\.?|bachelor of (engineering|technology))")
MENG_RE = re.compile(r"\b(m\.?\s?tech|m\.\s?e\.|master of (engineering|technology))")

STREAMS = [
    ("btech_eee", re.compile(r"electrical|\beee\b")),
    ("btech_ece", re.compile(r"electronics|\bece\b|e&tc|telecom")),
    ("btech_aids", re.compile(r"artificial intelligence|data science|ai\s*&\s*(ds|ml)|aiml")),
    ("btech_cse", re.compile(r"computer science|\bcse\b|computer engineering")),
    ("btech_it", re.compile(r"information technology|\(it\)|\bit\b")),
    ("btech_mech", re.compile(r"mechanical|\bmech\b|automobile|production")),
    ("btech_civil", re.compile(r"civil")),
    ("btech_chem", re.compile(r"chemical")),
    ("btech_aero", re.compile(r"aeronautic|aerospace")),
]

DEG_TESTS = [
    ("mtech", lambda s: bool(MENG_RE.search(s))),
    ("mca", lambda s: bool(re.search(r"\bmca\b|master of computer applications", s))),
    ("bca", lambda s: bool(re.search(r"\bbca\b|bachelor of computer applications", s))),
    ("msc", lambda s: bool(re.search(r"\bm\.?\s?sc\b|master of science", s))),
    ("bsc_nursing", lambda s: bool(re.search(r"\bb\.?\s?sc\b.{0,25}nursing|\bgnm\b", s))),
    ("bsc_agri", lambda s: bool(re.search(r"\bb\.?\s?sc\b.{0,25}(agri|horti)", s))),
    ("bsc_cs", lambda s: bool(re.search(r"\bb\.?\s?sc\b.{0,25}(computer|information tech|\bit\b)", s))),
    ("bsc", lambda s: bool(re.search(r"\bb\.?\s?sc\b|bachelor of science", s)) and not bool(re.search(r"nursing|agri|horti|computer|information tech|\bit\b", s))),
    ("mbbs", lambda s: bool(re.search(r"\bmbbs\b", s))),
    ("bds", lambda s: bool(re.search(r"\bbds\b", s))),
    ("md", lambda s: bool(re.search(r"\b(md|m\.d\.|ms)\b.{0,15}(medicine|surgery|paediatric|pediatric|ortho|gynae)|doctor of medicine", s))),
    ("bpharm", lambda s: bool(re.search(r"\bb\.?\s?pharm", s))),
    ("dpharm", lambda s: bool(re.search(r"\bd\.?\s?pharm", s))),
    ("bpt", lambda s: bool(re.search(r"\bbpt\b|physiotherapy", s))),
    ("mcom", lambda s: bool(re.search(r"\bm\.?\s?com\b|master of commerce", s))),
    ("bcom", lambda s: bool(re.search(r"\bb\.?\s?com\b|bachelor of commerce", s))),
    ("mba", lambda s: bool(re.search(r"\bmba\b|\bpgdm\b|master of business administration", s))),
    ("bba", lambda s: bool(re.search(r"\bbba\b|\bbms\b(?!\s+(college|institute|school))|bachelor of business", s))),
    ("ma", lambda s: bool(re.search(r"\bm\.a\.?(?=[\s,(]|$)|\bma\s+(in\s+)?(english|economics|history|psychology|political|sociology|hindi|public|education)|master of arts", s))),
    ("ba", lambda s: bool(re.search(r"\bb\.a\.?(?=[\s,(]|$)|\bba\s+(in\s+)?(english|economics|history|psychology|political|sociology|hindi|hons|llb|journalism)|bachelor of arts", s))),
    ("bjmc", lambda s: bool(re.search(r"bjmc|mass communication", s))),
    ("bdes", lambda s: bool(re.search(r"\bb\.?\s?des\b|bachelor of design", s))),
    ("barch", lambda s: bool(re.search(r"\bb\.?\s?arch\b|bachelor of architecture", s))),
    ("bhm", lambda s: bool(re.search(r"\bbhm\b|hotel management", s))),
    ("llb", lambda s: bool(re.search(r"\bllb\b|ll\.b|bachelor of laws", s))),
    ("llm", lambda s: bool(re.search(r"\bllm\b|ll\.m|master of laws", s))),
    ("bed", lambda s: bool(re.search(r"\bb\.\s?ed\b|bachelor of education", s))),
    ("deled", lambda s: bool(re.search(r"d\.\s?el\.\s?ed|\bdeled\b|\bd\.ed\b", s))),
    ("ca", lambda s: bool(re.search(r"chartered accountant|\bca\s*(final|inter|qualified)|^ca\b|\(ca\)", s))),
    ("cs", lambda s: bool(re.search(r"company secretary", s))),
    ("cma", lambda s: bool(re.search(r"\bcma\b|icwa|cost (and|&) management", s))),
    ("phd", lambda s: bool(re.search(r"\bph\.?\s?d\b|doctor of philosophy", s))),
    ("diploma_eng", lambda s: bool(re.search(r"(diploma|polytechnic).{0,40}(engineering|mechanical|civil|electrical|electronics|computer)|polytechnic", s))),
    ("iti", lambda s: bool(re.search(r"\biti\b|industrial training institute", s))),
    ("10th", lambda s: bool(re.search(r"\b(10th|sslc|matriculation|class 10)\b", s))),
]

MONTHS = {
    "jan": 0, "feb": 1, "mar": 2, "apr": 3, "may": 4, "jun": 5,
    "jul": 6, "aug": 7, "sep": 8, "oct": 9, "nov": 10, "dec": 11,
}

RANGE_RE = re.compile(
    r"(?:(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*)?"
    r"((?:19|20)\d{2})\s*(?:-|–|—|to)\s*"
    r"(?:(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*)?"
    r"((?:19|20)\d{2}|present|current|now|till date|date)",
    re.IGNORECASE,
)


def line_degrees(line: str, ctx: str) -> list[str]:
    out: list[str] = []
    if BENG_RE.search(line) and not MENG_RE.search(line):
        st = next((sid for sid, rx in STREAMS if rx.search(line)), None) or next(
            (sid for sid, rx in STREAMS if rx.search(ctx)), None
        )
        out.append(st or "eng_generic")
    for deg_id, test in DEG_TESTS:
        if test(line):
            out.append(deg_id)
    if re.search(r"\b(12th|xii|hsc|higher secondary|intermediate|class 12|puc|senior secondary)\b", line):
        if re.search(r"pcm|pcb|science", line):
            out.append("12th_sci")
        elif "commerce" in line:
            out.append("12th_com")
        elif re.search(r"arts|humanities", line):
            out.append("12th_arts")
        else:
            out.append("12th_any")
    return out


def detect_years(lines: list[str]) -> float:
    explicit = 0.0
    for line in lines:
        s = line.lower()
        m = re.search(
            r"(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years|yrs)(?:\s+of)?(?:\s+[a-z&]+){0,3}?\s+(?:experience|exp)\b",
            s,
        ) or re.search(r"experience\s*[:\-]\s*(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years|yrs)", s)
        if m:
            explicit = max(explicit, float(m.group(1)))
    if explicit:
        return explicit

    today = date.today()
    now_m = today.year * 12 + (today.month - 1)
    sec = "none"
    intervals: list[tuple[int, int]] = []
    for line in lines:
        s = line.lower().strip()
        if len(s) < 40 and re.match(
            r"^(education|academic|qualification|certifications?|projects?|skills|summary|profile|executive profile|professional summary|achievements|languages|personal)",
            s,
        ):
            sec = "other"
            continue
        if len(s) < 40 and re.match(
            r"^(experience|work experience|professional experience|employment|work history|internships?|career history)",
            s,
        ):
            sec = "exp"
            continue
        if sec == "other" or line_degrees(s, s):
            continue
        for m in RANGE_RE.finditer(s):
            m1, y1, m2, y2 = m.group(1), m.group(2), m.group(3), m.group(4)
            start = int(y1) * 12 + (MONTHS[m1[:3].lower()] if m1 else 0)
            if y2[0].isdigit():
                end = int(y2) * 12 + (MONTHS[m2[:3].lower()] if m2 else 0)
            else:
                end = now_m
            if end > start:
                intervals.append((start, end))

    intervals.sort(key=lambda x: x[0])
    total = 0
    cur: Optional[list[int]] = None
    for a, b in intervals:
        if cur is None or a > cur[1]:
            if cur is not None:
                total += cur[1] - cur[0]
            cur = [a, b]
        else:
            cur[1] = max(cur[1], b)
    if cur is not None:
        total += cur[1] - cur[0]
    return round(total / 12.0, 1)


def detect_age(raw: str) -> Optional[int]:
    s = raw.lower()
    m = re.search(r"\bage\s*[:\-]?\s*(\d{2})\b", s)
    if m:
        return int(m.group(1))
    m = re.search(r"(?:dob|d\.o\.b\.?|date of birth)\s*[:\-]?\s*(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})", s)
    if m:
        day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            b = date(year, month, day)
            n = date.today()
            age = n.year - b.year - ((n.month, n.day) < (b.month, b.day))
            return age
        except ValueError:
            return None
    return None


def cand_level(years: float, exec_flag: bool = False) -> int:
    if years < 2:
        lv = 1
    elif years < 5:
        lv = 2
    elif years < 8:
        lv = 3
    elif years < 12:
        lv = 4
    elif years < 16:
        lv = 5
    else:
        lv = 6
    if exec_flag and years >= 12:
        lv = max(lv, 6)
    return lv


_R_LANG_RE = re.compile(r"(?:^|[,|/:•;(]\s*|\band\s+)R(?=\s*(?:[,|/•;)]|$|\s+(?:programming|language|studio)\b))", re.MULTILINE)


def extract_skills(raw: str, sections: dict[str, list[str]]) -> list[str]:
    """Lexicon skill extraction with two precision fixes:
    1. Lines naming a qualification are ignored (degree names such as "Electronics &
       Communication Engineering" or "B.Sc Mathematics" are not skills).
    2. A skill whose every match lies inside a longer matched skill is dropped
       ("research" inside "market research", "legal research").
    """
    # Only lines that actually name a qualification are skipped; whole sections are not,
    # because skill lists without a heading often follow the education block.
    body = "\n".join(l for l in raw.split("\n") if not line_degrees(l.lower(), l.lower()))
    low = body.lower()
    spans: dict[str, list[tuple[int, int]]] = {}
    for key, rx in get_skill_regexes():
        found = []
        for m in rx.finditer(low):
            a, b = m.span()
            if a < b and not low[a].isalnum() and low[a] not in "+#":
                a += 1  # the pattern consumes one boundary character
            found.append((a, b))
        if found:
            spans[key] = found
    all_spans = [(k, a, b) for k, lst in spans.items() for a, b in lst]
    skills = []
    for key, lst in spans.items():
        covered = all(
            any(k2 != key and a2 <= a and b <= b2 and (b2 - a2) > (b - a) for k2, a2, b2 in all_spans)
            for a, b in lst
        )
        if not covered:
            skills.append(key)
    if "r" not in skills and _R_LANG_RE.search(body):
        skills.append("r")
    return skills


def parse_resume(text: str) -> dict:
    raw = text.replace("\r", "")
    lines = [l.strip() for l in raw.split("\n") if l.strip()]
    low = raw.lower()
    deg_map = get_degrees_map()

    degrees_seen: list[str] = []
    seen_set: set[str] = set()
    for i, line in enumerate(lines):
        ctx = (line + " " + (lines[i + 1] if i + 1 < len(lines) else "")).lower()
        for d in line_degrees(line.lower(), ctx):
            if d not in seen_set:
                seen_set.add(d)
                degrees_seen.append(d)

    sections = split_sections(lines)
    skills = extract_skills(raw, sections)

    name = next(
        (l for l in lines if not re.search(r"[@\d:|]", l) and len(l) < 40 and len(l.split()) <= 4),
        "Candidate",
    )

    nlp = get_spacy_nlp()
    nlp_engine = "regex+lexicon"
    if nlp is not None:
        nlp_engine = "spacy+" + ("ner" if nlp.has_pipe("ner") else "blank")
        if name == "Candidate" and nlp.has_pipe("ner"):
            doc = nlp(raw[:1000])
            persons = [ent.text.strip() for ent in doc.ents if ent.label_ == "PERSON"]
            if persons:
                name = persons[0][:40]

    email_m = re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", raw)
    phone_m = re.search(r"(\+91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}", raw)
    cat_m = re.search(r"(?:category|caste)\s*[:\-]?\s*(general|gen|obc|sc|st|ews)\b", low)
    if not cat_m:
        # bare token between separators in the header block, e.g. "DOB 05.11.1999 | OBC | mail"
        head = "\n".join(lines[:8]).lower()
        cat_m = re.search(r"(?:^|[|,;•·]|\s{2,})\s*(obc|sc|st|ews)(?:\s*\(?ncl\)?)?\s*(?=[|,;•·]|\s{2,}|$)", head, re.MULTILINE)
    cat_map = {"gen": "General", "general": "General", "obc": "OBC", "sc": "SC", "st": "ST", "ews": "EWS"}

    details = extract_entities(raw, lines, line_degrees, nlp)

    # Experience: prefer the merged duration of dated employment entries; fall back to the
    # legacy detector (explicit "N years of experience" statement or any date ranges).
    legacy_years = detect_years(lines)
    entry_years = round(details["experienceMonths"] / 12.0, 1)
    years = entry_years if details["experience"] and entry_years > 0 else legacy_years
    details["yearsSource"] = "employment-dates" if years == entry_years and details["experience"] else "stated-or-legacy"
    exec_flag = bool(re.search(r"\b(chief|ceo|coo|cfo|cto|managing director|vice president|general manager)\b", low))
    level = max([0.0] + [float(deg_map.get(d, {}).get("level", 0)) for d in degrees_seen])

    out = {
        "name": name,
        "email": email_m.group(0) if email_m else "",
        "phone": phone_m.group(0) if phone_m else "",
        "skills": skills,
        "degrees": degrees_seen,
        "level": level,
        "years": years,
        "age": detect_age(raw),
        "category": cat_map[cat_m.group(1)] if cat_m else "General",
        "pwd": bool(re.search(r"\b(pwd|pwbd|differently abled|person with disability)\b", low)),
        "exec": exec_flag,
        "words": len(raw.split()),
        "seniority": cand_level(years, exec_flag),
        "nlpEngine": nlp_engine,
        "details": details,
    }
    from .resume_quality import build_quality  # local import: resume_quality imports resume_entities
    details["quality"] = build_quality(raw, out)
    return out
