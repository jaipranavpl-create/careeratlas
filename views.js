// ============================================================================
// CareerAtlas — Workspace views: candidate, career directory, private and
// government jobs, skill gaps, ATS, roadmap, applications, AI assistant,
// recruiter, admin, settings — plus the router and render loop.
// ============================================================================

const ANIM = { fresh: false };
function markFresh() { ANIM.fresh = true; }

function pageHeader(kicker, title, text, actions = "") {
  return `
    <div class="page-header">
      <div>
        ${kicker ? `<span class="eyebrow-text page-kicker">${esc(kicker)}</span>` : ""}
        <h1>${title}</h1>
        ${text ? `<p>${text}</p>` : ""}
      </div>
      ${actions ? `<div class="row">${actions}</div>` : ""}
    </div>`;
}

function statTile(label, iconName, value, sub = "", opts = {}) {
  const num = typeof value === "number" && isFinite(value);
  const valHtml = num
    ? `<span data-count="${value}" ${opts.suffix ? `data-suffix="${esc(opts.suffix)}"` : ""}>${fmtNum(value)}${opts.suffix || ""}</span>`
    : esc(value);
  return `<div class="stat-tile fx-spot ${opts.feature ? "feature" : ""}">
    <div class="stat-label">${esc(label)} ${icon(iconName)}</div>
    <div class="stat-val">${valHtml}</div>
    ${sub ? `<div class="stat-sub">${sub}</div>` : ""}
    ${opts.bar !== undefined ? `<div class="bar-track" style="margin-top:12px"><div class="bar-fill ${opts.bar >= 80 ? "good" : ""}" style="width:${opts.bar}%"></div></div>` : ""}
  </div>`;
}

function fact(iconName, k, v) {
  return `<div class="job-fact"><div class="k">${icon(iconName)} ${esc(k)}</div><div class="v">${v}</div></div>`;
}

function appFor(jobId) { return S.apps.find(a => a.jobId === jobId); }
function appStatusText(jobId, kind) {
  const a = appFor(jobId);
  if (!a) return `<span class="muted">${kind === "govt" ? "Not tracked" : "Not applied"}</span>`;
  return `<span class="badge accent">${esc(a.status)}</span>`;
}
function degreeNames(ids, n = 2, studying = []) {
  const names = (ids || []).map(d => (DEG[d] || { name: d }).name + ((studying || []).includes(d) ? " (studying)" : ""));
  if (!names.length) return "Any relevant qualification";
  return esc(names.slice(0, n).join(", ")) + (names.length > n ? ` +${names.length - n} more` : "");
}

// ------------------------------------------------------------- DATA LOADERS --
const matchesKey = () => JSON.stringify([S.profile.skills, S.profile.degrees, S.profile.pursuing, S.profile.years, S.profile.age, S.profile.category, S.profile.pwd, S.govt.length, allPrivate().length]);
async function ensureMatches() {
  if (!API_STATE.online || !S.profile || !getToken()) return;
  const key = matchesKey();
  if (API_STATE.matches && API_STATE.matchesKey === key) return;
  await loadInto("matches", key, () => apiFetch("/api/matches"), res => {
    if (!S.profile || matchesKey() !== key) return; // the profile was edited meanwhile: ask again
    API_STATE.matches = res;
    if (res.profile) S.profile = res.profile;
    // key the cache on the profile actually in use (the server may return a normalised one)
    API_STATE.matchesKey = matchesKey();
  });
}

async function ensureDirectory() {
  if (!API_STATE.online) return;
  const d = UI.dir;
  const key = JSON.stringify([d.category, d.degreeId, d.sector, d.q, S.profile ? S.profile.skills : [], S.profile ? S.profile.degrees : [], S.profile ? S.profile.age : null, S.govt.length, allPrivate().length]);
  if (API_STATE.directory && API_STATE.directoryKey === key) return;
  const params = new URLSearchParams({ category: d.category, degree_id: d.degreeId, sector: d.sector, q: d.q });
  await loadInto("directory", key, () => apiFetch("/api/directory?" + params.toString()), res => {
    API_STATE.directory = res;
    API_STATE.directoryKey = key;
  });
}

// The role the ATS report is scored against, the same on every page: the one picked on the Resume
// page, otherwise the best match that has a keyword list. "" while the matches are still loading.
function atsTargetRole() {
  if (UI.atsRole) return UI.atsRole;
  const R = API_STATE.matches;
  if (!R) return API_STATE.online && !API_STATE.errors.matches ? "" : ROLES[0].t;
  const best = R.fit.concat(R.stretch).find(r => ROLES.some(x => x.t === r.job.title));
  return best ? best.job.title : ROLES[0].t;
}
// The loaded report, only if it belongs to this text and role
const atsFor = (text, role) => role && API_STATE.ats && API_STATE.atsKey === text + "||" + role ? API_STATE.ats : null;

async function ensureAts(text, role) {
  if (!API_STATE.online || !text) return;
  const key = text + "||" + (role || "");
  if (API_STATE.ats && API_STATE.atsKey === key) return;
  await loadInto("ats", key, () => apiFetch("/api/ats/check", { method: "POST", json: { text, role } }), res => {
    API_STATE.ats = res;
    API_STATE.atsKey = key;
  });
}

function needProfileCard(title = "Upload a resume to personalise this page") {
  return emptyBlock(
    title,
    "Upload a PDF or DOCX resume — or try a sample profile — to unlock match percentages, ATS scoring, skill gaps and personalised roadmaps.",
    "file-up",
    `<button class="btn" onclick="go('analyze')">${icon("upload")} Upload resume</button>
     <button class="btn ghost" onclick="loadSample('fresher',true)">Fresher sample</button>
     <button class="btn ghost" onclick="loadSample('mid',true)">Mid-level sample</button>`
  );
}

function signInCard(title, text, role = "candidate", route = "overview") {
  return emptyBlock(title, text, "log-in",
    `<button class="btn" onclick="openAuthModal('login')">Sign in</button>
     ${demoEnabled() ? `<button class="btn ghost" onclick="demoLogin('${role}','${route}')">Open ${esc(cap(role))} demo</button>` : `<button class="btn ghost" onclick="openAuthModal('register')">Create account</button>`}`);
}

// ------------------------------------------------------------- CANDIDATE -----
function pOverview() {
  if (!S.user) {
    return pageHeader("Candidate", "Your career dashboard", "") +
      signInCard("Sign in to open your dashboard", "Sign in, or open the candidate demo, to keep your resume, matches and applications in one place.");
  }
  const firstName = esc((S.user.name || "").split(" ")[0]);
  if (!S.profile) {
    return pageHeader("Candidate dashboard", `Welcome, <em class="accent-word">${firstName}</em>.`, "Start by uploading your resume — everything else builds on it.") + needProfileCard();
  }
  ensureMatches();
  const R = API_STATE.matches;
  const atsRole = atsTargetRole();
  if (atsRole) ensureAts(S.text, atsRole);
  const atsReport = atsFor(S.text, atsRole);
  const atsScore = atsReport ? atsReport.score : null;
  const comp = profileCompletion(S.profile);

  const missingSet = new Set();
  if (R) R.fit.slice(0, 6).forEach(r => r.sm.detail.filter(d => d.st === "miss").forEach(d => missingSet.add(d.s)));

  return `
    ${pageHeader("Candidate dashboard", `Good to see you, <em class="accent-word">${firstName}</em>.`, "Your profile readiness, matches, skill gaps and applications at a glance.",
      `<button class="btn ghost" onclick="go('directory')">${icon("compass")} Explore careers</button>
       <button class="btn" onclick="go('analyze')">${icon("upload")} Update resume</button>`)}

    ${R ? dashHero(R, comp, atsScore) : ""}
    ${R ? `
    <div class="grid g4" style="margin-bottom:18px" data-stagger>
      ${statTile("Profile completion", "user-check", comp, comp >= 80 ? "Looking complete" : "Add details in Profile", { suffix: "%", bar: comp, feature: true })}
      ${statTile("ATS score", "file-check", atsScore !== null ? atsScore : API_STATE.errors.ats ? "—" : "…", atsScore === null ? (API_STATE.errors.ats ? "Not available right now" : "Checking your resume…") : `${atsScore >= 80 ? "ATS ready" : "Review suggestions"} · for ${esc(atsRole)}`, atsScore !== null ? { suffix: "%" } : {})}
      ${statTile("Private roles that fit", "building-2", shownMatches(R.fit).length, `${fmtNum(shownMatches(R.stretch).length)} next-level stretch roles`)}
      ${statTile("Eligible government jobs", "landmark", R.govOk.length, (n => n ? `${n} also need an exam score, marks or fitness` : "Checked for qualification & age")(R.govOk.filter(r => r.status === "CONDITIONAL").length))}
    </div>
    ${dashInsights(R)}` : `<div style="margin-bottom:18px">${loadError("matches", "your matches") || loadingBlock("Computing your matches…", "tiles", 4)}</div>`}
    ${dashQualPath()}

    <div class="grid g2" style="margin-bottom:18px" data-stagger>
      <div class="card">
        <div class="card-header"><h3 class="card-title">Your skills · ${S.profile.skills.length}</h3><button class="btn ghost sm" onclick="go('profile')">Edit</button></div>
        <div class="chips">${S.profile.skills.slice(0, 18).map(s => `<span class="chip have">✓ ${esc(s)}</span>`).join("") || `<span class="small muted">No skills extracted yet.</span>`}</div>
      </div>
      <div class="card">
        <div class="card-header"><h3 class="card-title">Priority skills to add · ${missingSet.size}</h3><button class="btn ghost sm" onclick="go('skills')">Skill gap report</button></div>
        <div class="chips">${[...missingSet].slice(0, 14).map(s => `<span class="chip miss">✕ ${esc(s)}</span>`).join("") || `<span class="small muted">${R ? "Strong coverage across your top matches." : API_STATE.errors.matches ? "Not available right now." : "Waiting for matches…"}</span>`}</div>
      </div>
    </div>

    <div class="grid g2" data-stagger>
      <div class="card">
        <div class="card-header"><h3 class="card-title">Recommended for you</h3><button class="btn ghost sm" onclick="go('matches')">All matches</button></div>
        ${!R ? (API_STATE.errors.matches ? `<p class="small muted">Not available right now.</p>` : skeleton("list", 3)) : `
          <div class="preview-list">
            ${R.fit.slice(0, 4).map(r => `
              <div class="preview-row">
                <div class="row" style="flex-wrap:nowrap;min-width:0;gap:14px">${scoreRing(r.score, 46)}<div style="min-width:0"><div class="pr-title">${esc(r.job.title)}</div><div class="tiny muted">${esc(companyInfo(r.job).name)} · Private · sample record</div></div></div>
                <button class="btn soft sm" onclick="UI.matchTab='private';go('matches')">Open</button>
              </div>`).join("")}
            ${R.govOk.slice(0, 2).map(r => `
              <div class="preview-row">
                <div class="row" style="flex-wrap:nowrap;min-width:0;gap:14px">${scoreRing(r.score, 46)}<div style="min-width:0"><div class="pr-title">${esc(r.g.name)}</div><div class="tiny muted">${esc(r.g.org)} · Government</div></div></div>
                <button class="btn soft sm" onclick="UI.matchTab='govt';go('matches')">Open</button>
              </div>`).join("")}
            ${!R.fit.length && !R.govOk.length ? `<p class="small muted">No matches yet — add more skills to your profile.</p>` : ""}
          </div>`}
      </div>
      <div class="card">
        <div class="card-header"><h3 class="card-title">Recent applications · ${S.apps.length}</h3><button class="btn ghost sm" onclick="go('tracker')">Tracker</button></div>
        ${S.apps.length ? `
          <div class="preview-list">
            ${S.apps.slice(0, 5).map(a => `
              <div class="preview-row">
                <div style="min-width:0"><div class="pr-title">${esc(a.title)}</div><div class="tiny muted">${esc(a.company)} · ${esc(a.date)}</div></div>
                <span class="badge accent">${esc(a.status)}</span>
              </div>`).join("")}
          </div>` : `<p class="small muted" style="margin:0">No applications yet. Apply from your matches or the career directory.</p>`}
      </div>
    </div>
  `;
}

function pProfile() {
  const head = pageHeader("Profile", "Your professional profile", "Keep qualifications, age, category and skills accurate — they drive private matching and government eligibility.",
    S.profile ? `<button class="btn ghost" onclick="go('analyze')">${icon("upload")} Re-upload resume</button>` : "");
  if (!S.user) return head + signInCard("Sign in to manage your profile", "Your profile is created from your resume once you're signed in.");
  if (!S.profile) return head + needProfileCard();
  const p = S.profile;
  return `
    ${head}
    <div class="grid g2" data-stagger>
      <div class="card">
        <div class="row" style="flex-wrap:nowrap;gap:14px;margin-bottom:20px">
          <span class="avatar" style="width:52px;height:52px;font-size:16px;background:var(--forest);color:var(--lime)">${esc(initials(p.name))}</span>
          <div><h3 style="margin:0">${esc(p.name || "Candidate")}</h3><div class="small muted">Detected seniority: <b>${esc(LEVELS[candLevel(p)])}</b></div></div>
        </div>
        <div class="row">
          <div class="field"><label for="pf_name">Full name</label><input id="pf_name" value="${esc(p.name)}" onchange="updateProfileField('name',this.value)"></div>
          <div class="field"><label for="pf_email">Email</label><input id="pf_email" type="email" value="${esc(p.email)}" onchange="updateProfileField('email',this.value)"></div>
        </div>
        <div class="row">
          <div class="field"><label for="pf_phone">Phone</label><input id="pf_phone" value="${esc(p.phone)}" onchange="updateProfileField('phone',this.value)"></div>
          <div class="field"><label for="pf_years">Experience (years)</label><input id="pf_years" type="number" step="any" min="0" max="60" value="${p.years}" onchange="updateProfileField('years',+this.value||0)"></div>
        </div>
        <div class="row">
          <div class="field"><label for="pf_age">Age</label><input id="pf_age" type="number" min="14" max="80" value="${p.age ?? ""}" placeholder="For govt eligibility" onchange="updateProfileField('age',this.value===''?null:+this.value)"></div>
          <div class="field"><label for="pf_cat">Reservation category</label>
            <select id="pf_cat" onchange="updateProfileField('category',this.value)">
              ${["General", "EWS", "OBC", "SC", "ST"].map(c => `<option ${c === p.category ? "selected" : ""}>${c}</option>`).join("")}
            </select>
          </div>
          <div class="field"><label for="pf_pwd">PwBD status</label>
            <select id="pf_pwd" onchange="updateProfileField('pwd',this.value==='Yes')">
              <option ${!p.pwd ? "selected" : ""}>No</option>
              <option ${p.pwd ? "selected" : ""}>Yes</option>
            </select>
          </div>
        </div>
        <p class="tiny muted" style="margin:0">Age, category and PwBD status are used only for government age-relaxation checks.</p>
      </div>

      <div class="card">
        <h3 class="card-title" style="margin-bottom:16px">Qualifications & skills</h3>
        <div class="field">
          <label for="pf_deg">Degrees & qualifications</label>
          <div class="chips" style="margin-bottom:10px">
            ${p.degrees.map(d => `<span class="chip brand">${esc((DEG[d] || { name: d }).name)} <button class="link-btn" aria-label="${esc((DEG[d] || { name: d }).name)}: ${isStudying(d) ? "studying, change to finished" : "finished, change to studying"}" onclick="toggleStudying('${jsq(d)}')">${isStudying(d) ? "studying" : "finished"}</button> <button class="chip-rm" aria-label="Remove ${esc((DEG[d] || { name: d }).name)}" onclick="rmDeg('${jsq(d)}')">×</button></span>`).join("") || `<span class="small muted">None detected</span>`}
          </div>
          <select id="pf_deg" onchange="addDeg(this.value);this.value=''">
            <option value="">+ Add a degree or qualification…</option>
            ${allDegrees().map(d => `<option value="${esc(d.id)}">${esc(d.name)}</option>`).join("")}
          </select>
          ${p.degrees.length ? `<span class="hint">Click “finished” or “studying” to change it. A course you are still studying does not count for posts that need the finished qualification.</span>` : ""}
        </div>
        <div class="field" style="margin-top:18px">
          <label for="pf_skill">Skills · ${p.skills.length}</label>
          <div class="chips" style="margin-bottom:10px">
            ${p.skills.map(s => `<span class="chip">${esc(s)} <button class="chip-rm" aria-label="Remove ${esc(s)}" onclick="rmSkill('${jsq(s)}')">×</button></span>`).join("")}
          </div>
          <input id="pf_skill" placeholder="Type a skill and press Enter…" onkeydown="if(event.key==='Enter'){addSkill(this.value);this.value=''}">
        </div>
      </div>
    </div>
    <div class="grid g2" style="margin-top:18px" data-stagger>
      ${parsedDetailsCard(p)}
      <div class="card">
        <h3 class="card-title" style="margin-bottom:6px">AI resume review</h3>
        <p class="small muted" style="margin:0 0 14px">Strengths, weaknesses, rewrite suggestions and ATS tips. Numbers you did not write are replaced with placeholders, so nothing is invented.</p>
        ${aiPanel("resume_review", "Review my resume")}
      </div>
    </div>
  `;
}

function parsedDetailsCard(p) {
  const d = p.details || {};
  const exp = d.experience || [];
  const certs = d.certifications || [];
  const ym = s => s === "present" ? "Present" : (s ? new Date(s + "-01").toLocaleDateString(undefined, { month: "short", year: "numeric" }) : "");
  return `<div class="card">
    <h3 class="card-title" style="margin-bottom:6px">Detected experience & certifications</h3>
    <p class="small muted" style="margin:0 0 14px">Extracted from your resume${d.yearsSource === "employment-dates" ? " — total experience is calculated from these dates" : ""}. Edit your resume and re-upload if something is wrong.</p>
    ${exp.length ? `<ul style="margin:0 0 14px;padding:0;list-style:none">${exp.map(e => `
      <li style="padding:8px 0;border-bottom:1px solid var(--line)">
        <div style="font-weight:600">${esc(e.title || "Role not detected")}</div>
        <div class="small muted">${esc(e.company || "Employer not detected")} · ${esc(ym(e.start))} – ${esc(ym(e.end))} · ${fmtNum(Math.round(e.durationMonths / 12 * 10) / 10)} yrs</div>
      </li>`).join("")}</ul>` : `<p class="small muted">No dated employment entries were found.</p>`}
    ${certs.length ? `<div class="eyebrow-text" style="margin:6px 0 8px">Certifications</div><div class="chips">${certs.map(c => `<span class="chip">${esc(c)}</span>`).join("")}</div>` : ""}
  </div>`;
}

// ---------------------------------------------------------------- AI ----------
// One panel per feature+argument. States: idle -> loading -> result | error (with code-specific action).
API_STATE.ai = API_STATE.ai || {};
function aiKey(feature, arg) { return feature + "|" + (arg || ""); }

