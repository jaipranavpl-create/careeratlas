// ============================================================================
// CareerAtlas — Enterprise Career Intelligence & Recruitment Platform
// Core runtime: State, Theme, FastAPI Client, Icons, Navigation, Landing, Auth
// ============================================================================

const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const cap = s => String(s || "").replace(/\b\w/g, c => c.toUpperCase());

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
      profile_visible: true,
      allow_recruiter_contact: true,
    },
  },
  JSON.parse(localStorage.getItem(STATE_KEY) || "null") || {}
);

function saveState() {
  localStorage.setItem(STATE_KEY, JSON.stringify(S));
}

const UI = {
  sidebarCollapsed: false,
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
};

const API_STATE = {
  online: false,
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
  loading: new Set(),
};

const DEG = Object.fromEntries(DEGREES.map(d => [d.id, d]));
DEG.eng_generic = { id: "eng_generic", name: "B.E./B.Tech (stream not detected)", level: 3 };
DEG["12th_any"] = { id: "12th_any", name: "12th pass", level: 2 };

const allPrivate = () => (API_STATE.privateJobs && API_STATE.privateJobs.length ? API_STATE.privateJobs : PRIVATE_JOBS);
const allDegrees = () => (API_STATE.degrees && API_STATE.degrees.length ? API_STATE.degrees : DEGREES);
const companyInfo = j => COMPANIES[j.company] || { name: j.companyName || "Employer", color: j.companyColor || "#172C49", hq: j.location, sector: j.dept };
const initials = n => (n || "CA").replace(/[^A-Za-z ]/g, "").split(" ").filter(Boolean).slice(0, 2).map(w => w[0]).join("").toUpperCase() || "CA";
const lpa = s => (!s || s.length < 2) ? "Competitive" : (s[1] >= 100 ? `₹${(s[0] / 100).toFixed(1)}–${(s[1] / 100).toFixed(1)} Cr` : `₹${s[0]}–${s[1]} LPA`);

// ------------------------------------------------------------- THEME & ICONS -
function applyTheme(theme) {
  const t = theme === "dark" ? "dark" : "light";
  document.documentElement.setAttribute("data-theme", t);
  localStorage.setItem(THEME_KEY, t);
  S.settings.theme = t;
  saveState();
}
applyTheme(S.settings.theme);

function icon(name, cls = "") {
  return `<i data-lucide="${name}" class="icon ${cls}" aria-hidden="true"></i>`;
}
function refreshIcons() {
  if (window.lucide && typeof window.lucide.createIcons === "function") {
    window.lucide.createIcons();
  }
}

function toast(msg) {
  const el = $("#toast");
  if (!el) return;
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(el._t);
  el._t = setTimeout(() => el.classList.remove("show"), 2800);
}

// ------------------------------------------------------------- API CLIENT ----
function getToken() { return localStorage.getItem(TOKEN_KEY) || ""; }
function setToken(t) { if (t) localStorage.setItem(TOKEN_KEY, t); else localStorage.removeItem(TOKEN_KEY); }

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
    try {
      const err = await resp.json();
      msg = err.detail || msg;
    } catch {}
    const err = new Error(msg);
    err.status = resp.status;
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
    saveState();
  } catch {}
}

async function syncAuthenticatedUser() {
  if (!API_STATE.online) return;
  if (getToken()) {
    try {
      const user = await apiFetch("/api/auth/me");
      S.user = user;
      S.role = user.role;
    } catch {
      setToken("");
      S.user = null;
    }
  }
  await refreshPublicCatalog();
  if (getToken() && S.user) {
    try {
      const [profRes, appRes, setRes] = await Promise.all([
        apiFetch("/api/profile").catch(() => ({ profile: null })),
        apiFetch("/api/applications").catch(() => ({ applications: [] })),
        apiFetch("/api/settings").catch(() => ({ settings: S.settings })),
      ]);
      S.profile = profRes.profile || null;
      if (S.profile && S.profile.resume_text) S.text = S.profile.resume_text;
      S.apps = appRes.applications || [];
      if (setRes.settings) {
        S.settings = Object.assign({}, S.settings, setRes.settings);
        applyTheme(S.settings.theme);
      }
      saveState();
    } catch {}
  }
}

