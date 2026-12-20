# CareerAtlas Animation Guide

*Phase 3, 2026-12-20.*

## 1. Engine choice

| Option | Decision | Reason |
|---|---|---|
| GSAP | **Not added** | Everything needed (entrances, staggers, counters, progress, tilt) is covered by CSS transitions and keyframes, the Web Animations API and `requestAnimationFrame`. The site's Content-Security-Policy only allows self-hosted scripts, so GSAP would have to be vendored (~70 KB+) for no capability the app uses. |
| Three.js / WebGL | **Not added** | A custom 2D-canvas engine with real perspective projection (`assets/js/atlas3d.js`, ~11 KB raw) draws the 3D constellation. It needs no GPU context, so there is no WebGL failure mode to handle. Three.js would add ~600 KB to draw a few hundred points. |
| CSS 3D transforms | Used | Card tilt (`perspective` + `rotateX/Y`), hero parallax layers |

## 2. Motion tokens

| Token | Value | Use |
|---|---|---|
| `--ease-out` | `cubic-bezier(0.22, 1, 0.36, 1)` | Default for entrances and hovers |
| `--ease-spring` | `cubic-bezier(0.34, 1.4, 0.64, 1)` | Small affordances only (icons, toast, journey node) |
| `--ease-inout` | `cubic-bezier(0.65, 0, 0.35, 1)` | Skeleton sweep |
| `--dur-1` / `--dur-2` / `--dur-3` / `--dur-4` | 160 / 280 / 560 / 900 ms | Micro, hover, entrance, chart |

**Rules:**
- No bouncing loops, no flashing.
- Continuous motion is limited to the hero scene, the hero orbs (slow float), the current roadmap node's pulse ring and the assistant orb. All of these stop under reduced motion.

## 3. Where motion happens

| System | Trigger | Implementation |
|---|---|---|
| Page entrance | Route change | `.page-enter` fade-up and `[data-stagger]` children (existing, `styles.css`) |
| Data arrival | API result re-render | `.data-enter`: cards fade up, charts grow |
| Scroll reveal | Landing sections enter the viewport | `IntersectionObserver` → `.reveal.in` (existing) |
| Counters | Route entry | `[data-count]`, real values only (existing `runMotion`) |
| Readiness rings | Dashboard entry or data | SVG `stroke-dashoffset` from `--c` to the value (`fxRing`) |
| Bars / donut / pipeline / journey fill | Entry or data | `fxGrowY`, `fxSpinIn`, `growX`, `fxFillY` keyframes |
| 3D constellation | Landing page, at idle | `atlas3d.js` rAF loop (section 4) |
| Hero parallax | Pointer over the stage | `bindParallax` (existing) plus the orb layer at depth 1.6 |
| Card tilt + spotlight | Pointer over `.fx-tilt` / `.fx-spot` | `fx.js`: one delegated `pointermove`, one rAF per frame, CSS variables only |
| Button ripple | Pointer down, Enter or Space | `fx.js` adds a `<span class="fx-ripple">` and removes it on `animationend` |
| Button sheen | Hover | CSS background-position sweep |
| Progress bar | API request longer than 180 ms | `fx.js` wraps `fetch` for `/api/*` (health and the unread-count poll excluded) |
| Chat messages | New message | `.msg-row` fades in. Already-seen messages carry `.settled`, so re-renders don't replay them |
| Typing indicator | While `/api/assistant/chat` is pending | Three dots; the orb spins faster (`.thinking`) |
| Expandable sections | `<details>` toggled | Body fades up; chevron rotates |
| Form validation | `:user-invalid` after interaction | 320 ms horizontal nudge plus a danger border |
| Dropdowns / toast / dialog | Open or close | `fxDrop`, spring toast, existing modal keyframes |

## 4. 3D scene lifecycle (`atlas3d.js`)

1. `fx.js` checks, after each render, whether the landing stage exists **and is visible**. The stage is hidden on screens under 720 px, so phones never load the scene.
2. Under `requestIdleCallback` (1.2 s timeout) it loads `assets/js/atlas3d.js`, then mounts into the **current** stage element. A re-render may have replaced the original while the script downloaded.
3. The scene runs a rAF loop **only while** the canvas intersects the viewport **and** the tab is visible.
4. The device-pixel ratio is capped at 2, or 1.5 on low-power devices. Low-power devices (Save-Data, 4 cores or fewer, narrow viewport) draw half the particles.
5. Under reduced motion it draws one static frame, and no loop starts.
6. Rotation is kept across re-renders, so the globe continues rather than restarting. Leaving the landing page destroys the scene and its observers.
7. **Fallback:** if `<canvas>` or a 2D context is unavailable, nothing mounts, and the CSS grid stage with its floating cards remains.

## 5. Reduced motion

`prefers-reduced-motion: reduce` is honoured live: `fx.js` toggles `html.fx-reduced` when the setting changes. Under reduced motion:

- **Turned off:**
  - all animations and transitions (existing global rule);
  - tilt transforms, ripple, the orb spin and the pulse rings;
  - the 3D loop (one static frame is drawn instead).
- **Shown immediately:** scroll-reveal content.

The automated test `design.spec.ts › reduced motion` checks this on all 8 device profiles.

## 6. Adding new motion

- Prefer a CSS class plus keyframes scoped under `.page-enter` / `.data-enter`, so it runs once on arrival, not on every re-render.
- Animate only `transform`, `opacity`, `stroke-dashoffset` or `background-position`, never layout properties.
- Never animate a fabricated number: counters must use `data-count` with a real value.
- Add the effect to the reduced-motion block in `premium.css`.
