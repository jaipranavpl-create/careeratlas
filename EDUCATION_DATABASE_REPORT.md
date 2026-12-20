# Education Database Report

*Actual dataset state on 2026-12-20, checksum `d38d2f651e71…`. Source files: `backend/data/kb/curated/qualifications.json`, `pathways.json` and `specialisations.json`, plus the legacy bundle `backend/app/data_bundle.json`.*

## Counts

| Level | Officially sourced | Unverified | Total |
|---|---|---|---|
| School (Std VII, Class 8, Class 10/SSLC) | 3 | 0 | 3 |
| Higher secondary (Class 12 any stream, VHSE, three legacy streams) | 2 | 3 | 5 |
| ITI (umbrella record + 44 DGT trades) | 45 | 0 | 45 |
| Diploma / polytechnic | 2 | 8 | 10 |
| Undergraduate | 15 | 28 | 43 |
| Postgraduate | 22 | 8 | 30 |
| Doctorate | 0 | 1 | 1 |
| Professional (CA, CS, CMA) | 0 | 3 | 3 |
| Certificates and licences used by recruitment rules | 8 | 0 | 8 |
| **Total qualifications** | **97** | **51** | **148** |

| Other education records | Count | Status |
|---|---|---|
| Specialisations (B.E./B.Tech, B.Sc, BA, MBA, M.Sc, M.Tech) | 50 | all unverified |
| Progression pathways | 88 | 17 officially sourced, 71 unverified |
| — of which lateral entry (Diploma → B.Tech, ITI → Diploma) | 2 | unverified |
| Rejected records at import | 0 | — |

## What "officially sourced" means here

- **ITI trades (44):** the DGT *old_cts_details* table (dgt.gov.in, page dated 19-12-2026). Each trade carries its duration, entry qualification, NSQF level, sector and engineering/non-engineering type exactly as listed.
- **Allied-health degrees (35) and B.S.R.M.S.:** the UGC Specification of Degrees fifth amendment (Gazette of India, 27 Aug 2026; NCAHP degrees) and third amendment (14 Oct 2021). Names and levels only; the duration column was not legible in the text layer, so durations are empty.
- **School levels, VHSE, Diploma in Civil Engineering, Diploma in Printing Technology and 8 certificates/licences:** these are named in official Kerala PSC notifications. Only their **existence as a qualification named in that rule** is officially sourced; programme details are not.

## What is unverified, and why

- **The 47 legacy degrees** (B.Tech branches, BCA, B.Com, MBA, MBBS, PhD, …). The UGC 2014 base list could not be machine-read (it is a scanned PDF), so these names were **not** checked against it. They stay `unverified`.
- **Specialisation lists:** these are common branch names (the brief's own examples), but no source was fetched for them.
- **Most progression pathways** (e.g. B.Sc → M.Sc, Plus Two Science → MBBS). Admission rules vary by university and state, so each pathway shows its condition text, such as "entrance exams apply", instead of a firm rule.

## Questions the database can answer now

| Question | Coverage |
|---|---|
| What can I study after Class 10? | Plus Two streams, VHSE, ITI (with each trade's entry rule), polytechnic diploma |
| What jobs after ITI? | Government references accepting Class 10 / ITI-level rules. ITI-specific private occupations are **not yet mapped** |
| What after Plus Two Science / Commerce / Humanities? | Degree options per stream, all unverified routes with conditions |
| Higher studies after a degree? | Common progressions (UG → PG → PhD) and allied-health bachelor's → master's |

## Gaps (not complete)

- The UGC 2014 base degree list needs OCR or manual entry.
- AICTE diploma and degree branch lists, NCVT/SCVT distinctions beyond the DGT table, state board lists, NMC/BCI/PCI/INC course lists and fisheries, education or social-work degrees in detail were **not collected**.
- The DGT page lists 44 trades; the full CTS catalogue is larger. The other trades are not yet included.
