import { expect, test, type Page } from "@playwright/test";

// Phase 3 (premium design & motion) checks: 3D hero lifecycle, reduced motion,
// canvas fallback, data-backed dashboard visuals, roadmap/assistant interactions
// and broken assets. Helpers mirror app.spec.ts.

type Problems = { errors: string[]; badAssets: string[] };
function watch(page: Page): Problems {
  const p: Problems = { errors: [], badAssets: [] };
  page.on("pageerror", e => p.errors.push(`pageerror: ${e.message}`));
  page.on("console", m => {
    if (m.type() !== "error") return;
    const t = m.text();
    if (/fonts\.(googleapis|gstatic)\.com/.test(t)) return;
    if (/Failed to load resource: the server responded with a status of 4\d\d/.test(t)) return;
    p.errors.push(`console: ${t}`);
  });
  page.on("response", r => {
    const u = new URL(r.url());
    if (u.hostname === "127.0.0.1" && !u.pathname.startsWith("/api/") && r.status() >= 400) p.badAssets.push(`${r.status()} ${u.pathname}`);
  });
  return p;
}
function clean(p: Problems) {
  expect(p.errors, "browser errors").toEqual([]);
  expect(p.badAssets, "broken assets").toEqual([]);
}
if (!process.env.E2E_REAL_FONTS) {
  test.beforeEach(async ({ page }) => {
    await page.route(/^https:\/\/fonts\.(googleapis|gstatic)\.com\//, route => route.fulfill({ status: 200, contentType: "text/css", body: "" }));
  });
}
const uid = () => `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 7)}`;
async function gotoRoute(page: Page, route: string) {
  await page.evaluate(r => { location.hash = "#/" + r; }, route);
  await expect(page.locator("#root h1").first()).toBeVisible();
}
const RESUME = `Asha Verma
asha.verma@example.com | +91 98450 11201 | Bengaluru
Age: 24 | Category: OBC

EXPERIENCE
Data Analyst, Mu Sigma, Jul 2022 - Present
- Built Power BI dashboards and SQL reports for retail clients

EDUCATION
B.Tech Computer Science and Engineering, PES University, 2022

SKILLS
Python, SQL, Excel, Power BI, Tableau, Statistics, Pandas
`;
async function candidateWithResume(page: Page) {
  await page.goto("/");
  await page.locator("#topbar").getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("tab", { name: "Create account" }).click();
  await page.fill("#au_name", "Asha Test");
  await page.fill("#au_email", `e2e.${uid()}@example.com`);
  await page.fill("#au_pass", "Lantern-Orbit-57");
  await page.selectOption("#au_role", "candidate");
  await page.getByRole("button", { name: /Create account/ }).click();
  await expect(page.locator("#accountBtn")).toBeVisible();
  await gotoRoute(page, "analyze");
  const upload = page.waitForResponse(r => r.url().includes("/api/resumes/upload") && r.request().method() === "POST");
  await page.setInputFiles("#resumeFile", { name: "asha-cv.txt", mimeType: "text/plain", buffer: Buffer.from(RESUME) });
  expect((await upload).status()).toBe(200);
}
const heroRunning = (page: Page) => page.evaluate(() => {
  const s = (window as any).CAFX && (window as any).CAFX.heroScene;
  return s ? s.running : null;
});

test("3D hero: loads lazily, renders, and pauses when scrolled away", async ({ page, viewport }) => {
  const p = watch(page);
  await page.goto("/");
  if (!(await page.locator("#heroStage .stage-core").isVisible())) {
    // small screens hide the 3D stage: the scene must not be created at all
    await page.waitForTimeout(2000);
    await expect(page.locator(".atlas3d")).toHaveCount(0);
    clean(p);
    return;
  }
  await expect(page.locator("#heroStage .atlas3d")).toBeAttached({ timeout: 15_000 });
  await expect(page.locator("#heroStage .stage-core")).toHaveClass(/has-3d/);
  // the canvas has real pixels drawn (not a blank surface)
  await expect.poll(() => page.evaluate(() => {
    const c = document.querySelector("#heroStage .atlas3d") as HTMLCanvasElement | null;
    if (!c || !c.width) return 0;
    const d = c.getContext("2d")!.getImageData(0, 0, c.width, c.height).data;
    let n = 0; for (let i = 3; i < d.length; i += 4 * 97) if (d[i] > 0) n++;
    return n;
  }), { timeout: 8000 }).toBeGreaterThan(20);
  // on a desktop viewport the loop runs, unless the quality guard measured a slow device and
  // switched to a static frame (headless software rendering often does)
  if ((viewport?.width || 0) >= 1000) await expect.poll(() => page.evaluate(() => {
    const s = (window as any).CAFX.heroScene; return !!s && (s.running || s.stats.degraded);
  })).toBe(true);
  // off-screen → the animation loop stops
  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
  await expect.poll(() => heroRunning(page), { timeout: 5000 }).toBe(false);
  // leaving the landing page removes the scene
  await gotoRoute(page, "atlas");
  await expect(page.locator(".atlas3d")).toHaveCount(0);
  clean(p);
});

test("reduced motion: static 3D frame, no loop, content visible immediately", async ({ page }) => {
  const p = watch(page);
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  await expect(page.locator("html")).toHaveClass(/fx-reduced/);
  if (await page.locator("#heroStage .stage-core").isVisible()) await expect(page.locator("#heroStage .atlas3d")).toBeAttached({ timeout: 15_000 });
  await page.waitForTimeout(600);
  expect(await heroRunning(page)).not.toBe(true); // false, or null where the stage is hidden
  // scroll-reveal content is shown without waiting for animation
  expect(await page.locator(".reveal:not(.in)").count()).toBe(0);
  // tilt never applies a transform
  const t = await page.locator(".tier-card").first().evaluate(el => getComputedStyle(el).transform);
  expect(t === "none" || /^matrix\(1, 0, 0, 1, 0, 0\)$/.test(t)).toBe(true);
  clean(p);
});

test("no canvas support: hero falls back to the static composition without errors", async ({ page }) => {
  const p = watch(page);
  await page.addInitScript(() => { (HTMLCanvasElement.prototype as any).getContext = () => null; });
  await page.goto("/");
  await expect(page.locator("#root h1").first()).toBeVisible();
  await expect(page.locator(".fc-profile")).toBeVisible();
  await page.waitForTimeout(1500);
  await expect(page.locator(".atlas3d")).toHaveCount(0);
  clean(p);
});

test("dashboard, roadmap and assistant visuals use real data and work by keyboard", async ({ page, isMobile }) => {
  const p = watch(page);
  await candidateWithResume(page);
  const matches = page.waitForResponse(r => r.url().endsWith("/api/matches") && r.status() === 200);
  await gotoRoute(page, "overview");
  const data = await (await matches).json();

  // readiness hero and insight figures match the API response
  await expect(page.locator(".dash-hero")).toBeVisible({ timeout: 20_000 });
  if (data.fit.length) await expect(page.locator(".dash-hero h2")).toContainText(data.fit[0].job.title);
  // counted like the Matches page, which hides scores under 25% by default
  const shown = data.fit.filter((r: { score: number }) => r.score >= 25).length;
  await expect(page.locator(".insight").first()).toContainText(`How your ${shown.toLocaleString("en-IN")} private roles score`);
  const bars = await page.locator(".vbar .v").allTextContents();
  expect(bars.map(Number).reduce((a, b) => a + b, 0)).toBe(shown);
  // a brand-new account has no applications: empty state, no invented pipeline
  await expect(page.locator(".insight").nth(2)).toContainText("No applications yet.");

  // roadmap: connected journey with exactly one current phase (unless all complete)
  await gotoRoute(page, "roadmap");
  await expect(page.locator(".journey")).toBeVisible({ timeout: 20_000 });
  expect(await page.locator(".j-step.current").count()).toBeLessThanOrEqual(1);
  const card = page.locator(".j-card").last();
  const wasOpen = await card.evaluate(el => (el as HTMLDetailsElement).open);
  if (!isMobile) {
    await card.locator("summary").focus();
    await page.keyboard.press("Enter");
  } else {
    await card.locator("summary").tap();
  }
  await expect.poll(() => card.evaluate(el => (el as HTMLDetailsElement).open)).toBe(!wasOpen);

  // assistant: typing indicator while the reply is pending, then the reply
  await gotoRoute(page, "assistant");
  await expect(page.locator(".msg-row.bot").first()).toBeVisible({ timeout: 15_000 }); // history loaded
  await page.route("**/api/assistant/chat", async route => { await new Promise(r => setTimeout(r, 900)); await route.continue(); });
  const before = await page.locator(".msg-row.bot").count();
  await page.fill("#chatInput", "What skills should I learn?");
  await page.getByRole("button", { name: /Send/ }).click();
  await expect(page.locator(".msg.typing")).toBeVisible();
  await expect(page.locator(".ai-head .ai-orb")).toHaveClass(/thinking/);
  await expect(page.locator(".msg.typing")).toHaveCount(0, { timeout: 15_000 });
  await expect.poll(() => page.locator(".msg-row.bot").count()).toBeGreaterThan(before);
  // the composer is not covered by the floating dock
  const covered = await page.evaluate(() => {
    const b = document.querySelector(".chat-input-row .btn")!.getBoundingClientRect();
    const dock = document.getElementById("dock")!.getBoundingClientRect();
    return b.bottom > dock.top && b.top < dock.bottom && b.right > dock.left && b.left < dock.right;
  });
  expect(covered).toBe(false);
  clean(p);
});

test("landing atlas section links into the education atlas at the chosen level", async ({ page }) => {
  const p = watch(page);
  await page.goto("/");
  const stage = page.getByRole("button", { name: "Explore ITI in the education atlas" });
  await stage.click(); // the locator re-resolves if the page re-renders meanwhile
  await expect(page).toHaveURL(/#\/atlas/);
  await expect(page.locator(".atlas-chips button[aria-pressed='true']")).toContainText("ITI");
  clean(p);
});
