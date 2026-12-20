import { expect, test, type Page } from "@playwright/test";

// ---------------------------------------------------------------- helpers ---
type Problems = { errors: string[]; serverErrors: string[] };

/** Fail the test on uncaught JS errors, console errors (incl. CSP violations) and 5xx responses. */
function watch(page: Page): Problems {
  const p: Problems = { errors: [], serverErrors: [] };
  page.on("pageerror", e => p.errors.push(`pageerror: ${e.message}`));
  page.on("console", m => {
    if (m.type() !== "error") return;
    const t = m.text();
    // Google Fonts may be unreachable on an offline CI box; that is not an app defect
    if (/fonts\.(googleapis|gstatic)\.com/.test(t)) return;
    // expected API rejections (e.g. 401 on a wrong password) are logged by the browser as
    // "Failed to load resource"; status codes are asserted separately via serverErrors
    if (/Failed to load resource: the server responded with a status of 4\d\d/.test(t)) return;
    p.errors.push(`console: ${t}`);
  });
  page.on("response", r => {
    if (r.status() >= 500 && r.url().startsWith(new URL(page.url() || "http://127.0.0.1").origin)) {
      p.serverErrors.push(`${r.status()} ${r.request().method()} ${new URL(r.url()).pathname}`);
    }
  });
  return p;
}

function clean(p: Problems) {
  expect(p.errors, "browser errors").toEqual([]);
  expect(p.serverErrors, "server 5xx").toEqual([]);
}

// The page links Google Fonts; when that host is slow or unreachable the "load" event never
// fires and every test times out for a reason that is not an app defect. Serve an empty
// stylesheet instead (set E2E_REAL_FONTS=1 to load the real fonts).
if (!process.env.E2E_REAL_FONTS) {
  test.beforeEach(async ({ page }) => {
    await page.route(/^https:\/\/fonts\.(googleapis|gstatic)\.com\//, route =>
      route.fulfill({ status: 200, contentType: "text/css", body: "" }));
  });
}

const uid = () => `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 7)}`;

async function gotoRoute(page: Page, route: string) {
  await page.evaluate(r => { location.hash = "#/" + r; }, route);
  await expect(page.locator("#root")).not.toBeEmpty();
  await expect(page.locator("#root h1").first()).toBeVisible();
}

async function registerCandidate(page: Page) {
  const email = `e2e.${uid()}@example.com`;
  await page.goto("/");
  await page.locator("#topbar").getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("tab", { name: "Create account" }).click();
  await page.fill("#au_name", "Asha Test");
  await page.fill("#au_email", email);
  await page.fill("#au_pass", "Password123");
  await page.selectOption("#au_role", "candidate");
  await page.getByRole("button", { name: /Create account/ }).click();
  await expect(page.locator("#accountBtn")).toBeVisible();
  return email;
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

async function uploadResume(page: Page) {
  await gotoRoute(page, "analyze");
  const upload = page.waitForResponse(r => r.url().includes("/api/resumes/upload") && r.request().method() === "POST");
  await page.setInputFiles("#resumeFile", { name: "asha-cv.txt", mimeType: "text/plain", buffer: Buffer.from(RESUME) });
  expect((await upload).status()).toBe(200);
  await expect(page.locator("#toast")).toContainText(/Resume uploaded and parsed|Matches/i);
}

async function noHorizontalOverflow(page: Page) {
  const { sw, cw } = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }));
  expect(sw, `page is ${sw}px wide in a ${cw}px viewport`).toBeLessThanOrEqual(cw + 1);
}

