# Kerala PSC Database Report

*Actual results as of 2026-12-20. Kerala is the first state implemented in detail; the schema (`kb_recruitments.level = 'state'`, `state`) supports every state and Union Territory.*

## What was collected

| Item | Count |
|---|---|
| Kerala PSC notification PDFs downloaded from keralapsc.gov.in | 18 |
| Records created from them (status `official`) | 18 |
| Additional record from a secondary source (LD Clerk Cat. 182/2026, status `conflicting`) | 1 |
| Quoted evidence excerpts (qualification + age per official record) | 36 |
| Structured extra requirements (certificates, licences, experience, language, physical) | 25 |
| Notifications whose last date has passed (shown as *Closed — reference only*) | 18 of 18 official |

## Method

1. The PDF links came from a web search restricted to official Kerala PSC URLs (`keralapsc.gov.in/sites/default/files/...`).
2. Each PDF was downloaded and its text layer extracted locally with `pypdf`. Every file had a usable text layer.
3. Post name, category number, pay scale, age rule, qualification text and last date were pulled from the numbered fields of each notification. Qualification and age text are stored verbatim as evidence.
4. Structured rules (minimum/maximum education level, named certificates, years of service) were then written by hand from those quotes. Where a rule could not be expressed safely it was left as text and the checker returns *insufficient information*.

## Records

| Id | Post | Category no. | Type | Open only to | Pay | Age | Qualification (as published, abridged) | Last date | Status |
|---|---|---|---|---|---|---|---|---|---|
| `kpsc-121-2026` | Clerk (Kannada & Malayalam Knowing) | 121/2026-123/2026 | NCA (fourth) | Latin Catholic/Anglo Indian, Hindu Nadar and SIUC Nadar candidates only; Kasaragod district | ₹26,500–60,700 | 18–43 | 1 A Pass in SSLC or its equivalent examination. 2 Working Knowledge of both Kannada and Malayalam languages. (G.O(Ms) No. 68 dated 15.01.1965) | 2026-09-02 | official |
| `kpsc-113-2026` | Lower Division Clerk (Society Category) | 113/2026 | NCA (fourth) | Employees of member societies of the Kerala State Co-operative Coir Marketing Federation | ₹14,140–27,940 | 18–50 | (1) Must have 3 years regular service in any cadre in the Member Societies affiliated to the Kerala State Co-operative Coir Marketing Federation Limited. Candidates selected und… | 2026-09-02 | official |
| `kpsc-831-2025` | Lower Division Clerk | 831/2025 | NCA (first) | Latin Catholic/Anglo Indian candidates only | ₹27,200–73,600 | 18–39 | Degree in any Descipline | 2026-02-04 | official |
| `kpsc-02-2026` | I Grade Overseer / I Grade Draftsman (Civil) | 02/2026 | Recruitment from among serving staff | Serving Second Grade Overseers/Draftsmen and other listed cadres only | ₹37,400–79,000 | 18–no upper | 1. Diploma in Civil Engineering of the Kerala University or Diploma recognised by Government as equivalent thereto. In addition to the above, in the case of Second Grade Oversee… | 2026-04-01 | official |
| `kpsc-20-2026` | Junior Assistant | 20/2026 | Direct recruitment | — | As prescribed by the company | 18–40 | i) Degree in any discipline from a recognised University. ii) Diploma in Computer Application of minimum six months duration from a Government recognized Institute. | 2026-06-03 | official |
| `kpsc-16-2026` | Guard | 16/2026 | NCA (first) | Scheduled Caste ex-servicemen only | ₹16,500–35,700 | 21–50 | i) Pass in Standard VII or equivalent. ii) Not less than 3 years experience in the Armed Force viz., Army, Navy or Air Force. iii) Knowledge of Cycling. iv) Height – 168 cm v) c… | 2026-04-29 | official |
| `kpsc-757-2025` | Assistant Grade II (by transfer from Factory Clerks) | 757/2025 | Recruitment by transfer | Factory clerks of the Kerala State Cashew Development Corporation only | ₹16,175–27,375 | conflicting / not recorded | 1. Pass in S.S.L.C. 2. 4 years service as Factory clerk in the Kerala State Cashew Development Corporation Limited. | 2026-02-04 | official |
| `kpsc-631-2025` | Lower Division Typist | 631/2025 | Direct recruitment | — | ₹26,500–60,700 | 18–36 | (1) Pass in SSLC or its equivalent. (2) Lower Grade Certificate in KGTE Malayalam Typewriting or its equivalent. (3) Lower Grade Certificate in Typewriting English(KGTE) and Com… | 2026-02-04 | official |
| `kpsc-18-2026` | Security Guard / Security Guard Grade II / Watcher Grade II | 18/2026 | NCA (first) | SCCC community only | As prescribed by the concern | 18–50 | 1. Pass in Standard VII (New) or its equivalent Examination. 2. Not less than 3 years experience in the Armed forces viz. Army/ Navy/ Air Force 3. Knowledge of Cycling. 4. Heigh… | 2026-04-29 | official |
| `kpsc-03-2026` | Executive Assistant | 03/2026 | Direct recruitment | — | ₹37,400–79,000 | 18–36 | i) Degree in any discipline from a recognized University. ii) Higher Grade Certificate in Typewriting (English) KGTE or equivalent. iii) Lower Grade Certificate in Typewriting (… | 2026-04-01 | official |
| `kpsc-781-2025` | Binder Grade II | 781/2025 | Direct recruitment | — | ₹24,400–55,200 | 18–36 | (1) Pass in Standard VII(New) or its equivalent qualification. (2) Pass in Madras Government Technical Examination or Kerala Government Technical Examination (Lower) in Book Bin… | 2026-02-04 | official |
| `kpsc-91-2026` | Survey Lascars, Depot and Watch Station Watchers, Plantation Watchers and Maistries etc. | 91/2026 | Direct recruitment | — | ₹23,000–50,200 | 18–40 | Educational : Should have passed standard VII and should not have acquired graduation. | 2026-09-02 | official |
| `kpsc-126-2026` | Driver Gr. II (LDV) / Driver-cum-Office Attendant (LDV) | 126/2026 | NCA (first) | Community-restricted NCA notification (see source) | ₹25,100–57,900 | 18–46 | i) A Pass in Standard VII/IIIrd Form. ii) Must posses valid Driving Licence of three years standing to drive light motor vehicle with Drivers Badge. iii) Proficiency in driving … | 2026-09-02 | official |
| `kpsc-736-2025` | Binder | 736/2025 | Direct recruitment | — | ₹26,500–60,700 | 18–39 | 1) Pass in SSLC or its equivalent examination. 2) NCVT Certificate in Book Binding; OR Pass in Kerala Government Technical Examina- tion in Book Binding (Lower); OR MGTE (Lower) | 2026-02-04 | official |
| `kpsc-760-2025` | Typist Grade II | 760/2025 | Direct recruitment | — | As prescribed by the companies | 18–36 | (1) Pass in SSLC or equivalent. (2) Typewriting English (Higher) KGTE/ MGTE and Computer Word Processing or its equivalent. (3) Typewriting Malayalam (Lower ) KGTE or its equiva… | 2026-02-04 | official |
| `kpsc-92-2026` | Assistant Professor (Kayachikitsa) | 92/2026 | Special recruitment | Scheduled Tribe candidates only | As per UGC norms | 20–50 | 1. A Post graduate Degree in Ayurveda in the concerned subject from any of the Universities in Kerala or from any other University recognized by any of the Universities in Keral… | 2026-09-02 | official |
| `kpsc-628-2025` | Copy Holder (Kannada) | 628/2025 | Direct recruitment | — | ₹27,900–63,700 | 18–36 | 1. Pass in S.S.L.C. or equivalent qualification with Kannada as first language AND 2. (a) Diploma in Printing Technology of a recognized institution OR (b) Pass in KGTE/MGTE in … | 2026-02-04 | official |
| `kpsc-110-2026` | Sales Assistant Gr. II (Society Category) | 110/2026-112/2026 | NCA (fifth) | Employees of member societies of the Kerala State Co-operative Coir Marketing Federation | ₹15,190–30,190 | 18–50 | 1 Must have 3 years regular service in any cadre in the Member Societies affiliated to the Kerala State Co-operative Coir Marketing Federation Limited. Candidates selected under… | 2026-09-02 | official |
| `kpsc-182-2026` | LD Clerk (Cat. 182/2026) | 182/2026 | Direct recruitment (reported) | — | — | conflicting / not recorded | Plus Two or equivalent with DCA of at least six months from an approved institution (as reported). | — | conflicting |
## Notable rules captured exactly

