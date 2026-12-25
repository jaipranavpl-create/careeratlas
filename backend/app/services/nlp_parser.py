import io
import re
from datetime import date
from typing import Optional

from docx import Document
from docx.text.paragraph import Paragraph
from pypdf import PdfReader

from ..config import ENABLE_SPACY, SPACY_MODEL
from .catalog import get_degrees_map, get_skill_regexes
from .resume_entities import LOCATION_RE, TITLE_END_RE, extract_entities, heading_of, split_sections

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


def _docx_blocks(container) -> list[str]:
    """Paragraphs and tables in the order they appear on the page (a job laid out in a table must
    stay under its own heading)."""
    out: list[str] = []
    for block in container.iter_inner_content():
        if isinstance(block, Paragraph):
            out.append(block.text)
            continue
        for row in block.rows:
            cells = [c.text.strip() for c in dict.fromkeys(row.cells) if c.text.strip()]  # a merged cell is listed repeatedly
            if any("\n" in c for c in cells):
                out += cells  # side-by-side columns: read each one from top to bottom
            elif cells:
                out.append(" | ".join(cells))
    return [t for t in out if t]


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
        # page headers often hold the name and contact details
        parts = [x for s in doc.sections for h, used in ((s.header, True), (s.first_page_header, s.different_first_page_header_footer))
                 if used and not h.is_linked_to_previous for x in _docx_blocks(h)]
        text = "\n".join(list(dict.fromkeys(parts)) + _docx_blocks(doc))
    else:
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            text = content.decode("latin-1", errors="ignore")
    text = text[:max_chars]
    text = text.replace("\r", "").replace("\x00", "")
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


BENG_RE = re.compile(r"\b(b\.?[\s-]?tech|b\.\s?e\b\.?|bachelor(?:['’]?s)? (?:of|in) (engineering|technology))")
MENG_RE = re.compile(r"\b(m\.?[\s-]?tech|m\.\s?e\b\.?|master(?:['’]?s)? (?:of|in) (engineering|technology))")

STREAMS = [
    ("btech_eee", re.compile(r"electrical|\beee\b")),
    ("btech_ece", re.compile(r"electronics|\bece\b|e&tc|telecom")),
    ("btech_aids", re.compile(r"artificial intelligence|data science|ai\s*&\s*(ds|ml)|aiml")),
    ("btech_cse", re.compile(r"computer science|\bcse\b|computer engineering")),
    ("btech_it", re.compile(r"information (?:technology|science)|\(it\)|\bit\b")),
    ("btech_mech", re.compile(r"mechanical|\bmech\b|automobile|production")),
    ("btech_civil", re.compile(r"civil")),
    ("btech_chem", re.compile(r"chemical")),
    ("btech_aero", re.compile(r"aeronautic|aerospace")),
]

