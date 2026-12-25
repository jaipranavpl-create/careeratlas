import json
import re
from functools import lru_cache
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parent.parent / "data_bundle.json"


@lru_cache(maxsize=1)
def get_bundle() -> dict:
    with DATA_FILE.open("r", encoding="utf-8") as f:
        return json.load(f)


def get_skills_map() -> dict[str, list[str]]:
    return get_bundle()["SKILLS"]


def get_skill_regexes() -> list[tuple[str, re.Pattern]]:
    return _build_skill_regexes()


# Parser-only synonym corrections, measured on eval/dataset.py. They fix ambiguous
# aliases without touching the shared catalogue (data_bundle.json / data.js):
#   "gcp" is far more often Google Cloud than Good Clinical Practice in resumes,
#   bare "analytics" fires on "Google Analytics" / company names, and
#   "reporting" fires on financial reporting.
SYNONYM_REMOVE = {
    "clinical research": {"gcp"},
    "data analysis": {"analytics"},
    "journalism": {"reporting"},
}
SYNONYM_ADD = {
    "clinical research": ["good clinical practice", "ich-gcp"],
}


_CUSTOM_SKILLS: dict[str, list[str]] = {}  # id -> words, from the database (plain text, not patterns)


@lru_cache(maxsize=1)
def _build_skill_regexes() -> list[tuple[str, re.Pattern]]:
    skills = get_bundle()["SKILLS"]
    compiled = [(key, _skill_pattern([re.escape(s) for s in syns])) for key, syns in _CUSTOM_SKILLS.items()]
    for key, syns in skills.items():
        syns = [x for x in syns if x not in SYNONYM_REMOVE.get(key, set())] + SYNONYM_ADD.get(key, [])
        compiled.append((key, _skill_pattern(syns)))
    return compiled


def _skill_pattern(alternatives: list[str]) -> re.Pattern:
    # Left boundary also rejects "." so "node.js" does not yield "js" (javascript)
    return re.compile(r"(?:^|[^a-z0-9+#.])(?:" + "|".join(alternatives) + r")(?=$|[^a-z0-9+#])", re.IGNORECASE)


def load_custom_skills(db) -> int:
    """Teach the resume parser the skills added in the Admin console (called at start-up and after
    every change there). Returns how many there are."""
    from ..models import CatalogSkill

    built_in = get_bundle()["SKILLS"]
    _CUSTOM_SKILLS.clear()
    for row in db.query(CatalogSkill).filter(CatalogSkill.active.is_(True)).all():
        if row.id not in built_in:
            _CUSTOM_SKILLS[row.id] = sorted({row.id, *(s for s in json.loads(row.synonyms_json or "[]") if s)}, key=len, reverse=True)
    _build_skill_regexes.cache_clear()
    return len(_CUSTOM_SKILLS)


@lru_cache(maxsize=1)
def get_family_map() -> dict[str, set[str]]:
    fam: dict[str, set[str]] = {}
    for group in get_bundle()["FAMILIES"]:
        for s in group:
            fam.setdefault(s, set())
            for o in group:
                if o != s:
                    fam[s].add(o)
    return fam


@lru_cache(maxsize=1)
def get_degrees_map() -> dict[str, dict]:
    deg = {d["id"]: d for d in get_bundle()["DEGREES"]}
    deg["eng_generic"] = {"id": "eng_generic", "name": "B.E./B.Tech (stream not detected)", "level": 3}
    deg["12th_any"] = {"id": "12th_any", "name": "12th pass", "level": 2}
    return deg


PROF_DEGREES = {
    "mbbs", "md", "bds", "bsc_nursing", "ca", "llb", "llm",
    "barch", "bpharm", "dpharm", "bpt", "cs",
}


def normalize_skill(raw: str) -> str:
    cleaned = raw.strip().lower()
    if not cleaned:
        return ""
    skills = get_skills_map()
    if cleaned in skills or cleaned in _CUSTOM_SKILLS:
        return cleaned
    padded = f" {cleaned} "
    for key, regex in get_skill_regexes():
        if regex.search(padded):
            return key
    return cleaned
