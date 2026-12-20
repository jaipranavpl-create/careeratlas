/* CareerAtlas — 3D career constellation (Phase 3)
 *
 * A small, dependency-free 3D scene: points on a sphere, education → career
 * arcs and travelling pulses, drawn with perspective projection on a 2D canvas.
 * No WebGL is required, so it runs on any browser with <canvas>.
 *
 * Performance rules:
 *  - renders only while the canvas is on screen AND the tab is visible
 *  - device-pixel ratio capped (1.5 on low-power devices, 2 otherwise)
 *  - fewer particles on small screens / low-power devices
 *  - prefers-reduced-motion: draws ONE static frame, no animation loop
 *  - pointer input only nudges the rotation (damped), no layout work per frame
 *
 * API: window.Atlas3D.mount(containerEl) -> { destroy() } | null
 */
(function () {
  "use strict";
  if (window.Atlas3D) return;

  const TAU = Math.PI * 2;
  // Survives re-renders of the landing page so the scene continues instead of restarting
  const memo = { rotY: 0.6, time: 0, shown: false, degraded: false };
  // Category labels only (no data claims): the stages of the education-to-career map.
  const HUBS = [
    { label: "SSLC", lat: 0.95, lon: 0.2 },
    { label: "ITI", lat: 0.55, lon: 1.4 },
    { label: "Plus Two", lat: 0.5, lon: -0.7 },
    { label: "Diploma", lat: 0.05, lon: 2.3 },
    { label: "Degree", lat: -0.05, lon: -1.6 },
    { label: "PG", lat: -0.55, lon: -2.6 },
    { label: "Government", lat: -0.35, lon: 0.6 },
    { label: "Private", lat: -0.8, lon: 1.9 },
    { label: "Abroad", lat: 0.2, lon: 3.0 },
  ];
  const LINKS = [[0, 1], [0, 2], [0, 3], [1, 3], [2, 4], [3, 4], [4, 5], [4, 6], [4, 7], [1, 6], [5, 7], [4, 8], [3, 7], [2, 6]];

  function readColors() {
    const dark = document.documentElement.getAttribute("data-theme") === "dark";
    return {
      dot: dark ? "233,238,227" : "247,247,240",
      lime: "213,243,107",
      olive: "163,190,114",
      label: dark ? "rgba(233,238,227,0.78)" : "rgba(247,247,240,0.86)",
    };
  }

  function lowPower() {
    const c = navigator.connection;
    return (c && c.saveData) || (navigator.hardwareConcurrency && navigator.hardwareConcurrency <= 4) || window.innerWidth < 700;
  }

  function sph(lat, lon, r) {
    const cl = Math.cos(lat);
    return [r * cl * Math.cos(lon), r * Math.sin(lat), r * cl * Math.sin(lon)];
  }

  // Point on the arc between two unit vectors, lifted off the sphere in the middle.
  function arcPoint(a, b, t, lift) {
    const x = a[0] + (b[0] - a[0]) * t, y = a[1] + (b[1] - a[1]) * t, z = a[2] + (b[2] - a[2]) * t;
    const len = Math.hypot(x, y, z) || 1;
    const k = (1 + lift * Math.sin(Math.PI * t)) / len;
    return [x * k, y * k, z * k];
  }

  function mount(container) {
    if (!container) return null;
    const canvas = document.createElement("canvas");
    if (!canvas.getContext) return null;
    const ctx = canvas.getContext("2d", { alpha: true });
    if (!ctx) return null;
    canvas.className = "atlas3d" + (memo.shown ? " ready" : "");
    canvas.setAttribute("aria-hidden", "true");
    container.prepend(canvas);
    container.classList.add("has-3d");

    const reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const low = lowPower();
    const DPR = Math.min(window.devicePixelRatio || 1, low ? 1 : 1.5);
    let W = 0, H = 0, R = 0, cx = 0, cy = 0;
    let colors = readColors();

    // Geometry (unit sphere)
    const N = low ? 260 : 520;
    const dots = [];
    const golden = Math.PI * (3 - Math.sqrt(5));
    for (let i = 0; i < N; i++) {
      const y = 1 - (i / (N - 1)) * 2;
      const rr = Math.sqrt(1 - y * y);
      const th = golden * i;
      dots.push([Math.cos(th) * rr, y, Math.sin(th) * rr]);
    }
    const hubs = HUBS.map(h => ({ label: h.label, p: sph(h.lat, h.lon, 1) }));
    const arcs = LINKS.map(([a, b], i) => ({ a: hubs[a].p, b: hubs[b].p, phase: (i * 0.137) % 1, speed: 0.06 + (i % 5) * 0.012 }));
    const ring = [];
    for (let i = 0; i < (low ? 70 : 140); i++) ring.push({ t: Math.random() * TAU, r: 1.32 + Math.random() * 0.12, y: (Math.random() - 0.5) * 0.06 });

    let rotY = memo.rotY, rotX = -0.32, targetX = -0.32, nudgeY = 0;
    let running = false, visible = true, raf = 0, last = 0, time = memo.time;

    // ---- pre-rendered sprites (rebuilt on resize / theme change, never per frame)
    let glow = null, halo = null;
    const LV = 6; // alpha buckets: one fill per bucket instead of one per particle
    let dotStyles = [], ringStyles = [];
    function buildStatic() {
      glow = document.createElement("canvas");
      glow.width = canvas.width; glow.height = canvas.height;
      const gc = glow.getContext("2d");
      if (gc) {
        gc.setTransform(DPR, 0, 0, DPR, 0, 0);
        const g = gc.createRadialGradient(cx, cy, R * 0.1, cx, cy, R * 1.35);
        g.addColorStop(0, `rgba(${colors.lime},0.13)`);
        g.addColorStop(1, `rgba(${colors.lime},0)`);
        gc.fillStyle = g; gc.fillRect(0, 0, W, H);
      }
      halo = document.createElement("canvas");
      halo.width = halo.height = 64;
      const hc = halo.getContext("2d");
      if (hc) {
        const g = hc.createRadialGradient(32, 32, 0, 32, 32, 32);
        g.addColorStop(0, `rgba(${colors.lime},0.9)`);
        g.addColorStop(0.25, `rgba(${colors.lime},0.35)`);
        g.addColorStop(1, `rgba(${colors.lime},0)`);
        hc.fillStyle = g; hc.fillRect(0, 0, 64, 64);
      }
      dotStyles = []; ringStyles = [];
      for (let i = 0; i < LV; i++) {
        const t = (i + 0.5) / LV;
        dotStyles.push(`rgba(${colors.dot},${(0.06 + t * t * 0.6).toFixed(3)})`);
        ringStyles.push(`rgba(${colors.olive},${(0.15 + t * 0.5).toFixed(3)})`);
      }
    }
    // scratch buffers for projected particles
    const PX = new Float32Array(N + 200), PY = new Float32Array(N + 200), PS = new Float32Array(N + 200), PL = new Uint8Array(N + 200);
    const tmp = [0, 0, 0, 0];

    function resize() {
      const r = container.getBoundingClientRect();
      W = Math.max(1, r.width); H = Math.max(1, r.height);
      canvas.width = Math.round(W * DPR); canvas.height = Math.round(H * DPR);
      ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
      R = Math.min(W, H) * 0.36; cx = W * 0.5; cy = H * 0.47;
      buildStatic();
      if (!running) draw();
    }

    // rotate then project into `out`: [sx, sy, depth(0 back..1 front), scale]; no allocation
    function project(x0, y0, z0, cosY, sinY, cosX, sinX, radius, out) {
      const x = x0 * cosY - z0 * sinY;
      let z = x0 * sinY + z0 * cosY;
      const y = y0 * cosX - z * sinX;
      z = y0 * sinX + z * cosX;
      const s = 3.2 / (3.2 - z);
      out[0] = cx + x * radius * s; out[1] = cy - y * radius * s; out[2] = (z + 1) / 2; out[3] = s;
      return out;
    }
    function batch(count, styles) {
      for (let l = 0; l < LV; l++) {
        ctx.fillStyle = styles[l];
        ctx.beginPath();
        for (let i = 0; i < count; i++) if (PL[i] === l) ctx.rect(PX[i], PY[i], PS[i], PS[i]);
        ctx.fill();
      }
    }
    const level = d => Math.min(LV - 1, Math.max(0, Math.floor(d * LV)));

    function draw() {
      ctx.clearRect(0, 0, W, H);
      const cosY = Math.cos(rotY + nudgeY), sinY = Math.sin(rotY + nudgeY), cosX = Math.cos(rotX), sinX = Math.sin(rotX);
      const cosX2 = Math.cos(rotX + 0.5), sinX2 = Math.sin(rotX + 0.5);

      if (glow) ctx.drawImage(glow, 0, 0, W, H);

      // orbit ring
      for (let i = 0; i < ring.length; i++) {
        const o = ring[i], a = o.t + time * 0.05;
        const p = project(Math.cos(a) * o.r, o.y, Math.sin(a) * o.r, cosY, sinY, cosX2, sinX2, R, tmp);
        PX[i] = p[0]; PY[i] = p[1]; PS[i] = 1.4 * p[3]; PL[i] = level(p[2]);
      }
      batch(ring.length, ringStyles);

      // sphere dots
      for (let i = 0; i < N; i++) {
        const d = dots[i];
        const p = project(d[0], d[1], d[2], cosY, sinY, cosX, sinX, R, tmp);
        const s = (0.6 + p[2] * 1.1) * p[3];
        PX[i] = p[0] - s / 2; PY[i] = p[1] - s / 2; PS[i] = s; PL[i] = level(p[2]);
      }
      batch(N, dotStyles);

      // arcs + pulses
      ctx.lineWidth = 1.1;
      for (const arc of arcs) {
        ctx.beginPath();
        for (let i = 0; i <= 16; i++) {
          const q = arcPoint(arc.a, arc.b, i / 16, 0.28);
          const p = project(q[0], q[1], q[2], cosY, sinY, cosX, sinX, R, tmp);
          if (i === 0) ctx.moveTo(p[0], p[1]); else ctx.lineTo(p[0], p[1]);
        }
        const m = arcPoint(arc.a, arc.b, 0.5, 0.28);
        const mid = project(m[0], m[1], m[2], cosY, sinY, cosX, sinX, R, tmp)[2];
        ctx.strokeStyle = `rgba(${colors.lime},${(0.08 + mid * 0.34).toFixed(2)})`;
        ctx.stroke();
        const q = arcPoint(arc.a, arc.b, (arc.phase + time * arc.speed) % 1, 0.28);
        const pp = project(q[0], q[1], q[2], cosY, sinY, cosX, sinX, R, tmp);
        const pr = (1.6 + pp[2] * 1.8) * pp[3] * 3;
        if (halo) { ctx.globalAlpha = 0.35 + pp[2] * 0.65; ctx.drawImage(halo, pp[0] - pr, pp[1] - pr, pr * 2, pr * 2); }
      }
      ctx.globalAlpha = 1;

      // hubs with labels (front-facing ones labelled)
      ctx.font = "600 11px Inter, system-ui, sans-serif";
      ctx.textBaseline = "middle";
      const projected = hubs.map(h => { const p = project(h.p[0], h.p[1], h.p[2], cosY, sinY, cosX, sinX, R, [0, 0, 0, 0]); return { h, p }; })
        .sort((a, b) => a.p[2] - b.p[2]);
      for (const { h, p } of projected) {
        const r = (3 + p[2] * 3.2) * p[3];
        if (halo) { ctx.globalAlpha = 0.45 + p[2] * 0.55; ctx.drawImage(halo, p[0] - r * 4.5, p[1] - r * 4.5, r * 9, r * 9); }
        if (p[2] > 0.55 && W > 300) {
          ctx.globalAlpha = Math.min(1, (p[2] - 0.55) * 3.2);
          ctx.fillStyle = colors.label;
          ctx.fillText(h.label, p[0] + r + 7, p[1]);
        }
      }
      ctx.globalAlpha = 1;
    }

    // Ambient scene: 30 fps is plenty and halves the cost
    const FRAME_MS = 1000 / 30;
    let lastDraw = 0, drawMs = 0, draws = 0; // drawMs: moving average of JS draw time (diagnostics)
    // Quality guard: if this device cannot keep a steady pace, stop animating and keep one
    // static frame. Sampling skips the first frames (page load noise).
    const pace = [];
    let runStart = 0, decided = false;
    function frame(now) {
      raf = 0;
      if (!running) return;
      const gap = last ? now - last : 0;
      const dt = Math.min(0.05, gap / 1000);
      last = now;
      if (!decided) {
        if (!runStart) runStart = now;
        const age = now - runStart;
        if (age > 1000 && gap) pace.push(gap);           // skip page-load noise
        if (age > 2500) {                                // decide once, ~1.5 s of samples
          decided = true;
          const sorted = pace.slice().sort((a, b) => a - b);
          const median = sorted.length ? sorted[Math.floor(sorted.length / 2)] : Infinity;
          if (median > 40) { memo.degraded = true; stop(); draw(); return; }
        }
      }
      time += dt;
      rotY += dt * 0.16;
      rotX += (targetX - rotX) * Math.min(1, dt * 3);
      nudgeY *= 1 - Math.min(1, dt * 2.5);
      if (now - lastDraw >= FRAME_MS - 2) {
        lastDraw = now;
        const t0 = performance.now(); draw();
        drawMs = drawMs ? drawMs * 0.9 + (performance.now() - t0) * 0.1 : performance.now() - t0; draws++;
      }
      raf = requestAnimationFrame(frame);
    }

    function start() {
      if (reduce || memo.degraded || running || !visible || document.hidden) return;
      running = true; last = 0; runStart = 0; pace.length = 0;
      raf = requestAnimationFrame(frame);
    }
    function stop() { running = false; if (raf) cancelAnimationFrame(raf); raf = 0; }

    // Pointer nudges rotation (fine pointers only); listener lives on the stage
    const stage = container.closest(".hero-stage") || container;
    const fine = window.matchMedia && window.matchMedia("(pointer: fine)").matches;
    function onMove(e) {
      const r = stage.getBoundingClientRect();
      const x = (e.clientX - r.left) / r.width - 0.5;
      const y = (e.clientY - r.top) / r.height - 0.5;
      targetX = -0.32 + y * 0.5;
      nudgeY = x * 0.5;
    }
    if (fine && !reduce) stage.addEventListener("pointermove", onMove, { passive: true });

    const io = "IntersectionObserver" in window ? new IntersectionObserver(([e]) => {
      visible = e.isIntersecting;
      visible ? start() : stop();
    }, { threshold: 0.02 }) : null;
    if (io) io.observe(container);
    const onVis = () => (document.hidden ? stop() : start());
    document.addEventListener("visibilitychange", onVis);
    const ro = "ResizeObserver" in window ? new ResizeObserver(resize) : null;
    if (ro) ro.observe(container); else window.addEventListener("resize", resize);
    const mo = new MutationObserver(() => { colors = readColors(); buildStatic(); if (!running) draw(); });
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });

    resize();
    draw();
    requestAnimationFrame(() => canvas.classList.add("ready"));
    memo.shown = true;
    start();

    return {
      destroy() {
        stop();
        memo.rotY = rotY; memo.time = time;
        if (io) io.disconnect();
        if (ro) ro.disconnect(); else window.removeEventListener("resize", resize);
        mo.disconnect();
        document.removeEventListener("visibilitychange", onVis);
        stage.removeEventListener("pointermove", onMove);
        canvas.remove();
        container.classList.remove("has-3d");
      },
      get running() { return running; },
      get stats() { return { drawMs: Math.round(drawMs * 100) / 100, draws, particles: N + ring.length, dpr: DPR, degraded: memo.degraded }; },
    };
  }

  window.Atlas3D = { mount };
})();