# "Physiotherapy clinic" and "hotel management software" are work; with one of these words the same
# phrase names a course of study
_STUDIED_RE = re.compile(r"\b(?:bachelor|master|degree|diploma|graduat\w+|college|university|institute|ihm|b\.?\s?sc|b\.?\s?a|m\.?\s?a|bpt|bhm)\b")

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
    ("bpt", lambda s: bool(re.search(r"\bbpt\b", s)) or bool("physiotherapy" in s and _STUDIED_RE.search(s))),
    ("mcom", lambda s: bool(re.search(r"\bm\.?\s?com\b|master of commerce", s))),
    ("bcom", lambda s: bool(re.search(r"\bb\.?\s?com\b|bachelor of commerce", s))),
    ("mba", lambda s: bool(re.search(r"\bmba\b|\bpgdm\b|master of business administration", s))),
    ("bba", lambda s: bool(re.search(r"\bbba\b|\bbms\b(?!\s+(college|institute|school))|bachelor of business", s))),
    ("ma", lambda s: bool(re.search(r"\bm\.a\.?(?=[\s,(]|$)|\bma\s+(in\s+)?(english|economics|history|psychology|political|sociology|hindi|public|education)|master of arts", s))),
    ("ba", lambda s: bool(re.search(r"\bb\.a\.?(?=[\s,(]|$)|\bba\s+(in\s+)?(english|economics|history|psychology|political|sociology|hindi|hons|llb|journalism)|bachelor of arts", s))),
    ("bjmc", lambda s: "bjmc" in s or bool("mass communication" in s and _STUDIED_RE.search(s))),
    ("bdes", lambda s: bool(re.search(r"\bb\.?\s?des\b|bachelor of design", s))),
    ("barch", lambda s: bool(re.search(r"\bb\.?\s?arch\b|bachelor of architecture", s))),
    ("bhm", lambda s: bool(re.search(r"\bbhm\b", s)) or bool("hotel management" in s and _STUDIED_RE.search(s))),
    ("llb", lambda s: bool(re.search(r"\bllb\b|ll\.b|bachelor of laws", s))),
    ("llm", lambda s: bool(re.search(r"\bllm\b|ll\.m|master of laws", s))),
    ("bed", lambda s: bool(re.search(r"\bb\.\s?ed\b|bachelor of education", s))),
    ("deled", lambda s: bool(re.search(r"d\.\s?el\.\s?ed|\bdeled\b|\bd\.ed\b", s))),
    ("ca", lambda s: bool(re.search(r"chartered accountant|\bca\s*(final|inter|qualified)|^ca\b|\(ca\)", s))),
    ("cs", lambda s: bool(re.search(r"company secretary", s))),
    ("cma", lambda s: bool(re.search(r"\bcma\b|icwa|cost (and|&) management", s))),
    ("phd", lambda s: bool(re.search(r"\bph\.?\s?d\b|doctor of philosophy", s))),
    ("diploma_eng", lambda s: bool(re.search(r"(diploma|polytechnic).{0,40}(engineering|mechanical|civil|electrical|electronics|computer)", s))
        or bool("polytechnic" in s and not re.search(r"\b(?:lecturer|teacher|instructor|faculty|professor|principal|staff|officer|assistant)\b", s))),
    ("iti", lambda s: bool(re.search(r"\biti\b|industrial training institute", s))),
    ("10th", lambda s: bool(re.search(r"\b(10th|sslc|matriculation|class 10)\b", s))),
]

# "Intermediate" is both a Class 12 qualification ("Intermediate (MPC), UP Board") and a skill level
# ("Python (Intermediate)"). It counts as a qualification only with evidence of schooling.
_INTER_SCHOOL_RE = re.compile(
    r"\bboard\b|\bjunior college\b|\b(?:mpc|bi\.?pc|pcmb?|pcb|cec|mec|hec)\b|\b10\s*\+\s*2\b|\b(?:public|board) exam")
_INTER_LEVEL_RE = re.compile(
    r"\((?:upper[- ]|lower[- ])?intermediate(?: level)?\)|\bintermediate[- ](?:level|proficiency|knowledge|skills?|user|speaker)\b"
    r"|\b(?:beginner|basic|elementary|advanced|expert|fluent|native|proficient|conversational)\b")
_INTER_START_RE = re.compile(r"^[^a-z]*(?:(?:education|completed|passed)\b[ :\-]*)?intermediate\b(?!\s*:)")
_INTER_DETAIL_RE = re.compile(
    r"\b(?:college|school|academy|vidyalaya)\b|(?<!data )(?<!computer )\bscience\b|\b(?:commerce|arts|humanities|marks|percentage|c?gpa)\b"
    r"|\d\s*%|\b(?:19|20)\d{2}\b")


def _intermediate_is_class12(line: str, ctx: str) -> bool:
    if "intermediate" not in line:
        return False
    if _INTER_SCHOOL_RE.search(line):
        return True
    if _INTER_LEVEL_RE.search(line) or not _INTER_START_RE.match(line):
        return False
    return bool(_INTER_DETAIL_RE.search(line) or (line.strip(" .,-") == "intermediate" and _INTER_SCHOOL_RE.search(ctx)))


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


