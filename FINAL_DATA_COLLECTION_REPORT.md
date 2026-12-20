# Final Data Collection Report: Education-to-Career Knowledge Base

*Session of 2026-12-20, branch `backend-production-hardening`. Uncommitted, not pushed, not deployed.*

## 1. Outcome in one paragraph

CareerAtlas now has a normalised, sourced and verification-aware education-to-career knowledge base:
- 17 new tables;
- a validating, repeatable importer;
- 12 public and 4 admin API endpoints;
- a rule-based eligibility engine with six result categories;
- an **Education atlas** page and an admin review screen.

The research covered a **coherent first slice, not nationwide coverage**: 44 DGT ITI trades, 36 UGC-gazetted degrees, 18 official Kerala PSC notifications, 3 central/bank examinations from secondary sources, and official-portal pointers for 11 countries. Everything inherited from the legacy bundle is imported and clearly marked **unverified**.

## 2. Actual dataset counts (checksum `d38d2f651e71…`)

| Measure | Count |
|---|---|
| Records collected (qualifications + specialisations + pathways + occupations + recruitments + skills + countries + international pathways) | 630 |
| Officially verified records (97 qualifications + 17 pathways + 18 recruitments) | 132 |
| Secondary-source-supported records | 2 |
| Conflicting records | 2 (plus 1 skill-alias conflict) |
| Unverified records | 494 (incl. 174 skills, 84 occupations, 48 legacy recruitments, 51 qualifications, 50 specialisations, 71 pathways, 16 international) |
| Outdated records | 0 |
| Qualifications | 148 (45 ITI incl. 44 trades, 43 UG, 30 PG, 10 diploma, 8 certificates, 5 higher secondary, 3 school, 3 professional, 1 doctorate) |
| Specialisations | 50 |
| Occupations | 84 (27 industries) |
| Government / bank / PSU recruitment references | 70 (18 official Kerala PSC) |
| Skills / aliases | 174 / 273 |
| Qualification → occupation mappings | 429 |
| Qualifications named by recruitment rules / structured requirements | 139 / 28 |
| Source records / evidence links (with quoted excerpts) | 28 sources (22 official) / 383 (41) |
| Records rejected by validation | 0 |

## 3. Coverage assessment

| Area | Coverage |
|---|---|
| ITI trades (DGT CTS table) | **Good for the 44 listed trades**; the full CTS catalogue is larger |
| Allied-health degrees (UGC 5th amendment) | **Good** for names and levels; durations missing |
| Kerala PSC | **Started**: 18 official notifications; most common posts not yet covered |
| Other degrees and diplomas | **Incomplete**: legacy names, unverified; UGC 2014 list not extracted |
| Central government (UPSC, SSC, RRB, defence, …) | **Incomplete**: 2 secondary records + 38 legacy unverified |
| Banking | **Incomplete**: 1 secondary + 8 legacy unverified |
| PSUs | **Not researched**: 2 legacy unverified |
| Other states / UTs | **Not researched** (schema ready) |
| Private occupations | **Incomplete**: 84 legacy roles, unverified, no salaries |
| International | **Pointers only**: 11 countries, 5 regulator pathways |
| Skills | **Legacy taxonomy** with aliases; no descriptions or levels |

## 4. Engineering delivered

**Backend**
- `models.py`: 17 kb_* models.
- Migration `0003` (additive only).
- `services/kb_data.py`: schemas, legacy conversion and validation.
- `services/kb_import.py`: idempotent import; nothing deleted; admin overrides kept.
- `services/kb_eligibility.py`: the eligibility engine.
- `routers/kb.py`: the public and admin API.
- `scripts/import_kb.py`: a CLI with dry-run that refuses the real dev DB.
- `main.py`: router registration and import at startup only when the checksum changes (`KB_AUTO_IMPORT`).

**Data**
- `backend/data/kb/curated/*.json` (6 files).
- `backend/data/kb/_phase1_audit.json`.

**Frontend** (`views.js`, `app.js`, `styles.css`, `index.html`)
- **Explore → Education atlas** (`#/atlas`) with six tabs: Education, Jobs, Eligibility checker, Government records, Abroad, Sources.
- **Admin → Government → Knowledge base** (`#/admin/kb`).
- Existing pages are unchanged apart from a new sub-navigation entry.

**Matching integration**
- Government eligibility is kept separate from AI similarity: the engine uses stored rules only.
- The occupation endpoint explains qualification, skills and experience fit.
- The existing private-job matcher was **not** changed.

**Mailer** (earlier today): successful Resend sends are now logged with their message id, and refusals with their reason.

## 5. Test results (all actually run on 2026-12-20)

| Suite | Result |
|---|---|
| Backend `run_tests.py` on SQLite: api, ai, storage_security, backend_audit, **kb (new, 75 checks)**, frontend_static | **6/6 passed** |
| `test_kb.py` on a temporary database on the Neon **test** branch (PostgreSQL 18.7, migrated 0001→0003, dropped afterwards) | **passed** (358 s) |
| Migration 0003 upgrade → downgrade → upgrade (temporary SQLite) | passed |
| Importer: first run, unchanged re-run (skipped), forced re-run (0 changes), refusal of `talentlens.db` (tested on a copy) | passed |
| Playwright, 8 browser/device profiles, full suite incl. 2 new atlas tests | **137 passed, 0 failed, 7 skipped** (the same skip set as before, by design) |

Fixed during testing:
- Two mistakes in my own unit tests.
- An e2e assumption about the order of evidence quotes.
- A real layout bug: a long result badge widened the page to 438 px on a 412 px phone. Badges in the atlas now wrap, and a test checks that no atlas card is clipped.

## 6. Safety confirmations

- `backend/talentlens.db` SHA-256 is still `f73bdd16e8a1b7ba…` (unchanged). No test or import touched it.
- The local server on :8000 runs on the scratchpad copy of the database. Its startup import added kb tables **to the copy only**.
- **Neon production:** no tables (read-only check, 2026-12-20). The operations log shows only compute start and suspend since project creation.
- **Neon test branch:** its own database is still at revision 0002. The temporary test database was dropped and no `ca_test*` databases remain.
- Secrets scan of all new and changed files: clean. `.env` files remain git-ignored.
- Nothing was committed, pushed or deployed.

## 7. What needs you

| Item | Why |
|---|---|
| Approve committing these changes | You asked to approve commits |
| Approve `alembic upgrade head` (0003) on Neon **production** before any deployment that uses PostgreSQL | Production schema change |
| UPSC, SSC and IBPS official notification PDFs | upsc.gov.in returns HTTP 403 to automated access; a browser download lets them be added as official |
| Editorial decisions | Skill alias `gcp`; whether to normalise DGT sector names; whether the legacy salary figures should be hidden in the existing job pages |
| E-mail delivery to addresses other than the Resend account owner | Still needs a verified domain or SMTP (option A or B from earlier) |

## 8. Next recommended steps (in order)

1. Add official central notifications (UPSC CSE, SSC CGL/CHSL, RRB NTPC, IBPS PO/Clerk) from downloaded PDFs.
2. Extend Kerala PSC to the high-demand posts (LDC general, LGS, Village Field Assistant, Police Constable, Staff Nurse, Assistant Engineer).
3. OCR or manually enter the UGC 2014 degree list, then upgrade legacy degree records with an official source.
4. Map ITI and diploma qualifications to occupations (NCS / NSQF qualification files).
5. Add PSU GATE-based recruitments.
6. Add other states' PSCs.
