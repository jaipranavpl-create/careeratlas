# Knowledge-Base Schema Report

*Alembic revision `0003` (`backend/migrations/versions/0003_education_career_knowledge_base.py`). Models live at the end of `backend/app/models.py`.*

## Summary

- Adds **17 new tables**, all prefixed `kb_`. **No existing table or column is changed.**
- Generated with Alembic autogenerate against a temporary SQLite database at 0002, then reviewed.
- Tested upgrade → downgrade → upgrade on a temporary SQLite database, and on a temporary database on the Neon **test** branch through `run_tests.py --postgres` (see the test reports).
- **Not** applied to the real `backend/talentlens.db` or to the Neon production branch.

## Tables

| Table | Purpose | Key constraints |
|---|---|---|
| `kb_sources` | Source register: organisation, title, URL, type (official/secondary/internal), publication and access dates, content hash | PK id |
| `kb_qualifications` | Every education level, degree, trade, diploma and certificate | PK id; self-FK `parent_id`; indexes on level, category, status |
| `kb_specialisations` | Specialisations of a parent qualification | FK qualification_id; optional FK to the matching legacy degree |
| `kb_pathways` | Progression edges (next study, lateral entry) with a condition text | FKs from_id and to_id; UNIQUE(from_id, to_id, kind) |
| `kb_skills`, `kb_skill_aliases` | Canonical skills and unique aliases | alias PK → skill FK |
| `kb_occupations` | Private-sector reference occupations; salary text defaults to "Not verified" | indexes on title, sector, industry, status |
| `kb_occupation_qualifications` | Many-to-many with relation mandatory / accepted / commonly_preferred / substitutable | composite PK |
| `kb_occupation_skills` | Many-to-many | composite PK |
| `kb_recruitments` | Government, bank and PSU recruitment references, notification-specific (category no., cycle, last date, age rule, qualification text, min/max education level) | indexes on organisation, level, state, last_date, status |
| `kb_recruitment_qualifications` | Qualifications named in a notification | composite PK |
| `kb_recruitment_requirements` | Certificates, licences, experience (years), language, subject, physical, nationality and other conditions | FK, index |
| `kb_countries`, `kb_international_pathways` | International pointers (links stored as JSON with their link-check result) | FK country_code |
| `kb_record_sources` | Evidence: entity, source, field and quoted excerpt | UNIQUE(entity_type, entity_id, source_id, field) |
| `kb_dataset_versions` | One row per import: checksum, counts, rejected records | — |
| `kb_audit_log` | Admin status changes and re-imports (user, action, before and after, reason) | FK users ON DELETE SET NULL |

## Design choices

- **Verification on every factual row.** `verification_status` holds one of: official, multi_source, secondary, unverified, outdated, conflicting or rejected. `admin_status` overrides it and is **never** overwritten by a re-import.
- **Nothing is deleted on re-import.** Records missing from a new dataset are marked `outdated`. Link tables are synchronised exactly, so no duplicates appear.
- **JSON only where it fits.** It holds aliases, link lists and a regulator object. All relationships are real tables.
- **SQLite and PostgreSQL.** Only portable types are used (String, Text, Integer, Float, Boolean, DateTime). Dates from notifications are ISO `YYYY-MM-DD` strings, so string comparison is date order on both databases.
- **Local SQLite development** creates the tables automatically (`create_all`). PostgreSQL needs `alembic upgrade head`, as before.