# ---- short forms that are also ordinary words ---------------------------------------------------
# BE, ME, MS, BA, MA, BEd: "to be", "about me", "MS Excel", "100-bed hospital". They count only in
# capitals, where a qualification can stand (start of the line, after a separator or "completed"),
# and followed by a branch or subject, or on a line that names a place of study.
_AT = (r"(?:^[\W\d]*|[|,;:•(/&+–—-]\s*|\b(?:[Cc]ompleted|[Pp]ursued|[Pp]ursuing|[Hh]olds?|[Hh]olding|[Dd]egree|[Ff]inished|[Pp]assed|[Dd]id|[Ww]ith|[Aa]n?|[Aa]nd|(?:19|20)\d{2})\s+)")
_BRANCH = (r"(?:computer|mechanical|civil|electrical|electronics?|information|instrumentation|telecom|communication|automobile|"
           r"aeronautical|aerospace|chemical|biomedical|biotech|industrial|production|manufacturing|mechatronics|mining|metallurg|"
           r"petroleum|textile|structural|thermal|vlsi|embedded|power (?:systems|electronics)|environmental|software engineering|robotics|"
           r"data science|artificial intelligence|cse\b|ece\b|eee\b|ise\b|aiml\b|e\s?&\s?c|it\b|cs\b|mech\b)")
_SUBJECT = (r"(?:computer|data|information|software engineering|cyber|artificial|machine learning|robotics|business analytics|analytics|"
            r"engineering|electrical|electronics?|mechanical|civil|chemical|industrial|physics|chemistry|mathematics|maths|statistics|"
            r"biology|biotech|finance|management|economics|marketing|supply chain|public health|environmental)")
_ARTS = (r"(?:english|economics|history|psychology|political|sociology|hindi|malayalam|tamil|telugu|kannada|sanskrit|urdu|bengali|marathi|"
         r"philosophy|geography|journalism|literature|public|education|social|hons|honou?rs|arts|humanities)")
_STUDY_RE = re.compile(r"\b(?:university|college|institute|vidyalaya|vidyapeeth|ignou|iit|nit|bits|vtu|autonomous)\b")
_BE_RE = re.compile(rf"{_AT}BE\b\.?(?=\s*[(,–—:-]?\s*(?:[Ii][Nn]\s+)?(?i:{_BRANCH})|(?P<alone>))")
_ME_RE = re.compile(rf"{_AT}ME\b\.?(?=\s*[(,–—:-]?\s*(?:[Ii][Nn]\s+)?(?i:{_BRANCH}))")
_MS_RE = re.compile(rf"{_AT}(?:MS|M\.\s?S\.?)(?=\s*[(,–—:-]?\s*(?:[Ii][Nn]\s+)?(?i:{_SUBJECT}))")
_BA_RE = re.compile(rf"{_AT}BA\b\.?(?=\s*[(,–—:-]?\s*(?:[Ii][Nn]\s+)?(?i:{_ARTS})|(?P<alone>))")
_MA_RE = re.compile(rf"{_AT}MA\b\.?(?=\s*[(,–—:-]?\s*(?:[Ii][Nn]\s+)?(?i:{_ARTS})|(?P<alone>))")
_BED_RE = re.compile(rf"{_AT}(?:B\.?\s?Ed\b|BED\b(?P<alone>))")
# After the bare letters: end of the line, a separator, or "from/at" - never another word
_ALONE_NEXT_RE = re.compile(r"\s*(?:$|[,(|;–—-]|(?:[Ff]rom|FROM|[Aa]t|\d{4})\b)")


def _short_form(rx: re.Pattern, raw: str, low: str) -> bool:
    for m in rx.finditer(raw):
        if m.groupdict().get("alone") is None:
            return True
        if _STUDY_RE.search(low) and _ALONE_NEXT_RE.match(raw, m.end()):
            return True
    return False


# Kerala and other state boards: "Plus Two", "+2", "10+2", "HSE", "VHSE". Not "+2 years" or "HSE Officer".
_STREAM = r"(?:science|commerce|humanities|arts|biology|bio[- ]?maths|computer|pcmb?|pcb)"
_PLUS_TWO_RE = re.compile(
    rf"(?:^[^a-z0-9+]*|[|,;:•(/–—-]\s*|\b(?:completed|passed|education)\s+)(?:plus[- ]?(?:two|2)|\+\s?2)\b"
    rf"(?=\s*(?:$|[,(:|–—-]|{_STREAM}\b|from\b|with\b|exam|level\b|stage\b|(?:kerala|state|cbse|hse|board)\b|(?:19|20)\d\d\b))"
    rf"|\b10\s?\+\s?2\b(?!\s*(?:years?|yrs?|months?))"
    rf"|\bvhse\b|\bhse\s*[,(:–—-]?\s*(?:{_STREAM}|board|exam)\b|\b(?:kerala|state)\s+hse\b(?!\s+(?:officer|manager|engineer|executive|department))")
