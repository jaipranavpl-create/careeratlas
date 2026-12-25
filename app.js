// ============================================================================
// CareerAtlas — Career Intelligence Platform
// Core runtime: state, theme, FastAPI client, icons, routing, floating dock,
// animation system, landing page and authentication.
// ============================================================================

const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const cap = s => String(s || "").replace(/\b\w/g, c => c.toUpperCase());
// For a JS string inside an inline on* attribute. The browser decodes HTML entities before it runs
// the handler, so "&" must be escaped too: otherwise a stored "&#39;" would end the string.
const jsq = s => String(s ?? "").replace(/\\/g, "\\\\").replace(/'/g, "\\'").replace(/\r?\n/g, "\\n").replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");

const API_BASE = window.CAREERATLAS_API_BASE || (location.protocol === "file:" ? "http://127.0.0.1:8000" : "");
const TOKEN_KEY = "careeratlas-token-v1";
const THEME_KEY = "careeratlas-theme-v1";
const STATE_KEY = "careeratlas-state-v1";

const S = Object.assign(
  {
    role: "candidate",
    user: null,
    text: "",
    profile: null,
    apps: [],
    govt: JSON.parse(JSON.stringify(GOVT_JOBS)),
    chat: [],
    settings: {
      theme: localStorage.getItem(THEME_KEY) || "light",
      email_notifications: true,
      job_alerts: true,
      application_updates: true,
      profile_visible: false,
      allow_recruiter_contact: false,
    },
  },
  JSON.parse(localStorage.getItem(STATE_KEY) || "null") || {}
);

function saveState() {
  localStorage.setItem(STATE_KEY, JSON.stringify(S));
}

const UI = {
  mobileMenu: false,
  matchTab: "private",
  matchFilter: { q: "", dept: "", level: "", min: 25 },
  matchLimit: 20,
  dir: { category: "all", degreeId: "", sector: "all", q: "", limit: 30 },
  privFilter: { q: "", company: "", dept: "", level: "", limit: 24 },
  govFilter: { q: "", sector: "", onlyEligible: false },
  degId: "btech_cse",
  degQ: "",
  atsRole: "",
  roadRole: "",
  roadTab: "private",
  roadGovt: "",
  recTab: "overview",
  recJob: "",
  recEditingJob: null,
  recCompareIds: [],
  adminTab: "stats",
  authMode: "login",
  resetEmail: "",
  resetCodeHint: "",
  notifFilter: "all",    // all | unread
  verify: null,          // e-mail verification panel: { sent, busy, msg, kind, devCode }
};

const API_STATE = {
  online: false,
  booted: false,
  health: null,
  privateJobs: null,
  degrees: null,
  directory: null,
  directoryKey: "",
  matches: null,
  matchesKey: "",
  ats: null,
  atsKey: "",
  roadmapPriv: null,
  roadmapPrivKey: "",
  roadmapGov: null,
  roadmapGovKey: "",
  recJobs: null,
  recData: {},
  recCompare: null,
  adminStats: null,
  adminUsers: null,
  adminPrivJobs: null,
  adminDegrees: null,
  adminSkills: null,
  adminRules: null,
  adminSources: null,
  notifs: null,          // { items, total } for the current filter
  notifKey: "",
  notifUnread: 0,
  notifError: "",
  loading: new Set(),
  errors: {},            // loader name -> { key, msg }: a failed request is shown, not retried in a loop
};

const DEG = Object.fromEntries(DEGREES.map(d => [d.id, d]));
DEG.eng_generic = { id: "eng_generic", name: "B.E./B.Tech (stream not detected)", level: 3 };
DEG["12th_any"] = { id: "12th_any", name: "12th pass", level: 2 };

const allPrivate = () => (API_STATE.privateJobs && API_STATE.privateJobs.length ? API_STATE.privateJobs : PRIVATE_JOBS);
const allDegrees = () => (API_STATE.degrees && API_STATE.degrees.length ? API_STATE.degrees : DEGREES);
const companyInfo = j => COMPANIES[j.company] || { name: j.companyName || "Employer", color: j.companyColor || "#19382B", hq: j.location, sector: j.dept };
const initials = n => (n || "CA").replace(/[^A-Za-z ]/g, "").split(" ").filter(Boolean).slice(0, 2).map(w => w[0]).join("").toUpperCase() || "CA";
const lpa = s => (!s || s.length < 2 || (!s[0] && !s[1])) ? "Not disclosed" : (s[1] >= 100 ? `₹${(s[0] / 100).toFixed(1)}–${(s[1] / 100).toFixed(1)} Cr` : `₹${s[0]}–${s[1]} LPA`);
const fmtNum = n => Number(n || 0).toLocaleString("en-IN");

// ------------------------------------------------------------- THEME & ICONS -
function applyTheme(theme) {
  const t = theme === "dark" ? "dark" : "light";
  document.documentElement.setAttribute("data-theme", t);
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute("content", t === "dark" ? "#0D1511" : "#F7F7F0");
  localStorage.setItem(THEME_KEY, t);
  S.settings.theme = t;
  saveState();
}
applyTheme(S.settings.theme);

const REDUCED_MOTION = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : { matches: false };

function icon(name, cls = "") {
  return `<i data-lucide="${name}" class="icon ${cls}" aria-hidden="true"></i>`;
}
function refreshIcons() {
  if (window.lucide && typeof window.lucide.createIcons === "function") {
    window.lucide.createIcons();
  }
}

function toast(msg, kind = "") {
  const el = $("#toast");
  if (!el) return;
  const isErr = kind === "error" || kind !== "success" && /fail|could not|invalid|error|required|please/i.test(String(msg));
  el.textContent = msg;
  el.classList.toggle("error", isErr);
  el.classList.add("show");
  clearTimeout(el._t);
  el._t = setTimeout(() => el.classList.remove("show"), Math.max(3000, String(msg).length * 60)); // time to read it
}

// ------------------------------------------------------------- API CLIENT ----
function getToken() { return localStorage.getItem(TOKEN_KEY) || ""; }
function setToken(t) { if (t) localStorage.setItem(TOKEN_KEY, t); else localStorage.removeItem(TOKEN_KEY); }

// "Age: must be less than or equal to 80" instead of the validator's raw wording
function fieldError(d) {
  const msg = String(d.msg || "Invalid value").replace(/^Value error, /, "").replace(/^Input should be /, "must be ");
  const field = (d.loc || []).filter(x => typeof x === "string" && x !== "body").pop();
  if (!field || !/^must be |^String should|^List should/.test(msg)) return msg;
  const label = { years: "Experience", minExp: "Minimum experience", companyName: "Company name" }[field] || cap(field.replace(/_/g, " "));
  return `${label}: ${msg}`;
}

async function apiFetch(path, opts = {}) {
  const headers = Object.assign({}, opts.headers || {});
  const tok = getToken();
  if (tok) headers["Authorization"] = "Bearer " + tok;
  if (opts.json !== undefined) {
    headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(opts.json);
  }
  const resp = await fetch(API_BASE + path, Object.assign({}, opts, { headers }));
  if (!resp.ok) {
    let msg = `Request failed (${resp.status})`;
    let code = "";
    try {
      const err = await resp.json();
      msg = typeof err.detail === "string" ? err.detail : (Array.isArray(err.detail) ? err.detail.map(fieldError).join("; ") : msg);
      code = err.code || "";
    } catch {}
    const err = new Error(msg);
    err.status = resp.status;
    err.code = code;
    // The session expired or was ended elsewhere. /auth/me is handled by syncAuthenticatedUser;
    // a token that is no longer the current one belongs to an earlier session.
    if (resp.status === 401 && tok && tok === getToken() && path !== "/api/auth/me") {
      clearSession("Your session has ended. Please sign in again.");
    }
    throw err;
  }
  return resp.json();
}

function invalidateCaches() {
  API_STATE.matches = null; API_STATE.matchesKey = "";
  API_STATE.directory = null; API_STATE.directoryKey = "";
  API_STATE.ats = null; API_STATE.atsKey = "";
  API_STATE.roadmapPriv = null; API_STATE.roadmapPrivKey = "";
  API_STATE.roadmapGov = null; API_STATE.roadmapGovKey = "";
  API_STATE.recData = {};
  API_STATE.recCompare = null;
  API_STATE.errors = {};
  API_STATE.ai = {};
  API_STATE.identities = null;
}

// Remove everything that belongs to one account, so the next person on this browser never sees it
function forgetUserData() {
  S.user = null;
  S.profile = null;
  S.apps = [];
  S.chat = [];
  S.text = "";
  ["recJobs", "adminStats", "adminUsers", "adminPrivJobs", "adminDegrees", "adminSkills", "adminRules", "adminSources", "notifs"]
    .forEach(k => { API_STATE[k] = null; });
  API_STATE.notifKey = ""; API_STATE.notifUnread = 0; API_STATE.notifError = "";
  Object.assign(UI, { verify: null, recJob: "", recEditingJob: null, recCompareIds: [], atsRole: "", roadRole: "", roadGovt: "", chatDraft: "", chatSeen: 0, chatBusy: false });
  if (UI.atlas) Object.assign(UI.atlas, { elig: null, eligRes: null, eligErr: "", eligPicked: false });
  invalidateCaches();
}

