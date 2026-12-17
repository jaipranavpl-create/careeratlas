# CareerAtlas — UI Redesign Report

Premium editorial redesign of the CareerAtlas frontend: a cream and forest-green identity, large serif typography, a floating role-aware navigation dock and a lightweight animation system. The backend, API contracts, routes and data are unchanged.

Backup before the redesign: commit `21c0c68` ("Backup: CareerAtlas functionality before premium UI redesign").

---

## 1. Architecture (inspected before changes)

| Layer | Finding | Decision |
|---|---|---|
| Frontend | Plain HTML + CSS + JavaScript, no build step. Hash routing (`#/route`). Every state change re-renders `#root` with `innerHTML`. | Kept it. No React migration. Animations use CSS and lightweight JS. |
| Files | `index.html`, `styles.css`, `data.js`, `app.js` (core), `views.js` (pages) | Same files. No new frontend files, so the FastAPI static routes in `backend/app/main.py` didn't need changing. |
| Dependencies | Lucide icons, pdf.js and mammoth (CDN), Google Fonts | Kept. Fonts changed from Inter + Manrope to **Instrument Serif + Inter**. |
| Backend | FastAPI, 8 routers, JWT auth, SQLite/Postgres | **Not modified.** |

## 2. Files modified

| File | Change |
|---|---|
| `styles.css` | Rewritten: token-based design system, light and dark themes, components, dock, animation system, responsive and reduced-motion rules |
| `app.js` | Rewritten presentation layer: topbar with account menu, role-aware dock, sub-navigation, URL-synced tabs, modal and toast system, motion runtime (reveal, counters, parallax), new landing page, redesigned auth dialog. State, API client and auth logic are unchanged. |
| `views.js` | Every page redesigned. New job-card, career-card, skeleton, empty and error components. New recruiter **Applications pipeline** view (uses existing data and endpoints). The render loop now preserves focus. |
| `index.html` | New fonts, skip link, `<main>` landmark, `<nav id="dock">`, favicon, theme-color meta |
| `UI_REDESIGN_REPORT.md` | This report |

Backend, `data.js`, tests and the database are untouched.

## 3. Design system

CSS custom properties in `:root` (light) and `html[data-theme="dark"]`.

**Light palette:** bg `#F7F7F0` · bg-2 `#F1F2E8` · forest `#19382B` · olive `#78934E` · lime `#D5F36B` · ink `#17251D` · muted `#777F77` · white `#FFFFFF`.

**Dark palette.** Designed separately rather than inverted:
- Deep forest-charcoal surfaces (`#0D1511` / `#15211B` / `#1A2821`)
- Warm off-white text (`#E9EEE3`)
- Lime takes over as the primary action colour
- Olive is lifted to `#A3BE72` for contrast
- Status colours are re-tuned for dark backgrounds

**Semantic tokens:** `--primary`, `--on-primary`, `--accent`, `--accent-soft`, `--line`, `--line-strong`, `--success|warning|danger|info` (+ `-soft`), dock tokens, `--focus`.

**Type:**
- Instrument Serif for display: the hero, page titles, section heads and metrics. Italic olive marks the accent words.
- Inter for UI text.

**Shape and depth:** radii from 8px to 26px plus pill. Shadows are soft, low and few. Hairline borders replace heavy outlines.

**Components:** buttons (primary / lime / ghost / soft / text / danger), segmented tabs and sub-nav, fields and switches, chips, eligibility badges, **record-provenance tags**, stat tiles, conic **score rings**, job cards, career cards, qualification tier rail, kanban, timeline, chat, modal, toast, skeletons, empty and error states.

## 4. Floating dock and navigation

Fixed, pill-shaped, dark-forest dock with a sliding **lime active indicator** (spring transition) and Lucide icons with small labels. It's role-aware:

| Role | Items |
|---|---|
| Guest | Home · Explore · Degrees · Private · Government |
| Candidate | Home · Explore · My Jobs · Resume · Profile |
| Recruiter | Dashboard · My Jobs · Candidates · Applications · Profile |
| Admin | Dashboard · Users · Jobs (Job Management) · Government (Government Recruitment) · Settings |

- **Active route detection.** Each item owns a set of locations. Explore covers directory, degrees, private and government; My Jobs covers matches, tracker, skills, roadmap and assistant; and so on. Pages within a group get a segmented **sub-nav**, so every existing page stays reachable without a sidebar.
- **Routing.** Recruiter and admin tabs are now deep-linkable (`#/recruiter/pipeline`, `#/admin/users`). The URL stays in sync with in-page tab changes through `history.replaceState`. Old links such as `#/recruiter` and `#/admin` still work.
- **Accessibility.** Items are real links with `aria-current="page"`, are keyboard focusable, and have a visible focus ring. Tooltips give full names.
- **No duplication.** The topbar has only the brand, theme toggle and account menu (or sign-in for guests).
- **Never covers content.** The body reserves bottom space for the dock, and toasts sit above it. Tests measured a gap of 97–101px between the last control and the dock.
- **Mobile (≤720px).** The dock becomes a full-width bottom bar with stacked icon and label, respecting `env(safe-area-inset-bottom)`.

## 5. Animation system

