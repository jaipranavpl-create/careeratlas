import { test, expect, Page, APIRequestContext } from "@playwright/test";

// One test per bug that reached the site, so it cannot come back unnoticed.

const RESUME = `Asha Verma
asha.verma@example.com | 9876543210
B.Tech Computer Science, 2019
Experience: Software Engineer, Acme Systems, Jan 2020 - Present
Built Python and FastAPI services with SQL, Docker and React for 20000 users.
Skills: python, sql, fastapi, docker, react, git`;

// evaluated from outside the page: the site's CSP blocks waitForFunction with a string
const until = (page: Page, js: string) => expect.poll(() => page.evaluate(js), { intervals: [30] }).toBe(true);

let n = 0;
const unique = (p: string) => `${p}.${Date.now()}.${process.pid}.${n++}@example.com`;
const PASSWORD = "Str0ng-Regress-Pass!";

async function apiUser(request: APIRequestContext, role = "candidate", resume = role === "candidate") {
  const email = unique(role);
  const r = await request.post("/api/auth/register", { data: { name: "Reg Tester", email, password: PASSWORD, role } });
  expect(r.status()).toBe(201);
  const token = (await r.json()).access_token as string;
  const headers = { Authorization: `Bearer ${token}` };
  if (resume) expect((await request.post("/api/resumes/analyze", { headers, data: { text: RESUME } })).ok()).toBe(true);
  return { email, token, headers };
}

async function openAs(page: Page, token: string, route: string) {
  await page.goto("/");
  await page.evaluate(t => localStorage.setItem("careeratlas-token-v1", t), token);
  await page.goto("/#/" + route);
  await page.reload();
  await expect(page.locator("#accountBtn")).toBeVisible();
}

test("text with HTML entities cannot run script from an inline handler", async ({ page }) => {
  await page.goto("/");
  await until(page, "API_STATE.booted");
  const evil = "Dev&#39;;window.__pwned=1;&#39; \\ \"x\" it's";
  // jsq is a top-level const: page.evaluate with a string can reach it, and CSP blocks eval in the page
  const attr = await page.evaluate(`jsq(${JSON.stringify(evil)})`) as string;
  const got = await page.evaluate(attr => {
    const box = document.createElement("div");
    box.innerHTML = `<button onclick="window.__got='${attr}'">x</button>`;
    document.body.appendChild(box);
    box.querySelector("button")!.click();
    return { pwned: (window as any).__pwned, got: (window as any).__got };
  }, attr);
  expect(got).toEqual({ pwned: undefined, got: evil });
});

test("the next person to sign in never sees the previous user's resume", async ({ page, request }) => {
  const a = await apiUser(request);
  await openAs(page, a.token, "analyze");
  await expect(page.locator("#resumeInput")).toHaveValue(/Asha Verma/);
  // the session ends on the server, then someone else signs in on the same browser
  await request.post("/api/auth/logout", { headers: a.headers });
  const b = await apiUser(request, "candidate", false);
  await openAs(page, b.token, "analyze");
  await expect(page.locator("#resumeInput")).toHaveValue("");
  expect(await page.evaluate(() => localStorage.getItem("careeratlas-state-v1"))).not.toContain("Asha Verma");
});

test("a temporary server error at start does not sign the user out", async ({ page, request }) => {
  const a = await apiUser(request);
  await openAs(page, a.token, "overview");
  await page.route("**/api/auth/me", r => r.fulfill({ status: 503, contentType: "application/json", body: '{"detail":"busy"}' }));
  await page.reload();
  await until(page, "API_STATE.booted");
  expect(await page.evaluate(() => localStorage.getItem("careeratlas-token-v1"))).toBe(a.token);
});

test("a session that ended is reported and clears the page", async ({ page, request }) => {
  const a = await apiUser(request);
  await openAs(page, a.token, "matches");
  await expect(page.locator(".job-card").first()).toBeVisible();
  await request.post("/api/auth/logout", { headers: a.headers });
  await page.locator(".job-card").first().getByRole("button", { name: "Apply" }).click();
  await expect(page.locator("#toast")).toContainText(/session has ended/i);
  await expect(page.locator("#accountBtn")).toHaveCount(0);
});