# ---- whose qualification is it, and is it finished? --------------------------------------------
# "Mentored 5 MBA interns", "Taught class 10 students": the line describes work with other people
_DEG_WORD = (r"(?:b\.?[\s-]?tech|m\.?[\s-]?tech|[bm]\.?\s?e\.?|mba|mca|bca|bba|mbbs|ph\.?\s?d|[bm]\.?\s?sc|[bm]\.?\s?com|[bm]\.?\s?a\.?|b\.?\s?ed"
             r"|ll\.?\s?[bm]|pgdm|diploma|iti|polytechnic|engineering|nursing|(?:class\s*)?(?:10|12|xii|x)(?:th)?|plus two|\+2|sslc|hsc"
             r"|under\s?graduate|post\s?graduate)")
_OTHER_PEOPLE_RE = re.compile(
    rf"(?<![a-z]){_DEG_WORD}(?:\s*(?:,|/|&|and|or)\s*{_DEG_WORD})*\s+(?:[a-z]+(?:-[a-z]+)?\s+){{0,2}}"
    r"(?:students|interns|trainees|graduates|freshers|candidates|aspirants|applicants|scholars|holders|batches|classes|pupils|learners|supervisors?)\b")
_WORK_LINE_RE = re.compile(
    r"^[\W\d]*(?:i\s+)?(?:mentor(?:ed|ing)|taught|teach(?:ing)?|coach(?:ed|ing)|tutor(?:ed|ing)|train(?:ed|ing)(?!\s+(?:nurse|teacher|graduate|in)\b)"
    r"|recruit(?:ed|ing)|hir(?:ed|ing)|interview(?:ed|ing)|screen(?:ed|ing)|supervis(?:ed|ing)|guid(?:ed|ing)|lectur(?:ed|ing)|counsell?(?:ed|ing)"
    r"|evaluat(?:ed|ing)|manag(?:ed|ing)|led|handl(?:ed|ing)|develop(?:ed|ing)|design(?:ed|ing)|built|creat(?:ed|ing)|organi[sz](?:ed|ing)"
    r"|conduct(?:ed|ing)|assist(?:ed|ing)|support(?:ed|ing)|worked|deliver(?:ed|ing)|prepar(?:ed|ing)|coordinat(?:ed|ing)|onboard(?:ed|ing))\b(?!\s*[:|–—-])")
_OWN_STUDY_RE = re.compile(r"\b(?:complet(?:ed|ing)|obtained|earned|graduated|secured|holds?|holding|my)\b")
_WITH_CA_RE = re.compile(r"\b(?:under|assistant to|report(?:ed|ing) to|with|for)\s+(?:an?\s+|the\s+|senior\s+|practi[sc]ing\s+)*chartered accountants?\b")


def _about_others(line: str) -> bool:
    return bool(_OTHER_PEOPLE_RE.search(line) or (_WORK_LINE_RE.match(line) and not _OWN_STUDY_RE.search(line)))


_STUDYING_RE = re.compile(
    r"\b(?:pursuing|currently (?:studying|enrolled|doing)|studying|ongoing|in progress|expected|appearing|undergoing|awaiting (?:final )?results?"
    r"|(?:pre-?final|final|1st|2nd|3rd|4th|first|second|third|fourth)[- ]year(?!s?\s*project))\b"
    r"|\b(?:19|20)\d\d\s*(?:-|–|—|to|till)\s*(?:present|current|now|date|ongoing)\b|\bca[\s-]*(?:inter|intermediate|ipcc|foundation)\b")
_FINISHED_RE = re.compile(r"\b(?:completed|graduated|passed|awarded|obtained|secured)\b")


def study_status(line: str, nxt: str = "", today: Optional[date] = None) -> str:
    """studying | finished | unknown, for a line that names a qualification. The years are often on
    the line below it."""
    text = line.lower()
    if not re.search(r"\b(?:19|20)\d\d\b", text) and nxt and not line_degrees(nxt, nxt.lower()):
        below = nxt.lower()
        if _STUDY_RE.search(below) or re.search(r"\bschool\b", below) or not re.search(r"[a-z]{3}", re.sub(r"present|current|expected|to\b", "", below)):
            text += " " + below
    years = [int(y) for y in re.findall(r"\b(?:19|20)\d\d\b", text)]
    if _STUDYING_RE.search(text) or (years and max(years) > (today or date.today()).year):
        return "studying"
    return "finished" if years or _FINISHED_RE.search(text) else "unknown"


