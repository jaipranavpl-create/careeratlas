# CareerAtlas — Evaluation Report (Phase 7)

Date: 2026-12-18 · Code: git `ec94c97` + uncommitted working tree · All numbers are produced by
scripts in `backend/eval/` and stored in `backend/eval/results/`. **No number in this report was
typed by hand or estimated.**

## 1. What was evaluated

| Component | What it does | Production configuration (Render free) |
|---|---|---|
| Resume parser | PDF/DOCX/TXT → text → skills, degrees, employment, years, age, category, certifications | regex + lexicon (`ENABLE_SPACY=false`) |
| Government eligibility | Deterministic rules: qualification + age limit + category/PwBD relaxation | same |
| Job matching | Ranks 316 private jobs (84 distinct titles) for a parsed profile | hybrid: skills + degree + experience + TF-IDF cosine (50 % semantic weight) |

There is **no trained model** in CareerAtlas. The parser is hand-written rules plus a skill
lexicon (the optional spaCy model is pretrained by its authors and not fine-tuned). So below,
"training" means **rule development**: the data the rules were written against.

## 2. Datasets and how each was used — read this before any number

All resumes are **synthetic** (fictional people, `example.com` e-mails, invented numbers),
written for this evaluation. None is a real person's resume.

| Set | File | Size | Role | Independent? |
|---|---|---|---|---|
| **Development** | `eval/dataset.py` | 36 (16 TXT, 10 DOCX, 10 PDF) | Rules and matching weights were written and adjusted while looking at these results | **No** — this is the "training" set |
| **Tuning (v1)** | `eval/holdout.py` | 12 (4/4/4) | Written as a hold-out and scored once with frozen rules (2026-12-17). The parser was **then changed after looking at its errors** | **No** — it became a tuning set. Only its *first* run was an independent measurement |
| **Held-out (v2)** | `eval/holdout_v2.py` | 24 (8/8/8) | Written 2026-12-18 **after** the parser/matcher code hashes were recorded (`eval/results/FREEZE_holdout_v2.sha256`); scored **once**; no code was changed afterwards | **Yes** (with the caveats in §6) |

Freeze verification: immediately before the v2 run, `sha256sum -c` confirmed that
`nlp_parser.py`, `catalog.py`, `resume_entities.py`, `matcher.py`, `semantic.py` and
`data_bundle.json` were byte-identical to the recorded hashes. The two eval scripts were edited
only to add the `holdout2` set selector (scoring code unchanged).

