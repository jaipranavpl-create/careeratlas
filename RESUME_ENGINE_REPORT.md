# Resume Engine Report

*Phase 4, 2026-12-20. Accuracy figures are from the existing frozen evaluation (EVALUATION_REPORT.md); Phase 4 did not retune the extraction rules (see §4).*

## 1. Pipeline

```
upload → size cap (streamed) → type by content signature → text extraction
  PDF  (pypdf; page cap, encrypted/corrupt detection)
  DOCX (python-docx after zip-bomb checks)        legacy .doc / images → 415 with a clear message
  TXT  (UTF-8 / fallback decoding, NUL/binary rejection)
→ 100k-character cap → parse (thread pool)
   sections → skills (lexicon + synonyms, de-duplicated) → degrees (catalogue) → contact
   → experience entries (titles, companies, date ranges; overlaps merged) → education → certifications
   → optional spaCy NER (local only; not used on Render free)
→ quality report (Phase 4) → profile stored (owner only) → candidate can review and edit (PUT /api/profile)
```

## 2. What Phase 4 added: the extraction quality report

The quality report is stored in `profile.details.quality` and returned with every upload. It is **deterministic**: each confidence value comes from where a field was found, never from a model's guess.

| Field | found → confidence | Otherwise |
|---|---|---|
| name | 0.7 rules / 0.8 with spaCy | missing |
| email / phone | 0.95 / 0.9 (pattern match) | missing |
| skills | 0.9 from a skills section; 0.65 from body text | missing |
| education | 0.9 in an education section; 0.7 elsewhere | missing |
| experience | 0.85 from dated jobs; 0.6 from a stated figure | missing (treated as 0 years) |
| category | 0.8 when stated | **assumed** ("General" is used until the candidate sets it) |
| age | 0.85 | missing |

`score` is the mean confidence of the five core fields (name, email, skills, education, experience) × 100.

**Warnings** (shown to the candidate):
- a date range ignored because it starts in the future, ends before it starts, or spans more than 50 years;
- overlapping employment counted once;
- no skills section;
- almost no text (likely a scanned PDF);
- instruction-like text aimed at AI screeners (flagged; it has no effect on scoring).

Experience was already calculated by merging overlapping employment spans, so concurrent jobs are not double-counted. Phase 4 makes this visible: the test resume with 2019–2022 plus an overlapping 2020–2021 job gives **3.9 years**, not 6.

## 3. Requirements in the brief: status

| Requirement | Status |
|---|---|
| PDF, DOCX, TXT | Supported |
| DOC | **Not supported.** Rejected with 415 and a message. Needs a converter (O-4) |
| Scanned resumes (OCR) | **Not supported.** Detected as near-empty text, and the candidate is told to upload a text PDF or DOCX (O-4) |
| Name, e-mail, phone, degrees, institutions, years, skills, certifications, employment history, experience | Extracted (accuracy in EVALUATION_REPORT.md) |
| Projects, internships, languages, soft skills as separate fields | **Partial.** Soft skills and languages are in the skills lexicon; projects and internships are not separate fields |
| Confidence, validation, quality reporting | **Added** (this phase) |
| Duplicate removal, synonym normalisation | Present (skill lexicon and aliases; `kb_skill_aliases`) |
| Date validation | Present, now reported |
| Unsupported and malformed files | Present (tested: encrypted, corrupt, zip bomb, renamed .exe, NUL binary, empty, legacy .doc) |
| Never invent missing data | Missing fields stay empty. The one default (category) is now explicitly marked as assumed |
| User review and correction | `PUT /api/profile` (existing UI) |
| PII protection | Stored only for the owner. Redacted before any AI call. Visible to recruiters only under the consent rules |

## 4. Why the extraction rules were not retuned

The parser's accuracy was measured on an independent frozen hold-out set (skills F1 0.949, degrees F1 0.95). Retuning rules without new labelled resumes would overfit that set. The right next step is to collect **new labelled resumes**, especially real-template PDFs, then tune and re-measure.