async function initApp() {
  try {
    const health = await apiFetch("/api/health");
    API_STATE.online = true;
    API_STATE.health = health;
    await syncAuthenticatedUser();
    render();
  } catch {
    API_STATE.online = false;
    render();
  }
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
  return `<span class="badge ${cls}">${esc(s)}</span>`;
}

function scoreColor(s) {
  return s >= 75 ? "var(--success)" : s >= 50 ? "var(--teal)" : "var(--warning)";
}

function chipsFor(detail) {
  return `<div class="chips">${detail.map(d => `<span class="chip ${d.st}" title="${d.st === "partial" ? "Related: " + esc(d.via) : d.st === "have" ? "Matched" : "Missing"}">${d.st === "have" ? "✓" : d.st === "partial" ? "≈" : "✕"} ${esc(d.s)}</span>`).join("")}</div>`;
}

function go(route) {
  UI.mobileMenu = false;
  location.hash = "#/" + route;
}

function currentRoute() {
  return (location.hash.replace("#/", "") || "home").split("?")[0];
}

// ------------------------------------------------------------- MODALS / AUTH -
function openModal(html, wide = false) {
  const root = $("#modalRoot");
  if (!root) return;
  root.style.display = "grid";
  root.innerHTML = `<div class="modal-box ${wide ? "wide" : ""}">${html}</div>`;
  root.onclick = e => { if (e.target === root) closeModal(); };
  refreshIcons();
}

function closeModal() {
  const root = $("#modalRoot");
  if (!root) return;
  root.style.display = "none";
  root.innerHTML = "";
}

function openAuthModal(mode = "login") {
  UI.authMode = mode;
  const isReg = mode === "register";
  const isForgot = mode === "forgot";
  openModal(`
    <div class="row" style="justify-content:space-between;margin-bottom:14px">
      <div class="brand">${icon("compass", "brand-accent")} <span>Career<span class="brand-accent">Atlas</span></span></div>
      <button class="btn ghost icon-only" onclick="closeModal()" aria-label="Close modal">${icon("x")}</button>
    </div>
    <div class="tabs" style="width:100%;display:flex">
      <button style="flex:1;justify-content:center" class="${mode === "login" ? "on" : ""}" onclick="openAuthModal('login')">Sign In</button>
      <button style="flex:1;justify-content:center" class="${mode === "register" ? "on" : ""}" onclick="openAuthModal('register')">Register</button>
      <button style="flex:1;justify-content:center" class="${mode === "forgot" ? "on" : ""}" onclick="openAuthModal('forgot')">Reset</button>
    </div>
    ${isForgot ? `
      <h3 style="margin-bottom:6px">Reset your password</h3>
      <p class="small muted" style="margin-top:0">Enter your registered email to request a verification code and set a new password.</p>
      <div class="field"><label>Registered Email</label><input id="fp_email" type="email" value="${esc(UI.resetEmail)}" placeholder="name@company.com"></div>
      <button class="btn ghost" style="width:100%;margin-bottom:12px" onclick="requestResetCode()">${icon("mail")} Request Verification Code</button>
      ${UI.resetCodeHint ? `<div class="notice" style="margin-bottom:12px">Verification code issued: <b>${esc(UI.resetCodeHint)}</b></div>` : ""}
      <div class="field"><label>Verification Code</label><input id="fp_code" placeholder="6-digit code"></div>
      <div class="field"><label>New Password</label><input id="fp_newpass" type="password" placeholder="Minimum 6 characters"></div>
      <button class="btn" style="width:100%" onclick="submitResetPassword()">Update Password</button>
    ` : `
      <h3 style="margin-bottom:4px">${isReg ? "Create your CareerAtlas account" : "Sign in to CareerAtlas"}</h3>
      <p class="small muted" style="margin-top:0">${isReg ? "Select your role to access tailored intelligence tools." : "Access your saved resume, matches, and applications."}</p>
      ${isReg ? `<div class="field"><label>Full Name</label><input id="au_name" placeholder="e.g. Priya Sharma"></div>` : ""}
      <div class="field"><label>Work or Personal Email</label><input id="au_email" type="email" placeholder="you@example.com"></div>
      <div class="field"><label>Password</label><input id="au_pass" type="password" placeholder="Minimum 6 characters" onkeydown="if(event.key==='Enter')submitAuth()"></div>
      ${isReg ? `
        <div class="field"><label>Account Role</label>
          <select id="au_role">
            <option value="candidate">Candidate — Job matching, skill gaps & roadmap</option>
            <option value="recruiter">Recruiter — Job postings & candidate ranking</option>
          </select>
        </div>` : ""}
      <button class="btn" style="width:100%;margin-top:4px" onclick="submitAuth()">${isReg ? "Create Account" : "Sign In"}</button>
      ${!isReg ? `<div class="row" style="justify-content:space-between;margin-top:10px"><button class="btn ghost sm" onclick="openAuthModal('forgot')">Forgot password?</button></div>` : ""}
      <div style="border-top:1px solid var(--line);margin-top:16px;padding-top:14px">
        <div class="tiny muted" style="margin-bottom:8px;font-weight:600;text-transform:uppercase;letter-spacing:.04em">Instant Workspace Evaluation</div>
        <div class="row">
          <button class="btn soft sm" style="flex:1" onclick="demoLogin('candidate')">Candidate Demo</button>
          <button class="btn soft sm" style="flex:1" onclick="demoLogin('recruiter')">Recruiter Demo</button>
          <button class="btn soft sm" style="flex:1" onclick="demoLogin('admin')">Admin Demo</button>
        </div>
      </div>
    `}
  `);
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
    setToken(auth.access_token);
    S.user = auth.user;
    S.role = auth.user.role;
    S.chat = [];
    invalidateCaches();
    await syncAuthenticatedUser();
    closeModal();
    toast(`Welcome, ${auth.user.name}`);
    go(S.role === "candidate" ? "overview" : S.role === "recruiter" ? "recruiter" : "admin");
    render();
  } catch (e) {
    toast(e.message || "Authentication failed.");
  }
}

