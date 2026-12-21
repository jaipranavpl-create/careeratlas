# Phase 3 Implementation Report: Premium 3D Design & Motion

*2026-12-20. Branch `phase3-premium-design`, created from `backend-production-hardening` at `291f62f`. Uncommitted, not pushed, not deployed.*

## 1. Summary

CareerAtlas now has:
- a dependency-free 3D career constellation in the landing hero;
- a premium depth-and-light layer;
- a data-driven dashboard;
- a connected roadmap journey;
- a redesigned AI assistant;
- an education-pathway flow in the atlas;
- consistent micro-interactions.

The existing frontend stack (plain HTML, CSS and JS) is unchanged, and no backend, API, database or authentication code was touched. **New code lives in three new files** (`assets/css/premium.css`, `assets/js/fx.js`, `assets/js/atlas3d.js`) plus targeted view changes. All 137 existing browser tests and all 6 backend suites still pass, and 40 new browser tests cover the new behaviour.

## 2. Phases

| Phase | Result |
|---|---|
| A. Inspect & plan | 20 routes, motion system and CSP reviewed. Branch created. "Before" screenshots taken (desktop and mobile, both themes). Baseline: 137 browser tests passing |
| B. Design system | `premium.css`: elevation scale, forest gradients, sheen, spotlight, tilt, gradient ring, glass (orbs only), progress bar, skeleton sweep, focus ring, form nudge; light and dark values for every token |
| C. Landing & hero | 3D constellation canvas (education → career hubs, arcs, travelling pulses, orbit ring); five floating skill orbs on their own parallax layer; tilt on qualification cards; new **Education atlas** landing section linked to the atlas with live `/api/kb/stats` counts |
| D. Dashboard & navigation | Readiness panel (3 concentric rings: profile completion, ATS, skill coverage); match-strength bar chart, skill-coverage donut, application pipeline; qualification path (resume degrees → atlas next steps); API progress bar; glass topbar |
| E. Roadmap visualisation | Connected journey with complete / in-progress / upcoming nodes and an animated fill line; expandable phases (`<details>`) with per-phase skill progress; career ladder as a connected stepper; atlas education-pathway flow (comes after → you are here → study next) |
| F. Assistant & explorers | Animated AI orb (spins faster while a real request is pending); avatars; formatted answers (paragraphs, lists, bold, code, with escaping first); typing indicator; message entrance only for new messages; empty state. Explorers: hover depth, spotlight, record-type labels (*Reference occupation* / *Recruitment notification*) with a legend saying no verified live vacancies are listed |
| G. Micro-interactions & responsive | Ripple (mouse, touch, keyboard), button sheen, card lift, tooltip / dropdown / toast transitions, details animation, validation nudge, branded focus; responsive breakpoints for every new component; 3D disabled on phones |
| H. Regression & performance | Full suites run; perf measured against the pre-Phase-3 commit; four performance problems found and fixed (FRONTEND_PERFORMANCE_REPORT.md) |

## 3. Data integrity

- **No new statistic is invented.** Every chart reads `/api/matches`, the parsed profile, the user's own applications, `/api/kb/stats` or `/api/kb/qualifications/{id}`.
  - When data is missing, an empty state appears ("No applications yet.", "Skill coverage appears once you have matches.").
  - The landing atlas section shows no numbers until the API returns them.
- **Roadmap states are computed from real skill statuses.** A phase is complete only if every listed skill is "have".
- **The typing indicator shows only while a real `/api/assistant/chat` request is pending.** No fake AI text is ever displayed.
- **The hero's illustrative cards keep their *Example* labels.** The 3D scene shows category names only (SSLC, ITI, Degree, Government…), not data.
- An automated test checks that the dashboard bar chart totals equal the API's `fit` count, and that the headline names the API's top match.

## 4. Bugs found and fixed during Phase 3

| Bug | Severity | Fix |
|---|---|---|
| A background re-render (chat-history load, notification poll) **erased text the user was typing**: render kept focus and caret position but not the value. Pre-existing | Real UX bug | `render()` now restores the focused field's value. The chat draft is also kept in UI state |
| **The floating dock covered the chat Send button** on desktop. Pre-existing | Real UX bug | Chat panel height accounts for the dock; a test asserts the button is not covered |
| `ensureMatches` cached its key from the profile *before* the server's normalised profile replaced it, which could cause repeat fetches. Pre-existing | Latent | Key computed from the profile actually in use |
| 3D scene failed to mount if the landing page re-rendered while `atlas3d.js` downloaded | New, caught by tests | Re-query the live stage on load |
| 3D scene mounted into the stage hidden on phones (wasted work) | New, caught by tests | Mount only if the stage has a layout box |
| Lime skill orbs showed blank in dark mode (icon colour equal to background) | New, caught in screenshot review | Dark-mode override |
| Per-frame gradient creation, 660 style changes and a backdrop blur over the canvas | New, caught by perf measurement | Sprites, batching, 30 fps cap, blur removed, quality guard |

## 5. Files

### Added

