import { expect, test, type Page } from "@playwright/test";

// Google / GitHub sign-in in a real browser. The provider's page is replaced by a stand-in that
// sends the browser back like the provider would; the server side is mocked in server.py.
type Who = { email: string; name?: string; verified?: boolean; id?: string };
const PROVIDERS = { google: "https://accounts.google.com/**", github: "https://github.com/login/oauth/**" } as const;
type Provider = keyof typeof PROVIDERS;
const uid = () => `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 7)}`;

test.beforeEach(async ({ page }) => {
  await page.route(/^https:\/\/fonts\.(googleapis|gstatic)\.com\//, r => r.fulfill({ status: 200, contentType: "text/css", body: "" }));
  // the animated 3D hero is covered by design.spec.ts; here it only slows software-rendered browsers
  await page.emulateMedia({ reducedMotion: "reduce" });
});

/** Start-up re-renders the top bar; act on it only afterwards. (A string: API_STATE is a script-level const.) */
const booted = (page: Page) => expect.poll(() => page.evaluate("API_STATE.booted").catch(() => false)).toBe(true);

/** `who` = the person who approves; "cancel" = they press Cancel at the provider. */
async function provider(page: Page, name: Provider, who: Who | "cancel") {
  await page.unroute(PROVIDERS[name]);
  await page.route(PROVIDERS[name], route => {
    const q = new URL(route.request().url()).searchParams;
    const back = new URL(q.get("redirect_uri")!);
    back.searchParams.set("state", q.get("state")!);
    if (who === "cancel") back.searchParams.set("error", "access_denied");
    else {
      const identity = { id: String(Math.floor(Math.random() * 1e12)), name: "Gita Rao", verified: true, nonce: q.get("nonce"), ...who };
      back.searchParams.set("code", Buffer.from(JSON.stringify(identity)).toString("base64url"));
    }
    return route.fulfill({ contentType: "text/html", body: `<script>location.replace(${JSON.stringify(back.href)})</script>` });
  });
}

async function openSignIn(page: Page, tab?: "Create account") {
  await page.goto("/");
  await booted(page);
  await page.locator("#topbar").getByRole("button", { name: "Sign in" }).click();
  if (tab) await page.getByRole("tab", { name: tab }).click();
}
const btn = (page: Page, label: string) => page.getByRole("dialog").getByRole("button", { name: `Continue with ${label}` });

test("social buttons: on both tabs, both themes, no overflow", async ({ page }, info) => {
  for (const theme of ["light", "dark"]) {
    for (const tab of [undefined, "Create account"] as const) {
      await openSignIn(page, tab);
      await page.evaluate(`applyTheme("${theme}")`);
      await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
      for (const l of ["Google", "GitHub"]) {
        await btn(page, l).scrollIntoViewIfNeeded();
        await expect(btn(page, l)).toBeVisible();
        const b = (await btn(page, l).boundingBox())!;
        expect(b.height).toBeGreaterThanOrEqual(44);
        expect(b.x).toBeGreaterThanOrEqual(0);
        expect(b.x + b.width).toBeLessThanOrEqual(page.viewportSize()!.width);
      }
      await expect(page.locator(".or-divider")).toHaveText("OR");
      const box = page.locator(".modal-box");
      expect(await box.evaluate(e => e.scrollWidth - e.clientWidth)).toBeLessThanOrEqual(1);
      await page.waitForTimeout(450); // dialog entrance animation
      await page.screenshot({ path: `test-results/social-${tab ? "register" : "login"}-${theme}-${info.project.name}.png` });
    }
  }
  await page.getByRole("tab", { name: "Reset" }).click();
  await expect(page.locator("[data-social]")).toHaveCount(0);
});

for (const [name, label] of [["google", "Google"], ["github", "GitHub"]] as const) {
  test(`${name}: sign up, land on the dashboard, sign out, sign in again`, async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", e => errors.push(e.message));
    const who = { email: `soc.${uid()}@example.com`, id: String(Math.floor(Math.random() * 1e12)) };
    await provider(page, name, who);
    await openSignIn(page, "Create account");
    await btn(page, label).click();
    await expect(page).toHaveURL(/#\/overview$/, { timeout: 30_000 });
    await expect(page.locator("#accountBtn")).toBeVisible();
    expect(new URL(page.url()).search).toBe(""); // result parameters are cleaned up
    const me = await page.evaluate(async () => (await fetch("/api/auth/me", { headers: { Authorization: "Bearer " + localStorage.getItem("careeratlas-token-v1") } })).json());
    expect(me).toMatchObject({ email: who.email, role: "candidate", email_verified: true, has_password: false });
    await page.reload();
    await booted(page);
    await expect(page.locator("#accountBtn")).toBeVisible();

    await page.locator("#accountBtn").click();
    await page.getByRole("menuitem", { name: /Sign out/ }).click();
    await page.locator("#topbar").getByRole("button", { name: "Sign in" }).click();
    await btn(page, label).click();
    await expect(page.locator("#accountBtn")).toBeVisible();
    expect(errors).toEqual([]);
  });
}

test("recruiter chosen on Create account lands in the recruiter workspace", async ({ page }) => {
  await provider(page, "github", { email: `rec.${uid()}@example.com` });
  await openSignIn(page, "Create account");
  await page.selectOption("#au_role", "recruiter");
  await btn(page, "GitHub").click();
  await expect(page).toHaveURL(/#\/recruiter\/overview$/, { timeout: 30_000 });
});

test("cancelled, unverified and forged returns show a message and do not sign in", async ({ page }) => {
  await provider(page, "google", "cancel");
  await openSignIn(page);
  await btn(page, "Google").click();
  await expect(page.locator("#socialError")).toContainText("cancelled");
  await expect(btn(page, "Google")).toBeEnabled();

  await provider(page, "github", { email: `u.${uid()}@example.com`, verified: false });
  await btn(page, "GitHub").click();
  await expect(page.locator("#socialError")).toContainText("no verified email");

  await page.goto("/api/auth/oauth/github/callback?code=stolen&state=forged");
  await expect(page.locator("#socialError")).toContainText("started here");
  await page.goto("/?oauth=error&provider=google&reason=%3Cimg%20src%3Dx%20onerror%3Dalert(1)%3E");
  await expect(page.locator("#socialError")).toContainText("didn't work");
  await page.goto("/?oauth=ok&provider=google"); // no ticket cookie
  await expect(page.locator("#socialError")).toBeVisible();
  await expect(page.locator("#accountBtn")).toHaveCount(0);
});

test("double click starts one attempt; loading state; server message is shown", async ({ page }) => {
  let calls = 0;
  let release = () => {};
  const gate = new Promise<void>(r => { release = r; });
  await page.route("**/api/auth/oauth/google/start", async route => {
    calls++;
    await gate;
    await route.fulfill({ status: 503, json: { detail: "Google sign-in is not set up on this server yet." } });
  });
  await openSignIn(page);
  await btn(page, "Google").evaluate((b: HTMLElement) => { b.click(); b.click(); });
  const busy = page.locator('[data-social="google"]');
  await expect(busy).toHaveText("Connecting to Google…");
  await expect(busy).toBeDisabled();
  await expect(page.locator('[data-social="github"]')).toBeDisabled();
  release();
  await expect(page.locator("#socialError")).toContainText("not set up");
  await expect(btn(page, "Google")).toBeEnabled();
  expect(calls).toBe(1);
});

test("settings: a password account connects and disconnects GitHub; a social account sets a password", async ({ page }) => {
  const email = `set.${uid()}@example.com`;
  await openSignIn(page, "Create account");
  await page.fill("#au_name", "Asha Test");
  await page.fill("#au_email", email);
  await page.fill("#au_pass", "Lantern-Orbit-57");
  await page.getByRole("button", { name: /Create account/ }).click();
  await expect(page.locator("#accountBtn")).toBeVisible();
  await provider(page, "github", { email });
  await page.evaluate(() => { location.hash = "#/settings"; });
  await page.getByRole("button", { name: "Connect GitHub" }).click();
  await expect(page.getByRole("button", { name: "Disconnect GitHub" })).toBeVisible();
  await expect(page).toHaveURL(/#\/settings$/);
  await page.getByRole("button", { name: "Disconnect GitHub" }).click();
  await expect(page.getByRole("button", { name: "Connect GitHub" })).toBeVisible();

  await page.locator("#accountBtn").click();
  await page.getByRole("menuitem", { name: /Sign out/ }).click();
  await provider(page, "google", { email: `np.${uid()}@example.com` });
  await page.locator("#topbar").getByRole("button", { name: "Sign in" }).click();
  await btn(page, "Google").click();
  await expect(page).toHaveURL(/#\/overview$/, { timeout: 30_000 });
  await page.evaluate(() => { location.hash = "#/settings"; });
  await expect(page.locator("#set_curp")).toHaveCount(0);
  await page.getByRole("button", { name: "Disconnect Google" }).click();
  await expect(page.locator("#socialError")).toContainText("Set a password first");
  await page.fill("#set_newp", "Harbour-Kite-83");
  await page.getByRole("button", { name: "Set password" }).click();
  await expect(page.locator("#set_curp")).toBeVisible();
});