// ------------------------------------------------------------------ tests ---
test("boots exactly once: one script tag each, one health call, guard set", async ({ page }) => {
  const p = watch(page);
  let health = 0;
  page.on("request", r => { if (new URL(r.url()).pathname === "/api/health") health++; });
  await page.goto("/");
  await expect(page.locator("#root h1").first()).toBeVisible();
  await page.waitForLoadState("networkidle");
  expect(health, "initApp() must call /api/health exactly once").toBe(1);
  const counts = await page.evaluate(() => {
    const srcs = [...document.querySelectorAll("script[src]")].map(s => new URL((s as HTMLScriptElement).src).pathname);
    return { app: srcs.filter(s => s === "/app.js").length, views: srcs.filter(s => s === "/views.js").length,
             data: srcs.filter(s => s === "/data.js").length, booted: (window as any).__careerAtlasBooted === true };
  });
  expect(counts).toEqual({ app: 1, views: 1, data: 1, booted: true });
  clean(p);
  // A duplicate <script src="views.js"> must not start the app twice. In a classic script the
  // top-level const declarations make the browser reject the second copy before it runs
  // ("Identifier ... has already been declared"); the boot guard covers re-evaluation paths
  // that do not redeclare. Either way: no second /api/health call and the UI is unchanged.
  const html = await page.locator("#root").innerHTML();
  await page.evaluate(() => { const s = document.createElement("script"); s.src = "/views.js?dup=1"; document.body.appendChild(s); });
  await page.waitForTimeout(800);
  expect(health).toBe(1);
  expect(await page.locator("#root").innerHTML()).toBe(html);
  expect(p.errors.every(e => /already been declared|redeclaration of|Can't create duplicate variable/i.test(e)), p.errors.join("\n")).toBe(true);
});

test("home page renders without errors or horizontal overflow", async ({ page }) => {
  const p = watch(page);
  const resp = await page.goto("/");
  expect(resp?.headers()["content-security-policy"]).toContain("frame-ancestors 'none'");
  await expect(page).toHaveTitle(/CareerAtlas/);
  await expect(page.locator("#root h1").first()).toBeVisible();
  await expect(page.locator(".icon svg, svg.lucide").first()).toBeAttached(); // self-hosted icons rendered
  await noHorizontalOverflow(page);
  clean(p);
});

test("public pages render for an anonymous visitor", async ({ page }) => {
  const p = watch(page);
  await page.goto("/");
  for (const r of ["directory", "private", "government", "degrees"]) {
    await gotoRoute(page, r);
    await noHorizontalOverflow(page);
  }
  clean(p);
});

test("register, upload a resume, see matches and every candidate page", async ({ page }) => {
  const p = watch(page);
  await registerCandidate(page);
  await uploadResume(page);

  await gotoRoute(page, "matches");
  await expect(page.locator(".job-card").first()).toBeVisible({ timeout: 20_000 });

  for (const r of ["overview", "profile", "skills", "roadmap", "tracker", "assistant", "government", "settings"]) {
    await gotoRoute(page, r);
    await noHorizontalOverflow(page);
  }
  // the parsed profile survives a reload (token + server state)
  await page.reload();
  await gotoRoute(page, "profile");
  await expect(page.locator("#root")).toContainText("Asha Verma"); // parsed from the uploaded file
  clean(p);
});

test("sign out and sign back in; wrong password is rejected", async ({ page }) => {
  const p = watch(page);
  const email = await registerCandidate(page);
  await page.locator("#accountBtn").click();
  await page.getByRole("menuitem", { name: /Sign out/ }).click();
  await expect(page.locator("#topbar").getByRole("button", { name: "Sign in" })).toBeVisible();

  await page.locator("#topbar").getByRole("button", { name: "Sign in" }).click();
  await page.fill("#au_email", email);
  await page.fill("#au_pass", "WrongPassword9");
  const bad = page.waitForResponse(r => r.url().endsWith("/api/auth/login"));
  await page.locator("#modalRoot").getByRole("button", { name: /^Sign in/ }).click();
  expect((await bad).status()).toBe(401);
  await expect(page.locator("#accountBtn")).toHaveCount(0);

  await page.fill("#au_pass", "Password123");
  await page.locator("#modalRoot").getByRole("button", { name: /^Sign in/ }).click();
  await expect(page.locator("#accountBtn")).toBeVisible();
  clean(p);
});

test("recruiter workspace: every tab renders and ranking loads", async ({ page }) => {
  const p = watch(page);
  await page.goto("/");
  await page.evaluate(() => (window as any).demoLogin("recruiter"));
  for (const tab of ["overview", "openings", "ranking", "compare", "pipeline"]) {
    await gotoRoute(page, `recruiter/${tab}`);
    await noHorizontalOverflow(page);
  }
  await gotoRoute(page, "post");
  clean(p);
});

test("admin console: every tab renders", async ({ page }) => {
  const p = watch(page);
  await page.goto("/");
  await page.evaluate(() => (window as any).demoLogin("admin"));
  for (const tab of ["stats", "users", "private", "govt", "degrees", "skills", "rules", "sources"]) {
    await gotoRoute(page, `admin/${tab}`);
  }
  clean(p);
});

test("theme toggle switches and persists", async ({ page }) => {
  const p = watch(page);
  await page.goto("/");
  const before = await page.locator("html").getAttribute("data-theme");
  await page.locator("#topbar").getByRole("button", { name: /Switch to (dark|light) theme/ }).click();
  await expect(page.locator("html")).not.toHaveAttribute("data-theme", before || "light");
  const after = await page.locator("html").getAttribute("data-theme");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", after!);
  clean(p);
});

test("keyboard: skip link moves focus to the main content", async ({ page, isMobile }) => {
  test.skip(!!isMobile, "no physical keyboard on touch devices");
  await page.goto("/");
  await page.locator(".skip-link").focus();
  await page.keyboard.press("Enter");
  await expect(page.locator("#root")).toBeFocused();
});

test("mobile/tablet: dock navigation works and nothing overflows", async ({ page, isMobile, viewport }) => {
  test.skip(!isMobile && (viewport?.width ?? 1366) > 800, "touch / narrow layouts only");
  const p = watch(page);
  await registerCandidate(page);
  const dock = page.locator("#dock");
  await expect(dock).toBeVisible();
  const items = dock.locator("a.dock-item");
  expect(await items.count()).toBeGreaterThan(2);
  const target = items.nth(1);
  const href = await target.getAttribute("href");
  await target.click();
  await expect(page).toHaveURL(new RegExp(href!.replace(/[/#]/g, "\\$&") + "$"));
  await expect(page.locator("#root h1").first()).toBeVisible();
  await noHorizontalOverflow(page);
  clean(p);
});
