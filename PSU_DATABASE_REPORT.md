# PSU Database Report

*As of 2026-12-20.*

## Current state: not researched in this session

| Item | Count |
|---|---|
| PSU recruitment records | 2 (legacy, unverified: "Maharatna PSUs" and "CAG / PSUs") |
| GATE-based PSU recruitment records with an official source | 0 |
| Non-GATE PSU recruitment records with an official source | 0 |
| Public-sector bank and insurance records | 9 under `bank`: 8 legacy unverified + IBPS PO 2026 secondary |

No ONGC, IOCL, NTPC, BHEL, SAIL, GAIL, POWERGRID, BEL, HAL or Coal India notification was fetched or verified. The two legacy PSU entries are generic references without a source. The checker gives no verdict for them.

## Ready for data

- `kb_recruitments.level = 'psu'` exists. Records can name the exact qualifications per discipline (`kb_recruitment_qualifications`) and add requirements such as a valid GATE score (`kind = 'other'`) or a minimum percentage.
- GATE versus non-GATE recruitment can be shown through `notification_kind` (e.g. "GATE-based recruitment of Executive Trainees") and the requirement text.

## To continue

1. Download each PSU's current recruitment advertisement from its official careers page.
2. Add a source entry (`source_type: official`) and a recruitment record, with the disciplines accepted, the GATE paper if required, the age limit and reference date, and the last date.
3. Run `python scripts/import_kb.py --dry-run`, then import (IMPORT_GUIDE.md).