Labelling conventions are documented at the top of each dataset file (canonical taxonomy skills
named in the text or by obvious alias; years = union of month intervals with Present = Dec 2026;
government eligibility = the notification's codified rule).

## 3. Resume parsing results

Micro-averaged precision / recall / F1. Job titles, companies and certifications use fuzzy
token matching (Jaccard ≥ 0.6 or subset); an "employment entry" is correct only when title
**and** company both match.

### 3.1 Headline: independent held-out v2 (first and only run, production configuration)

| Field | Precision | Recall | F1 | tp / fp / fn |
|---|---|---|---|---|
| Skills | 0.921 | 0.978 | **0.949** (95 % CI 0.921–0.974) | 175 / 15 / 4 |
| Degrees | 0.927 | 0.974 | 0.950 | 38 / 3 / 1 |
| Job titles | 0.977 | 0.894 | 0.933 | 42 / 1 / 5 |
| Companies | 0.933 | 0.894 | 0.913 | 42 / 3 / 5 |
| Employment entries (title + company) | 0.889 | 0.851 | **0.870** | 40 / 5 / 7 |
| Certifications | 0.778 | 1.000 | 0.875 | 7 / 2 / 0 |

| Field | Result |
|---|---|
| Total experience | MAE 0.071 years; within ±0.5 y: 95.8 % (95 % CI 87.5–100 %); within ±1 y: 100 % |
| Age (9 resumes state it) | 8 / 9 exact (88.9 %) |
| Reservation category | 24 / 24 |
| Government eligibility decisions | 44 / 44 (100 %) |
| Skills F1 by format | TXT 0.969 · DOCX 0.980 · PDF 0.908 |
| Extraction failures | 0 / 24 |

spaCy on vs off: **identical numbers on every field** (both runs in `eval/results/`). On this
data spaCy adds no measurable value, which supports leaving it off on the free tier.

CIs are percentile bootstrap over resumes (10 000 resamples, seed 7). With n = 24 they are wide;
treat differences of a few points between sets as noise.

### 3.2 All three sets side by side

| Metric | Development (36) — rules built here | Tuning v1 (12), FIRST run with frozen rules | Tuning v1 (12), after tuning on it | **Held-out v2 (24)** |
|---|---|---|---|---|
| Skills F1 | 0.981 | 0.793 | 0.961 | **0.949** |
| Degrees F1 | 1.000 | 0.974 | 1.000 | **0.950** |
| Job titles F1 | 0.992 | 0.909 | 0.957 | **0.933** |
| Companies F1 | 0.984 | 0.884 | 0.933 | **0.913** |
| Employment entries F1 | 0.984 | 0.864 | 0.913 | **0.870** |
| Certifications F1 | 1.000 | 0.800 | 0.800 | **0.875** |
| Years within ±0.5 y | 97.2 % | 83.3 % | 100 % | **95.8 %** |
| Govt eligibility accuracy | 100 % (68) | 100 % (16) | 100 % (16) | **100 % (44)** |

(Development and tuning columns: spaCy on, from `parse_dev_final.json`,
`parse_holdout_FIRST_RUN_frozen_rules.json`, `parse_holdout_final.json`.)

How to read this:
* The development and "after tuning" columns are **optimistic by construction** and must not be
  quoted as accuracy.
* The two independent measurements are the v1 first run (0.793 skills F1, 12 resumes, rules of
  2026-12-17 morning) and v2 (0.949, 24 resumes, current rules). The current parser is clearly
  better than the one v1 first measured, but v2 is **somewhat lower than the development set** on
  employment entries (0.870 vs 0.984) and degrees (0.950 vs 1.000): the expected generalisation gap.

### 3.3 Error analysis on v2 (documented, deliberately NOT fixed)

Fixing these now would make v2 a tuning set too. They are the backlog for the next rules
iteration, which must then be measured on a new set (v3).

| Pattern | Resumes | Effect |
|---|---|---|
| Inline `Certification: X` / `Certifications: X` keeps the label → duplicate certificate | v02, v18 | both certification false positives |
| "High School" (10th) missed; "Higher Secondary" read as 10th | v04, v10 | degree fn + fp |
| "B.A. LL.B." and "BA in Journalism … (BJMC)" also emit generic `ba` | v12, v20 | 2 degree false positives |
| Long-form date of birth ("10 January 2000") not parsed | v14 | the one age miss |
| Role and company on one line with " - " / " @ " separators in PDFs; prose lines taken as company | v13, v20, v21, v24 | most employment-entry errors |
| Second job written as prose "… worked as X at Y (dates)" | v02 | missed entry; years 4.9 vs 5.75 |
| Over-inference of skills from context words ("manufacturing", "sales", "research", "operations management", "budgeting") | v04, v06, v07, v12, v14, v15, v17, v18 | most of the 15 skill false positives |
| "Led a team" → `leadership` instead of `team management`; "Contract Law"/"Legal Research" missed | v03, v12 | skill fn |

## 4. Job-matching (ranking) results

For each resume, all 316 jobs are scored and collapsed to distinct titles. A title counts as
relevant if it is in the resume's hand-labelled `relevant_roles` (v2: 2.58 per resume on average).
P@5 is therefore capped well below 1 and should not be compared with search-engine numbers.

Important: the production weights ("50 % semantic") were **chosen after looking at dev + v1
results**, so only the v2 column is independent for the weights as well.

### 4.1 Pure score order, held-out v2 (24 resumes)

| Configuration | P@1 | R@5 | R@10 | MRR | nDCG@10 |
|---|---|---|---|---|---|
| Rules only (skills + degree + experience) | 0.917 | 0.896 | 0.957 | 0.958 | 0.916 |
| TF-IDF only | 1.000 | 0.949 | 0.992 | 1.000 | 0.968 |
| **Hybrid TF-IDF, current weights (production)** | **1.000** | **0.935** | **0.981** | **1.000** | **0.960** |
| Hybrid SBERT, current weights (needs ≥ 1–2 GB RAM) | 1.000 | 0.949 | 0.981 | 1.000 | 0.952 |

Same production configuration on the other sets: development nDCG@10 0.881, tuning v1 0.918.

### 4.2 As the app displays it ("fit" bucket first, then "stretch"), held-out v2

| Configuration | P@1 | R@5 | R@10 | MRR | nDCG@10 |
|---|---|---|---|---|---|
| Hybrid TF-IDF, current weights (production) | 0.958 | 0.785 | 0.818 | 0.958 | 0.837 |

Findings:
* On v2, hybrid TF-IDF is not better than TF-IDF alone (nDCG 0.960 vs 0.968; with n = 24 this is
  within noise). The extra rules mostly matter for eligibility and explanations, not ranking.
* SBERT gives **no measurable gain** over TF-IDF here, which supports the TF-IDF choice for the
  512 MB tier.
* The bucket display lowers R@10 from 0.981 to 0.818: relevant roles that land in the "stretch"
  bucket are pushed below all "fit" roles. This is a product choice, not a bug, but it is the
  largest measurable ranking cost. Worth revisiting.
* Latency (this laptop, after warm-up): production hybrid ≈ 55 ms per resume against 316 jobs;
  first SBERT call 8.5 s cold. In the production smoke test, the first `/api/matches` took 2.6 s
  (cold TF-IDF build).

## 5. Reproduce

```bash
cd backend
# parsing, independent held-out set, production configuration
ENABLE_SPACY=false python eval/run_parse_eval.py --set holdout2 --json out.json
# matching, all sets (needs requirements-ml.txt for the SBERT rows)
ENABLE_SBERT=true python eval/run_match_eval.py --json out.json
```

Result files: `parse_holdout_v2_FIRST_RUN_production_nospacy.json`,
`parse_holdout_v2_FIRST_RUN_spacy.json`, `match_eval_with_holdout_v2_FIRST_RUN.json` (v2), and the
earlier dev / v1 files. Re-running v2 now is a reproduction, not a new independent measurement.

## 6. Limitations (honest scope)

1. **Synthetic data only.** No real, consented resumes were available. Real resumes have
   scanned PDFs (no OCR here), multi-column layouts, tables, photos and non-English text. Expect
   lower real-world numbers, especially for PDFs (already the weakest format: 0.908 skills F1).
2. **Same author for text and labels.** The v2 resumes and labels were written by the same
   assistant that had seen the taxonomy names (not the parser's synonym patterns). A second,
   independent annotator and inter-annotator agreement are still missing.
3. **Small n.** 24 held-out resumes; CIs in §3.1. Per-format numbers rest on 8 resumes each.
4. **Relevance labels are subjective** (which roles "fit" a resume) and set by the same author.
5. **Government rules are the codified simplification** (qualification level, degree list, age
   and relaxation). Real notifications add percentage cut-offs, attempts, domicile, physical
   standards and cut-off dates that are not modelled; 100 % here means "matches the codified
   rule", not "legally eligible".
6. No fairness or bias analysis (e.g. by gender-coded names, region, category) has been done.

## 7. Recommended next steps

1. Collect 50–100 real resumes with explicit consent (or a licensed public dataset), annotated by
   two people; report agreement; keep a sealed test split.
2. Fix the §3.3 patterns, then measure on a **new** held-out set v3 written after the fix.
3. Add OCR (e.g. Tesseract) only if real data shows scanned PDFs are common.
4. Revisit the fit/stretch display ordering (§4.2).

## Addendum 2026-12-20 — code changes after the v2 freeze

The backend audit (BACKEND_AUDIT.md) changed three frozen files, so their hashes no longer match
`eval/results/FREEZE_holdout_v2.sha256` (the freeze file was left untouched as a record):

* `app/services/nlp_parser.py` — file-extraction hardening only (PDF page cap, encrypted /
  damaged files, DOCX zip checks, text cap); **no parsing rule changed**.
* `app/services/matcher.py` — added the `eligibility` block, admin-configurable age relaxation
  (same default values), and `score_private`/`score_govt` helpers; **score formula unchanged**.
* `app/services/semantic.py` — `usedforsecurity=False` on the SHA-1 cache key.

`eval/run_parse_eval.py` and `eval/run_match_eval.py` also differ from the freeze hashes; they
were **not** modified in the 2026-12-20 session (they were already modified in the working tree
when it started).

Re-run on 2026-12-20 with the changed code (production config, no spaCy, TF-IDF): hold-out v2
and all-48 parser metrics are **identical on all 68 metrics** to
`parse_holdout_v2_FIRST_RUN_production_nospacy.json` / `parse_all_without_spacy.json`, and the
match evaluation is **identical on all 684 non-SBERT quality metrics** to
`match_eval_with_holdout_v2_FIRST_RUN.json`. The v2 numbers therefore still describe the
current code's behaviour. Since v2 has now been scored more than once, treat it as a regression
check rather than an untouched hold-out for any future rule changes, and write a new
independent set (v3) before tuning again.
