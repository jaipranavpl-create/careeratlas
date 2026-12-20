# Skills Database Report

*As of 2026-12-20.*

## Counts

| Item | Count |
|---|---|
| Canonical skills (`kb_skills`) | 174 |
| Aliases (`kb_skill_aliases`, unique) | 273 |
| Occupation → skill links | 427 |
| Alias conflicts detected | 1 |

**Skills by category:**

| Category | Skills |
|---|---|
| Other | 51 |
| Management & Business | 21 |
| Data & AI | 16 |
| Programming | 13 |
| Web & Mobile | 13 |
| Engineering | 12 |
| Design | 11 |
| Cloud & DevOps | 10 |
| Finance & Accounting | 9 |
| Communication & Soft skills | 7 |
| Healthcare | 4 |
| Government exam preparation | 4 |
| Security | 3 |

Categories are assigned by keyword rules in `services/kb_data.py`, not taken from a source. All skills are `unverified`.

## Alias handling

- Every synonym in the legacy skill list becomes an alias pointing to one canonical skill, so "MS Excel" and "Excel" resolve to the same record. `GET /api/kb/skills/resolve?name=` returns the canonical id.
- An alias claimed by more than one skill is **not** stored, and is reported instead. The one conflict is `gcp`: it is both its own skill (Google Cloud Platform) and a synonym of *clinical research* (Good Clinical Practice). Neither mapping is guessed; it needs an editorial decision.
- "C", "C++" and "C#" normalise to the same letters but are kept as distinct skills.

## Gaps

- No descriptions, difficulty levels or learning resources.
- 51 skills fall in "Other" and need manual categorisation.
- Vocational and trade skills (e.g. from DGT syllabi) are not yet in the taxonomy.
- Skills are not yet linked to qualifications directly, only through occupations.
