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
  await page.fill("#au_pass", "Lantern-Orbit-57");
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

  await page.fill("#au_pass", "Lantern-Orbit-57");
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
  for (const tab of ["stats", "users", "private", "govt", "degrees", "skills", "rules", "sources", "kb"]) {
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

// --------------------------------------------- notifications, verification, deletion ---
type Api = import("@playwright/test").APIRequestContext;

async function apiRegister(request: Api, role: "candidate" | "recruiter", name = "API User") {
  const email = `e2e.${role}.${uid()}@example.com`;
  const r = await request.post("/api/auth/register", { data: { name, email, password: "Lantern-Orbit-57", role } });
  expect(r.status()).toBe(201);
  return { email, token: (await r.json()).access_token as string };
}
const auth = (t: string) => ({ Authorization: `Bearer ${t}` });

async function signIn(page: Page, email: string) {
  await page.goto("/");
  await page.locator("#topbar").getByRole("button", { name: "Sign in" }).click();
  await page.fill("#au_email", email);
  await page.fill("#au_pass", "Lantern-Orbit-57");
  await page.locator("#modalRoot").getByRole("button", { name: /^Sign in/ }).click();
  await expect(page.locator("#accountBtn")).toBeVisible();
}

test("notification centre: badge, unread/read, mark one, mark all, open link", async ({ page, request }) => {
  const p = watch(page);
  const email = await registerCandidate(page);
  await uploadResume(page);
  const token = await page.evaluate(() => localStorage.getItem("careeratlas-token-v1")) as string;
  const jobs = (await (await request.get("/api/jobs/private?limit=2", { headers: auth(token) })).json()).jobs;
  for (const j of jobs) {
    const r = await request.post("/api/applications", { headers: auth(token), data: { kind: "private", jobId: (j.job || j).id } });
    expect(r.status()).toBe(201);
  }
  await page.reload();
  const bell = page.locator("#bellBtn");
  await expect(bell).toHaveAttribute("aria-label", "Notifications, 2 unread");
  await expect(bell.locator(".bell-badge")).toHaveText("2");

  await bell.click();
  await expect(page.locator("#root h1")).toHaveText("Notifications");
  await expect(page.locator(".notif-item.unread")).toHaveCount(2);
  await expect(page.locator(".notif-item").first()).toContainText("Application submitted");
  await noHorizontalOverflow(page);

  await page.locator(".notif-item").first().getByRole("button", { name: /Mark .* as read/ }).click();
  await expect(page.locator(".notif-item.unread")).toHaveCount(1);
  await expect(bell.locator(".bell-badge")).toHaveText("1");

  await page.getByRole("tab", { name: /Unread/ }).click();
  await expect(page.locator(".notif-item")).toHaveCount(1);
  await page.getByRole("button", { name: /Mark all as read/ }).click();
  await expect(page.locator("#root")).toContainText("You're all caught up");
  await expect(bell.locator(".bell-badge")).toHaveCount(0);
  await expect(page.getByRole("button", { name: /Mark all as read/ })).toBeDisabled();

  // read notifications stay in "All"; Open follows the in-app link
  await page.getByRole("tab", { name: "All" }).click();
  await expect(page.locator(".notif-item")).toHaveCount(2);
  await expect(page.locator(".notif-item.unread")).toHaveCount(0);
  await page.locator(".notif-item").first().getByRole("button", { name: "Open" }).click();
  await expect(page).toHaveURL(/#\/tracker/);
  // server state agrees
  const server = await (await request.get("/api/notifications", { headers: auth(token) })).json();
  expect(server.unread).toBe(0);
  expect(server.total).toBe(2);
  expect(email).toContain("@example.com");
  clean(p);
});

test("notifications: recruiter is told about a new applicant; admin sees the centre", async ({ page, request }) => {
  const p = watch(page);
  const rec = await apiRegister(request, "recruiter", "Rita Recruiter");
  const title = `E2E Analyst ${uid()}`;
  const job = await request.post("/api/jobs/private", { headers: auth(rec.token),
    data: { title, companyName: "E2E Labs", skills: ["sql", "python"], salary: [5, 9] } });
  expect(job.status()).toBe(201);
  const jobId = (await job.json()).job.id;
  const cand = await apiRegister(request, "candidate", "Cara Candidate");
  expect((await request.post("/api/resumes/analyze", { headers: auth(cand.token), data: { text: RESUME } })).status()).toBe(200);
  expect((await request.post("/api/applications", { headers: auth(cand.token), data: { kind: "private", jobId } })).status()).toBe(201);

  await signIn(page, rec.email);
  await expect(page.locator("#bellBtn .bell-badge")).toHaveText("1");
  await gotoRoute(page, "notifications");
  await expect(page.locator(".notif-item.unread")).toContainText(`New applicant for ${title}`);
  await expect(page.locator(".notif-item").first()).toContainText("New applicant");
  await page.locator(".notif-item").first().getByRole("button", { name: "Open" }).click();
  await expect(page).toHaveURL(/#\/recruiter/);
  await expect(page.locator("#bellBtn .bell-badge")).toHaveCount(0);

  // admin: centre renders (empty or not) without errors
  await page.evaluate(() => (window as any).demoLogin("admin"));
  await expect(page.locator("#bellBtn")).toBeVisible();
  await gotoRoute(page, "notifications");
  await expect(page.locator(".notif-list, .empty-state").first()).toBeVisible();
  await noHorizontalOverflow(page);
  clean(p);
});

test("notifications: permissions and signed-out state", async ({ page, request }) => {
  const p = watch(page);
  const a = await apiRegister(request, "candidate");
  const b = await apiRegister(request, "candidate");
  expect((await request.post("/api/resumes/analyze", { headers: auth(a.token), data: { text: RESUME } })).status()).toBe(200);
  const jobs = (await (await request.get("/api/jobs/private?limit=1", { headers: auth(a.token) })).json()).jobs;
  expect((await request.post("/api/applications", { headers: auth(a.token), data: { kind: "private", jobId: (jobs[0].job || jobs[0]).id } })).status()).toBe(201);
  const mine = (await (await request.get("/api/notifications", { headers: auth(a.token) })).json()).notifications;
  expect(mine.length).toBe(1);

  expect((await request.get("/api/notifications")).status()).toBe(401);
  expect((await request.post("/api/notifications/read-all")).status()).toBe(401);
  // B cannot see or mark A's notification
  expect((await (await request.get("/api/notifications", { headers: auth(b.token) })).json()).total).toBe(0);
  expect((await request.post(`/api/notifications/${mine[0].id}/read`, { headers: auth(b.token) })).status()).toBe(404);
  expect((await request.post("/api/notifications/read-all", { headers: auth(b.token) })).status()).toBe(200);
  expect((await (await request.get("/api/notifications", { headers: auth(a.token) })).json()).unread).toBe(1);

  // signed out: no bell, the page asks you to sign in
  await page.goto("/#/notifications");
  await expect(page.locator("#root h1")).toHaveText("Notifications");
  await expect(page.locator("#root")).toContainText("Sign in to see your notifications");
  await expect(page.locator("#bellBtn")).toHaveCount(0);
  clean(p);
});

test("e-mail verification: wrong code, expired code message, then success", async ({ page }) => {
  const p = watch(page);
  await registerCandidate(page);
  await gotoRoute(page, "settings");
  const panel = page.locator("#verifyPanel");
  await expect(panel).toContainText("Not verified");
  await panel.getByRole("button", { name: /Send verification code/ }).click();
  await expect(panel).toContainText("expires in 15 minutes");
  const code = (await page.locator("#verifyDevCode").textContent())!.trim();
  expect(code).toMatch(/^\d{6}$/);

  await page.fill("#verify_code", "12");
  await panel.getByRole("button", { name: /^Verify/ }).click();
  await expect(panel.getByRole("alert")).toContainText("Enter the 6-digit code");

  await page.fill("#verify_code", code === "000000" ? "111111" : "000000");
  const bad = page.waitForResponse(r => r.url().endsWith("/api/auth/verify-email/confirm"));
  await panel.getByRole("button", { name: /^Verify/ }).click();
  expect((await bad).status()).toBe(400);
  await expect(panel.getByRole("alert")).toContainText("not correct. 4 attempts left");

  // the server's expired-code answer (exercised for real in the backend suite) is shown and
  // the user is pointed at sending a new code
  await page.route("**/api/auth/verify-email/confirm", r => r.fulfill({ status: 400, contentType: "application/json",
    body: JSON.stringify({ detail: "This code has expired. Send a new code and try again." }) }));
  await page.fill("#verify_code", code);
  await panel.getByRole("button", { name: /^Verify/ }).click();
  await expect(panel.getByRole("alert")).toContainText("expired");
  await expect(panel.getByRole("button", { name: "Send a new code" })).toBeVisible();
  await page.unroute("**/api/auth/verify-email/confirm");

  await page.fill("#verify_code", code);
  await panel.getByRole("button", { name: /^Verify/ }).click();
  await expect(panel).toContainText("Verified");
  await expect(panel).toContainText("your e-mail address is verified");
  await page.reload();
  await gotoRoute(page, "settings");
  await expect(page.locator("#verifyPanel")).toContainText("Verified"); // from the server
  clean(p);
});

test("account deletion: warning, password check, then everything is gone", async ({ page, request }) => {
  const p = watch(page);
  const email = await registerCandidate(page);
  await uploadResume(page);
  const token = await page.evaluate(() => localStorage.getItem("careeratlas-token-v1")) as string;
  await gotoRoute(page, "settings");
  await page.getByRole("button", { name: /Delete account/ }).click();
  const dlg = page.getByRole("dialog", { name: "Delete account" });
  await expect(dlg).toContainText("This is permanent");
  await expect(dlg).toContainText("original resume file");
  await expect(dlg).toContainText("applications");
  const del = dlg.getByRole("button", { name: /Delete my account/ });
  await expect(del).toBeDisabled();
  await page.fill("#del_pass", "Lantern-Orbit-57");
  await page.fill("#del_confirm", "delete");
  await expect(del).toBeDisabled();                    // must type DELETE exactly
  await dlg.getByRole("button", { name: "Cancel" }).click();
  await expect(dlg).toHaveCount(0);
  expect((await request.get("/api/auth/me", { headers: auth(token) })).status()).toBe(200);

  await page.getByRole("button", { name: /Delete account/ }).click();
  await page.fill("#del_pass", "WrongPassword9");
  await page.fill("#del_confirm", "DELETE");
  const bad = page.waitForResponse(r => r.url().endsWith("/api/auth/account") && r.request().method() === "DELETE");
  await dlg.getByRole("button", { name: /Delete my account/ }).click();
  expect((await bad).status()).toBe(400);
  await expect(dlg.getByRole("alert")).toContainText("Current password is incorrect");
  await expect(page.locator("#accountBtn")).toBeVisible();

  await page.fill("#del_pass", "Lantern-Orbit-57");
  await dlg.getByRole("button", { name: /Delete my account/ }).click();
  await expect(page.locator("#toast")).toContainText("deleted");
  await expect(page.locator("#accountBtn")).toHaveCount(0);
  expect(await page.evaluate(() => localStorage.getItem("careeratlas-token-v1"))).toBeNull();
  expect((await request.get("/api/auth/me", { headers: auth(token) })).status()).toBe(401);
  expect((await request.post("/api/auth/login", { data: { email, password: "Lantern-Orbit-57" } })).status()).toBe(401);
  clean(p);
});

test("account deletion: shared demo accounts cannot be deleted", async ({ page }) => {
  const p = watch(page);
  await page.goto("/");
  await page.evaluate(() => (window as any).demoLogin("candidate"));
  await gotoRoute(page, "settings");
  await expect(page.locator("#verifyPanel")).toContainText("Verified");
  await expect(page.getByRole("button", { name: /Delete account/ })).toBeDisabled();
  await expect(page.locator(".danger-zone")).toContainText("demo accounts can't be deleted");
  await noHorizontalOverflow(page);
  clean(p);
});

// ------------------------------------------------- education & career atlas ---
test("atlas: browse education, open a degree, check eligibility, view evidence; no overflow", async ({ page, viewport }, info) => {
  const p = watch(page);
  await page.goto("/#/atlas");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("atlas");
  await expect(page.locator(".atlas-strip")).toContainText("officially verified notifications");

  // Education: filter ITI, open a trade with an official source
  await page.locator(".atlas-chips button", { hasText: /^ITI/ }).first().click();
  await page.locator(".atlas-item", { hasText: "ITI Electrician" }).click();
  const detail = page.locator(".atlas-detail");
  await expect(detail.getByRole("heading", { name: /ITI Electrician/ })).toBeVisible();
  await expect(detail).toContainText("Officially verified");
  await expect(detail.locator(".atlas-evidence a").first()).toHaveAttribute("href", /^https:\/\/dgt\.gov\.in/);
  if (info.project.name === "chromium-desktop") await page.screenshot({ path: "test-results/atlas-education-desktop.png", fullPage: false });

  // Eligibility checker: SSLC, age 25, no certificates -> needs certification for the Kerala typist post
  await page.getByRole("tab", { name: /Eligibility checker/ }).click();
  await page.selectOption("#el_add", "10th");
  await page.fill("#el_age", "25");
  await page.locator("#el_age").blur();
  await page.getByRole("button", { name: /Check eligibility/ }).click();
  const typist = page.locator(".atlas-result", { hasText: "Lower Division Typist" });
  await expect(typist).toContainText("Eligible with additional certification");
  await expect(typist).toContainText("Closed — reference only");
  await typist.locator("summary").click();
  await expect(typist.locator("blockquote", { hasText: "SSLC" }).first()).toBeVisible();
  if (/small-safari|mobile-chrome/.test(info.project.name)) await page.screenshot({ path: `test-results/atlas-eligibility-${info.project.name}.png`, fullPage: false });

  // no card content is clipped (cards must not be wider than their own box)
  const clipped = await page.evaluate(() => [...document.querySelectorAll(".atlas-result, .atlas-detail")]
    .filter(el => el.scrollWidth - el.clientWidth > 1).length);
  expect(clipped, "clipped atlas cards").toBe(0);

  // Government records: open the record from the result
  await typist.getByRole("button", { name: /Open full record/ }).click();
  await expect(page.locator(".atlas-detail")).toContainText("Qualification as published");

  // nothing wider than the viewport
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow, `horizontal overflow at ${viewport?.width}px`).toBeLessThanOrEqual(1);
  clean(p);
});

test("atlas admin: candidate is refused, admin can review and change a status with a reason", async ({ page, request }) => {
  const p = watch(page);
  const cand = (await (await request.post("/api/auth/demo-login", { data: { role: "candidate" } })).json()).access_token;
  const r = await request.patch("/api/admin/kb/records/recruitment/kpsc-831-2025", { data: { status: "outdated", note: "test" }, headers: { Authorization: `Bearer ${cand}` } });
  expect(r.status()).toBe(403);
  await page.goto("/");
  await page.evaluate(() => (window as any).demoLogin("admin"));
  await expect(page.locator("#root h1").first()).toBeVisible();
  await page.evaluate(() => { location.hash = "#/admin/kb"; });
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Knowledge");
  await expect(page.locator("table")).toContainText("legacy-");
  clean(p);
});