async function demoLogin(role, targetRoute) {
  try {
    const auth = await apiFetch("/api/auth/demo-login", { method: "POST", json: { role } });
    setToken(auth.access_token);
    S.user = auth.user;
    S.role = auth.user.role;
    S.chat = [];
    invalidateCaches();
    await syncAuthenticatedUser();
    closeModal();
    toast(`Signed into ${cap(role)} workspace`);
    go(targetRoute || (role === "candidate" ? "overview" : role === "recruiter" ? "recruiter" : "admin"));
    render();
  } catch (e) {
    toast(e.message || "Could not switch workspace.");
  }
}

async function requestResetCode() {
  const email = ($("#fp_email")?.value || "").trim();
  if (!email) return toast("Enter your email first.");
  UI.resetEmail = email;
  try {
    const res = await apiFetch("/api/auth/forgot-password", { method: "POST", json: { email } });
    UI.resetCodeHint = res.verificationCode || "";
    toast(res.message || "Verification code sent.");
    openAuthModal("forgot");
  } catch (e) {
    toast(e.message || "Request failed.");
  }
}

async function submitResetPassword() {
  const email = ($("#fp_email")?.value || "").trim();
  const reset_code = ($("#fp_code")?.value || "").trim();
  const new_password = $("#fp_newpass")?.value || "";
  if (!email || !reset_code || new_password.length < 6) {
    return toast("Enter email, verification code, and a 6+ character password.");
  }
  try {
    await apiFetch("/api/auth/reset-password", { method: "POST", json: { email, reset_code, new_password } });
    UI.resetCodeHint = "";
    toast("Password updated. Please sign in.");
    openAuthModal("login");
  } catch (e) {
    toast(e.message || "Password reset failed.");
  }
}

function logoutUser() {
  setToken("");
  S.user = null;
  S.profile = null;
  S.apps = [];
  S.chat = [];
  invalidateCaches();
  saveState();
  toast("Signed out");
  go("home");
  render();
}

