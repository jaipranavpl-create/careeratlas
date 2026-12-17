// ============================================================================
// CareerAtlas — Workspace Views: Candidate, Career Directory, Private/Govt,
// Skill Gaps, ATS, Roadmap, Applications, AI Assistant, Recruiter, Admin, Settings
// ============================================================================

const CANDIDATE_NAV = [
  ["overview", "Overview", "layout-dashboard"],
  ["profile", "My Profile", "user"],
  ["analyze", "Resume Analysis", "file-search"],
  ["matches", "Recommended Jobs", "sparkles"],
  ["directory", "Career Directory", "compass"],
  ["private", "Private Sector Jobs", "building-2"],
  ["government", "Government Opportunities", "landmark"],
  ["skills", "Skill Gap Analysis", "target"],
  ["roadmap", "Career Roadmap", "map"],
  ["tracker", "Applications", "briefcase"],
  ["assistant", "AI Career Assistant", "message-square"],
  ["settings", "Settings", "settings"],
];

const RECRUITER_NAV = [
  ["recruiter:overview", "Recruitment Overview", "layout-dashboard"],
  ["recruiter:openings", "Job Openings", "briefcase"],
  ["recruiter:ranking", "Candidate Ranking", "users"],
  ["recruiter:compare", "Resume Comparison", "git-compare"],
  ["post", "Create Job Posting", "plus-square"],
  ["settings", "Settings", "settings"],
];

const ADMIN_NAV = [
  ["admin:stats", "Platform Statistics", "bar-chart-3"],
  ["admin:users", "User Management", "users"],
  ["admin:private", "Private Jobs", "building-2"],
  ["admin:govt", "Govt Recruitments", "landmark"],
  ["admin:degrees", "Degrees & Qualifications", "graduation-cap"],
  ["admin:skills", "Skill Catalogue", "layers"],
  ["admin:rules", "Eligibility Rules", "sliders-horizontal"],
  ["admin:sources", "Data Sources", "database"],
  ["settings", "Settings", "settings"],
];

function renderWorkspaceShell(innerHtml) {
  const r = currentRoute();
  const isCandidate = S.role === "candidate";
  const isRecruiter = S.role === "recruiter";
  const isAdmin = S.role === "admin";

  let items = CANDIDATE_NAV;
  if (isRecruiter) items = RECRUITER_NAV;
  if (isAdmin) items = ADMIN_NAV;

  const isActive = key => {
    if (key.includes(":")) {
      const [route, tab] = key.split(":");
      return r === route && ((isRecruiter && UI.recTab === tab) || (isAdmin && UI.adminTab === tab));
    }
    return r === key;
  };

  const navClick = key => {
    if (key.includes(":")) {
      const [route, tab] = key.split(":");
      if (isRecruiter) UI.recTab = tab;
      if (isAdmin) UI.adminTab = tab;
      go(route);
      render();
    } else {
      go(key);
    }
  };
  window._sbNav = navClick;

  return `
    <div class="app-shell">
      <aside class="sidebar ${UI.sidebarCollapsed ? "collapsed" : ""} ${UI.mobileMenu ? "mobile-open" : ""}" aria-label="Workspace sidebar">
        <div class="row" style="justify-content:space-between;padding:4px 8px 10px;border-bottom:1px solid var(--line);margin-bottom:8px">
          <div class="sb-user-meta">
            <div style="font-weight:700;font-size:13px">${esc(S.user ? S.user.name : "Guest Session")}</div>
            <div class="tiny muted">${cap(S.role)} Workspace</div>
          </div>
          <button class="btn ghost icon-only sm" onclick="UI.sidebarCollapsed=!UI.sidebarCollapsed;render()" title="Collapse sidebar" aria-label="Collapse sidebar">
            ${icon(UI.sidebarCollapsed ? "panel-left-open" : "panel-left-close")}
          </button>
        </div>
        ${items.map(([k, label, ic]) => `
          <button class="sb-item ${isActive(k) ? "active" : ""}" onclick="_sbNav('${k}')">
            ${icon(ic)}
            <span class="sb-label">${label}</span>
            ${k === "tracker" && S.apps.length ? `<span class="sb-badge">${S.apps.length}</span>` : ""}
          </button>
        `).join("")}
      </aside>
      <main class="workspace-main">${innerHtml}</main>
    </div>
  `;
}

// ------------------------------------------------------------- DATA LOADERS --
async function ensureMatches() {
  if (!API_STATE.online || !S.profile || !getToken()) return;
  const key = JSON.stringify([S.profile.skills, S.profile.degrees, S.profile.years, S.profile.age, S.profile.category, S.profile.pwd, S.govt.length, allPrivate().length]);
  if (API_STATE.matches && API_STATE.matchesKey === key) return;
  if (API_STATE.loading.has("matches")) return;
  API_STATE.loading.add("matches");
  try {
    const res = await apiFetch("/api/matches");
    API_STATE.matches = res;
    API_STATE.matchesKey = key;
    if (res.profile) S.profile = res.profile;
    render();
  } catch {}
  finally { API_STATE.loading.delete("matches"); }
}

async function ensureDirectory() {
  if (!API_STATE.online) return;
  const d = UI.dir;
  const key = JSON.stringify([d.category, d.degreeId, d.sector, d.q, S.profile ? S.profile.skills : [], S.profile ? S.profile.degrees : [], S.profile ? S.profile.age : null, S.govt.length, allPrivate().length]);
  if (API_STATE.directory && API_STATE.directoryKey === key) return;
  if (API_STATE.loading.has("directory")) return;
  API_STATE.loading.add("directory");
  try {
    const params = new URLSearchParams({ category: d.category, degree_id: d.degreeId, sector: d.sector, q: d.q });
    const res = await apiFetch("/api/directory?" + params.toString());
    API_STATE.directory = res;
    API_STATE.directoryKey = key;
    render();
  } catch {}
  finally { API_STATE.loading.delete("directory"); }
}

async function ensureAts(text, role) {
  if (!API_STATE.online || !text) return;
  const key = text + "||" + (role || "");
  if (API_STATE.ats && API_STATE.atsKey === key) return;
  if (API_STATE.loading.has("ats")) return;
  API_STATE.loading.add("ats");
  try {
    const res = await apiFetch("/api/ats/check", { method: "POST", json: { text, role } });
    API_STATE.ats = res;
    API_STATE.atsKey = key;
    render();
  } catch {}
  finally { API_STATE.loading.delete("ats"); }
}

function needProfileCard(title = "Resume required for personalised analysis") {
  return `
    <div class="card empty-state">
      <div style="margin-bottom:10px">${icon("file-up", "icon-lg")}</div>
      <h3>${title}</h3>
      <p class="small muted" style="max-width:440px;margin:0 auto 16px">Upload your PDF/DOCX resume or try a sample profile to unlock match percentages, ATS scoring, skill gaps, and personalised roadmaps.</p>
      <div class="row" style="justify-content:center">
        <button class="btn" onclick="go('analyze')">${icon("upload")} Upload Resume</button>
        <button class="btn ghost" onclick="loadSample('fresher',true)">Load Fresher Sample</button>
        <button class="btn ghost" onclick="loadSample('mid',true)">Load Mid-Level Sample</button>
      </div>
    </div>
  `;
}

// ------------------------------------------------------------- CANDIDATE -----
function pOverview() {
  if (!S.user) {
    return `<div class="card empty-state"><h3>Sign in to open your dashboard</h3><p class="small muted">Sign in or launch the Candidate Demo to persist your resume and applications.</p><button class="btn" onclick="demoLogin('candidate','overview')">Open Candidate Demo</button></div>`;
  }
  if (!S.profile) {
    return `
      <div class="page-header"><div><h1>Candidate Overview</h1><p>Welcome back, ${esc(S.user.name)}. Start by uploading your resume.</p></div></div>
      ${needProfileCard()}
    `;
  }
  ensureMatches();
  const R = API_STATE.matches || { fit: [], stretch: [], govOk: [], govNo: [] };
  const topRole = R.fit[0] ? R.fit[0].job.title : ROLES[0].t;
  ensureAts(S.text, topRole);
  const atsScore = API_STATE.ats ? API_STATE.ats.score : null;
  const comp = profileCompletion(S.profile);

  const missingSet = new Set();
  R.fit.slice(0, 6).forEach(r => r.sm.detail.filter(d => d.st === "miss").forEach(d => missingSet.add(d.s)));

  return `
    <div class="page-header">
      <div><h1>Candidate Overview</h1><p>Summary of your profile readiness, job matches, skill gaps, and applications.</p></div>
      <div class="row">
        <button class="btn ghost" onclick="go('directory')">${icon("compass")} Career Directory</button>
        <button class="btn" onclick="go('analyze')">${icon("upload")} Update Resume</button>
      </div>
    </div>

    <div class="grid g4" style="margin-bottom:20px">
      <div class="stat-tile">
        <div class="stat-label">Profile Completion ${icon("user-check")}</div>
        <div class="stat-val">${comp}%</div>
        <div class="bar-track" style="margin-top:8px"><div class="bar-fill ${comp >= 80 ? "good" : ""}" style="width:${comp}%"></div></div>
      </div>
      <div class="stat-tile">
        <div class="stat-label">Resume ATS Score ${icon("file-check")}</div>
        <div class="stat-val">${atsScore !== null ? atsScore + "%" : "…"}</div>
        <div class="stat-sub">${atsScore !== null && atsScore >= 80 ? "ATS Ready" : "Review ATS recommendations"}</div>
      </div>
      <div class="stat-tile">
        <div class="stat-label">Suitable Private Jobs ${icon("building-2")}</div>
        <div class="stat-val">${R.fit.length}</div>
        <div class="stat-sub">${R.stretch.length} next-level stretch roles</div>
      </div>
      <div class="stat-tile">
        <div class="stat-label">Eligible Govt Jobs ${icon("landmark")}</div>
        <div class="stat-val">${R.govOk.length}</div>
        <div class="stat-sub">Checked for qualification & age</div>
      </div>
    </div>

    <div class="grid g2" style="margin-bottom:20px">
      <div class="card">
        <div class="card-header"><h3 style="margin:0">Skills Matched (${S.profile.skills.length})</h3><button class="btn ghost sm" onclick="go('profile')">Edit Skills</button></div>
        <div class="chips">${S.profile.skills.slice(0, 18).map(s => `<span class="chip have">✓ ${esc(s)}</span>`).join("") || `<span class="small muted">No skills extracted yet.</span>`}</div>
      </div>
      <div class="card">
        <div class="card-header"><h3 style="margin:0">Priority Missing Skills (${missingSet.size})</h3><button class="btn ghost sm" onclick="go('skills')">Skill Gap Report</button></div>
        <div class="chips">${[...missingSet].slice(0, 14).map(s => `<span class="chip miss">✕ ${esc(s)}</span>`).join("") || `<span class="small muted">Strong coverage across top matches.</span>`}</div>
      </div>
    </div>

    <div class="grid g2">
      <div class="card">
        <div class="card-header"><h3 style="margin:0">Recommended Opportunities</h3><button class="btn ghost sm" onclick="go('matches')">View All</button></div>
        <div class="table-wrap" style="border:0">
          <table>
            <thead><tr><th>Role</th><th>Sector</th><th>Match</th><th></th></tr></thead>
            <tbody>
              ${R.fit.slice(0, 4).map(r => `<tr><td><b>${esc(r.job.title)}</b><div class="tiny muted">${esc(companyInfo(r.job).name)}</div></td><td>Private</td><td class="mono-num"><b>${r.score}%</b></td><td><button class="btn soft sm" onclick="go('matches')">Open</button></td></tr>`).join("")}
              ${R.govOk.slice(0, 2).map(r => `<tr><td><b>${esc(r.g.name)}</b><div class="tiny muted">${esc(r.g.org)}</div></td><td>Government</td><td class="mono-num"><b>${r.score}%</b></td><td><button class="btn soft sm" onclick="UI.matchTab='govt';go('matches')">Open</button></td></tr>`).join("")}
              ${!R.fit.length && !R.govOk.length ? `<tr><td colspan="4" class="muted small">Computing matches…</td></tr>` : ""}
            </tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-header"><h3 style="margin:0">Recent Applications (${S.apps.length})</h3><button class="btn ghost sm" onclick="go('tracker')">Tracker</button></div>
        ${S.apps.length ? `
          <div class="table-wrap" style="border:0">
            <table>
              <thead><tr><th>Position</th><th>Date</th><th>Status</th></tr></thead>
              <tbody>
                ${S.apps.slice(0, 5).map(a => `<tr><td><b>${esc(a.title)}</b><div class="tiny muted">${esc(a.company)}</div></td><td class="tiny muted">${esc(a.date)}</td><td><span class="badge teal">${esc(a.status)}</span></td></tr>`).join("")}
              </tbody>
            </table>
          </div>
        ` : `<div class="empty-state" style="padding:24px"><p class="small muted">No applications yet. Apply from Recommended Jobs or Career Directory.</p></div>`}
      </div>
    </div>
  `;
}

