# Degree Catalogue Report

*As of 2026-12-20. Bachelor's and master's level only; the other levels are covered in EDUCATION_DATABASE_REPORT.md.*

## Counts

| Group | Records | Status |
|---|---|---|
| Legacy degrees carried over (B.Tech ×9, BCA, B.Sc ×4, B.Pharm, BPT, B.Com, BBA, BA, BJMC, B.Des, BHM, LLB, B.Ed, B.Arch, MBBS, BDS; M.Tech, MCA, M.Sc, M.Com, MBA, MA, LLM, MD/MS) | 36 | unverified |
| `btech_generic` grouping record ("B.E./B.Tech, any branch") | 1 | unverified |
| UGC fifth amendment (NCAHP) allied-health degrees | 35 | official |
| UGC third amendment: B.S.R.M.S. | 1 | official |
| Specialisations linked to parent degrees | 50 | unverified |

Of the 50 specialisations, 13 link to an existing legacy degree record (e.g. B.Tech → Computer Science → `btech_cse`), so selecting them opens the full record.

## Officially specified degrees added (UGC Gazette, 27 Aug 2026)

B.Optom; B.MLS and M.MLS (Histology and Cytopathology); B.EMT; M.ACP; B.AOTT and M.AOTT; B.ND (Hons) and Master of Nutrition and Dietetics; Bachelor of Psychology; Bachelor of Medical and Psychiatric Social Work; Master of Medical Social Work; Master of Psychiatric Social Work; B.MRIT and M.MRIT (CT, MR and Breast Imaging); B.RTT and M.RTT; B.Sc. (NMT) and M.Sc. (NMT); M.Sc. (Medical Physics); B.PA and M.PA; B.DTT and M.DT; B.RT and M.RT (Adult Respiratory Care; Neonatal and Paediatric Respiratory Care); B.Sc. and M.Sc. Health Information Management; M.PT in Sports Sciences, Paediatrics and Neonatal Sciences, Obstetrics and Gynaecology Sciences, Oncology Sciences, and Community Rehabilitation Sciences.

The UGC covering letter also states that from 2026-27, M.PT and M.OT are awarded with a specialisation, not as general degrees.

## Rules applied

- A degree is never treated as equivalent to another because the names are similar. Each record has its own id, and eligibility only matches exact ids or explicit parent links (e.g. `btech_cse` → `btech_generic`).
- CA, CS and CMA are stored as `professional` qualifications **without** a rank on the degree ladder, so the checker never treats them as "graduate".
- Every gazette degree has entry requirement "10+2" (bachelor's) or "Bachelor's" (master's), as printed. Subject conditions were not legible and are not invented.

## Not covered

- The UGC 5 July 2014 base list (scanned, not extracted), the first, second and fourth amendments, and M.OT specialisations (garbled in the text layer).
- AYUSH degrees other than Sowa-Rigpa, veterinary (B.V.Sc), Pharm.D, integrated law, design, education, social work and fisheries degrees as separate records.
- Durations for all gazette degrees.