| Area | Implementation |
|---|---|
| Hero | Staggered rise-in of the copy. Floating cards enter, then drift on a loop. Slowly drifting background gradients. Pointer **parallax** by layer depth (fine pointers only). |
| Navigation | Spring-animated indicator, icon lift on hover, account-menu pop-in |
| Page transitions | `page-enter` fade-up and **staggered children** (`[data-stagger]`), only when the route changes. Typing or filtering never replays them. |
| Scroll reveal | IntersectionObserver on the landing sections |
| Counters | Count up on page entry. Used only for **genuine values**: catalogue record counts, API statistics and match counts. |
| Results | Progress bars and score rings animate when a page opens or when **real results arrive** (matches, ATS, directory, rankings, roadmaps) |
| Interactions | Button press and hover, card lift, skeleton shimmer loaders, modal in/out transitions, toasts with success and error states |
| Reduced motion | `prefers-reduced-motion` disables animation. Content appears immediately and parallax and counters are skipped (verified in tests). |

## 6. Pages redesigned

Home (landing) · Explore Careers (directory) · Degrees to Jobs · Private Jobs · Government Jobs · Resume Upload & Analysis (adds a new "What we extracted" summary from the parsed profile) · ATS Checker · My Matches · Skill Gaps · Roadmap · Application Tracker · AI Assistant · Candidate Dashboard · Recruiter Dashboard / Openings / Ranking / Compare / **Pipeline** / Create Posting · Admin Dashboard / Users / Private Jobs / Degrees / Skills / Government / Rules / Sources · Profile · Account Settings · Sign in / Register / Reset dialogs.

**Career directory.** A qualification **tier rail**: All, SSLC, Plus Two (with Science / Commerce / Humanities stream tabs), ITI, Diploma, Undergraduate, Postgraduate, PhD. Each career card shows eligibility (suitable qualifications, specialisation, experience, age), required examinations, additional qualifications, vacancies, the **official source**, the eligibility assessment and required skills. All of it comes from the existing `/api/directory` data. No eligibility was invented.

## 7. Data honesty

- **Record provenance tags** on every job:
  - *Sample record*: catalogue roles. `data.js` declares these as sample data.
  - *Recruiter posted · unverified*: jobs recruiters create on the platform.
  - *Reference · verify officially*: government summaries.
  - *Verified active* and *Expired* are supported automatically if a job record ever carries `verified` or `deadline` fields. None do today.
- **Missing fields are labelled, not invented.** No job has a deadline, so cards show "Not published" or "See official notification". Government cards show the official portal using the same mapping as `services/directory.py`.
- **Hero cards.** Shown as **Example**, with the caption "Illustrative example — not a real candidate or live vacancy", unless a signed-in candidate has a profile. Then they show **Your data**, using the real profile and real matches.
- **Landing metrics** are real counts of loaded records, with a note that job records are demonstration data.
- Private and government list pages carry a notice explaining the sample and reference status.

## 8. Functionality preserved

All API endpoints and request shapes are unchanged: auth (register, login, demo, forgot and reset, account, password), settings, resume upload / analyse / sample, profile edits, matches, directory, jobs, ATS check / improve / apply-fixes, applications (create, advance, withdraw), roadmaps, assistant, recruiter (jobs CRUD, candidates, compare, auto-shortlist, status), and admin (stats, users, private jobs, government CRUD and reset, degrees, skills, rules, sources).

The redesign also fixed a few small things:
- Search fields no longer lose focus while typing. The re-render now preserves focus.
- Values with apostrophes in inline handlers are safely escaped (`jsq`).
- The favicon 404 is gone.

## 9. Test results

**Backend:** `python backend/tests/test_api.py` → `ALL_BACKEND_TESTS_PASSED` (74 assertions).

**Browser (Playwright + Microsoft Edge, headless)** against an isolated server on port 8765 with a temporary SQLite database. The project database was not touched.

- **Responsive sweep.** All 34 role/route combinations (guest, candidate, recruiter, admin) at **1920, 1440, 1024, 768, 390 and 360 px**. Result: **0 horizontal overflow**. The first run found overflow at 390 and 360 px on Degrees, Profile, Assistant, Resume and the recruiter headers. Fixed with grid `min-width:0`, full-width form controls and a responsive requisition selector, then re-verified.
- **Functional checks: 42 of 42 passed.**
  - Guest dock and active state; hero copy; example labels
  - Register, login, Escape closes the dialog
  - Resume file upload → parsed skills; ATS report; parsed summary
  - Matches render with provenance tags; apply; dock and sub-nav active states; government tab
  - Tracker advance; directory Plus Two streams; career cards; focus kept while typing
  - Assistant reply; add skill; dark mode
  - Keyboard activation of the dock
  - Recruiter: publish job → ranking; pipeline board; inspect dialog; auto-shortlist
  - Admin: add and remove a government notification; dock active state for rules
  - Dock clears content at page end
  - Reduced motion
  - Mobile dock spans the width and shows labels
- **Console.** No JavaScript errors. The only console errors were failed CDN requests during a run when the machine's internet connection dropped. That run still passed every check.

## 10. Remaining issues and notes

1. **External CDNs.** Fonts, Lucide icons, pdf.js and mammoth come from CDNs. Offline, icons and fonts don't render, though the app still works. Self-hosting them under `/assets` would remove this dependency.
2. **No real deadlines or verification data.** The backend models have no `deadline` or `verified` fields, so every record shows as sample, reference or unverified. Adding those fields would light up the *Verified active* and *Expired* states automatically.
3. **Auth is a dialog, not a separate page.** The existing modal flow is kept and redesigned.
4. **Large lists.** Private jobs (318 records) paginate 24 at a time. Very large catalogues would benefit from server-side pagination.
5. **Not automated:** physical device testing (iOS safe areas), screen-reader passes and cross-browser runs (Firefox and Safari) were not done. Edge/Chromium only.
6. **Two smaller UX changes.** The hero "Build my profile" button opens registration for guests; demo workspaces remain available inside the dialog. The legacy `startResumeAnalysis()` demo shortcut is still defined.