// One cached API request behind a page. `key` identifies the inputs: if they change while a request
// is running, the render() below asks again with the new ones.
async function loadInto(name, key, request, apply) {
  const failed = API_STATE.errors[name];
  if (API_STATE.loading.has(name) || (failed && failed.key === key)) return;
  API_STATE.loading.add(name);
  const tok = getToken();
  let res, err;
  try { res = await request(); } catch (e) { err = e; }
  API_STATE.loading.delete(name);
  if (tok === getToken()) { // otherwise the answer belongs to another session
    if (err) API_STATE.errors[name] = { key, msg: err.message || "Request failed" };
    else { delete API_STATE.errors[name]; apply(res); }
  }
  markFresh();
  render();
}
function retryLoad(name) { delete API_STATE.errors[name]; render(); }
function loadError(name, what) {
  const e = API_STATE.errors[name];
  if (!e) return "";
  return `<div class="card empty-state error-state" role="alert"><div class="empty-icon">${icon("alert-triangle", "icon-lg")}</div>
    <h3>Couldn't load ${esc(what)}</h3><p class="small">${esc(e.msg)}</p><button class="btn" onclick="retryLoad('${jsq(name)}')">Retry</button></div>`;
}

async function refreshPublicCatalog() {
  if (!API_STATE.online) return;
  try {
    const [privRes, govRes, degRes] = await Promise.all([
      apiFetch("/api/jobs/private"),
      apiFetch("/api/jobs/govt"),
      apiFetch("/api/degrees"),
    ]);
    API_STATE.privateJobs = privRes.matched ? privRes.jobs.map(r => r.job) : privRes.jobs;
    S.govt = govRes.jobs;
    API_STATE.degrees = degRes.degrees;
    degRes.degrees.forEach(d => { if (!DEG[d.id]) DEG[d.id] = d; }); // degrees added by an admin
    saveState();
  } catch {}
}

async function syncAuthenticatedUser() {
  if (!API_STATE.online) return;
  const tok = getToken();
  if (tok) {
    try {
      const user = await apiFetch("/api/auth/me");
      if (tok !== getToken()) return syncAuthenticatedUser(); // someone else signed in meanwhile (another tab)
      if (!S.user || S.user.id !== user.id) forgetUserData();
      S.user = user;
      S.role = user.role;
    } catch (e) {
      // only a rejected session signs the user out, not a busy server or a lost connection
      if (tok !== getToken()) return syncAuthenticatedUser(); // the rejected token is no longer the one in use
      if (e.status === 401 || e.status === 403) { setToken(""); forgetUserData(); }
    }
  } else {
    forgetUserData();
  }
  saveState();
  await refreshPublicCatalog();
  if (getToken() && S.user) {
    try {
      const [profRes, appRes, setRes] = await Promise.all([
        apiFetch("/api/profile").catch(() => ({ profile: S.profile })),
        apiFetch("/api/applications").catch(() => ({ applications: S.apps })),
        apiFetch("/api/settings").catch(() => ({ settings: S.settings })),
      ]);
      S.profile = profRes.profile || null;
      S.text = (S.profile && S.profile.resume_text) || "";
      S.apps = appRes.applications || [];
      if (setRes.settings) {
        S.settings = Object.assign({}, S.settings, setRes.settings);
        applyTheme(S.settings.theme);
      }
      saveState();
    } catch {}
    await refreshUnreadCount();
  }
}

// ------------------------------------------------------------- NOTIFICATIONS -
async function refreshUnreadCount() {
  if (!API_STATE.online || !getToken() || !S.user) return;
  try {
    const res = await apiFetch("/api/notifications?unread_only=true&limit=1");
    const changed = res.unread !== API_STATE.notifUnread;
    API_STATE.notifUnread = res.unread || 0;
    if (changed) {
      updateBellBadge();
      // a new notification arrived while the centre is open: reload the list
      if (currentRoute() === "notifications" && API_STATE.notifs) { API_STATE.notifs = null; API_STATE.notifKey = ""; render(); }
    }
  } catch {}
}

function bellLabel() {
  const n = API_STATE.notifUnread;
  return n ? `Notifications, ${n} unread` : "Notifications";
}

// Update the badge in place so a background refresh never closes menus or resets inputs
function updateBellBadge() {
  const btn = $("#bellBtn");
  if (!btn) return;
  const n = API_STATE.notifUnread;
  btn.setAttribute("aria-label", bellLabel());
  btn.title = bellLabel();
  let badge = btn.querySelector(".bell-badge");
  if (!n) { if (badge) badge.remove(); return; }
  if (!badge) { badge = document.createElement("span"); badge.className = "bell-badge"; badge.setAttribute("aria-hidden", "true"); btn.appendChild(badge); }
  badge.textContent = n > 99 ? "99+" : String(n);
}

if (!window.__careerAtlasNotifPoll) {
  window.__careerAtlasNotifPoll = true;
  setInterval(() => { if (document.visibilityState === "visible") refreshUnreadCount(); }, 60000);
  window.addEventListener("focus", () => refreshUnreadCount());
}

async function initApp() {
  let social = takeOAuthReturn();
  try {
    const health = await apiFetch("/api/health");
    API_STATE.online = true;
    API_STATE.health = health;
    social = await finishSocialSignIn(social);
    await syncAuthenticatedUser();
  } catch {
    API_STATE.online = false;
  }
  API_STATE.booted = true;
  render();
  showSocialResult(social);
}

// ------------------------------------------------------------- HELPERS -------
function candLevel(p) {
  if (!p) return 1;
  const y = Number(p.years || 0);
  let l = y < 2 ? 1 : y < 5 ? 2 : y < 8 ? 3 : y < 12 ? 4 : y < 16 ? 5 : 6;
  if (p.exec && y >= 12) l = Math.max(l, 6);
  return l;
}

function profileCompletion(p) {
  if (!p) return 0;
  let score = 0;
  if (p.name && p.name !== "Candidate") score += 15;
  if (p.email) score += 15;
  if (p.phone) score += 10;
  if (p.degrees && p.degrees.length) score += 20;
  if (p.skills && p.skills.length >= 3) score += 20;
  if (p.years !== undefined && p.years !== null) score += 10;
  if (p.age !== null && p.age !== undefined && p.age !== "") score += 10;
  return Math.min(100, score);
}

function eligBadge(status) {
  const s = String(status || "VERIFY").toUpperCase();
  const cls = s === "DIRECT" ? "direct" : s === "CONDITIONAL" ? "conditional" : s === "NOT ELIGIBLE" ? "not-eligible" : "verify";
  const label = s === "DIRECT" ? "Eligible" : s === "CONDITIONAL" ? "Conditional" : s === "NOT ELIGIBLE" ? "Not eligible" : "Verify";
  return `<span class="badge ${cls}" title="Eligibility: ${esc(s)}"><span class="dot"></span>${esc(label)}</span>`;
}

function scoreColor(s) {
  return s >= 75 ? "var(--success)" : s >= 50 ? "var(--olive)" : "var(--warning)";
}
// Matches below this score are hidden by default, so every page must count the same way
const MIN_MATCH = 25;
const shownMatches = list => list.filter(r => r.score >= MIN_MATCH);
function scoreClass(s) { return s >= 75 ? "good" : s >= 50 ? "mid" : "low"; }
function scoreRing(score, size = 60) {
  const v = Math.max(0, Math.min(100, Math.round(Number(score) || 0)));
  return `<div class="score-ring ${scoreClass(v)}" style="--p:${v};--size:${size}px" role="img" aria-label="Match score ${v} percent">${v}%</div>`;
}

function chipsFor(detail) {
  return `<div class="chips">${detail.map(d => `<span class="chip ${d.st}" title="${d.st === "partial" ? "Related: " + esc(d.via) : d.st === "have" ? "Matched" : "Missing"}">${d.st === "have" ? "✓" : d.st === "partial" ? "≈" : "✕"} ${esc(d.s)}</span>`).join("")}</div>`;
}

// Provenance of a job record. The catalogue ships as sample data (see data.js);
// recruiter-posted jobs are real platform postings but not independently verified;
// government records are reference summaries that must be checked officially.
function recordStatus(kind, job) {
  if (job && job.deadline) {
    const d = new Date(job.deadline);
    if (!isNaN(d) && d < new Date()) return { cls: "expired", label: "Expired", tip: "Application deadline has passed" };
  }
  if (job && job.verified === true) return { cls: "verified", label: "Verified active", tip: "Verified against an official source" };
  if (kind === "govt") return { cls: "reference", label: "Reference · verify officially", tip: "Summary of a typical notification. Confirm dates and eligibility on the official portal." };
  if (job && job.custom) return { cls: "unverified", label: "Recruiter posted · unverified", tip: "Posted by a recruiter on this platform; not independently verified" };
  return { cls: "sample", label: "Sample record", tip: "Demonstration data — not a live vacancy" };
}
function recordTag(kind, job) {
  const r = recordStatus(kind, job);
  return `<span class="record-tag ${r.cls}" title="${esc(r.tip)}">${icon(r.cls === "verified" ? "badge-check" : r.cls === "expired" ? "calendar-x" : r.cls === "reference" ? "landmark" : r.cls === "sample" ? "flask-conical" : "circle-dashed")} ${esc(r.label)}</span>`;
}

