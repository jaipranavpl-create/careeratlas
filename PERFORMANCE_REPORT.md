# Backend Performance Report: Phase 4

*2026-12-20, this Windows machine, synthetic data only. "Before" is commit `c714834`, measured from a temporary git worktree with the same scripts and the same Python environment. Frontend performance is in FRONTEND_PERFORMANCE_REPORT.md.*

## 1. Before and after

| Measurement | Before | After | Note |
|---|---|---|---|
| Chunked upload with no Content-Length (raw socket, real uvicorn server) | **200 MB accepted** with no response (probe stopped at its 200 MB cap) | **413 after 5.1 MB** | The resource-exhaustion fix |
| `GET /api/health`, median of 300 (in-process) | 3.08 ms | 3.17 ms | Request id + metrics overhead ≈ 0.1 ms |
| `GET /api/kb/stats` | 8.10 ms | 8.07 ms | Same |
| `GET /api/jobs/private?limit=20` | 9.83 ms | 10.45 ms | +0.6 ms |
| `GET /api/notifications` (authenticated) | 6.14 ms | 7.57 ms | +1.4 ms; single run, run-to-run noise on this machine is about ±1 ms |
| `POST /api/auth/login` (success), median of 10 | 61 ms | **306 ms** | **Intended:** PBKDF2 raised from 150k to 600k iterations (OWASP). It also slows offline guessing of a leaked hash 4× |
| Identical AI feature request, repeated | 1 provider call each time | **0 provider calls** (served from cache) | Saves quota and cost; with the mock provider, latency isn't meaningful to compare |
| Hot queries on 200k-row tables | 0.5–0.65 ms median | unchanged | No index change was needed (DATABASE_OPTIMIZATION_REPORT.md) |
| Queries per request as data grows | constant | constant | No N+1 found |

## 2. Investigated: no change was justified

| Item | Finding |
|---|---|
| Slow queries / missing indexes | None at 200k rows; all hot queries use an index |
| Large API responses | Lists are paginated; `/api/jobs/private` without `limit` returns all ~316 jobs (the frontend needs them for filtering), which is acceptable at this size |
| Model loading | spaCy and SBERT are lazy and off in production; the TF-IDF matcher is fitted per request batch |
| Repeated NLP processing | Duplicate resume uploads are detected by SHA-256 and not re-parsed (existing) |
| Embeddings | Cached in memory, plus an optional disk cache (existing; `semanticCache` in health) |
| Blocking work | Parsing and AI run in the thread pool (`def` endpoints) with time budgets; e-mail runs after the response |
| Connection leaks | One session per request, always closed; background jobs open and close their own |
| Redis / task queue | **Not added.** One instance, small load; in-process structures are isolated behind small modules for later replacement |

## 3. Runtime visibility (new)

`GET /api/admin/system-health` → `api.slowestRoutes`: per route template count, 4xx, 5xx, p50, p95 and max over the last 500 requests, plus uptime. Use it after deployment to find real hot spots instead of guessing.

## 4. Not measured

- Production latency on Render and Neon (network round trips will dominate: Neon is about 5–40 ms per query from Render's region).
- Concurrency and throughput (no load test was run). Recommended before launch: a short k6 or Locust run against a staging deployment with the Neon test branch.
- Memory on Render (`process.memoryPeakMb` in system health reports it on Linux).