function aiPanel(feature, label, arg = "") {
  const st = API_STATE.ai[aiKey(feature, arg)];
  const btn = `<button class="btn sm" onclick="runAi('${feature}','${jsq(arg)}')">${icon("sparkles")} ${esc(label)}</button>`;
  if (!st) return btn;
  if (st.loading) return loadingBlock("Asking the AI assistant…", "list", 2);
  if (st.error) {
    const action = st.code === "consent_required"
      ? `<button class="btn soft sm" onclick="go('settings')">${icon("shield-check")} Review AI consent in Settings</button>`
      : st.code === "not_configured" ? "" : btn;
    return `<div class="notice" style="margin-bottom:10px">${icon("info")}<span>${esc(st.error)}</span></div>${action}`;
  }
  const r = st.data.result;
  const list = (title, items) => items && items.length ? `<div class="eyebrow-text" style="margin:12px 0 6px">${title}</div><ul class="small" style="margin:0;padding-left:18px">${items.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : "";
  let body = "";
  if (feature === "resume_review") {
    body = `<p style="margin:0 0 6px">${esc(r.summary)}</p>${list("Strengths", r.strengths)}${list("Weaknesses", r.weaknesses)}
      ${r.improvements.length ? `<div class="eyebrow-text" style="margin:12px 0 6px">Suggested rewrites</div>${r.improvements.map(i => `
        <div style="padding:8px 0;border-bottom:1px solid var(--line)"><div class="small"><b>${esc(i.section || "Resume")}:</b> ${esc(i.issue)}</div>
        ${i.original ? `<div class="tiny muted" style="margin-top:4px">Before: ${esc(i.original)}</div>` : ""}
        <div class="small" style="margin-top:4px">After: ${esc(i.suggested)}</div></div>`).join("")}` : ""}
      ${list("ATS suggestions", r.ats_suggestions)}
      ${st.data.guardedNumbers ? `<p class="tiny muted" style="margin-top:8px">${st.data.guardedNumbers} suggested number(s) you did not write were replaced with [X] — fill in your real figures.</p>` : ""}`;
  } else if (feature === "skill_gap_roadmap") {
    body = `${r.phases.map((ph, i) => `<div style="padding:8px 0;border-bottom:1px solid var(--line)"><div style="font-weight:600">${i + 1}. ${esc(ph.title)} <span class="tiny muted">· ${ph.weeks} wk</span></div>${list("Goals", ph.goals)}${list("Resources", ph.resources)}</div>`).join("")}
      ${r.notes ? `<p class="tiny muted" style="margin-top:8px">${esc(r.notes)}</p>` : ""}`;
  } else if (feature === "interview_prep") {
    body = `${list("Technical questions", r.technical_questions)}${list("Behavioural questions", r.behavioural_questions)}${list("Topics to revise", r.topics_to_revise)}${list("Questions to ask them", r.questions_to_ask)}`;
  } else if (feature === "match_explanation") {
    body = `<p style="margin:0">${esc(r.headline)}</p>${list("Why it fits", r.why_it_fits)}${list("Gaps", r.gaps)}${list("Next steps", r.next_steps)}`;
  }
  return `${body}<p class="tiny muted" style="margin-top:12px">${esc(st.data.disclaimer)} · ${esc(st.data.provider)}</p>
    <button class="btn ghost sm" style="margin-top:6px" onclick="runAi('${feature}','${jsq(arg)}')">${icon("refresh-cw")} Regenerate</button>`;
}

async function runAi(feature, arg = "") {
  const key = aiKey(feature, arg);
  if (!API_STATE.online || !getToken()) { toast("Sign in and connect to the server to use AI features"); return; }
  const path = { resume_review: "/api/ai/resume-review", skill_gap_roadmap: "/api/ai/skill-gap-roadmap", interview_prep: "/api/ai/interview-prep", match_explanation: "/api/ai/match-explanation" }[feature];
  API_STATE.ai[key] = { loading: true };
  render();
  try {
    const data = await apiFetch(path, { method: "POST", json: feature === "resume_review" ? undefined : { role: arg } });
    API_STATE.ai[key] = { data };
  } catch (e) {
    API_STATE.ai[key] = { error: e.message || "AI request failed", code: e.code || "" };
  }
  markFresh();
  render();
}

async function setAiConsent(on, el) {
  if (on && !confirm("Turn on AI assistance?\n\nWhen you use an AI feature, CareerAtlas sends a redacted copy of your resume and profile (skills, qualifications, job titles, experience — without your name, email, phone, date of birth, age or category) to an external AI provider (Google Gemini; OpenAI as a backup if configured). Nothing is sent until you press an AI button. You can turn this off at any time.")) {
    if (el) el.checked = false;
    return;
  }
  API_STATE.ai = {};
  await saveSettingsPref({ ai_consent: on });
  render();
}

async function updateProfileField(field, val) {
  if (!S.profile) return;
  const previous = S.profile[field];
  S.profile[field] = val;
  invalidateCaches();
  saveState();
  if (API_STATE.online && getToken()) {
    try {
      const res = await apiFetch("/api/profile", { method: "PUT", json: { [field]: val } });
      S.profile = res.profile;
      invalidateCaches();
      saveState();
      toast("Profile updated");
    } catch (e) {
      if (S.profile) { S.profile[field] = previous; invalidateCaches(); saveState(); } // not saved: do not show it
      const el = document.activeElement;
      if (el && /^pf_/.test(el.id)) el.blur(); // render() keeps the text of a focused field
      toast(e.message || "Update failed", "error");
    }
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
const isStudying = id => !!S.profile && (S.profile.pursuing || []).includes(id);
function toggleStudying(id) {
  if (!S.profile) return;
  const now = S.profile.pursuing || [];
  updateProfileField("pursuing", isStudying(id) ? now.filter(d => d !== id) : now.concat([id]));
}
function rmDeg(id) {
  if (!S.profile) return;
  updateProfileField("degrees", S.profile.degrees.filter(d => d !== id));
}

function parsedSummary() {
  const p = S.profile;
  if (!p) return "";
  return `
    <div class="card" style="margin-bottom:22px">
      <div class="card-header">
        <div><span class="eyebrow-text">Resume analysis</span><h3 style="font-size:20px;margin-top:6px">What we extracted</h3></div>
        <div class="row"><button class="btn ghost sm" onclick="go('profile')">${icon("pencil")} Correct details</button><button class="btn sm" onclick="go('matches')">See matches ${icon("arrow-right", "icon-arrow")}</button></div>
      </div>
      <div class="job-facts" style="margin-top:0">
        ${fact("user-round", "Name", esc(p.name || "Not detected"))}
        ${fact("briefcase", "Experience", `${fmtNum(p.years)} yrs · ${esc(LEVELS[candLevel(p)])}`)}
        ${fact("graduation-cap", "Qualifications", degreeNames(p.degrees, 2, p.pursuing))}
        ${fact("calendar", "Age", p.age ? esc(p.age) : `<span class="muted">Not found — add in Profile</span>`)}
        ${fact("users", "Category", esc(p.category || "General"))}
        ${fact("text", "Resume length", `${fmtNum(p.words || 0)} words`)}
      </div>
      <div class="chips">${p.skills.map(s => `<span class="chip have">✓ ${esc(s)}</span>`).join("") || `<span class="small muted">No skills detected — paste more detail or add skills in Profile.</span>`}</div>
    </div>`;
}

function pAnalyze() {
  const atsBlock = S.profile ? renderAtsSection() : "";
  return `
    ${pageHeader("Resume", "Resume upload & analysis", "Upload a PDF, DOCX or TXT resume — or paste the text — for skill extraction, job matching and ATS checks.")}
    <div class="grid g2" style="margin-bottom:22px" data-stagger>
      <div>
        <label class="dropzone" id="dropzone" for="resumeFile"
          ondragover="event.preventDefault();this.classList.add('over')"
          ondragleave="this.classList.remove('over')"
          ondrop="event.preventDefault();this.classList.remove('over');handleResumeFile(event.dataTransfer.files[0])">
          <div class="drop-icon">${icon("upload-cloud", "icon-lg")}</div>
          <h3 style="margin-bottom:6px;font-size:19px">Drop your resume here</h3>
          <p class="small muted" style="margin:0">or click to choose a PDF, DOCX or TXT file</p>
          <input type="file" id="resumeFile" accept=".pdf,.docx,.txt" hidden onchange="handleResumeFile(this.files[0])">
        </label>
        <div class="card" style="margin-top:14px">
          <div class="card-header" style="margin-bottom:10px"><h3 class="card-title">Try a sample profile</h3><span class="example-tag">Sample data</span></div>
          <div class="grid" style="gap:8px">
            <button class="btn ghost" style="justify-content:flex-start" onclick="loadSample('fresher',true)">${icon("graduation-cap")} Fresher — B.Tech CSE, age 23, OBC</button>
            <button class="btn ghost" style="justify-content:flex-start" onclick="loadSample('mid',true)">${icon("bar-chart-2")} Mid-level — Data Scientist, 5 years</button>
            <button class="btn ghost" style="justify-content:flex-start" onclick="loadSample('senior',true)">${icon("briefcase")} Executive — COO, 22 years, MBA</button>
          </div>
        </div>
      </div>
      <div class="card">
        <div class="card-header" style="margin-bottom:10px"><h3 class="card-title"><label for="resumeInput">Resume text</label></h3><span class="tiny muted" id="fileLabel"></span></div>
        <textarea class="input resume-box" id="resumeInput" placeholder="Paste your full resume text here…">${esc(S.text)}</textarea>
        <p class="tiny muted" style="margin:10px 0 14px">Include date of birth or age and category (General / OBC / SC / ST / EWS) for accurate government eligibility checks.</p>
        <button class="btn" style="width:100%" onclick="submitResumeText()">${icon("cpu")} Analyse resume & compute matches</button>
      </div>
    </div>
    ${parsedSummary()}
    ${atsBlock}
  `;
}

async function handleResumeFile(file) {
  if (!file) return;
  if ($("#fileLabel")) $("#fileLabel").textContent = file.name;
  if (!S.user && API_STATE.online && !demoEnabled()) { openAuthModal("register"); toast("Create a free account to save and analyse your resume"); return; }
  if (!S.user && API_STATE.online) {
    await demoLogin("candidate", "analyze");
    if (!S.user) return; // demoLogin has shown the reason
  }
  try {
    toast("Parsing " + file.name + "…");
    const fd = new FormData();
    fd.append("file", file);
    const res = await apiFetch("/api/resumes/upload", { method: "POST", body: fd });
    S.text = res.text;
    S.profile = res.profile;
    S.chat = [];
    invalidateCaches();
    saveState();
    toast("Resume uploaded and parsed." + keptNote(res), "success");
    await ensureMatches();
    render();
  } catch (e) {
    toast(e.message || "Could not parse uploaded file", "error");
    const input = $("#resumeFile"); // let the same file be chosen again
    if (input) input.value = "";
    if ($("#fileLabel")) $("#fileLabel").textContent = "";
  }
}

// Corrections made on the Profile page survive a new upload: say which, so an old one is noticed
function keptNote(res) {
  const kept = res.keptEdits || [];
  return kept.length ? ` We kept your own entries for: ${kept.join(", ")}. Change them in Profile.` : "";
}

async function loadSample(key, run) {
  try {
    if (!S.user && API_STATE.online && !demoEnabled()) { openAuthModal("register"); return; }
    if (!S.user && API_STATE.online) {
      await startSession(await apiFetch("/api/auth/demo-login", { method: "POST", json: { role: "candidate" } }));
    }
    const load = q => apiFetch(`/api/resumes/sample/${key}${q}`, { method: "POST" });
    let res;
    try { res = await load(""); }
    catch (e) {
      if (e.status !== 409) throw e; // 409: this account already has a real resume
      if (!confirm("Replace your resume with this sample?\n\nYour saved resume text, skills, qualifications and everything you corrected in Profile will be lost.")) return;
      res = await load("?replace=true");
    }
    S.text = res.text;
    S.profile = res.profile;
    S.chat = [];
    invalidateCaches();
    saveState();
    toast("Sample resume analysed");
    if (run) go("matches");
    else render();
  } catch (e) {
    toast(e.status ? (e.message || "Failed to load sample") : "Server unreachable — could not load sample");
  }
}

async function submitResumeText() {
  const text = ($("#resumeInput")?.value || "").trim();
  if (text.length < 40) return toast("Please paste or upload at least 40 characters of resume text.");
  if (!S.user && API_STATE.online && !demoEnabled()) { openAuthModal("register"); toast("Create a free account to save and analyse your resume"); return; }
  try {
    if (!S.user && API_STATE.online) {
      await startSession(await apiFetch("/api/auth/demo-login", { method: "POST", json: { role: "candidate" } }));
    }
    const res = await apiFetch("/api/resumes/analyze", { method: "POST", json: { text } });
    S.text = res.text;
    S.profile = res.profile;
    S.chat = [];
    invalidateCaches();
    saveState();
    toast("Resume analysed successfully." + keptNote(res), "success");
    go("matches");
  } catch (e) {
    toast(e.message || "Analysis failed", "error");
  }
}

function renderAtsSection() {
  const roleTitles = [...new Set(ROLES.map(r => r.t))];
  ensureMatches(); // the best match is the default target role
  const role = atsTargetRole();
  if (role) ensureAts(S.text, role);
  const A = atsFor(S.text, role);
  if (!A && API_STATE.errors.ats) return loadError("ats", "the ATS report");
  if (!A) return `<div class="card">${loadingBlock("Running ATS compatibility analysis…", "list", 2)}</div>`;
  const imp = A.improved || { changes: [] };
  return `
    <div class="card">
      <div class="card-header">
        <div><span class="eyebrow-text">ATS checker</span><h3 style="font-size:20px;margin-top:6px">ATS compatibility & mistake report</h3><p class="small muted" style="margin:0">Formatting, action verbs, quantified impact, spelling and role keywords.</p></div>
        <div class="field" style="min-width:240px;margin:0">
          <label for="atsRole">Target role</label>
          <select id="atsRole" onchange="UI.atsRole=this.value;render()">${roleTitles.map(t => `<option ${t === role ? "selected" : ""}>${esc(t)}</option>`).join("")}</select>
          ${UI.atsRole ? "" : `<span class="hint">Your best match. Pick the job you are applying for.</span>`}
        </div>
      </div>
      <div class="split ats">
        <div class="card flat" style="text-align:center">
          <div class="eyebrow-text">ATS score</div>
          <div style="display:grid;place-items:center;margin:16px 0">${scoreRing(A.score, 128)}</div>
          <div class="small muted">${A.score >= 80 ? "Ready for most ATS systems" : A.score >= 60 ? "A few fixes recommended" : "Needs attention before applying"}</div>
          ${A.km ? `<div style="text-align:left;margin-top:16px"><div class="eyebrow-text" style="margin-bottom:8px">Role keywords</div>${chipsFor(A.km.detail)}</div>` : ""}
        </div>
        <div>
          ${A.checks.map(c => {
            const cls = c.ok === true ? "ok" : c.ok === "warn" ? "warn" : "bad";
            const sym = c.ok === true ? "✓" : c.ok === "warn" ? "!" : "✕";
            return `<div class="check-item"><div class="check-dot ${cls}" aria-hidden="true">${sym}</div><div><b class="small">${esc(c.t)}</b><div class="small muted">${esc(c.d)}</div></div></div>`;
          }).join("")}
        </div>
      </div>
      <div style="border-top:1px solid var(--line);margin-top:20px;padding-top:18px">
        <div class="card-header">
          <h3 class="card-title">Suggested improvements · ${imp.changes.length}</h3>
          <div class="row">
            ${imp.changes.length ? `<button class="btn sm" onclick="applyAtsFixes()">${icon("wand-2")} Apply fixes to resume</button>` : ""}
            <button class="btn ghost sm" onclick="navigator.clipboard.writeText(API_STATE.ats?.improved?.text||'').then(()=>toast('Improved text copied'),()=>toast('Could not copy to clipboard'))">${icon("copy")} Copy improved text</button>
          </div>
        </div>
        ${imp.changes.length ? imp.changes.map(c => `<div class="diff small"><div><del>${esc(c.from)}</del></div><div style="margin-top:4px"><ins>${esc(c.to)}</ins></div></div>`).join("") : `<p class="small muted">No automatic corrections needed.</p>`}
      </div>
    </div>
  `;
}

async function applyAtsFixes() {
  try {
    const role = UI.atsRole = atsTargetRole(); // keep comparing with the same role after the text changes
    const res = await apiFetch("/api/ats/apply-fixes", { method: "POST", json: { text: S.text, role } });
    S.text = res.text;
    S.profile = res.profile;
    invalidateCaches();
    API_STATE.ats = res.ats;
    API_STATE.atsKey = S.text + "||" + role;
    saveState();
    markFresh();
    toast(`Applied ${res.changes.length} improvements`);
    render();
  } catch (e) { toast(e.message || "Could not apply fixes", "error"); }
}

// ------------------------------------------------------------- JOB CARDS -----
function privateJobCard(j, opts = {}) {
  const c = companyInfo(j);
  const a = appFor(j.id);
  const r = opts.match;
  const miss = r ? r.sm.detail.filter(d => d.st === "miss").map(d => d.s) : [];
  return `
    <article class="job-card">
      <div class="monogram" style="background:${esc(c.color)}" aria-hidden="true">${esc(initials(c.name))}</div>
      <div style="min-width:0">
        <div class="job-tags" style="margin-bottom:8px">
          ${recordTag("private", j)}
          ${r ? `<span class="badge ${opts.stretch || r.score < 60 ? "conditional" : "direct"}"><span class="dot"></span>${opts.stretch ? "Next level" : r.score < 60 ? "Partial fit" : "Good fit"}</span>` : ""}
          <span class="badge info">${esc(LEVELS[j.level])}</span>
        </div>
        <h3>${esc(j.title)}</h3>
        <div class="job-employer">${esc(c.name)} · ${esc(j.dept)}${j.type ? " · " + esc(j.type) : ""}</div>
        <div class="job-facts">
          ${fact("map-pin", "Location", esc(j.location || "—"))}
          ${fact("graduation-cap", "Qualification", degreeNames(j.degrees, 1))}
          ${fact("briefcase", "Experience", j.minExp ? `${fmtNum(j.minExp)}+ yrs` : "Fresher")}
          ${fact("wallet", "Salary", esc(lpa(j.salary)))}
          ${fact("calendar-clock", "Deadline", j.deadline ? esc(j.deadline) : `<span class="muted">Not published</span>`)}
          ${fact("link", "Source", j.custom ? "Recruiter posting on CareerAtlas" : "CareerAtlas sample catalogue")}
          ${fact("activity", "Your status", appStatusText(j.id, "private"))}
        </div>
        ${opts.stretch && r ? `<div class="notice" style="margin-bottom:10px">${icon("info")}<span>Needs ${fmtNum(r.need)} yrs experience — your profile has ${fmtNum(r.y)} yrs.</span></div>` : ""}
        ${r ? chipsFor(r.sm.detail) : `<div class="chips">${(j.skills || []).slice(0, 6).map(s => `<span class="chip">${esc(s)}</span>`).join("")}</div>`}
        ${r ? `<div class="job-details">
          <div class="small"><b>Skill overlap</b> ${Math.round(r.sm.score * 100)}% · <b>Semantic similarity</b> ${r.semanticScore ?? "—"}% · <b>Degree fit</b> ${r.degOk ? "Preferred" : "Adjacent"}</div>
          ${miss.length ? `<div class="small muted" style="margin-top:6px">Skill gap: ${esc(miss.join(", "))}</div>` : ""}
          ${scoreBreakdown(r)}
          ${j.desc ? `<p class="small muted" style="margin:8px 0 0">${esc(j.desc)}</p>` : ""}
        </div>` : ""}
      </div>
      <div class="job-side">
        ${r ? scoreRing(r.score, 62) : ""}
        <div class="job-actions">
          <button class="btn sm" ${a ? "disabled" : ""} onclick="applyJob('private','${jsq(j.id)}',${r ? r.score : 0})">${a ? "Applied" : "Apply"}</button>
          ${r ? `<button class="btn ghost sm" aria-expanded="false" onclick="const c=this.closest('.job-card');c.classList.toggle('open');this.setAttribute('aria-expanded',c.classList.contains('open'))">Details</button>
          ${ROLES.some(x => x.t === j.title) ? `<button class="btn soft sm" onclick="UI.roadRole='${jsq(j.title)}';UI.roadTab='private';go('roadmap')">Roadmap</button>` : ""}` : ""}
        </div>
      </div>
    </article>`;
}

// Explainable score: per-component points from the backend (absent on older API responses)
function scoreBreakdown(r) {
  if (!r || !r.components) return "";
  const label = { skills: "Skills", semantic: "Semantic", degree: "Degree", experience: "Experience" };
  const parts = Object.keys(label).filter(k => r.components[k] && r.components[k].weight > 0)
    .map(k => `<span class="chip">${label[k]} <b class="mono-num">+${fmtNum(r.components[k].points)}</b></span>`);
  const pen = r.components.seniority && r.components.seniority.penalty;
  if (pen) parts.push(`<span class="chip">Seniority <b class="mono-num">${pen}</b></span>`);
  return `<div class="chips" style="margin-top:8px" aria-label="Score breakdown">${parts.join("")}</div>
    ${(r.explanation || []).length ? `<ul class="small muted" style="margin:6px 0 0;padding-left:18px">${r.explanation.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}`;
}

function govtJobCard(g, ev, opts = {}) {
  const a = appFor(g.id);
  const st = ev ? ev.status : "VERIFY"; // decided by the server, so every page says the same
  const maxAge = ev ? ev.maxAge : g.age[1];
  return `
    <article class="job-card">
      <div class="monogram govt" aria-hidden="true">${esc(initials(g.org))}</div>
      <div style="min-width:0">
        <div class="job-tags" style="margin-bottom:8px">${recordTag("govt", g)} ${eligBadge(st)} <span class="badge info">${esc(g.sector)}</span></div>
        <h3>${esc(g.name)}</h3>
        <div class="job-employer">${esc(g.org)}</div>
        <div class="chips" style="margin-top:10px">${(g.posts || []).slice(0, 5).map(p => `<span class="chip brand">${esc(p)}</span>`).join("")}</div>
        <div class="job-facts">
          ${fact("graduation-cap", "Qualification", esc(g.qual.text))}
          ${fact("cake", "Age limit", `${g.age[0]}–${maxAge} yrs${g.noRelax ? " · no relaxation" : ev && maxAge !== g.age[1] ? " · incl. relaxation" : ""}`)}
          ${fact("wallet", "Pay", esc(g.pay || "As per pay matrix"))}
          ${fact("users", "Vacancies", g.vac ? `${fmtNum(g.vac)} <span class="muted">(reference)</span>` : `<span class="muted">Not stated</span>`)}
          ${fact("calendar-clock", "Deadline", g.deadline ? esc(g.deadline) : `<span class="muted">See official notification</span>`)}
          ${fact("landmark", "Official source", esc(govtOfficialSource(g.org)))}
          ${fact("activity", "Your status", appStatusText(g.id, "govt"))}
        </div>
        ${ev && ev.eligible && (ev.conditions || []).length ? `<div class="notice" style="margin-bottom:10px">${icon("info")}<span>You meet the degree${ev.ageKnown ? " and age" : ""} rule. Also needed: ${esc(ev.conditions.join("; "))}.</span></div>` : ""}
        ${ev && !ev.eligible && ev.reasons ? `<div class="small" style="color:var(--danger)">${ev.reasons.map(esc).join("; ")}</div>` : ""}
        ${ev && ev.sm ? `<div class="job-details">${chipsFor(ev.sm.detail)}</div>` : ""}
      </div>
      <div class="job-side">
        ${ev && ev.eligible ? scoreRing(ev.score, 62) : ""}
        <div class="job-actions">
          <button class="btn sm" ${a ? "disabled" : ""} onclick="applyJob('govt','${jsq(g.id)}',${ev ? ev.score : 0})">${a ? "Tracking" : "Track"}</button>
          ${ev && ev.sm ? `<button class="btn ghost sm" onclick="this.closest('.job-card').classList.toggle('open')">Details</button>` : ""}
          ${opts.prep ? `<button class="btn soft sm" onclick="UI.roadGovt='${jsq(g.id)}';UI.roadTab='govt';go('roadmap')">Prep plan</button>` : ""}
        </div>
      </div>
    </article>`;
}

function pMatches() {
  const head = pageHeader("My jobs", "Your matches", "");
  if (!S.user) return head + signInCard("Sign in to see your matches", "Matches are computed from your resume against every private role and government pathway.");
  if (!S.profile) return head + needProfileCard();
  ensureMatches();
  const R = API_STATE.matches;
  if (!R) return head + (loadError("matches", "your matches") || loadingBlock("Computing semantic and eligibility matches…", "list", 4));

  const f = UI.matchFilter;
  const filt = list => list.filter(r => {
    const j = r.job, c = companyInfo(j);
    return (!f.q || (j.title + " " + c.name + " " + j.skills.join(" ")).toLowerCase().includes(f.q.toLowerCase())) &&
      (!f.dept || j.dept === f.dept) && (f.level === "" || j.level === +f.level) && r.score >= f.min;
  });
  const fit = filt(R.fit);
  const str = filt(R.stretch);
  const depts = [...new Set(allPrivate().map(j => j.dept))].sort();

  let bodyHtml = "";
  if (UI.matchTab === "private" || UI.matchTab === "stretch") {
    const list = UI.matchTab === "private" ? fit : str;
    bodyHtml = `
      <div class="filter-bar" role="search">
        <div class="search-input">${icon("search")}<input id="mf_q" class="input" aria-label="Search matches" placeholder="Search role, company, skill…" value="${esc(f.q)}" onchange="UI.matchFilter.q=this.value;render()"></div>
        <select id="mf_dept" class="input" aria-label="Department" onchange="UI.matchFilter.dept=this.value;render()"><option value="">All departments</option>${depts.map(d => `<option ${d === f.dept ? "selected" : ""}>${esc(d)}</option>`).join("")}</select>
        <select id="mf_lvl" class="input" aria-label="Seniority" onchange="UI.matchFilter.level=this.value;render()"><option value="">All seniority levels</option>${LEVELS.map((l, i) => `<option value="${i}" ${String(i) === f.level ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>
        <label class="small muted row" style="gap:8px;padding:0 8px" for="mf_min">Min ${f.min}% <input id="mf_min" type="range" min="0" max="90" step="5" value="${f.min}" onchange="UI.matchFilter.min=+this.value;render()"></label>
      </div>
      <div class="job-list" data-stagger>
        ${list.slice(0, UI.matchTab === "private" ? UI.matchLimit : 25).map(r => privateJobCard(r.job, { match: r, stretch: UI.matchTab === "stretch" })).join("") ||
          emptyBlock((UI.matchTab === "private" ? R.fit : R.stretch).length ? "No matches under these filters" : UI.matchTab === "private" ? "No matching roles yet" : "No stretch roles right now", (UI.matchTab === "private" ? R.fit : R.stretch).length ? "Try lowering the minimum score or clearing the search." : UI.matchTab === "private" ? "Add more skills and qualifications in Profile to widen your matches." : "Your current seniority already covers the roles in this catalogue.", "search-x")}
      </div>
      ${UI.matchTab === "private" && fit.length > UI.matchLimit ? `<div style="text-align:center;margin-top:16px"><button class="btn ghost" onclick="UI.matchLimit+=20;render()">Load more · ${fit.length - UI.matchLimit} left</button></div>` : ""}
    `;
  } else {
    bodyHtml = `
      <div class="job-list" data-stagger>
        ${R.govOk.map(r => govtJobCard(r.g, Object.assign({ eligible: true }, r), { prep: true })).join("") ||
          emptyBlock("No eligible government pathways yet", "Add your age and qualifications in Profile so eligibility can be checked.", "landmark", `<button class="btn" onclick="go('profile')">Open profile</button>`)}
      </div>
      ${R.govNo.length ? `<details class="card" style="margin-top:16px"><summary style="cursor:pointer;font-weight:600">Not eligible · ${R.govNo.length} notifications</summary>
        <div class="table-wrap bare" style="margin-top:12px"><table><thead><tr><th>Notification</th><th>Reason</th></tr></thead><tbody>
          ${R.govNo.map(r => `<tr><td><b>${esc(r.g.name)}</b><div class="tiny muted">${esc(r.g.org)}</div></td><td class="small" style="color:var(--danger)">${r.reasons.map(esc).join("; ")}</td></tr>`).join("")}
        </tbody></table></div>
      </details>` : ""}
    `;
  }

  return `
    ${pageHeader("My jobs", "Your matches", `Matched against ${S.profile.skills.length} skills and ${fmtNum(S.profile.years)} yrs experience`)}
    <div class="tabs" role="tablist">
      <button role="tab" aria-selected="${UI.matchTab === "private"}" class="${UI.matchTab === "private" ? "on" : ""}" onclick="UI.matchTab='private';render()">${icon("building-2")} Private · ${fit.length}</button>
      <button role="tab" aria-selected="${UI.matchTab === "govt"}" class="${UI.matchTab === "govt" ? "on" : ""}" onclick="UI.matchTab='govt';render()">${icon("landmark")} Government · ${R.govOk.length}</button>
      <button role="tab" aria-selected="${UI.matchTab === "stretch"}" class="${UI.matchTab === "stretch" ? "on" : ""}" onclick="UI.matchTab='stretch';render()">${icon("trending-up")} Next level · ${str.length}</button>
    </div>
    ${bodyHtml}
  `;
}

async function applyJob(kind, jobId, score) {
  if (!S.user) { openAuthModal("login"); return; }
  if (S.apps.some(a => a.jobId === jobId)) return toast("Already in your tracker");
  try {
    const res = await apiFetch("/api/applications", { method: "POST", json: { kind, jobId, score } });
    S.apps.unshift(res.application);
    saveState();
    toast(kind === "govt" ? "Added to your tracker" : "Application recorded in your tracker");
    render();
  } catch (e) {
    toast(e.message || "Could not apply", "error");
    if (e.status === 400 && !S.profile) go("analyze"); // a recruiter needs a profile to look at
  }
}

// ------------------------------------------------------------- DIRECTORY -----
function pDirectory() {
  const head = pageHeader("Explore", `Career <em class="accent-word">directory</em>`, "Every qualification level mapped to eligible job categories, designations, exams and official recruitment sources.",
    !S.profile ? `<button class="btn" onclick="buildMyProfile()">${icon("sparkles")} Match with my resume</button>` : "");
  if (API_STATE.booted && !API_STATE.online) return head + offlineBlock("The career directory");
  ensureDirectory();
  const res = API_STATE.directory;
  const d = UI.dir;
  const tiers = [{ id: "all", name: "All levels", icon: "layers" }].concat(QUAL_TIERS);
  const tierOn = t => t.id === "plus2" ? d.category.startsWith("plus2") : d.category === t.id;
  const degs = (res ? res.degrees : allDegrees()).filter(x => d.category === "all" || !x.categoryBucket || x.categoryBucket === d.category);
  const items = res ? res.items : [];
  const privN = items.filter(i => i.kind === "private").length;
  const govN = items.length - privN;
  const privById = Object.fromEntries(allPrivate().map(j => [j.id, j]));
  const setCat = id => `UI.dir.category='${id}';UI.dir.degreeId='';UI.dir.limit=30;render()`;

  return `
    ${head}
    <div class="tier-rail" role="tablist" aria-label="Qualification level">
      ${tiers.map((t, i) => `
        <button class="tier ${tierOn(t) ? "on" : ""}" role="tab" aria-selected="${tierOn(t)}" onclick="${setCat(t.id === "plus2" ? "plus2_sci" : t.id)}">
          ${icon(t.icon)}
          <span class="tier-step">${i === 0 ? "ALL" : "LEVEL " + i}</span>
          <span class="tier-name">${esc(t.name)}</span>
        </button>`).join("")}
    </div>
    ${d.category.startsWith("plus2") ? `
      <div class="tabs" role="tablist" aria-label="Plus Two stream">
        ${[["plus2_sci", "Science"], ["plus2_com", "Commerce"], ["plus2_hum", "Humanities"]].map(([id, l]) => `<button role="tab" aria-selected="${d.category === id}" class="${d.category === id ? "on" : ""}" onclick="${setCat(id)}">${l}</button>`).join("")}
      </div>` : ""}

    <div class="filter-bar" role="search">
      <div class="search-input">${icon("search")}<input id="dir_q" class="input" aria-label="Search the directory" placeholder="Search designation, specialisation, skill or exam…" value="${esc(d.q)}" onchange="UI.dir.q=this.value;render()"></div>
      <select id="dir_deg" class="input" aria-label="Specialisation" onchange="UI.dir.degreeId=this.value;render()">
        <option value="">All specialisations</option>
        ${degs.map(x => `<option value="${esc(x.id)}" ${x.id === d.degreeId ? "selected" : ""}>${esc(x.name)}</option>`).join("")}
      </select>
      <select id="dir_sec" class="input" aria-label="Sector" onchange="UI.dir.sector=this.value;render()">
        <option value="all" ${d.sector === "all" ? "selected" : ""}>Private + government</option>
        <option value="private" ${d.sector === "private" ? "selected" : ""}>Private sector</option>
        <option value="govt" ${d.sector === "govt" ? "selected" : ""}>Government sector</option>
      </select>
      ${d.category !== "all" || d.degreeId || d.sector !== "all" || d.q ? `<button class="btn text sm" onclick="UI.dir={category:'all',degreeId:'',sector:'all',q:'',limit:30};render()">${icon("rotate-ccw")} Reset</button>` : ""}
    </div>

    ${API_STATE.errors.directory ? loadError("directory", "the directory") :
    !res ? loadingBlock("Loading career pathways…", "list", 3) : `
      <div class="row" style="justify-content:space-between;margin-bottom:12px">
        <span class="small muted">Showing ${fmtNum(Math.min(items.length, d.limit))} of ${fmtNum(items.length)} pathways · ${fmtNum(privN)} private · ${fmtNum(govN)} government</span>
        <span class="tiny muted">${res.hasProfile ? "Eligibility checked against your profile" : "Sign in with a resume for personal eligibility"}</span>
      </div>
      <div class="job-list" data-stagger>
        ${items.slice(0, d.limit).map(item => {
          const pj = item.kind === "private" ? privById[item.id] : null;
          const recJob = item.kind === "govt" ? {} : (pj || {});
          return `
          <article class="career-card">
            <div class="career-head">
              <div style="min-width:0;flex:1">
                <div class="job-tags" style="margin-bottom:8px">
                  ${recordTag(item.kind, recJob)}
                  ${eligBadge(item.eligibilityStatus)}
                  <span class="badge ${item.kind === "govt" ? "accent" : "info"}">${esc(item.sector)}</span>
                </div>
                <h3>${esc(item.designation)}</h3>
                <div class="small muted">${esc(item.organisation)} · ${esc(item.department)} · ${esc(item.payOrSalary)}</div>
              </div>
              <div class="row" style="gap:12px;flex-wrap:nowrap">
                ${item.matchScore !== null && item.matchScore !== undefined ? scoreRing(item.matchScore, 56) : ""}
                <button class="btn sm" onclick="applyJob('${item.kind}','${jsq(item.id)}',${item.matchScore || 0})">${appFor(item.id) ? (item.kind === "govt" ? "Tracking" : "Applied") : (item.kind === "govt" ? "Track" : "Apply")}</button>
              </div>
            </div>
            <div class="career-grid">
              <div>
                <div class="eyebrow-text" style="margin-bottom:10px">Eligibility</div>
                <div class="kv"><span class="k">Suitable qualifications</span><span class="v">${esc(item.suitableDegrees.slice(0, 4).join(", "))}${item.suitableDegrees.length > 4 ? ` +${item.suitableDegrees.length - 4} more` : ""}</span></div>
                <div class="kv"><span class="k">Specialisation</span><span class="v">${esc(item.requiredSpecialisation)}</span></div>
                <div class="kv"><span class="k">Experience</span><span class="v">${esc(item.experienceRequirements)}</span></div>
                <div class="kv"><span class="k">Age</span><span class="v">${esc(item.ageRequirements)}</span></div>
              </div>
              <div>
                <div class="eyebrow-text" style="margin-bottom:10px">Exams & extras</div>
                <div class="kv"><span class="k">Required examinations</span><span class="v">${item.competitiveExams.length ? esc(item.competitiveExams.join(", ")) : "None — employer assessment"}</span></div>
                <div class="kv"><span class="k">Additional qualifications</span><span class="v">${item.additionalQualifications.length ? esc(item.additionalQualifications.join("; ")) : "None beyond the base qualification"}</span></div>
                <div class="kv"><span class="k">${item.kind === "govt" ? "Vacancies" : "Openings"}</span><span class="v">${fmtNum(item.openingsOrVacancies)} <span class="muted">(${item.kind === "govt" ? "reference" : "sample"})</span></span></div>
              </div>
              <div>
                <div class="eyebrow-text" style="margin-bottom:10px">Source & assessment</div>
                <div class="kv"><span class="k">Official source</span><span class="v">${esc(item.officialSource)}</span></div>
                <div class="kv"><span class="k">Eligibility assessment</span><span class="v">${esc(item.eligibilityReason)}</span></div>
              </div>
            </div>
            ${item.requiredSkills.length ? `<div class="chips" style="margin-top:6px">${item.requiredSkills.map(s => `<span class="chip">${esc(s)}</span>`).join("")}</div>` : ""}
          </article>`;
        }).join("") || emptyBlock("No careers match these filters", "Try another qualification level or clear the search.", "search-x")}
      </div>
      ${items.length > d.limit ? `<div style="text-align:center;margin-top:16px"><button class="btn ghost" onclick="UI.dir.limit+=30;render()">Show more · ${fmtNum(items.length - d.limit)} left</button></div>` : ""}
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
  const customN = list.filter(j => j.custom).length;
  return `
    ${pageHeader("Explore", `Private-sector <em class="accent-word">jobs</em>`, `${fmtNum(list.length)} role records across entry level, mid-career, management and executive tiers.`)}
    <div class="notice info" style="margin-bottom:16px">${icon("info")}<span>Catalogue roles are <b>sample records</b> for demonstration${customN ? `; ${fmtNum(customN)} ${customN === 1 ? "is a recruiter posting" : "are recruiter postings"} on this platform (not independently verified)` : ""}. Confirm any vacancy with the employer before applying elsewhere.</span></div>
    <div class="filter-bar" role="search">
      <div class="search-input">${icon("search")}<input id="pv_q" class="input" aria-label="Search private jobs" placeholder="Search role, company, skill, city…" value="${esc(f.q)}" onchange="UI.privFilter.q=this.value;UI.privFilter.limit=24;render()"></div>
      <select id="pv_dept" class="input" aria-label="Department" onchange="UI.privFilter.dept=this.value;UI.privFilter.limit=24;render()"><option value="">All departments</option>${depts.map(d => `<option ${d === f.dept ? "selected" : ""}>${esc(d)}</option>`).join("")}</select>
      <select id="pv_lvl" class="input" aria-label="Seniority" onchange="UI.privFilter.level=this.value;UI.privFilter.limit=24;render()"><option value="">All levels</option>${LEVELS.map((l, i) => `<option value="${i}" ${String(i) === f.level ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>
    </div>
    <div class="job-list" data-stagger>
      ${list.slice(0, f.limit).map(j => privateJobCard(j)).join("") || emptyBlock("No roles match these filters", "Try a broader search or another department.", "search-x")}
    </div>
    ${list.length > f.limit ? `<div style="text-align:center;margin-top:16px"><button class="btn ghost" onclick="UI.privFilter.limit+=24;render()">Load more · ${fmtNum(list.length - f.limit)} left</button></div>` : ""}
  `;
}

function pGovernmentJobs() {
  const f = UI.govFilter;
  if (S.profile) ensureMatches();
  const evalMap = API_STATE.matches ? Object.fromEntries(API_STATE.matches.govOk.map(r => [r.g.id, Object.assign({ eligible: true }, r)]).concat(API_STATE.matches.govNo.map(r => [r.g.id, Object.assign({ eligible: false }, r)]))) : {};
  const sectors = [...new Set(S.govt.map(g => g.sector))].sort();
  const list = S.govt.filter(g => {
    if (f.sector && g.sector !== f.sector) return false;
    if (f.q && !(g.name + " " + g.org + " " + g.posts.join(" ") + " " + g.qual.text).toLowerCase().includes(f.q.toLowerCase())) return false;
    if (f.onlyEligible && evalMap[g.id] && !evalMap[g.id].eligible) return false;
    return true;
  });

  return `
    ${pageHeader("Explore", `Government <em class="accent-word">jobs</em>`, `${fmtNum(list.length)} recruitment pathways with qualification, age-limit and category-relaxation checks.`)}
    <div class="notice" style="margin-bottom:16px">${icon("landmark")}<span>These are <b>reference summaries</b> of typical notifications maintained by the CareerAtlas admin. Dates, vacancies and eligibility change every cycle — always confirm on the official portal listed on each card.</span></div>
    <div class="filter-bar" role="search">
      <div class="search-input">${icon("search")}<input id="gv_q" class="input" aria-label="Search government jobs" placeholder="Search UPSC, SSC, banking, post, degree…" value="${esc(f.q)}" onchange="UI.govFilter.q=this.value;render()"></div>
      <select id="gv_sec" class="input" aria-label="Sector" onchange="UI.govFilter.sector=this.value;render()"><option value="">All sectors</option>${sectors.map(s => `<option ${s === f.sector ? "selected" : ""}>${esc(s)}</option>`).join("")}</select>
      ${S.profile ? `<label class="small row" style="gap:8px;padding:0 8px" for="gv_el"><input id="gv_el" type="checkbox" ${f.onlyEligible ? "checked" : ""} onchange="UI.govFilter.onlyEligible=this.checked;render()"> Eligible only</label>` : ""}
    </div>
    ${S.profile && !API_STATE.matches ? (loadError("matches", "your eligibility") || `<p class="small muted">${icon("loader")} Checking eligibility against your profile…</p>`) : ""}
    <div class="job-list" data-stagger>
      ${list.map(g => govtJobCard(g, evalMap[g.id], { prep: !!(S.profile && evalMap[g.id] && evalMap[g.id].eligible) })).join("") || emptyBlock("No pathways match these filters", "Try another sector or clear the search.", "search-x")}
    </div>
  `;
}

function pDegrees() {
  const degs = allDegrees();
  const filtered = degs.filter(d => !UI.degQ || d.name.toLowerCase().includes(UI.degQ.toLowerCase()));
  const groups = {};
  filtered.forEach(d => (groups[d.group] = groups[d.group] || []).push(d));
  const curDeg = DEG[UI.degId] || degs.find(x => x.id === UI.degId) || degs[0];
  const privRoles = ROLES.filter(r => r.d.includes(curDeg.id));
  const govElig = S.govt.filter(g => {
    const any = g.qual.any;
    return any ? (any.includes(curDeg.id) && (!g.needAll || curDeg.level >= g.qual.min)) : curDeg.level >= g.qual.min;
  });

  return `
    ${pageHeader("Explore", `Degrees to <em class="accent-word">jobs</em>`, "Pick a qualification to see the private roles it opens by seniority and the government recruitments it qualifies for.")}
    <div class="split side-l">
      <div class="card" style="padding:12px">
        <div class="search-input" style="margin:4px 4px 6px">${icon("search")}<input id="deg_q" class="input" aria-label="Search degrees" placeholder="Search degree…" value="${esc(UI.degQ)}" oninput="UI.degQ=this.value;render()"></div>
        <div class="degree-list" role="listbox" aria-label="Qualifications">
          ${Object.entries(groups).map(([grp, list]) => `
            <div class="degree-group-title">${esc(grp)}</div>
            ${list.map(x => `<button class="degree-item ${x.id === curDeg.id ? "active" : ""}" role="option" aria-selected="${x.id === curDeg.id}" onclick="UI.degId='${jsq(x.id)}';render()">${esc(x.name)}</button>`).join("")}
          `).join("") || `<p class="small muted" style="padding:10px">No degrees match.</p>`}
        </div>
      </div>
      <div data-stagger>
        <div class="card" style="margin-bottom:16px">
          <span class="badge accent">${esc(curDeg.group || "Qualification")}</span>
          <h2 style="margin:12px 0 18px;font-size:34px">${esc(curDeg.name)}</h2>
          <div class="grid g3">
            ${statTile("Private role pathways", "building-2", privRoles.length)}
            ${statTile("Sample openings", "briefcase", privRoles.reduce((a, r) => a + r.c.length, 0))}
            ${statTile("Govt recruitments", "landmark", govElig.length)}
          </div>
        </div>
        <div class="card" style="margin-bottom:16px">
          <div class="card-header"><h3 class="card-title">Private-sector positions</h3>${recordTag("private", {})}</div>
          <div class="table-wrap bare"><table><thead><tr><th>Designation</th><th>Seniority</th><th>Experience</th><th>Compensation</th></tr></thead><tbody>
            ${privRoles.map(r => `<tr><td><b>${esc(r.t)}</b><div class="tiny muted">${esc(r.dept)}</div></td><td><span class="badge info">${esc(LEVELS[r.lv])}</span></td><td class="small">${r.x ? r.x + "+ yrs" : "Fresher"}</td><td class="small mono-num">${esc(lpa(r.sal))}</td></tr>`).join("") || `<tr><td colspan="4" class="muted small">Mainly qualifies for government recruitment pathways.</td></tr>`}
          </tbody></table></div>
        </div>
        <div class="card">
          <div class="card-header"><h3 class="card-title">Government recruitments</h3>${recordTag("govt", {})}</div>
          <div class="table-wrap bare"><table><thead><tr><th>Recruitment</th><th>Organisation</th><th>Age</th><th>Official source</th></tr></thead><tbody>
            ${govElig.map(g => `<tr><td><b>${esc(g.name)}</b><div class="tiny muted">${esc(g.pay)}</div></td><td class="small">${esc(g.org)}</td><td class="small mono-num">${g.age[0]}–${g.age[1]}</td><td class="small muted">${esc(govtOfficialSource(g.org))}</td></tr>`).join("") || `<tr><td colspan="4" class="muted small">No government notifications matched this qualification.</td></tr>`}
          </tbody></table></div>
        </div>
      </div>
    </div>
  `;
}

// ------------------------------------------------------------- SKILL GAPS ----
function pSkillGaps() {
  const head = pageHeader("My jobs", "Skill gap analysis", "Skill demand aggregated across your top matched and next-level roles.");
  if (!S.user) return head + signInCard("Sign in to see your skill gaps", "Skill gaps are calculated from your resume against your best-matching roles.");
  if (!S.profile) return head + needProfileCard();
  ensureMatches();
  const R = API_STATE.matches;
  if (!R) return head + (loadError("matches", "your skill gaps") || loadingBlock("Analysing skill gaps…", "list", 3));

  const counts = {};
  R.fit.slice(0, 10).concat(R.stretch.slice(0, 6)).forEach(r => {
    r.sm.detail.forEach(d => {
      if (!counts[d.s]) counts[d.s] = { skill: d.s, have: 0, partial: 0, miss: 0 };
      counts[d.s][d.st]++;
    });
  });
  const missingRanked = Object.values(counts).filter(x => x.miss > 0 || x.partial > 0).sort((a, b) => (b.miss * 2 + b.partial) - (a.miss * 2 + a.partial));
  const maxDemand = Math.max(1, ...missingRanked.map(x => x.miss + x.partial));

  return `
    ${head}
    <div class="grid g2" style="margin-bottom:18px" data-stagger>
      <div class="card">
        <h3 class="card-title" style="margin-bottom:12px">Skills you have · ${S.profile.skills.length}</h3>
        <div class="chips">${S.profile.skills.map(s => `<span class="chip have">✓ ${esc(s)}</span>`).join("")}</div>
      </div>
      <div class="card">
        <h3 class="card-title" style="margin-bottom:12px">High-impact skills to acquire</h3>
        <div class="chips">${missingRanked.slice(0, 12).map(x => `<span class="chip ${x.miss ? "miss" : "partial"}">${esc(x.skill)} · ${x.miss + x.partial}</span>`).join("") || `<span class="small muted">No major gaps detected.</span>`}</div>
      </div>
    </div>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Skill</th><th>Demand across your roles</th><th>Status</th><th>Suggested resource</th><th></th></tr></thead>
        <tbody>
          ${missingRanked.slice(0, 15).map(x => {
            const res = (RESOURCES[x.skill] || RESOURCES.default)[0];
            const n = x.miss + x.partial;
            return `<tr><td><b>${esc(x.skill)}</b></td><td style="min-width:170px"><div class="small" style="margin-bottom:6px">${x.miss} missing · ${x.partial} related</div><div class="bar-track"><div class="bar-fill ${x.miss ? "bad" : "warn"}" style="width:${Math.round(n / maxDemand * 100)}%"></div></div></td><td>${x.miss ? `<span class="badge not-eligible">Missing</span>` : `<span class="badge conditional">Related</span>`}</td><td class="small muted">${esc(res)}</td><td><button class="btn soft sm" onclick="go('roadmap')">Roadmap</button></td></tr>`;
          }).join("") || `<tr><td colspan="5" class="muted small">You cover all core skills in your top target roles.</td></tr>`}
        </tbody>
      </table>
    </div>
  `;
}

// ------------------------------------------------------------- ROADMAP -------
async function ensureRoadmaps() {
  if (!API_STATE.online || !S.profile || !getToken()) return;
  const skills = "||" + S.profile.skills.join(",");
  if (UI.roadTab === "private") {
    const role = UI.roadRole;
    const key = role + skills;
    if (!role || (API_STATE.roadmapPriv && API_STATE.roadmapPrivKey === key)) return;
    await loadInto("rm_priv", key, () => apiFetch("/api/roadmap/private?role=" + encodeURIComponent(role)), res => {
      API_STATE.roadmapPriv = res;
      API_STATE.roadmapPrivKey = key;
    });
  } else {
    const gid = UI.roadGovt;
    const key = gid + skills;
    if (!gid || (API_STATE.roadmapGov && API_STATE.roadmapGovKey === key)) return;
    await loadInto("rm_gov", key, () => apiFetch("/api/roadmap/govt?govt_id=" + encodeURIComponent(gid)), res => {
      API_STATE.roadmapGov = res;
      API_STATE.roadmapGovKey = key;
    });
  }
}

function roadmapPhases(phases) {
  // State comes from the real skill statuses in the roadmap response:
  // a phase is complete when every listed skill is already "have"; the first
  // incomplete phase is current; later phases are upcoming.
  let currentIdx = phases.findIndex(ph => !(ph.skills.length && ph.skills.every(sk => sk.st === "have")));
  if (currentIdx < 0) currentIdx = phases.length;
  const fill = phases.length ? Math.min(100, ((currentIdx + (currentIdx < phases.length ? 0.5 : 0)) / phases.length) * 100) : 0;
  return `<div class="journey" style="--fill:${fill.toFixed(1)}%" data-stagger>
    <span class="j-fill" aria-hidden="true"></span>
    ${phases.map((ph, i) => {
      const state = i < currentIdx ? "done" : i === currentIdx ? "current" : "upcoming";
      const have = ph.skills.filter(sk => sk.st === "have").length;
      const pct = ph.skills.length ? Math.round((have / ph.skills.length) * 100) : null;
      const label = { done: "Complete", current: "In progress", upcoming: "Upcoming" }[state];
      const open = state === "current" || (currentIdx >= phases.length && i === phases.length - 1);
      return `<div class="j-step ${state}">
        <span class="j-node" aria-hidden="true">${state === "done" ? icon("check") : i + 1}</span>
        <details class="j-card" ${open ? "open" : ""}>
          <summary>
            <div style="min-width:0">
              <div class="j-title">${esc(ph.title)}</div>
              <div class="j-meta"><span class="j-state ${state}">${label}</span><span>${esc(ph.window)}</span>${pct !== null ? `<span>${have}/${ph.skills.length} skills in place</span>` : ""}</div>
            </div>
            <div class="row" style="flex-wrap:nowrap;gap:12px">
              ${pct !== null ? `<div class="j-prog" role="img" aria-label="${pct}% of this phase's skills in place"><div class="bar-track"><div class="bar-fill ${pct >= 80 ? "good" : ""}" style="width:${pct}%"></div></div></div>` : ""}
              <span class="j-chev" aria-hidden="true">${icon("chevron-down")}</span>
            </div>
          </summary>
          <div class="j-body">
            ${ph.skills.map(sk => `<div class="j-skill"><span class="chip ${sk.st}">${sk.st === "have" ? "✓" : sk.st === "partial" ? "≈" : "✕"} ${esc(sk.s)}</span><ul>${sk.resources.map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>`).join("")}
            ${ph.notes.length ? `<ul class="small" style="margin:0;padding-left:18px">${ph.notes.map(n => `<li>${esc(n)}</li>`).join("")}</ul>` : ""}
          </div>
        </details>
      </div>`;
    }).join("")}
  </div>`;
}

function pRoadmap() {
  const headOnly = pageHeader("My jobs", "Career & skill roadmap", "Learning phases, portfolio projects and exam-preparation milestones.");
  if (!S.user) return headOnly + signInCard("Sign in to build your roadmap", "Roadmaps are personalised to the skills in your resume.");
  if (!S.profile) return headOnly + needProfileCard();
  ensureMatches();
  const roleTitles = [...new Set(ROLES.map(r => r.t))];
  const eligGov = API_STATE.matches ? API_STATE.matches.govOk.map(x => x.g) : S.govt;
  if (API_STATE.matches || API_STATE.errors.matches) { // the defaults come from the matches: wait for them
    if (!UI.roadRole) UI.roadRole = API_STATE.matches?.fit.map(r => r.job.title).find(t => roleTitles.includes(t)) || roleTitles[0];
    if (!eligGov.some(g => g.id === UI.roadGovt)) UI.roadGovt = eligGov.length ? eligGov[0].id : "";
  }
  ensureRoadmaps();

  const header = `
    ${pageHeader("My jobs", "Career & skill roadmap", "Learning phases, portfolio projects and exam-preparation milestones.",
      `<div class="field" style="min-width:270px;margin:0">
        <label for="rm_sel">${UI.roadTab === "private" ? "Target private role" : "Target government exam"}</label>
        ${UI.roadTab === "private"
          ? `<select id="rm_sel" onchange="UI.roadRole=this.value;render()">${roleTitles.map(t => `<option ${t === UI.roadRole ? "selected" : ""}>${esc(t)}</option>`).join("")}</select>`
          : `<select id="rm_sel" onchange="UI.roadGovt=this.value;render()">${eligGov.map(g => `<option value="${esc(g.id)}" ${g.id === UI.roadGovt ? "selected" : ""}>${esc(g.name)}</option>`).join("")}</select>`}
      </div>`)}
    <div class="tabs" role="tablist">
      <button role="tab" aria-selected="${UI.roadTab === "private"}" class="${UI.roadTab === "private" ? "on" : ""}" onclick="UI.roadTab='private';render()">${icon("building-2")} Private career path</button>
      <button role="tab" aria-selected="${UI.roadTab === "govt"}" class="${UI.roadTab === "govt" ? "on" : ""}" onclick="UI.roadTab='govt';render()">${icon("landmark")} Government exam prep</button>
    </div>
  `;

  const failed = UI.roadTab === "private" ? loadError("rm_priv", "your roadmap") : loadError("rm_gov", "your exam roadmap");
  if (failed) return header + failed;
  if (UI.roadTab === "private") {
    const rm = API_STATE.roadmapPriv;
    if (!rm) return header + loadingBlock("Generating your career roadmap…", "list", 3);
    return header + `
      <div class="split side-r">
        <div class="card">
          <div class="card-header">
            <div><h2 style="margin:0;font-size:32px">${esc(rm.role.t)}</h2><div class="small muted">${esc(LEVELS[rm.role.lv])} · ${rm.role.x}+ yrs · ${esc(lpa(rm.role.sal))} <span class="muted">(sample)</span></div></div>
            ${scoreRing(rm.evaluation.score, 64)}
          </div>
          ${roadmapPhases(rm.phases)}
        </div>
        <div class="card">
          <h3 class="card-title" style="margin-bottom:12px">Department career ladder</h3>
          <div class="ladder">
          ${rm.ladder.map(l => `
            <button class="degree-item st-${esc(String(l.status).toLowerCase())} ${l.title === rm.role.t ? "active" : ""}" style="display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:2px" onclick="UI.roadRole='${jsq(l.title)}';render()">
              <span><span style="font-weight:${l.title === rm.role.t ? "650" : "500"}">${esc(l.title)}</span><span class="tiny" style="display:block;opacity:.7">${l.minExp}+ yrs</span></span>
              <span class="badge ${l.status === "Ready" ? "direct" : l.status === "Next" ? "conditional" : "verify"}">${esc(l.status)}</span>
            </button>`).join("")}
          </div>
        </div>
      </div>
      <div class="grid g2" style="margin-top:18px">
        <div class="card">
          <h3 class="card-title" style="margin-bottom:6px">AI learning plan · ${esc(rm.role.t)}</h3>
          <p class="small muted" style="margin:0 0 14px">A week-by-week plan built from your actual skill gaps for this role.</p>
          ${aiPanel("skill_gap_roadmap", "Generate learning plan", rm.role.t)}
        </div>
        <div class="card">
          <h3 class="card-title" style="margin-bottom:6px">AI interview prep · ${esc(rm.role.t)}</h3>
          <p class="small muted" style="margin:0 0 14px">Likely questions grounded in your experience, topics to revise and questions to ask.</p>
          ${aiPanel("interview_prep", "Prepare for interview", rm.role.t)}
        </div>
      </div>
    `;
  }

  if (API_STATE.matches && !eligGov.length) return header + emptyBlock("No eligible government exams yet", "Check your age, category and qualifications in Profile. An exam plan appears once your profile meets a recruitment's rules.", "landmark", `<button class="btn" onclick="go('profile')">Open profile</button>`);
  const grm = API_STATE.roadmapGov;
  if (!grm) return header + loadingBlock("Generating your exam roadmap…", "list", 3);
  return header + `
    <div class="card">
      <div class="card-header">
        <div><h2 style="margin:0;font-size:32px">${esc(grm.govtJob.name)}</h2><div class="small muted">${esc(grm.govtJob.org)} · ${esc(grm.govtJob.pay)} · ${esc(govtOfficialSource(grm.govtJob.org))}</div></div>
        ${scoreRing(grm.evaluation.score, 64)}
      </div>
      ${grm.ageLeft !== null ? `<div class="notice" style="margin-bottom:8px">${icon("hourglass")}<span>Remaining attempt window: <b>${grm.ageLeft + 1} year(s)</b> within the upper age limit of ${grm.evaluation.maxAge}.</span></div>` : ""}
      ${roadmapPhases(grm.phases)}
    </div>
  `;
}


// ------------------------------------------------------------- DASHBOARD VISUALS (Phase 3)
// Every number below comes from the API response (R = /api/matches), the parsed
// profile or the user's own applications. Nothing is invented; missing data shows
// an empty state instead.
function skillCoverage(R) {
  const c = { have: 0, partial: 0, miss: 0 };
  if (R) R.fit.slice(0, 6).forEach(r => r.sm.detail.forEach(d => { if (c[d.st] !== undefined) c[d.st]++; }));
  const total = c.have + c.partial + c.miss;
  return { ...c, total, pct: total ? Math.round((c.have / total) * 100) : null };
}
function ringsSvg(vals) {
  // vals: [[value|null, cls], ...] outer → inner; arcs animate from empty (see fx.js)
  const radii = [54, 42, 30];
  return `<svg viewBox="0 0 132 132" aria-hidden="true">${vals.map(([v, cls], i) => {
    const r = radii[i], c = 2 * Math.PI * r, off = v === null ? c : c * (1 - Math.max(0, Math.min(100, v)) / 100);
    return `<circle class="track" cx="66" cy="66" r="${r}" stroke-width="9"/>` +
      `<circle class="arc ${cls}" cx="66" cy="66" r="${r}" stroke-width="9" stroke-dasharray="${c.toFixed(1)}" stroke-dashoffset="${off.toFixed(1)}" style="--c:${c.toFixed(1)}"/>`;
  }).join("")}</svg>`;
}
function dashHero(R, comp, atsScore) {
  const cov = skillCoverage(R);
  const top = R.fit[0];
  const val = v => (v === null || v === undefined || v === "…") ? null : v;
  const rows = [["a1", "#D5F36B", "Profile completion", val(comp)], ["a2", "#A3BE72", "ATS score", val(atsScore)], ["a3", "#F7F7F0", "Skill coverage, top matches", val(cov.pct)]];
  return `<section class="dash-hero" aria-label="Career readiness">
    <div class="rings" role="img" aria-label="${esc(rows.map(r => `${r[2]}: ${r[3] === null ? "not available yet" : r[3] + "%"}`).join("; "))}">${ringsSvg(rows.map(r => [r[3], r[0]]))}</div>
    <div style="min-width:0">
      <span class="dh-kicker">Career readiness</span>
      <h2>${top ? `Your strongest match is <em style="color:var(--lime)">${esc(top.job.title)}</em> at ${top.score}%.` : "Add more skills to unlock role matches."}</h2>
      <p>${top ? `Based on ${fmtNum(shownMatches(R.fit).length)} matching private role records and ${fmtNum(R.govOk.length)} government pathways your profile currently meets. Job records are samples — confirm vacancies with the employer.` : "Your matches update automatically when your profile changes."}</p>
      <div class="rings-legend">${rows.map(r => `<span><i style="background:${r[1]}"></i>${esc(r[2])}<b>${r[3] === null ? "—" : r[3] + "%"}</b></span>`).join("")}</div>
    </div>
    <div class="dh-cta"><button class="btn lime" onclick="UI.matchTab='private';go('matches')">${icon("sparkles")} View matches</button></div>
  </section>`;
}
function dashInsights(R) {
  if (!R) return "";
  const bands = [["90+", 90, 101], ["80s", 80, 90], ["70s", 70, 80], ["60s", 60, 70], ["<60", 0, 60]];
  const counts = bands.map(([k, lo, hi]) => [k, shownMatches(R.fit).filter(r => r.score >= lo && r.score < hi).length]);
  const max = Math.max(1, ...counts.map(c => c[1]));
  const cov = skillCoverage(R);
  const pipe = [...STAGES, "Rejected"].map(st => [st, S.apps.filter(a => a.status === st).length]);
  const pmax = Math.max(1, ...pipe.map(x => x[1]));
  const pct = n => cov.total ? Math.round((n / cov.total) * 100) : 0;
  return `<div class="insight-grid" data-stagger>
    <div class="card insight fx-spot">
      <h3 class="card-title">${icon("bar-chart-3")} Match strength</h3>
      <p class="i-sub">How your ${fmtNum(shownMatches(R.fit).length)} private roles score</p>
      ${R.fit.length ? `<div class="vbars" role="img" aria-label="${esc(counts.map(c => `${c[0]}: ${c[1]}`).join(", "))}">${counts.map(([k, n], i) => `
        <div class="vbar ${i < 2 ? "hi" : ""}"><span class="v">${n}</span><span class="col" style="height:${Math.max(3, (n / max) * 100)}%"></span><span class="k">${k}</span></div>`).join("")}</div>`
        : `<p class="small muted">No fitting roles yet — add skills in your profile.</p>`}
    </div>
    <div class="card insight fx-spot">
      <h3 class="card-title">${icon("pie-chart")} Skill coverage</h3>
      <p class="i-sub">Required skills across your top ${Math.min(6, R.fit.length)} matches</p>
      ${cov.total ? `<div class="donut-wrap">
        <div class="donut-box"><div class="donut" style="--a:${pct(cov.have)};--b:${pct(cov.partial)}" role="img" aria-label="${cov.have} matched, ${cov.partial} related, ${cov.miss} missing"></div>
          <div class="donut-center"><div><b>${cov.pct}%</b><span>matched</span></div></div></div>
        <div class="legend">
          <span><i style="background:var(--success)"></i>Matched<b>${cov.have}</b></span>
          <span><i style="background:var(--warning)"></i>Related<b>${cov.partial}</b></span>
          <span><i style="background:var(--danger)"></i>Missing<b>${cov.miss}</b></span>
          <button class="btn text sm" style="justify-self:start;padding-left:0" onclick="go('skills')">Skill gap report ${icon("arrow-right", "icon-arrow")}</button>
        </div></div>` : `<p class="small muted">Skill coverage appears once you have matches.</p>`}
    </div>
    <div class="card insight fx-spot">
      <h3 class="card-title">${icon("workflow")} Application pipeline</h3>
      <p class="i-sub">${S.apps.length ? `${fmtNum(S.apps.length)} tracked application${S.apps.length === 1 ? "" : "s"}` : "Your applications by stage"}</p>
      ${S.apps.length ? `<div class="pipeline">${pipe.map(([st, n]) => `<div class="pipe-row"><span>${esc(st)}</span><span class="pt"><span class="pf" style="width:${n ? Math.max(6, (n / pmax) * 100) : 0}%;display:block"></span></span><b>${n}</b></div>`).join("")}</div>`
        : `<div style="padding:6px 0"><p class="small muted" style="margin:0 0 10px">No applications yet.</p><button class="btn soft sm" onclick="go('matches')">Find roles to apply for</button></div>`}
    </div>
  </div>`;
}
function dashQualPath() {
  const degs = (S.profile && S.profile.degrees) || [];
  if (!degs.length) return "";
  const first = degs[0];
  const d = API_STATE.online ? kbGet("/api/kb/qualifications/" + encodeURIComponent(first)) : null;
  const next = d && d.nextSteps ? d.nextSteps.slice(0, 3) : [];
  const name = id => (DEG[id] || {}).name || id;
  const open = id => `atlasUI();UI.atlas.tab='education';UI.atlas.qual='${jsq(id)}';go('atlas')`;
  return `<div class="card fx-spot" style="margin-bottom:18px">
    <div class="card-header"><div><h3 class="card-title">Your qualification path</h3><p class="tiny muted" style="margin:4px 0 0">From your resume${next.length ? " · next steps from the education atlas" : ""}</p></div>
      <button class="btn ghost sm" onclick="${open(first)}">${icon("map")} Open in atlas</button></div>
    <div class="qual-strip">
      ${degs.slice(0, 4).map(id => `<button class="qual-node" onclick="${open(id)}"><span class="qn-ico">${icon("graduation-cap")}</span>${esc(name(id))}</button>`).join("")}
      ${next.length ? `<span class="qual-arrow" aria-hidden="true">${icon("arrow-right")}</span>` + next.map(n => `<button class="qual-node next" onclick="${open(n.id)}" title="${esc(n.condition || "")}"><span class="qn-ico">${icon("flag")}</span>${esc(n.name)}</button>`).join("") : ""}
    </div>
  </div>`;
}

// ------------------------------------------------------------- TRACKER -------
const STAGES = ["Applied", "Under Review", "Shortlisted", "Interview", "Offer"];
function pTracker() {
  const head = pageHeader("My jobs", "Application tracker", `${S.apps.length} tracked application${S.apps.length === 1 ? "" : "s"}. Recruiter status changes sync automatically.`);
  if (!S.user) return head + signInCard("Sign in to track applications", "Applications you make are saved to your account.");
  const rej = S.apps.filter(a => a.status === "Rejected");
  return `
    ${head}
    ${!S.apps.length ? emptyBlock("No applications yet", "Apply from your matches, the career directory, or the private and government job lists.", "briefcase", `<button class="btn" onclick="go('matches')">See my matches</button>`) : `
      <div class="kanban" data-stagger>
        ${STAGES.map(st => {
          const col = S.apps.filter(a => a.status === st);
          return `
          <div class="kcol">
            <h4><span>${st}</span><span>${col.length}</span></h4>
            ${col.map(a => `
              <div class="kcard">
                <b>${esc(a.title)}</b>
                <div class="tiny muted" style="margin-top:3px">${esc(a.company)} · ${esc(cap(a.kind))}${a.score ? ` · ${a.score}%` : ""}</div>
                <div class="tiny muted">${esc(a.date)}</div>
                <div class="row" style="margin-top:10px;gap:6px">
                  ${st === "Offer" ? `<span class="badge direct">Offer</span>` : a.recruiterManaged ? `<span class="tiny muted" title="The recruiter updates this status">Recruiter-managed</span>` : `<button class="btn soft sm" onclick="advanceApp('${jsq(a.id)}')">Advance</button>`}
                  <button class="btn text sm" onclick="withdrawApp('${jsq(a.id)}')">Withdraw</button>
                </div>
              </div>`).join("") || `<p class="tiny muted" style="margin:4px">Nothing here yet</p>`}
          </div>`;
        }).join("")}
      </div>
      ${rej.length ? `<div class="card" style="margin-top:16px"><h3 class="card-title" style="margin-bottom:8px">Closed · not selected (${rej.length})</h3>${rej.map(a => `<div class="preview-row" style="display:flex;justify-content:space-between;align-items:center;padding:10px 0;border-top:1px solid var(--line)"><span><b>${esc(a.title)}</b> · <span class="muted">${esc(a.company)}</span></span><button class="btn text sm" onclick="withdrawApp('${jsq(a.id)}')">Remove</button></div>`).join("")}</div>` : ""}
    `}
  `;
}

// Recruiters change the status on their side, so fetch it again whenever it is about to be shown
async function refreshApplications() {
  const tok = getToken();
  if (!API_STATE.online || !tok || !S.user || S.user.role !== "candidate") return;
  try {
    const res = await apiFetch("/api/applications");
    if (tok !== getToken() || JSON.stringify(res.applications) === JSON.stringify(S.apps)) return;
    S.apps = res.applications || [];
    saveState();
    render();
  } catch { /* the last known list stays on screen */ }
}

async function advanceApp(id) {
  try {
    const res = await apiFetch(`/api/applications/${id}/advance`, { method: "PATCH" });
    const idx = S.apps.findIndex(x => x.id === id);
    if (idx >= 0) S.apps[idx] = res.application;
    saveState();
    toast(`Status updated to ${res.application.status}`);
    render();
  } catch (e) { toast(e.message || "Update failed", "error"); }
}

async function withdrawApp(id) {
  if (!confirm("Withdraw this application from your tracker?")) return;
  try {
    await apiFetch(`/api/applications/${id}`, { method: "DELETE" });
    S.apps = S.apps.filter(x => x.id !== id);
    saveState();
    toast("Application withdrawn");
    render();
  } catch (e) { toast(e.message || "Withdraw failed", "error"); }
}

// ------------------------------------------------------------- AI ASSISTANT --
async function ensureChatHistory() {
  if (!API_STATE.online || !getToken() || S.chat.length || API_STATE.loading.has("chat")) return;
  API_STATE.loading.add("chat");
  try {
    const res = await apiFetch("/api/assistant/history");
    S.chat = res.messages || [];
    saveState();
    if (S.chat.length) render();
  } catch {}
  finally { API_STATE.loading.delete("chat"); }
}

function pAssistant() {
  const head = pageHeader("My jobs", "AI career assistant", `Guidance grounded in your parsed resume and platform matches${API_STATE.health ? ` · ${API_STATE.health.llmConfigured ? "LLM: " + esc(API_STATE.health.llmProvider || "configured") : "rule-based answers (no LLM key configured)"}` : ""}.`,
    S.profile ? `<button class="btn ghost sm" onclick="clearAssistant()">${icon("trash-2")} Clear history</button>` : "");
  if (!S.user) return head + signInCard("Sign in to chat with the assistant", "The assistant answers using your own resume and matches.");
  if (!S.profile) return head + needProfileCard();
  ensureChatHistory();
  const prompts = ["Which jobs suit me?", "Which government exams am I eligible for?", "What skills should I learn?", "How do I improve my ATS score?", "Salary for my profile?", "Interview tips"];
  return `
    ${head}
    <div class="split side-r">
      <div class="card chat-panel">
        <div class="ai-head"><span class="ai-orb ${UI.chatBusy ? "thinking" : ""}" aria-hidden="true"></span><div><b>CareerAtlas assistant</b><span>${UI.chatBusy ? "Thinking…" : "Answers use your resume and your platform matches"}</span></div></div>
        <div class="chat-msgs" id="chatMsgs" aria-live="polite" aria-busy="${UI.chatBusy ? "true" : "false"}">${chatMessagesHtml()}</div>
        <div class="chat-input-row">
          <input id="chatInput" aria-label="Message the career assistant" placeholder="Ask about eligible jobs, skill gaps, ATS score, salary…" value="${esc(UI.chatDraft || "")}" oninput="UI.chatDraft=this.value" onkeydown="if(event.key==='Enter')sendChat()">
          <button class="btn" onclick="sendChat()" ${UI.chatBusy ? 'aria-disabled="true"' : ""}>${icon("send")} Send</button>
        </div>
      </div>
      <div class="card">
        <h3 class="card-title" style="margin-bottom:12px">Suggested questions</h3>
        <div class="grid" style="gap:8px">${prompts.map(q => `<button class="btn ghost sm prompt-chip" onclick="sendChat('${jsq(q)}')">${icon("sparkle")} ${esc(q)}</button>`).join("")}</div>
      </div>
    </div>
  `;
}

// Safe light formatting for assistant text: escape first, then add structure.
function fmtChat(t) {
  const blocks = [];
  let x = esc(String(t || "")).replace(/```([\s\S]*?)```/g, (_, code) => { blocks.push(`<pre><code>${code.replace(/^\n/, "")}</code></pre>`); return `\u0000${blocks.length - 1}\u0000`; });
  x = x.replace(/`([^`\n]+)`/g, "<code>$1</code>").replace(/\*\*([^*\n]+)\*\*/g, "<b>$1</b>");
  const out = [];
  let list = null;
  x.split(/\n/).forEach(line => {
    const m = line.match(/^\s*(?:[-•*]|\d+[.)])\s+(.*)$/);
    if (m) { (list = list || []).push(`<li>${m[1]}</li>`); return; }
    if (list) { out.push(`<ul>${list.join("")}</ul>`); list = null; }
    if (line.trim()) out.push(`<p>${line}</p>`);
  });
  if (list) out.push(`<ul>${list.join("")}</ul>`);
  return out.join("").replace(/\u0000(\d+)\u0000/g, (_, i) => blocks[Number(i)]);
}
function chatMessagesHtml() {
  if (!S.chat.length && !UI.chatBusy) return `<div class="chat-empty"><span class="ai-orb lg" aria-hidden="true"></span><b>Ask about your career</b><p class="small muted">Which jobs suit you, which exams you're eligible for, what to learn next — answers are grounded in your resume and matches.</p></div>`;
  // messages already shown stay still; only new ones animate in
  const seen = Math.min(UI.chatSeen || 0, S.chat.length);
  const rows = S.chat.map((m, i) => `<div class="msg-row ${m.me ? "me" : "bot"} ${i < seen ? "settled" : ""}">
      <span class="msg-av" aria-hidden="true">${m.me ? esc(initials((S.user && S.user.name) || "You")) : `<span class="ai-orb"></span>`}</span>
      <div class="msg ${m.me ? "me" : "bot"}">${m.me ? esc(m.t) : fmtChat(m.t)}</div></div>`).join("");
  UI.chatSeen = S.chat.length;
  const typing = UI.chatBusy ? `<div class="msg-row bot"><span class="msg-av" aria-hidden="true"><span class="ai-orb"></span></span><div class="msg bot typing" role="status" aria-label="The assistant is writing a reply"><i></i><i></i><i></i></div></div>` : "";
  return rows + typing;
}

async function sendChat(text) {
  const inp = $("#chatInput");
  const msg = (text || (inp && inp.value) || "").trim();
  if (!msg || UI.chatBusy) return;
  if (inp) inp.value = "";
  UI.chatDraft = "";
  S.chat.push({ me: 1, t: msg });
  UI.chatBusy = true;
  render();
  try {
    const res = await apiFetch("/api/assistant/chat", { method: "POST", json: { message: msg } });
    S.chat = res.messages;
    saveState();
  } catch (e) { toast(e.message || "Message failed", "error"); }
  finally { UI.chatBusy = false; render(); }
}

async function clearAssistant() {
  try { await apiFetch("/api/assistant/history", { method: "DELETE" }); } catch {}
  S.chat = [];
  UI.chatSeen = 0;
  saveState();
  render();
}

// ------------------------------------------------------------- RECRUITER -----
function ensureRecruiterJobs() {
  if (!API_STATE.online || !getToken() || API_STATE.recJobs) return;
  loadInto("recJobs", "", () => apiFetch("/api/recruiter/jobs"), res => { API_STATE.recJobs = res.jobs; });
}
function ensureCandidates(jobId) {
  if (!API_STATE.online || !getToken() || API_STATE.recData[jobId]) return;
  loadInto("rec_" + jobId, "", () => apiFetch(`/api/recruiter/jobs/${jobId}/candidates`), res => { API_STATE.recData[jobId] = res; });
}

const RSTAT = ["New", "Shortlisted", "Interview", "Offer", "Rejected"];

function pRecruiter() {
  if (!S.user || !["recruiter", "admin"].includes(S.role)) {
    return pageHeader("Recruiter", "Recruitment workspace", "") + signInCard("Recruiter access required", "Sign in as a recruiter, or open the recruiter demo, to rank and shortlist candidates.", "recruiter", "recruiter");
  }
  if (API_STATE.booted && !API_STATE.online) return pageHeader("Recruiter", "Recruitment workspace", "") + offlineBlock("The recruiter workspace");
  ensureRecruiterJobs();
  const jobs = API_STATE.recJobs || [];
  if (!API_STATE.recJobs) return pageHeader("Recruiter", "Recruitment workspace", "") + (loadError("recJobs", "your requisitions") || loadingBlock("Loading your requisitions…", "tiles", 4));
  if (!jobs.length) return pageHeader("Recruiter", "Recruitment workspace", "") + emptyBlock("No job openings yet", "Create your first posting to start ranking candidates.", "briefcase", `<button class="btn" onclick="UI.recEditingJob=null;go('post')">${icon("plus")} Create job posting</button>`);
  if (!UI.recJob || !jobs.some(j => j.id === UI.recJob)) UI.recJob = jobs[0].id;
  const curJob = jobs.find(j => j.id === UI.recJob);
  ensureCandidates(curJob.id); // after UI.recJob is known to be a current job
  const rd = API_STATE.recData[curJob.id];

  const jobSelect = `
    <div class="field" style="min-width:280px;margin:0">
      <label for="rec_job">Requisition</label>
      <select id="rec_job" onchange="UI.recJob=this.value;UI.recCompareIds=[];API_STATE.recCompare=null;render()">
        ${jobs.map(j => `<option value="${esc(j.id)}" ${j.id === curJob.id ? "selected" : ""}>${esc(j.title)} — ${esc(companyInfo(j).name)}${j.custom ? " (yours)" : ""}</option>`).join("")}
      </select>
    </div>`;

  if (UI.recTab === "openings") {
    const customJobs = jobs.filter(j => j.custom);
    return `
      ${pageHeader("My jobs", "Job openings", "Manage requisitions, edit your postings and jump to candidate rankings.", `<button class="btn" onclick="UI.recEditingJob=null;go('post')">${icon("plus")} Create job posting</button>`)}
      <div class="table-wrap">
        <table>
          <thead><tr><th>Title</th><th>Employer</th><th>Level</th><th>Experience</th><th>Skills</th><th>Record</th><th>Actions</th></tr></thead>
          <tbody>
            ${jobs.slice(0, 40).map(j => `
              <tr>
                <td><b>${esc(j.title)}</b></td>
                <td class="small">${esc(companyInfo(j).name)}</td>
                <td class="small">${esc(LEVELS[j.level])}</td>
                <td class="small">${j.minExp}+ yrs</td>
                <td><div class="chips">${j.skills.slice(0, 3).map(s => `<span class="chip">${esc(s)}</span>`).join("")}</div></td>
                <td>${recordTag("private", j)}</td>
                <td><div class="row" style="gap:6px;flex-wrap:nowrap">
                  <button class="btn soft sm" onclick="UI.recJob='${jsq(j.id)}';UI.recTab='ranking';render()">Rankings</button>
                  ${j.custom ? `<button class="btn ghost sm" onclick="editRecJob('${jsq(j.id)}')">Edit</button><button class="btn text sm" onclick="delRecJob('${jsq(j.id)}')">Delete</button>` : ""}
                </div></td>
              </tr>`).join("")}
          </tbody>
        </table>
      </div>
      ${!customJobs.length ? `<p class="tiny muted" style="margin-top:12px">Tip: postings you create can be edited and deleted here.</p>` : ""}
    `;
  }

  if (UI.recTab === "compare") {
    const cands = rd ? rd.candidates : [];
    const selected = cands.filter(c => UI.recCompareIds.includes(c.profile.id));
    return `
      ${pageHeader("Candidates", "Side-by-side comparison", "Compare 2 to 4 candidates on match, experience, qualifications and skill coverage.", jobSelect)}
      ${!rd ? loadError("rec_" + curJob.id, "the candidates") || loadingBlock("Loading candidates…", "list", 2) : selected.length < 2 ? `
        <div class="card empty-state">
          <div class="empty-icon">${icon("git-compare", "icon-lg")}</div>
          <h3>Pick candidates to compare</h3>
          <p class="small">Selected: ${selected.length}. Choose 2–4 below or tick them in Ranking.</p>
          <div class="row" style="justify-content:center;margin-top:12px">
            ${cands.slice(0, 6).map(c => `<button class="btn sm ${UI.recCompareIds.includes(c.profile.id) ? "" : "ghost"}" aria-pressed="${UI.recCompareIds.includes(c.profile.id)}" onclick="toggleCompare(${c.profile.id})">${esc(c.profile.name)} · ${c.evaluation.score}%</button>`).join("")}
          </div>
        </div>
      ` : `
        <div class="table-wrap">
          <table>
            <thead><tr><th>Dimension</th>${selected.map(c => `<th>${esc(c.profile.name)}</th>`).join("")}</tr></thead>
            <tbody>
              <tr><td><b>Overall match</b></td>${selected.map(c => `<td>${scoreRing(c.evaluation.score, 50)}</td>`).join("")}</tr>
              <tr><td><b>Semantic similarity</b></td>${selected.map(c => `<td class="mono-num">${c.evaluation.semanticScore}%</td>`).join("")}</tr>
              <tr><td><b>Experience</b></td>${selected.map(c => `<td>${c.profile.years} yrs · ${esc(LEVELS[candLevel(c.profile)])}</td>`).join("")}</tr>
              <tr><td><b>Qualifications</b></td>${selected.map(c => `<td class="small">${degreeNames(c.profile.degrees, 3, c.profile.pursuing)}</td>`).join("")}</tr>
              <tr><td><b>Skills</b></td>${selected.map(c => `<td>${chipsFor(c.evaluation.sm.detail)}</td>`).join("")}</tr>
              <tr><td><b>Pipeline status</b></td>${selected.map(c => `<td><span class="badge accent">${esc(c.status)}</span></td>`).join("")}</tr>
            </tbody>
          </table>
        </div>
      `}
    `;
  }

  if (!rd) return pageHeader("Recruiter", esc(curJob.title), "", jobSelect) + (loadError("rec_" + curJob.id, "the candidates") || loadingBlock("Ranking candidates…", "list", 4));

  if (UI.recTab === "pipeline") {
    // an application pipeline holds people who applied, or whom the recruiter has already moved
    const inPipe = rd.candidates.filter(c => c.profile.relation === "applicant" || c.status !== "New");
    const others = rd.candidates.length - inPipe.length;
    return `
      ${pageHeader("Applications", "Application pipeline", `${esc(curJob.title)} · ${esc(companyInfo(curJob).name)} — move candidates through each stage.`, jobSelect)}
      ${others ? `<div class="notice" style="margin-bottom:14px">${icon("info")}<span>${others} other candidate${others === 1 ? " matches" : "s match"} this job but did not apply. <a href="#/recruiter/ranking">See the ranking</a> to shortlist them.</span></div>` : ""}
      <div class="kanban" data-stagger>
        ${RSTAT.map(st => {
          const col = inPipe.filter(c => c.status === st);
          return `<div class="kcol"><h4><span>${st}</span><span>${col.length}</span></h4>
            ${col.map(item => `
              <div class="kcard">
                <div class="row" style="justify-content:space-between;flex-wrap:nowrap"><b>${esc(item.profile.name)}</b><span class="mono-num small" style="color:${scoreColor(item.evaluation.score)};font-weight:650">${item.evaluation.score}%</span></div>
                <div class="tiny muted" style="margin:3px 0 10px">${item.profile.years} yrs · ${esc(LEVELS[candLevel(item.profile)])}</div>
                <select class="input" style="width:100%;padding:6px 10px" aria-label="Status for ${esc(item.profile.name)}" onchange="setRecStatus('${jsq(curJob.id)}',${item.profile.id},this.value)">${RSTAT.map(s => `<option ${s === item.status ? "selected" : ""}>${s}</option>`).join("")}</select>
                <button class="btn text sm" style="margin-top:6px;padding-left:0" onclick="inspectCandidate(${item.profile.id},'${jsq(curJob.id)}')">View profile</button>
              </div>`).join("") || `<p class="tiny muted" style="margin:4px">No candidates</p>`}
          </div>`;
        }).join("")}
      </div>
    `;
  }

  const statsHtml = `
    <div class="grid g4" style="margin-bottom:18px" data-stagger>
      ${statTile("Candidates ranked", "users", rd.stats.total, "", { feature: true })}
      ${statTile("Average match", "percent", rd.stats.avgScore, "", { suffix: "%" })}
      ${statTile("Shortlisted / active", "check-circle", rd.stats.shortlisted)}
      ${statTile("Screening time saved", "clock", rd.stats.timeSavedMinutes, "Estimated vs. manual review", { suffix: " min" })}
    </div>`;

  const rankTable = list => `
    <div class="table-wrap">
      <table>
        <thead><tr><th><span class="sr-only">Compare</span></th><th>#</th><th>Candidate</th><th>Match</th><th>Experience</th><th>Skill fit</th><th>Status</th><th></th></tr></thead>
        <tbody>
          ${list.map((item, idx) => {
            const p = item.profile, ev = item.evaluation;
            const checked = UI.recCompareIds.includes(p.id);
            return `
              <tr>
                <td><input type="checkbox" aria-label="Compare ${esc(p.name)}" ${checked ? "checked" : ""} onchange="toggleCompare(${p.id})"></td>
                <td class="mono-num"><b>${idx + 1}</b></td>
                <td><b>${esc(p.name)}</b><div class="tiny muted">${esc(p.email)}</div></td>
                <td style="min-width:120px"><b class="mono-num" style="color:${scoreColor(ev.score)}">${ev.score}%</b><div class="bar-track" style="margin-top:6px"><div class="bar-fill" style="width:${ev.score}%"></div></div></td>
                <td class="small">${p.years} yrs</td>
                <td style="min-width:220px">${chipsFor(ev.sm.detail)}</td>
                <td><select class="input" style="padding:6px 10px" aria-label="Status for ${esc(p.name)}" onchange="setRecStatus('${jsq(curJob.id)}',${p.id},this.value)">${RSTAT.map(s => `<option ${s === item.status ? "selected" : ""}>${s}</option>`).join("")}</select></td>
                <td><button class="btn ghost sm" onclick="inspectCandidate(${p.id},'${jsq(curJob.id)}')">Inspect</button></td>
              </tr>`;
          }).join("") || `<tr><td colspan="8" class="small muted">No candidates for this requisition yet.</td></tr>`}
        </tbody>
      </table>
    </div>`;

  if (UI.recTab === "overview") {
    return `
      ${pageHeader("Recruiter dashboard", `${esc(curJob.title)}`, `${esc(companyInfo(curJob).name)} · ${esc(LEVELS[curJob.level])} · ${curJob.minExp}+ yrs`,
        `${jobSelect}<button class="btn" style="align-self:flex-end" onclick="UI.recEditingJob=null;go('post')">${icon("plus")} Post job</button>`)}
      ${statsHtml}
      <div class="card" style="margin-bottom:16px">
        <div class="card-header"><h3 class="card-title">Top candidates</h3><button class="btn ghost sm" onclick="UI.recTab='ranking';render()">Full ranking ${icon("arrow-right", "icon-arrow")}</button></div>
        <div class="preview-list">
          ${rd.candidates.slice(0, 5).map(item => `
            <div class="preview-row">
              <div class="row" style="flex-wrap:nowrap;gap:14px;min-width:0">${scoreRing(item.evaluation.score, 46)}<div style="min-width:0"><div class="pr-title">${esc(item.profile.name)}</div><div class="tiny muted">${item.profile.years} yrs · ${esc(LEVELS[candLevel(item.profile)])}</div></div></div>
              <div class="row" style="gap:8px;flex-wrap:nowrap"><span class="badge accent">${esc(item.status)}</span><button class="btn ghost sm" onclick="inspectCandidate(${item.profile.id},'${jsq(curJob.id)}')">Inspect</button></div>
            </div>`).join("") || `<p class="small muted">No candidates yet.</p>`}
        </div>
      </div>
      <div class="card"><div class="card-header" style="margin-bottom:10px"><h3 class="card-title">Required skills</h3><button class="btn sm" onclick="autoShortlist('${jsq(curJob.id)}')">${icon("zap")} Auto-shortlist top matches</button></div><div class="chips">${curJob.skills.map(s => `<span class="chip brand">${esc(s)}</span>`).join("")}</div></div>
    `;
  }

  return `
    ${pageHeader("Candidates", "Candidate ranking", `${esc(curJob.title)} · ${esc(companyInfo(curJob).name)} · ${esc(LEVELS[curJob.level])}`, jobSelect)}
    ${statsHtml}
    <div class="filter-bar" style="justify-content:space-between">
      <div class="chips" style="padding:0 6px">${curJob.skills.map(s => `<span class="chip brand">${esc(s)}</span>`).join("")}</div>
      <div class="row">
        <button class="btn ghost sm" onclick="UI.recTab='compare';render()">${icon("git-compare")} Compare selected · ${UI.recCompareIds.length}</button>
        <button class="btn sm" onclick="autoShortlist('${jsq(curJob.id)}')">${icon("zap")} Auto-shortlist top matches</button>
      </div>
    </div>
    ${rankTable(rd.candidates)}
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
    <div class="row" style="justify-content:space-between;align-items:flex-start;margin-bottom:18px;flex-wrap:nowrap">
      <div class="row" style="flex-wrap:nowrap;gap:14px">
        <span class="avatar" style="width:52px;height:52px;font-size:16px;background:var(--forest);color:var(--lime)">${esc(initials(p.name))}</span>
        <div><h2 style="margin:0;font-size:30px">${esc(p.name)}</h2><div class="small muted">${esc(p.email)} · ${esc(p.phone || "No phone")}</div></div>
      </div>
      <button class="btn ghost sm icon-only" onclick="closeModal()" aria-label="Close dialog">${icon("x")}</button>
    </div>
    <div class="grid g3" style="margin-bottom:16px">
      ${statTile("Match", "gauge", item.evaluation.score, "", { suffix: "%", feature: true })}
      ${statTile("Experience", "briefcase", p.years, "", { suffix: " yrs" })}
      ${statTile("Status", "activity", item.status)}
    </div>
    <div class="kv"><span class="k">Qualifications</span><span class="v">${degreeNames(p.degrees, 4, p.pursuing)}</span></div>
    <div class="chips" style="margin:8px 0 16px">${p.skills.map(s => `<span class="chip">${esc(s)}</span>`).join("")}</div>
    <div class="field"><label for="insp_resume">Resume extract</label><textarea id="insp_resume" class="input resume-box" readonly style="min-height:170px">${esc(p.resume_text)}</textarea></div>
  `, true, "Candidate profile");
}

async function autoShortlist(jobId) {
  try {
    const res = await apiFetch(`/api/recruiter/jobs/${jobId}/auto-shortlist`, { method: "POST" });
    delete API_STATE.recData[jobId];
    toast(res.shortlistedCount ? `Auto-shortlisted ${res.shortlistedCount} candidate(s)` : "No new candidates with the required qualification at 60% or above");
    render();
  } catch (e) { toast(e.message || "Auto-shortlist failed", "error"); }
}

async function setRecStatus(jobId, pid, status) {
  try {
    await apiFetch(`/api/recruiter/jobs/${jobId}/candidates/${pid}/status`, { method: "PATCH", json: { status } });
    delete API_STATE.recData[jobId];
    toast(`Candidate moved to ${status}`);
    render();
  } catch (e) { toast(e.message || "Failed to update status", "error"); render(); }
}

function editRecJob(jobId) {
  const job = (API_STATE.recJobs || []).find(j => j.id === jobId);
  if (!job) return;
  UI.recEditingJob = job;
  go("post");
}

async function delRecJob(jobId) {
  if (!confirm("Delete this job posting?")) return;
  try {
    await apiFetch(`/api/jobs/private/${jobId}`, { method: "DELETE" });
    API_STATE.recJobs = null; API_STATE.adminPrivJobs = null; API_STATE.adminStats = null;
    delete API_STATE.recData[jobId];
    await refreshPublicCatalog();
    toast("Job posting deleted");
    render();
  } catch (e) { toast(e.message || "Delete failed", "error"); }
}

function pPost() {
  if (!S.user || !["recruiter", "admin"].includes(S.role)) {
    return pageHeader("My jobs", "Create a job posting", "") + signInCard("Recruiter access required", "Sign in as a recruiter to publish job postings.", "recruiter", "post");
  }
  const ed = UI.recEditingJob;
  return `
    ${pageHeader("My jobs", ed ? "Edit job posting" : `Create a job <em class="accent-word">posting</em>`, "Published postings go straight into candidate matching and the career directory.")}
    <div class="card" style="max-width:860px">
      <div class="row">
        <div class="field"><label for="pj_t">Job title</label><input id="pj_t" value="${esc(ed ? ed.title : "")}" placeholder="e.g. FastAPI Backend Engineer"></div>
        <div class="field"><label for="pj_c">Company name</label><input id="pj_c" value="${esc(ed ? ed.companyName : "")}" placeholder="e.g. Acme Systems"></div>
      </div>
      <div class="row">
        <div class="field"><label for="pj_d">Department</label><input id="pj_d" value="${esc(ed ? ed.dept : "")}" placeholder="e.g. Finance"></div>
        <div class="field"><label for="pj_l">Location</label><input id="pj_l" value="${esc(ed ? ed.location : "")}" placeholder="e.g. Pune"></div>
      </div>
      <div class="row">
        <div class="field"><label for="pj_lv">Seniority level</label><select id="pj_lv">${LEVELS.map((l, i) => `<option value="${i}" ${(ed ? ed.level : 1) === i ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></div>
        <div class="field"><label for="pj_x">Min experience (yrs)</label><input id="pj_x" type="number" min="0" step="0.5" value="${ed ? ed.minExp : 0}"></div>
        <div class="field"><label for="pj_s1">Salary min (LPA)</label><input id="pj_s1" type="number" min="0" value="${ed ? ed.salary[0] : ""}" placeholder="Leave empty if not disclosed"></div>
        <div class="field"><label for="pj_s2">Salary max (LPA)</label><input id="pj_s2" type="number" min="0" value="${ed ? ed.salary[1] : ""}" placeholder="Leave empty if not disclosed"></div>
      </div>
      <div class="field"><label for="pj_sk">Required skills</label><input id="pj_sk" value="${esc(ed ? ed.skills.join(", ") : "")}" placeholder="python, fastapi, sql, docker"><span class="hint">Comma separated</span></div>
      <div class="field"><label for="pj_deg">Preferred qualifications</label><select id="pj_deg" multiple size="6">${allDegrees().map(d => `<option value="${esc(d.id)}" ${(ed ? ed.degrees : DG.CS).includes(d.id) ? "selected" : ""}>${esc(d.name)}</option>`).join("")}</select><span class="hint">Hold Ctrl / Cmd to select several</span></div>
      <div class="field"><label for="pj_desc">Job description</label><textarea id="pj_desc" rows="4" placeholder="Responsibilities and requirements…">${esc(ed ? ed.desc : "")}</textarea></div>
      <div class="row">
        <button class="btn" onclick="saveRecJob()">${ed ? "Save changes" : "Publish & rank candidates"} ${icon("arrow-right", "icon-arrow")}</button>
        ${ed ? `<button class="btn ghost" onclick="UI.recEditingJob=null;go('recruiter')">Cancel</button>` : ""}
      </div>
    </div>
  `;
}

async function saveRecJob() {
  const v = id => ($("#" + id)?.value || "").trim();
  if (!v("pj_t") || !v("pj_c") || !v("pj_sk")) return toast("Title, company and skills are required.");
  if ((+v("pj_s1") || 0) > (+v("pj_s2") || 0)) return toast("Minimum salary cannot be higher than the maximum.", "error");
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
    API_STATE.recJobs = null; API_STATE.adminPrivJobs = null; API_STATE.adminStats = null;
    invalidateCaches();
    await refreshPublicCatalog();
    UI.recJob = res.job.id;
    UI.recTab = "ranking";
    toast(ed ? "Job posting updated" : "Job posting published");
    go("recruiter/ranking");
  } catch (e) { toast(e.message || "Failed to save job", "error"); }
}

// ------------------------------------------------------------- ADMIN ---------
const ADMIN_LOAD = {
  stats: ["/api/admin/stats", "adminStats", "platform statistics"], users: ["/api/admin/users", "adminUsers", "users"],
  private: ["/api/admin/jobs/private", "adminPrivJobs", "job records"], degrees: ["/api/admin/degrees", "adminDegrees", "degrees"],
  skills: ["/api/admin/skills", "adminSkills", "skills"], rules: ["/api/admin/rules", "adminRules", "rules"], sources: ["/api/admin/sources", "adminSources", "data sources"],
};
function ensureAdminData() {
  const spec = ADMIN_LOAD[UI.adminTab];
  if (!spec || !API_STATE.online || !getToken() || API_STATE[spec[1]]) return;
  loadInto("adm_" + UI.adminTab, "", () => apiFetch(spec[0]), res => { API_STATE[spec[1]] = res; });
}
function adminLoading(text, kind, n) {
  return loadError("adm_" + UI.adminTab, ADMIN_LOAD[UI.adminTab][2]) || loadingBlock(text, kind, n);
}

function pAdmin() {
  if (!S.user || S.role !== "admin") {
    return pageHeader("Admin", "Administrator console", "") + signInCard("Administrator access required", "Sign in as an admin to manage users, jobs and government notifications.", "admin", "admin");
  }
  if (API_STATE.booted && !API_STATE.online) return pageHeader("Admin", "Administrator console", "") + offlineBlock("The admin console");
  if (UI.adminTab === "kb") return pAdminKb();
  ensureAdminData();
  const st = API_STATE.adminStats;
  const tab = UI.adminTab;

  if (tab === "stats") {
    return `
      ${pageHeader("Admin dashboard", `Platform <em class="accent-word">overview</em>`, "Governance metrics across users, job catalogues and data sources.")}
      ${!st ? adminLoading("Loading platform statistics…", "tiles", 4) : `
        <div class="grid g3" data-stagger>
          ${statTile("Registered users", "users", st.users, "", { feature: true })}
          ${statTile("Candidate profiles", "user-check", st.candidates)}
          ${statTile("Private job records", "building-2", st.privateJobs, `${fmtNum(st.customJobs)} recruiter-posted`)}
          ${statTile("Govt notifications", "landmark", st.govtJobs)}
          ${statTile("Degrees / skills", "layers", `${fmtNum(st.degrees)} / ${fmtNum(st.skills)}`)}
          ${statTile("Tracked applications", "briefcase", st.applications)}
        </div>
        <div class="grid g4" style="margin-top:18px">
          ${[["admin/users", "users", "Manage users"], ["admin/private", "briefcase", "Moderate jobs"], ["admin/govt", "landmark", "Govt notifications"], ["admin/rules", "sliders-horizontal", "Eligibility rules"]].map(([h, ic, l]) =>
            `<a class="card interactive" href="#/${h}" style="display:flex;align-items:center;justify-content:space-between;color:var(--ink);text-decoration:none"><span class="row" style="gap:10px">${icon(ic)} <b class="small">${l}</b></span>${icon("arrow-right")}</a>`).join("")}
        </div>
      `}
    `;
  }

  if (tab === "users") {
    const users = API_STATE.adminUsers?.users;
    return `
      ${pageHeader("Users", "User management", "Change roles and activate or suspend accounts.")}
      ${!users ? adminLoading("Loading users…", "list", 3) : `
      <div class="table-wrap"><table><thead><tr><th>ID</th><th>Name</th><th>Email</th><th>Role</th><th>Status</th><th></th></tr></thead><tbody>
        ${users.map(u => `
          <tr>
            <td class="mono-num">${u.id}</td><td><div class="row" style="gap:10px;flex-wrap:nowrap"><span class="avatar" style="width:30px;height:30px;font-size:11px">${esc(initials(u.name))}</span><b>${esc(u.name)}</b></div></td><td class="small">${esc(u.email)}</td>
            <td><select class="input" style="padding:6px 10px" aria-label="Role for ${esc(u.name)}" onchange="admUpdateUser(${u.id},{role:this.value})">${["candidate", "recruiter", "admin"].map(r => `<option ${r === u.role ? "selected" : ""}>${r}</option>`).join("")}</select></td>
            <td><span class="badge ${u.is_active ? "direct" : "not-eligible"}"><span class="dot"></span>${u.is_active ? "Active" : "Suspended"}</span></td>
            <td><button class="btn ghost sm" onclick="admUpdateUser(${u.id},{is_active:${!u.is_active}})">${u.is_active ? "Deactivate" : "Activate"}</button></td>
          </tr>`).join("") || `<tr><td colspan="6" class="muted small">No users.</td></tr>`}
      </tbody></table></div>`}
    `;
  }

  if (tab === "private") {
    const jobs = API_STATE.adminPrivJobs?.jobs;
    return `
      ${pageHeader("Job management", "Private job records", "Audit and moderate catalogue and recruiter-posted openings.")}
      ${!jobs ? adminLoading("Loading job records…", "list", 3) : `
      <div class="table-wrap"><table><thead><tr><th>Title</th><th>Employer</th><th>Dept</th><th>Level</th><th>Record</th><th></th></tr></thead><tbody>
        ${jobs.slice(0, 60).map(j => `<tr><td><b>${esc(j.title)}</b></td><td class="small">${esc(j.companyName)}</td><td class="small">${esc(j.dept)}</td><td class="small">${esc(LEVELS[j.level])}</td><td>${recordTag("private", j)}</td><td><button class="btn text sm" onclick="admDelPriv('${jsq(j.id)}')">Delete</button></td></tr>`).join("")}
      </tbody></table></div>
      ${jobs.length > 60 ? `<p class="tiny muted" style="margin-top:10px">Showing the first 60 of ${fmtNum(jobs.length)} records.</p>` : ""}`}
    `;
  }

  if (tab === "govt") {
    return `
      ${pageHeader("Government recruitment", "Government notifications", "Add, update or remove notifications and their eligibility criteria.", `<button class="btn ghost" onclick="resetGovDefaults()">${icon("rotate-ccw")} Reset defaults</button>`)}
      <details class="card" style="margin-bottom:16px">
        <summary style="cursor:pointer;font-weight:600;display:flex;align-items:center;gap:8px">${icon("plus")} Add government notification</summary>
        <div style="margin-top:16px">
          <div class="row"><div class="field"><label for="ga_n">Recruitment name</label><input id="ga_n"></div><div class="field"><label for="ga_o">Organisation</label><input id="ga_o"></div><div class="field"><label for="ga_sec">Sector</label><input id="ga_sec" value="Central Govt"></div></div>
          <div class="field"><label for="ga_p">Posts</label><input id="ga_p"><span class="hint">Comma separated</span></div>
          <div class="row"><div class="field"><label for="ga_q">Minimum qualification</label><select id="ga_q"><option value="1">10th</option><option value="2">12th</option><option value="2.5">Diploma</option><option value="3" selected>Graduate</option><option value="4">Postgraduate</option></select></div><div class="field"><label for="ga_a1">Age min</label><input id="ga_a1" type="number" value="18"></div><div class="field"><label for="ga_a2">Age max</label><input id="ga_a2" type="number" value="30"></div><div class="field"><label for="ga_r">Category relaxation</label><select id="ga_r"><option value="1">Yes</option><option value="0">No</option></select></div></div>
          <div class="row"><div class="field"><label for="ga_s">Skills</label><input id="ga_s" value="quantitative aptitude, reasoning, english, general awareness"></div><div class="field"><label for="ga_pay">Pay</label><input id="ga_pay" value="Level 4"></div><div class="field"><label for="ga_v">Vacancies</label><input id="ga_v" type="number" value="100"></div></div>
          <button class="btn" onclick="addGov()">Save notification</button>
        </div>
      </details>
      <div class="table-wrap"><table><thead><tr><th>Notification</th><th>Qualification</th><th>Age range</th><th>Vacancies</th><th>Official source</th><th></th></tr></thead><tbody>
        ${S.govt.map(g => `<tr><td><b>${esc(g.name)}</b><div class="tiny muted">${esc(g.org)}</div></td><td class="small">${esc(g.qual.text)}</td><td><div class="row" style="gap:6px;flex-wrap:nowrap"><input class="input" type="number" aria-label="Minimum age for ${esc(g.name)}" style="width:70px;padding:6px 8px" value="${g.age[0]}" onchange="updGov('${jsq(g.id)}',0,this.value)"> – <input class="input" type="number" aria-label="Maximum age for ${esc(g.name)}" style="width:70px;padding:6px 8px" value="${g.age[1]}" onchange="updGov('${jsq(g.id)}',1,this.value)"></div></td><td class="mono-num">${fmtNum(g.vac)}</td><td class="tiny muted">${esc(govtOfficialSource(g.org))}</td><td><button class="btn text sm" onclick="removeGov('${jsq(g.id)}')">Remove</button></td></tr>`).join("")}
      </tbody></table></div>
    `;
  }

  if (tab === "degrees") {
    const degs = API_STATE.adminDegrees?.degrees;
    return `
      ${pageHeader("Job management", "Degrees & qualifications", "Manage degrees and the career-directory level they belong to.")}
      <div class="card" style="margin-bottom:16px">
        <div class="row"><div class="field"><label for="ad_id">Degree ID</label><input id="ad_id" placeholder="e.g. bsc_biotech"></div><div class="field"><label for="ad_name">Display name</label><input id="ad_name" placeholder="B.Sc Biotechnology"></div><div class="field"><label for="ad_lv">Level</label><input id="ad_lv" type="number" step="0.5" value="3"></div><div class="field"><label for="ad_b">Directory level</label><select id="ad_b"><option value="sslc">SSLC</option><option value="plus2_sci">Plus Two Science</option><option value="plus2_com">Plus Two Commerce</option><option value="plus2_hum">Plus Two Humanities</option><option value="iti">ITI</option><option value="diploma">Diploma</option><option value="ug" selected>Undergraduate</option><option value="pg">Postgraduate</option><option value="phd">PhD</option></select></div></div>
        <button class="btn sm" onclick="admAddDegree()">${icon("plus")} Add degree</button>
      </div>
      ${!degs ? adminLoading("Loading degrees…", "list", 3) : `
      <div class="table-wrap"><table><thead><tr><th>ID</th><th>Name</th><th>Group</th><th>Level bucket</th><th>Level</th><th></th></tr></thead><tbody>
        ${degs.map(d => `<tr><td class="small"><code>${esc(d.id)}</code></td><td><b>${esc(d.name)}</b></td><td class="small">${esc(d.group)}</td><td><span class="badge info">${esc(d.categoryBucket)}</span></td><td class="mono-num">${d.level}</td><td><button class="btn text sm" onclick="admDelDegree('${jsq(d.id)}')">Remove</button></td></tr>`).join("")}
      </tbody></table></div>`}
    `;
  }

  if (tab === "skills") {
    const skills = API_STATE.adminSkills?.skills;
    return `
      ${pageHeader("Job management", "Skill catalogue", `Canonical skills and extraction synonyms${skills ? ` · ${fmtNum(skills.length)} total` : ""}.`)}
      <div class="card" style="margin-bottom:16px">
        <div class="row"><div class="field"><label for="as_id">Canonical skill</label><input id="as_id" placeholder="e.g. graphql"></div><div class="field" style="flex:2"><label for="as_syn">Synonyms</label><input id="as_syn" placeholder="graphql, apollo graphql"></div><div class="field"><label for="as_cat">Category</label><input id="as_cat" value="Technical"></div></div>
        <button class="btn sm" onclick="admAddSkill()">${icon("plus")} Add skill</button>
      </div>
      ${!skills ? adminLoading("Loading skills…", "list", 3) : `
      <div class="table-wrap"><table><thead><tr><th>Skill</th><th>Synonyms</th><th>Category</th><th></th></tr></thead><tbody>
        ${skills.slice(0, 80).map(s => `<tr><td><b>${esc(s.id)}</b></td><td class="small muted">${esc(s.synonyms.join(", "))}</td><td class="small">${esc(s.category)}</td><td><button class="btn text sm" onclick="admDelSkill('${jsq(s.id)}')">Delete</button></td></tr>`).join("")}
      </tbody></table></div>`}
    `;
  }

  if (tab === "rules") {
    const rules = API_STATE.adminRules?.rules;
    return `
      ${pageHeader("Government recruitment", "Eligibility rules", "Age relaxation, seniority thresholds and matching weights.")}
      ${!rules ? adminLoading("Loading rules…", "list", 2) : rules.map(r => `
        <div class="card" style="margin-bottom:12px">
          <h3 class="card-title" style="margin-bottom:4px">${esc(r.name)}</h3>
          <p class="small muted" style="margin-top:0">${esc(r.description)}</p>
          <label class="sr-only" for="rl_${esc(r.ruleKey)}">Rule value for ${esc(r.name)}</label>
          <textarea class="input" id="rl_${esc(r.ruleKey)}" ${r.readOnly ? "readonly" : ""} rows="3" style="width:100%;font-family:ui-monospace,Consolas,monospace">${esc(JSON.stringify(r.value))}</textarea>
          ${r.readOnly ? "" : `<button class="btn sm" style="margin-top:10px" onclick="admSaveRule('${jsq(r.ruleKey)}')">Save rule</button>`}
        </div>`).join("")}
    `;
  }

  const sources = API_STATE.adminSources?.sources;
  return `
    ${pageHeader("Government recruitment", "Data sources", "Official public and employer recruitment sources.")}
    <div class="card" style="margin-bottom:16px">
      <div class="row"><div class="field"><label for="ds_n">Source name</label><input id="ds_n" placeholder="e.g. State PSC portal"></div><div class="field"><label for="ds_s">Sector</label><input id="ds_s" value="Government"></div><div class="field"><label for="ds_u">URL</label><input id="ds_u" placeholder="https://…"></div></div>
      <button class="btn sm" onclick="admAddSource()">${icon("plus")} Add data source</button>
    </div>
    ${!sources ? adminLoading("Loading sources…", "list", 2) : `
    <div class="table-wrap"><table><thead><tr><th>Source</th><th>Sector</th><th>Sync mode</th><th>Status</th><th></th></tr></thead><tbody>
      ${sources.map(s => `<tr><td><b>${esc(s.name)}</b><div class="tiny muted">${esc(s.url)}</div></td><td class="small">${esc(s.sector)}</td><td class="small">${esc(s.syncMode)}</td><td><span class="badge direct"><span class="dot"></span>${esc(s.status)}</span></td><td><button class="btn text sm" onclick="admDelSource('${jsq(s.id)}')">Remove</button></td></tr>`).join("")}
    </tbody></table></div>`}
  `;
}

async function admUpdateUser(uid, patch) {
  try {
    await apiFetch(`/api/admin/users/${uid}`, { method: "PATCH", json: patch });
    API_STATE.adminUsers = null;
    toast("User updated");
    render();
  } catch (e) { toast(e.message || "Update failed", "error"); render(); }
}
async function admDelPriv(id) {
  if (!confirm("Delete this private job from the catalogue?")) return;
  try {
    await apiFetch(`/api/jobs/private/${id}`, { method: "DELETE" });
    API_STATE.adminPrivJobs = null; API_STATE.adminStats = null;
    await refreshPublicCatalog();
    toast("Private job removed");
    render();
  } catch (e) { toast(e.message || "Delete failed", "error"); }
}
async function addGov() {
  const v = id => ($("#" + id)?.value || "").trim();
  if (!v("ga_n") || !v("ga_o")) return toast("Name and organisation are required.");
  const min = +v("ga_q"), labels = { 1: "10th pass", 2: "12th pass", 2.5: "Diploma", 3: "Any graduate", 4: "Postgraduate" };
  try {
    const res = await apiFetch("/api/admin/govt", { method: "POST", json: { name: v("ga_n"), org: v("ga_o"), posts: v("ga_p").split(",").map(s => s.trim()).filter(Boolean), sector: v("ga_sec") || "Govt", qual: { min, text: labels[min] }, age: [+v("ga_a1"), +v("ga_a2")], noRelax: v("ga_r") === "0", skills: v("ga_s").split(",").map(s => s.trim()).filter(Boolean), pay: v("ga_pay"), vac: +v("ga_v") || 0 } });
    S.govt.unshift(res.govtJob); API_STATE.adminStats = null; invalidateCaches(); saveState(); toast("Notification added"); render();
  } catch (e) { toast(e.message || "Failed", "error"); }
}
async function updGov(id, idx, val) {
  const g = S.govt.find(x => x.id === id);
  if (!g) return;
  const age = g.age.slice();
  age[idx] = +val;
  try { await apiFetch(`/api/admin/govt/${id}`, { method: "PUT", json: { age } }); g.age = age; invalidateCaches(); saveState(); toast("Age limit saved"); } catch (e) { toast(e.message || "Failed", "error"); render(); }
}
async function removeGov(id) {
  if (!confirm("Remove this government notification?")) return;
  try { await apiFetch(`/api/admin/govt/${id}`, { method: "DELETE" }); S.govt = S.govt.filter(x => x.id !== id); API_STATE.adminStats = null; invalidateCaches(); saveState(); toast("Removed"); render(); } catch (e) { toast(e.message || "Failed", "error"); }
}
async function resetGovDefaults() {
  if (!confirm("Reset government notifications to defaults?")) return;
  try { const res = await apiFetch("/api/admin/govt/reset", { method: "POST" }); S.govt = res.jobs; API_STATE.adminStats = null; invalidateCaches(); saveState(); toast("Reset complete"); render(); } catch (e) { toast(e.message || "Failed", "error"); }
}
async function admAddDegree() {
  const id = ($("#ad_id")?.value || "").trim(), name = ($("#ad_name")?.value || "").trim();
  if (!id || !name) return toast("Degree ID and name are required.");
  try { await apiFetch("/api/admin/degrees", { method: "POST", json: { id, name, level: +($("#ad_lv")?.value || 3), group: "Custom", categoryBucket: $("#ad_b")?.value || "ug" } }); API_STATE.adminDegrees = null; API_STATE.adminStats = null; await refreshPublicCatalog(); toast("Degree added"); render(); } catch (e) { toast(e.message || "Failed", "error"); }
}
async function admDelDegree(id) {
  try { await apiFetch(`/api/admin/degrees/${id}`, { method: "DELETE" }); API_STATE.adminDegrees = null; API_STATE.adminStats = null; await refreshPublicCatalog(); toast("Degree removed"); render(); } catch (e) { toast(e.message || "Failed", "error"); }
}
async function admAddSkill() {
  const id = ($("#as_id")?.value || "").trim();
  if (!id) return toast("Skill name is required.");
  const syns = ($("#as_syn")?.value || "").split(",").map(s => s.trim()).filter(Boolean);
  try { await apiFetch("/api/admin/skills", { method: "POST", json: { id, synonyms: syns, category: $("#as_cat")?.value || "Technical" } }); API_STATE.adminSkills = null; API_STATE.adminStats = null; toast("Skill added"); render(); } catch (e) { toast(e.message || "Failed", "error"); }
}
async function admDelSkill(id) {
  try { await apiFetch(`/api/admin/skills/${encodeURIComponent(id)}`, { method: "DELETE" }); API_STATE.adminSkills = null; API_STATE.adminStats = null; toast("Skill deleted"); render(); } catch (e) { toast(e.message || "Failed", "error"); }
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
  if (!name) return toast("Source name is required.");
  try { await apiFetch("/api/admin/sources", { method: "POST", json: { name, sector: $("#ds_s")?.value || "Government", url: $("#ds_u")?.value || "" } }); API_STATE.adminSources = null; API_STATE.adminStats = null; toast("Data source added"); render(); } catch (e) { toast(e.message || "Failed", "error"); }
}
async function admDelSource(id) {
  try { await apiFetch(`/api/admin/sources/${id}`, { method: "DELETE" }); API_STATE.adminSources = null; API_STATE.adminStats = null; toast("Source removed"); render(); } catch (e) { toast(e.message || "Failed", "error"); }
}

// ------------------------------------------------------------- SETTINGS ------
function prefSwitch(key, label, desc) {
  const st = S.settings;
  return `<label class="toggle-row" for="pref_${key}">
    <span><span style="font-weight:550">${label}</span>${desc ? `<span class="tiny muted" style="display:block">${desc}</span>` : ""}</span>
    <span class="switch"><input type="checkbox" id="pref_${key}" ${st[key] ? "checked" : ""} onchange="saveSettingsPref({${key}:this.checked})"><span class="track"></span></span>
  </label>`;
}

function pSettings() {
  const kicker = S.role === "candidate" ? "Profile" : S.role === "admin" ? "Settings" : "Profile";
  if (!S.user) return pageHeader(kicker, "Account settings", "") + signInCard("Sign in to manage your account", "Account, theme, notification and privacy settings are saved to your account.");
  const st = S.settings;
  return `
    ${pageHeader(kicker, "Account settings", "Credentials, appearance, notifications and privacy.", `<button class="btn danger sm" onclick="logoutUser()">${icon("log-out")} Sign out</button>`)}
    <div class="grid g2" data-stagger>
      <div class="card">
        <h3 class="card-title" style="margin-bottom:16px">Account</h3>
        <div class="field"><label for="set_name">Full name</label><input id="set_name" autocomplete="name" value="${esc(S.user.name)}"></div>
        <div class="field"><label for="set_email">Email</label><input id="set_email" type="email" autocomplete="email" value="${esc(S.user.email)}"></div>
        <button class="btn sm" onclick="saveAccountInfo()">Save account</button>

        <h3 class="card-title" style="margin:28px 0 12px">E-mail verification</h3>
        ${verifyCard()}

        <h3 class="card-title" style="margin:28px 0 16px">Password</h3>
        ${S.user.has_password === false
          ? `<p class="small muted" style="margin:0 0 12px">You sign in with Google or GitHub. Set a password if you also want to sign in with your email.</p>`
          : `<div class="field"><label for="set_curp">Current password</label><input id="set_curp" type="password" autocomplete="current-password"></div>`}
        <div class="field"><label for="set_newp">New password</label><input id="set_newp" type="password" autocomplete="new-password" placeholder="Minimum 8 characters"></div>
        <button class="btn ghost sm" onclick="updatePassword()">${S.user.has_password === false ? "Set password" : "Change password"}</button>
        ${connectedAccounts()}
      </div>

      <div class="card">
        <h3 class="card-title" style="margin-bottom:14px">Appearance</h3>
        <div class="tabs" role="radiogroup" aria-label="Theme" style="margin-bottom:22px">
          <button role="radio" aria-checked="${st.theme === "light"}" class="${st.theme === "light" ? "on" : ""}" onclick="setThemePref('light')">${icon("sun")} Light</button>
          <button role="radio" aria-checked="${st.theme === "dark"}" class="${st.theme === "dark" ? "on" : ""}" onclick="setThemePref('dark')">${icon("moon")} Dark</button>
        </div>

        <h3 class="card-title" style="margin-bottom:4px">Notifications</h3>
        ${prefSwitch("email_notifications", "Email digest", "A summary of new matches and activity")}
        ${prefSwitch("job_alerts", "New matching job alerts", "")}
        ${prefSwitch("application_updates", "Recruiter status updates", "")}

        <h3 class="card-title" style="margin:22px 0 4px">Privacy</h3>
        ${prefSwitch("profile_visible", "Visible in recruiter searches", "Off by default. When on, recruiters can find a limited version of your profile (skills, education, experience; no resume text, age, category or disability). Recruiters always see the applications you send them.")}
        ${prefSwitch("allow_recruiter_contact", "Show my e-mail and phone to recruiters who find me", "Only applies while you are visible in recruiter searches.")}
        <label class="toggle-row" for="pref_ai_consent">
          <span><span style="font-weight:550">AI assistance</span><span class="tiny muted" style="display:block">Sends a redacted copy of your resume and profile (no name, email, phone, age or category) to an external AI provider for reviews, roadmaps and interview prep. Off by default; you can withdraw at any time.${st.ai_consent_at ? ` Consent given ${esc(new Date(st.ai_consent_at).toLocaleDateString())}.` : ""}</span></span>
          <span class="switch"><input type="checkbox" id="pref_ai_consent" ${st.ai_consent ? "checked" : ""} onchange="setAiConsent(this.checked, this)"><span class="track"></span></span>
        </label>

        ${demoEnabled() ? `<div style="border-top:1px solid var(--line);padding-top:16px;margin-top:16px">
          <div class="eyebrow-text" style="margin-bottom:10px">Switch demo workspace</div>
          <div class="row">
            <button class="btn soft sm" onclick="demoLogin('candidate','overview')">Candidate</button>
            <button class="btn soft sm" onclick="demoLogin('recruiter','recruiter')">Recruiter</button>
            <button class="btn soft sm" onclick="demoLogin('admin','admin')">Admin</button>
          </div>
        </div>` : ""}
      </div>
    </div>
    ${dangerZone()}
  `;
}

// Google / GitHub sign-in methods of this account
function connectedAccounts() {
  if (!S.user || isDemoUser() || !socialProviders().length) return "";
  if (!API_STATE.identities) loadIdentities();
  return `<h3 class="card-title" style="margin:28px 0 12px">Connected accounts</h3>
    <div id="socialError" role="alert">${socialErrorHtml()}</div>
    <div id="identityList">${identityRows()}</div>`;
}

function identityRows() {
  if (!API_STATE.identities) return `<p class="small muted">Loading…</p>`;
  if (API_STATE.identities.error) return `<p class="small muted">Couldn't load your connected accounts. <button class="btn text sm" onclick="loadIdentities()">Try again</button></p>`;
  return socialProviders().map(p => {
    const row = API_STATE.identities.list.find(i => i.provider === p);
    const label = SOCIAL[p].label;
    return `<div class="identity-row">${SOCIAL[p].logo}
      <span class="identity-text"><strong>${label}</strong><span class="tiny muted">${row ? esc(row.email) : "Not connected"}</span></span>
      ${row
        ? `<button class="btn ghost sm" onclick="socialUnlink('${p}')" aria-label="Disconnect ${label}">Disconnect</button>`
        : `<button class="btn ghost sm" data-social="${p}" onclick="socialStart('${p}', true)"><span>Connect ${label}</span></button>`}
    </div>`;
  }).join("");
}

async function loadIdentities() {
  if (API_STATE.loading.has("identities") || !getToken()) return;
  API_STATE.loading.add("identities");
  const tok = getToken();
  try {
    const res = await apiFetch("/api/auth/oauth/identities");
    if (tok === getToken()) API_STATE.identities = { list: res.identities };
  } catch {
    if (tok === getToken()) API_STATE.identities = { error: true };
  }
  API_STATE.loading.delete("identities");
  const box = $("#identityList"); // only this list: never reset half-typed form fields
  if (box) box.innerHTML = identityRows();
}

async function socialUnlink(provider) {
  setSocialError("");
  try {
    await apiFetch(`/api/auth/oauth/${provider}`, { method: "DELETE" });
    toast(`${SOCIAL[provider].label} disconnected`);
  } catch (e) { setSocialError(e.message || "Could not disconnect the account."); }
  await loadIdentities();
}

async function saveAccountInfo() {
  const name = ($("#set_name")?.value || "").trim();
  const email = ($("#set_email")?.value || "").trim();
  const body = { name, email };
  if (S.user && email.toLowerCase() !== (S.user.email || "").toLowerCase()) {
    // the server requires re-authentication to change the sign-in e-mail
    // (accounts without a password need a recent Google/GitHub sign-in instead)
    if (S.user.has_password !== false) {
      const pw = prompt("Enter your current password to change your sign-in e-mail:");
      if (!pw) return;
      body.current_password = pw;
    }
  }
  try {
    const res = await apiFetch("/api/auth/account", { method: "PUT", json: body });
    if (body.current_password) UI.verify = null;
    S.user = res.user;
    saveState();
    toast("Account updated");
    render();
  } catch (e) { toast(e.message || "Could not update account", "error"); }
}

async function updatePassword() {
  const current_password = $("#set_curp")?.value || "";
  const new_password = $("#set_newp")?.value || "";
  const noPassword = S.user && S.user.has_password === false;
  if ((!noPassword && !current_password) || new_password.length < 8) {
    return toast(noPassword ? "Please enter a new password of at least 8 characters." : "Please enter your current password and an 8+ character new password.");
  }
  try {
    const res = await apiFetch("/api/auth/change-password", { method: "POST", json: { current_password, new_password } });
    if (res && res.access_token) setToken(res.access_token); // other sessions were signed out
    toast("Password updated");
    if (noPassword) { S.user.has_password = true; saveState(); return render(); }
    $("#set_curp").value = ""; $("#set_newp").value = "";
  } catch (e) { toast(e.message || "Password change failed", "error"); }
}

async function setThemePref(theme) {
  applyTheme(theme);
  await saveSettingsPref({ theme });
  render();
}

async function saveSettingsPref(patch) {
  const previous = S.settings;
  S.settings = Object.assign({}, S.settings, patch);
  saveState();
  if (API_STATE.online && getToken()) {
    try {
      const res = await apiFetch("/api/settings", { method: "PUT", json: patch });
      S.settings = res.settings;
      saveState();
      toast("Preferences saved");
    } catch (e) {
      S.settings = previous; // a consent or privacy switch must never show a state that was not saved
      applyTheme(S.settings.theme);
      toast(e.message || "Failed to save settings", "error");
      render();
    }
  }
}

// ------------------------------------------------------------- NOTIFICATIONS -
const NOTIF_PAGE = 30;
const NOTIF_KIND = {
  application_submitted: ["send", "Application"],
  application_status: ["clipboard-check", "Status update"],
  recruiter_new_applicant: ["user-plus", "New applicant"],
};

function timeAgo(iso) {
  if (!iso) return "";
  const t = new Date(iso).getTime();
  if (isNaN(t)) return "";
  const s = Math.max(0, Math.round((Date.now() - t) / 1000));
  if (s < 60) return "Just now";
  const m = Math.round(s / 60);
  if (m < 60) return `${m} min ago`;
  const h = Math.round(m / 60);
  if (h < 24) return `${h} h ago`;
  const d = Math.round(h / 24);
  if (d < 7) return `${d} day${d === 1 ? "" : "s"} ago`;
  return new Date(t).toLocaleDateString();
}

// Only in-app routes are followed; anything else in a link is ignored
function safeAppLink(link) {
  return typeof link === "string" && /^#\/[a-z0-9/_-]*$/i.test(link) ? link : "";
}

async function ensureNotifications(more = false) {
  const key = UI.notifFilter;
  if (!more && API_STATE.notifs && API_STATE.notifKey === key) return;
  if (API_STATE.loading.has("notifs")) return;
  API_STATE.loading.add("notifs");
  API_STATE.notifError = "";
  const offset = more && API_STATE.notifs ? API_STATE.notifs.items.length : 0;
  try {
    const res = await apiFetch(`/api/notifications?limit=${NOTIF_PAGE}&offset=${offset}${key === "unread" ? "&unread_only=true" : ""}`);
    const items = more && API_STATE.notifs ? API_STATE.notifs.items.concat(res.notifications) : res.notifications;
    API_STATE.notifs = { items, total: res.total };
    API_STATE.notifKey = key;
    API_STATE.notifUnread = res.unread || 0;
  } catch (e) {
    if (e.status === 401) return clearSession("Your session has ended. Please sign in again.");
    API_STATE.notifError = e.message || "Could not load notifications";
  } finally {
    API_STATE.loading.delete("notifs");
  }
  markFresh();
  render();
}

function setNotifFilter(f) {
  if (UI.notifFilter === f) return;
  UI.notifFilter = f;
  API_STATE.notifs = null; API_STATE.notifKey = "";
  render();
}

function notifItem(n) {
  const [ic, label] = NOTIF_KIND[n.kind] || ["bell", "Update"];
  const link = safeAppLink(n.link);
  return `<li class="notif-item ${n.read ? "" : "unread"}" data-notif="${n.id}">
    <span class="notif-icon" aria-hidden="true">${icon(ic)}</span>
    <div class="notif-body">
      <div class="notif-meta"><span class="eyebrow-text">${esc(label)}</span><span class="tiny muted">${esc(timeAgo(n.createdAt))}</span>
        ${n.read ? "" : `<span class="notif-dot" aria-hidden="true"></span><span class="sr-only">Unread</span>`}</div>
      <h3 class="notif-title">${esc(n.title)}</h3>
      ${n.body ? `<p class="small muted notif-text">${esc(n.body)}</p>` : ""}
      <div class="row notif-actions">
        ${link ? `<button class="btn soft sm" onclick="openNotification(${n.id})">${icon("arrow-right")} Open</button>` : ""}
        ${n.read ? "" : `<button class="btn ghost sm" onclick="markNotificationRead(${n.id})" aria-label="Mark “${esc(n.title)}” as read">${icon("check")} Mark as read</button>`}
      </div>
    </div>
  </li>`;
}

function pNotifications() {
  const head = (actions = "") => pageHeader("Account", "Notifications", "Updates about your applications and postings. Your e-mail preferences are in Account settings.", actions);
  if (!S.user) return head() + signInCard("Sign in to see your notifications", "Application submissions, recruiter status changes and new applicants appear here.");
  if (!API_STATE.online) return head() + offlineBlock("Notifications");

  const unread = API_STATE.notifUnread;
  const actions = `<button class="btn ghost sm" onclick="markAllNotificationsRead(this)" ${unread ? "" : "disabled"}>${icon("check-check")} Mark all as read</button>
    <button class="btn ghost sm" onclick="go('settings')">${icon("settings")} Preferences</button>`;
  const tabs = `<div class="tabs" role="tablist" aria-label="Filter notifications">
    <button role="tab" aria-selected="${UI.notifFilter === "all"}" class="${UI.notifFilter === "all" ? "on" : ""}" onclick="setNotifFilter('all')">All</button>
    <button role="tab" aria-selected="${UI.notifFilter === "unread"}" class="${UI.notifFilter === "unread" ? "on" : ""}" onclick="setNotifFilter('unread')">Unread${unread ? ` (${unread})` : ""}</button>
  </div>`;

  let body;
  const data = API_STATE.notifs && API_STATE.notifKey === UI.notifFilter ? API_STATE.notifs : null;
  if (API_STATE.notifError && !data) {
    body = `<div class="card empty-state error-state" role="alert">
      <div class="empty-icon">${icon("triangle-alert", "icon-lg")}</div>
      <h3>Couldn't load notifications</h3>
      <p class="small" style="max-width:420px;margin:0 auto 18px">${esc(API_STATE.notifError)}</p>
      <button class="btn" onclick="API_STATE.notifError='';ensureNotifications()">${icon("refresh-cw")} Try again</button>
    </div>`;
  } else if (!data) {
    ensureNotifications();
    body = loadingBlock("Loading notifications…", "list", 3);
  } else if (!data.items.length) {
    const hint = S.role === "recruiter"
      ? "You'll be notified here when a candidate applies to one of your postings."
      : S.role === "admin" ? "Account and platform notifications will appear here."
      : "You'll be notified here when you apply for a job and when a recruiter updates your application.";
    body = UI.notifFilter === "unread"
      ? emptyBlock("You're all caught up", "No unread notifications.", "check-check", `<button class="btn ghost" onclick="setNotifFilter('all')">Show all notifications</button>`)
      : emptyBlock("No notifications yet", hint, "bell-off");
  } else {
    const more = data.items.length < data.total;
    body = `<ul class="notif-list card" aria-label="Notifications">${data.items.map(notifItem).join("")}</ul>
      ${more ? `<div class="row" style="justify-content:center;margin-top:16px"><button class="btn ghost" onclick="loadMoreNotifications(this)">Show more (${data.total - data.items.length} older)</button></div>` : ""}`;
  }
  return head(actions) + tabs + `<div aria-live="polite">${body}</div>`;
}

async function loadMoreNotifications(btn) {
  if (btn) { btn.disabled = true; btn.textContent = "Loading…"; }
  await ensureNotifications(true);
}

function applyReadLocally(id) {
  const d = API_STATE.notifs;
  if (!d) return;
  const n = d.items.find(x => x.id === id);
  if (n && !n.read) {
    n.read = true;
    API_STATE.notifUnread = Math.max(0, API_STATE.notifUnread - 1);
    if (UI.notifFilter === "unread") { d.items = d.items.filter(x => x.id !== id); d.total = Math.max(0, d.total - 1); }
  }
}

async function markNotificationRead(id) {
  try {
    await apiFetch(`/api/notifications/${id}/read`, { method: "POST" });
    applyReadLocally(id);
    render();
  } catch (e) {
    if (e.status === 404) { API_STATE.notifs = null; render(); return toast("That notification no longer exists", "error"); }
    toast(e.message || "Could not mark as read", "error");
  }
}

async function markAllNotificationsRead(btn) {
  if (btn) btn.disabled = true;
  try {
    const res = await apiFetch("/api/notifications/read-all", { method: "POST" });
    API_STATE.notifUnread = 0;
    if (API_STATE.notifs) {
      API_STATE.notifs.items.forEach(n => { n.read = true; });
      if (UI.notifFilter === "unread") API_STATE.notifs = { items: [], total: 0 };
    }
    toast(res.updated ? `Marked ${res.updated} notification${res.updated === 1 ? "" : "s"} as read` : "Nothing to mark");
    render();
  } catch (e) {
    if (btn) btn.disabled = false;
    toast(e.message || "Could not mark notifications as read", "error");
  }
}

async function openNotification(id) {
  const n = API_STATE.notifs && API_STATE.notifs.items.find(x => x.id === id);
  if (!n) return;
  const link = safeAppLink(n.link);
  if (!n.read) {
    try { await apiFetch(`/api/notifications/${id}/read`, { method: "POST" }); applyReadLocally(id); } catch {}
  }
  if (link) go(link.slice(2)); else render();
}

// ------------------------------------------------------------- E-MAIL VERIFY -
function isDemoUser() { return !!(S.user && /@talentlens\.demo$/i.test(S.user.email || "")); }

function verifyCard() {
  if (!S.user) return "";
  if (S.user.email_verified) {
    return `<div class="verify-panel ok" id="verifyPanel">
      <div class="row" style="gap:8px;align-items:center"><span class="badge ok">${icon("badge-check")} Verified</span>
      <span class="tiny muted">${esc(S.user.email)}</span></div>
      ${UI.verify && UI.verify.kind === "ok" ? `<p class="small" role="status" style="margin:10px 0 0">${esc(UI.verify.msg)}</p>` : ""}
    </div>`;
  }
  const v = UI.verify || {};
  const required = API_STATE.health && API_STATE.health.emailVerificationRequired;
  const msg = v.msg ? `<div class="notice ${v.kind === "error" ? "" : "info"} verify-msg" role="${v.kind === "error" ? "alert" : "status"}">${icon(v.kind === "error" ? "circle-alert" : "info")}<span>${esc(v.msg)}</span></div>` : "";
  return `<div class="verify-panel" id="verifyPanel">
    <div class="row" style="gap:8px;align-items:center"><span class="badge verify">${icon("mail-warning")} Not verified</span>
      <span class="tiny muted">${esc(S.user.email)}</span></div>
    <p class="small muted" style="margin:10px 0 12px">${required
      ? `Verify your e-mail to ${S.role === "candidate" ? "apply for jobs" : "publish job postings"}.`
      : "Verify your e-mail so we can reach you about your account and applications."}
      We'll send a 6-digit code that is valid for 24 hours.</p>
    ${msg}
    ${v.devCode ? `<p class="tiny muted" style="margin:8px 0 0">Development server, no e-mail provider: your code is <strong class="mono-num" id="verifyDevCode">${esc(v.devCode)}</strong></p>` : ""}
    ${v.sent ? `<div class="field" style="margin-top:12px"><label for="verify_code">Verification code</label>
        <input id="verify_code" inputmode="numeric" autocomplete="one-time-code" maxlength="6" pattern="[0-9]{6}" placeholder="6-digit code"
          onkeydown="if(event.key==='Enter')confirmVerification()"></div>` : ""}
    <div class="row">
      ${v.sent ? `<button class="btn sm" onclick="confirmVerification()" ${v.busy ? "disabled" : ""}>${v.busy === "confirm" ? "Checking…" : `${icon("check")} Verify`}</button>` : ""}
      <button class="btn ${v.sent ? "ghost" : ""} sm" onclick="requestVerification()" ${v.busy ? "disabled" : ""}>${v.busy === "send" ? "Sending…" : v.sent ? "Send a new code" : `${icon("mail")} Send verification code`}</button>
    </div>
  </div>`;
}

function setVerify(patch) {
  UI.verify = Object.assign({}, UI.verify || {}, patch);
  render();
  if (UI.verify.sent && !UI.verify.busy) { const el = $("#verify_code"); if (el && patch.focus) el.focus(); }
}

async function requestVerification() {
  setVerify({ busy: "send", msg: "", kind: "" });
  try {
    const res = await apiFetch("/api/auth/verify-email/request", { method: "POST" });
    if (res.verified) {
      S.user.email_verified = true; saveState();
      return setVerify({ busy: false, sent: false, msg: "Your e-mail is already verified.", kind: "ok" });
    }
    const msg = res.emailConfigured === false && !res.verificationCode
      ? "E-mail delivery is not configured on this server, so the code could not be sent. Please contact support."
      : `We sent a code to ${S.user.email}. It expires in 24 hours. Check your spam folder if you can't find it.`;
    setVerify({ busy: false, sent: true, msg, kind: res.emailConfigured === false && !res.verificationCode ? "error" : "info", devCode: res.verificationCode || "", focus: true });
  } catch (e) {
    if (e.status === 401) return clearSession("Your session has ended. Please sign in again.");
    setVerify({ busy: false, msg: e.status === 429 ? (e.message || "Too many codes requested. Try again later.") : (e.message || "Could not send the code. Try again."), kind: "error" });
  }
}

async function confirmVerification() {
  const code = ($("#verify_code")?.value || "").trim();
  if (!/^\d{6}$/.test(code)) return setVerify({ msg: "Enter the 6-digit code from the e-mail.", kind: "error", focus: true });
  setVerify({ busy: "confirm", msg: "", kind: "" });
  try {
    const res = await apiFetch("/api/auth/verify-email/confirm", { method: "POST", json: { code } });
    S.user = res.user || Object.assign({}, S.user, { email_verified: true });
    saveState();
    UI.verify = { msg: "Thanks, your e-mail address is verified.", kind: "ok" };
    toast("E-mail verified");
    render();
  } catch (e) {
    if (e.status === 401) return clearSession("Your session has ended. Please sign in again.");
    // expired or cancelled codes need a new one: drop the code field so "Send a new code" is the obvious action
    const dead = /expired|no longer|cancelled/i.test(e.message || "");
    setVerify({ busy: false, msg: e.message || "That code didn't work. Try again.", kind: "error", sent: !dead || !!UI.verify?.sent, devCode: dead ? "" : (UI.verify?.devCode || ""), focus: !dead });
  }
}

// ------------------------------------------------------------- DELETE ACCOUNT -
function deletionConsequences() {
  const common = [
    "Your sign-in, name, e-mail address, settings and consents",
    "Your notifications and AI assistant conversations",
  ];
  const byRole = {
    candidate: [
      "Your parsed profile and the resume text we extracted",
      "Your original resume file, from our file storage",
      "Your applications and their status in recruiters' pipelines. Recruiters will no longer see you",
    ],
    recruiter: [
      "Your job postings and their candidate pipelines (shortlists and statuses)",
      "Candidates who applied keep their own application history",
    ],
    admin: ["Your administrator access. Content you managed for the platform stays"],
  };
  return (byRole[S.role] || byRole.candidate).concat(common);
}

function dangerZone() {
  if (!S.user) return "";
  const demo = isDemoUser();
  return `<div class="card danger-zone" style="margin-top:18px">
    <div class="danger-row">
      <div>
        <h3 class="card-title" style="margin-bottom:4px">Delete account</h3>
        <p class="small muted" style="margin:0">Permanently delete your account and personal data. This can't be undone.</p>
        ${demo ? `<p class="tiny muted" style="margin:6px 0 0">Shared demo accounts can't be deleted.</p>` : ""}
      </div>
      <button class="btn danger sm" onclick="openDeleteAccount()" ${demo ? "disabled" : ""}>${icon("trash-2")} Delete account…</button>
    </div>
  </div>`;
}

function openDeleteAccount() {
  if (isDemoUser()) return toast("Shared demo accounts can't be deleted", "error");
  openModal(`
    <div class="modal-head row" style="justify-content:space-between;align-items:flex-start">
      <h2 style="margin:0;font-size:22px">Delete your account?</h2>
      <button class="btn ghost icon-only sm" onclick="closeModal()" aria-label="Close dialog">${icon("x")}</button>
    </div>
    <div class="notice" style="margin:14px 0" role="note">${icon("triangle-alert")}<span><strong>This is permanent.</strong> We can't restore your account or anything below once it's deleted.</span></div>
    <p class="small" style="margin:0 0 6px;font-weight:600">What will be deleted</p>
    <ul class="small delete-list">${deletionConsequences().map(t => `<li>${esc(t)}</li>`).join("")}</ul>
    <p class="tiny muted" style="margin:0 0 16px">E-mails we have already sent can't be recalled. Anonymous usage counts (no content, not linked to you) are kept. Copies in our database backups are removed when those backups expire.</p>
    ${S.user.has_password === false
      ? `<p class="small muted">Your account has no password, so we ask for a recent sign-in instead. If you signed in more than 15 minutes ago, sign out and back in with Google or GitHub first.</p>`
      : `<div class="field"><label for="del_pass">Current password</label><input id="del_pass" type="password" autocomplete="current-password" oninput="syncDeleteButton()"></div>`}
    <div class="field"><label for="del_confirm">Type <strong>DELETE</strong> to confirm</label><input id="del_confirm" autocomplete="off" autocapitalize="characters" spellcheck="false" oninput="syncDeleteButton()" onkeydown="if(event.key==='Enter')submitDeleteAccount()"></div>
    <div id="delError" role="alert"></div>
    <div class="row" style="justify-content:flex-end;margin-top:6px">
      <button class="btn ghost" onclick="closeModal()">Cancel</button>
      <button class="btn danger" id="delSubmit" onclick="submitDeleteAccount()" disabled>${icon("trash-2")} Delete my account</button>
    </div>`, false, "Delete account");
}

function syncDeleteButton() {
  const ok = (S.user?.has_password === false || ($("#del_pass")?.value || "").length > 0) && ($("#del_confirm")?.value || "").trim() === "DELETE";
  const b = $("#delSubmit");
  if (b && !b.dataset.busy) b.disabled = !ok;
}

async function submitDeleteAccount() {
  const current_password = $("#del_pass")?.value || "";
  const confirm = ($("#del_confirm")?.value || "").trim();
  const err = $("#delError");
  const btn = $("#delSubmit");
  if ((!current_password && S.user?.has_password !== false) || confirm !== "DELETE") return;
  if (btn) { btn.dataset.busy = "1"; btn.disabled = true; btn.textContent = "Deleting…"; }
  if (err) err.innerHTML = "";
  try {
    await apiFetch("/api/auth/account", { method: "DELETE", json: { current_password, confirm } });
    closeModal();
    localStorage.removeItem(STATE_KEY);
    clearSession("Your account and personal data have been deleted.");
  } catch (e) {
    if (e.status === 401) { closeModal(); return clearSession("Your session has ended. Please sign in again."); }
    if (err) err.innerHTML = `<div class="notice" style="margin-bottom:12px">${icon("circle-alert")}<span>${esc(e.message || "Could not delete your account. Try again.")}</span></div>`;
    refreshIcons();
    if (btn) { delete btn.dataset.busy; btn.innerHTML = `${icon("trash-2")} Delete my account`; refreshIcons(); syncDeleteButton(); }
    const pw = $("#del_pass");
    if (pw && /password/i.test(e.message || "")) { pw.value = ""; pw.focus(); syncDeleteButton(); }
  }
}

// ------------------------------------------------------------- ROUTER --------
// ------------------------------------------------------------- ATLAS ---------
// Education-to-career knowledge base (backend /api/kb). Read-only for users; data never
// hardcoded here. Every record shows its verification status and sources.
const KB = { cache: {}, loading: new Set(), errors: {} };
const KB_STATUS = {
  official: ["ok", "Officially verified"], multi_source: ["ok", "Multiple reliable sources"],
  secondary: ["info", "Secondary sources"], conflicting: ["warn", "Conflicting sources"],
  unverified: ["", "Unverified"], outdated: ["no", "Outdated"], rejected: ["no", "Rejected"],
};
const KB_RESULT = {
  eligible: "ok", eligible_with_certification: "warn", eligible_with_experience: "warn",
  eligible_with_subject: "warn", not_eligible: "no", insufficient_information: "info",
};
const KB_LEVELS = [["", "All levels"], ["school", "School"], ["higher_secondary", "Plus Two"], ["iti", "ITI"], ["diploma", "Diploma"],
  ["ug", "Undergraduate"], ["pg", "Postgraduate"], ["doctorate", "Doctorate"], ["professional", "Professional"], ["certificate", "Certificates"]];
const ATLAS_TABS = [["education", "Education", "graduation-cap"], ["jobs", "Jobs", "briefcase"], ["eligibility", "Eligibility checker", "list-checks"],
  ["government", "Government records", "landmark"], ["international", "Abroad", "globe"], ["sources", "Sources", "book-open"]];

function atlasUI() {
  if (!UI.atlas) UI.atlas = { tab: "education", level: "", q: "", qual: "", occQ: "", occInd: "", occ: "", recLevel: "", recState: "",
    recStatus: "", recWin: "", recQ: "", rec: "", recPage: 1,
    elig: { quals: [], age: "", state: "", exp: "", held: [], level: "", unverified: false }, eligRes: null, eligBusy: false, eligErr: "", eligPicked: false };
  if (!UI.atlas.elig) UI.atlas.elig = { quals: [], age: "", state: "", exp: "", held: [], level: "", unverified: false }; // cleared on sign-out
  return UI.atlas;
}
function kbGet(path) {
  if (KB.cache[path]) return KB.cache[path];
  if (!API_STATE.online || KB.loading.has(path) || KB.errors[path]) return null;
  KB.loading.add(path);
  apiFetch(path).then(r => { KB.cache[path] = r; markFresh(); })
    .catch(e => { KB.errors[path] = e.message || "Request failed"; })
    .finally(() => { KB.loading.delete(path); render(); });
  return null;
}
function kbRetry(path) { delete KB.errors[path]; render(); }
function kbBlock(path, label) {
  if (KB.errors[path]) return `<div class="card empty-state error-state"><div class="empty-icon">${icon("alert-triangle", "icon-lg")}</div><h3>Couldn't load ${esc(label)}</h3><p class="small">${esc(KB.errors[path])}</p><button class="btn" onclick="kbRetry('${jsq(path)}')">Retry</button></div>`;
  return loadingBlock(`Loading ${label}…`, "list", 2);
}
function kbStatus(st) {
  const [cls, label] = KB_STATUS[st] || ["", st || "Unknown"];
  return `<span class="badge ${cls}" title="Verification status">${icon(cls === "ok" ? "badge-check" : cls === "no" ? "archive" : cls === "warn" ? "alert-triangle" : "circle-dashed")} ${esc(label)}</span>`;
}
function kbResult(code, label) { return `<span class="badge ${KB_RESULT[code] || ""}">${esc(label || code)}</span>`; }
function kbLink(url, text) {
  return /^https:\/\//.test(url || "") ? `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(text || url)} ${icon("external-link")}</a>` : esc(text || "");
}
function kbEvidence(list) {
  if (!list || !list.length) return `<p class="tiny muted">No source is linked to this record.</p>`;
  return `<ul class="atlas-evidence">${list.map(e => `<li>${kbLink(e.url, e.title)} <span class="tiny muted">· ${esc(e.sourceType)} · accessed ${esc(e.accessed || "—")}${e.field && e.field !== "record" ? " · " + esc(e.field) : ""}</span>
    ${e.excerpt ? `<blockquote class="tiny">${esc(e.excerpt)}</blockquote>` : ""}</li>`).join("")}</ul>`;
}
function atlasGo(tab, patch) { const a = atlasUI(); a.tab = tab; Object.assign(a, patch || {}); render(); window.scrollTo({ top: 0, behavior: "smooth" }); }
function atlasSet(patch) { Object.assign(atlasUI(), patch); render(); }

function pAtlas() {
  const a = atlasUI();
  const head = pageHeader("Explore", `Education & career <em class="accent-word">atlas</em>`,
    "What you can study next, which jobs and government posts accept your qualification, and the official evidence behind every rule.");
  if (API_STATE.booted && !API_STATE.online) return head + offlineBlock("The education atlas");
  const st = kbGet("/api/kb/stats");
  const strip = st ? `<div class="atlas-strip small muted">
      ${fmtNum(st.counts.qualifications)} qualifications · ${fmtNum(st.counts.occupations)} occupations · ${fmtNum(st.counts.recruitments)} government references
      · ${fmtNum(st.counts.sources)} sources · <strong>${fmtNum((st.byStatus.recruitments || {}).official || 0)}</strong> officially verified notifications</div>` : "";
  const tabs = `<div class="tabs" role="tablist" aria-label="Atlas sections">${ATLAS_TABS.map(([id, l, ic]) =>
    `<button role="tab" aria-selected="${a.tab === id}" class="${a.tab === id ? "on" : ""}" onclick="atlasSet({tab:'${id}'})">${icon(ic)} ${esc(l)}</button>`).join("")}</div>`;
  const body = { education: atlasEducation, jobs: atlasJobs, eligibility: atlasEligibility, government: atlasGovernment,
    international: atlasInternational, sources: atlasSources }[a.tab] || atlasEducation;
  const legend = a.tab === "jobs" || a.tab === "government" ? `<div class="kind-legend">${icon("info")}<span><span class="kind-tag ref">Reference occupation</span> a type of job, not an opening</span><span><span class="kind-tag notif">Recruitment notification</span> a published notice — check its window</span><span>No verified live vacancies are listed.</span></div>` : "";
  return head + strip + tabs + `<div class="atlas-body">${legend}${body(a)}</div>`;
}


// Landing: the education-to-career atlas, with counts from /api/kb/stats when available
function landingAtlas() {
  const st = API_STATE.online ? kbGet("/api/kb/stats") : null;
  const stages = [["school", "School", "SSLC · Class 10", "book-open"], ["higher_secondary", "Plus Two", "Science · Commerce · Humanities", "layers"],
    ["iti", "ITI", "Skilled trades", "wrench"], ["diploma", "Diploma", "Polytechnic", "cpu"], ["ug", "Degree", "Undergraduate", "graduation-cap"], ["pg", "Postgraduate", "PG & research", "award"]];
  const c = st && st.counts, bs = st && st.byStatus;
  const stats = c ? [[c.qualifications, "qualifications & trades"], [c.recruitments, "government recruitment references"], [(bs.recruitments || {}).official || 0, "officially verified notifications"], [c.sources, "cited sources"]] : null;
  const open = lv => `atlasUI();UI.atlas.tab='education';UI.atlas.level='${lv}';UI.atlas.qual='';go('atlas')`;
  return `<section class="section alt" aria-labelledby="atlasHead">
    <div class="container">
      <div class="section-head reveal">
        <span class="eyebrow-text">Education atlas</span>
        <h2 id="atlasHead" style="margin-top:12px">Every route from <em class="accent-word">classroom</em> to career.</h2>
        <p>Pick where you are today to see what you can study next, which jobs accept it, and the official notices behind each government rule.</p>
      </div>
      <div class="edu-flow reveal">
        ${stages.map(([lv, t, sub, ic], i) => `<button class="edu-stage fx-tilt" data-tilt="8" onclick="${open(lv)}" aria-label="Explore ${esc(t)} in the education atlas">
          <span class="es-ico">${icon(ic)}</span><b>${t}</b><span>${sub}</span></button>${i < stages.length - 1 ? `<span class="edu-link" aria-hidden="true"></span>` : ""}`).join("")}
      </div>
      ${stats ? `<div class="atlas-stats reveal reveal-d1">${stats.map(([n, l]) => `<div><b data-count="${n}">${fmtNum(n)}</b><span>${l}</span></div>`).join("")}</div>
        <p class="metric-note">${icon("info")} Counts come from this instance's knowledge base. Most records are still unverified — each one shows its verification status.</p>` : ""}
    </div>
  </section>`;
}

// ---- Education
function atlasEducation(a) {
  const p = new URLSearchParams({ limit: "200" });
  if (a.level) p.set("level", a.level);
  if (a.q) p.set("q", a.q);
  const path = "/api/kb/qualifications?" + p.toString();
  const list = kbGet(path);
  const chips = `<div class="atlas-chips" role="tablist" aria-label="Education level">${KB_LEVELS.map(([id, l]) =>
    `<button class="chip ${a.level === id ? "have" : ""}" aria-pressed="${a.level === id}" onclick="atlasSet({level:'${id}'})">${esc(l)}${list && list.levels && id ? ` <span class="muted">${fmtNum(list.levels[id] || 0)}</span>` : ""}</button>`).join("")}</div>`;
  const search = `<div class="filter-bar" role="search"><div class="search-input">${icon("search")}<input id="atlas_q" class="input" aria-label="Search qualifications" placeholder="Search a course, degree, trade or alias (e.g. SSLC, B.Optom, Electrician)…" value="${esc(a.q)}" onchange="atlasSet({q:this.value})"></div></div>`;
  const items = list ? list.items : null;
  const listHtml = !items ? kbBlock(path, "qualifications") : !items.length ? emptyBlock("No qualifications found", "Try another level or search term.", "search") :
    `<div class="atlas-list" role="list">${items.map(q => `<button role="listitem" class="atlas-item ${a.qual === q.id ? "on" : ""}" onclick="atlasSet({qual:'${jsq(q.id)}'})">
        <span class="atlas-item-title">${esc(q.name)}</span>
        <span class="tiny muted">${esc(q.category)}${q.duration ? " · " + esc(q.duration) : ""}</span>
        ${kbStatus(q.verificationStatus)}</button>`).join("")}</div>`;
  return chips + search + `<div class="atlas-grid"><div>${listHtml}</div><div>${a.qual ? atlasQualDetail(a.qual) :
    emptyBlock("Pick a qualification", "Select any qualification to see what to study next, related jobs, government posts and the sources behind them.", "graduation-cap")}</div></div>`;
}

// Education pathway: previous → this qualification → next (all from the API record)
function atlasPathFlow(q, d) {
  const prev = d.previousSteps || [], next = d.nextSteps || [];
  if (!prev.length && !next.length) return "";
  const node = s => `<button class="path-node" onclick="atlasSet({qual:'${jsq(s.id)}'})" title="${esc(s.condition || "")}">${esc(s.name)}${s.verificationStatus === "official" ? " ✓" : ""}</button>`;
  const col = (label, list) => `<div class="path-col"><span class="pc-label">${label}</span>${list.slice(0, 4).map(node).join("")}${list.length > 4 ? `<span class="path-more">+${list.length - 4} more below</span>` : ""}</div>`;
  return `<div class="path-flow" role="group" aria-label="Education pathway">
    ${prev.length ? col("Comes after", prev) + `<span class="path-link" aria-hidden="true"></span>` : `<span></span><span></span>`}
    <div class="path-col"><span class="pc-label">You are here</span><span class="path-node here">${esc(q.name)}</span></div>
    ${next.length ? `<span class="path-link" aria-hidden="true"></span>` + col("Study next", next) : `<span></span><span></span>`}
  </div>`;
}

function atlasQualDetail(id) {
  const path = "/api/kb/qualifications/" + encodeURIComponent(id);
  const d = kbGet(path);
  if (!d) return kbBlock(path, "qualification details");
  const q = d.qualification;
  const step = s => `<button class="chip" onclick="atlasSet({qual:'${jsq(s.id)}'})" title="${esc(s.condition || "")}">${esc(s.name)}${s.kind === "lateral_entry" ? " · lateral entry" : ""}${s.verificationStatus === "official" ? " ✓" : ""}</button>`;
  const govRow = g => `<li><button class="link-btn" onclick="atlasGo('government',{rec:'${jsq(g.recruitmentId)}'})">${esc(g.title)}</button>
      <span class="tiny muted">· ${esc(g.organisation)}${g.state ? " · " + esc(g.state) : ""}${g.applicationWindow === "closed" ? " · closed (reference)" : ""}</span>
      ${kbResult(g.result, g.resultLabel)}${g.provisionalLabel ? ` <span class="tiny muted">provisional: ${esc(g.provisionalLabel)}</span>` : ""}</li>`;
  const gov = d.government;
  const nGov = gov.eligible.length + gov.conditional.length + gov.insufficient.length;
  return `<article class="card atlas-detail">
    <div class="job-tags" style="margin-bottom:8px">${kbStatus(q.verificationStatus)}<span class="badge info">${esc(q.category)}</span></div>
    <h3>${esc(q.name)}${q.shortName ? ` <span class="muted">(${esc(q.shortName)})</span>` : ""}</h3>
    ${atlasPathFlow(q, d)}
    <div class="career-grid">
      <div>
        ${q.duration ? `<div class="kv"><span class="k">Duration</span><span class="v">${esc(q.duration)}</span></div>` : ""}
        ${q.entryRequirement ? `<div class="kv"><span class="k">Entry requirement</span><span class="v">${esc(q.entryRequirement)}</span></div>` : ""}
        ${q.nsqfLevel ? `<div class="kv"><span class="k">NSQF level</span><span class="v">${esc(q.nsqfLevel)}</span></div>` : ""}
        ${q.awardingBody ? `<div class="kv"><span class="k">Awarding body</span><span class="v">${esc(q.awardingBody)}</span></div>` : ""}
        ${q.sector ? `<div class="kv"><span class="k">Sector</span><span class="v">${esc(q.sector)}</span></div>` : ""}
        ${q.aliases && q.aliases.length ? `<div class="kv"><span class="k">Also known as</span><span class="v">${esc(q.aliases.join(", "))}</span></div>` : ""}
        ${d.parent ? `<div class="kv"><span class="k">Part of</span><span class="v"><button class="link-btn" onclick="atlasSet({qual:'${jsq(d.parent.id)}'})">${esc(d.parent.name)}</button></span></div>` : ""}
        ${q.notes ? `<p class="tiny muted">${esc(q.notes)}</p>` : ""}
      </div>
      <div>
        <div class="eyebrow-text" style="margin-bottom:8px">Study next</div>
        <div class="atlas-chips">${d.nextSteps.length ? d.nextSteps.map(step).join("") : `<span class="tiny muted">No progression recorded yet.</span>`}</div>
        ${d.previousSteps.length ? `<div class="eyebrow-text" style="margin:12px 0 8px">Usually comes after</div><div class="atlas-chips">${d.previousSteps.map(step).join("")}</div>` : ""}
        ${d.children.length ? `<div class="eyebrow-text" style="margin:12px 0 8px">Branches / trades (${d.children.length})</div><div class="atlas-chips">${d.children.map(c => `<button class="chip" onclick="atlasSet({qual:'${jsq(c.id)}'})">${esc(c.name)}</button>`).join("")}</div>` : ""}
        ${d.specialisations.length ? `<div class="eyebrow-text" style="margin:12px 0 8px">Specialisations <span class="tiny muted">(unverified list)</span></div><div class="atlas-chips">${d.specialisations.map(s => s.legacyDegreeId ? `<button class="chip" onclick="atlasSet({qual:'${jsq(s.legacyDegreeId)}'})">${esc(s.name)}</button>` : `<span class="chip">${esc(s.name)}</span>`).join("")}</div>` : ""}
      </div>
    </div>
    <p class="tiny muted">${icon("info")} Progression marked ✓ is officially sourced; others are common routes whose admission rules vary.</p>

    <h4 class="atlas-h">Private-sector occupations (${d.occupations.length})</h4>
    ${d.occupations.length ? `<div class="atlas-chips">${d.occupations.slice(0, 40).map(o => `<button class="chip" onclick="atlasGo('jobs',{occ:'${jsq(o.id)}'})" title="${esc(o.industry)}">${esc(o.title)}</button>`).join("")}</div>
      <p class="tiny muted">Reference occupations where employers commonly prefer this qualification — not legal requirements and not live vacancies. Salaries are not verified.</p>` : `<p class="tiny muted">No occupations are mapped to this qualification yet.</p>`}

    <h4 class="atlas-h">Government recruitment references (${nGov})</h4>
    ${nGov ? `${[["eligible", "Eligible on the recorded rules"], ["conditional", "Eligible with conditions"], ["insufficient", "Cannot be determined"]].map(([k, l]) => gov[k].length ? `
      <div class="eyebrow-text" style="margin:10px 0 6px">${esc(l)} (${gov[k].length})</div><ul class="atlas-rows">${gov[k].slice(0, 25).map(govRow).join("")}</ul>` : "").join("")}
      <p class="tiny muted">${esc(d.governmentNote)}</p>` : `<p class="tiny muted">No recorded government post accepts this qualification on its own.</p>`}

    ${d.international.length ? `<h4 class="atlas-h">Working abroad</h4><ul class="atlas-rows">${d.international.map(x => `<li><strong>${esc(x.country)}</strong> · ${esc(x.occupation)} · ${kbLink(x.regulator.url, x.regulator.label)}</li>`).join("")}</ul>
      <p class="tiny muted">Pointers to official regulators only. No recognition, registration or visa outcome is implied.</p>` : ""}
    <h4 class="atlas-h">Sources</h4>${kbEvidence(d.evidence)}
  </article>`;
}

// ---- Jobs
function atlasJobs(a) {
  const p = new URLSearchParams({ limit: "200" });
  if (a.occQ) p.set("q", a.occQ);
  if (a.occInd) p.set("industry", a.occInd);
  const path = "/api/kb/occupations?" + p.toString();
  const list = kbGet(path);
  const filters = `<div class="filter-bar" role="search"><div class="search-input">${icon("search")}<input id="atlas_occq" class="input" aria-label="Search occupations" placeholder="Search a job title…" value="${esc(a.occQ)}" onchange="atlasSet({occQ:this.value})"></div>
    <select id="atlas_ind" class="input" aria-label="Industry" onchange="atlasSet({occInd:this.value})"><option value="">All industries</option>${(list ? list.industries : []).map(i => `<option ${i === a.occInd ? "selected" : ""}>${esc(i)}</option>`).join("")}</select></div>`;
  const listHtml = !list ? kbBlock(path, "occupations") : !list.items.length ? emptyBlock("No occupations found", "", "search") :
    `<div class="atlas-list" role="list">${list.items.map(o => `<button role="listitem" class="atlas-item ${a.occ === o.id ? "on" : ""}" onclick="atlasSet({occ:'${jsq(o.id)}'})">
      <span class="atlas-item-title">${esc(o.title)}</span><span class="tiny muted">${esc(o.industry)}${o.seniority ? " · " + esc(o.seniority) : ""}</span><span class="kind-tag ref">${icon("book-open")} Reference occupation</span></button>`).join("")}</div>`;
  return filters + `<div class="atlas-grid"><div>${listHtml}</div><div>${a.occ ? atlasOccDetail(a.occ) :
    emptyBlock("Pick an occupation", "See which qualifications employers commonly prefer, the skills involved, and how your profile fits.", "briefcase")}</div></div>`;
}

function atlasOccDetail(id) {
  const prof = S.profile;
  const p = new URLSearchParams();
  if (prof && prof.degrees && prof.degrees.length) p.set("qualification_ids", prof.degrees.join(","));
  if (prof && prof.skills && prof.skills.length) p.set("skills", prof.skills.slice(0, 80).join(","));
  const path = "/api/kb/occupations/" + encodeURIComponent(id) + (p.toString() ? "?" + p.toString() : "");
  const d = kbGet(path);
  if (!d) return kbBlock(path, "occupation details");
  const o = d.occupation, f = d.fit;
  return `<article class="card atlas-detail">
    <div class="job-tags" style="margin-bottom:8px">${kbStatus(o.verificationStatus)}<span class="badge info">${esc(o.industry)}</span></div>
    <h3>${esc(o.title)}</h3>
    <div class="career-grid">
      <div><div class="kv"><span class="k">Seniority</span><span class="v">${esc(o.seniority || "—")}</span></div>
        <div class="kv"><span class="k">Typical minimum experience</span><span class="v">${o.minExperience != null ? esc(o.minExperience) + " years" : "Not recorded"}</span></div>
        <div class="kv"><span class="k">Salary</span><span class="v">${esc(o.salary)}</span></div></div>
      <div><div class="eyebrow-text" style="margin-bottom:8px">Skills</div><div class="atlas-chips">${d.skills.map(s => `<span class="chip ${f && f.skillsMatched.includes(s) ? "have" : ""}">${esc(s)}</span>`).join("")}</div></div>
    </div>
    <h4 class="atlas-h">Qualifications employers commonly prefer</h4>
    <div class="atlas-chips">${d.qualifications.map(q => `<button class="chip ${f && f.qualificationMatch.includes(q.id) ? "have" : ""}" onclick="atlasGo('education',{qual:'${jsq(q.id)}'})">${esc(q.name)}</button>`).join("")}</div>
    <p class="tiny muted">${esc(d.relationNote)}</p>
    ${f ? `<h4 class="atlas-h">Your fit (from your resume)</h4>
      <div class="kv"><span class="k">Qualification</span><span class="v">${esc(f.qualificationNote)}</span></div>
      <div class="kv"><span class="k">Skills</span><span class="v">${f.skillCoverage != null ? esc(f.skillCoverage) + "% of listed skills" : "—"}${f.skillsMissing.length ? " · missing: " + esc(f.skillsMissing.join(", ")) : ""}</span></div>
      <div class="kv"><span class="k">Experience</span><span class="v">${esc(f.experienceNote)}</span></div>` :
      `<p class="small muted">${icon("sparkles")} Upload a resume to see which of these skills and qualifications you already have.</p>`}
    <p class="tiny muted">${esc(o.notes)}</p>
  </article>`;
}

// ---- Eligibility checker
function atlasEligibility(a) {
  const e = a.elig;
  if (!a.eligPicked && S.profile) {
    a.eligPicked = true;
    if (!e.quals.length && S.profile.degrees) e.quals = S.profile.degrees.filter(d => !isStudying(d)).slice(0, 5);
    if (!e.age && S.profile.age) e.age = String(S.profile.age);
  }
  const all = kbGet("/api/kb/qualifications?limit=200&page=1");
  const certs = kbGet("/api/kb/qualifications?level=certificate&limit=200");
  if (!all || !certs) return kbBlock(!all ? "/api/kb/qualifications?limit=200&page=1" : "/api/kb/qualifications?level=certificate&limit=200", "qualifications");
  const byId = Object.fromEntries(all.items.map(q => [q.id, q]));
  const groups = KB_LEVELS.filter(([id]) => id && id !== "certificate").map(([id, l]) =>
    `<optgroup label="${esc(l)}">${all.items.filter(q => q.level === id).map(q => `<option value="${esc(q.id)}">${esc(q.name)}</option>`).join("")}</optgroup>`).join("");
  const res = a.eligRes;
  return `<div class="card" style="padding:20px">
    <form onsubmit="event.preventDefault();runEligibility()" class="atlas-form">
      <div class="field"><label for="el_add">Your qualifications</label>
        <div class="atlas-chips" id="el_quals">${e.quals.map(id => `<span class="chip have">${esc((byId[id] || {}).name || id)} <button type="button" class="link-btn" aria-label="Remove ${esc((byId[id] || {}).name || id)}" onclick="atlasUI().elig.quals=atlasUI().elig.quals.filter(x=>x!=='${jsq(id)}');render()">×</button></span>`).join("") || `<span class="tiny muted">Add at least one.</span>`}</div>
        <select id="el_add" class="input" onchange="if(this.value&&!atlasUI().elig.quals.includes(this.value)){atlasUI().elig.quals.push(this.value)};render()"><option value="">+ Add a qualification…</option>${groups}</select></div>
      <div class="atlas-form-row">
        <div class="field"><label for="el_age">Age</label><input id="el_age" class="input" type="number" min="10" max="80" value="${esc(e.age)}" onchange="atlasUI().elig.age=this.value"></div>
        <div class="field"><label for="el_exp">Experience (years)</label><input id="el_exp" class="input" type="number" min="0" max="60" step="0.5" value="${esc(e.exp)}" onchange="atlasUI().elig.exp=this.value"></div>
        <div class="field"><label for="el_state">State</label><input id="el_state" class="input" placeholder="e.g. Kerala" value="${esc(e.state)}" onchange="atlasUI().elig.state=this.value"></div>
        <div class="field"><label for="el_level">Recruitment type</label><select id="el_level" class="input" onchange="atlasUI().elig.level=this.value">
          ${[["", "All"], ["central", "Central"], ["state", "State"], ["bank", "Banking"], ["psu", "PSU"]].map(([v, l]) => `<option value="${v}" ${e.level === v ? "selected" : ""}>${l}</option>`).join("")}</select></div>
      </div>
      <fieldset class="field"><legend>Certificates and licences you hold</legend><div class="atlas-checks">
        ${certs.items.map(c => `<label class="small"><input type="checkbox" ${e.held.includes(c.id) ? "checked" : ""} onchange="const h=atlasUI().elig.held;this.checked?h.push('${jsq(c.id)}'):h.splice(h.indexOf('${jsq(c.id)}'),1)"> ${esc(c.name)}</label>`).join("")}</div></fieldset>
      <label class="small"><input type="checkbox" id="el_unv" ${e.unverified ? "checked" : ""} onchange="atlasUI().elig.unverified=this.checked"> Also show unverified legacy references (no verdict is given for them)</label>
      <div class="row" style="margin-top:12px"><button class="btn" type="submit" ${a.eligBusy || !e.quals.length ? "disabled" : ""}>${icon("list-checks")} ${a.eligBusy ? "Checking…" : "Check eligibility"}</button></div>
      ${a.eligErr ? `<p class="small" role="alert" style="color:var(--danger)">${esc(a.eligErr)}</p>` : ""}
    </form></div>
  ${res ? atlasEligResults(res) : ""}`;
}

async function runEligibility() {
  const a = atlasUI(), e = a.elig;
  a.eligBusy = true; a.eligErr = ""; render();
  try {
    const body = { qualification_ids: e.quals, held: e.held, include_unverified: e.unverified };
    if (e.age) body.age = Number(e.age);
    if (e.exp) body.experience_years = Number(e.exp);
    if (e.state) body.state = e.state;
    if (e.level) body.level = e.level;
    a.eligRes = await apiFetch("/api/kb/eligibility", { method: "POST", json: body });
    markFresh();
  } catch (err) { a.eligErr = err.message || "Could not check eligibility."; }
  finally { a.eligBusy = false; render(); }
}

function atlasEligResults(res) {
  if (!res.results.length) return emptyBlock("No recruitment references to check", "Try including all recruitment types.", "search");
  const order = Object.keys(res.labels);
  const li = (arr, cls) => arr.length ? `<ul class="atlas-reasons ${cls}">${arr.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : "";
  return `<div class="row" style="flex-wrap:wrap;gap:8px;margin:16px 0">${order.filter(k => res.summary[k]).map(k => `${kbResult(k, res.labels[k])} <span class="small">${res.summary[k]}</span>`).join(" ")}</div>
    <p class="tiny muted">${icon("info")} ${esc(res.disclaimer)} Checked on ${esc(res.checkedOn)}.</p>
    <div class="job-list">${res.results.map(r => `<details class="card atlas-result">
      <summary><span>${kbResult(r.result, r.resultLabel)} <strong>${esc(r.title)}</strong></span>
        <span class="tiny muted">${esc(r.organisation)}${r.state ? " · " + esc(r.state) : ""} · ${esc(r.applicationWindowLabel)}${r.lastDate ? " (last date " + esc(r.lastDate) + ")" : ""}</span></summary>
      <div class="job-tags" style="margin:8px 0">${kbStatus(r.verificationStatus)}${r.provisionalLabel ? `<span class="badge">Provisional: ${esc(r.provisionalLabel)}</span>` : ""}${r.cycle ? `<span class="badge info">Cycle ${esc(r.cycle)}</span>` : ""}</div>
      ${li(r.met, "met")}${li(r.unmet, "unmet")}
      ${r.missing.length ? `<div class="kv"><span class="k">Still needed</span></div>${li(r.missing, "missing")}` : ""}
      ${r.conditions.length ? `<div class="kv"><span class="k">Conditions to confirm</span></div>${li(r.conditions, "cond")}` : ""}
      ${r.notes.length ? `<div class="kv"><span class="k">Notes</span></div>${li(r.notes, "notes")}` : ""}
      <div class="kv"><span class="k">Evidence</span></div>${kbEvidence(r.evidence)}
      <button class="btn text sm" onclick="atlasGo('government',{rec:'${jsq(r.recruitmentId)}'})">Open full record ${icon("arrow-right")}</button>
    </details>`).join("")}</div>`;
}

// ---- Government records
function atlasGovernment(a) {
  const p = new URLSearchParams({ limit: "20", page: String(a.recPage) });
  for (const [k, v] of [["level", a.recLevel], ["state", a.recState], ["verification_status", a.recStatus], ["window", a.recWin], ["q", a.recQ]]) if (v) p.set(k, v);
  const path = "/api/kb/recruitments?" + p.toString();
  const list = kbGet(path);
  const sel = (id, label, val, opts, key) => `<select id="${id}" class="input" aria-label="${label}" onchange="atlasSet({${key}:this.value,recPage:1})">${opts.map(([v, l]) => `<option value="${esc(v)}" ${v === val ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>`;
  const filters = `<div class="filter-bar" role="search"><div class="search-input">${icon("search")}<input id="atlas_recq" class="input" aria-label="Search government records" placeholder="Search post, organisation or qualification…" value="${esc(a.recQ)}" onchange="atlasSet({recQ:this.value,recPage:1})"></div>
    ${sel("atlas_rlevel", "Recruitment type", a.recLevel, [["", "All types"], ["central", "Central"], ["state", "State"], ["bank", "Banking"], ["psu", "PSU"]], "recLevel")}
    ${sel("atlas_rstate", "State", a.recState, [["", "All states"]].concat((list ? list.states : []).map(s => [s, s])), "recState")}
    ${sel("atlas_rstatus", "Verification", a.recStatus, [["", "Any verification"]].concat(Object.entries(KB_STATUS).map(([k, v]) => [k, v[1]])), "recStatus")}
    ${sel("atlas_rwin", "Application window", a.recWin, [["", "Any dates"], ["open", "Last date not passed"], ["closed", "Closed (reference)"], ["unknown", "Dates not verified"]], "recWin")}</div>`;
  let listHtml;
  if (!list) listHtml = kbBlock(path, "government records");
  else if (!list.items.length) listHtml = emptyBlock("No records match", "Change the filters.", "search");
  else {
    const pages = Math.max(1, Math.ceil(list.total / list.limit));
    listHtml = `<p class="tiny muted">${fmtNum(list.total)} records · page ${list.page} of ${pages}</p><div class="atlas-list" role="list">${list.items.map(r => `<button role="listitem" class="atlas-item ${a.rec === r.id ? "on" : ""}" onclick="atlasSet({rec:'${jsq(r.id)}'})">
      <span class="atlas-item-title">${esc(r.title)}</span><span class="tiny muted">${esc(r.organisation)}${r.categoryNumber ? " · Cat. " + esc(r.categoryNumber) : ""}${r.applicationWindow === "closed" ? " · closed" : ""}</span><span class="row" style="gap:6px">${kbStatus(r.verificationStatus)}<span class="kind-tag notif">${icon("scroll-text")} Recruitment notification</span></span></button>`).join("")}</div>
      <div class="row" style="justify-content:space-between;margin-top:10px"><button class="btn text sm" ${list.page <= 1 ? "disabled" : ""} onclick="atlasSet({recPage:${list.page - 1}})">${icon("chevron-left")} Previous</button>
        <button class="btn text sm" ${list.page >= pages ? "disabled" : ""} onclick="atlasSet({recPage:${list.page + 1}})">Next ${icon("chevron-right")}</button></div>`;
  }
  return filters + `<div class="atlas-grid"><div>${listHtml}</div><div>${a.rec ? atlasRecDetail(a.rec) :
    emptyBlock("Pick a record", "Each record shows the qualification and age rules as published, the notification dates and the quoted source text.", "landmark")}</div></div>`;
}

function atlasRecDetail(id) {
  const path = "/api/kb/recruitments/" + encodeURIComponent(id);
  const d = kbGet(path);
  if (!d) return kbBlock(path, "the record");
  const r = d.recruitment;
  const kv = (k, v) => v ? `<div class="kv"><span class="k">${esc(k)}</span><span class="v">${esc(v)}</span></div>` : "";
  return `<article class="card atlas-detail">
    <div class="job-tags" style="margin-bottom:8px">${kbStatus(r.verificationStatus)}<span class="badge ${r.applicationWindow === "open" ? "ok" : ""}">${r.applicationWindow === "closed" ? "Closed — reference only" : r.applicationWindow === "open" ? "Last date not passed" : "Dates not verified"}</span></div>
    <h3>${esc(r.title)}</h3><p class="small muted">${esc(r.organisation)}${r.recruitingFor ? " · " + esc(r.recruitingFor) : ""}</p>
    <div class="career-grid"><div>
      ${kv("Category number", r.categoryNumber)}${kv("Examination", r.examName)}${kv("Type", r.notificationKind)}${kv("Open only to", r.restrictedTo)}${kv("Pay", r.pay)}
      ${kv("Age", r.ageMin != null || r.ageMax != null ? `${r.ageMin ?? "—"} – ${r.ageMax ?? "no upper limit"}` : "")}${kv("Age rule as published", r.ageText)}
      ${kv("Last date for applications", r.lastDate)}${kv("Cycle", r.cycle)}</div>
      <div>${kv("Qualification as published", r.qualificationText || "Not recorded")}
      ${d.acceptedQualifications.length ? `<div class="kv"><span class="k">Named qualifications</span><span class="v">${d.acceptedQualifications.map(q => esc(q.name)).join(", ")}</span></div>` : ""}
      ${d.requirements.length ? `<div class="kv"><span class="k">Other requirements</span></div><ul class="atlas-reasons">${d.requirements.map(x => `<li>${esc(x.text)} <span class="tiny muted">(${esc(x.kind)})</span></li>`).join("")}</ul>` : ""}
      ${r.officialPortal ? `<div class="kv"><span class="k">Official portal</span><span class="v">${kbLink(r.officialPortal)}</span></div>` : ""}</div></div>
    ${r.notes ? `<p class="tiny muted">${esc(r.notes)}</p>` : ""}
    <h4 class="atlas-h">Sources and quoted evidence</h4>${kbEvidence(d.evidence)}
    <button class="btn sm" onclick="atlasGo('eligibility')">${icon("list-checks")} Check my eligibility</button>
  </article>`;
}

// ---- International and sources
function atlasInternational() {
  const d = kbGet("/api/kb/international");
  if (!d) return kbBlock("/api/kb/international", "international pointers");
  return `<div class="card" style="padding:16px;margin-bottom:14px"><p class="small" style="margin:0">${icon("alert-triangle")} ${esc(d.disclaimer)}</p></div>
    <div class="atlas-countries">${d.countries.map(c => `<article class="card atlas-detail"><h3>${esc(c.name)}</h3>
      <ul class="atlas-rows">${c.links.map(l => `<li>${kbLink(l.url, l.label)} <span class="tiny muted">· link check: ${esc(l.url_check)}</span></li>`).join("")}</ul>
      ${d.pathways.filter(p => p.country === c.code).map(p => `<div class="kv"><span class="k">${esc(p.occupation)}</span><span class="v">${kbLink(p.regulator.url, p.regulator.label)}</span></div>`).join("")}
      <p class="tiny muted">${esc(c.notes)}</p></article>`).join("")}</div>`;
}

function atlasSources() {
  const d = kbGet("/api/kb/sources");
  if (!d) return kbBlock("/api/kb/sources", "the source register");
  return `<p class="small muted">Every record links to these sources. Official sources were read directly; secondary ones are labelled and never make a record "officially verified".</p>
    <div class="job-list">${d.items.map(s => `<article class="card atlas-detail"><div class="job-tags" style="margin-bottom:6px"><span class="badge ${s.sourceType === "official" ? "ok" : s.sourceType === "secondary" ? "info" : ""}">${esc(s.sourceType)}</span><span class="tiny muted">cited by ${fmtNum(s.recordsCiting)} records</span></div>
      <strong>${esc(s.organisation)}</strong> — ${s.url ? kbLink(s.url, s.title) : esc(s.title)}
      <p class="tiny muted" style="margin:6px 0 0">${s.published ? "Published " + esc(s.published) + " · " : ""}Accessed ${esc(s.accessed)}${s.notes ? " · " + esc(s.notes) : ""}</p></article>`).join("")}</div>`;
}

// ---- Admin: knowledge base
function pAdminKb() {
  const head = pageHeader("Admin", `Knowledge <em class="accent-word">base</em>`, "Dataset versions, verification review and the audit trail for education and recruitment reference data.");
  const ov = kbGet("/api/admin/kb/overview");
  const a = atlasUI();
  if (!a.adm) a.adm = { entity: "recruitment", status: "unverified", q: "", page: 1, edits: {} };
  const m = a.adm;
  const p = new URLSearchParams({ entity: m.entity, page: String(m.page), limit: "25" });
  if (m.status) p.set("verification_status", m.status);
  if (m.q) p.set("q", m.q);
  const path = "/api/admin/kb/records?" + p.toString();
  const recs = kbGet(path);
  const stats = ov ? `<div class="card" style="padding:18px"><div class="row" style="flex-wrap:wrap;gap:16px">
      ${Object.entries(ov.stats.counts).map(([k, v]) => `<div><div class="tiny muted">${esc(k)}</div><strong>${fmtNum(v)}</strong></div>`).join("")}</div>
      <p class="tiny muted" style="margin:10px 0 0">Dataset ${esc((ov.stats.datasetChecksum || "").slice(0, 12))} · imported ${esc(ov.stats.importedAt || "—")}
      · rejected at last import: ${fmtNum(ov.versions[0] ? ov.versions[0].rejected.length : 0)}</p>
      <button class="btn sm" style="margin-top:10px" onclick="adminKbReimport()">${icon("refresh-cw")} Re-import dataset</button></div>` : kbBlock("/api/admin/kb/overview", "the overview");
  const statusOpts = Object.entries(KB_STATUS).map(([k, v]) => [k, v[1]]);
  const table = !recs ? kbBlock(path, "records") : `<p class="tiny muted">${fmtNum(recs.total)} records</p>
    <div class="table-wrap"><table><thead><tr><th>Record</th><th>Imported</th><th>Current</th><th>Change to</th><th>Reason (required)</th><th></th></tr></thead><tbody>
    ${recs.items.map(r => `<tr><td>${esc(r.name)}<div class="tiny muted">${esc(r.id)}</div></td><td>${kbStatus(r.importedStatus)}</td><td>${kbStatus(r.status)}</td>
      <td><select class="input" id="kbst_${esc(r.id)}" aria-label="New status for ${esc(r.name)}"><option value="">(clear override)</option>${statusOpts.map(([k, l]) => `<option value="${k}" ${k === r.status ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></td>
      <td><input class="input" id="kbnote_${esc(r.id)}" placeholder="Why?" aria-label="Reason for ${esc(r.name)}"></td>
      <td><button class="btn sm" onclick="adminKbSave('${jsq(r.id)}')">Save</button></td></tr>`).join("")}</tbody></table></div>
    <div class="row" style="justify-content:space-between;margin-top:10px"><button class="btn text sm" ${m.page <= 1 ? "disabled" : ""} onclick="atlasUI().adm.page--;render()">Previous</button><button class="btn text sm" ${m.page * 25 >= recs.total ? "disabled" : ""} onclick="atlasUI().adm.page++;render()">Next</button></div>`;
  const audit = ov ? `<div class="card" style="padding:18px;margin-top:16px"><h3>Audit trail</h3>${ov.audit.length ? `<ul class="atlas-rows">${ov.audit.map(x => `<li><span class="tiny muted">${esc(x.at)}</span> · ${esc(x.action)} · ${esc(x.entityType)} ${esc(x.entityId)} <span class="tiny muted">${esc(x.detail)}</span></li>`).join("")}</ul>` : `<p class="tiny muted">No changes yet.</p>`}</div>` : "";
  return head + stats + `<div class="filter-bar" style="margin-top:16px">
      <select class="input" aria-label="Record type" onchange="atlasUI().adm.entity=this.value;atlasUI().adm.page=1;render()">${["recruitment", "qualification", "occupation", "specialisation"].map(x => `<option ${x === m.entity ? "selected" : ""}>${x}</option>`).join("")}</select>
      <select class="input" aria-label="Status filter" onchange="atlasUI().adm.status=this.value;atlasUI().adm.page=1;render()"><option value="">Any status</option>${statusOpts.map(([k, l]) => `<option value="${k}" ${k === m.status ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>
      <div class="search-input">${icon("search")}<input id="kb_q" class="input" aria-label="Search records" value="${esc(m.q)}" placeholder="Search…" onchange="atlasUI().adm.q=this.value;atlasUI().adm.page=1;render()"></div></div>` + table + audit;
}

function kbInvalidate() { Object.keys(KB.cache).forEach(k => { if (k.startsWith("/api/kb") || k.startsWith("/api/admin/kb")) delete KB.cache[k]; }); }
async function adminKbSave(id) {
  const m = atlasUI().adm;
  const st = document.getElementById("kbst_" + id), note = document.getElementById("kbnote_" + id);
  try {
    await apiFetch(`/api/admin/kb/records/${encodeURIComponent(m.entity)}/${encodeURIComponent(id)}`, { method: "PATCH", json: { status: st.value || null, note: note.value } });
    toast("Status saved and logged");
    kbInvalidate(); render();
  } catch (e) { toast(e.message || "Could not save", "error"); }
}
async function adminKbReimport() {
  try { const r = await apiFetch("/api/admin/kb/reimport", { method: "POST" }); toast(`Re-imported · ${r.rejected.length} rejected`); kbInvalidate(); render(); }
  catch (e) { toast(e.message || "Re-import failed", "error"); }
}

function pNotFound() {
  return pageHeader("Page not found", "We couldn't find that page", "The link may be old or mistyped.") +
    emptyBlock("Nothing here", "Check the address, or start again from the home page.", "search-x", `<button class="btn" onclick="go('home')">Go to home</button>`);
}

const ROUTES = {
  atlas: pAtlas,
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
  notifications: pNotifications,
};

let LAST_LOCATION = null;

// Search boxes filter while typing (their onchange alone waits for Enter or leaving the field)
let RENDERING = false;
let searchTimer = 0;
document.addEventListener("input", e => {
  const id = e.target.id;
  if (!id || !e.target.matches(".search-input input[onchange]")) return;
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    const el = document.getElementById(id); // a background render may have replaced the element
    if (el) el.dispatchEvent(new Event("change"));
  }, 300);
});

function render() {
  syncHashFromTabs();
  const r = currentRoute();
  const pageFn = Object.hasOwn(ROUTES, r) ? ROUTES[r] : pNotFound;
  const isHome = pageFn === pHome;
  const key = isHome ? "home" : locationKey();
  const isEnter = key !== LAST_LOCATION;
  LAST_LOCATION = key;

  // Preserve focus and caret across re-renders (inputs are re-created by innerHTML)
  const ae = document.activeElement;
  const root = $("#root");
  const typed = ae && /^(INPUT|TEXTAREA)$/.test(ae.tagName) && !/^(file|checkbox|radio|button|submit)$/i.test(ae.type || "");
  const focus = ae && ae.id && root.contains(ae) ? { id: ae.id, s: ae.selectionStart, e: ae.selectionEnd, v: typed ? ae.value : null } : null;

  renderTopbar();
  const content = pageFn();
  const cls = isEnter ? "page-enter" : (ANIM.fresh ? "data-enter" : "");
  ANIM.fresh = false;
  // Removing a focused, edited field makes the browser fire its change event in the middle of the
  // replacement, which would start a second render inside this one.
  if (focus && typed) ae.onchange = null;
  RENDERING = true;
  root.innerHTML = isHome
    ? `<div class="${cls}">${content}</div>`
    : `<div class="workspace ${cls}">${subnavFor(key)}${content}</div>`;
  RENDERING = false;

  renderDock();
  refreshIcons();
  positionDockIndicator();
  runMotion(isEnter);
  // on a narrow screen the selected tab can be outside the scrollable strip
  $$("#root .tabs .on, #root .subnav .on").forEach(el => {
    const strip = el.parentElement, a = strip.getBoundingClientRect(), b = el.getBoundingClientRect();
    if (strip.scrollWidth > strip.clientWidth) strip.scrollLeft += (b.left + b.width / 2) - (a.left + a.width / 2);
  });
  if (isHome) bindParallax();
  if (window.CAFX) { try { window.CAFX.afterRender({ route: r, isEnter, isHome }); } catch (e) { /* effects are optional */ } }

  if (focus) {
    const el = document.getElementById(focus.id);
    if (el) {
      // a background re-render must not wipe what the user is typing
      if (focus.v !== null && focus.v !== undefined && "value" in el && el.value !== focus.v) {
        el.value = focus.v;
        // set by script, so the browser will not report it as a change: do it when the user leaves the field
        let reported = false;
        el.addEventListener("change", () => { reported = true; }, { once: true });
        el.addEventListener("blur", () => { if (!reported && !RENDERING) el.dispatchEvent(new Event("change")); }, { once: true });
      }
      el.focus({ preventScroll: true });
      try { if (focus.s !== null && focus.s !== undefined) el.setSelectionRange(focus.s, focus.e); } catch {}
    }
  }
  if (r === "assistant" && !window.CAFX) {
    const msgs = $("#chatMsgs");
    if (msgs) msgs.scrollTop = msgs.scrollHeight;
  }
}

// ------------------------------------------------------------- BOOT -----------
// Single entry point: index.html loads data.js, app.js and views.js once each, in that
// order. The guard makes a second evaluation (cached duplicate tag, extension, hot reload)
// a no-op instead of registering listeners and calling the API twice.
if (!window.__careerAtlasBooted) {
  window.__careerAtlasBooted = true;
  window.addEventListener("hashchange", () => {
    syncTabsFromHash();
    API_STATE.errors = {}; // opening a page tries a failed request again
    if (currentRoute() !== "post") UI.recEditingJob = null;
    if (["tracker", "overview"].includes(currentRoute())) refreshApplications();
    render();
    window.scrollTo({ top: 0, behavior: "auto" });
  });
  syncTabsFromHash();
  render();
  initApp();
}
