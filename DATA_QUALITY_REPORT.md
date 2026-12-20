# Data Quality Report

*Dataset checksum `d38d2f651e711e08…`, built 2026-12-20. Figures come from `kb_data.counts()` and the import report.*

## Phase 1: audit of the existing data (before any change)

Saved in `backend/data/kb/_phase1_audit.json`. The pre-existing figures were confirmed: 174 skills, 47 degrees, 84 role templates, 316 private listings, 48 government entries and 10 candidate-pool samples. There are also 3 sample resumes.

| Finding | Detail |
|---|---|
| No provenance | 0 of 47 degrees, 84 roles, 316 listings and 48 government entries had a source URL, notification date or verification date |
| Generated listings | 316 private listings = 84 role templates × 45 companies. Their `openings` and `posted` values are synthetic |
| Unsourced figures | All 316 listings and 84 roles carry salary ranges without a source; all 48 government entries carry vacancy counts without a notification |
| Referential integrity | Clean: every degree id and skill used by listings exists |
| Duplicate names | None among degrees, roles or government entries |
| Skill alias conflict | `gcp` is both a skill and a synonym of *clinical research* |
| Near-duplicate skill names | c / c++ / c# normalise alike; they are kept distinct (correctly) |

## Status of every record type (after import)

| Record type | Total | Official | Secondary | Conflicting | Unverified | Outdated | Rejected |
|---|---|---|---|---|---|---|---|
| Qualifications | 148 | 97 | 0 | 0 | 51 | 0 | 0 |
| Specialisations | 50 | 0 | 0 | 0 | 50 | 0 | 0 |
| Pathways | 88 | 17 | 0 | 0 | 71 | 0 | 0 |
| Occupations | 84 | 0 | 0 | 0 | 84 | 0 | 0 |
| Government / bank / PSU references | 70 | 18 | 2 | 2 | 48 | 0 | 0 |
| Skills | 174 | 0 | 0 | 0 | 174 | 0 | 0 |
| International pointers | 11 countries + 5 pathways | 0 | 0 | 0 | 16 | 0 | 0 |

- **Sources:** 28 in total: 22 official, 5 secondary and 1 internal.
- **Evidence links:** 383, of which 41 carry quoted excerpts.
- **Rejected at import:** 0.
- **Source conflicts recorded:** 3 — the UPSC CSE 2026 PwBD relaxation, the Kerala LDC 182/2026 age range, and the `gcp` alias.
- **Outdated:** 0 at import. Admins can mark records outdated; the test suite checks this.

## Automated checks that guard quality (`backend/tests/test_kb.py`, 75 checks)

- **Schema:** malformed ids, unknown statuses, non-ISO dates and non-https URLs are rejected.
- **Duplicates:** duplicate ids are rejected, and re-imports create no duplicate link rows.
- **Verification:** "official" without an official source is rejected. Legacy data is never verified, and no occupation has a salary.
- **Every eligibility outcome**, including:
  - an upper qualification limit;
  - ITI entry-level differences;
  - diploma versus Plus Two;
  - CA versus "graduate";
  - a missing education rule;
  - unverified and outdated records;
  - a closed notification.
- **Admin permissions and audit trail**, and admin decisions surviving a forced re-import.

## Known quality issues (open)

- **DGT sector names** are inconsistent on the source page ("Capital Goods And Manufacturing" vs "Capital Goods & Manufacturing"). They are stored as published; normalising them is a display decision.
- **Kerala PSC fields** were extracted from the PDF text layer and checked against the quoted excerpts, not proof-read by a person. One table field (department) was garbled for Cat. 113/2026 and 110–112/2026, so it was left empty rather than guessed.
- **51 skills** are categorised "Other".
- **Specialisations, most pathways and all occupation links** are editorial and unverified.