_DOTTED_RE = re.compile(r"\b[a-z](?:\.\s?[a-z]){2,}\b\.?")


def line_degrees(line: str, ctx: str) -> list[str]:
    """Qualification ids named in one line. Pass the line as written: capitals decide the short
    forms (BE, MS, BA). `ctx` is the lower-case line plus the next one, for the engineering branch."""
    raw = line
    # "M.B.A." and "M.B.B.S." are the same words as "MBA" and "MBBS"
    line = _DOTTED_RE.sub(lambda m: re.sub(r"[.\s]", "", m.group(0)) + " ", line.lower())
    if _about_others(line):
        return []
    line = _WITH_CA_RE.sub(" ", line)
    out: list[str] = []
    if BENG_RE.search(line) or _short_form(_BE_RE, raw, line):
        st = next((sid for sid, rx in STREAMS if rx.search(line)), None) or next(
            (sid for sid, rx in STREAMS if rx.search(ctx)), None
        )
        out.append(st or "eng_generic")
    for deg_id, test in DEG_TESTS:
        if test(line):
            out.append(deg_id)
    for deg_id, rx in (("mtech", _ME_RE), ("msc", _MS_RE), ("ba", _BA_RE), ("ma", _MA_RE), ("bed", _BED_RE)):
        if deg_id not in out and _short_form(rx, raw, line):
            out.append(deg_id)
    if re.search(r"\b(12th|xii|hsc|higher secondary|class 12|puc|senior secondary)\b", line) or _PLUS_TWO_RE.search(line) or _intermediate_is_class12(line, ctx):
        if re.search(r"pcm|pcb|science|biology|bio[- ]?maths", line):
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
        if sec == "other" or line_degrees(line.strip(), s):
            continue
        for m in RANGE_RE.finditer(s):
            m1, y1, m2, y2 = m.group(1), m.group(2), m.group(3), m.group(4)
            start = int(y1) * 12 + (MONTHS[m1[:3].lower()] if m1 else 0)
            if y2[0].isdigit():
                end = int(y2) * 12 + (MONTHS[m2[:3].lower()] if m2 else 0)
            else:
                end = now_m
            end = min(end, now_m)  # nobody has worked in the future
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


_MONTH_RE = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
_DOB_LABEL = r"(?:\bdob|\bd\.\s?o\.\s?b\.?|\bdate of birth|\bbirth\s?date|\bborn(?: on)?)\s*[:\-–]?\s*"
_DOB_FORMS = (  # (pattern after the label, order of the groups)
    (re.compile(_DOB_LABEL + r"((?:19|20)\d\d)\s?[/\-.]\s?(\d{1,2})\s?[/\-.]\s?(\d{1,2})\b"), "ymd"),
    (re.compile(_DOB_LABEL + r"(\d{1,2})\s?[/\-. ]\s?(\d{1,2})\s?[/\-. ]\s?((?:19|20)\d\d|\d\d)\b"), "dmy"),
    (re.compile(_DOB_LABEL + rf"(\d{{1,2}})(?:st|nd|rd|th)?[\s\-./,]*{_MONTH_RE}[\s\-./,'’]*((?:19|20)\d\d|\d\d)\b"), "dmy"),
    (re.compile(_DOB_LABEL + _MONTH_RE + r"\.?\s*(\d{1,2})(?:st|nd|rd|th)?[\s,]+((?:19|20)\d\d)\b"), "mdy"),
)


def full_years(since: date, today: Optional[date] = None) -> int:
    n = today or date.today()
    return n.year - since.year - ((n.month, n.day) < (since.month, since.day))


def detect_dob(raw: str) -> Optional[date]:
    """Labelled date of birth, day first (as written in India): 15/03/2001, 15 March 2001, 2001-03-15."""
    s = raw.lower()
    for rx, order in _DOB_FORMS:
        m = rx.search(s)
        if not m:
            continue
        part = dict(zip(order, m.groups()))
        month = MONTHS[part["m"][:3]] + 1 if part["m"].isalpha() else int(part["m"])
        year, day = int(part["y"]), int(part["d"])
        if month > 12 >= day:
            month, day = day, month  # month written first
        for y in ([year] if year > 99 else [2000 + year, 1900 + year]):
            try:
                b = date(y, month, day)
            except ValueError:
                break
            if 14 <= full_years(b) <= 90:
                return b
    return None


