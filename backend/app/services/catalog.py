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


@lru_cache(maxsize=1)
def _build_skill_regexes() -> list[tuple[str, re.Pattern]]:
    skills = get_bundle()["SKILLS"]
    compiled = []
    for key, syns in skills.items():
        syns = [x for x in syns if x not in SYNONYM_REMOVE.get(key, set())] + SYNONYM_ADD.get(key, [])
        # Left boundary also rejects "." so "node.js" does not yield "js" (javascript)
        pattern = r"(?:^|[^a-z0-9+#.])(?:" + "|".join(syns) + r")(?=$|[^a-z0-9+#])"
        compiled.append((key, re.compile(pattern, re.IGNORECASE)))
    return compiled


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
    if cleaned in skills:
        return cleaned
    padded = f" {cleaned} "
    for key, regex in get_skill_regexes():
        if regex.search(padded):
            return key
    return cleaned