test("directory: a filter changed while results are loading is still applied", async ({ page }) => {
  let first = true;
  let release = () => {};
  const held = new Promise<void>(res => { release = res; });
  await page.route("**/api/directory?*", async r => {
    if (first) { first = false; await held; }
    await r.continue();
  });
  await page.goto("/#/directory");
  await until(page, "API_STATE.loading.has('directory')");
  await page.locator("#dir_sec").selectOption("govt");
  release();
  await expect(page.locator(".career-card").first()).toBeVisible();
  await expect(page.getByText(/· 0 private ·/)).toBeVisible();
});

test("matches: a failed request shows an error with retry, not endless loading", async ({ page, request }) => {
  const a = await apiUser(request);
  await page.route("**/api/matches", r => r.fulfill({ status: 503, contentType: "application/json", body: '{"detail":"Try later"}' }));
  await openAs(page, a.token, "matches");
  await expect(page.getByText("Try later")).toBeVisible();
  await page.unroute("**/api/matches");
  await page.locator("#root").getByRole("button", { name: "Retry" }).click();
  await expect(page.locator(".job-card").first()).toBeVisible();
});

test("a dialog opened right after another one closes stays open", async ({ page }) => {
  await page.goto("/");
  await until(page, "API_STATE.booted");
  await page.evaluate("openAuthModal('login'); closeModal(); openAuthModal('register')");
  await page.waitForTimeout(500);
  await expect(page.locator("#au_name")).toBeVisible();
});

test("success messages are not styled as errors", async ({ page }) => {
  await page.goto("/");
  await until(page, "API_STATE.booted");
  await page.evaluate("toast('Password updated. Please sign in.', 'success')");
  await expect(page.locator("#toast")).not.toHaveClass(/error/);
  await page.evaluate("toast('Could not save')");
  await expect(page.locator("#toast")).toHaveClass(/error/);
});

test("profile: a value the server rejects is not kept on screen", async ({ page, request }) => {
  const a = await apiUser(request);
  await openAs(page, a.token, "profile");
  const years = page.locator("#pf_years");
  const before = await years.inputValue();
  await years.fill("99");
  await years.press("Tab");
  await expect(page.locator("#toast")).toHaveClass(/error/);
  await expect(years).toHaveValue(before);
});

test("recruiter: Create posting is empty after leaving an edit", async ({ page, request }) => {
  const rec = await apiUser(request, "recruiter");
  const job = await request.post("/api/jobs/private", { headers: rec.headers, data: { title: "Edit Me First", companyName: "Acme", skills: ["python"], level: 1 } });
  expect(job.status()).toBe(201);
  await openAs(page, rec.token, "recruiter/openings");
  await page.getByRole("row", { name: /Edit Me First/ }).getByRole("button", { name: "Edit" }).click();
  await expect(page.locator("#pj_t")).toHaveValue("Edit Me First");
  await page.goto("/#/recruiter/openings");
  await expect(page.getByRole("row", { name: /Edit Me First/ })).toBeVisible();
  await page.goto("/#/post");
  await expect(page.locator("#pj_t")).toHaveValue("");
  await request.delete(`/api/jobs/private/${(await job.json()).job.id}`, { headers: rec.headers });
});

test("search filters while typing and explains an empty result", async ({ page, request }) => {
  const a = await apiUser(request);
  await openAs(page, a.token, "matches");
  await expect(page.locator(".job-card").first()).toBeVisible();
  await page.locator("#mf_q").pressSequentially("zzzz");
  await expect(page.locator("#root")).toContainText("No matches under these filters");
  await expect(page.locator("#mf_q")).toBeFocused();
  await expect(page.locator("#mf_q")).toHaveValue("zzzz");
});

test("dashboard and matches page report the same number of roles", async ({ page, request }) => {
  const a = await apiUser(request);
  await openAs(page, a.token, "matches");
  const tab = page.getByRole("tab", { name: /^Private/ });
  await expect(tab).toBeVisible();
  const count = (await tab.innerText()).replace(/\D/g, "");
  await page.goto("/#/overview");
  await expect(page.locator("#root")).toContainText(`Based on ${count} matching private role records`);
});

test("a weak match is not called a good fit", async ({ page, request }) => {
  const a = await apiUser(request);
  await openAs(page, a.token, "matches");
  await expect(page.locator(".job-card").first()).toBeVisible();
  const cards = await page.locator(".job-card").allInnerTexts();
  for (const c of cards) {
    const score = Number(c.match(/(\d+)%/)![1]);
    expect(/good fit/i.test(c), c).toBe(score >= 60);
  }
});

