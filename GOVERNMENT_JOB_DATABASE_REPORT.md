# Government Job Database Report

*As of 2026-12-20. Kerala details are in KERALA_PSC_DATABASE_REPORT.md and PSUs in PSU_DATABASE_REPORT.md.*

## Counts (`kb_recruitments`: 70 records)

| Type | Official | Secondary | Conflicting | Unverified (legacy) | Total |
|---|---|---|---|---|---|
| Central (UPSC, SSC, Railways, Defence, ISRO, DRDO, …) | 0 | 1 (SSC CGL 2026) | 1 (UPSC CSE 2026) | 38 | 40 |
| State | 18 (Kerala PSC) | 0 | 1 (Kerala LDC 182/2026) | 0 | 19 |
| Banking | 0 | 1 (IBPS PO/MT-XVI 2026) | 0 | 8 | 9 |
| PSU | 0 | 0 | 0 | 2 | 2 |
| **Total** | **18** | **2** | **2** | **48** | **70** |

Also recorded: 139 named-qualification links, 28 structured extra requirements, and 383 evidence/source links (41 of them with quoted excerpts). 21 notifications have a last date that has passed and are shown as *Closed — reference only*. 49 have no verified date.

## Central government: what happened

- **UPSC:** the official site returned HTTP 403 to automated requests, so the Civil Services Examination 2026 record uses two secondary sources. They agree on age 21–32 (as on 1 Aug 2026) and "a graduate degree", but **disagree on the PwBD age relaxation**. The record is marked `conflicting` and both statements are kept.
- **SSC CGL 2026 and IBPS PO 2026:** secondary only. IBPS's education rule was not stated in the sources read, so it is **left empty**; the checker then says *insufficient information* instead of assuming "any graduate".
- **The 48 legacy entries** (UPSC, SSC, RRB, banks, defence, teaching, health, …) are imported as `unverified`. They have no source or notification date, and their vacancy numbers are **not** imported. The checker gives no verdict for them, only a labelled provisional reading.

## Eligibility engine

`POST /api/kb/eligibility` (also the *Eligibility checker* tab in the app) returns one of six results per record:

| Result | When |
|---|---|
| Eligible | Every recorded rule is met |
| Eligible with additional certification | Education level met; a named certificate or licence was not declared |
| Eligible with additional experience | Education level met; required service or experience was not declared |
| Eligible only with a specific subject, language or specialisation | Met, but a subject or language condition must be confirmed |
| Not eligible | A recorded rule is clearly not met: education, age, or a "must not hold" upper limit |
| Insufficient information | Rule missing, equivalence not established, or the record is unverified, outdated or rejected |

Every result lists the rules **met**, **not met** and **still needed**, the **conditions** to confirm and **notes**. It also shows the record's verification status, the application window (open, closed or unknown) and the quoted evidence with links. AI similarity scores are not used anywhere in this engine.

**Deliberate limits:**
- Category age relaxations are not applied automatically.
- ITI or diploma is never assumed equivalent to Plus Two.
- A higher degree is never assumed to satisfy a post that names a specific lower qualification.
- CA, CS and CMA are not treated as graduate degrees.

## Gaps (incomplete)

- No official central notification was extracted this session. The next step is to download official PDFs from upsc.gov.in, ssc.gov.in, the RRB sites and ibps.in in a normal browser and add them (IMPORT_GUIDE.md).
- No exam patterns, syllabus links, physical or medical standards for central posts, or pay levels from official pay rules yet.
- Other states' PSCs: the schema supports them; no data collected.