def detect_age(raw: str) -> Optional[int]:
    dob = detect_dob(raw)
    if dob:
        return full_years(dob)
    m = re.search(r"\bage\s*[:\-]?\s*(\d{2})\b", raw.lower())
    return int(m.group(1)) if m else None


# ---- name ---------------------------------------------------------------------------------------
_DOC_TITLE_RE = re.compile(
    r"^(?:my\s+)?(?:resume|résumé|curriculum\s+vitae|c\.?\s?v\.?|bio[\s-]?data|personal\s+(?:details|profile|information)|contact(?:\s+(?:details|information))?)"
    r"\s*(?:$|[:|–—-]+\s*|of\s+)", re.IGNORECASE)
_NAME_LABEL_RE = re.compile(r"^(?:full\s+|candidate(?:['’]s)?\s+)?name\s*[:\-–]\s*(?=\S)", re.IGNORECASE)


def detect_name(lines: list[str]) -> str:
    """The first line near the top that can be a person's name; "Candidate" when there is none."""
    for line in lines[:10]:
        s = _NAME_LABEL_RE.sub("", _DOC_TITLE_RE.sub("", line))  # "RESUME", "Curriculum Vitae of Asha Nair", "Name: Asha Nair"
        if LOCATION_RE.match(s) or heading_of(s):
            continue
        s = re.split(r"\s*[|•·,]\s*|\s{3,}|\s[–—-]\s", s)[0].strip(" -–—:")  # "Asha Nair, B.Tech", "Asha Nair | Data Analyst"
        if not s or re.search(r"[@\d:/]", s) or len(s) >= 40 or len(s.split()) > 4 or LOCATION_RE.match(s) or heading_of(s) or TITLE_END_RE.search(s):
            continue
        return s
    return "Candidate"


# ---- disability status ---------------------------------------------------------------------------
# It adds 10 years to government age limits, so it is set only when the candidate declares it.
# "PWD" is also the Public Works Department, a common employer ("Junior Engineer, Kerala PWD"), and
# phrases such as "taught differently abled children" describe work, not the candidate.
_DIS_PHRASE = (r"(?:person\s+with\s+(?:a\s+)?(?:benchmark\s+)?disabilit(?:y|ies)|(?:differently|specially)[- ]abled"
               r"|physically\s+(?:challenged|handicapped)|divyang(?:jan)?)")
_DIS_LABEL_RE = re.compile(
    rf"(?:^|,\s*)(?:any\s+|physical\s+)?(?:pwb?d|{_DIS_PHRASE}|disability|disabled)(?:\s+(?:category|status|candidate))?\s*[:=\-–]\s*(\S.*)$",
    re.IGNORECASE)
_DIS_NO_RE = re.compile(r"(?:no|none|nil|n\.?/?a|not applicable|false)\b", re.IGNORECASE)
_DIS_YES_RE = re.compile(
    r"(?:yes|y|true)\b|(?:locomotor|visual|hearing|ortho|low vision|blind|deaf)"
    r"|\d{1,3}\s*%\s*(?:$|[,(;]|(?:benchmark|locomotor|visual|hearing|ortho|disab))", re.IGNORECASE)
_DIS_ALONE_RE = re.compile(rf"(?:{_DIS_PHRASE}|pwbd)(?:\s+(?:category|candidate|status))?\s*(?:\([^)]*\))?\.?", re.IGNORECASE)
_DIS_PWD_ALONE_RE = re.compile(r"PwD(?:\s+(?:[Cc]ategory|[Cc]andidate))?|(?i:pwd\s+(?:category|candidate|quota))")
_DIS_CATEGORY_RE = re.compile(
    r"(?:(?:category|caste|reservation|quota)\s*[:\-]?\s*)(?:(?:general|gen|ur|obc|sc|st|ews)\b\s*(?:\(?ncl\)?)?\s*[,/&+(\-–]*\s*(?:and\s+)?)?pwb?d\)?"
    r"|(?:general|gen|ur|obc|sc|st|ews)\s*(?:\(?ncl\)?)?\s*[,/&+(\-–]+\s*pwb?d\)?(?:\s+(?:category|candidate))?", re.IGNORECASE)