test("an unknown address says so instead of showing the home page", async ({ page }) => {
  for (const r of ["nosuchpage", "constructor"]) {
    await page.goto("/#/" + r);
    await expect(page.locator("h1")).toContainText("find that page");
  }
});

test("a background refresh keeps what is being typed, and it is saved on leaving the field", async ({ page, request }) => {
  const a = await apiUser(request);
  await openAs(page, a.token, "profile");
  const phone = page.locator("#pf_phone");
  await phone.click();
  await phone.press("ControlOrMeta+a");
  await phone.pressSequentially("+91 98450 11201");
  await page.evaluate("render()");
  await expect(phone).toBeFocused();
  await expect(phone).toHaveValue("+91 98450 11201");
  await phone.press("Tab");
  await expect(page.locator("#toast")).toContainText("Profile updated");
  const saved = await (await request.get("/api/profile", { headers: a.headers })).json();
  expect(saved.profile.phone).toBe("+91 98450 11201");
});

test("recruiter pipeline holds applicants only, and the candidate sees the new status without reloading", async ({ page, request, browser }) => {
  const rec = await apiUser(request, "recruiter");
  const res = await request.post("/api/jobs/private", { headers: rec.headers, data: { title: "Pipeline Check", companyName: "Acme", skills: ["python"], level: 1 } });
  const job = (await res.json()).job;
  const cand = await apiUser(request);
  await openAs(page, cand.token, "tracker");
  await expect(page.locator("#root")).toContainText("No applications yet");
  expect((await request.post("/api/applications", { headers: cand.headers, data: { kind: "private", jobId: job.id } })).status()).toBe(201);

  const ctx = await browser.newContext();
  const rp = await ctx.newPage();
  await openAs(rp, rec.token, "recruiter/overview");
  await rp.locator("#root select").first().selectOption(job.id);
  await rp.goto("/#/recruiter/pipeline");
  await expect(rp.locator(".kcard")).toHaveCount(1);
  await rp.locator(".kcard select").selectOption("Shortlisted");
  await expect(rp.locator("#toast")).toContainText("Shortlisted");
  await ctx.close();

  await page.goto("/#/matches");
  await page.goto("/#/tracker");
  await expect(page.locator(".kcol", { hasText: "Shortlisted" }).locator(".kcard")).toContainText("Pipeline Check");
  await request.delete(`/api/jobs/private/${job.id}`, { headers: rec.headers });
});

test("a late rejection of the old session does not sign out the new one", async ({ page, request }) => {
  const b = await apiUser(request, "candidate", false);
  await page.addInitScript(() => { if (!sessionStorage.getItem("seeded")) { sessionStorage.setItem("seeded", "1"); localStorage.setItem("careeratlas-token-v1", "old.expired.token"); } });
  let release = () => {};
  const held = new Promise<void>(res => { release = res; });
  let first = true;
  await page.route("**/api/auth/me", async r => {
    if (first) { first = false; await held; }
    await r.continue();
  });
  await page.goto("/");
  await expect.poll(() => first).toBe(false);
  await page.evaluate(t => localStorage.setItem("careeratlas-token-v1", t), b.token); // signed in from another tab
  release();
  await expect(page.locator("#accountBtn")).toBeVisible();
});

test("a sample never replaces a real resume without asking", async ({ page, request }) => {
  const u = await apiUser(request);
  await openAs(page, u.token, "analyze");
  await expect(page.locator("#resumeInput")).toHaveValue(/Asha Verma/);
  const saved = async () => (await (await request.get("/api/profile", { headers: u.headers })).json()).profile.name;
  const sample = page.getByRole("button", { name: /Executive/ });

  let asked = "";
  page.once("dialog", d => { asked = d.message(); d.dismiss(); });
  await sample.click();
  await expect.poll(() => asked).toContain("Replace your resume");
  expect(await saved()).toBe("Asha Verma");

  page.once("dialog", d => d.accept());
  await sample.click();
  await expect.poll(saved).toBe("Anita Krishnan");
});

test("a new upload keeps what was corrected in Profile and says so", async ({ page, request }) => {
  const u = await apiUser(request);
  await request.put("/api/profile", { headers: u.headers, data: { age: 29, category: "OBC" } });
  await openAs(page, u.token, "analyze");
  await page.locator("#resumeInput").fill(RESUME + "\nBuilt dashboards in Tableau.");
  await page.getByRole("button", { name: /Analyse resume/ }).click();
  await expect(page.locator("#toast")).toContainText("kept your own entries for: age, category");
  const p = (await (await request.get("/api/profile", { headers: u.headers })).json()).profile;
  expect([p.age, p.category, p.skills.includes("tableau")]).toEqual([29, "OBC", true]);
});