function pProfile() {
  if (!S.profile) return `<div class="page-header"><div><h1>My Profile</h1><p>Manage extracted qualifications, experience, and eligibility parameters.</p></div></div>${needProfileCard()}`;
  const p = S.profile;
  return `
    <div class="page-header">
      <div><h1>My Profile</h1><p>Keep your qualifications, age, category, and skills accurate for private & government eligibility checks.</p></div>
      <button class="btn ghost" onclick="go('analyze')">${icon("upload")} Re-upload Resume</button>
    </div>
    <div class="grid g2">
      <div class="card">
        <h3 style="margin-bottom:14px">Personal & Eligibility Details</h3>
        <div class="row">
          <div class="field"><label>Full Name</label><input value="${esc(p.name)}" onchange="updateProfileField('name',this.value)"></div>
          <div class="field"><label>Email</label><input value="${esc(p.email)}" onchange="updateProfileField('email',this.value)"></div>
        </div>
        <div class="row">
          <div class="field"><label>Phone</label><input value="${esc(p.phone)}" onchange="updateProfileField('phone',this.value)"></div>
          <div class="field"><label>Experience (Years)</label><input type="number" step="0.5" min="0" value="${p.years}" onchange="updateProfileField('years',+this.value||0)"></div>
        </div>
        <div class="row">
          <div class="field"><label>Age (for Govt Eligibility)</label><input type="number" min="14" max="75" value="${p.age ?? ""}" placeholder="Enter age" onchange="updateProfileField('age',this.value===''?null:+this.value)"></div>
          <div class="field"><label>Reservation Category</label>
            <select onchange="updateProfileField('category',this.value)">
              ${["General", "EWS", "OBC", "SC", "ST"].map(c => `<option ${c === p.category ? "selected" : ""}>${c}</option>`).join("")}
            </select>
          </div>
          <div class="field"><label>PwBD Status</label>
            <select onchange="updateProfileField('pwd',this.value==='Yes')">
              <option ${!p.pwd ? "selected" : ""}>No</option>
              <option ${p.pwd ? "selected" : ""}>Yes</option>
            </select>
          </div>
        </div>
        <div class="small muted">Detected Seniority Tier: <b>${LEVELS[candLevel(p)]}</b></div>
      </div>

      <div class="card">
        <h3 style="margin-bottom:14px">Qualifications & Skills</h3>
        <div class="field">
          <label>Degrees & Qualifications</label>
          <div class="chips" style="margin-bottom:8px">
            ${p.degrees.map(d => `<span class="chip brand">${esc((DEG[d] || { name: d }).name)} <span class="chip-rm" onclick="rmDeg('${d}')">×</span></span>`).join("") || `<span class="small muted">None detected</span>`}
          </div>
          <select onchange="addDeg(this.value);this.value=''">
            <option value="">+ Add degree or qualification…</option>
            ${allDegrees().map(d => `<option value="${d.id}">${esc(d.name)}</option>`).join("")}
          </select>
        </div>
        <div class="field" style="margin-top:14px">
          <label>Skills (${p.skills.length})</label>
          <div class="chips" style="margin-bottom:8px">
            ${p.skills.map(s => `<span class="chip">${esc(s)} <span class="chip-rm" onclick="rmSkill('${esc(s)}')">×</span></span>`).join("")}
          </div>
          <input placeholder="Type a skill and press Enter to add…" onkeydown="if(event.key==='Enter'){addSkill(this.value);this.value=''}">
        </div>
      </div>
    </div>
  `;
}

async function updateProfileField(field, val) {
  if (!S.profile) return;
  S.profile[field] = val;
  invalidateCaches();
  saveState();
  if (API_STATE.online && getToken()) {
    try {
      const res = await apiFetch("/api/profile", { method: "PUT", json: { [field]: val } });
      S.profile = res.profile;
      saveState();
      toast("Profile updated");
    } catch (e) { toast(e.message || "Update failed"); }
  }
  render();
}
function addSkill(v) {
  v = v.trim().toLowerCase();
  if (!v || !S.profile) return;
  if (!S.profile.skills.includes(v)) {
    updateProfileField("skills", S.profile.skills.concat([v]));
  }
}
function rmSkill(k) {
  if (!S.profile) return;
  updateProfileField("skills", S.profile.skills.filter(s => s !== k));
}
function addDeg(id) {
  if (!id || !S.profile || S.profile.degrees.includes(id)) return;
  updateProfileField("degrees", S.profile.degrees.concat([id]));
}
function rmDeg(id) {
  if (!S.profile) return;
  updateProfileField("degrees", S.profile.degrees.filter(d => d !== id));
}

function pAnalyze() {
  const atsBlock = S.profile ? renderAtsSection() : "";
  return `
    <div class="page-header">
      <div><h1>Resume Analysis & ATS Compatibility</h1><p>Upload PDF, DOCX, or TXT — or paste resume text for NLP parsing, job matching, and ATS fixes.</p></div>
    </div>
    <div class="grid g2" style="margin-bottom:24px">
      <div>
        <label class="dropzone" id="dropzone" for="resumeFile"
          ondragover="event.preventDefault();this.classList.add('over')"
          ondragleave="this.classList.remove('over')"
          ondrop="event.preventDefault();this.classList.remove('over');handleResumeFile(event.dataTransfer.files[0])">
          <div style="margin-bottom:8px">${icon("upload-cloud", "icon-lg")}</div>
          <h3 style="margin-bottom:4px">Upload Resume File</h3>
          <p class="small muted" style="margin:0">Drag & drop or click to select PDF, DOCX, or TXT</p>
          <input type="file" id="resumeFile" accept=".pdf,.docx,.txt" hidden onchange="handleResumeFile(this.files[0])">
        </label>
        <div class="card" style="margin-top:16px">
          <h4 style="margin-bottom:10px">Sample Profiles</h4>
          <div class="grid" style="gap:8px">
            <button class="btn ghost" style="justify-content:flex-start" onclick="loadSample('fresher',true)">${icon("graduation-cap")} Fresher — B.Tech CSE, Age 23, OBC</button>
            <button class="btn ghost" style="justify-content:flex-start" onclick="loadSample('mid',true)">${icon("bar-chart-2")} Mid-Level — Data Scientist, 5 Years</button>
            <button class="btn ghost" style="justify-content:flex-start" onclick="loadSample('senior',true)">${icon("briefcase")} Executive — COO, 22 Years, MBA</button>
          </div>
        </div>
      </div>
      <div class="card">
        <div class="card-header" style="margin-bottom:8px"><h3 style="margin:0">Resume Text</h3><span class="tiny muted" id="fileLabel"></span></div>
        <textarea class="resume-box" id="resumeInput" placeholder="Paste your full resume text here…">${esc(S.text)}</textarea>
        <p class="tiny muted" style="margin:8px 0 12px">Include DOB/Age and Category (General/OBC/SC/ST/EWS) for accurate government eligibility checks.</p>
        <button class="btn" style="width:100%" onclick="submitResumeText()">${icon("cpu")} Analyse Resume & Compute Matches</button>
      </div>
    </div>
    ${atsBlock}
  `;
}

async function handleResumeFile(file) {
  if (!file) return;
  if ($("#fileLabel")) $("#fileLabel").textContent = file.name;
  if (!S.user && API_STATE.online) await demoLogin("candidate", "analyze");
  try {
    const fd = new FormData();
    fd.append("file", file);
    const res = await apiFetch("/api/resumes/upload", { method: "POST", body: fd });
    S.text = res.text;
    S.profile = res.profile;
    S.chat = [];
    invalidateCaches();
    saveState();
    toast("Resume uploaded and parsed");
    await ensureMatches();
    render();
  } catch (e) {
    toast(e.message || "Could not parse uploaded file");
  }
}

async function loadSample(key, run) {
  if (!S.user && API_STATE.online) {
    const auth = await apiFetch("/api/auth/demo-login", { method: "POST", json: { role: "candidate" } });
    setToken(auth.access_token);
    S.user = auth.user;
    S.role = "candidate";
  }
  try {
    const res = await apiFetch(`/api/resumes/sample/${key}`, { method: "POST" });
    S.text = res.text;
    S.profile = res.profile;
    S.chat = [];
    invalidateCaches();
    saveState();
    toast("Sample resume analysed");
    if (run) go("matches");
    else render();
  } catch (e) {
    toast(e.message || "Failed to load sample");
  }
}

async function submitResumeText() {
  const text = ($("#resumeInput")?.value || "").trim();
  if (text.length < 40) return toast("Please paste or upload at least 40 characters of resume text.");
  if (!S.user && API_STATE.online) {
    const auth = await apiFetch("/api/auth/demo-login", { method: "POST", json: { role: "candidate" } });
    setToken(auth.access_token);
    S.user = auth.user;
    S.role = "candidate";
  }
  try {
    const res = await apiFetch("/api/resumes/analyze", { method: "POST", json: { text } });
    S.text = res.text;
    S.profile = res.profile;
    S.chat = [];
    invalidateCaches();
    saveState();
    toast("Resume analysed successfully");
    go("matches");
  } catch (e) {
    toast(e.message || "Analysis failed");
  }
}

function renderAtsSection() {
  const roleTitles = [...new Set(ROLES.map(r => r.t))];
  if (!UI.atsRole) UI.atsRole = roleTitles[0];
  ensureAts(S.text, UI.atsRole);
  const A = API_STATE.ats;
  if (!A) return `<div class="card empty-state"><div class="spinner"></div>Running ATS compatibility analysis…</div>`;
  const imp = A.improved || { changes: [] };
  return `
    <div class="card">
      <div class="card-header">
        <div><h2 style="margin:0">ATS Compatibility & Mistake Report</h2><p class="small muted" style="margin:0">Checks formatting, action verbs, quantified impact, spelling, and role keywords.</p></div>
        <div class="field" style="min-width:250px;margin:0">
          <label>Target Role</label>
          <select onchange="UI.atsRole=this.value;render()">${roleTitles.map(t => `<option ${t === UI.atsRole ? "selected" : ""}>${esc(t)}</option>`).join("")}</select>
        </div>
      </div>
      <div class="grid" style="grid-template-columns:260px 1fr;gap:20px;align-items:start">
        <div class="card" style="text-align:center;background:var(--surface-alt)">
          <div class="stat-label" style="justify-content:center">ATS Compatibility Score</div>
          <div class="stat-val" style="font-size:38px;color:${scoreColor(A.score)}">${A.score}%</div>
          <div class="bar-track" style="margin:10px 0"><div class="bar-fill ${A.score >= 75 ? "good" : A.score >= 50 ? "" : "warn"}" style="width:${A.score}%"></div></div>
          ${A.km ? `<div style="text-align:left;margin-top:12px"><div class="tiny muted" style="font-weight:600;margin-bottom:6px">Role Keywords</div>${chipsFor(A.km.detail)}</div>` : ""}
        </div>
        <div>
          ${A.checks.map(c => {
            const bg = c.ok === true ? "var(--success)" : c.ok === "warn" ? "var(--warning)" : "var(--danger)";
            const sym = c.ok === true ? "✓" : c.ok === "warn" ? "!" : "✕";
            return `<div class="check-item"><div class="check-dot" style="background:${bg}">${sym}</div><div><b class="small">${esc(c.t)}</b><div class="small muted">${esc(c.d)}</div></div></div>`;
          }).join("")}
        </div>
      </div>
      <div style="border-top:1px solid var(--line);margin-top:18px;padding-top:16px">
        <div class="card-header">
          <h3 style="margin:0">Automated Resume Improvements (${imp.changes.length})</h3>
          <div class="row">
            ${imp.changes.length ? `<button class="btn sm" onclick="applyAtsFixes()">${icon("wand-2")} Apply Fixes to Resume</button>` : ""}
            <button class="btn ghost sm" onclick="navigator.clipboard.writeText(API_STATE.ats?.improved?.text||'');toast('Improved text copied')">${icon("copy")} Copy Improved Text</button>
          </div>
        </div>
        ${imp.changes.length ? imp.changes.map(c => `<div class="diff small" style="padding:8px 0;border-bottom:1px solid var(--line)"><div><del>${esc(c.from)}</del></div><div><ins>${esc(c.to)}</ins></div></div>`).join("") : `<p class="small muted">No automatic corrections required.</p>`}
      </div>
    </div>
  `;
}

async function applyAtsFixes() {
  try {
    const res = await apiFetch("/api/ats/apply-fixes", { method: "POST", json: { text: S.text, role: UI.atsRole } });
    S.text = res.text;
    S.profile = res.profile;
    invalidateCaches();
    API_STATE.ats = res.ats;
    API_STATE.atsKey = S.text + "||" + UI.atsRole;
    saveState();
    toast(`Applied ${res.changes.length} improvements`);
    render();
  } catch (e) { toast(e.message || "Could not apply fixes"); }
}