_DIS_PERCENT_RE = re.compile(r"\b\d{2,3}\s*%\s+(?:[a-z]+\s+){0,2}disabilit(?:y|ies)\b(?!\s+(?:claims?|insurance|cases?|benefits?))", re.IGNORECASE)


def detect_pwd(lines: list[str]) -> bool:
    """True only when the resume states that the candidate has a disability; "PwD: No" means no."""
    found = False
    for line in lines:
        if not re.search(r"(?i)pwb?d|abled|disab|handicap|challenged|divyang", line):
            continue
        for seg in re.split(r"[|;•·\t]|\s{2,}", line):
            seg = seg.strip(" -–*●▪")
            if not seg or len(seg) > 90:
                continue
            label = _DIS_LABEL_RE.search(seg)
            if label:
                if _DIS_NO_RE.match(label.group(1)):
                    return False
                found = found or bool(_DIS_YES_RE.match(label.group(1)))
            elif (_DIS_ALONE_RE.fullmatch(seg) or _DIS_PWD_ALONE_RE.fullmatch(seg) or _DIS_CATEGORY_RE.fullmatch(seg)
                  or _DIS_PERCENT_RE.search(seg)):
                found = True
    return found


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
    body = "\n".join(l for l in raw.split("\n") if not line_degrees(l, l.lower()))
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


# Every quantifier is bounded: an open-ended "[\w.+-]+@" retries from each character of a long run
# without "@", so 100 KB of one letter kept the whole server busy for minutes.
EMAIL_RE = re.compile(r"(?<![\w.+-])[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63})+")
# A 30-page resume has about 1,500 lines; every line is checked against all qualification patterns
MAX_RESUME_LINES = 3000


def parse_resume(text: str) -> dict:
    raw = "\n".join(text.replace("\r", "").split("\n")[:MAX_RESUME_LINES])
    lines = [l.strip() for l in raw.split("\n") if l.strip()]
    low = raw.lower()
    deg_map = get_degrees_map()

    status: dict[str, set[str]] = {}  # qualification -> what its mentions say
    for i, line in enumerate(lines):
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        found = line_degrees(line, (line + " " + nxt).lower())
        for d in found:
            status.setdefault(d, set()).add(study_status(line, nxt))
    degrees_seen = list(status)
    # still being studied: shown on the profile, but it does not meet a completed-degree rule yet
    pursuing = [d for d, seen in status.items() if "studying" in seen and "finished" not in seen]

    sections = split_sections(lines)
    skills = extract_skills(raw, sections)

    name = detect_name(lines)

    nlp = get_spacy_nlp()
    nlp_engine = "regex+lexicon"
    if nlp is not None:
        nlp_engine = "spacy+" + ("ner" if nlp.has_pipe("ner") else "blank")
        if name == "Candidate" and nlp.has_pipe("ner"):
            doc = nlp(raw[:1000])
            persons = [ent.text.strip() for ent in doc.ents if ent.label_ == "PERSON"]
            if persons:
                name = persons[0][:40]

    email_m = EMAIL_RE.search(raw)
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

    dob, age = detect_dob(raw), detect_age(raw)
    details["pursuing"] = pursuing
    if dob:
        details["dob"] = dob.isoformat()  # the age is worked out from this whenever it is needed
    elif age is not None:
        details["ageAsOf"] = date.today().isoformat()

    out = {
        "name": name,
        "email": email_m.group(0) if email_m else "",
        "phone": phone_m.group(0) if phone_m else "",
        "skills": skills,
        "degrees": degrees_seen,
        "pursuing": pursuing,
        "level": level,
        "years": years,
        "age": age,
        "category": cat_map[cat_m.group(1)] if cat_m else "General",
        "pwd": detect_pwd(lines),
        "exec": exec_flag,
        "words": len(raw.split()),
        "seniority": cand_level(years, exec_flag),
        "nlpEngine": nlp_engine,
        "details": details,
    }
    from .resume_quality import build_quality  # local import: resume_quality imports resume_entities
    details["quality"] = build_quality(raw, out)
    return out