- **Upper qualification limit:** Survey Lascars / Watchers (Forest, Cat. 91/2026) require Standard VII and that the candidate *"should not have acquired graduation"*. The checker marks graduates **not eligible** for this post.
- **Community-restricted NCA and special recruitments** (e.g. Cat. 121–123/2026, 831/2025, 16/2026, 18/2026, 92/2026) are stored with an *Open only to* condition. The checker never treats them as open to everyone.
- **Recruitment by transfer** (Cat. 757/2025, 02/2026) and **society-category** posts (113/2026, 110–112/2026) need service in a specific employer. These come out as *eligible with additional experience* at best.
- **Equivalent and higher qualifications:** every notification says Government-declared equivalent qualifications, and qualifications that "pre-suppose" the prescribed one, are also accepted. The checker does not guess this. A higher degree against a post naming a specific diploma returns *insufficient information*.
- **Age relaxations** for OBC/SC/ST and other groups are noted in the age text but **not** applied automatically.

## Not covered (incomplete)

- Only the 18 notifications surfaced by the search were processed. Kerala PSC publishes hundreds of notifications a year; the posts named in the brief (Village Field Assistant, Village Officer, LGS, Secretariat Assistant, Police Constable, Sub Inspector, Assistant Engineer, Staff Nurse, teachers) are **not yet in the dataset**.
- District-wise vacancy numbers, the exam syllabus and the selection procedure were not extracted.
- The general LD Clerk notification (Cat. 182/2026) was not found on the official site. It is kept as a `conflicting` secondary record because its age range is uncertain.

**To continue:** download further notifications from keralapsc.gov.in, add a source entry to `backend/data/kb/curated/sources.json` and a record to `recruitments.json`, then run `python scripts/import_kb.py --dry-run` (see IMPORT_GUIDE.md).