function pMatches() {
  if (!S.profile) return `<div class="page-header"><div><h1>Recommended Jobs</h1></div></div>${needProfileCard()}`;
  ensureMatches();
  const R = API_STATE.matches;
  if (!R) return `<div class="card empty-state"><div class="spinner"></div>Computing semantic and eligibility matches…</div>`;

  const f = UI.matchFilter;
  const filt = list => list.filter(r => {
    const j = r.job, c = companyInfo(j);
    return (!f.q || (j.title + " " + c.name + " " + j.skills.join(" ")).toLowerCase().includes(f.q.toLowerCase())) &&
      (!f.dept || j.dept === f.dept) && (f.level === "" || j.level === +f.level) && r.score >= f.min;
  });
  const fit = filt(R.fit);
  const str = filt(R.stretch);
  const depts = [...new Set(allPrivate().map(j => j.dept))].sort();

  const renderPrivRow = (r, isStretch = false) => {
    const j = r.job, c = companyInfo(j);
    const applied = S.apps.some(a => a.jobId === j.id);
    const miss = r.sm.detail.filter(d => d.st === "miss").map(d => d.s);
    return `
      <div class="job-row">
        <div class="monogram" style="background:${c.color}">${esc(initials(c.name))}</div>
        <div>
          <div class="row" style="gap:8px">
            <h3 style="margin:0;font-size:16px">${esc(j.title)}</h3>
            <span class="badge ${isStretch ? "conditional" : "direct"}">${isStretch ? "CONDITIONAL" : "DIRECT"}</span>
          </div>
          <div class="small muted">${esc(c.name)} · ${esc(j.location)} · ${esc(j.type)}</div>
          <div class="job-meta">
            <span>${LEVELS[j.level]}</span>
            <span>${j.minExp ? j.minExp + "+ yrs" : "Fresher"}</span>
            <span>${lpa(j.salary)}</span>
            <span>${esc(j.dept)}</span>
          </div>
          ${isStretch ? `<div class="notice" style="margin-bottom:8px">Requires ${r.need} yrs experience (profile has ${r.y} yrs).</div>` : ""}
          ${chipsFor(r.sm.detail)}
          <div class="job-details">
            <div class="small"><b>Skill overlap:</b> ${Math.round(r.sm.score * 100)}% · <b>Semantic similarity:</b> ${r.semanticScore ?? "—"}% · <b>Degree fit:</b> ${r.degOk ? "Preferred" : "Adjacent"}</div>
            ${miss.length ? `<div class="small muted" style="margin-top:4px">Skill gap: ${esc(miss.join(", "))}</div>` : ""}
          </div>
        </div>
        <div class="job-actions">
          <div class="score-pill" style="color:${scoreColor(r.score)}">${r.score}%</div>
          <div class="row" style="gap:6px">
            <button class="btn sm" ${applied ? "disabled" : ""} onclick="applyJob('private','${j.id}',${r.score})">${applied ? "Applied" : "Apply"}</button>
            <button class="btn ghost sm" onclick="this.closest('.job-row').classList.toggle('open')">Details</button>
            <button class="btn soft sm" onclick="UI.roadRole='${esc(j.title).replace(/'/g, "\\'")}';UI.roadTab='private';go('roadmap')">Roadmap</button>
          </div>
        </div>
      </div>
    `;
  };

  let bodyHtml = "";
  if (UI.matchTab === "private") {
    bodyHtml = `
      <div class="card" style="margin-bottom:14px;padding:14px">
        <div class="row">
          <input class="input" style="flex:2;min-width:180px" placeholder="Search role, company, skill…" value="${esc(f.q)}" onchange="UI.matchFilter.q=this.value;render()">
          <select class="input" onchange="UI.matchFilter.dept=this.value;render()"><option value="">All departments</option>${depts.map(d => `<option ${d === f.dept ? "selected" : ""}>${esc(d)}</option>`).join("")}</select>
          <select class="input" onchange="UI.matchFilter.level=this.value;render()"><option value="">All seniority levels</option>${LEVELS.map((l, i) => `<option value="${i}" ${String(i) === f.level ? "selected" : ""}>${l}</option>`).join("")}</select>
          <label class="small muted">Min ${f.min}% <input type="range" min="0" max="90" step="5" value="${f.min}" onchange="UI.matchFilter.min=+this.value;render()"></label>
        </div>
      </div>
      ${fit.slice(0, UI.matchLimit).map(r => renderPrivRow(r, false)).join("") || `<div class="card empty-state">No private matches under current filters.</div>`}
      ${fit.length > UI.matchLimit ? `<div style="text-align:center;margin-top:12px"><button class="btn ghost" onclick="UI.matchLimit+=20;render()">Load More (${fit.length - UI.matchLimit})</button></div>` : ""}
    `;
  } else if (UI.matchTab === "govt") {
    bodyHtml = `
      ${R.govOk.map(r => {
        const g = r.g, applied = S.apps.some(a => a.jobId === g.id);
        return `
          <div class="job-row">
            <div class="monogram" style="background:var(--navy)">${esc(initials(g.org))}</div>
            <div>
              <div class="row" style="gap:8px"><h3 style="margin:0;font-size:16px">${esc(g.name)}</h3>${eligBadge(r.ageKnown ? "DIRECT" : "VERIFY")}</div>
              <div class="small muted">${esc(g.org)} · ${esc(g.sector)} · ${esc(g.pay)} · ${Number(g.vac).toLocaleString("en-IN")} vacancies</div>
              <div class="chips" style="margin:8px 0">${g.posts.map(p => `<span class="chip brand">${esc(p)}</span>`).join("")}</div>
              <div class="small muted">Qualification: ${esc(g.qual.text)} · Age limit: ${g.age[0]}–${r.maxAge} yrs</div>
              <div class="job-details">${chipsFor(r.sm.detail)}</div>
            </div>
            <div class="job-actions">
              <div class="score-pill" style="color:${scoreColor(r.score)}">${r.score}%</div>
              <div class="row" style="gap:6px">
                <button class="btn sm" ${applied ? "disabled" : ""} onclick="applyJob('govt','${g.id}',${r.score})">${applied ? "Tracking" : "Track"}</button>
                <button class="btn ghost sm" onclick="this.closest('.job-row').classList.toggle('open')">Details</button>
                <button class="btn soft sm" onclick="UI.roadGovt='${g.id}';UI.roadTab='govt';go('roadmap')">Prep Plan</button>
              </div>
            </div>
          </div>
        `;
      }).join("") || `<div class="card empty-state">No eligible government recruitments found for current profile parameters.</div>`}
      <details class="card" style="margin-top:14px"><summary style="cursor:pointer;font-weight:600">Ineligible Notifications (${R.govNo.length})</summary>
        <div class="table-wrap" style="margin-top:10px"><table><thead><tr><th>Notification</th><th>Reason</th></tr></thead><tbody>
          ${R.govNo.map(r => `<tr><td><b>${esc(r.g.name)}</b></td><td class="small" style="color:var(--danger)">${r.reasons.map(esc).join("; ")}</td></tr>`).join("")}
        </tbody></table></div>
      </details>
    `;
  } else {
    bodyHtml = str.slice(0, 25).map(r => renderPrivRow(r, true)).join("") || `<div class="card empty-state">No stretch roles for your current seniority.</div>`;
  }

  return `
    <div class="page-header">
      <div><h1>Recommended Jobs</h1><p>Engine: ${esc(R.engine)} · Matched against ${S.profile.skills.length} skills & ${S.profile.years} yrs experience.</p></div>
    </div>
    <div class="tabs">
      <button class="${UI.matchTab === "private" ? "on" : ""}" onclick="UI.matchTab='private';render()">Private Sector (${fit.length})</button>
      <button class="${UI.matchTab === "govt" ? "on" : ""}" onclick="UI.matchTab='govt';render()">Government Eligible (${R.govOk.length})</button>
      <button class="${UI.matchTab === "stretch" ? "on" : ""}" onclick="UI.matchTab='stretch';render()">Next-Level Roles (${str.length})</button>
    </div>
    ${bodyHtml}
  `;
}

async function applyJob(kind, jobId, score) {
  if (!S.user) { openAuthModal("login"); return; }
  if (S.apps.some(a => a.jobId === jobId)) return toast("Already applied");
  try {
    const res = await apiFetch("/api/applications", { method: "POST", json: { kind, jobId, score } });
    S.apps.unshift(res.application);
    saveState();
    toast("Added to application tracker");
    render();
  } catch (e) { toast(e.message || "Could not apply"); }
}

// ------------------------------------------------------------- DIRECTORY -----
function pDirectory() {
  ensureDirectory();
  const res = API_STATE.directory;
  const d = UI.dir;
  const cats = res ? res.categories : [
    { id: "all", label: "All Qualifications" }, { id: "sslc", label: "SSLC (10th)" },
    { id: "plus2_sci", label: "Plus Two Science" }, { id: "plus2_com", label: "Plus Two Commerce" },
    { id: "plus2_hum", label: "Plus Two Humanities" }, { id: "iti", label: "ITI" },
    { id: "diploma", label: "Diploma" }, { id: "ug", label: "Undergraduate Degrees" },
    { id: "pg", label: "Postgraduate Degrees" }, { id: "phd", label: "PhD & Research" },
  ];
  const degs = (res ? res.degrees : allDegrees()).filter(x => d.category === "all" || !x.categoryBucket || x.categoryBucket === d.category);
  const items = res ? res.items : [];

  return `
    <div class="page-header">
      <div>
        <h1>Career Directory</h1>
        <p>Search verified private-sector and government careers across every qualification level from SSLC to PhD.</p>
      </div>
      ${!S.profile ? `<button class="btn" onclick="startResumeAnalysis()">${icon("upload")} Match With My Resume</button>` : ""}
    </div>

    <div class="card" style="margin-bottom:16px">
      <div class="chips" style="margin-bottom:14px">
        ${cats.map(c => `<button class="btn sm ${d.category === c.id ? "" : "ghost"}" onclick="UI.dir.category='${c.id}';UI.dir.degreeId='';UI.dir.limit=30;render()">${esc(c.label)}</button>`).join("")}
      </div>
      <div class="row">
        <input class="input" style="flex:2;min-width:200px" placeholder="Search designation, specialisation, skill, exam…" value="${esc(d.q)}" onchange="UI.dir.q=this.value;render()">
        <select class="input" onchange="UI.dir.degreeId=this.value;render()">
          <option value="">All specialisations / degrees</option>
          ${degs.map(x => `<option value="${x.id}" ${x.id === d.degreeId ? "selected" : ""}>${esc(x.name)}</option>`).join("")}
        </select>
        <select class="input" onchange="UI.dir.sector=this.value;render()">
          <option value="all" ${d.sector === "all" ? "selected" : ""}>All Sectors (Private + Govt)</option>
          <option value="private" ${d.sector === "private" ? "selected" : ""}>Private Sector Only</option>
          <option value="govt" ${d.sector === "govt" ? "selected" : ""}>Government Sector Only</option>
        </select>
        ${d.category !== "all" || d.degreeId || d.sector !== "all" || d.q ? `<button class="btn ghost sm" onclick="UI.dir={category:'all',degreeId:'',sector:'all',q:'',limit:30};render()">Reset</button>` : ""}
      </div>
    </div>

    ${!res ? `<div class="card empty-state"><div class="spinner"></div>Loading career directory…</div>` : `
      <div class="small muted" style="margin-bottom:10px">Showing ${Math.min(items.length, d.limit)} of ${items.length} career pathways</div>
      ${items.slice(0, d.limit).map(item => `
        <div class="card" style="margin-bottom:12px">
          <div class="row" style="justify-content:space-between;align-items:flex-start">
            <div>
              <div class="row" style="gap:8px">
                <h3 style="margin:0;font-size:16.5px">${esc(item.designation)}</h3>
                ${eligBadge(item.eligibilityStatus)}
                <span class="badge teal">${esc(item.sector)}</span>
              </div>
              <div class="small muted" style="margin-top:3px">${esc(item.organisation)} · ${esc(item.department)} · ${esc(item.payOrSalary)}</div>
            </div>
            <div class="row" style="gap:8px">
              ${item.matchScore !== null ? `<span class="score-pill" style="color:${scoreColor(item.matchScore)}">${item.matchScore}%</span>` : ""}
              <button class="btn sm" onclick="applyJob('${item.kind}','${item.id}',${item.matchScore || 0})">${item.kind === "govt" ? "Track" : "Apply"}</button>
            </div>
          </div>
          <div class="grid g3" style="margin-top:12px;padding-top:12px;border-top:1px solid var(--line);gap:12px">
            <div class="small">
              <div><b>Suitable Degrees:</b> <span class="muted">${esc(item.suitableDegrees.slice(0, 4).join(", "))}${item.suitableDegrees.length > 4 ? "…" : ""}</span></div>
              <div><b>Specialisation:</b> <span class="muted">${esc(item.requiredSpecialisation)}</span></div>
              <div><b>Experience:</b> <span class="muted">${esc(item.experienceRequirements)}</span></div>
            </div>
            <div class="small">
              <div><b>Age Requirements:</b> <span class="muted">${esc(item.ageRequirements)}</span></div>
              <div><b>Competitive Exams:</b> <span class="muted">${item.competitiveExams.length ? esc(item.competitiveExams.join(", ")) : "None / Company Assessment"}</span></div>
              <div><b>Additional Qualifications:</b> <span class="muted">${item.additionalQualifications.length ? esc(item.additionalQualifications.join("; ")) : "None prescribed beyond base degree"}</span></div>
            </div>
            <div class="small">
              <div><b>Official Source:</b> <span class="muted">${esc(item.officialSource)}</span></div>
              <div><b>Eligibility Assessment:</b> <span class="muted">${esc(item.eligibilityReason)}</span></div>
            </div>
          </div>
          <div class="chips" style="margin-top:10px">${item.requiredSkills.map(s => `<span class="chip">${esc(s)}</span>`).join("")}</div>
        </div>
      `).join("") || `<div class="card empty-state">No careers matched your filters.</div>`}
      ${items.length > d.limit ? `<div style="text-align:center;margin-top:12px"><button class="btn ghost" onclick="UI.dir.limit+=30;render()">Show More (${items.length - d.limit} left)</button></div>` : ""}
    `}
  `;
}

