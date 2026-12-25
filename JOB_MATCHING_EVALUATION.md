# Job Matching: Formula and Evaluation

*Phase 4, 2026-12-20. The full evaluation method, dataset and per-resume results are in EVALUATION_REPORT.md; this document gives the scoring formula and the Phase 4 change.*

## 1. Scoring formula (private-sector roles)

For candidate profile *P* and job *J*:

```
skills      = (Σ over required skills: 1 if held, 0.5 if a related skill is held, else 0) / #required
semantic    = calibrated similarity of resume text and job text (TF-IDF cosine, or SBERT when enabled)
degree      = 1 if P holds a listed degree, else 0.45 / 0.3 / 0.1 depending on P's education level
experience  = 1 if years ≥ minExp (gently reduced after 6+ years over), else 1 − (shortfall / 3), floor 0
weighted    = 100 × (0.30·skills + 0.50·semantic + 0.10·degree + 0.10·experience)
              (without a semantic engine: 0.60·skills + 0.20·degree + 0.20·experience)
preferred   = 5 × (preferred-skill coverage)            ← Phase 4, bonus only
score       = clamp(round(weighted + preferred) − seniority_penalty, 1, 98)
```

- **Mandatory vs preferred:**
  - Regulated professional degrees (for example MBBS or LLB) are **mandatory**: a candidate without one is in bucket `none`, whatever the score.
  - Listed degrees are otherwise **preferred** (partial credit).
  - Required skills drive the skill score.
  - **Preferred skills (new)** only ever add up to 5 points: a candidate missing all of them scores exactly as if none were listed (tested). A skill listed as both is treated as required.
- **Eligibility is reported separately** (`eligibility.mandatory` / `advisory`). A high similarity score never makes an ineligible candidate eligible.
- **Entry-level vs experienced:**
  - Experience fit is relative to the job's `minExp`, so entry-level jobs (`minExp` 0) never penalise freshers.
  - Experienced candidates on much more junior roles get a seniority penalty (2+ levels below).
  - Buckets: `fit` when the candidate meets experience (½-year tolerance); `stretch` when short by up to 4 years.
- **Explanation:** every result carries:
  - `components` (value, weight and points per factor, plus `preferred` when present);
  - matched, related and missing skills;
  - degree and experience lines;
  - seniority;
  - semantic similarity.
- **No duplicates:** one result per job id. Lists are sorted by score and paginated (`limit`/`offset` on `/api/jobs/private`).
- **Not used:** location compatibility. The job location is shown, but candidate location preference isn't captured yet.

Government roles use their own formula: skills 30–35%, specialisation/qualification 37–40% and age 25%, with **eligibility decided by rules** (age with category relaxation, qualification level, must-hold degrees).

## 2. Evaluation

Labelled dataset (from EVALUATION_REPORT.md):
- synthetic resumes (dev, plus two frozen hold-outs) with relevant-role labels;
- ranking metrics: MRR, P@5, nDCG@10.

**Phase 4 regression check:** `eval/run_match_eval.py` was re-run with the production configuration (TF-IDF, no spaCy) and compared value by value with the frozen first run.

| Compared | Differences |
|---|---|
| 2 126 quality values (per-resume top-5, MRR, aggregates) present in both runs | **0** |
| SBERT configurations | not re-run (SBERT is off in production; model not loaded on this machine) |

The preferred-skill bonus therefore changes nothing for existing jobs, which have none. Its effect on ranking quality can't be measured until jobs with real preferred-skill lists exist. That evaluation needs labelled data from recruiters (open).

## 3. Known limitations

- Weights were chosen and validated on synthetic resumes; real-applicant outcomes (shortlists and hires) are needed to calibrate them properly.
- TF-IDF word weights are learned once from the built-in catalogue (2026-12-25), so one candidate and one job have the same score on every page. Before, they were fitted per request and the score changed with the list. Ranking quality on the labelled sets did not change beyond noise (held-out nDCG@10 0.960 before, 0.958 after). Words that appear only in new postings all get the highest weight.
- There is no location matching.
