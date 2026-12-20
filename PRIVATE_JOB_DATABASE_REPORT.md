# Private-Sector Job Database Report

*As of 2026-12-20.*

## What exists

| Item | Count | Status |
|---|---|---|
| Reference occupations (`kb_occupations`) | 84 | unverified |
| Industries covered | 27 | — |
| Occupation → qualification links (all `commonly_preferred`) | 429 | — |
| Occupation → skill links | 427 | — |
| Occupations with a verified salary | 0 | salaries show "Not verified" |
| Live vacancies | 0 | the database is **not** a vacancy feed |

The 84 occupations come from the legacy role templates (`ROLES` in `data_bundle.json`). Each keeps its seniority level, typical minimum experience, preferred degrees and core skills. The 27 industries are: Agriculture, Architecture, Banking, Business, C-Suite, Cloud & DevOps, Consulting, Core Engineering, Data & AI, Design, Education, Finance, Healthcare, Hospitality, Human Resources, Leadership, Legal, Management, Marketing, Media & Content, Operations, Pharma, Product, Sales, Security, Software and Support.

## Decisions made to keep the data honest

- **No salaries.** The legacy salary ranges have no recorded source, so the knowledge base stores "Not verified". The existing job-listing pages still show their old indicative figures; that part of the app was not changed.
- **Qualifications are `commonly_preferred`, never `mandatory`.** The legacy curation does not say whether a degree is legally required. The schema also supports `mandatory`, `accepted` and `substitutable` for future verified records.
- **The 316 legacy "private jobs"** (role × company combinations) are **not** imported into the knowledge base: they are generated samples, not occupations or vacancies. They stay in the existing job pages, labelled as samples, unchanged.

## How it is used

- **Degree → jobs:** `GET /api/kb/qualifications/{id}` lists the occupations mapped to that degree (or its parent).
- **Job → qualifications:** `GET /api/kb/occupations/{id}` shows the preferred qualifications and skills. With `qualification_ids` and `skills` it also explains the fit: qualification match, skills matched and missing, coverage percentage and experience note.

## Gaps (incomplete)

- No research was done this session on the brief's 40 sectors (NCS, NSDC, sector-skill-council occupational standards). Coverage is limited to the 84 legacy roles.
- No ITI-, diploma- or allied-health-specific occupations are mapped yet, so "jobs after ITI" currently relies on government references.
- No alternative titles, responsibilities, licences, tools or career-progression links for occupations yet; the schema can hold them.