// ------------------------------------------------------------- PRIVATE/GOVT --
function pPrivateJobs() {
  const f = UI.privFilter;
  const depts = [...new Set(allPrivate().map(j => j.dept))].sort();
  const list = allPrivate().filter(j => {
    const c = companyInfo(j);
    return (!f.q || (j.title + " " + c.name + " " + j.skills.join(" ") + " " + j.location).toLowerCase().includes(f.q.toLowerCase())) &&
      (!f.dept || j.dept === f.dept) && (f.level === "" || j.level === +f.level);
  });
  return `
    <div class="page-header"><div><h1>Private Sector Jobs</h1><p>${list.length} openings across entry-level, mid-career, management, and executive tiers.</p></div></div>
    <div class="card" style="margin-bottom:14px;padding:14px">
      <div class="row">
        <input class="input" style="flex:2;min-width:190px" placeholder="Search role, company, skill, city…" value="${esc(f.q)}" onchange="UI.privFilter.q=this.value;render()">
        <select class="input" onchange="UI.privFilter.dept=this.value;render()"><option value="">All departments</option>${depts.map(d => `<option ${d === f.dept ? "selected" : ""}>${esc(d)}</option>`).join("")}</select>
        <select class="input" onchange="UI.privFilter.level=this.value;render()"><option value="">All levels</option>${LEVELS.map((l, i) => `<option value="${i}" ${String(i) === f.level ? "selected" : ""}>${l}</option>`).join("")}</select>
      </div>
    </div>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Designation & Employer</th><th>Level</th><th>Experience</th><th>Compensation</th><th>Required Skills</th><th></th></tr></thead>
        <tbody>
          ${list.slice(0, f.limit).map(j => `
            <tr>
              <td><b>${esc(j.title)}</b><div class="tiny muted">${esc(companyInfo(j).name)} · ${esc(j.location)}</div></td>
              <td><span class="badge info">${LEVELS[j.level]}</span></td>
              <td class="small">${j.minExp ? j.minExp + "+ yrs" : "Fresher"}</td>
              <td class="small mono-num">${lpa(j.salary)}</td>
              <td><div class="chips">${j.skills.slice(0, 4).map(s => `<span class="chip">${esc(s)}</span>`).join("")}</div></td>
              <td><button class="btn sm" onclick="applyJob('private','${j.id}',0)">Apply</button></td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    </div>
    ${list.length > f.limit ? `<div style="text-align:center;margin-top:14px"><button class="btn ghost" onclick="UI.privFilter.limit+=24;render()">Load More (${list.length - f.limit})</button></div>` : ""}
  `;
}

function pGovernmentJobs() {
  const f = UI.govFilter;
  if (S.profile) ensureMatches();
  const evalMap = API_STATE.matches ? Object.fromEntries(API_STATE.matches.govOk.map(r => [r.g.id, r]).concat(API_STATE.matches.govNo.map(r => [r.g.id, r]))) : {};
  const sectors = [...new Set(S.govt.map(g => g.sector))].sort();
  const list = S.govt.filter(g => {
    if (f.sector && g.sector !== f.sector) return false;
    if (f.q && !(g.name + " " + g.org + " " + g.posts.join(" ") + " " + g.qual.text).toLowerCase().includes(f.q.toLowerCase())) return false;
    if (f.onlyEligible && evalMap[g.id] && !evalMap[g.id].eligible) return false;
    return true;
  });

  return `
    <div class="page-header"><div><h1>Government Opportunities</h1><p>${list.length} official recruitment pathways with qualification, age limits, and category relaxation checks.</p></div></div>
    <div class="card" style="margin-bottom:14px;padding:14px">
      <div class="row">
        <input class="input" style="flex:2;min-width:190px" placeholder="Search UPSC, SSC, Banking, post, degree…" value="${esc(f.q)}" onchange="UI.govFilter.q=this.value;render()">
        <select class="input" onchange="UI.govFilter.sector=this.value;render()"><option value="">All sectors</option>${sectors.map(s => `<option ${s === f.sector ? "selected" : ""}>${esc(s)}</option>`).join("")}</select>
        ${S.profile ? `<label class="small muted row" style="gap:6px"><input type="checkbox" ${f.onlyEligible ? "checked" : ""} onchange="UI.govFilter.onlyEligible=this.checked;render()"> Eligible only</label>` : ""}
      </div>
    </div>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Recruitment & Posts</th><th>Commission / Org</th><th>Qualification</th><th>Age Limit</th><th>Pay Scale</th><th>Status</th><th></th></tr></thead>
        <tbody>
          ${list.map(g => {
            const ev = evalMap[g.id];
            const st = !ev ? "VERIFY" : !ev.eligible ? "NOT ELIGIBLE" : !ev.ageKnown ? "VERIFY" : "DIRECT";
            return `
              <tr>
                <td><b>${esc(g.name)}</b><div class="tiny muted">${esc(g.posts.slice(0, 3).join(", "))}</div></td>
                <td class="small">${esc(g.org)}<div class="tiny muted">${esc(g.sector)}</div></td>
                <td class="small">${esc(g.qual.text)}</td>
                <td class="small mono-num">${g.age[0]}–${ev ? ev.maxAge : g.age[1]} yrs</td>
                <td class="small">${esc(g.pay)}</td>
                <td>${eligBadge(st)}</td>
                <td><button class="btn ghost sm" onclick="applyJob('govt','${g.id}',${ev ? ev.score : 0})">Track</button></td>
              </tr>
            `;
          }).join("")}
        </tbody>
      </table>
    </div>
  `;
}

function pDegrees() {
  const degs = allDegrees();
  const filtered = degs.filter(d => !UI.degQ || d.name.toLowerCase().includes(UI.degQ.toLowerCase()));
  const groups = {};
  filtered.forEach(d => (groups[d.group] = groups[d.group] || []).push(d));
  const curDeg = DEG[UI.degId] || degs[0];
  const privRoles = ROLES.filter(r => r.d.includes(curDeg.id));
  const govElig = S.govt.filter(g => {
    const any = g.qual.any;
    return any ? (any.includes(curDeg.id) && (!g.needAll || curDeg.level >= g.qual.min)) : curDeg.level >= g.qual.min;
  });

  return `
    <div class="page-header"><div><h1>Degrees to Jobs Explorer</h1><p>Explore private roles by seniority and government recruitments mapped to each qualification.</p></div></div>
    <div class="grid" style="grid-template-columns:280px 1fr;gap:18px;align-items:start">
      <div class="card" style="max-height:72vh;overflow-y:auto;padding:12px">
        <input class="input" style="width:100%;margin-bottom:10px" placeholder="Search degree…" value="${esc(UI.degQ)}" oninput="UI.degQ=this.value;render()">
        ${Object.entries(groups).map(([grp, list]) => `
          <div class="sb-section-title">${esc(grp)}</div>
          ${list.map(x => `<button class="sb-item ${x.id === curDeg.id ? "active" : ""}" onclick="UI.degId='${x.id}';render()"><span class="sb-label">${esc(x.name)}</span></button>`).join("")}
        `).join("")}
      </div>
      <div>
        <div class="card" style="margin-bottom:16px">
          <span class="badge teal">${esc(curDeg.group)}</span>
          <h2 style="margin-top:8px">${esc(curDeg.name)}</h2>
          <div class="grid g3" style="margin-top:12px">
            <div class="stat-tile"><div class="stat-label">Private Role Pathways</div><div class="stat-val">${privRoles.length}</div></div>
            <div class="stat-tile"><div class="stat-label">Active Openings</div><div class="stat-val">${privRoles.reduce((a, r) => a + r.c.length, 0)}</div></div>
            <div class="stat-tile"><div class="stat-label">Govt Recruitments</div><div class="stat-val">${govElig.length}</div></div>
          </div>
        </div>
        <div class="card" style="margin-bottom:16px">
          <h3 style="margin-bottom:12px">Private Sector Positions</h3>
          <div class="table-wrap" style="border:0"><table><thead><tr><th>Designation</th><th>Seniority</th><th>Experience</th><th>Compensation</th></tr></thead><tbody>
            ${privRoles.map(r => `<tr><td><b>${esc(r.t)}</b><div class="tiny muted">${esc(r.dept)}</div></td><td><span class="badge info">${LEVELS[r.lv]}</span></td><td class="small">${r.x ? r.x + "+ yrs" : "Fresher"}</td><td class="small mono-num">${lpa(r.sal)}</td></tr>`).join("") || `<tr><td colspan="4" class="muted small">Primarily qualifies for government recruitment pathways.</td></tr>`}
          </tbody></table></div>
        </div>
        <div class="card">
          <h3 style="margin-bottom:12px">Government Recruitments</h3>
          <div class="table-wrap" style="border:0"><table><thead><tr><th>Recruitment</th><th>Organisation</th><th>Age</th><th>Pay</th></tr></thead><tbody>
            ${govElig.map(g => `<tr><td><b>${esc(g.name)}</b></td><td class="small">${esc(g.org)}</td><td class="small">${g.age[0]}–${g.age[1]}</td><td class="small">${esc(g.pay)}</td></tr>`).join("") || `<tr><td colspan="4" class="muted small">No direct government notifications matched.</td></tr>`}
          </tbody></table></div>
        </div>
      </div>
    </div>
  `;
}

// ------------------------------------------------------------- SKILL GAPS ----
function pSkillGaps() {
  if (!S.profile) return `<div class="page-header"><div><h1>Skill Gap Analysis</h1></div></div>${needProfileCard()}`;
  ensureMatches();
  const R = API_STATE.matches;
  if (!R) return `<div class="card empty-state"><div class="spinner"></div>Analysing skill gaps…</div>`;

  const counts = {};
  R.fit.slice(0, 10).concat(R.stretch.slice(0, 6)).forEach(r => {
    r.sm.detail.forEach(d => {
      if (!counts[d.s]) counts[d.s] = { skill: d.s, have: 0, partial: 0, miss: 0 };
      counts[d.s][d.st]++;
    });
  });
  const missingRanked = Object.values(counts).filter(x => x.miss > 0 || x.partial > 0).sort((a, b) => (b.miss * 2 + b.partial) - (a.miss * 2 + a.partial));

  return `
    <div class="page-header"><div><h1>Skill Gap Analysis</h1><p>Aggregated skill demand across your top matched and next-level roles.</p></div></div>
    <div class="grid g2" style="margin-bottom:18px">
      <div class="card">
        <h3 style="margin-bottom:10px">Current Verified Skills (${S.profile.skills.length})</h3>
        <div class="chips">${S.profile.skills.map(s => `<span class="chip have">✓ ${esc(s)}</span>`).join("")}</div>
      </div>
      <div class="card">
        <h3 style="margin-bottom:10px">High-Impact Skills to Acquire</h3>
        <div class="chips">${missingRanked.slice(0, 12).map(x => `<span class="chip ${x.miss ? "miss" : "partial"}">${esc(x.skill)} (${x.miss + x.partial} roles)</span>`).join("") || `<span class="small muted">No major gaps detected!</span>`}</div>
      </div>
    </div>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Skill</th><th>Demand Frequency</th><th>Status</th><th>Recommended Resource</th><th>Action</th></tr></thead>
        <tbody>
          ${missingRanked.slice(0, 15).map(x => {
            const res = (RESOURCES[x.skill] || RESOURCES.default)[0];
            return `<tr><td><b>${esc(x.skill)}</b></td><td class="small">${x.miss} missing · ${x.partial} partial</td><td>${x.miss ? `<span class="badge not-eligible">Missing</span>` : `<span class="badge conditional">Related Skill</span>`}</td><td class="small muted">${esc(res)}</td><td><button class="btn soft sm" onclick="go('roadmap')">Open Roadmap</button></td></tr>`;
          }).join("") || `<tr><td colspan="5" class="muted small">You cover all core skills in your top target roles.</td></tr>`}
        </tbody>
      </table>
    </div>
  `;
}

// ------------------------------------------------------------- ROADMAP -------
async function ensureRoadmaps() {
  if (!API_STATE.online || !S.profile || !getToken()) return;
  if (UI.roadTab === "private") {
    const role = UI.roadRole || (API_STATE.matches?.fit[0]?.job.title) || ROLES[0].t;
    const key = role + "||" + S.profile.skills.join(",");
    if (API_STATE.roadmapPriv && API_STATE.roadmapPrivKey === key) return;
    if (API_STATE.loading.has("rm_priv")) return;
    API_STATE.loading.add("rm_priv");
    try {
      API_STATE.roadmapPriv = await apiFetch("/api/roadmap/private?role=" + encodeURIComponent(role));
      API_STATE.roadmapPrivKey = key;
      render();
    } catch {}
    finally { API_STATE.loading.delete("rm_priv"); }
  } else {
    const gid = UI.roadGovt || (API_STATE.matches?.govOk[0]?.g.id) || (S.govt[0]?.id || "");
    if (!gid) return;
    const key = gid + "||" + S.profile.skills.join(",");
    if (API_STATE.roadmapGov && API_STATE.roadmapGovKey === key) return;
    if (API_STATE.loading.has("rm_gov")) return;
    API_STATE.loading.add("rm_gov");
    try {
      API_STATE.roadmapGov = await apiFetch("/api/roadmap/govt?govt_id=" + encodeURIComponent(gid));
      API_STATE.roadmapGovKey = key;
      render();
    } catch {}
    finally { API_STATE.loading.delete("rm_gov"); }
  }
}

function pRoadmap() {
  if (!S.profile) return `<div class="page-header"><div><h1>Career Roadmap</h1></div></div>${needProfileCard()}`;
  ensureMatches();
  const roleTitles = [...new Set(ROLES.map(r => r.t))];
  if (!UI.roadRole) UI.roadRole = API_STATE.matches?.fit[0]?.job.title || roleTitles[0];
  const eligGov = API_STATE.matches ? API_STATE.matches.govOk.map(x => x.g) : S.govt;
  if (!UI.roadGovt && eligGov.length) UI.roadGovt = eligGov[0].id;
  ensureRoadmaps();

  const header = `
    <div class="page-header">
      <div><h1>Career & Skill Roadmap</h1><p>Structured learning phases, portfolio projects, and exam preparation milestones.</p></div>
      <div class="field" style="min-width:270px;margin:0">
        <label>${UI.roadTab === "private" ? "Target Private Role" : "Target Government Exam"}</label>
        ${UI.roadTab === "private"
          ? `<select onchange="UI.roadRole=this.value;render()">${roleTitles.map(t => `<option ${t === UI.roadRole ? "selected" : ""}>${esc(t)}</option>`).join("")}</select>`
          : `<select onchange="UI.roadGovt=this.value;render()">${eligGov.map(g => `<option value="${g.id}" ${g.id === UI.roadGovt ? "selected" : ""}>${esc(g.name)}</option>`).join("")}</select>`}
      </div>
    </div>
    <div class="tabs">
      <button class="${UI.roadTab === "private" ? "on" : ""}" onclick="UI.roadTab='private';render()">Private Career Path</button>
      <button class="${UI.roadTab === "govt" ? "on" : ""}" onclick="UI.roadTab='govt';render()">Government Exam Prep</button>
    </div>
  `;

  if (UI.roadTab === "private") {
    const rm = API_STATE.roadmapPriv;
    if (!rm) return header + `<div class="card empty-state"><div class="spinner"></div>Generating career roadmap…</div>`;
    return header + `
      <div class="grid" style="grid-template-columns:1fr 310px;gap:20px;align-items:start">
        <div class="card">
          <div class="card-header">
            <div><h2 style="margin:0">${esc(rm.role.t)}</h2><div class="small muted">${LEVELS[rm.role.lv]} · ${rm.role.x}+ yrs · ${lpa(rm.role.sal)}</div></div>
            <div class="score-pill" style="color:${scoreColor(rm.evaluation.score)}">${rm.evaluation.score}%</div>
          </div>
          <div class="timeline" style="margin-top:16px">
            ${rm.phases.map(ph => `
              <div class="tl-item">
                <b>${esc(ph.title)}</b> <span class="tiny muted">· ${esc(ph.window)}</span>
                <div class="card" style="margin-top:8px;padding:14px;background:var(--surface-alt)">
                  ${ph.skills.map(sk => `<div style="margin-bottom:8px"><span class="chip ${sk.st}">${esc(sk.s)}</span><ul class="small muted" style="margin:4px 0 0">${sk.resources.map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>`).join("")}
                  ${ph.notes.length ? `<ul class="small" style="margin:0;padding-left:18px">${ph.notes.map(n => `<li>${esc(n)}</li>`).join("")}</ul>` : ""}
                </div>
              </div>
            `).join("")}
          </div>
        </div>
        <div class="card">
          <h3 style="margin-bottom:12px">Department Career Ladder</h3>
          ${rm.ladder.map(l => `
            <div class="row" style="justify-content:space-between;padding:8px 0;border-bottom:1px solid var(--line);cursor:pointer" onclick="UI.roadRole='${esc(l.title).replace(/'/g, "\\'")}';render()">
              <div><div class="small" style="font-weight:${l.title === rm.role.t ? "700" : "500"}">${esc(l.title)}</div><div class="tiny muted">${l.minExp}+ yrs</div></div>
              <span class="badge ${l.status === "Ready" ? "direct" : l.status === "Next" ? "conditional" : "verify"}">${l.status}</span>
            </div>
          `).join("")}
        </div>
      </div>
    `;
  }

  const grm = API_STATE.roadmapGov;
  if (!grm) return header + `<div class="card empty-state"><div class="spinner"></div>Generating exam roadmap…</div>`;
  return header + `
    <div class="card">
      <div class="card-header">
        <div><h2 style="margin:0">${esc(grm.govtJob.name)}</h2><div class="small muted">${esc(grm.govtJob.org)} · ${esc(grm.govtJob.pay)}</div></div>
        <div class="score-pill" style="color:${scoreColor(grm.evaluation.score)}">${grm.evaluation.score}%</div>
      </div>
      ${grm.ageLeft !== null ? `<div class="notice" style="margin-bottom:16px">Remaining attempt window: <b>${grm.ageLeft + 1} year(s)</b> within upper age limit ${grm.evaluation.maxAge}.</div>` : ""}
      <div class="timeline">
        ${grm.phases.map(ph => `
          <div class="tl-item">
            <b>${esc(ph.title)}</b> <span class="tiny muted">· ${esc(ph.window)}</span>
            <div class="card" style="margin-top:8px;padding:14px;background:var(--surface-alt)">
              ${ph.skills.map(sk => `<div style="margin-bottom:8px"><span class="chip ${sk.st}">${esc(sk.s)}</span><ul class="small muted" style="margin:4px 0 0">${sk.resources.map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>`).join("")}
              ${ph.notes.length ? `<ul class="small" style="margin:0;padding-left:18px">${ph.notes.map(n => `<li>${esc(n)}</li>`).join("")}</ul>` : ""}
            </div>
          </div>
        `).join("")}
      </div>
    </div>
  `;
}

// ------------------------------------------------------------- TRACKER -------
const STAGES = ["Applied", "Under Review", "Shortlisted", "Interview", "Offer"];
function pTracker() {
  const rej = S.apps.filter(a => a.status === "Rejected");
  return `
    <div class="page-header"><div><h1>Applications</h1><p>${S.apps.length} tracked application(s). Recruiter status updates synchronize automatically.</p></div></div>
    ${!S.apps.length ? `<div class="card empty-state"><h3>No active applications</h3><p class="small muted">Apply from Recommended Jobs, Career Directory, Private Jobs, or Government Opportunities.</p></div>` : `
      <div class="kanban">
        ${STAGES.map(st => `
          <div class="kcol">
            <h4>${st} (${S.apps.filter(a => a.status === st).length})</h4>
            ${S.apps.filter(a => a.status === st).map(a => `
              <div class="kcard">
                <b>${esc(a.title)}</b>
                <div class="tiny muted">${esc(a.company)} · ${cap(a.kind)} · ${a.score}%</div>
                <div class="tiny muted">${esc(a.date)}</div>
                <div class="row" style="margin-top:8px;gap:6px">
                  ${st !== "Offer" ? `<button class="btn soft sm" onclick="advanceApp('${a.id}')">Advance</button>` : `<span class="badge direct">Offer</span>`}
                  <button class="btn ghost sm" onclick="withdrawApp('${a.id}')">Withdraw</button>
                </div>
              </div>
            `).join("")}
          </div>
        `).join("")}
      </div>
      ${rej.length ? `<div class="card" style="margin-top:16px"><h4>Closed / Not Selected (${rej.length})</h4>${rej.map(a => `<div class="row" style="justify-content:space-between;padding:8px 0;border-bottom:1px solid var(--line)"><span><b>${esc(a.title)}</b> · ${esc(a.company)}</span><button class="btn ghost sm" onclick="withdrawApp('${a.id}')">Remove</button></div>`).join("")}</div>` : ""}
    `}
  `;
}

async function advanceApp(id) {
  try {
    const res = await apiFetch(`/api/applications/${id}/advance`, { method: "PATCH" });
    const idx = S.apps.findIndex(x => x.id === id);
    if (idx >= 0) S.apps[idx] = res.application;
    saveState();
    toast(`Status updated to ${res.application.status}`);
    render();
  } catch (e) { toast(e.message || "Update failed"); }
}

async function withdrawApp(id) {
  if (!confirm("Withdraw this application from your tracker?")) return;
  try {
    await apiFetch(`/api/applications/${id}`, { method: "DELETE" });
    S.apps = S.apps.filter(x => x.id !== id);
    saveState();
    toast("Application withdrawn");
    render();
  } catch (e) { toast(e.message || "Withdraw failed"); }
}

// ------------------------------------------------------------- AI ASSISTANT --
async function ensureChatHistory() {
  if (!API_STATE.online || !getToken() || S.chat.length || API_STATE.loading.has("chat")) return;
  API_STATE.loading.add("chat");
  try {
    const res = await apiFetch("/api/assistant/history");
    S.chat = res.messages || [];
    saveState();
    render();
  } catch {}
  finally { API_STATE.loading.delete("chat"); }
}

function pAssistant() {
  if (!S.profile) return `<div class="page-header"><div><h1>AI Career Assistant</h1></div></div>${needProfileCard()}`;
  ensureChatHistory();
  const prompts = ["Which jobs suit me?", "Which government exams am I eligible for?", "What skills should I learn?", "How do I improve my ATS score?", "Salary for my profile?", "Interview tips"];
  return `
    <div class="page-header">
      <div><h1>AI Career Assistant</h1><p>Data-grounded career guidance based on your parsed resume and live platform matches.</p></div>
      <button class="btn ghost sm" onclick="clearAssistant()">Clear History</button>
    </div>
    <div class="grid" style="grid-template-columns:1fr 270px;gap:18px;align-items:start">
      <div class="card chat-panel">
        <div class="chat-msgs" id="chatMsgs">${S.chat.map(m => `<div class="msg ${m.me ? "me" : "bot"}">${esc(m.t)}</div>`).join("") || `<div class="small muted">Ask a question to start…</div>`}</div>
        <div class="chat-input-row">
          <input id="chatInput" placeholder="Ask about eligible jobs, skill gaps, ATS score, salary…" onkeydown="if(event.key==='Enter')sendChat()">
          <button class="btn" onclick="sendChat()">${icon("send")} Send</button>
        </div>
      </div>
      <div class="card">
        <h4 style="margin-bottom:10px">Suggested Questions</h4>
        <div class="grid" style="gap:8px">${prompts.map(q => `<button class="btn ghost sm" style="justify-content:flex-start;text-align:left" onclick="sendChat('${q.replace(/'/g, "\\'")}')">${esc(q)}</button>`).join("")}</div>
      </div>
    </div>
  `;
}

async function sendChat(text) {
  const inp = $("#chatInput");
  const msg = (text || (inp && inp.value) || "").trim();
  if (!msg) return;
  if (inp) inp.value = "";
  S.chat.push({ me: 1, t: msg });
  render();
  try {
    const res = await apiFetch("/api/assistant/chat", { method: "POST", json: { message: msg } });
    S.chat = res.messages;
    saveState();
    render();
  } catch (e) { toast(e.message || "Message failed"); }
}

async function clearAssistant() {
  try { await apiFetch("/api/assistant/history", { method: "DELETE" }); } catch {}
  S.chat = [];
  saveState();
  render();
}

// ------------------------------------------------------------- RECRUITER -----
async function ensureRecruiter(jobId) {
  if (!API_STATE.online || !getToken()) return;
  if (!API_STATE.recJobs && !API_STATE.loading.has("recJobs")) {
    API_STATE.loading.add("recJobs");
    try {
      const res = await apiFetch("/api/recruiter/jobs");
      API_STATE.recJobs = res.jobs;
      if (!UI.recJob && res.jobs.length) UI.recJob = res.jobs[0].id;
      render();
    } catch {}
    finally { API_STATE.loading.delete("recJobs"); }
    return;
  }
  const target = jobId || UI.recJob;
  if (target && !API_STATE.recData[target] && !API_STATE.loading.has("rec_" + target)) {
    API_STATE.loading.add("rec_" + target);
    try {
      API_STATE.recData[target] = await apiFetch(`/api/recruiter/jobs/${target}/candidates`);
      render();
    } catch {}
    finally { API_STATE.loading.delete("rec_" + target); }
  }
}

function pRecruiter() {
  if (!S.user || !["recruiter", "admin"].includes(S.role)) {
    return `<div class="card empty-state"><h3>Recruiter Access Required</h3><p class="small muted">Sign in as a recruiter or open the Recruiter Demo.</p><button class="btn" onclick="demoLogin('recruiter','recruiter')">Open Recruiter Demo</button></div>`;
  }
  ensureRecruiter(UI.recJob);
  const jobs = API_STATE.recJobs || [];
  if (!jobs.length) return `<div class="card empty-state"><div class="spinner"></div>Loading recruiter workspace…</div>`;
  if (!UI.recJob || !jobs.some(j => j.id === UI.recJob)) UI.recJob = jobs[0].id;
  const curJob = jobs.find(j => j.id === UI.recJob);
  const rd = API_STATE.recData[curJob.id];
  const RSTAT = ["New", "Shortlisted", "Interview", "Offer", "Rejected"];

  const jobSelect = `
    <div class="field" style="min-width:300px;margin:0">
      <label>Active Requisition</label>
      <select onchange="UI.recJob=this.value;UI.recCompareIds=[];API_STATE.recCompare=null;render()">
        ${jobs.map(j => `<option value="${j.id}" ${j.id === curJob.id ? "selected" : ""}>${esc(j.title)} — ${esc(companyInfo(j).name)}${j.custom ? " (Custom)" : ""}</option>`).join("")}
      </select>
    </div>
  `;

  if (UI.recTab === "openings") {
    const customJobs = jobs.filter(j => j.custom);
    return `
      <div class="page-header"><div><h1>Job Openings</h1><p>Manage active requisitions, edit custom job postings, and inspect applicants.</p></div><button class="btn" onclick="UI.recEditingJob=null;go('post')">${icon("plus")} Create Job Posting</button></div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Title</th><th>Employer</th><th>Level</th><th>Experience</th><th>Skills</th><th>Actions</th></tr></thead>
          <tbody>
            ${jobs.slice(0, 40).map(j => `
              <tr>
                <td><b>${esc(j.title)}</b>${j.custom ? ` <span class="badge teal">Custom</span>` : ""}</td>
                <td class="small">${esc(companyInfo(j).name)}</td>
                <td class="small">${LEVELS[j.level]}</td>
                <td class="small">${j.minExp}+ yrs</td>
                <td><div class="chips">${j.skills.slice(0, 4).map(s => `<span class="chip">${esc(s)}</span>`).join("")}</div></td>
                <td class="row" style="gap:6px">
                  <button class="btn soft sm" onclick="UI.recJob='${j.id}';UI.recTab='ranking';render()">Rankings</button>
                  ${j.custom ? `<button class="btn ghost sm" onclick="editRecJob('${j.id}')">Edit</button><button class="btn ghost sm" onclick="delRecJob('${j.id}')">Delete</button>` : ""}
                </td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
      ${!customJobs.length ? `<p class="tiny muted" style="margin-top:10px">Tip: create a custom job posting to unlock inline editing and deletion.</p>` : ""}
    `;
  }

  if (UI.recTab === "compare") {
    const cands = rd ? rd.candidates : [];
    const selected = cands.filter(c => UI.recCompareIds.includes(c.profile.id));
    return `
      <div class="page-header"><div><h1>Side-by-Side Resume Comparison</h1><p>Select 2 to 4 candidates from Candidate Ranking to compare qualifications and skill coverage.</p></div>${jobSelect}</div>
      ${selected.length < 2 ? `
        <div class="card empty-state">
          <h3>Select candidates to compare</h3>
          <p class="small muted">Currently selected: ${selected.length}. Pick 2–4 candidates below or from Candidate Ranking.</p>
          <div class="row" style="justify-content:center;margin-top:12px">
            ${cands.slice(0, 4).map(c => `<button class="btn sm ${UI.recCompareIds.includes(c.profile.id) ? "" : "ghost"}" onclick="toggleCompare(${c.profile.id})">${esc(c.profile.name)} (${c.evaluation.score}%)</button>`).join("")}
          </div>
        </div>
      ` : `
        <div class="table-wrap">
          <table>
            <thead><tr><th>Dimension</th>${selected.map(c => `<th>${esc(c.profile.name)}</th>`).join("")}</tr></thead>
            <tbody>
              <tr><td><b>Overall Match</b></td>${selected.map(c => `<td><b style="color:${scoreColor(c.evaluation.score)}">${c.evaluation.score}%</b></td>`).join("")}</tr>
              <tr><td><b>Semantic Similarity</b></td>${selected.map(c => `<td class="mono-num">${c.evaluation.semanticScore}%</td>`).join("")}</tr>
              <tr><td><b>Experience</b></td>${selected.map(c => `<td>${c.profile.years} yrs (${LEVELS[candLevel(c.profile)]})</td>`).join("")}</tr>
              <tr><td><b>Degrees</b></td>${selected.map(c => `<td class="small">${c.profile.degrees.map(d => (DEG[d] || { name: d }).name).join(", ") || "—"}</td>`).join("")}</tr>
              <tr><td><b>Matched & Missing Skills</b></td>${selected.map(c => `<td>${chipsFor(c.evaluation.sm.detail)}</td>`).join("")}</tr>
              <tr><td><b>Pipeline Status</b></td>${selected.map(c => `<td><span class="badge teal">${esc(c.status)}</span></td>`).join("")}</tr>
            </tbody>
          </table>
        </div>
      `}
    `;
  }

  // Overview or Ranking view
  if (!rd) return `<div class="page-header"><div><h1>Recruiter Dashboard</h1></div>${jobSelect}</div><div class="card empty-state"><div class="spinner"></div>Ranking candidates…</div>`;
  return `
    <div class="page-header">
      <div><h1>${UI.recTab === "overview" ? "Recruitment Overview" : "Candidate Ranking"}</h1><p>${esc(curJob.title)} · ${esc(companyInfo(curJob).name)} · ${LEVELS[curJob.level]}</p></div>
      <div class="row">${jobSelect}<button class="btn" onclick="UI.recEditingJob=null;go('post')">${icon("plus")} Post Job</button></div>
    </div>
    <div class="grid g4" style="margin-bottom:18px">
      <div class="stat-tile"><div class="stat-label">Total Applicants ${icon("users")}</div><div class="stat-val">${rd.stats.total}</div></div>
      <div class="stat-tile"><div class="stat-label">Average Match Score ${icon("percent")}</div><div class="stat-val">${rd.stats.avgScore}%</div></div>
      <div class="stat-tile"><div class="stat-label">Shortlisted / Active ${icon("check-circle")}</div><div class="stat-val">${rd.stats.shortlisted}</div></div>
      <div class="stat-tile"><div class="stat-label">Est. Screening Time Saved ${icon("clock")}</div><div class="stat-val">${rd.stats.timeSavedMinutes} min</div></div>
    </div>
    <div class="card" style="margin-bottom:14px">
      <div class="row" style="justify-content:space-between">
        <div class="chips">${curJob.skills.map(s => `<span class="chip brand">${esc(s)}</span>`).join("")}</div>
        <div class="row">
          <button class="btn ghost sm" onclick="UI.recTab='compare';render()">Compare Selected (${UI.recCompareIds.length})</button>
          <button class="btn sm" onclick="autoShortlist('${curJob.id}')">${icon("zap")} Auto-Shortlist Top Matches</button>
        </div>
      </div>
    </div>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Compare</th><th>#</th><th>Candidate</th><th>Match</th><th>Experience</th><th>Skill Fit</th><th>Status</th><th>Profile</th></tr></thead>
        <tbody>
          ${rd.candidates.map((item, idx) => {
            const p = item.profile, ev = item.evaluation;
            const checked = UI.recCompareIds.includes(p.id);
            return `
              <tr>
                <td><input type="checkbox" ${checked ? "checked" : ""} onchange="toggleCompare(${p.id})"></td>
                <td class="mono-num"><b>${idx + 1}</b></td>
                <td><b>${esc(p.name)}</b><div class="tiny muted">${esc(p.email)}</div></td>
                <td style="min-width:110px"><b style="color:${scoreColor(ev.score)}">${ev.score}%</b><div class="bar-track" style="margin-top:4px"><div class="bar-fill" style="width:${ev.score}%"></div></div></td>
                <td class="small">${p.years} yrs</td>
                <td style="min-width:220px">${chipsFor(ev.sm.detail)}</td>
                <td><select class="input" style="padding:5px 8px" onchange="setRecStatus('${curJob.id}',${p.id},this.value)">${RSTAT.map(s => `<option ${s === item.status ? "selected" : ""}>${s}</option>`).join("")}</select></td>
                <td><button class="btn ghost sm" onclick="inspectCandidate(${p.id},'${curJob.id}')">Inspect</button></td>
              </tr>
            `;
          }).join("")}
        </tbody>
      </table>
    </div>
  `;
}

function toggleCompare(pid) {
  if (UI.recCompareIds.includes(pid)) UI.recCompareIds = UI.recCompareIds.filter(x => x !== pid);
  else if (UI.recCompareIds.length < 4) UI.recCompareIds.push(pid);
  else toast("Select up to 4 candidates for comparison.");
  render();
}

function inspectCandidate(pid, jobId) {
  const rd = API_STATE.recData[jobId];
  const item = rd?.candidates.find(c => c.profile.id === pid);
  if (!item) return;
  const p = item.profile;
  openModal(`
    <div class="row" style="justify-content:space-between;margin-bottom:12px">
      <div><h3 style="margin:0">${esc(p.name)}</h3><div class="small muted">${esc(p.email)} · ${esc(p.phone || "No phone")}</div></div>
      <button class="btn ghost icon-only" onclick="closeModal()">${icon("x")}</button>
    </div>
    <div class="grid g3" style="margin-bottom:14px">
      <div class="stat-tile"><div class="stat-label">Match</div><div class="stat-val">${item.evaluation.score}%</div></div>
      <div class="stat-tile"><div class="stat-label">Experience</div><div class="stat-val">${p.years} yrs</div></div>
      <div class="stat-tile"><div class="stat-label">Status</div><div class="stat-val" style="font-size:16px">${esc(item.status)}</div></div>
    </div>
    <div class="small" style="margin-bottom:8px"><b>Degrees:</b> ${p.degrees.map(d => (DEG[d] || { name: d }).name).join(", ") || "—"}</div>
    <div class="chips" style="margin-bottom:12px">${p.skills.map(s => `<span class="chip">${esc(s)}</span>`).join("")}</div>
    <div class="field"><label>Resume Extract</label><textarea class="resume-box" readonly style="min-height:160px">${esc(p.resume_text)}</textarea></div>
  `, true);
}

async function autoShortlist(jobId) {
  try {
    const res = await apiFetch(`/api/recruiter/jobs/${jobId}/auto-shortlist`, { method: "POST" });
    delete API_STATE.recData[jobId];
    toast(res.shortlistedCount ? `Auto-shortlisted ${res.shortlistedCount} candidate(s)` : "No new candidates ≥60% to shortlist");
    render();
  } catch (e) { toast(e.message || "Auto-shortlist failed"); }
}

async function setRecStatus(jobId, pid, status) {
  try {
    await apiFetch(`/api/recruiter/jobs/${jobId}/candidates/${pid}/status`, { method: "PATCH", json: { status } });
    delete API_STATE.recData[jobId];
    toast(`Candidate status updated to ${status}`);
    render();
  } catch (e) { toast(e.message || "Failed to update status"); }
}

function editRecJob(jobId) {
  const job = (API_STATE.recJobs || []).find(j => j.id === jobId);
  if (!job) return;
  UI.recEditingJob = job;
  go("post");
}

async function delRecJob(jobId) {
  if (!confirm("Delete this custom job posting?")) return;
  try {
    await apiFetch(`/api/jobs/private/${jobId}`, { method: "DELETE" });
    API_STATE.recJobs = null;
    delete API_STATE.recData[jobId];
    await refreshPublicCatalog();
    toast("Job posting deleted");
    render();
  } catch (e) { toast(e.message || "Delete failed"); }
}

function pPost() {
  const ed = UI.recEditingJob;
  return `
    <div class="page-header"><div><h1>${ed ? "Edit Job Posting" : "Create Job Posting"}</h1><p>Publish openings immediately into the candidate matcher and Career Directory.</p></div></div>
    <div class="card" style="max-width:820px">
      <div class="row">
        <div class="field"><label>Job Title</label><input id="pj_t" value="${esc(ed ? ed.title : "")}" placeholder="e.g. FastAPI Backend Engineer"></div>
        <div class="field"><label>Company Name</label><input id="pj_c" value="${esc(ed ? ed.companyName : "")}" placeholder="e.g. Acme Systems"></div>
      </div>
      <div class="row">
        <div class="field"><label>Department</label><input id="pj_d" value="${esc(ed ? ed.dept : "Software")}"></div>
        <div class="field"><label>Location</label><input id="pj_l" value="${esc(ed ? ed.location : "Bengaluru")}"></div>
      </div>
      <div class="row">
        <div class="field"><label>Seniority Level</label><select id="pj_lv">${LEVELS.map((l, i) => `<option value="${i}" ${(ed ? ed.level : 1) === i ? "selected" : ""}>${l}</option>`).join("")}</select></div>
        <div class="field"><label>Min Experience (Yrs)</label><input id="pj_x" type="number" min="0" step="0.5" value="${ed ? ed.minExp : 0}"></div>
        <div class="field"><label>Salary Min (LPA)</label><input id="pj_s1" type="number" value="${ed ? ed.salary[0] : 6}"></div>
        <div class="field"><label>Salary Max (LPA)</label><input id="pj_s2" type="number" value="${ed ? ed.salary[1] : 14}"></div>
      </div>
      <div class="field"><label>Required Skills (comma separated)</label><input id="pj_sk" value="${esc(ed ? ed.skills.join(", ") : "")}" placeholder="python, fastapi, sql, docker"></div>
      <div class="field"><label>Preferred Degrees</label><select id="pj_deg" multiple size="6">${allDegrees().map(d => `<option value="${d.id}" ${(ed ? ed.degrees : DG.CS).includes(d.id) ? "selected" : ""}>${esc(d.name)}</option>`).join("")}</select></div>
      <div class="field"><label>Job Description</label><textarea id="pj_desc" rows="4" placeholder="Responsibilities and requirements…">${esc(ed ? ed.desc : "")}</textarea></div>
      <div class="row">
        <button class="btn" onclick="saveRecJob()">${ed ? "Save Changes" : "Publish Job & Rank Candidates"}</button>
        ${ed ? `<button class="btn ghost" onclick="UI.recEditingJob=null;go('recruiter')">Cancel</button>` : ""}
      </div>
    </div>
  `;
}

async function saveRecJob() {
  const v = id => ($("#" + id)?.value || "").trim();
  if (!v("pj_t") || !v("pj_c") || !v("pj_sk")) return toast("Title, company, and skills are required.");
  const payload = {
    title: v("pj_t"), companyName: v("pj_c"), dept: v("pj_d") || "General", location: v("pj_l") || "India",
    level: +v("pj_lv"), minExp: +v("pj_x") || 0, salary: [+v("pj_s1") || 0, +v("pj_s2") || 0],
    skills: v("pj_sk").split(",").map(s => s.trim()).filter(Boolean),
    degrees: [...$("#pj_deg").selectedOptions].map(o => o.value),
    desc: v("pj_desc"),
  };
  try {
    const ed = UI.recEditingJob;
    const res = ed
      ? await apiFetch(`/api/jobs/private/${ed.id}`, { method: "PUT", json: payload })
      : await apiFetch("/api/jobs/private", { method: "POST", json: payload });
    UI.recEditingJob = null;
    API_STATE.recJobs = null;
    invalidateCaches();
    await refreshPublicCatalog();
    UI.recJob = res.job.id;
    UI.recTab = "ranking";
    toast(ed ? "Job posting updated" : "Job posting published");
    go("recruiter");
  } catch (e) { toast(e.message || "Failed to save job"); }
}

// ------------------------------------------------------------- ADMIN ---------
async function ensureAdminData() {
  if (!API_STATE.online || !getToken()) return;
  const tab = UI.adminTab;
  const load = async (key, path, prop) => {
    if (API_STATE[prop] || API_STATE.loading.has(key)) return;
    API_STATE.loading.add(key);
    try {
      const r = await apiFetch(path);
      API_STATE[prop] = r;
      render();
    } catch {}
    finally { API_STATE.loading.delete(key); }
  };
  await load("adm_stats", "/api/admin/stats", "adminStats");
  if (tab === "users") await load("adm_users", "/api/admin/users", "adminUsers");
  if (tab === "private") await load("adm_priv", "/api/admin/jobs/private", "adminPrivJobs");
  if (tab === "degrees") await load("adm_deg", "/api/admin/degrees", "adminDegrees");
  if (tab === "skills") await load("adm_sk", "/api/admin/skills", "adminSkills");
  if (tab === "rules") await load("adm_rules", "/api/admin/rules", "adminRules");
  if (tab === "sources") await load("adm_src", "/api/admin/sources", "adminSources");
}

function pAdmin() {
  if (!S.user || S.role !== "admin") {
    return `<div class="card empty-state"><h3>Administrator Access Required</h3><p class="small muted">Sign in as Admin to access governance controls.</p><button class="btn" onclick="demoLogin('admin','admin')">Open Admin Demo</button></div>`;
  }
  ensureAdminData();
  const st = API_STATE.adminStats;
  const tab = UI.adminTab;

  if (tab === "stats") {
    return `
      <div class="page-header"><div><h1>Platform Statistics</h1><p>System-wide governance metrics across users, job catalogues, and data sources.</p></div></div>
      ${!st ? `<div class="card empty-state"><div class="spinner"></div>Loading statistics…</div>` : `
        <div class="grid g3">
          <div class="stat-tile"><div class="stat-label">Registered Users ${icon("users")}</div><div class="stat-val">${st.users}</div></div>
          <div class="stat-tile"><div class="stat-label">Candidate Profiles ${icon("user-check")}</div><div class="stat-val">${st.candidates}</div></div>
          <div class="stat-tile"><div class="stat-label">Private Jobs ${icon("building-2")}</div><div class="stat-val">${st.privateJobs}</div><div class="stat-sub">${st.customJobs} recruiter-posted</div></div>
          <div class="stat-tile"><div class="stat-label">Govt Notifications ${icon("landmark")}</div><div class="stat-val">${st.govtJobs}</div></div>
          <div class="stat-tile"><div class="stat-label">Degrees & Skills ${icon("layers")}</div><div class="stat-val">${st.degrees} / ${st.skills}</div></div>
          <div class="stat-tile"><div class="stat-label">Tracked Applications ${icon("briefcase")}</div><div class="stat-val">${st.applications}</div></div>
        </div>
      `}
    `;
  }

  if (tab === "users") {
    const users = API_STATE.adminUsers?.users || [];
    return `
      <div class="page-header"><div><h1>User Management</h1><p>Manage registered user roles and account activation status.</p></div></div>
      <div class="table-wrap"><table><thead><tr><th>ID</th><th>Name</th><th>Email</th><th>Role</th><th>Status</th><th></th></tr></thead><tbody>
        ${users.map(u => `
          <tr>
            <td class="mono-num">${u.id}</td><td><b>${esc(u.name)}</b></td><td class="small">${esc(u.email)}</td>
            <td><select class="input" style="padding:4px 8px" onchange="admUpdateUser(${u.id},{role:this.value})">${["candidate", "recruiter", "admin"].map(r => `<option ${r === u.role ? "selected" : ""}>${r}</option>`).join("")}</select></td>
            <td><span class="badge ${u.is_active ? "direct" : "not-eligible"}">${u.is_active ? "Active" : "Suspended"}</span></td>
            <td><button class="btn ghost sm" onclick="admUpdateUser(${u.id},{is_active:${!u.is_active}})">${u.is_active ? "Deactivate" : "Activate"}</button></td>
          </tr>
        `).join("") || `<tr><td colspan="6" class="muted small">Loading users…</td></tr>`}
      </tbody></table></div>
    `;
  }

  if (tab === "private") {
    const jobs = API_STATE.adminPrivJobs?.jobs || [];
    return `
      <div class="page-header"><div><h1>Private Job Management</h1><p>Audit and moderate seeded and recruiter-posted private openings.</p></div></div>
      <div class="table-wrap"><table><thead><tr><th>Title</th><th>Employer</th><th>Dept</th><th>Level</th><th>Type</th><th></th></tr></thead><tbody>
        ${jobs.slice(0, 60).map(j => `<tr><td><b>${esc(j.title)}</b></td><td class="small">${esc(j.companyName)}</td><td class="small">${esc(j.dept)}</td><td class="small">${LEVELS[j.level]}</td><td>${j.custom ? `<span class="badge teal">Custom</span>` : `<span class="badge info">Catalog</span>`}</td><td><button class="btn ghost sm" onclick="admDelPriv('${j.id}')">Delete</button></td></tr>`).join("")}
      </tbody></table></div>
    `;
  }

  if (tab === "govt") {
    return `
      <div class="page-header"><div><h1>Government Recruitment Management</h1><p>Add, update, or remove official notifications and eligibility criteria.</p></div><button class="btn ghost" onclick="resetGovDefaults()">Reset Defaults</button></div>
      <details class="card" style="margin-bottom:16px">
        <summary style="cursor:pointer;font-weight:600">${icon("plus")} Add Government Notification</summary>
        <div class="row" style="margin-top:12px"><div class="field"><label>Recruitment Name</label><input id="ga_n"></div><div class="field"><label>Organisation</label><input id="ga_o"></div><div class="field"><label>Sector</label><input id="ga_sec" value="Central Govt"></div></div>
        <div class="field"><label>Posts (comma separated)</label><input id="ga_p"></div>
        <div class="row"><div class="field"><label>Min Qualification</label><select id="ga_q"><option value="1">10th</option><option value="2">12th</option><option value="2.5">Diploma</option><option value="3" selected>Graduate</option><option value="4">Postgraduate</option></select></div><div class="field"><label>Age Min</label><input id="ga_a1" type="number" value="18"></div><div class="field"><label>Age Max</label><input id="ga_a2" type="number" value="30"></div><div class="field"><label>Relaxation</label><select id="ga_r"><option value="1">Yes</option><option value="0">No</option></select></div></div>
        <div class="row"><div class="field"><label>Skills (comma separated)</label><input id="ga_s" value="quantitative aptitude, reasoning, english, general awareness"></div><div class="field"><label>Pay</label><input id="ga_pay" value="Level 4"></div><div class="field"><label>Vacancies</label><input id="ga_v" type="number" value="100"></div></div>
        <button class="btn" onclick="addGov()">Save Notification</button>
      </details>
      <div class="table-wrap"><table><thead><tr><th>Notification</th><th>Qualification</th><th>Age Range</th><th>Vacancies</th><th></th></tr></thead><tbody>
        ${S.govt.map(g => `<tr><td><b>${esc(g.name)}</b><div class="tiny muted">${esc(g.org)}</div></td><td class="small">${esc(g.qual.text)}</td><td class="row" style="gap:4px"><input class="input" type="number" style="width:66px;padding:4px 6px" value="${g.age[0]}" onchange="updGov('${g.id}',0,this.value)"> – <input class="input" type="number" style="width:66px;padding:4px 6px" value="${g.age[1]}" onchange="updGov('${g.id}',1,this.value)"></td><td class="mono-num">${Number(g.vac).toLocaleString("en-IN")}</td><td><button class="btn ghost sm" onclick="removeGov('${g.id}')">Remove</button></td></tr>`).join("")}
      </tbody></table></div>
    `;
  }

  if (tab === "degrees") {
    const degs = API_STATE.adminDegrees?.degrees || [];
    return `
      <div class="page-header"><div><h1>Degree & Qualification Management</h1><p>Manage degrees and their Career Directory category buckets.</p></div></div>
      <div class="card" style="margin-bottom:16px">
        <div class="row"><div class="field"><label>Degree ID</label><input id="ad_id" placeholder="e.g. bsc_biotech"></div><div class="field"><label>Display Name</label><input id="ad_name" placeholder="B.Sc Biotechnology"></div><div class="field"><label>Level</label><input id="ad_lv" type="number" step="0.5" value="3"></div><div class="field"><label>Bucket</label><select id="ad_b"><option value="sslc">SSLC</option><option value="plus2_sci">Plus Two Sci</option><option value="plus2_com">Plus Two Com</option><option value="plus2_hum">Plus Two Hum</option><option value="iti">ITI</option><option value="diploma">Diploma</option><option value="ug" selected>UG</option><option value="pg">PG</option><option value="phd">PhD</option></select></div></div>
        <button class="btn sm" onclick="admAddDegree()">Add Degree</button>
      </div>
      <div class="table-wrap"><table><thead><tr><th>ID</th><th>Name</th><th>Group</th><th>Bucket</th><th>Level</th><th></th></tr></thead><tbody>
        ${degs.map(d => `<tr><td class="small"><code>${esc(d.id)}</code></td><td><b>${esc(d.name)}</b></td><td class="small">${esc(d.group)}</td><td><span class="badge info">${esc(d.categoryBucket)}</span></td><td class="mono-num">${d.level}</td><td><button class="btn ghost sm" onclick="admDelDegree('${d.id}')">Remove</button></td></tr>`).join("")}
      </tbody></table></div>
    `;
  }

  if (tab === "skills") {
    const skills = API_STATE.adminSkills?.skills || [];
    return `
      <div class="page-header"><div><h1>Skill Catalogue Management</h1><p>Manage canonical skills and NLP extraction synonyms (${skills.length} total).</p></div></div>
      <div class="card" style="margin-bottom:16px">
        <div class="row"><div class="field"><label>Canonical Skill</label><input id="as_id" placeholder="e.g. graphql"></div><div class="field" style="flex:2"><label>Synonyms (comma separated)</label><input id="as_syn" placeholder="graphql, apollo graphql"></div><div class="field"><label>Category</label><input id="as_cat" value="Technical"></div></div>
        <button class="btn sm" onclick="admAddSkill()">Add Skill</button>
      </div>
      <div class="table-wrap"><table><thead><tr><th>Skill</th><th>Synonyms</th><th>Category</th><th></th></tr></thead><tbody>
        ${skills.slice(0, 80).map(s => `<tr><td><b>${esc(s.id)}</b></td><td class="small muted">${esc(s.synonyms.join(", "))}</td><td class="small">${esc(s.category)}</td><td><button class="btn ghost sm" onclick="admDelSkill('${esc(s.id)}')">Delete</button></td></tr>`).join("")}
      </tbody></table></div>
    `;
  }

  if (tab === "rules") {
    const rules = API_STATE.adminRules?.rules || [];
    return `
      <div class="page-header"><div><h1>Job Eligibility Rules</h1><p>Inspect and configure age relaxation, seniority thresholds, and matching weights.</p></div></div>
      ${rules.map(r => `
        <div class="card" style="margin-bottom:12px">
          <h3 style="margin-bottom:4px">${esc(r.name)}</h3>
          <p class="small muted" style="margin-top:0">${esc(r.description)}</p>
          <textarea class="input" id="rl_${r.ruleKey}" rows="3" style="width:100%;font-family:monospace">${esc(JSON.stringify(r.value))}</textarea>
          <button class="btn sm" style="margin-top:10px" onclick="admSaveRule('${r.ruleKey}')">Save Rule</button>
        </div>
      `).join("")}
    `;
  }

  const sources = API_STATE.adminSources?.sources || [];
  return `
    <div class="page-header"><div><h1>Data Source Management</h1><p>Maintain official public and enterprise recruitment data sources.</p></div></div>
    <div class="card" style="margin-bottom:16px">
      <div class="row"><div class="field"><label>Source Name</label><input id="ds_n" placeholder="e.g. State PSC Portal"></div><div class="field"><label>Sector</label><input id="ds_s" value="Government"></div><div class="field"><label>URL</label><input id="ds_u" placeholder="https://..."></div></div>
      <button class="btn sm" onclick="admAddSource()">Add Data Source</button>
    </div>
    <div class="table-wrap"><table><thead><tr><th>Source</th><th>Sector</th><th>Sync Mode</th><th>Status</th><th></th></tr></thead><tbody>
      ${sources.map(s => `<tr><td><b>${esc(s.name)}</b><div class="tiny muted">${esc(s.url)}</div></td><td class="small">${esc(s.sector)}</td><td class="small">${esc(s.syncMode)}</td><td><span class="badge direct">${esc(s.status)}</span></td><td><button class="btn ghost sm" onclick="admDelSource('${s.id}')">Remove</button></td></tr>`).join("")}
    </tbody></table></div>
  `;
}

async function admUpdateUser(uid, patch) {
  try {
    await apiFetch(`/api/admin/users/${uid}`, { method: "PATCH", json: patch });
    API_STATE.adminUsers = null;
    toast("User updated");
    render();
  } catch (e) { toast(e.message || "Update failed"); }
}
async function admDelPriv(id) {
  if (!confirm("Delete this private job from the catalogue?")) return;
  try {
    await apiFetch(`/api/jobs/private/${id}`, { method: "DELETE" });
    API_STATE.adminPrivJobs = null; API_STATE.adminStats = null;
    await refreshPublicCatalog();
    toast("Private job removed");
    render();
  } catch (e) { toast(e.message || "Delete failed"); }
}
async function addGov() {
  const v = id => ($("#" + id)?.value || "").trim();
  if (!v("ga_n") || !v("ga_o")) return toast("Name and organisation are required.");
  const min = +v("ga_q"), labels = { 1: "10th pass", 2: "12th pass", 2.5: "Diploma", 3: "Any graduate", 4: "Postgraduate" };
  try {
    const res = await apiFetch("/api/admin/govt", { method: "POST", json: { name: v("ga_n"), org: v("ga_o"), posts: v("ga_p").split(",").map(s => s.trim()).filter(Boolean), sector: v("ga_sec") || "Govt", qual: { min, text: labels[min] }, age: [+v("ga_a1"), +v("ga_a2")], noRelax: v("ga_r") === "0", skills: v("ga_s").split(",").map(s => s.trim()).filter(Boolean), pay: v("ga_pay"), vac: +v("ga_v") || 0 } });
    S.govt.unshift(res.govtJob); API_STATE.adminStats = null; invalidateCaches(); saveState(); toast("Notification added"); render();
  } catch (e) { toast(e.message || "Failed"); }
}
async function updGov(id, idx, val) {
  const g = S.govt.find(x => x.id === id);
  if (!g) return;
  g.age[idx] = +val;
  try { await apiFetch(`/api/admin/govt/${id}`, { method: "PUT", json: { age: g.age } }); invalidateCaches(); saveState(); toast("Age limit saved"); } catch (e) { toast(e.message || "Failed"); }
}
async function removeGov(id) {
  if (!confirm("Remove this government notification?")) return;
  try { await apiFetch(`/api/admin/govt/${id}`, { method: "DELETE" }); S.govt = S.govt.filter(x => x.id !== id); API_STATE.adminStats = null; invalidateCaches(); saveState(); toast("Removed"); render(); } catch (e) { toast(e.message || "Failed"); }
}
async function resetGovDefaults() {
  if (!confirm("Reset government notifications to defaults?")) return;
  try { const res = await apiFetch("/api/admin/govt/reset", { method: "POST" }); S.govt = res.jobs; API_STATE.adminStats = null; invalidateCaches(); saveState(); toast("Reset complete"); render(); } catch (e) { toast(e.message || "Failed"); }
}
async function admAddDegree() {
  const id = ($("#ad_id")?.value || "").trim(), name = ($("#ad_name")?.value || "").trim();
  if (!id || !name) return toast("Degree ID and name required.");
  try { await apiFetch("/api/admin/degrees", { method: "POST", json: { id, name, level: +($("#ad_lv")?.value || 3), group: "Custom", categoryBucket: $("#ad_b")?.value || "ug" } }); API_STATE.adminDegrees = null; API_STATE.adminStats = null; await refreshPublicCatalog(); toast("Degree added"); render(); } catch (e) { toast(e.message || "Failed"); }
}
async function admDelDegree(id) {
  try { await apiFetch(`/api/admin/degrees/${id}`, { method: "DELETE" }); API_STATE.adminDegrees = null; API_STATE.adminStats = null; await refreshPublicCatalog(); toast("Degree removed"); render(); } catch (e) { toast(e.message || "Failed"); }
}
async function admAddSkill() {
  const id = ($("#as_id")?.value || "").trim();
  if (!id) return toast("Skill name required.");
  const syns = ($("#as_syn")?.value || "").split(",").map(s => s.trim()).filter(Boolean);
  try { await apiFetch("/api/admin/skills", { method: "POST", json: { id, synonyms: syns, category: $("#as_cat")?.value || "Technical" } }); API_STATE.adminSkills = null; API_STATE.adminStats = null; toast("Skill added"); render(); } catch (e) { toast(e.message || "Failed"); }
}
async function admDelSkill(id) {
  try { await apiFetch(`/api/admin/skills/${encodeURIComponent(id)}`, { method: "DELETE" }); API_STATE.adminSkills = null; API_STATE.adminStats = null; toast("Skill deleted"); render(); } catch (e) { toast(e.message || "Failed"); }
}
async function admSaveRule(key) {
  try {
    const parsed = JSON.parse($("#rl_" + key).value);
    await apiFetch(`/api/admin/rules/${key}`, { method: "PUT", json: { value: parsed } });
    API_STATE.adminRules = null;
    toast("Rule saved");
    render();
  } catch (e) { toast("Invalid JSON or save error: " + (e.message || "")); }
}
async function admAddSource() {
  const name = ($("#ds_n")?.value || "").trim();
  if (!name) return toast("Source name required.");
  try { await apiFetch("/api/admin/sources", { method: "POST", json: { name, sector: $("#ds_s")?.value || "Government", url: $("#ds_u")?.value || "" } }); API_STATE.adminSources = null; API_STATE.adminStats = null; toast("Data source added"); render(); } catch (e) { toast(e.message || "Failed"); }
}
async function admDelSource(id) {
  try { await apiFetch(`/api/admin/sources/${id}`, { method: "DELETE" }); API_STATE.adminSources = null; API_STATE.adminStats = null; toast("Source removed"); render(); } catch (e) { toast(e.message || "Failed"); }
}

// ------------------------------------------------------------- SETTINGS ------
function pSettings() {
  if (!S.user) return `<div class="card empty-state"><h3>Sign in to manage account settings</h3><button class="btn" onclick="openAuthModal('login')">Sign In</button></div>`;
  const st = S.settings;
  return `
    <div class="page-header"><div><h1>Account & Platform Settings</h1><p>Manage profile credentials, theme appearance, notifications, and privacy preferences.</p></div><button class="btn danger sm" onclick="logoutUser()">${icon("log-out")} Sign Out</button></div>
    <div class="grid g2">
      <div class="card">
        <h3 style="margin-bottom:12px">Account Information</h3>
        <div class="field"><label>Full Name</label><input id="set_name" value="${esc(S.user.name)}"></div>
        <div class="field"><label>Email Address</label><input id="set_email" type="email" value="${esc(S.user.email)}"></div>
        <button class="btn sm" onclick="saveAccountInfo()">Save Account</button>

        <h3 style="margin:22px 0 12px">Password Management</h3>
        <div class="field"><label>Current Password</label><input id="set_curp" type="password"></div>
        <div class="field"><label>New Password</label><input id="set_newp" type="password" placeholder="Minimum 6 characters"></div>
        <button class="btn ghost sm" onclick="updatePassword()">Change Password</button>
      </div>

      <div class="card">
        <h3 style="margin-bottom:12px">Appearance & Theme</h3>
        <div class="row" style="margin-bottom:18px">
          <button class="btn sm ${st.theme === "light" ? "" : "ghost"}" onclick="setThemePref('light')">${icon("sun")} Light Theme</button>
          <button class="btn sm ${st.theme === "dark" ? "" : "ghost"}" onclick="setThemePref('dark')">${icon("moon")} Dark Navy Theme</button>
        </div>

        <h3 style="margin-bottom:10px">Notification Preferences</h3>
        <label class="row small" style="margin-bottom:8px"><input type="checkbox" ${st.email_notifications ? "checked" : ""} onchange="saveSettingsPref({email_notifications:this.checked})"> Email digest notifications</label>
        <label class="row small" style="margin-bottom:8px"><input type="checkbox" ${st.job_alerts ? "checked" : ""} onchange="saveSettingsPref({job_alerts:this.checked})"> New matching job alerts</label>
        <label class="row small" style="margin-bottom:16px"><input type="checkbox" ${st.application_updates ? "checked" : ""} onchange="saveSettingsPref({application_updates:this.checked})"> Recruiter status update alerts</label>

        <h3 style="margin-bottom:10px">Privacy Settings</h3>
        <label class="row small" style="margin-bottom:8px"><input type="checkbox" ${st.profile_visible ? "checked" : ""} onchange="saveSettingsPref({profile_visible:this.checked})"> Allow profile visibility in recruiter searches</label>
        <label class="row small" style="margin-bottom:16px"><input type="checkbox" ${st.allow_recruiter_contact ? "checked" : ""} onchange="saveSettingsPref({allow_recruiter_contact:this.checked})"> Allow shortlisted contact from verified recruiters</label>

        <div style="border-top:1px solid var(--line);padding-top:12px">
          <div class="tiny muted" style="margin-bottom:8px;font-weight:600">SWITCH DEMO WORKSPACE ROLE</div>
          <div class="row">
            <button class="btn soft sm" onclick="demoLogin('candidate','overview')">Candidate</button>
            <button class="btn soft sm" onclick="demoLogin('recruiter','recruiter')">Recruiter</button>
            <button class="btn soft sm" onclick="demoLogin('admin','admin')">Admin</button>
          </div>
        </div>
      </div>
    </div>
  `;
}

async function saveAccountInfo() {
  const name = ($("#set_name")?.value || "").trim();
  const email = ($("#set_email")?.value || "").trim();
  try {
    const res = await apiFetch("/api/auth/account", { method: "PUT", json: { name, email } });
    S.user = res.user;
    saveState();
    toast("Account updated");
    render();
  } catch (e) { toast(e.message || "Could not update account"); }
}

async function updatePassword() {
  const current_password = $("#set_curp")?.value || "";
  const new_password = $("#set_newp")?.value || "";
  if (!current_password || new_password.length < 6) return toast("Enter current password and 6+ char new password.");
  try {
    await apiFetch("/api/auth/change-password", { method: "POST", json: { current_password, new_password } });
    $("#set_curp").value = ""; $("#set_newp").value = "";
    toast("Password updated");
  } catch (e) { toast(e.message || "Password change failed"); }
}

async function setThemePref(theme) {
  applyTheme(theme);
  await saveSettingsPref({ theme });
  render();
}

async function saveSettingsPref(patch) {
  S.settings = Object.assign({}, S.settings, patch);
  saveState();
  if (API_STATE.online && getToken()) {
    try {
      const res = await apiFetch("/api/settings", { method: "PUT", json: patch });
      S.settings = res.settings;
      saveState();
      toast("Preferences saved");
    } catch (e) { toast(e.message || "Failed to save settings"); }
  }
}

// ------------------------------------------------------------- ROUTER --------
const ROUTES = {
  home: pHome,
  overview: pOverview,
  profile: pProfile,
  analyze: pAnalyze,
  matches: pMatches,
  directory: pDirectory,
  private: pPrivateJobs,
  government: pGovernmentJobs,
  degrees: pDegrees,
  skills: pSkillGaps,
  roadmap: pRoadmap,
  tracker: pTracker,
  assistant: pAssistant,
  recruiter: pRecruiter,
  post: pPost,
  admin: pAdmin,
  settings: pSettings,
};

const WORKSPACE_ONLY = new Set(["overview", "profile", "analyze", "matches", "skills", "roadmap", "tracker", "assistant", "recruiter", "post", "admin", "settings"]);

function render() {
  const r = currentRoute();
  renderTopbar();
  const pageFn = ROUTES[r] || pHome;
  const content = pageFn();
  if (r === "home") {
    $("#root").innerHTML = content;
  } else if (S.user || WORKSPACE_ONLY.has(r)) {
    $("#root").innerHTML = renderWorkspaceShell(content);
  } else {
    $("#root").innerHTML = `<div class="container" style="padding:28px 24px 56px">${content}</div>`;
  }
  refreshIcons();
  if (r === "assistant") {
    const msgs = $("#chatMsgs");
    if (msgs) msgs.scrollTop = msgs.scrollHeight;
  }
}

window.addEventListener("hashchange", () => { render(); window.scrollTo(0, 0); });
render();
initApp();