// Mirrors backend services/directory.py::_govt_official_source
function govtOfficialSource(org) {
  const low = String(org || "").toLowerCase();
  if (low.includes("upsc")) return "UPSC Official Notification (upsc.gov.in)";
  if (low.includes("ssc")) return "SSC Official Portal (ssc.gov.in)";
  if (low.includes("ibps")) return "IBPS Official Portal (ibps.in)";
  if (low.includes("sbi")) return "SBI Careers (sbi.co.in/careers)";
  if (low.includes("reserve bank") || low.includes("rbi")) return "RBI Opportunities (rbi.org.in)";
  if (low.includes("railway") || low.includes("rrb")) return "Railway Recruitment Boards (indianrailways.gov.in)";
  if (low.includes("isro")) return "ISRO Careers (isro.gov.in)";
  if (low.includes("drdo")) return "DRDO RAC (rac.gov.in)";
  return `${org} Official Recruitment Notification`;
}

function skeleton(kind = "list", n = 3) {
  if (kind === "tiles") {
    return `<div class="grid g4" aria-hidden="true">${Array.from({ length: n }).map(() => `<div class="skel-card"><div class="skel line" style="width:50%"></div><div class="skel title" style="height:34px;width:40%"></div><div class="skel line" style="width:70%"></div></div>`).join("")}</div>`;
  }
  return `<div class="skeleton-wrap" aria-hidden="true">${Array.from({ length: n }).map(() => `
    <div class="skel-card" style="grid-template-columns:auto 1fr;align-items:start;column-gap:16px">
      <div class="skel circle"></div>
      <div style="display:grid;gap:10px"><div class="skel title"></div><div class="skel line" style="width:70%"></div><div class="skel line" style="width:90%"></div></div>
    </div>`).join("")}</div>`;
}
function loadingBlock(text = "Loading…", kind = "list", n = 3) {
  return `<div role="status" aria-live="polite"><span class="sr-only">${esc(text)}</span><p class="small muted" style="margin:0 0 12px">${esc(text)}</p>${skeleton(kind, n)}</div>`;
}
function offlineBlock(what = "this page") {
  return `<div class="card empty-state error-state">
    <div class="empty-icon">${icon("cloud-off", "icon-lg")}</div>
    <h3>Can't reach the CareerAtlas server</h3>
    <p class="small" style="max-width:420px;margin:0 auto 18px">${esc(what)} needs the backend API. Start it with <code>uvicorn app.main:app --port 8000</code> and retry.</p>
    <button class="btn" onclick="location.reload()">${icon("refresh-cw")} Retry</button>
  </div>`;
}
function emptyBlock(title, text, iconName = "inbox", actions = "") {
  return `<div class="card empty-state">
    <div class="empty-icon">${icon(iconName, "icon-lg")}</div>
    <h3>${title}</h3>
    ${text ? `<p class="small" style="max-width:440px;margin:0 auto 18px">${text}</p>` : ""}
    ${actions ? `<div class="row" style="justify-content:center">${actions}</div>` : ""}
  </div>`;
}

// ------------------------------------------------------------- ROUTING -------
function go(route) {
  UI.mobileMenu = false;
  location.hash = "#/" + route;
}

