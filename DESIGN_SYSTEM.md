# CareerAtlas Design System

*Phase 3, 2026-12-20. The base system lives in `styles.css`. The premium layer is `assets/css/premium.css`, loaded after it.*

## 1. Principles

1. **Cream, forest and lime stay the identity.** New depth comes from light and elevation, not new hues. Dark surfaces are used for emphasis (hero stage, readiness panel, feature tiles), not for whole pages.
2. **Data first, decoration second.** Every chart, ring and counter shows a value from the API or the user's own records. Illustrative content is labelled *Example*, and empty data shows an empty state.
3. **Depth is earned.** Tilt and spotlight appear on cards you can act on. Static text cards stay flat.
4. **Everything degrades.** Without the premium layer, without canvas, with reduced motion or on a small screen, the app remains complete.

## 2. Tokens

### Colour (unchanged brand palette, from `styles.css`)

| Token | Light | Dark | Use |
|---|---|---|---|
| `--bg` / `--bg-2` | `#F7F7F0` / `#F1F2E8` | `#0D1511` / `#111B16` | Page and alternate sections |
| `--surface` | `#FFFFFF` | `#15211B` | Cards |
| `--forest` | `#19382B` | `#2B5A44` | Primary, dark emphasis |
| `--olive` / `--accent` | `#78934E` | `#A3BE72` | Accents, icons, links |
| `--lime` | `#D5F36B` | `#D5F36B` | Highlight, active, CTA on dark |
| `--success` / `--warning` / `--danger` | semantic | semantic | Skill match, partial, missing |

### New in the premium layer

| Token | Purpose |
|---|---|
| `--elev-1` … `--elev-3` | Forest-tinted elevation scale (rest, hover, lifted / tilting) |
| `--elev-glow` | Lime glow for feature CTAs |
| `--forest-grad` | Radial forest gradient for dark feature surfaces |
| `--glass-bg`, `--glass-line` | Selective glass, used only on the hero skill orbs |
| `--sheen` | Light sweep across primary buttons on hover |
| `--spot` | Colour of the pointer spotlight |
| `--ring-grad` | Gradient border for `.fx-ring` |
| `--mesh-a`, `--mesh-b` | Static ambient page lighting (`body::before`) |
| `--tilt-max`, `--persp` | 3D tilt limits |
| `--ease-inout`, `--dur-4` | Motion additions (see ANIMATION_GUIDE.md) |

Each token has a light and a dark value. Theme switching changes `html[data-theme]`; the 3D scene re-reads its colours when it changes.

### Typography (unchanged)

- **Display:** *Instrument Serif*, for headings, large numbers and italic accent words.
- **UI:** *Inter*, at 12, 13, 14.5 and 16 px.
- **Numbers:** `font-variant-numeric: tabular-nums` on all counters and charts, so values don't jitter while they animate.

## 3. Utility classes

| Class | Effect | Where |
|---|---|---|
| `.fx-spot` | Soft lime light follows the pointer | Stat tiles, insight cards, landing steps and audience cards |
| `.fx-tilt` (`data-tilt="8"` to change the angle) | Perspective tilt toward the pointer, fine pointers only | Tier cards, education-stage cards |
| `.fx-ring` | Gradient border on hover or focus-within | Available for feature surfaces |
| `.kind-tag` / `.ref` / `.notif` | Record-type label | Atlas occupations and recruitment lists |

## 4. Components added in Phase 3

| Component | Classes | Data source |
|---|---|---|
| 3D career constellation | `.atlas3d` canvas inside `.stage-core` | Decorative; stage labels only |
| Skill orbs | `.skill-orb` | Decorative (`aria-hidden`) |
| Landing atlas flow | `.edu-flow`, `.edu-stage`, `.atlas-stats` | `/api/kb/stats` (counts shown only when loaded) |
| Readiness panel | `.dash-hero`, `.rings`, `.rings-legend` | Profile completion, ATS score, skill coverage from `/api/matches` |
| Match-strength bars | `.vbars`, `.vbar` | Score bands of `matches.fit` |
| Skill-coverage donut | `.donut`, `.legend` | have / partial / miss across the top 6 matches |
| Application pipeline | `.pipeline`, `.pipe-row` | The user's own applications |
| Qualification path | `.qual-strip`, `.qual-node` | Parsed profile degrees + atlas `nextSteps` |
| Roadmap journey | `.journey`, `.j-step` (`.done` / `.current` / `.upcoming`), `.j-card` (`<details>`) | Roadmap phases; state from real skill statuses |
| Career ladder stepper | `.ladder` | Roadmap ladder statuses |
| Education pathway flow | `.path-flow`, `.path-node`, `.path-link` | Atlas qualification `previousSteps` / `nextSteps` |
| AI assistant | `.ai-orb` (`.thinking`), `.msg-row`, `.typing`, `.chat-empty` | Assistant API; the typing indicator shows only while a real request is pending |
| Route progress bar | `.fx-progress` | In-flight `/api/*` requests taking more than 180 ms |

## 5. Record-type language

The UI separates three kinds of record and never presents one as another:

- **Reference occupation:** a type of job. It is not an opening.
- **Recruitment notification:** a published notice. It shows its verification status and whether its application window is open or closed.
- **Sample listing:** generated demonstration records in the private-jobs pages. These are labelled *sample record*.

There are **no verified live vacancies** in this instance, and the atlas says so.

## 6. Accessibility

- Every effect is decorative: canvases, orbs and links are `aria-hidden`. Charts carry an `aria-label` with their values in text.
- Focus is visible everywhere: a 2 px `--focus` outline with a 3 px offset.
- Roadmap phases are native `<details>`/`<summary>`, so they work with keyboard (Enter/Space), touch and screen readers.
- The assistant's typing indicator is `role="status"`, and the message list is `aria-live="polite"` and `aria-busy` while waiting.
- Tilt, ripple and spotlight run only on fine pointers, and never under reduced motion.
