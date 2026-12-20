# Frontend Performance Report: Phase 3

*Measured 2026-12-20 on this Windows machine with Playwright's bundled headless browsers. They **rasterise in software (no GPU)**, so absolute frame rates are far below a normal desktop browser. Use the numbers to compare before and after, not as user-facing figures.*

## 1. What was added, in bytes

The server does not compress responses, so raw size is what downloads.

| File | Raw | gzip -9 (for reference) | When it loads |
|---|---|---|---|
| `assets/css/premium.css` | 34 KB | 8 KB | Every page (render-blocking CSS, like `styles.css`) |
| `assets/js/fx.js` | 8 KB | 2.7 KB | Every page, before the app scripts |
| `assets/js/atlas3d.js` | 11 KB | 3.9 KB | **Lazily:** landing page only, at browser idle, only when the 3D stage is visible (not on phones) |
| **New dependencies** | **0** | | GSAP and Three.js deliberately not added (ANIMATION_GUIDE.md §1) |

For scale, the existing bundle is `views.js` 199 KB, `data.js` 69 KB, `app.js` 61 KB and the vendored icons 356 KB.

## 2. Landing page (home), desktop viewport 1366×900

Method: frame intervals of `requestAnimationFrame` over 3 s after load, Long Tasks API, layout-shift entries (`e2e/tests/zz_perf.spec.ts`, a temporary probe). The **before** column is commit `291f62f`, measured in a temporary git worktree with the same probe.

| Engine (headless) | Before Phase 3 | After, 3D running | After, final (quality guard engaged) | CLS before → after |
|---|---|---|---|---|
| Chromium | 16 fps | 12 fps | 11 fps | 0 → 0 |
| Firefox | 140 fps | 10–20 fps | **113 fps** | 0 → 0 |
| WebKit | 1 fps | 1 fps | 1 fps | 0 → 0 |
| iPad Mini (WebKit) | n/a | 1 fps | 1 fps | 0 → 0 |
| Pixel 7 (Chromium, no 3D on phones) | n/a | 60 fps | 60 fps | 0 → 0 |

### Reading the table

- **Headless WebKit and Chromium were already slow before Phase 3** (1 and 16 fps) because of software rasterisation of the existing large shadows, gradients and floating-card animations. Phase 3 did not cause that.
- **The 3D scene's own JavaScript is cheap:** a moving average of 1.4–1.8 ms per draw in Chromium, 7–11 ms in Firefox and 5–14 ms in WebKit (`scene.stats.drawMs`), against a 33 ms budget at 30 fps. The expensive part in software mode is the browser re-compositing the canvas under the floating cards.
- **The quality guard** samples frame pacing from 1 s to 2.5 s after the scene starts. If the median interval is over 40 ms, it stops the animation and keeps a static frame. All four slow headless engines tripped it, which is the intended behaviour. On a GPU-backed browser that holds pace, the animation continues.
- **Firefox after the guard: 113 fps vs 140 before.** The remaining difference comes from the always-on extras: five floating skill orbs, the static ambient gradient and button and card effects. It is still well above display refresh rates.

## 3. Optimisations applied (found by measurement)

| Problem found | Fix |
|---|---|
| 10 radial gradients created **per frame** (core glow + 9 hub halos) | Pre-rendered once into sprite canvases on resize or theme change; drawn with `drawImage` |
| ~660 `fillStyle` string changes per frame for particles | Particles bucketed into 6 alpha levels: 12 fills per frame (6 for dots, 6 for the ring) |
| Allocation per projected point | Projection writes into a reused buffer (`Float32Array` scratch arrays) |
| 60 fps for an ambient background | Capped at 30 fps |
| Canvas at device-pixel ratio up to 2 | Capped at 1.5 (1 on low-power devices) |
| `backdrop-filter` blur on orbs over an animating canvas | Removed (solid surface); the blur would recompute every frame |
| Scene mounted into a hidden stage on phones | Mounts only if the stage has a layout box; phones never download `atlas3d.js` |
| Mount race when the page re-rendered during script download | Re-queries the live stage element on load |

## 4. Runtime behaviour guarantees (each covered by an automated test)

| Guarantee | Test |
|---|---|
| The loop stops when the hero is scrolled off-screen, and when the tab is hidden (`visibilitychange`) | `design.spec.ts › 3D hero … pauses when scrolled away` (off-screen); tab visibility by code path |
| Leaving the landing page destroys the scene and its observers | Same test (`.atlas3d` count 0 on `#/atlas`) |
| Reduced motion: one static frame, no loop, reveals shown immediately, no tilt | `design.spec.ts › reduced motion` |
| No canvas / 2D context: no errors; static composition remains | `design.spec.ts › no canvas support` |
| No broken assets (any non-API 4xx or 5xx fails the test) | Every `design.spec.ts` test |
| No horizontal overflow on 320–1366 px | Existing `app.spec.ts` overflow checks, all 8 profiles |
| CLS 0 on the landing page | Perf probe (all engines measured) |

## 5. Other measurements

- **Long tasks** during the measurement window: Chromium shows one 377–458 ms task, both **with and without** the 3D scene. It comes from initial app boot and rendering, not the animation. Firefox and WebKit report none (they don't support the Long Tasks API).
- **First Contentful Paint** (headless, local server): 0.6–1.1 s after the redesign vs 0.46–0.88 s before. This includes the extra 34 KB stylesheet and 8 KB script. Run-to-run noise on this machine is about ±0.3 s.
- **API progress bar:** shown only for requests over 180 ms. The health check and the 60-second unread-count poll are excluded, so it never flickers.

## 6. Not measured (limitations)

- **Real GPU frame rates:** the headless browsers here have no GPU. Use Chrome DevTools → Performance on real hardware to confirm the 3D scene holds 30 fps; the quality guard covers devices that can't.
- **Real-network load time:** everything was served from localhost.
- **Battery impact on laptops and phones:** phones never run the scene; laptops run it only while it's visible.
- **Recommended follow-up (not done, it's a backend change):** enable response compression (`GZipMiddleware`). It would cut transfer of all JS and CSS by about 70%, far more than anything Phase 3 added.