| File | Purpose |
|---|---|
| `assets/css/premium.css` | Premium design layer (34 KB) |
| `assets/js/fx.js` | Interaction and motion layer (8 KB) |
| `assets/js/atlas3d.js` | 3D constellation engine, lazy-loaded (11 KB) |
| `e2e/tests/design.spec.ts` | 5 new browser tests × 8 devices = 40 test runs |
| `DESIGN_SYSTEM.md`, `ANIMATION_GUIDE.md`, `FRONTEND_PERFORMANCE_REPORT.md`, this report | Documentation |
| `docs/phase3-screenshots/*.png` | 10 screenshots of the redesigned pages |

### Modified

| File | Change |
|---|---|
| `index.html` | Loads `premium.css` and `fx.js`; cache-busting versions bumped |
| `app.js` | Hero orbs layer, hero glow, tilt and spotlight classes on landing cards, landing-atlas hook |
| `views.js` | Render hook for effects; focused-input value preservation; `ensureMatches` key fix; dashboard visuals (`dashHero`, `dashInsights`, `dashQualPath`, `skillCoverage`, `ringsSvg`); roadmap journey; ladder stepper; assistant (`fmtChat`, `chatMessagesHtml`, busy state, draft); `atlasPathFlow`; record-type labels and legend; `landingAtlas` |
| `backend/tests/test_frontend_static.py` | Covers the new layer: `fx.js` must load before the app; the only dynamic script allowed is the fixed same-origin `atlas3d.js`; both new files syntax-checked and secret-scanned |

### Not modified

All backend application code, the API, database models and migrations, authentication, AI providers, `styles.css` and `data.js`.

## 6. Dependencies added

**None.** GSAP and Three.js were evaluated and not added (reasons in ANIMATION_GUIDE.md §1). The Content-Security-Policy is unchanged.

## 7. Tests executed (all actually run on 2026-12-20)

| Suite | Result |
|---|---|
| Backend `run_tests.py`: api, ai, storage_security, backend_audit, kb, frontend_static | **6/6 passed** |
| Playwright, full suite, 8 profiles (Chromium, Firefox, WebKit desktop; Pixel 7; iPhone 14; iPhone SE 320 px; iPad Mini; Firefox 375 px) | **177 passed, 0 failed**: 137 existing + 40 new. 127 skipped: the 7 existing by-design skips plus two temporary helper specs (screenshots, perf probe) that ran on demand and have since been deleted |

The new design tests cover:
- the 3D hero lifecycle (lazy mount, real pixels, pause off-screen, removed on leaving the page);
- reduced motion (static frame, no loop, reveals shown, no tilt);
- no-canvas fallback with no console errors;
- dashboard figures against the API response;
- the empty application pipeline;
- roadmap expansion by keyboard (desktop) and tap (touch);
- the typing indicator during a delayed request, and the reply arriving;
- the composer not covered by the dock;
- the landing atlas linking to the correct level;
- no broken non-API assets on every test.

The existing suite covers:
- login, registration and sign-out;
- e-mail verification;
- account deletion;
- resume upload and parsing;
- matches and every candidate page;
- recruiter and admin consoles;
- notifications;
- theme toggle;
- the skip link;
- mobile dock;
- overflow on all widths;
- the atlas;
- the CSP header;
- boot once.

**Comparison before/after:**
- **Functionality:** the same 137 tests pass before and after.
- **Visuals:** "before" and "after" screenshots were taken for 7 pages × 2 themes × 2 devices.

## 8. Limitations and honest notes

- **Frame rates were measured only in headless software rendering.** The scene's own JS is 1.4–14 ms per draw, but real-GPU frame rates were not measured. The automatic quality guard stops the animation on devices that can't keep pace.
- **Google sign-in did not exist in this codebase during Phase 3** (added, with GitHub, on 2026-12-21: SOCIAL_AUTH_IMPLEMENTATION_REPORT.md) (no OAuth code in the backend or frontend; "Google" appears only in font and AI-model references), so there was nothing to preserve or test. Building it would be a separate feature. The auth code paths were not modified.
- **The OTP and password-reset e-mail flows** are covered by the existing e-mail-verification test with the console backend. Real delivery is unchanged and still limited by the Resend test sender (open item from earlier).
- **Not redesigned beyond inheriting the global layer:**
  - the recruiter and admin dashboards (they get the new cards, buttons, focus, toasts and spotlight-ready styles, but no new charts);
  - the resume / ATS analysis page;
  - the private and government job lists.
- **The Government exam-prep roadmap tab** uses the same journey component, so it is covered, but its phases come from the legacy roadmap generator, not the verified knowledge base.
- **Screenshots** in `docs/phase3-screenshots/` show the demo candidate's sample profile ("Rahul"), which is built-in sample data, not a real person.

## 9. Next steps (suggested)

1. Enable response compression on the server (biggest load-time win; see the performance report).
2. Extend the insight components to the recruiter dashboard (applicant funnel per opening) and the admin console (knowledge-base verification breakdown).
3. Check the 3D scene's frame rate in Chrome DevTools on real target hardware.
4. Review, then approve a commit of this branch.