test("the ATS score uses the candidate's best match and is the same on both pages", async ({ page, request }) => {
  const u = await apiUser(request, "candidate", false);
  const nurse = "Meera Joseph\nmeera@example.com | 9447022310\nEDUCATION\nB.Sc Nursing, Kottayam, 2020\nEXPERIENCE\nStaff Nurse, Aster Medcity, Jan 2021 - Present\n"
    + "- Treated 30 patients per shift\nSKILLS\npatient care, emergency care, pharmacology, communication, teamwork";
  expect((await request.post("/api/resumes/analyze", { headers: u.headers, data: { text: nurse } })).ok()).toBe(true);
  await openAs(page, u.token, "overview");
  const tile = page.locator(".stat-tile", { hasText: "ATS score" });
  await expect(tile).toContainText("for Staff Nurse");
  const report = await (await request.post("/api/ats/check", { headers: u.headers, data: { role: "Staff Nurse" } })).json();
  await expect(tile.locator(".stat-val")).toHaveText(report.score + "%");

  await page.evaluate(() => { location.hash = "#/analyze"; });
  await expect(page.locator("#atsRole")).toHaveValue("Staff Nurse");
  await expect(page.locator(".split.ats .score-ring")).toHaveText(report.score + "%");
  // another role: the old report must not be shown under the new name
  await page.locator("#atsRole").selectOption("Data Scientist");
  await expect(page.locator(".check-item", { hasText: "Keywords for" })).toContainText("Data Scientist");
  await expect(page.locator(".split.ats .score-ring")).not.toHaveText(report.score + "%");
});

test("a course still being studied is shown as such, and marking it finished opens graduate posts", async ({ page, request }, info) => {
  const u = await apiUser(request, "candidate", false);
  const y = new Date().getFullYear();
  const text = `Asha Verma\nasha@example.com | 9876543210\nAge: 22\nEDUCATION\nB.Tech Computer Science, NIT Calicut, ${y - 2} - ${y + 2}\nSKILLS\npython, sql, git`;
  expect((await request.post("/api/resumes/analyze", { headers: u.headers, data: { text } })).ok()).toBe(true);
  const eligible = async () => (await (await request.get("/api/matches", { headers: u.headers })).json()).govOk.map((r: any) => r.g.id);
  expect(await eligible()).not.toContain("g7"); // SSC CGL: any graduate

  await openAs(page, u.token, "profile");
  await page.screenshot({ path: info.outputPath("studying.png") });
  await page.getByRole("button", { name: /Computer Science.*studying, change to finished/ }).click();
  await expect(page.getByRole("button", { name: /Computer Science.*finished, change to studying/ })).toBeVisible();
  await expect.poll(eligible).toContain("g7");
});

test("Matches says what else a government post needs instead of plain 'Eligible'", async ({ page, request }, info) => {
  const u = await apiUser(request);
  await request.put("/api/profile", { headers: u.headers, data: { age: 24 } });
  await openAs(page, u.token, "matches");
  await page.getByRole("tab", { name: /Government/ }).click();
  const card = page.locator(".job-card", { hasText: "PSU Engineer Trainee via GATE" });
  await expect(card.locator(".badge.conditional")).toHaveText("Conditional");
  await expect(card).toContainText("Also needed: Valid GATE score");
  await card.screenshot({ path: info.outputPath("gate.png") });
});

test("applying to a recruiter's job without a resume leads to the upload page", async ({ page, request }) => {
  const rec = await apiUser(request, "recruiter"), u = await apiUser(request, "candidate", false);
  const title = `Resume Needed ${Date.now()}`;
  const job = await request.post("/api/jobs/private", { headers: rec.headers, data: { title, companyName: "Acme", skills: ["python"] } });
  expect(job.status()).toBe(201);
  await openAs(page, u.token, "private");
  await page.locator("#pv_q").fill(title);
  await expect(page.locator(".job-card")).toHaveCount(1); // the search has been applied
  await page.locator(".job-card", { hasText: title }).getByRole("button", { name: "Apply" }).click();
  await expect(page.locator("#toast")).toContainText("add your resume before you apply");
  await expect(page).toHaveURL(/#\/analyze$/);
});
