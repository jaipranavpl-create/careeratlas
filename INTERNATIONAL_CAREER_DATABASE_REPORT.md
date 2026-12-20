# International Career Database Report

*As of 2026-12-20. File: `backend/data/kb/curated/international.json`.*

## What exists

| Item | Count | Status |
|---|---|---|
| Countries | 11 (US, UK, Canada, Australia, Germany, Ireland, Singapore, UAE, Saudi Arabia, Qatar, New Zealand) | pointers only, unverified content |
| Official links (immigration portals and recognition bodies) | 17 | each link checked over HTTP on 2026-12-20 |
| Profession pathways (regulator pointers) | 5 (UK nursing, UK doctors, Canada nursing, Australia health practitioners, Australia engineers) | unverified content |

**Link-check results (2026-12-20):**
- HTTP 200 for most links.
- Canada IRCC pages: timed out (recorded as "not confirmed").
- Irish Immigration Service and the GMC PLAB page: HTTP 403 to the automated check.

The result is stored with each link and shown in the app.

## What is deliberately *not* claimed

- That any Indian qualification is recognised in another country.
- Any licensing exam, language score, credential-evaluation outcome, registration or visa result.

Each country and pathway carries the same note: education equivalence, professional registration and immigration eligibility are three separate decisions made by different bodies. The API's `disclaimer` field repeats this.

## Gaps

- Requirement details (exams such as NCLEX or PLAB, language tests, ECA bodies per profession) were **not extracted** from the regulators' pages; the records only point to them.
- Only 5 profession pathways exist. Accounting, law, teaching, IT and others are not mapped.
