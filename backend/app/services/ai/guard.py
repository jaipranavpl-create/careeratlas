"""
Guard rails applied around every external AI call.

  * redact_pii      - strip name, e-mail, phone, DOB, addresses, IDs before text leaves the server
  * no_invented_facts - numbers/percentages in AI-suggested resume text that do not appear in the
                       candidate's own resume are replaced with placeholders, so the AI cannot
                       fabricate achievements or experience
  * parse_json      - tolerant JSON extraction (fenced blocks, leading prose) before validation
"""
from __future__ import annotations

import json
import re
from typing import Optional

EMAIL_RE = re.compile(r"[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63})+")  # bounded: see nlp_parser.EMAIL_RE
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s-]?)?(?:\(?\d{2,5}\)?[\s-]?)\d{3,5}[\s-]?\d{3,5}")
DOB_RE = re.compile(r"(?i)\b(?:dob|d\.\s?o\.\s?b\.?|date of birth|birth\s?date|born(?: on)?)\s*[:\-–]?\s*(?:[0-9][0-9./\- ]{5,12}"
                    r"|\d{1,2}(?:st|nd|rd|th)?[\s\-./,]*[a-z]{3,9}[\s\-./,'’]*\d{2,4}|[a-z]{3,9}\.?\s*\d{1,2}(?:st|nd|rd|th)?[\s,]+\d{4})")
AGE_RE = re.compile(r"(?i)\bage\s*[:\-]?\s*\d{2}\b")
CATEGORY_RE = re.compile(r"(?i)\b(?:category|caste)\s*[:\-]?\s*(?:general|gen|obc|sc|st|ews)\b")
ID_RE = re.compile(r"(?i)\b(?:aadhaar|aadhar|pan|passport|uan)\s*(?:no\.?|number)?\s*[:\-]?\s*[A-Z0-9 ]{6,14}")
URL_RE = re.compile(r"(?i)\bhttps?://\S+|\bwww\.\S+|\blinkedin\.com/\S+|\bgithub\.com/\S+")
PIN_RE = re.compile(r"\b\d{6}\b")


def redact_pii(text: str, name: Optional[str] = None) -> str:
    t = text or ""
    if name and name.strip() and name.strip().lower() != "candidate":
        for part in {name.strip(), *[p for p in name.split() if len(p) > 2]}:
            t = re.sub(re.escape(part), "[NAME]", t, flags=re.IGNORECASE)
    t = EMAIL_RE.sub("[EMAIL]", t)
    t = URL_RE.sub("[URL]", t)
    t = DOB_RE.sub("[DOB]", t)
    t = AGE_RE.sub("[AGE]", t)
    t = CATEGORY_RE.sub("[CATEGORY]", t)
    t = ID_RE.sub("[ID]", t)
    t = PHONE_RE.sub(lambda m: "[PHONE]" if len(re.sub(r"\D", "", m.group(0))) >= 10 else m.group(0), t)
    t = PIN_RE.sub("[PIN]", t)
    return t


_NUM_RE = re.compile(r"(?<![\w\[])(\d+(?:[.,]\d+)?)\s*(%|x\b|\+|k\b|lakh|lpa|cr\b|crore|million|mn\b|users|customers|clients|people|engineers|members)?", re.IGNORECASE)


def no_invented_facts(suggested: str, source_text: str) -> tuple[str, bool]:
    """Replace numbers in `suggested` that the candidate never wrote. Returns (text, changed)."""
    src_nums = set(re.findall(r"\d+(?:[.,]\d+)?", source_text or ""))
    changed = False

    def sub(m: re.Match) -> str:
        nonlocal changed
        if m.group(1) in src_nums:
            return m.group(0)
        changed = True
        return "[X]" + ((" " if m.group(2) and m.group(2)[0].isalpha() else "") + m.group(2) if m.group(2) else "")

    return _NUM_RE.sub(sub, suggested or ""), changed


def parse_json(text: str) -> dict:
    t = (text or "").strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.DOTALL)
    if m:
        t = m.group(1).strip()
    if not t.startswith("{"):
        i, j = t.find("{"), t.rfind("}")
        if i >= 0 and j > i:
            t = t[i : j + 1]
    return json.loads(t)