// ------------------------------------------------------------- TOPBAR --------
function renderTopbar() {
  const r = currentRoute();
  const isWorkspace = r !== "home" && !!(S.user || ["overview","profile","analyze","matches","skills","roadmap","tracker","assistant","settings","recruiter","post","admin"].includes(r));
  const navItems = [
    ["home", "Home"],
    ["directory", "Explore Careers"],
    ["degrees", "Degrees to Jobs"],
    ["private", "Private Jobs"],
    ["government", "Government Jobs"],
  ];

  const userHtml = S.user
    ? `
      <button class="btn ghost sm" onclick="go('${S.role === "candidate" ? "overview" : S.role === "recruiter" ? "recruiter" : "admin"}')">
        ${icon("layout-dashboard")} <span>Dashboard</span>
      </button>
      <button class="btn ghost sm" onclick="go('settings')" title="Account & Settings">
        ${icon("user")} <span>${esc(S.user.name.split(" ")[0])} (${cap(S.role)})</span>
      </button>
    `
    : `
      <button class="btn ghost sm" onclick="demoLogin('recruiter','recruiter')">For Recruiters</button>
      <button class="btn ghost sm" onclick="openAuthModal('login')">Sign In</button>
      <button class="btn sm" onclick="openAuthModal('register')">Get Started</button>
    `;

  $("#topbar").innerHTML = `
    <div class="topbar-inner">
      <div class="row" style="gap:10px;flex-wrap:nowrap">
        ${isWorkspace ? `<button class="btn ghost icon-only mobile-toggle" onclick="UI.mobileMenu=!UI.mobileMenu;render()" aria-label="Toggle navigation">${icon("menu")}</button>` : ""}
        <a class="brand" href="#/home">
          <span class="brand-mark">${icon("compass")}</span>
          <span>Career<span class="brand-accent">Atlas</span></span>
        </a>
      </div>
      <nav class="nav-menu" aria-label="Primary navigation">
        ${navItems.map(([k, l]) => `<a href="#/${k}" class="${r === k ? "active" : ""}">${l}</a>`).join("")}
        ${!S.user ? `<a href="javascript:void(0)" onclick="demoLogin('recruiter','recruiter')">For Recruiters</a>` : ""}
      </nav>
      <div class="topbar-actions">
        <button class="btn ghost icon-only" onclick="toggleThemeQuick()" title="Toggle ${S.settings.theme === "dark" ? "light" : "dark"} theme" aria-label="Toggle theme">
          ${icon(S.settings.theme === "dark" ? "sun" : "moon")}
        </button>
        ${userHtml}
      </div>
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
function pHome() {
  const privCount = allPrivate().length;
  const govCount = S.govt.length;
  const degCount = allDegrees().length;
  const qualBuckets = [
    ["sslc", "SSLC (10th)", "Entry-level defence, railway, postal & clerical roles", "book-open"],
    ["plus2_sci", "Plus Two Science", "Technical defence, NDA, nursing & science tracks", "atom"],
    ["plus2_com", "Plus Two Commerce", "Banking support, accounting & clerical cadres", "calculator"],
    ["plus2_hum", "Plus Two Humanities", "Administrative, support & public services", "landmark"],
    ["iti", "ITI", "Technical trades, PSU technicians & railway ALP", "wrench"],
    ["diploma", "Diploma", "Junior engineer (SSC/RRB JE), pharmacy & teaching", "award"],
    ["ug", "Undergraduate Degrees", "Engineering, IT, finance, management, UPSC/SSC/IBPS", "graduation-cap"],
    ["pg", "Postgraduate Degrees", "Specialist roles, RBI/SEBI Grade A, UGC NET & leadership", "briefcase"],
    ["phd", "PhD & Research", "DRDO, CSIR, academic & R&D leadership pathways", "microscope"],
  ];

  const samplePriv = allPrivate().slice(0, 4);
  const sampleGov = S.govt.slice(0, 4);

  return `
    <section class="hero-section">
      <div class="container hero-grid">
        <div>
          <div class="eyebrow">${icon("shield-check")} Enterprise Career Intelligence Platform</div>
          <h1 class="hero-title">Find the Career You're Qualified For.</h1>
          <p class="hero-lead">Discover private-sector opportunities, government careers and the skills you need to reach your professional goals. Upload your resume and get intelligent career recommendations.</p>
          <div class="hero-cta">
            <button class="btn" onclick="startResumeAnalysis()">${icon("file-text")} Analyse My Resume</button>
            <button class="btn ghost" onclick="go('directory')">${icon("compass")} Explore Career Directory</button>
          </div>
          <div class="row small muted" style="gap:16px">
            <span>${icon("check-circle-2")} Every Qualification. Every Opportunity. One Career Direction.</span>
          </div>
        </div>
        <div class="preview-panel" aria-label="Career intelligence dashboard preview">
          <div class="preview-head">
            <span>${icon("bar-chart-3")} Qualification & Match Intelligence Preview</span>
            <span class="badge direct">Live API</span>
          </div>
          ${[
            ["Software Development Engineer", "Private Sector · Technology", "86% Match", "direct", "DIRECT"],
            ["IBPS Specialist Officer – IT", "Government · Public Sector Banking", "Eligible", "direct", "DIRECT"],
            ["UPSC Engineering Services (IES)", "Government · Engineering", "Age & Marks Check", "conditional", "CONDITIONAL"],
            ["Engineering Manager", "Private Sector · Leadership (10+ yrs)", "Experience Gap", "verify", "VERIFY"],
          ].map(([title, sub, metric, cls, lbl]) => `
            <div class="preview-row">
              <div>
                <div style="font-weight:600;font-size:13.5px">${title}</div>
                <div class="tiny muted">${sub}</div>
              </div>
              <div class="row" style="gap:8px;flex-wrap:nowrap">
                <span class="tiny muted mono-num">${metric}</span>
                <span class="badge ${cls}">${lbl}</span>
              </div>
            </div>
          `).join("")}
        </div>
      </div>
    </section>

    <section class="section-band">
      <div class="container">
        <div class="grid g4">
          <div class="stat-tile"><div class="stat-label">Private Sector Openings ${icon("building-2")}</div><div class="stat-val">${privCount}+</div><div class="stat-sub">Entry level to C-suite roles</div></div>
          <div class="stat-tile"><div class="stat-label">Government Recruitments ${icon("landmark")}</div><div class="stat-val">${govCount}</div><div class="stat-sub">UPSC, SSC, Banking, Railways & PSUs</div></div>
          <div class="stat-tile"><div class="stat-label">Mapped Qualifications ${icon("graduation-cap")}</div><div class="stat-val">${degCount}</div><div class="stat-sub">SSLC to PhD specialisations</div></div>
          <div class="stat-tile"><div class="stat-label">Tracked Skill Taxonomies ${icon("layers")}</div><div class="stat-val">${Object.keys(SKILLS).length}+</div><div class="stat-sub">NLP & semantic similarity</div></div>
        </div>
      </div>
    </section>

    <section class="section-band alt">
      <div class="container">
        <div class="section-head">
          <h2>Popular Qualification Categories</h2>
          <p>Explore verified private-sector roles and government recruitments mapped to your exact education level.</p>
        </div>
        <div class="grid g3">
          ${qualBuckets.map(([id, name, desc, ic]) => `
            <div class="qual-card" onclick="UI.dir.category='${id}';UI.dir.degreeId='';go('directory')">
              <div class="row" style="justify-content:space-between">
                <span class="badge teal">${icon(ic)}</span>
                <span class="tiny muted">${icon("arrow-right")}</span>
              </div>
              <h3>${name}</h3>
              <p class="small muted" style="margin:0">${desc}</p>
            </div>
          `).join("")}
        </div>
      </div>
    </section>

    <section class="section-band">
      <div class="container grid g2" style="gap:24px">
        <div class="card">
          <div class="card-header">
            <div><h3 style="margin:0">Private-Sector Opportunities</h3><span class="tiny muted">Matched by skills, degree & seniority</span></div>
            <button class="btn ghost sm" onclick="go('private')">View All</button>
          </div>
          ${samplePriv.map(j => `
            <div class="preview-row">
              <div><div style="font-weight:600;font-size:13.5px">${esc(j.title)}</div><div class="tiny muted">${esc(companyInfo(j).name)} · ${esc(j.location)} · ${LEVELS[j.level]}</div></div>
              <span class="tiny muted mono-num">${lpa(j.salary)}</span>
            </div>
          `).join("")}
        </div>
        <div class="card">
          <div class="card-header">
            <div><h3 style="margin:0">Government Recruitment Pathways</h3><span class="tiny muted">Checked against qualification & age rules</span></div>
            <button class="btn ghost sm" onclick="go('government')">View All</button>
          </div>
          ${sampleGov.map(g => `
            <div class="preview-row">
              <div><div style="font-weight:600;font-size:13.5px">${esc(g.name)}</div><div class="tiny muted">${esc(g.org)} · ${esc(g.qual.text)}</div></div>
              <span class="badge info">Age ${g.age[0]}–${g.age[1]}</span>
            </div>
          `).join("")}
        </div>
      </div>
    </section>

    <section class="section-band alt">
      <div class="container">
        <div class="section-head center">
          <h2>How CareerAtlas Works</h2>
          <p>Structured NLP extraction, semantic scoring, and transparent eligibility verification.</p>
        </div>
        <div class="grid g4">
          ${[
            ["01", "Upload Resume", "Import PDF, DOCX, or plain text. Personal details, education, and work timelines are parsed securely.", "upload"],
            ["02", "Semantic & Rule Engine", "Combines NLP extraction, cosine similarity, and deterministic qualification/age eligibility rules.", "cpu"],
            ["03", "Inspect Skill Gaps & ATS", "Review exact, related, and missing skills alongside ATS formatting checks and rewrite fixes.", "check-square"],
            ["04", "Execute Your Roadmap", "Follow role-specific study plans, apply to openings, and track recruiter decisions end to end.", "trending-up"],
          ].map(([num, title, desc, ic]) => `
            <div class="card">
              <div class="row" style="justify-content:space-between;margin-bottom:10px">
                <span class="tiny muted" style="font-weight:700">${num}</span>
                ${icon(ic, "brand-accent")}
              </div>
              <h3 style="font-size:16px">${title}</h3>
              <p class="small muted" style="margin:0">${desc}</p>
            </div>
          `).join("")}
        </div>
      </div>
    </section>

    <section class="section-band">
      <div class="container grid g2" style="gap:24px">
        <div class="card">
          <div class="eyebrow">${icon("user-check")} For Candidates</div>
          <h3 style="font-size:20px">Clarity across private and public careers</h3>
          <ul class="small muted" style="padding-left:18px;margin:10px 0 18px">
            <li>Seniority-aware matching prevents mismatched executive or intern recommendations</li>
            <li>Clear DIRECT, CONDITIONAL, VERIFY, and NOT ELIGIBLE qualification checks</li>
            <li>ATS compatibility scoring, automated phrasing fixes, and 12-week skill roadmaps</li>
          </ul>
          <button class="btn" onclick="startResumeAnalysis()">Analyse My Resume</button>
        </div>
        <div class="card">
          <div class="eyebrow">${icon("briefcase")} For Recruiters & Institutions</div>
          <h3 style="font-size:20px">Consistent, evidence-based candidate screening</h3>
          <ul class="small muted" style="padding-left:18px;margin:10px 0 18px">
            <li>Automatic candidate ranking powered by semantic and skill-family matching</li>
            <li>One-click top candidate shortlisting and side-by-side profile comparison</li>
            <li>Real-time status synchronization with candidate application pipelines</li>
          </ul>
          <button class="btn navy" onclick="demoLogin('recruiter','recruiter')">Open Recruiter Workspace</button>
        </div>
      </div>
    </section>

    <footer class="site-footer">
      <div class="container">
        <div class="grid g4">
          <div>
            <div class="brand" style="color:#FFFFFF;margin-bottom:10px">
              <span class="brand-mark" style="background:var(--teal);color:#08121E">${icon("compass")}</span>
              <span>CareerAtlas</span>
            </div>
            <p class="small" style="color:#94A3B8;margin:0">Every Qualification. Every Opportunity. One Career Direction.</p>
          </div>
          <div>
            <h4>Platform</h4>
            <a href="#/directory">Explore Career Directory</a>
            <a href="#/degrees">Degrees to Jobs</a>
            <a href="#/private">Private Sector Jobs</a>
            <a href="#/government">Government Opportunities</a>
          </div>
          <div>
            <h4>Workspaces</h4>
            <a href="javascript:void(0)" onclick="demoLogin('candidate','overview')">Candidate Dashboard</a>
            <a href="javascript:void(0)" onclick="demoLogin('recruiter','recruiter')">Recruiter Dashboard</a>
            <a href="javascript:void(0)" onclick="demoLogin('admin','admin')">Administrator Console</a>
          </div>
          <div>
            <h4>Governance & Docs</h4>
            <a href="/docs" target="_blank" rel="noopener">REST API Documentation</a>
            <a href="javascript:void(0)" onclick="openAuthModal('login')">Sign In / Account</a>
            <span class="tiny" style="color:#94A3B8;display:block;margin-top:8px">Verify official government notifications on respective commission portals before applying.</span>
          </div>
        </div>
        <div class="footer-bottom">
          <span>CareerAtlas — Enterprise Career Intelligence & Recruitment Platform</span>
          <span>FastAPI · SQLAlchemy · NLP & Semantic Matching</span>
        </div>
      </div>
    </footer>
  `;
}

async function startResumeAnalysis() {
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