function routeParts() {
  const parts = (location.hash.replace(/^#\/?/, "") || "home").split("?")[0].split("/").filter(Boolean);
  return { route: parts[0] || "home", sub: parts[1] || "" };
}
function currentRoute() {
  return routeParts().route;
}

const RECRUITER_TABS = ["overview", "openings", "ranking", "compare", "pipeline"];
const ADMIN_TABS = ["stats", "users", "private", "govt", "degrees", "skills", "rules", "sources", "kb"];

// Sync tab state from the URL (deep links such as #/admin/users)
function syncTabsFromHash() {
  const { route, sub } = routeParts();
  if (route === "recruiter" && RECRUITER_TABS.includes(sub)) UI.recTab = sub;
  if (route === "admin" && ADMIN_TABS.includes(sub)) UI.adminTab = sub;
}
// Keep the URL in step with in-page tab changes without triggering navigation
function syncHashFromTabs() {
  const { route, sub } = routeParts();
  let want = "";
  if (route === "recruiter" && sub !== UI.recTab) want = "#/recruiter/" + UI.recTab;
  if (route === "admin" && sub !== UI.adminTab) want = "#/admin/" + UI.adminTab;
  if (want && history.replaceState) history.replaceState(null, "", want);
}
function locationKey() {
  const r = currentRoute();
  if (r === "recruiter") return "recruiter/" + UI.recTab;
  if (r === "admin") return "admin/" + UI.adminTab;
  return r;
}
function homeRouteFor(role) {
  return role === "recruiter" ? "recruiter/overview" : role === "admin" ? "admin/stats" : "overview";
}

// Role-aware navigation model: [href, short label, icon, full name, matching location keys]
const NAV = {
  guest: [
    ["home", "Home", "house", "Home", ["home"]],
    ["directory", "Explore", "compass", "Explore careers", ["directory", "atlas"]],
    ["degrees", "Degrees", "graduation-cap", "Degrees to jobs", ["degrees"]],
    ["private", "Private", "building-2", "Private-sector jobs", ["private"]],
    ["government", "Government", "landmark", "Government jobs", ["government"]],
  ],
  candidate: [
    ["overview", "Home", "house", "Candidate dashboard", ["overview", "home"]],
    ["directory", "Explore", "compass", "Explore careers", ["directory", "atlas", "degrees", "private", "government"]],
    ["matches", "My Jobs", "briefcase", "Matches, applications & roadmap", ["matches", "tracker", "skills", "roadmap", "assistant"]],
    ["analyze", "Resume", "file-text", "Resume analysis & ATS", ["analyze"]],
    ["profile", "Profile", "user-round", "Profile & account", ["profile", "settings"]],
  ],
  recruiter: [
    ["recruiter/overview", "Dashboard", "layout-dashboard", "Recruitment dashboard", ["recruiter/overview", "home"]],
    ["recruiter/openings", "My Jobs", "briefcase", "Job openings", ["recruiter/openings", "post"]],
    ["recruiter/ranking", "Candidates", "users", "Candidate ranking & comparison", ["recruiter/ranking", "recruiter/compare"]],
    ["recruiter/pipeline", "Applications", "kanban", "Application pipeline", ["recruiter/pipeline"]],
    ["settings", "Profile", "user-round", "Profile & account settings", ["settings"]],
  ],
  admin: [
    ["admin/stats", "Dashboard", "layout-dashboard", "Platform dashboard", ["admin/stats", "home"]],
    ["admin/users", "Users", "users", "User management", ["admin/users"]],
    ["admin/private", "Jobs", "briefcase", "Job management", ["admin/private", "admin/degrees", "admin/skills"]],
    ["admin/govt", "Government", "landmark", "Government recruitment", ["admin/govt", "admin/rules", "admin/sources", "admin/kb"]],
    ["settings", "Settings", "settings", "Account settings", ["settings"]],
  ],
};

// Section sub-navigation: [href, label, location key]
const SUBNAV = {
  explore: [["directory", "Career directory", "directory"], ["atlas", "Education atlas", "atlas"], ["degrees", "Degrees to jobs", "degrees"], ["private", "Private jobs", "private"], ["government", "Government jobs", "government"]],
  myjobs: [["matches", "Matches", "matches"], ["tracker", "Applications", "tracker"], ["skills", "Skill gaps", "skills"], ["roadmap", "Roadmap", "roadmap"], ["assistant", "AI assistant", "assistant"]],
  profile: [["profile", "Profile", "profile"], ["settings", "Account settings", "settings"]],
  recJobs: [["recruiter/openings", "Openings", "recruiter/openings"], ["post", "Create posting", "post"]],
  recCands: [["recruiter/ranking", "Ranking", "recruiter/ranking"], ["recruiter/compare", "Compare", "recruiter/compare"]],
  admJobs: [["admin/private", "Private jobs", "admin/private"], ["admin/degrees", "Degrees", "admin/degrees"], ["admin/skills", "Skill catalogue", "admin/skills"]],
  admGovt: [["admin/govt", "Notifications", "admin/govt"], ["admin/rules", "Eligibility rules", "admin/rules"], ["admin/sources", "Data sources", "admin/sources"], ["admin/kb", "Knowledge base", "admin/kb"]],
};

function navRole() {
  return S.user ? (NAV[S.role] ? S.role : "candidate") : "guest";
}

function subnavFor(key) {
  const role = navRole();
  let group = null;
  if (role === "candidate") {
    if (["directory", "atlas", "degrees", "private", "government"].includes(key)) group = "explore";
    else if (["matches", "tracker", "skills", "roadmap", "assistant"].includes(key)) group = "myjobs";
    else if (["profile", "settings"].includes(key)) group = "profile";
  } else if (role === "guest") {
    if (["directory", "atlas"].includes(key)) group = "explore";
  } else if (role === "recruiter") {
    if (["recruiter/openings", "post"].includes(key)) group = "recJobs";
    else if (["recruiter/ranking", "recruiter/compare"].includes(key)) group = "recCands";
  } else if (role === "admin") {
    if (["admin/private", "admin/degrees", "admin/skills"].includes(key)) group = "admJobs";
    else if (["admin/govt", "admin/rules", "admin/sources", "admin/kb"].includes(key)) group = "admGovt";
  }
  if (!group) return "";
  return `<nav class="subnav" aria-label="Section navigation">${SUBNAV[group].map(([href, label, k]) =>
    `<a href="#/${href}" class="${k === key ? "on" : ""}" ${k === key ? 'aria-current="page"' : ""}>${esc(label)}</a>`).join("")}</nav>`;
}

// ------------------------------------------------------------- DOCK ----------
function renderDock() {
  const dock = $("#dock");
  if (!dock) return;
  const role = navRole();
  const items = NAV[role];
  const key = locationKey();
  const sig = role + "|" + items.map(i => i[0]).join(",") + "|" + S.apps.length;
  if (dock.dataset.sig !== sig) {
    dock.dataset.sig = sig;
    dock.innerHTML = `<span class="dock-indicator" aria-hidden="true"></span>` + items.map(([href, label, ic, full]) => `
      <a class="dock-item" href="#/${href}" data-key="${href}" data-tip="${esc(full)}" aria-label="${esc(full)}">
        ${icon(ic)}<span class="dock-label">${esc(label)}</span>
        ${role === "candidate" && href === "matches" && S.apps.length ? `<span class="dock-badge" aria-label="${S.apps.length} applications">${S.apps.length}</span>` : ""}
      </a>`).join("");
    dock.hidden = false;
    refreshIcons();
  }
  let activeEl = null;
  $$("#dock .dock-item").forEach(el => {
    const item = items.find(i => i[0] === el.dataset.key);
    const on = !!item && item[4].includes(key);
    el.classList.toggle("active", on);
    if (on) { el.setAttribute("aria-current", "page"); activeEl = el; }
    else el.removeAttribute("aria-current");
  });
  positionDockIndicator(activeEl);
}
function positionDockIndicator(activeEl) {
  const ind = $("#dock .dock-indicator");
  if (!ind) return;
  activeEl = activeEl || $("#dock .dock-item.active");
  if (!activeEl) { ind.style.opacity = "0"; return; }
  ind.style.opacity = "1";
  ind.style.width = activeEl.offsetWidth + "px";
  ind.style.transform = `translateX(${activeEl.offsetLeft}px)`;
}
window.addEventListener("resize", () => positionDockIndicator());

// ------------------------------------------------------------- MOTION --------
let REVEAL_OBSERVER = null;
function runMotion(isEnter) {
  const reduce = REDUCED_MOTION.matches;
  // Scroll reveal
  const reveals = $$(".reveal:not(.in)");
  if (reduce || !isEnter || !("IntersectionObserver" in window)) {
    reveals.forEach(el => el.classList.add("in"));
  } else {
    if (REVEAL_OBSERVER) REVEAL_OBSERVER.disconnect();
    REVEAL_OBSERVER = new IntersectionObserver(entries => {
      entries.forEach(e => { if (e.isIntersecting) { e.target.classList.add("in"); REVEAL_OBSERVER.unobserve(e.target); } });
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.08 });
    reveals.forEach(el => REVEAL_OBSERVER.observe(el));
  }
  // Counters — only for genuine values rendered with data-count
  if (isEnter && !reduce) {
    $$("[data-count]").forEach(el => {
      const target = Number(el.dataset.count);
      if (!isFinite(target) || target <= 0) return;
      const suffix = el.dataset.suffix || "";
      const start = performance.now(), dur = 1100;
      const step = now => {
        const t = Math.min(1, (now - start) / dur);
        const eased = 1 - Math.pow(1 - t, 3);
        el.textContent = fmtNum(Math.round(target * eased)) + suffix;
        if (t < 1) requestAnimationFrame(step);
      };
      el.textContent = "0" + suffix;
      requestAnimationFrame(step);
    });
  }
}

// Gentle pointer parallax on the hero composition (fine pointers only)
function bindParallax() {
  const stage = $("#heroStage");
  if (!stage || REDUCED_MOTION.matches || !window.matchMedia("(pointer: fine)").matches) return;
  const layers = $$("#heroStage [data-depth]");
  let raf = 0;
  stage.onmousemove = e => {
    const r = stage.getBoundingClientRect();
    const x = (e.clientX - r.left) / r.width - 0.5;
    const y = (e.clientY - r.top) / r.height - 0.5;
    cancelAnimationFrame(raf);
    raf = requestAnimationFrame(() => layers.forEach(l => {
      const d = Number(l.dataset.depth) || 0;
      l.style.transform = `translate3d(${(-x * d * 26).toFixed(1)}px, ${(-y * d * 20).toFixed(1)}px, 0)`;
    }));
  };
  stage.onmouseleave = () => layers.forEach(l => { l.style.transform = ""; });
}

window.addEventListener("scroll", () => {
  const tb = $("#topbar");
  if (tb) tb.classList.toggle("scrolled", window.scrollY > 8);
}, { passive: true });

// ------------------------------------------------------------- MODALS / AUTH -
let MODAL_RETURN_FOCUS = null;
function openModal(html, wide = false, label = "Dialog") {
  const root = $("#modalRoot");
  if (!root) return;
  if (root.style.display !== "grid") MODAL_RETURN_FOCUS = document.activeElement;
  clearTimeout(root._closing); // a dialog that is still fading out must not close this one
  root.classList.remove("closing");
  root.style.display = "grid";
  root.innerHTML = `<div class="modal-box ${wide ? "wide" : ""}" role="dialog" aria-modal="true" aria-label="${esc(label)}">${html}</div>`;
  root.onclick = e => { if (e.target === root) closeModal(); };
  refreshIcons();
  const first = root.querySelector("input, select, textarea, button:not([aria-label='Close dialog'])");
  if (first) setTimeout(() => first.focus(), 30);
}

function closeModal() {
  const root = $("#modalRoot");
  if (!root || root.style.display === "none") return;
  const finish = () => {
    root.style.display = "none";
    root.innerHTML = "";
    root.classList.remove("closing");
    if (MODAL_RETURN_FOCUS && document.body.contains(MODAL_RETURN_FOCUS)) MODAL_RETURN_FOCUS.focus();
  };
  if (REDUCED_MOTION.matches) return finish();
  root.classList.add("closing");
  clearTimeout(root._closing);
  root._closing = setTimeout(finish, 190);
}

document.addEventListener("keydown", e => {
  const root = $("#modalRoot");
  if (e.key === "Escape") {
    if (root && root.style.display === "grid") closeModal();
    const pop = $("#accountMenu");
    if (pop && !pop.hidden) toggleAccountMenu(false);
  }
  // Keep keyboard focus inside an open dialog
  if (e.key === "Tab" && root && root.style.display === "grid") {
    const f = [...root.querySelectorAll("button, [href], input, select, textarea, [tabindex]:not([tabindex='-1'])")].filter(el => !el.disabled && el.offsetParent !== null);
    if (!f.length) return;
    if (e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); f[f.length - 1].focus(); }
    else if (!e.shiftKey && document.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
  }
});

// ------------------------------------------------------------- SOCIAL SIGN-IN -
// Google / GitHub. The browser only starts the flow and collects the normal session at the end;
// identity checks, client secrets and provider tokens stay on the server.
const SOCIAL = {
  google: {
    label: "Google", authHost: "accounts.google.com",
    logo: `<svg class="social-logo" viewBox="0 0 18 18" aria-hidden="true" focusable="false"><path fill="#4285F4" d="M17.64 9.2c0-.64-.06-1.25-.16-1.84H9v3.48h4.84a4.14 4.14 0 0 1-1.8 2.72v2.26h2.92c1.7-1.57 2.68-3.88 2.68-6.62z"/><path fill="#34A853" d="M9 18c2.43 0 4.47-.8 5.96-2.18l-2.92-2.26c-.8.54-1.84.86-3.04.86-2.34 0-4.32-1.58-5.03-3.7H.96v2.33A9 9 0 0 0 9 18z"/><path fill="#FBBC05" d="M3.97 10.71A5.41 5.41 0 0 1 3.68 9c0-.6.1-1.17.29-1.71V4.96H.96a9 9 0 0 0 0 8.08l3.01-2.33z"/><path fill="#EA4335" d="M9 3.58c1.32 0 2.5.45 3.44 1.35l2.58-2.59A9 9 0 0 0 .96 4.96l3.01 2.33C4.68 5.16 6.66 3.58 9 3.58z"/></svg>`,
  },
  github: {
    label: "GitHub", authHost: "github.com",
    logo: `<svg class="social-logo" viewBox="0 0 16 16" aria-hidden="true" focusable="false"><path fill="currentColor" d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82a7.6 7.6 0 0 1 4 0c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8z"/></svg>`,
  },
};

// Reasons are fixed codes from the server; unknown ones get the generic text
function socialErrorText(provider, reason) {
  const p = (SOCIAL[provider] || { label: "Social" }).label;
  return {
    cancelled: `${p} sign-in was cancelled. You can try again or use your email.`,
    invalid_state: `We couldn't confirm that this ${p} sign-in started here. Try again, and check that cookies are allowed.`,
    expired: `The ${p} sign-in took too long. Try again.`,
    invalid_token: `${p} didn't confirm your identity. Try again.`,
    provider_error: `${p} isn't responding properly right now. Try again in a moment.`,
    email_unverified: `Your ${p} account has no verified email address. Verify it with ${p}, then try again.`,
    email_not_allowed: `The email address on your ${p} account can't be used here.`,
    verify_first: `An account with this email already exists, but its email isn't verified. Sign in with your password and verify it in Settings, or use Reset to set a new password. Then ${p} will work.`,
    link_from_settings: `This account already exists. Sign in with your usual method, then connect ${p} in Settings.`,
    already_linked: `That ${p} account is already connected to a different CareerAtlas account.`,
    provider_in_use: `A different ${p} account is already connected. Disconnect it first.`,
    inactive: "This account is deactivated. Contact the administrator.",
    session_ended: `Your session ended before ${p} was connected. Sign in and try again.`,
    rate_limited: "Too many attempts. Wait a few minutes, then try again.",
    not_configured: `${p} sign-in is not set up on this server yet.`,
  }[reason] || `${p} sign-in didn't work. Try again, or use your email.`;
}

// On a live site an unconfigured provider is hidden; in development its button explains itself
function socialProviders() {
  const h = API_STATE.health || {};
  const on = h.socialLogin || {};
  return Object.keys(SOCIAL).filter(p => on[p] || h.environment !== "production");
}

function socialErrorHtml() {
  return UI.socialError ? `<div class="notice" style="margin-bottom:12px">${icon("circle-alert")}<span>${esc(UI.socialError)}</span></div>` : "";
}

function socialSection() {
  const list = socialProviders();
  if (!list.length) return "";
  return `<div class="or-divider"><span>OR</span></div>
    <div class="social-auth">
      <div id="socialError" role="alert">${socialErrorHtml()}</div>
      ${list.map(p => `<button type="button" class="btn ghost social-btn" data-social="${p}" onclick="socialStart('${p}')">${SOCIAL[p].logo}<span>Continue with ${SOCIAL[p].label}</span></button>`).join("")}
    </div>`;
}

function setSocialError(msg) {
  UI.socialError = msg || "";
  const box = $("#socialError");
  if (box) { box.innerHTML = socialErrorHtml(); refreshIcons(); }
}

function setSocialBusy(provider) {
  UI.socialBusy = provider || "";
  $$("[data-social]").forEach(b => {
    const mine = b.dataset.social === provider;
    b.disabled = !!provider;
    b.setAttribute("aria-busy", String(mine));
    const label = b.querySelector("span");
    if (label && !b.dataset.label) b.dataset.label = label.textContent;
    if (label) label.textContent = mine ? `Connecting to ${SOCIAL[provider].label}…` : b.dataset.label;
  });
}

async function socialStart(provider, link = false) {
  if (UI.socialBusy) return; // one attempt at a time
  setSocialError("");
  setSocialBusy(provider);
  try {
    const role = UI.authMode === "register" ? ($("#au_role")?.value || "candidate") : "candidate";
    const res = await apiFetch(`/api/auth/oauth/${provider}/${link ? "link" : "start"}`, { method: "POST", json: link ? {} : { role } });
    const url = new URL(res.authorizationUrl);
    if (url.protocol !== "https:" || url.hostname !== SOCIAL[provider].authHost) throw new Error("Unexpected sign-in address.");
    window.location.assign(url.href); // stays busy until the page is left
  } catch (e) {
    setSocialBusy("");
    setSocialError(e.status ? e.message : `Could not start ${SOCIAL[provider].label} sign-in. Check your connection and try again.`);
  }
}
// Back button from the provider can restore this page from memory with the buttons still busy
window.addEventListener("pageshow", e => { if (e.persisted) setSocialBusy(""); });

// ?oauth=... is set by the server's callback redirect; read it once and clean the address bar
function takeOAuthReturn() {
  const q = new URLSearchParams(location.search);
  const kind = q.get("oauth");
  if (!kind) return null;
  history.replaceState(null, "", location.pathname + location.hash);
  return { kind, provider: q.get("provider") || "", reason: q.get("reason") || "" };
}

// Collect the session prepared by the callback (one-time HttpOnly cookie -> normal token)
async function finishSocialSignIn(ret) {
  if (!ret || ret.kind !== "ok") return ret;
  try {
    const auth = await apiFetch("/api/auth/oauth/exchange", { method: "POST" });
    setToken(auth.access_token);
    S.chat = [];
    return ret;
  } catch (e) {
    return { kind: "error", provider: ret.provider, reason: e.status === 429 ? "rate_limited" : "expired" };
  }
}

function showSocialResult(ret) {
  if (!ret) return;
  const label = (SOCIAL[ret.provider] || { label: "Account" }).label;
  if (ret.kind === "ok" && S.user) {
    go(homeRouteFor(S.role));
    toast(`Welcome, ${S.user.name}`, "success");
  } else if (ret.kind === "linked") {
    go("settings");
    toast(`${label} is now connected`);
  } else {
    UI.socialError = socialErrorText(ret.provider, ret.reason);
    if (S.user) go("settings");
    else openAuthModal("login");
  }
}

function openAuthModal(mode = "login") {
  if (UI.authMode !== mode && !UI.socialBusy) UI.socialError = "";
  UI.authMode = mode;
  const isReg = mode === "register";
  const isForgot = mode === "forgot";
  openModal(`
    <div class="row" style="justify-content:space-between;margin-bottom:22px">
      <span class="brand"><span class="brand-mark">${icon("compass")}</span><span>CareerAtlas</span></span>
      <button class="btn ghost sm icon-only" onclick="closeModal()" aria-label="Close dialog">${icon("x")}</button>
    </div>
    <div class="tabs auth-tabs" role="tablist" aria-label="Account options">
      <button role="tab" aria-selected="${mode === "login"}" class="${mode === "login" ? "on" : ""}" onclick="openAuthModal('login')">Sign in</button>
      <button role="tab" aria-selected="${isReg}" class="${isReg ? "on" : ""}" onclick="openAuthModal('register')">Create account</button>
      <button role="tab" aria-selected="${isForgot}" class="${isForgot ? "on" : ""}" onclick="openAuthModal('forgot')">Reset</button>
    </div>
    ${isForgot ? `
      <h2>Reset your password</h2>
      <p class="small muted" style="margin-top:0">Request a verification code for your registered email, then choose a new password.</p>
      <div class="field"><label for="fp_email">Registered email</label><input id="fp_email" type="email" autocomplete="email" value="${esc(UI.resetEmail)}" placeholder="name@company.com"></div>
      <button class="btn ghost" style="width:100%;margin-bottom:14px" onclick="requestResetCode()">${icon("mail")} Request verification code</button>
      ${UI.resetCodeHint ? `<div class="notice info" style="margin-bottom:14px">${icon("info")}<span>Development mode — verification code: <b>${esc(UI.resetCodeHint)}</b></span></div>` : ""}
      <div class="field"><label for="fp_code">Verification code</label><input id="fp_code" inputmode="numeric" autocomplete="one-time-code" placeholder="6-digit code"></div>
      <div class="field"><label for="fp_newpass">New password</label><input id="fp_newpass" type="password" autocomplete="new-password" placeholder="Minimum 8 characters"></div>
      <button class="btn" style="width:100%" onclick="submitResetPassword()">Update password</button>
    ` : `
      <h2>${isReg ? "Build your <em class='accent-word'>career</em> profile" : "Welcome <em class='accent-word'>back</em>"}</h2>
      <p class="small muted" style="margin-top:0;margin-bottom:20px">${isReg ? "Choose your role to unlock tailored matching, eligibility and screening tools." : "Sign in to your saved resume, matches and applications."}</p>
      ${isReg ? `<div class="field"><label for="au_name">Full name</label><input id="au_name" autocomplete="name" placeholder="e.g. Priya Sharma"></div>` : ""}
      <div class="field"><label for="au_email">Email</label><input id="au_email" type="email" autocomplete="email" placeholder="you@example.com"></div>
      <div class="field"><label for="au_pass">Password</label><input id="au_pass" type="password" autocomplete="${isReg ? "new-password" : "current-password"}" placeholder="Minimum 8 characters" onkeydown="if(event.key==='Enter')submitAuth()"></div>
      ${isReg ? `
        <div class="field"><label for="au_role">I am a</label>
          <select id="au_role">
            <option value="candidate">Candidate — job matching, skill gaps & roadmap</option>
            ${recruiterSignupEnabled() ? `<option value="recruiter">Recruiter — job postings & candidate ranking</option>` : ""}
          </select>
        </div>` : ""}
      <button class="btn lg" style="width:100%;margin-top:4px" onclick="submitAuth()">${isReg ? "Create account" : "Sign in"} ${icon("arrow-right", "icon-arrow")}</button>
      ${!isReg ? `<div style="margin-top:10px;text-align:right"><button class="btn text sm" onclick="openAuthModal('forgot')">Forgot password?</button></div>` : ""}
      ${socialSection()}
      ${demoEnabled() ? `<div style="border-top:1px solid var(--line);margin-top:20px;padding-top:18px">
        <div class="eyebrow-text" style="margin-bottom:10px">Or explore a demo workspace</div>
        <div class="row" style="gap:8px">
          <button class="btn soft sm" style="flex:1" onclick="demoLogin('candidate')">Candidate</button>
          <button class="btn soft sm" style="flex:1" onclick="demoLogin('recruiter')">Recruiter</button>
          <button class="btn soft sm" style="flex:1" onclick="demoLogin('admin')">Admin</button>
        </div>
        <p class="tiny muted" style="margin:10px 0 0">Demo workspaces are shared sample accounts — don't store personal data in them.</p>
      </div>` : ""}
    `}
  `, false, isForgot ? "Reset password" : isReg ? "Create account" : "Sign in");
  if (UI.socialBusy) setSocialBusy(UI.socialBusy);
}

async function startSession(auth) {
  forgetUserData();
  setToken(auth.access_token);
  S.user = auth.user;
  S.role = auth.user.role;
  await syncAuthenticatedUser();
}

async function submitAuth() {
  const email = ($("#au_email")?.value || "").trim();
  const password = $("#au_pass")?.value || "";
  if (!email || !password) return toast("Please enter both email and password.");
  try {
    let auth;
    if (UI.authMode === "register") {
      const name = ($("#au_name")?.value || "").trim();
      const role = $("#au_role")?.value || "candidate";
      if (!name) return toast("Please enter your full name.");
      auth = await apiFetch("/api/auth/register", { method: "POST", json: { name, email, password, role } });
    } else {
      auth = await apiFetch("/api/auth/login", { method: "POST", json: { email, password } });
    }
    await startSession(auth);
    closeModal();
    toast(`Welcome, ${auth.user.name}`, "success");
    go(homeRouteFor(S.role));
    render();
  } catch (e) {
    toast(e.message || "Authentication failed.", "error");
  }
}

// Demo workspaces exist only when the server enables them (never in production)
function demoEnabled() { return !(API_STATE.health && API_STATE.health.demoLogin === false); }
function apiDocsEnabled() { return !!(API_STATE.health && API_STATE.health.apiDocs); }
function recruiterSignupEnabled() { return !(API_STATE.health && API_STATE.health.recruiterSignup === false); }

async function demoLogin(role, targetRoute) {
  if (!demoEnabled()) {
    openAuthModal("register");
    toast("Create a free account to continue");
    return;
  }
  try {
    const auth = await apiFetch("/api/auth/demo-login", { method: "POST", json: { role } });
    await startSession(auth);
    closeModal();
    toast(`Signed into the ${cap(role)} demo workspace`);
    if (targetRoute === "recruiter") targetRoute = "recruiter/" + UI.recTab;
    if (targetRoute === "admin") targetRoute = "admin/" + UI.adminTab;
    go(targetRoute || homeRouteFor(role));
    render();
  } catch (e) {
    toast(e.status ? (e.message || "Could not switch workspace.") : "Server unreachable — start the backend to use demo workspaces.");
  }
}

async function requestResetCode() {
  const email = ($("#fp_email")?.value || "").trim();
  if (!email) return toast("Please enter your email first.");
  UI.resetEmail = email;
  try {
    const res = await apiFetch("/api/auth/forgot-password", { method: "POST", json: { email } });
    UI.resetCodeHint = res.verificationCode || "";
    toast(res.message || "Verification code sent.", "success");
    openAuthModal("forgot");
  } catch (e) {
    toast(e.message || "Request failed.", "error");
  }
}

async function submitResetPassword() {
  const email = ($("#fp_email")?.value || "").trim();
  const reset_code = ($("#fp_code")?.value || "").trim();
  const new_password = $("#fp_newpass")?.value || "";
  if (!email || !reset_code || new_password.length < 8) {
    return toast("Please enter email, verification code and an 8+ character password.");
  }
  try {
    await apiFetch("/api/auth/reset-password", { method: "POST", json: { email, reset_code, new_password } });
    UI.resetCodeHint = "";
    toast("Password updated. Please sign in.", "success");
    openAuthModal("login");
  } catch (e) {
    toast(e.message || "Password reset failed.", "error");
  }
}

// Forget everything about the signed-in user in this browser
function clearSession(message) {
  setToken("");
  forgetUserData();
  saveState();
  if (message) toast(message);
  go("home");
  render();
}

function logoutUser() {
  // revoke the token server-side (apiFetch reads the token before its first await)
  if (getToken()) apiFetch("/api/auth/logout", { method: "POST" }).catch(() => {});
  clearSession("Signed out");
}

// ------------------------------------------------------------- TOPBAR --------
function toggleAccountMenu(force) {
  const pop = $("#accountMenu");
  const btn = $("#accountBtn");
  if (!pop || !btn) return;
  const open = typeof force === "boolean" ? force : pop.hidden;
  pop.hidden = !open;
  btn.setAttribute("aria-expanded", String(open));
  if (open) {
    const first = pop.querySelector(".menu-item");
    if (first) first.focus();
  }
}
document.addEventListener("click", e => {
  const pop = $("#accountMenu");
  if (pop && !pop.hidden && !e.target.closest(".menu-wrap")) toggleAccountMenu(false);
});

function renderTopbar() {
  const roleLabel = { candidate: "Candidate workspace", recruiter: "Recruiter workspace", admin: "Admin console" }[S.role] || "Workspace";
  const themeBtn = `<button class="btn ghost icon-only" onclick="toggleThemeQuick()" aria-label="Switch to ${S.settings.theme === "dark" ? "light" : "dark"} theme" title="Switch to ${S.settings.theme === "dark" ? "light" : "dark"} theme">${icon(S.settings.theme === "dark" ? "sun" : "moon")}</button>`;

  const right = S.user
    ? `
      <span class="context-label">${esc(roleLabel)}</span>
      ${themeBtn}
      <a class="btn ghost icon-only bell-btn ${currentRoute() === "notifications" ? "on" : ""}" id="bellBtn" href="#/notifications" aria-label="${esc(bellLabel())}" title="${esc(bellLabel())}" ${currentRoute() === "notifications" ? 'aria-current="page"' : ""}>
        ${icon("bell")}${API_STATE.notifUnread ? `<span class="bell-badge" aria-hidden="true">${API_STATE.notifUnread > 99 ? "99+" : API_STATE.notifUnread}</span>` : ""}
      </a>
      <div class="menu-wrap">
        <button class="menu-btn" id="accountBtn" aria-haspopup="menu" aria-expanded="false" aria-controls="accountMenu" onclick="toggleAccountMenu()">
          <span class="avatar">${esc(initials(S.user.name))}</span>
          <span class="small hide-sm" style="font-weight:550">${esc(S.user.name.split(" ")[0])}</span>
          ${icon("chevron-down")}
        </button>
        <div class="menu-pop" id="accountMenu" role="menu" hidden>
          <div class="menu-head">
            <div style="font-weight:650">${esc(S.user.name)}</div>
            <div class="tiny muted">${esc(S.user.email)} · ${esc(cap(S.role))}</div>
          </div>
          <button class="menu-item" role="menuitem" onclick="toggleAccountMenu(false);go('${homeRouteFor(S.role)}')">${icon("layout-dashboard")} Dashboard</button>
          <button class="menu-item" role="menuitem" onclick="toggleAccountMenu(false);go('settings')">${icon("settings")} Account settings</button>
          ${apiDocsEnabled() ? `<a class="menu-item" role="menuitem" href="/docs" target="_blank" rel="noopener">${icon("book-open")} API documentation</a>` : ""}
          ${demoEnabled() ? `<div class="menu-sep"></div>
          <div class="eyebrow-text" style="padding:4px 10px 6px">Switch demo workspace</div>
          <button class="menu-item" role="menuitem" onclick="toggleAccountMenu(false);demoLogin('candidate')">${icon("user-round")} Candidate</button>
          <button class="menu-item" role="menuitem" onclick="toggleAccountMenu(false);demoLogin('recruiter')">${icon("briefcase")} Recruiter</button>
          <button class="menu-item" role="menuitem" onclick="toggleAccountMenu(false);demoLogin('admin')">${icon("shield")} Admin</button>` : ""}
          <div class="menu-sep"></div>
          <button class="menu-item" role="menuitem" onclick="toggleAccountMenu(false);logoutUser()">${icon("log-out")} Sign out</button>
        </div>
      </div>`
    : `
      ${themeBtn}
      <button class="btn ghost sm" onclick="openAuthModal('login')">Sign in</button>
      <button class="btn sm hide-sm" onclick="openAuthModal('register')">Get started</button>`;

  $("#topbar").innerHTML = `
    <div class="topbar-inner">
      <a class="brand" href="#/home" aria-label="CareerAtlas home">
        <span class="brand-mark">${icon("compass")}</span>
        <span>CareerAtlas</span>
      </a>
      <div class="topbar-actions">${right}</div>
    </div>
  `;
}

async function toggleThemeQuick() {
  const next = S.settings.theme === "dark" ? "light" : "dark";
  applyTheme(next);
  if (API_STATE.online && getToken()) {
    try { await apiFetch("/api/settings", { method: "PUT", json: { theme: next } }); } catch {}
  }
  render();
}

// ------------------------------------------------------------- LANDING PAGE --
const QUAL_TIERS = [
  { id: "sslc", name: "SSLC", sub: "Class 10", desc: "Defence, railway, postal and clerical entry routes", icon: "book-open" },
  { id: "plus2", name: "Plus Two", sub: "Science · Commerce · Humanities", desc: "NDA, nursing, banking support and administrative tracks", icon: "atom" },
  { id: "iti", name: "ITI", sub: "Technical trades", desc: "PSU technicians, railway ALP and skilled trades", icon: "wrench" },
  { id: "diploma", name: "Diploma", sub: "Engineering · Pharmacy · Teaching", desc: "Junior engineer, pharmacist and teaching roles", icon: "award" },
  { id: "ug", name: "Undergraduate", sub: "Bachelor's degrees", desc: "Engineering, IT, finance, UPSC, SSC and IBPS", icon: "graduation-cap" },
  { id: "pg", name: "Postgraduate", sub: "Master's degrees", desc: "Specialist roles, RBI/SEBI Grade A and leadership", icon: "briefcase" },
  { id: "phd", name: "PhD", sub: "Doctoral research", desc: "DRDO, CSIR, academic and R&D pathways", icon: "microscope" },
];

function openTier(id) {
  UI.dir.category = id === "plus2" ? "plus2_sci" : id;
  UI.dir.degreeId = "";
  UI.dir.limit = 30;
  go("directory");
}

function heroComposition() {
  const p = S.user && S.role === "candidate" ? S.profile : null;
  const R = p ? API_STATE.matches : null;
  const real = !!p;
  const tag = real ? `<span class="live-tag">Your data</span>` : `<span class="example-tag">Example</span>`;

  const name = real ? (p.name || "Your profile") : "Example candidate";
  const sub = real
    ? `${esc(LEVELS[candLevel(p)] || "")} · ${fmtNum(p.years)} yrs experience`
    : "Mid-level · 4 yrs experience";
  const degree = real
    ? esc((p.degrees || []).map(d => (DEG[d] || { name: d }).name).slice(0, 1).join("") || "Qualification not detected")
    : "B.Tech Computer Science";
  const skills = real ? (p.skills || []).slice(0, 6) : ["python", "sql", "fastapi", "react", "data analysis"];

  let matchTitle = "Backend Developer", matchOrg = "Illustrative role", matchScore = 82, matchDetail = ["have:python", "have:sql", "partial:docker", "miss:kubernetes"];
  if (real && R && R.fit && R.fit[0]) {
    const top = R.fit[0];
    matchTitle = top.job.title;
    matchOrg = companyInfo(top.job).name + " · sample record";
    matchScore = top.score;
    matchDetail = top.sm.detail.slice(0, 4).map(d => d.st + ":" + d.s);
  }
  const showMatchReal = real && R && R.fit && R.fit[0];

  const recRows = real && R
    ? [["Private roles that fit", shownMatches(R.fit).length], ["Next-level roles", shownMatches(R.stretch).length], ["Eligible govt pathways", R.govOk.length]]
    : [["Private roles that fit", 12], ["Next-level roles", 4], ["Eligible govt pathways", 7]];

  return `
    <div class="hero-stage stage-in ${real ? "is-real" : ""}" id="heroStage" aria-label="${real ? "Your CareerAtlas profile summary" : "Illustrative example of CareerAtlas results — not a real candidate"}">
      <div class="stage-core" data-depth="0.25">
        <div class="stage-caption">
          <span>${real ? "Generated from your uploaded resume" : "Illustrative example — not a real candidate or live vacancy"}</span>
          <span>${icon("sparkles")}</span>
        </div>
      </div>

      <div class="parallax-layer" data-depth="0.9" style="position:absolute;inset:0;pointer-events:none">
        <div class="float-card fc-profile" style="pointer-events:auto">
          <div class="fc-head"><span class="fc-title">${icon("file-user")} Resume profile</span>${tag}</div>
          <div class="person">
            <span class="avatar">${esc(initials(name))}</span>
            <div style="min-width:0">
              <div style="font-weight:650;font-size:14.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(name)}</div>
              <div class="tiny muted">${sub}</div>
            </div>
          </div>
          <div class="tiny muted" style="margin-top:12px;display:flex;gap:6px;align-items:center">${icon("graduation-cap")} ${degree}</div>
        </div>
      </div>

      <div class="parallax-layer" data-depth="0.5" style="position:absolute;inset:0;pointer-events:none">
        <div class="float-card fc-skills" style="pointer-events:auto">
          <div class="fc-head"><span class="fc-title">${icon("scan-text")} Extracted skills</span>${tag}</div>
          <div class="chips">${skills.length ? skills.map(s => `<span class="chip have">✓ ${esc(s)}</span>`).join("") : `<span class="tiny muted">No skills detected yet</span>`}</div>
        </div>
      </div>

      <div class="parallax-layer" data-depth="1.2" style="position:absolute;inset:0;pointer-events:none">
        <div class="float-card fc-match" style="pointer-events:auto">
          <div class="fc-head"><span class="fc-title">${icon("gauge")} Job compatibility</span>${showMatchReal ? tag : `<span class="example-tag">Example</span>`}</div>
          <div class="row" style="flex-wrap:nowrap;gap:14px">
            ${scoreRing(matchScore, 58)}
            <div style="min-width:0">
              <div style="font-weight:650;font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(matchTitle)}</div>
              <div class="tiny muted">${esc(matchOrg)}</div>
            </div>
          </div>
          <div class="chips" style="margin-top:12px">${matchDetail.map(x => { const [st, s] = x.split(":"); return `<span class="chip ${st}">${st === "have" ? "✓" : st === "partial" ? "≈" : "✕"} ${esc(s)}</span>`; }).join("")}</div>
        </div>
      </div>

      <div class="parallax-layer" data-depth="0.7" style="position:absolute;inset:0;pointer-events:none">
        <div class="float-card fc-recs" style="pointer-events:auto">
          <div class="fc-head"><span class="fc-title">${icon("route")} Recommendations</span>${real && R ? `<span class="live-tag" style="background:#19382B;color:#D5F36B">Your data</span>` : `<span class="example-tag" style="background:rgba(25,56,43,.08);border-color:rgba(25,56,43,.3);color:#19382B">Example</span>`}</div>
          ${recRows.map(([l, n]) => `<div class="fc-rec-row"><span>${l}</span><b class="mono-num">${fmtNum(n)}</b></div>`).join("")}
        </div>
      </div>

      <div class="parallax-layer" data-depth="1.6" style="position:absolute;inset:0;pointer-events:none" aria-hidden="true">
        <span class="skill-orb so-1">${icon("graduation-cap")}</span>
        <span class="skill-orb lime so-2">${icon("code-2")}</span>
        <span class="skill-orb so-3">${icon("landmark")}</span>
        <span class="skill-orb so-4">${icon("wrench")}</span>
        <span class="skill-orb lime so-5">${icon("stethoscope")}</span>
      </div>
    </div>`;
}

function pHome() {
  const privCount = allPrivate().length;
  const govCount = S.govt.length;
  const degCount = allDegrees().length;
  const skillCount = Object.keys(SKILLS).length;
  const samplePriv = allPrivate().slice(0, 4);
  const sampleGov = S.govt.slice(0, 4);
  const signedCandidate = S.user && S.role === "candidate";
  if (signedCandidate && S.profile && typeof ensureMatches === "function") ensureMatches();

  return `
    <section class="hero">
      <div class="hero-bg" aria-hidden="true"></div>
      <div class="hero-glow" aria-hidden="true"></div>
      <div class="container hero-grid">
        <div class="hero-in">
          <div class="brand-label"><span class="pip">${icon("sparkle")}</span>Career intelligence</div>
          <h1 class="hero-title">Find work that <em>fits</em> your <em class="lime-mark">future.</em></h1>
          <p class="hero-lead">CareerAtlas reads your resume, maps your qualifications and skills to private-sector roles and government pathways, and shows exactly what you'd need to reach the next step.</p>
          <div class="hero-cta">
            <button class="btn lg" onclick="buildMyProfile()">Build my profile ${icon("arrow-right", "icon-arrow")}</button>
            <button class="btn ghost lg" onclick="go('directory')">${icon("compass")} Explore careers</button>
          </div>
          <div class="trust-line">${icon("shield-check")}<span>Passwords are hashed and sessions use signed tokens. Your resume stays in your account, and you can replace it any time.</span></div>
        </div>
        ${heroComposition()}
      </div>
    </section>

    <section class="section" style="padding-top:24px">
      <div class="container">
        <div class="metric-strip reveal">
          <div class="metric"><div class="n" data-count="${privCount}">${fmtNum(privCount)}</div><div class="l">Private-sector role records, entry level to C-suite</div></div>
          <div class="metric"><div class="n" data-count="${govCount}">${fmtNum(govCount)}</div><div class="l">Government recruitment pathways with eligibility rules</div></div>
          <div class="metric"><div class="n" data-count="${degCount}">${fmtNum(degCount)}</div><div class="l">Qualifications mapped, from SSLC to PhD</div></div>
          <div class="metric"><div class="n" data-count="${skillCount}">${fmtNum(skillCount)}</div><div class="l">Skills in the extraction taxonomy</div></div>
        </div>
        <div class="metric-note">${icon("info")} Counts reflect records loaded in this CareerAtlas instance${API_STATE.online ? "" : " (offline catalogue)"}. Job records are sample data for demonstration — always confirm vacancies with the employer or official notification.</div>
      </div>
    </section>

    <section class="section alt">
      <div class="container">
        <div class="section-head reveal">
          <span class="eyebrow-text">Qualification explorer</span>
          <h2 style="margin-top:12px">Start from what you've <em class="accent-word">studied.</em></h2>
          <p>Every qualification level opens a map of eligible job categories, designations, required exams and official recruitment sources.</p>
        </div>
        <div class="tier-showcase">
          ${QUAL_TIERS.map((t, i) => `
            <button class="tier-card fx-tilt reveal reveal-d${i % 4}" onclick="openTier('${t.id}')" aria-label="Explore careers for ${esc(t.name)}">
              <div class="row" style="justify-content:space-between;flex-wrap:nowrap"><span class="t-num">0${i + 1}</span><span class="t-arrow">${icon("arrow-up-right")}</span></div>
              <div><h3>${esc(t.name)}</h3><p>${esc(t.desc)}</p></div>
            </button>`).join("")}
          <button class="tier-card feature fx-tilt reveal reveal-d3" onclick="openTier('all')" aria-label="Explore all qualifications">
            <div class="row" style="justify-content:space-between;flex-wrap:nowrap"><span class="t-num">All</span><span class="t-arrow">${icon("arrow-up-right")}</span></div>
            <div><h3>Full career directory</h3><p>Browse every pathway across private and government sectors.</p></div>
          </button>
        </div>
      </div>
    </section>

    ${typeof landingAtlas === "function" ? landingAtlas() : ""}

    <section class="section">
      <div class="container">
        <div class="section-head center reveal">
          <span class="eyebrow-text">How it works</span>
          <h2 style="margin-top:12px">From resume to <em class="accent-word">direction</em> in four steps.</h2>
        </div>
        <div class="steps">
          ${[
            ["upload", "Upload your resume", "PDF, DOCX or plain text. Skills, education, experience, age and category are extracted automatically."],
            ["cpu", "Semantic matching", "Cosine similarity plus deterministic seniority and qualification rules score every role transparently."],
            ["scan-search", "See gaps & ATS issues", "Matched, related and missing skills, with formatting checks and one-click rewrite fixes."],
            ["route", "Follow your roadmap", "Role-specific learning phases, exam preparation and an application tracker end to end."],
          ].map(([ic, t, d], i) => `
            <div class="step fx-spot reveal reveal-d${i}">
              <div class="s-ico">${icon(ic)}</div>
              <span class="s-num">Step ${i + 1}</span>
              <h3>${t}</h3>
              <p>${d}</p>
            </div>`).join("")}
        </div>
      </div>
    </section>

    <section class="section alt">
      <div class="container grid g2" style="gap:22px">
        <div class="card reveal" style="padding:28px">
          <div class="card-header">
            <div><span class="eyebrow-text">Private sector</span><h3 style="font-size:22px;margin-top:6px">Role records by seniority</h3></div>
            <button class="btn ghost sm" onclick="go('private')">View all ${icon("arrow-right", "icon-arrow")}</button>
          </div>
          <div class="preview-list">
            ${samplePriv.map(j => `
              <div class="preview-row">
                <div style="min-width:0"><div class="pr-title">${esc(j.title)}</div><div class="tiny muted">${esc(companyInfo(j).name)} · ${esc(j.location)} · ${esc(LEVELS[j.level])}</div></div>
                ${recordTag("private", j)}
              </div>`).join("")}
          </div>
        </div>
        <div class="card reveal reveal-d1" style="padding:28px">
          <div class="card-header">
            <div><span class="eyebrow-text">Government</span><h3 style="font-size:22px;margin-top:6px">Recruitment pathways</h3></div>
            <button class="btn ghost sm" onclick="go('government')">View all ${icon("arrow-right", "icon-arrow")}</button>
          </div>
          <div class="preview-list">
            ${sampleGov.map(g => `
              <div class="preview-row">
                <div style="min-width:0"><div class="pr-title">${esc(g.name)}</div><div class="tiny muted">${esc(g.org)} · Age ${g.age[0]}–${g.age[1]} · ${esc(g.qual.text)}</div></div>
                ${recordTag("govt", g)}
              </div>`).join("")}
          </div>
        </div>
      </div>
    </section>

    <section class="section">
      <div class="container audience">
        <div class="audience-card light fx-spot reveal">
          <span class="eyebrow-text">For candidates</span>
          <h3>Clarity across private and public careers.</h3>
          <ul>
            <li>${icon("check")} Seniority-aware matching — no intern roles for executives, no CEO roles for freshers</li>
            <li>${icon("check")} Eligible, conditional, verify and not-eligible checks for every government post</li>
            <li>${icon("check")} ATS scoring, automated phrasing fixes and personalised skill roadmaps</li>
          </ul>
          <button class="btn" onclick="buildMyProfile()">Build my profile ${icon("arrow-right", "icon-arrow")}</button>
        </div>
        <div class="audience-card dark fx-spot reveal reveal-d1">
          <span class="eyebrow-text">For recruiters</span>
          <h3>Consistent, evidence-based screening.</h3>
          <ul>
            <li>${icon("check")} Candidates ranked automatically by skill-family and semantic match</li>
            <li>${icon("check")} One-click shortlisting and side-by-side resume comparison</li>
            <li>${icon("check")} Status changes sync straight to each candidate's tracker</li>
          </ul>
          <button class="btn lime" onclick="${demoEnabled() ? "demoLogin('recruiter','recruiter')" : "openAuthModal('register')"}">${demoEnabled() ? "Open recruiter workspace" : "Create a recruiter account"} ${icon("arrow-right", "icon-arrow")}</button>
        </div>
      </div>
    </section>

    <section class="section" style="padding-top:0">
      <div class="container">
        <div class="cta-band reveal">
          <div style="position:relative;z-index:1">
            <h2>Your next role is already <em class="accent-word" style="color:var(--lime)">on the map.</em></h2>
            <p>Upload a resume and see your private and government matches in under a minute.</p>
          </div>
          <div class="row" style="position:relative;z-index:1">
            <button class="btn lime lg" onclick="buildMyProfile()">Build my profile ${icon("arrow-right", "icon-arrow")}</button>
          </div>
        </div>
      </div>
    </section>

    <footer class="site-footer">
      <div class="container">
        <div class="footer-grid">
          <div>
            <span class="brand" style="margin-bottom:14px"><span class="brand-mark">${icon("compass")}</span><span>CareerAtlas</span></span>
            <p class="small muted" style="max-width:300px;margin-top:14px">Every qualification. Every opportunity. One career direction.</p>
          </div>
          <div>
            <h4>Explore</h4>
            <a href="#/directory">Career directory</a>
            <a href="#/degrees">Degrees to jobs</a>
            <a href="#/private">Private-sector jobs</a>
            <a href="#/government">Government jobs</a>
          </div>
          <div>
            <h4>Workspaces</h4>
            ${demoEnabled() ? `<a href="javascript:void(0)" onclick="demoLogin('candidate','overview')">Candidate demo</a>
            <a href="javascript:void(0)" onclick="demoLogin('recruiter','recruiter')">Recruiter demo</a>
            <a href="javascript:void(0)" onclick="demoLogin('admin','admin')">Admin demo</a>` : `<a href="javascript:void(0)" onclick="openAuthModal('register')">Create an account</a>
            <a href="javascript:void(0)" onclick="openAuthModal('login')">Sign in</a>`}
          </div>
          <div>
            <h4>Resources</h4>
            ${apiDocsEnabled() ? `<a href="/docs" target="_blank" rel="noopener">REST API documentation</a>` : ""}
            <a href="javascript:void(0)" onclick="openAuthModal('login')">Sign in</a>
            <p class="tiny muted" style="margin-top:10px">Verify government notifications on the official commission portals before applying.</p>
          </div>
        </div>
        <div class="footer-bottom">
          <span>© ${new Date().getFullYear()} CareerAtlas</span>
          <span>${API_STATE.health ? `Engine: ${esc(API_STATE.health.nlpEngine)} · ${esc(API_STATE.health.semanticEngine)}` : "Career intelligence platform"}</span>
        </div>
      </div>
    </footer>
  `;
}

function buildMyProfile() {
  if (S.user && S.role === "candidate") return go("analyze");
  openAuthModal("register");
}

async function startResumeAnalysis() {
  if (!S.user && API_STATE.online && !demoEnabled()) { openAuthModal("register"); return; }
  if (!S.user && API_STATE.online) {
    await demoLogin("candidate", "analyze");
    return;
  }
  if (S.role !== "candidate" && API_STATE.online) {
    await demoLogin("candidate", "analyze");
    return;
  }
  go("analyze");
}
