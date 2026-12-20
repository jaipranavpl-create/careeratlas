/* CareerAtlas — interaction & motion layer (Phase 3)
 *
 * Dependency-free. Uses CSS transitions, the Web Animations API and
 * requestAnimationFrame. Every effect is optional: if this file fails to load,
 * the app keeps working with the base styles.
 *
 * - Pointer spotlight + 3D tilt on cards (fine pointers only, delegated, rAF)
 * - Press ripple on buttons (mouse, touch and keyboard activation)
 * - Thin top progress bar while API requests are in flight
 * - Lazy-loads the 3D hero (atlas3d.js) only on the landing page, after idle
 * - Respects prefers-reduced-motion (live) and pauses work in hidden tabs
 *
 * Hook: render() in views.js calls window.CAFX.afterRender({ route, isEnter, isHome }).
 */
(function () {
  "use strict";
  if (window.CAFX) return;

  const mqReduce = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : { matches: false, addEventListener() {} };
  const mqFine = window.matchMedia ? window.matchMedia("(pointer: fine)") : { matches: false };
  const reduced = () => mqReduce.matches;
  const syncReduced = () => document.documentElement.classList.toggle("fx-reduced", reduced());
  syncReduced();
  if (mqReduce.addEventListener) mqReduce.addEventListener("change", syncReduced);

  /* ------------------------------------------------ spotlight + 3D tilt -- */
  const TILT_SEL = ".fx-tilt";
  const SPOT_SEL = ".fx-spot, .fx-tilt";
  let active = null, pending = null, raf = 0;

  function apply() {
    raf = 0;
    if (!pending) return;
    const { el, x, y } = pending;
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) return;
    const px = (x - r.left) / r.width, py = (y - r.top) / r.height;
    el.style.setProperty("--mx", (px * 100).toFixed(1) + "%");
    el.style.setProperty("--my", (py * 100).toFixed(1) + "%");
    if (el.matches(TILT_SEL) && !reduced()) {
      const max = el.dataset.tilt ? Number(el.dataset.tilt) : 6;
      el.style.setProperty("--rx", ((0.5 - py) * max).toFixed(2) + "deg");
      el.style.setProperty("--ry", ((px - 0.5) * max).toFixed(2) + "deg");
      el.classList.add("fx-tilting");
    }
  }
  function reset(el) {
    el.classList.remove("fx-tilting");
    el.style.removeProperty("--rx");
    el.style.removeProperty("--ry");
  }
  document.addEventListener("pointermove", e => {
    if (e.pointerType !== "mouse" || !mqFine.matches) return;
    const el = e.target.closest && e.target.closest(SPOT_SEL);
    if (active && active !== el) { reset(active); active = null; }
    if (!el) return;
    active = el;
    pending = { el, x: e.clientX, y: e.clientY };
    if (!raf) raf = requestAnimationFrame(apply);
  }, { passive: true });
  document.addEventListener("pointerleave", () => { if (active) reset(active); active = null; }, true);
  window.addEventListener("blur", () => { if (active) reset(active); active = null; });

  /* ------------------------------------------------------------ ripple -- */
  function ripple(btn, x, y) {
    if (reduced() || btn.disabled) return;
    const r = btn.getBoundingClientRect();
    const size = Math.max(r.width, r.height) * 2.2;
    const s = document.createElement("span");
    s.className = "fx-ripple";
    s.setAttribute("aria-hidden", "true");
    s.style.width = s.style.height = size + "px";
    s.style.left = (x - r.left - size / 2) + "px";
    s.style.top = (y - r.top - size / 2) + "px";
    btn.appendChild(s);
    s.addEventListener("animationend", () => s.remove(), { once: true });
    setTimeout(() => s.remove(), 1000);
  }
  document.addEventListener("pointerdown", e => {
    const btn = e.target.closest && e.target.closest(".btn:not(.icon-only)");
    if (btn) ripple(btn, e.clientX, e.clientY);
  }, { passive: true });
  document.addEventListener("keydown", e => {
    if (e.key !== "Enter" && e.key !== " ") return;
    const btn = document.activeElement;
    if (btn && btn.matches && btn.matches(".btn:not(.icon-only)")) {
      const r = btn.getBoundingClientRect();
      ripple(btn, r.left + r.width / 2, r.top + r.height / 2);
    }
  });

  /* ------------------------------------------------ API progress bar ----- */
  let bar = null, inflight = 0, showTimer = 0;
  function ensureBar() {
    if (bar) return bar;
    bar = document.createElement("div");
    bar.className = "fx-progress";
    bar.setAttribute("aria-hidden", "true");
    document.body.appendChild(bar);
    return bar;
  }
  function begin() {
    inflight++;
    if (inflight === 1) {
      clearTimeout(showTimer);
      // only show for requests that take a noticeable time
      showTimer = setTimeout(() => { const b = ensureBar(); b.classList.remove("done"); void b.offsetWidth; b.classList.add("on"); }, 180);
    }
  }
  function end() {
    inflight = Math.max(0, inflight - 1);
    if (inflight === 0) {
      clearTimeout(showTimer);
      if (bar && bar.classList.contains("on")) { bar.classList.remove("on"); bar.classList.add("done"); }
    }
  }
  if (window.fetch) {
    const orig = window.fetch.bind(window);
    window.fetch = function (input, init) {
      const url = typeof input === "string" ? input : (input && input.url) || "";
      // the 60-second notification poll should not flash the bar
      if (!/\/api\//.test(url) || /\/api\/(health|notifications\/unread)/.test(url)) return orig(input, init);
      begin();
      return orig(input, init).finally(end);
    };
  }

  /* --------------------------------------------------- 3D hero loader ---- */
  let heroScene = null, loading = false;
  function idle(fn) { (window.requestIdleCallback || (f => setTimeout(f, 200)))(fn, { timeout: 1200 }); }
  function loadScript(src) {
    return new Promise((res, rej) => {
      const s = document.createElement("script");
      s.src = src; s.async = true; s.onload = res; s.onerror = rej;
      document.head.appendChild(s);
    });
  }
  function mountHero() {
    const core = document.querySelector("#heroStage .stage-core");
    if (heroScene && (!core || !core.contains(document.querySelector(".atlas3d")))) { heroScene.destroy(); heroScene = null; }
    if (!core || heroScene || core.querySelector(".atlas3d")) return;
    // the stage is hidden on small screens: no 3D work at all there
    if (!core.getClientRects().length) return;
    const probe = document.createElement("canvas");
    if (!probe.getContext || !probe.getContext("2d")) return; // static fallback: grid + floating cards remain
    // re-query on load: the landing page may have re-rendered while the script downloaded
    const go = () => {
      const now = document.querySelector("#heroStage .stage-core");
      if (now && !heroScene && !now.querySelector(".atlas3d") && now.getClientRects().length) heroScene = window.Atlas3D.mount(now);
    };
    if (window.Atlas3D) return go();
    if (loading) return;
    loading = true;
    idle(() => loadScript("assets/js/atlas3d.js?v=1").then(go).catch(() => {}).finally(() => { loading = false; }));
  }

  /* --------------------------------------------------- after each render - */
  function afterRender(info) {
    info = info || {};
    if (info.isHome) mountHero();
    else if (heroScene) { heroScene.destroy(); heroScene = null; }
    // Keep the chat scrolled to the newest message, smoothly unless reduced
    const msgs = document.getElementById("chatMsgs");
    if (msgs) msgs.scrollTo({ top: msgs.scrollHeight, behavior: reduced() || info.isEnter ? "auto" : "smooth" });
  }

  window.CAFX = { afterRender, reduced, get heroScene() { return heroScene; } };
})();
