// ============================================================================
// TalentLens AI — Smart Resume Screening & Job Matching Platform
// Connected to the FastAPI backend (/api/*) with JWT auth, NLP parsing,
// semantic similarity matching, ATS checks, career roadmap, AI assistant,
// recruiter ranking dashboard, and admin govt-job management.
// Falls back cleanly to in-browser demo mode if the backend is offline.
// ============================================================================

const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const uid = () => Math.random().toString(36).slice(2, 9);
const cap = s => s.replace(/\b\w/g, c => c.toUpperCase());

const API_BASE = window.TALENTLENS_API_BASE || (location.protocol === "file:" ? "http://127.0.0.1:8000" : "");
const TOKEN_KEY = "talentlens-token-v1";
const KEY = "talentlens-demo-v1";

let S = Object.assign({ role: "candidate", user: null, text: "", profile: null, apps: [], customJobs: [], govt: null, rstatus: {}, chat: [] },
  JSON.parse(localStorage.getItem(KEY) || "null") || {});
if (!S.govt) S.govt = JSON.parse(JSON.stringify(GOVT_JOBS));
const save = () => localStorage.setItem(KEY, JSON.stringify(S));

const UI = {
  tab: "private", f: { q: "", dept: "", level: "", min: 30 }, limit: 20,
  deg: "btech_cse", degQ: "", atsRole: "", roadRole: "", roadTab: "private", roadGovt: "",
  recJob: "", jf: { q: "", company: "", dept: "", level: "", tab: "private" }, jlimit: 30,
  improved: null, authMode: "login"
};

const API_STATE = {
  online: false,
  health: null,
  matches: null,
  matchesKey: "",
  privateJobs: null,
  ats: null,
  atsKey: "",
  roadmap: null,
  roadmapKey: "",
  recJobs: null,
  recData: {},
  adminStats: null,
  loading: new Set(),
};

const DEG = Object.fromEntries(DEGREES.map(d => [d.id, d]));
DEG.eng_generic = { id: "eng_generic", name: "B.E./B.Tech (stream not detected)", level: 3 };
DEG["12th_any"] = { id: "12th_any", name: "12th pass", level: 2 };
const PROF = new Set(["mbbs", "md", "bds", "bsc_nursing", "ca", "llb", "llm", "barch", "bpharm", "dpharm", "bpt", "cs"]);
const allPrivate = () => (API_STATE.online && API_STATE.privateJobs ? API_STATE.privateJobs : PRIVATE_JOBS.concat(S.customJobs));
const company = j => COMPANIES[j.company] || { name: j.companyName || "Company", color: j.companyColor || "#5b3df5", hq: j.location, sector: j.dept };
const initials = n => (n || "U").replace(/[^A-Za-z ]/g, "").split(" ").filter(Boolean).slice(0, 2).map(w => w[0]).join("").toUpperCase() || "U";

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
    let msg = `HTTP ${resp.status}`;
    try { const err = await resp.json(); msg = err.detail || msg; } catch {}
    const e = new Error(msg);
    e.status = resp.status;
    throw e;
  }
  return resp.json();
}

function invalidateUserCaches() {
  API_STATE.matches = null; API_STATE.matchesKey = "";
  API_STATE.ats = null; API_STATE.atsKey = "";
  API_STATE.roadmap = null; API_STATE.roadmapKey = "";
  API_STATE.recData = {};
}

async function syncSessionFromBackend() {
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
  if (!getToken()) {
    try {
      const auth = await apiFetch("/api/auth/demo-login", { method: "POST", json: { role: S.role || "candidate" } });
      setToken(auth.access_token);
      S.user = auth.user;
      S.role = auth.user.role;
    } catch {}
  }
  await refreshBackendData();
}

async function refreshBackendData() {
  if (!API_STATE.online) return;
  try {
    const [privRes, govRes] = await Promise.all([
      apiFetch("/api/jobs/private"),
      apiFetch("/api/jobs/govt"),
    ]);
    API_STATE.privateJobs = privRes.matched ? privRes.jobs.map(r => r.job) : privRes.jobs;
    S.govt = govRes.jobs;
    S.customJobs = API_STATE.privateJobs.filter(j => j.custom);
  } catch {}

  if (getToken()) {
    try {
      const profRes = await apiFetch("/api/profile");
      if (profRes.profile) {
        S.profile = profRes.profile;
        S.text = profRes.profile.resume_text || S.text;
      } else {
        S.profile = null;
      }
    } catch {}
    try {
      const appRes = await apiFetch("/api/applications");
      S.apps = appRes.applications || [];
    } catch {}
  }
  save();
}

async function initBackend() {
  try {
    const h = await apiFetch("/api/health");
    API_STATE.online = true;
    API_STATE.health = h;
    await syncSessionFromBackend();
    render();
  } catch {
    API_STATE.online = false;
  }
}

// ---------------------------------------------------- LOCAL FALLBACK ENGINE --
const SKILL_RE = Object.entries(SKILLS).map(([k, syns]) => [k, new RegExp("(?:^|[^a-z0-9+#])(?:" + syns.join("|") + ")(?=$|[^a-z0-9+#])", "i")]);
const FAM = {};
FAMILIES.forEach(f => f.forEach(s => { FAM[s] = FAM[s] || new Set(); f.forEach(o => o !== s && FAM[s].add(o)); }));

function skillMatch(have, req) {
  let tot = 0;
  const detail = req.map(s => {
    if (have.has(s)) { tot += 1; return { s, st: "have" }; }
    const sib = [...have].find(h => FAM[s] && FAM[s].has(h));
    if (sib) { tot += 0.5; return { s, st: "partial", via: sib }; }
    return { s, st: "miss" };
  });
  return { score: req.length ? tot / req.length : 0, detail };
}

const BENG = /\b(b\.?\s?tech|b\.\s?e\b\.?|bachelor of (engineering|technology))/;
const MENG = /\b(m\.?\s?tech|m\.\s?e\.|master of (engineering|technology))/;
const STREAMS = [["btech_eee", /electrical|\beee\b/], ["btech_ece", /electronics|\bece\b|e&tc|telecom/], ["btech_aids", /artificial intelligence|data science|ai\s*&\s*(ds|ml)|aiml/],
  ["btech_cse", /computer science|\bcse\b|computer engineering/], ["btech_it", /information technology|\(it\)|\bit\b/], ["btech_mech", /mechanical|\bmech\b|automobile|production/],
  ["btech_civil", /civil/], ["btech_chem", /chemical/], ["btech_aero", /aeronautic|aerospace/]];
const DEG_TESTS = [
  ["mtech", s => MENG.test(s)], ["mca", s => /\bmca\b|master of computer applications/.test(s)], ["bca", s => /\bbca\b|bachelor of computer applications/.test(s)],
  ["msc", s => /\bm\.?\s?sc\b|master of science/.test(s)],
  ["bsc_nursing", s => /\bb\.?\s?sc\b.{0,25}nursing|\bgnm\b/.test(s)], ["bsc_agri", s => /\bb\.?\s?sc\b.{0,25}(agri|horti)/.test(s)],
  ["bsc_cs", s => /\bb\.?\s?sc\b.{0,25}(computer|information tech|\bit\b)/.test(s)],
  ["bsc", s => /\bb\.?\s?sc\b|bachelor of science/.test(s) && !/nursing|agri|horti|computer|information tech|\bit\b/.test(s)],
  ["mbbs", s => /\bmbbs\b/.test(s)], ["bds", s => /\bbds\b/.test(s)], ["md", s => /\b(md|m\.d\.|ms)\b.{0,15}(medicine|surgery|paediatric|pediatric|ortho|gynae)|doctor of medicine/.test(s)],
  ["bpharm", s => /\bb\.?\s?pharm/.test(s)], ["dpharm", s => /\bd\.?\s?pharm/.test(s)], ["bpt", s => /\bbpt\b|physiotherapy/.test(s)],
  ["mcom", s => /\bm\.?\s?com\b|master of commerce/.test(s)], ["bcom", s => /\bb\.?\s?com\b|bachelor of commerce/.test(s)],
  ["mba", s => /\bmba\b|\bpgdm\b|master of business administration/.test(s)], ["bba", s => /\bbba\b|\bbms\b|bachelor of business/.test(s)],
  ["ma", s => /\bm\.a\.?(?=[\s,(]|$)|\bma\s+(in\s+)?(english|economics|history|psychology|political|sociology|hindi|public|education)|master of arts/.test(s)],
  ["ba", s => /\bb\.a\.?(?=[\s,(]|$)|\bba\s+(in\s+)?(english|economics|history|psychology|political|sociology|hindi|hons|llb|journalism)|bachelor of arts/.test(s)],
  ["bjmc", s => /bjmc|mass communication/.test(s)], ["bdes", s => /\bb\.?\s?des\b|bachelor of design/.test(s)], ["barch", s => /\bb\.?\s?arch\b|bachelor of architecture/.test(s)],
  ["bhm", s => /\bbhm\b|hotel management/.test(s)], ["llb", s => /\bllb\b|ll\.b|bachelor of laws/.test(s)], ["llm", s => /\bllm\b|ll\.m|master of laws/.test(s)],
  ["bed", s => /\bb\.\s?ed\b|bachelor of education/.test(s)], ["deled", s => /d\.\s?el\.\s?ed|\bdeled\b|\bd\.ed\b/.test(s)],
  ["ca", s => /chartered accountant|\bca\s*(final|inter|qualified)|^ca\b|\(ca\)/.test(s)], ["cs", s => /company secretary/.test(s)], ["cma", s => /\bcma\b|icwa|cost (and|&) management/.test(s)],
  ["phd", s => /\bph\.?\s?d\b|doctor of philosophy/.test(s)],
  ["diploma_eng", s => /(diploma|polytechnic).{0,40}(engineering|mechanical|civil|electrical|electronics|computer)|polytechnic/.test(s)],
  ["iti", s => /\biti\b|industrial training institute/.test(s)],
  ["10th", s => /\b(10th|sslc|matriculation|class 10)\b/.test(s)],
];
function lineDegrees(s, ctx) {
  const out = [];
  if (BENG.test(s) && !MENG.test(s)) {
    const st = STREAMS.find(([, re]) => re.test(s)) || STREAMS.find(([, re]) => re.test(ctx));
    out.push(st ? st[0] : "eng_generic");
  }
  DEG_TESTS.forEach(([id, t]) => t(s) && out.push(id));
  if (/\b(12th|xii|hsc|higher secondary|intermediate|class 12|puc|senior secondary)\b/.test(s))
    out.push(/pcm|pcb|science/.test(s) ? "12th_sci" : /commerce/.test(s) ? "12th_com" : /arts|humanities/.test(s) ? "12th_arts" : "12th_any");
  return out;
}
const MON = { jan: 0, feb: 1, mar: 2, apr: 3, may: 4, jun: 5, jul: 6, aug: 7, sep: 8, oct: 9, nov: 10, dec: 11 };
function detectYears(lines) {
  let explicit = 0;
  lines.forEach(l => {
    const s = l.toLowerCase();
    const m = s.match(/(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years|yrs)(?:\s+of)?(?:\s+[a-z&]+){0,3}?\s+(?:experience|exp)\b/) || s.match(/experience\s*[:\-]\s*(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years|yrs)/);
    if (m) explicit = Math.max(explicit, parseFloat(m[1]));
  });
  if (explicit) return explicit;
  const RANGE = /(?:(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*)?((?:19|20)\d{2})\s*(?:-|–|—|to)\s*(?:(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*)?((?:19|20)\d{2}|present|current|now|till date|date)/gi;
  const now = new Date(), nowM = now.getFullYear() * 12 + now.getMonth();
  let sec = "none"; const iv = [];
  lines.forEach(l => {
    const s = l.toLowerCase().trim();
    if (s.length < 40 && /^(education|academic|qualification|certifications?|projects?|skills|summary|profile|executive profile|professional summary|achievements|languages|personal)/.test(s)) { sec = "other"; return; }
    if (s.length < 40 && /^(experience|work experience|professional experience|employment|work history|internships?|career history)/.test(s)) { sec = "exp"; return; }
    if (sec === "other" || lineDegrees(s, s).length) return;
    for (const m of s.matchAll(RANGE)) {
      const a = +m[2] * 12 + (m[1] ? MON[m[1]] : 0);
      const b = /^\d/.test(m[4]) ? +m[4] * 12 + (m[3] ? MON[m[3]] : 0) : nowM;
      if (b > a) iv.push([a, b]);
    }
  });
  iv.sort((x, y) => x[0] - y[0]);
  let tot = 0, cur = null;
  iv.forEach(([a, b]) => { if (!cur || a > cur[1]) { if (cur) tot += cur[1] - cur[0]; cur = [a, b]; } else cur[1] = Math.max(cur[1], b); });
  if (cur) tot += cur[1] - cur[0];
  return Math.round(tot / 12 * 10) / 10;
}
function detectAge(raw) {
  const s = raw.toLowerCase();
  let m = s.match(/\bage\s*[:\-]?\s*(\d{2})\b/);
  if (m) return +m[1];
  m = s.match(/(?:dob|d\.o\.b\.?|date of birth)\s*[:\-]?\s*(\d{1,2})[\/\-.](\d{1,2})[\/\-.](\d{4})/);
  if (m) {
    const b = new Date(+m[3], +m[2] - 1, +m[1]), n = new Date();
    let a = n.getFullYear() - b.getFullYear();
    if (n.getMonth() < b.getMonth() || (n.getMonth() === b.getMonth() && n.getDate() < b.getDate())) a--;
    return a;
  }
  return null;
}
function parseResume(text) {
  const raw = text.replace(/\r/g, "");
  const lines = raw.split("\n").map(l => l.trim()).filter(Boolean);
  const low = raw.toLowerCase();
  const degrees = new Set();
  lines.forEach((l, i) => lineDegrees(l.toLowerCase(), (l + " " + (lines[i + 1] || "")).toLowerCase()).forEach(d => degrees.add(d)));
  const degs = [...degrees];
  const catM = low.match(/(?:category|caste)\s*[:\-]?\s*(general|gen|obc|sc|st|ews)\b/);
  return {
    name: lines.find(l => !/[@\d:|]/.test(l) && l.length < 40 && l.split(/\s+/).length <= 4) || "Candidate",
    email: (raw.match(/[\w.+-]+@[\w-]+\.[\w.]+/) || [""])[0],
    phone: (raw.match(/(\+91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}/) || [""])[0],
    skills: SKILL_RE.filter(([, re]) => re.test(low)).map(([k]) => k),
    degrees: degs,
    level: Math.max(0, ...degs.map(d => (DEG[d] || {}).level || 0)),
    years: detectYears(lines),
    age: detectAge(raw),
    category: catM ? ({ gen: "General", general: "General", obc: "OBC", sc: "SC", st: "ST", ews: "EWS" })[catM[1]] : "General",
    pwd: /\b(pwd|pwbd|differently abled|person with disability)\b/.test(low),
    exec: /\b(chief|ceo|coo|cfo|cto|managing director|vice president|general manager)\b/.test(low),
    words: raw.split(/\s+/).filter(Boolean).length,
  };
}
function candLevel(p) {
  const y = p.years;
  let l = y < 2 ? 1 : y < 5 ? 2 : y < 8 ? 3 : y < 12 ? 4 : y < 16 ? 5 : 6;
  if (p.exec && y >= 12) l = Math.max(l, 6);
  return l;
}

function evalPrivate(p, job) {
  const sm = skillMatch(new Set(p.skills), job.skills);
  const degOk = job.degrees.some(d => p.degrees.includes(d));
  const strict = job.degrees.every(d => PROF.has(d));
  const df = degOk ? 1 : p.level >= 3 ? 0.45 : p.level >= 2.5 ? 0.3 : 0.1;
  const y = p.years, need = job.minExp, cl = candLevel(p);
  let ef;
  if (y < need) ef = Math.max(0, 1 - (need - y) / 3);
  else { const over = y - need; ef = over <= 6 ? 1 : Math.max(0.5, 1 - (over - 6) / 20); }
  let score = Math.round(100 * (0.6 * sm.score + 0.2 * df + 0.2 * ef));
  if (cl - job.level >= 2) score -= 8;
  score = Math.max(1, Math.min(98, score));
  let bucket = "none";
  if (strict && !degOk) bucket = "none";
  else if (y >= need - 0.5 && cl - job.level < 3) bucket = "fit";
  else if (y < need - 0.5 && need - y <= 4) bucket = "stretch";
  return { job, score, sm, degOk, strict, bucket, need, y };
}
function evalGovt(p, g) {
  const hasAny = g.qual.any ? g.qual.any.some(d => p.degrees.includes(d)) : true;
  const qOk = g.qual.any ? hasAny && (!g.needAll || p.level >= g.qual.min) : p.level >= g.qual.min;
  const relax = g.noRelax ? 0 : (({ OBC: 3, SC: 5, ST: 5 })[p.category] || 0) + (p.pwd ? 10 : 0);
  const maxAge = g.age[1] + relax;
  const ageKnown = p.age != null && p.age !== "" && !isNaN(p.age);
  const ageOk = !ageKnown || (p.age >= g.age[0] && p.age <= maxAge);
  const sm = skillMatch(new Set(p.skills), g.skills);
  const spec = g.qual.any ? (hasAny ? 1 : 0) : 0.7;
  const ageC = !ageKnown ? 0.7 : maxAge - p.age >= 3 ? 1 : 0.6;
  const score = Math.max(1, Math.min(98, Math.round(100 * (0.35 * sm.score + 0.4 * spec + 0.25 * ageC))));
  const reasons = [];
  if (!qOk) reasons.push("Requires " + g.qual.text);
  if (!ageOk) reasons.push(`Age ${p.age} is outside ${g.age[0]}–${maxAge}`);
  return { g, eligible: qOk && ageOk, qOk, ageOk, ageKnown, relax, maxAge, sm, score, reasons };
}
function results() {
  if (API_STATE.online && API_STATE.matches) return API_STATE.matches;
  const p = S.profile;
  const priv = allPrivate().map(j => evalPrivate(p, j));
  const fit = priv.filter(r => r.bucket === "fit").sort((a, b) => b.score - a.score);
  const stretch = priv.filter(r => r.bucket === "stretch").sort((a, b) => b.score - a.score);
  const gov = S.govt.map(g => evalGovt(p, g));
  const govOk = gov.filter(r => r.eligible).sort((a, b) => b.score - a.score);
  const govNo = gov.filter(r => !r.eligible);
  return { fit, stretch, govOk, govNo };
}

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

// ------------------------------------------------------------ ATS ----------
const MISSPELL = { recieve: "receive", acheive: "achieve", acheived: "achieved", managment: "management", responsibilty: "responsibility", experiance: "experience", expirience: "experience", sucessful: "successful", succesful: "successful", enviroment: "environment", devlopment: "development", developement: "development", knowlege: "knowledge", profesional: "professional", comunication: "communication", analysys: "analysis", seperate: "separate", occured: "occurred", untill: "until", teh: "the", adress: "address", begining: "beginning", definately: "definitely", goverment: "government", independant: "independent", maintainance: "maintenance", neccessary: "necessary", oppurtunity: "opportunity", recomend: "recommend", techincal: "technical", proficent: "proficient", databse: "database", pyhton: "python", javascipt: "javascript", leadeship: "leadership", accomplised: "accomplished" };
const IRREG = { making: "Made", writing: "Wrote", building: "Built", leading: "Led", running: "Ran", creating: "Created", handling: "Handled", testing: "Tested", coordinating: "Coordinated", preparing: "Prepared", managing: "Managed", designing: "Designed", fixing: "Fixed", developing: "Developed", maintaining: "Maintained", supporting: "Supported", analysing: "Analysed", analyzing: "Analyzed", improving: "Improved", writting: "Wrote" };
const ACTION = ["built", "developed", "led", "managed", "designed", "implemented", "created", "improved", "reduced", "increased", "automated", "deployed", "launched", "drove", "owned", "delivered", "optimized", "optimised", "achieved", "grew", "ran", "spearheaded", "streamlined", "negotiated", "mentored", "analysed", "analyzed", "established"];
function improveText(text) {
  const changes = [];
  const out = text.split("\n").map(line => {
    let l = line;
    l = l.replace(/\b(i was |i am )?responsible for (\w+ing)\b/gi, (m, a, v) => IRREG[v.toLowerCase()] || cap(v.toLowerCase().replace(/ing$/, "ed")));
    l = l.replace(/\b(i was |i am )?responsible for\b/gi, "Led");
    l = l.replace(/\bmaking the (\w+) better\b/gi, "improved $1 usability");
    l = l.replace(/\b(i )?worked on\b/gi, "Developed");
    l = l.replace(/\b(i )?helped (to )?/gi, "Supported ");
    l = l.replace(/\bduties included\b/gi, "Delivered");
    l = l.replace(/^(\s*[-•*]?\s*)i\s+(\w)/i, (m, b, c) => b + c.toUpperCase());
    l = l.replace(/\b\w+\b/g, w => { const f = MISSPELL[w.toLowerCase()]; return f ? (w[0] === w[0].toUpperCase() ? cap(f) : f) : w; });
    l = l.replace(/ {2,}/g, " ");
    if (l !== line) changes.push({ from: line, to: l });
    return l;
  }).join("\n");
  return { text: out, changes };
}
function atsCheck(text, role) {
  const low = text.toLowerCase(), p = parseResume(text);
  const has = re => re.test(low);
  const words = p.words;
  const bulletsWithNums = text.split("\n").filter(l => /\d/.test(l) && /(%|\d+\+|₹|\$|cr\b|lakh|users|students|requests|hrs|hours|people|million|\dm\b|\dk\b)/i.test(l)).length;
  const verbs = ACTION.filter(v => new RegExp("\\b" + v + "\\b", "i").test(text));
  const weak = (text.match(/\b(responsible for|worked on|helped|duties included|making the \w+ better)\b/gi) || []);
  const pron = (text.match(/(^|\n)\s*[-•*]?\s*(i|my|me)\b|\b(i was|i am|i have|my role)\b/gi) || []);
  const miss = (text.match(/\b\w+\b/g) || []).filter(w => MISSPELL[w.toLowerCase()]);
  const fancy = /[│┃■◆★✓✔❖►▪]|\t/.test(text);
  const secs = { Summary: /(summary|objective|profile)/, Education: /(education|academic|qualification)/, Experience: /(experience|employment|work history|internship)/, Skills: /(skills|technical skills|competencies)/, "Projects / Certifications": /(projects?|certifications?|achievements)/ };
  const missingSecs = Object.entries(secs).filter(([, re]) => !re.test(low)).map(([k]) => k);
  const roleObj = ROLES.find(r => r.t === role);
  const km = roleObj ? skillMatch(new Set(p.skills), roleObj.s) : null;
  const checks = [
    { ok: !!p.email && !!p.phone, w: 10, t: "Contact details", d: p.email && p.phone ? `Found ${p.email} and ${p.phone}.` : "Add a professional email and a 10-digit phone number at the top." },
    { ok: has(/linkedin|github|portfolio|behance/) ? true : "warn", w: 4, t: "Professional links", d: has(/linkedin|github|portfolio/) ? "LinkedIn / GitHub / portfolio link found." : "Add a LinkedIn or GitHub/portfolio link." },
    { ok: missingSecs.length === 0 ? true : missingSecs.length <= 1 ? "warn" : false, w: 14, t: "Standard section headings", d: missingSecs.length ? "Missing: " + missingSecs.join(", ") + ". ATS parsers look for these exact headings." : "All standard sections present." },
    { ok: words >= 250 && words <= 900 ? true : words >= 120 ? "warn" : false, w: 8, t: "Resume length", d: `${words} words. Aim for 300–800 words (1 page for freshers, max 2 pages for experienced).` },
    { ok: bulletsWithNums >= 3 ? true : bulletsWithNums >= 1 ? "warn" : false, w: 14, t: "Quantified achievements", d: `${bulletsWithNums} line(s) with measurable impact. Add numbers: %, ₹, users, time saved.` },
    { ok: verbs.length >= 5 ? true : verbs.length >= 2 ? "warn" : false, w: 10, t: "Action verbs", d: verbs.length ? `Using: ${verbs.slice(0, 8).join(", ")}.` + (verbs.length < 5 ? " Use more strong verbs (Built, Led, Automated…)." : "") : "Start bullets with strong verbs like Built, Led, Automated, Reduced." },
    { ok: weak.length === 0 ? true : "warn", w: 8, t: "Weak / passive phrases", d: weak.length ? `Found: “${[...new Set(weak.map(w => w.toLowerCase()))].join("”, “")}”. Replace with results-oriented verbs.` : "No weak phrases detected." },
    { ok: pron.length === 0 ? true : "warn", w: 5, t: "First-person pronouns", d: pron.length ? "Avoid “I / my / me” in a resume — write in implied first person." : "No first-person pronouns." },
    { ok: miss.length === 0, w: 10, t: "Spelling mistakes", d: miss.length ? "Possible mistakes: " + [...new Set(miss)].map(w => `${w} → ${MISSPELL[w.toLowerCase()]}`).join(", ") : "No common misspellings found." },
    { ok: !fancy ? true : "warn", w: 5, t: "ATS-safe formatting", d: fancy ? "Special symbols / tabs / table characters found — many ATS cannot read them. Use plain bullets." : "Plain, parseable formatting." },
  ];
  if (km) checks.push({ ok: km.score >= 0.7 ? true : km.score >= 0.4 ? "warn" : false, w: 12, t: `Keywords for “${role}”`, d: `${Math.round(km.score * 100)}% of core keywords present.`, km });
  const total = checks.reduce((a, c) => a + c.w, 0);
  const got = checks.reduce((a, c) => a + (c.ok === true ? c.w : c.ok === "warn" ? c.w / 2 : 0), 0);
  return { score: Math.round(got / total * 100), checks, p, km, improved: improveText(text) };
}

// --------------------------------------------------------- UI HELPERS ------
function toast(msg) { const t = $("#toast"); t.textContent = msg; t.classList.add("show"); clearTimeout(t._h); t._h = setTimeout(() => t.classList.remove("show"), 2400); }
const scoreCol = s => s >= 75 ? "#2f9e44" : s >= 50 ? "#5b3df5" : "#f59f00";
const ring = (s, size = 66) => `<div class="score" style="width:${size}px;height:${size}px;font-size:${Math.max(13, Math.round(size / 4))}px;background:conic-gradient(${scoreCol(s)} ${s * 3.6}deg,#ececf3 0);color:${scoreCol(s)}"><span>${s}%</span></div>`;
const mono = (name, color, size = 46) => `<div class="mono" style="background:${color};width:${size}px;height:${size}px">${esc(initials(name))}</div>`;
const chipsFor = detail => `<div class="chips">${detail.map(d => `<span class="chip ${d.st}" title="${d.st === "partial" ? "Related skill: " + esc(d.via) : d.st === "have" ? "Found in resume" : "Missing"}">${d.st === "have" ? "✓" : d.st === "partial" ? "≈" : "✕"} ${esc(d.s)}</span>`).join("")}</div>`;
const lpa = s => s[1] >= 100 ? `₹${(s[0] / 100).toFixed(1)}–${(s[1] / 100).toFixed(1)} Cr` : `₹${s[0]}–${s[1]} LPA`;
const go = r => { location.hash = "#/" + r; };
const needProfile = () => `<div class="container page"><div class="card empty"><div class="big">📄</div><h2>Upload your resume first</h2><p>We need your resume to compute matches, eligibility and your roadmap.</p>
  <div class="row" style="justify-content:center;margin-top:14px"><button class="btn" onclick="go('analyze')">Upload resume</button><button class="btn ghost" onclick="loadSample('fresher',true)">Try a sample (Fresher)</button></div></div></div>`;

// ------------------------------------------------------------ AUTH MODAL -----
function renderAuthBox() {
  const box = $("#authBox");
  if (!box) return;
  if (!API_STATE.online) {
    box.innerHTML = `<span class="auth-pill" title="Backend offline — running browser demo">Offline Demo</span>`;
    return;
  }
  if (S.user && !S.user.email.endsWith("@talentlens.demo")) {
    box.innerHTML = `<span class="auth-pill">${esc(S.user.name.split(" ")[0])} (${esc(S.user.role)}) <button style="border:0;background:none;color:var(--bad);font-weight:700;padding:0 2px" onclick="logoutUser()" title="Sign out">✕</button></span>`;
  } else {
    box.innerHTML = `<button class="btn sm ghost" onclick="openAuthModal('login')">Sign in</button>`;
  }
}

function openAuthModal(mode = "login") {
  UI.authMode = mode;
  const m = $("#authModal");
  if (!m) return;
  m.style.display = "grid";
  m.innerHTML = `<div class="modal-card">
    <div class="row" style="justify-content:space-between;margin-bottom:12px">
      <h2 style="margin:0">${mode === "login" ? "Sign in" : "Create account"}</h2>
      <button class="btn sm ghost" onclick="closeAuthModal()">✕</button>
    </div>
    <div class="tabs" style="width:100%;margin-bottom:14px">
      <button style="flex:1" class="${mode === "login" ? "on" : ""}" onclick="openAuthModal('login')">Sign in</button>
      <button style="flex:1" class="${mode === "register" ? "on" : ""}" onclick="openAuthModal('register')">Register</button>
    </div>
    ${mode === "register" ? `<div class="field"><label>Full name</label><input id="au_name" placeholder="Priya Sharma"></div>` : ""}
    <div class="field"><label>Email</label><input id="au_email" type="email" placeholder="you@example.com"></div>
    <div class="field"><label>Password</label><input id="au_pass" type="password" placeholder="Min 6 characters" onkeydown="if(event.key==='Enter')submitAuth()"></div>
    ${mode === "register" ? `<div class="field"><label>Role</label><select id="au_role"><option value="candidate">Candidate</option><option value="recruiter">Recruiter</option><option value="admin">Admin</option></select></div>` : ""}
    <button class="btn" style="width:100%;justify-content:center" onclick="submitAuth()">${mode === "login" ? "Sign in" : "Register & continue"}</button>
    <p class="tiny muted" style="margin:10px 0 0;text-align:center">Demo accounts: <code>candidate@talentlens.demo</code> / <code>demo1234</code></p>
  </div>`;
}
function closeAuthModal() { const m = $("#authModal"); if (m) m.style.display = "none"; }

async function submitAuth() {
  const email = ($("#au_email")?.value || "").trim();
  const password = $("#au_pass")?.value || "";
  if (!email || !password) return toast("Email and password are required");
  try {
    let auth;
    if (UI.authMode === "register") {
      const name = ($("#au_name")?.value || "").trim();
      const role = $("#au_role")?.value || "candidate";
      if (!name) return toast("Name is required");
      auth = await apiFetch("/api/auth/register", { method: "POST", json: { name, email, password, role } });
    } else {
      auth = await apiFetch("/api/auth/login", { method: "POST", json: { email, password } });
    }
    setToken(auth.access_token);
    S.user = auth.user;
    S.role = auth.user.role;
    S.chat = [];
    invalidateUserCaches();
    await refreshBackendData();
    closeAuthModal();
    toast(`Signed in as ${auth.user.name}`);
    go(S.role === "candidate" ? (S.profile ? "matches" : "analyze") : S.role === "recruiter" ? "recruiter" : "admin");
    render();
  } catch (e) {
    toast(e.message || "Authentication failed");
  }
}

async function logoutUser() {
  setToken("");
  S.user = null;
  S.profile = null;
  S.apps = [];
  S.chat = [];
  invalidateUserCaches();
  await syncSessionFromBackend();
  toast("Switched back to demo session");
  render();
}

// ------------------------------------------------------------ ROUTER -------
const NAV = {
  candidate: [["home", "Home"], ["analyze", "Upload Resume"], ["matches", "My Matches"], ["jobs", "Jobs & Companies"], ["degrees", "Degrees → Jobs"], ["ats", "ATS Check"], ["roadmap", "Roadmap"], ["assistant", "AI Assistant"], ["tracker", "Applications"]],
  recruiter: [["home", "Home"], ["recruiter", "Recruiter Dashboard"], ["post", "Post a Job"], ["jobs", "Jobs & Companies"]],
  admin: [["home", "Home"], ["admin", "Govt Jobs Admin"], ["jobs", "Jobs & Companies"], ["degrees", "Degrees → Jobs"]],
};
const PAGES = { home: pHome, analyze: pAnalyze, matches: pMatches, jobs: pJobs, degrees: pDegrees, ats: pAts, roadmap: pRoadmap, assistant: pAssistant, tracker: pTracker, recruiter: pRecruiter, post: pPost, admin: pAdmin };

function render() {
  const r = (location.hash.replace("#/", "") || "home").split("?")[0];
  $("#navLinks").innerHTML = NAV[S.role].map(([k, l]) => `<a href="#/${k}" class="${k === r ? "active" : ""}">${l}</a>`).join("");
  document.querySelectorAll("#roleSwitch button").forEach(b => b.classList.toggle("on", b.dataset.role === S.role));
  renderAuthBox();
  $("#app").innerHTML = (PAGES[r] || pHome)();
  if (r === "assistant") { const m = $("#msgs"); if (m) m.scrollTop = m.scrollHeight; }
}
window.addEventListener("hashchange", () => { render(); window.scrollTo(0, 0); });
document.querySelectorAll("#roleSwitch button").forEach(b => b.onclick = async () => {
  const targetRole = b.dataset.role;
  if (API_STATE.online) {
    try {
      const auth = await apiFetch("/api/auth/demo-login", { method: "POST", json: { role: targetRole } });
      setToken(auth.access_token);
      S.user = auth.user;
      S.role = auth.user.role;
      invalidateUserCaches();
      await refreshBackendData();
    } catch {
      S.role = targetRole;
    }
  } else {
    S.role = targetRole;
  }
  save();
  toast(`Logged in as ${cap(S.role)}`);
  go(S.role === "candidate" ? (S.profile ? "matches" : "analyze") : S.role === "recruiter" ? "recruiter" : "admin");
  render();
});

async function switchRoleAndGo(role, route) {
  if (API_STATE.online && S.role !== role) {
    try {
      const auth = await apiFetch("/api/auth/demo-login", { method: "POST", json: { role } });
      setToken(auth.access_token);
      S.user = auth.user;
      S.role = auth.user.role;
      invalidateUserCaches();
      await refreshBackendData();
    } catch { S.role = role; }
  } else {
    S.role = role;
  }
  save();
  go(route);
}

// ============================================================== PAGES ======
function pHome() {
  const cos = Object.values(COMPANIES);
  const feats = [
    ["🧠", "AI Resume Parsing", "Extracts skills, education, experience, age and category from PDF / DOCX resumes using FastAPI + spaCy NLP."],
    ["🎯", "Semantic Match %", "Sentence-BERT / cosine similarity scores every job — understands that “ReactJS” and “React” are the same skill."],
    ["🏢", "Private Jobs by Seniority", "From intern to Manager, MD and CEO — matched to your years and level of experience."],
    ["🏛️", "Government Job Eligibility", "UPSC, SSC, Banking, Railways, PSU, Defence & more — checked against qualification, age limit and category relaxation."],
    ["🧩", "Skill-Gap Analysis", "See exactly which skills you have, which are related, and which are missing for every role."],
    ["✅", "ATS Check & Auto-Fix", "Detects resume mistakes, weak phrases and missing keywords — and rewrites them for you."],
    ["🗺️", "Career & Skill Roadmap", "Week-by-week learning path with courses and projects for your target role or exam."],
    ["💬", "AI Career Assistant", "Ask anything: which jobs suit me, what to learn next, how to crack a government exam."],
  ];
  return `
  <section class="hero"><div class="container">
    <div>
      <span class="pill">✨ <b>${API_STATE.online ? "FastAPI Live" : "Demo"}</b> Private + Government job matching in one place</span>
      <h1>Know exactly which jobs your resume <span class="grad">is ready for.</span></h1>
      <p class="lead">Upload your resume once. TalentLens AI scores it against ${allPrivate().length}+ openings at ${cos.length} top MNCs & employers and ${S.govt.length} government recruitments — with match %, skill gaps, ATS fixes and a personal roadmap.</p>
      <div class="hero-cta">
        <button class="btn" onclick="switchRoleAndGo('candidate','analyze')">📄 Analyze my resume — free</button>
        <button class="btn ghost" onclick="switchRoleAndGo('recruiter','recruiter')">I'm hiring →</button>
      </div>
      <div class="row small muted">Try instantly:
        <button class="btn sm soft" onclick="loadSample('fresher',true)">Fresher (B.Tech CSE)</button>
        <button class="btn sm soft" onclick="loadSample('mid',true)">Data Scientist, 5 yrs</button>
        <button class="btn sm soft" onclick="loadSample('senior',true)">CXO, 22 yrs</button>
      </div>
      <div class="hero-stats">
        <div><b>${allPrivate().length}+</b><span>Private openings</span></div>
        <div><b>${S.govt.length}</b><span>Govt recruitments</span></div>
        <div><b>${DEGREES.length}</b><span>Degrees mapped</span></div>
        <div><b>${Object.keys(SKILLS).length}+</b><span>Skills understood</span></div>
      </div>
    </div>
    <div class="mock">
      <div class="row" style="justify-content:space-between"><b>Your matches</b><span class="chip have">Resume parsed ✓</span></div>
      ${[["Software Development Engineer", "Amazon", "#FF9900", 86, "Private"], ["Associate Software Engineer", "Infosys", "#007CC3", 82, "Private"], ["IBPS SO – IT Officer", "IBPS", "#0b7285", 79, "Govt · Eligible"], ["ISRO Scientist/Engineer 'SC'", "ISRO", "#0b7285", 74, "Govt · Eligible"], ["Data Scientist", "Flipkart", "#2874F0", 58, "Stretch · 2 yrs"]]
      .map(([t, c, col, s, k]) => `<div class="mock-row">${mono(c, col, 38)}<div class="meta"><b>${t}</b><span>${c} · ${k}</span></div>${ring(s, 48)}</div>`).join("")}
    </div>
  </div></section>
  <div class="logos"><p>Openings from leading MNCs & Indian enterprises</p>
    <div class="marquee">${cos.concat(cos).map(c => `<span><i style="width:10px;height:10px;border-radius:3px;background:${c.color};display:inline-block"></i>${esc(c.name)}</span>`).join("")}</div></div>
  <section class="block"><div class="container">
    <div class="section-head"><h2>Everything you need to get hired — <span class="grad">powered by AI</span></h2><p>One platform that combines job matching, resume feedback, government eligibility and career guidance.</p></div>
    <div class="grid g4">${feats.map(([i, t, d]) => `<div class="card feature"><div class="ic">${i}</div><h3>${t}</h3><p>${d}</p></div>`).join("")}</div>
  </div></section>
  <section class="block" style="background:#fff;border-top:1px solid var(--line);border-bottom:1px solid var(--line)"><div class="container">
    <div class="section-head"><h2>How it works</h2><p>From resume to ranked opportunities in seconds.</p></div>
    <div class="grid g4 steps">
      ${[["Upload", "PDF, DOCX or paste text — parsed securely on the FastAPI backend."], ["Parse (NLP)", "spaCy + lexicon extraction of skills, degrees, experience, age & category."], ["Match (SBERT)", "Semantic cosine similarity + seniority rules + government eligibility rules."], ["Act", "Apply, fix your resume, follow the roadmap, track applications."]]
      .map(([t, d]) => `<div class="card step"><h3>${t}</h3><p class="muted small" style="margin:0">${d}</p></div>`).join("")}
    </div>
  </div></section>
  <section class="block"><div class="container grid g2">
    <div class="card"><span class="chip brand">Private sector</span><h2 style="margin-top:10px">Right role, right seniority</h2><p class="muted">A fresher is never shown MD or CEO roles; a 20-year leader isn't flooded with internships. Positions are mapped across 7 levels:</p>
      <div class="chips">${LEVELS.map(l => `<span class="chip">${l}</span>`).join("")}</div></div>
    <div class="card"><span class="chip gov">Government</span><h2 style="margin-top:10px">Eligibility, checked for you</h2><p class="muted">Each recruitment is checked against minimum qualification, specific degrees, age limits and category relaxation (OBC +3, SC/ST +5, PwBD +10).</p>
      <div class="chips">${[...new Set(S.govt.map(g => g.sector))].map(s => `<span class="chip gov">${esc(s)}</span>`).join("")}</div></div>
  </div></section>
  <section class="block" style="padding-top:0"><div class="container grid g3">
    <div class="card"><h3>👩‍💼 For recruiters</h3><p class="muted small">Post a job and get every applicant automatically ranked by semantic match, with one-click shortlisting.</p><button class="btn sm soft" onclick="switchRoleAndGo('recruiter','recruiter')">Open dashboard</button></div>
    <div class="card"><h3>🛡️ For admins</h3><p class="muted small">Maintain government notifications and their eligibility criteria (qualification, age, category).</p><button class="btn sm soft" onclick="switchRoleAndGo('admin','admin')">Open admin</button></div>
    <div class="card"><h3>⚙️ Tech stack</h3><p class="muted small">FastAPI (Python) · SQLAlchemy DB · JWT Auth · spaCy NLP · Sentence-BERT / TF-IDF cosine similarity · LLM API. <br>Status: <b>${API_STATE.online ? `Connected (${esc(API_STATE.health?.semanticEngine || "API")})` : "Offline demo fallback"}</b></p></div>
  </div></section>
  <section class="block" style="padding-top:0"><div class="container"><div class="cta-band"><h2>Stop guessing. Start matching.</h2><p>See your private & government job matches in under a minute.</p><button class="btn ghost" onclick="switchRoleAndGo('candidate','analyze')">Upload resume</button></div></div></section>`;
}

function pAnalyze() {
  return `<div class="container page">
    <div class="page-title"><div><h1>Upload your resume</h1><p>PDF, DOCX or TXT — or paste the text. We'll parse it on the backend and find your private & government matches.</p></div></div>
    <div class="grid g2">
      <div>
        <label class="drop" id="drop" for="file" ondragover="event.preventDefault();this.classList.add('over')" ondragleave="this.classList.remove('over')" ondrop="event.preventDefault();this.classList.remove('over');readFile(event.dataTransfer.files[0])" style="display:block;cursor:pointer">
          <div class="big">⬆️</div><h3>Drag & drop your resume</h3><p class="muted small">or click to browse · PDF / DOCX / TXT</p>
          <input type="file" id="file" accept=".pdf,.docx,.txt" hidden onchange="readFile(this.files[0])">
        </label>
        <div class="card" style="margin-top:16px"><h3>No resume handy? Try a sample</h3>
          <div class="grid" style="gap:10px">
            <button class="btn ghost" onclick="loadSample('fresher')">🎓 Fresher — B.Tech CSE, age 23, OBC</button>
            <button class="btn ghost" onclick="loadSample('mid')">📊 Mid-level — Data Scientist, 5 years, M.Sc Stats</button>
            <button class="btn ghost" onclick="loadSample('senior')">🏢 Senior — COO, 22 years, MBA + B.E. Mech</button>
          </div></div>
      </div>
      <div class="card">
        <div class="row" style="justify-content:space-between"><h3 style="margin:0">Resume text</h3><span class="muted tiny" id="fname"></span></div>
        <textarea class="resume" id="resumeText" placeholder="Paste your resume here…">${esc(S.text)}</textarea>
        <p class="tiny muted">Tip: include DOB/Age and Category (General/OBC/SC/ST/EWS) for accurate government eligibility. You can also edit these after parsing.</p>
        <button class="btn" style="width:100%;justify-content:center" onclick="runAnalysis()">🔍 Analyze resume</button>
      </div>
    </div></div>`;
}

async function readFile(f) {
  if (!f) return;
  $("#fname").textContent = f.name;
  if (API_STATE.online) {
    try {
      const fd = new FormData();
      fd.append("file", f);
      const res = await apiFetch("/api/resumes/upload", { method: "POST", body: fd });
      S.text = res.text;
      S.profile = res.profile;
      S.chat = [];
      invalidateUserCaches();
      save();
      $("#resumeText").value = res.text;
      toast("Resume parsed on backend — click Analyze or view Matches");
      return;
    } catch (e) {
      toast(e.message || "Backend file extraction failed, trying local reader");
    }
  }
  try {
    let text = "";
    const ext = f.name.split(".").pop().toLowerCase();
    if (ext === "pdf") {
      if (!window.pdfjsLib) throw new Error("PDF reader not loaded — paste text instead.");
      pdfjsLib.GlobalWorkerOptions.workerSrc = "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js";
      const pdf = await pdfjsLib.getDocument({ data: await f.arrayBuffer() }).promise;
      for (let i = 1; i <= pdf.numPages; i++) {
        const tc = await (await pdf.getPage(i)).getTextContent();
        let lastY = null;
        tc.items.forEach(it => {
          const y = it.transform[5];
          if (lastY !== null && Math.abs(y - lastY) > 2) text += "\n"; else if (text && !/[\s]$/.test(text)) text += " ";
          text += it.str; lastY = y;
          if (it.hasEOL) { text += "\n"; lastY = null; }
        });
        text += "\n";
      }
    } else if (ext === "docx") {
      if (!window.mammoth) throw new Error("DOCX reader not loaded — paste text instead.");
      text = (await mammoth.extractRawText({ arrayBuffer: await f.arrayBuffer() })).value;
    } else text = await f.text();
    $("#resumeText").value = text.replace(/\n{3,}/g, "\n\n");
    toast("Resume loaded — click Analyze");
  } catch (e) { toast(e.message || "Could not read file"); }
}

async function loadSample(k, run) {
  if (API_STATE.online && S.role !== "candidate") {
    try {
      const auth = await apiFetch("/api/auth/demo-login", { method: "POST", json: { role: "candidate" } });
      setToken(auth.access_token); S.user = auth.user; S.role = "candidate";
    } catch {}
  }
  S.role = "candidate";
  S.text = SAMPLE_RESUMES[k];
  if (run) return analyze(S.text);
  go("analyze"); render(); $("#resumeText").value = S.text; toast("Sample loaded — click Analyze");
}

function runAnalysis() {
  const t = $("#resumeText").value.trim();
  if (t.length < 40) return toast("Please upload or paste a resume first");
  analyze(t);
}

async function analyze(text) {
  if (location.hash !== "#/analyze") { history.replaceState(null, "", "#/analyze"); render(); }
  const steps = ["Extracting text from resume", "Parsing skills, education & experience (NLP)", "Computing semantic similarity (Sentence-BERT)", "Determining seniority level", "Checking government eligibility (qualification · age · category)", "Ranking private & government jobs"];
  $("#app").innerHTML = `<div class="container page"><div class="card" style="max-width:560px;margin:40px auto;text-align:center"><div class="spinner"></div><h2>Analyzing your resume…</h2><div id="steps" style="text-align:left;margin-top:16px"></div></div></div>`;

  let backendDone = null;
  if (API_STATE.online) {
    backendDone = (async () => {
      const res = await apiFetch("/api/resumes/analyze", { method: "POST", json: { text } });
      S.text = res.text;
      S.profile = res.profile;
      invalidateUserCaches();
      await ensureMatches();
    })();
  }

  let i = 0;
  const tick = setInterval(async () => {
    const el = $("#steps");
    if (el) el.innerHTML = steps.map((s, j) => `<div class="small" style="padding:4px 0;color:${j < i ? "var(--good)" : j === i ? "var(--ink)" : "#aaa"}">${j < i ? "✓" : j === i ? "●" : "○"} ${s}</div>`).join("");
    if (++i > steps.length) {
      clearInterval(tick);
      if (backendDone) {
        try { await backendDone; } catch (e) {
          S.text = text; S.profile = parseResume(text);
          toast(e.message || "Analyzed locally");
        }
      } else {
        S.text = text; S.profile = parseResume(text);
      }
      UI.tab = "private"; UI.limit = 20; UI.improved = null; S.chat = []; save(); go("matches");
    }
  }, 220);
}

// ---- matches
async function persistProfilePatch(patch) {
  invalidateUserCaches();
  save();
  if (API_STATE.online && getToken()) {
    try {
      const res = await apiFetch("/api/profile", { method: "PUT", json: patch });
      S.profile = res.profile;
      await ensureMatches();
      save();
    } catch (e) {
      toast(e.message || "Failed to save profile update");
    }
  }
  render();
}

function setP(field, val) {
  const p = S.profile;
  if (field === "age") p.age = val === "" ? null : +val;
  else if (field === "years") p.years = +val || 0;
  else if (field === "pwd") p.pwd = val;
  else p[field] = val;
  persistProfilePatch({ [field]: p[field] });
}
function addSkill(v) {
  v = v.trim().toLowerCase(); if (!v) return;
  const k = SKILLS[v] ? v : (SKILL_RE.find(([, re]) => re.test(" " + v + " ")) || [v])[0];
  if (!S.profile.skills.includes(k)) S.profile.skills.push(k);
  persistProfilePatch({ skills: S.profile.skills });
}
function rmSkill(k) {
  S.profile.skills = S.profile.skills.filter(s => s !== k);
  persistProfilePatch({ skills: S.profile.skills });
}
function addDeg(id) {
  if (id && !S.profile.degrees.includes(id)) {
    S.profile.degrees.push(id);
    S.profile.level = Math.max(...S.profile.degrees.map(d => (DEG[d] || {}).level || 0));
    persistProfilePatch({ degrees: S.profile.degrees });
  }
}
function rmDeg(id) {
  S.profile.degrees = S.profile.degrees.filter(d => d !== id);
  S.profile.level = Math.max(0, ...S.profile.degrees.map(d => (DEG[d] || {}).level || 0));
  persistProfilePatch({ degrees: S.profile.degrees });
}

function profilePanel() {
  const p = S.profile;
  return `<div class="card sticky">
    <div class="row">${mono(p.name, "linear-gradient(135deg,#5b3df5,#a23de0)", 50)}<div><h3 style="margin:0">${esc(p.name)}</h3><div class="muted small">${esc(p.email || "no email found")}</div></div></div>
    <div style="margin-top:14px">
      <div class="kv"><span>Seniority</span><b>${LEVELS[candLevel(p)]}</b></div>
      <div class="kv"><span>Highest education</span><b>${p.level >= 5 ? "Doctorate" : p.level >= 4 ? "Postgraduate" : p.level >= 3 ? "Graduate" : p.level >= 2.5 ? "Diploma" : p.level >= 2 ? "12th" : p.level >= 1 ? "10th" : "—"}</b></div>
    </div>
    <div class="row" style="margin-top:12px">
      <div class="field"><label>Experience (yrs)</label><input type="number" step="0.5" min="0" value="${p.years}" onchange="setP('years',this.value)"></div>
      <div class="field"><label>Age</label><input type="number" min="14" max="70" value="${p.age ?? ""}" placeholder="?" onchange="setP('age',this.value)"></div>
    </div>
    <div class="row">
      <div class="field"><label>Category</label><select onchange="setP('category',this.value)">${["General", "EWS", "OBC", "SC", "ST"].map(c => `<option ${c === p.category ? "selected" : ""}>${c}</option>`).join("")}</select></div>
      <div class="field"><label>PwBD</label><select onchange="setP('pwd',this.value==='Yes')"><option ${!p.pwd ? "selected" : ""}>No</option><option ${p.pwd ? "selected" : ""}>Yes</option></select></div>
    </div>
    ${p.age == null ? `<div class="notice" style="margin-bottom:10px">Age not found in resume — enter it for accurate government eligibility.</div>` : ""}
    <div class="field"><label>Degrees detected</label><div class="chips">${p.degrees.map(d => `<span class="chip brand">${esc((DEG[d] || { name: d }).name)} <x onclick="rmDeg('${d}')">✕</x></span>`).join("") || '<span class="muted small">None detected</span>'}</div>
      <select onchange="addDeg(this.value)" style="margin-top:6px"><option value="">+ Add degree…</option>${DEGREES.map(d => `<option value="${d.id}">${esc(d.name)}</option>`).join("")}</select></div>
    <div class="field"><label>Skills extracted (${p.skills.length})</label><div class="chips">${p.skills.map(s => `<span class="chip">${esc(s)} <x onclick="rmSkill('${esc(s)}')">✕</x></span>`).join("")}</div>
      <input placeholder="+ Add a skill and press Enter" style="margin-top:6px" onkeydown="if(event.key==='Enter')addSkill(this.value)"></div>
    <div class="row"><button class="btn sm soft" onclick="go('ats')">ATS check</button><button class="btn sm soft" onclick="go('roadmap')">Roadmap</button><button class="btn sm ghost" onclick="go('analyze')">New resume</button></div>
  </div>`;
}

function privCard(r, opts = {}) {
  const j = r.job, c = company(j), applied = S.apps.some(a => a.jobId === j.id);
  const miss = r.sm.detail.filter(d => d.st === "miss").map(d => d.s);
  return `<div class="job" id="j_${j.id}">
    ${mono(c.name, c.color)}
    <div>
      <h3>${esc(j.title)}</h3>
      <div class="sub">${esc(c.name)} · ${esc(j.location)} · ${esc(j.type)}</div>
      <div class="meta"><span class="badge lv">${LEVELS[j.level]}</span><span>💼 ${j.minExp ? j.minExp + "+ yrs" : "0 yrs / Fresher"}</span><span>💰 ${lpa(j.salary)}</span><span>🗂 ${esc(j.dept)}</span><span>🕑 ${j.posted}d ago</span><span>👥 ${j.openings} openings</span></div>
      ${opts.stretch ? `<div class="notice" style="margin:6px 0">Needs ${r.need} yrs experience — you have ${r.y}. Reachable in ~${Math.ceil(r.need - r.y)} year(s).</div>` : ""}
      ${chipsFor(r.sm.detail)}
      <div class="details">
        <b class="small">Why this match</b>
        <div class="elig">
          <div>🧩 Skills: <b>${Math.round(r.sm.score * 100)}%</b> (${r.sm.detail.filter(d => d.st === "have").length} exact, ${r.sm.detail.filter(d => d.st === "partial").length} related)</div>
          <div>🎓 Degree: <b>${r.degOk ? "Preferred degree ✓" : "Not a listed degree"}</b></div>
          <div>📈 Experience: <b>${r.y} / ${r.need}+ yrs</b></div>
        </div>
        <div class="small muted">Preferred degrees: ${j.degrees.map(d => (DEG[d] || { name: d }).name).join(", ") || "Any"}</div>
        ${miss.length ? `<p class="small"><b>Skill-gap report:</b> learn <b>${miss.join(", ")}</b> to raise this match to ~${Math.min(98, r.score + Math.round(60 * miss.length / Math.max(1, j.skills.length) * 0.8))}%.</p>` : `<p class="small"><b>No missing core skills 🎉</b></p>`}
      </div>
    </div>
    <div class="actions">${ring(r.score)}
      <button class="btn sm" ${applied ? "disabled" : ""} onclick="apply('private','${j.id}',${r.score})">${applied ? "Applied ✓" : "Apply"}</button>
      <button class="btn sm ghost" onclick="this.closest('.job').classList.toggle('open')">Details</button>
      <button class="btn sm soft" onclick="UI.roadRole='${esc(j.title)}';UI.roadTab='private';go('roadmap')">Roadmap</button>
    </div></div>`;
}

function govCard(r) {
  const g = r.g, applied = S.apps.some(a => a.jobId === g.id);
  return `<div class="job">
    ${mono(g.org, "#0b7285")}
    <div>
      <h3>${esc(g.name)}</h3>
      <div class="sub">${esc(g.org)} · ${esc(g.sector)} · Pay: ${esc(g.pay)} · ~${(+g.vac).toLocaleString("en-IN")} vacancies (sample)</div>
      <div class="meta"><b style="color:var(--ink)">Posts:</b></div>
      <div class="chips">${g.posts.map(x => `<span class="chip gov">${esc(x)}</span>`).join("")}</div>
      <div class="elig">
        <div>${r.qOk ? "✅" : "❌"} Qualification: ${esc(g.qual.text)}</div>
        <div>${!r.ageKnown ? "⚠️" : r.ageOk ? "✅" : "❌"} Age: ${g.age[0]}–${g.age[1]}${r.relax ? ` (+${r.relax} relaxation → ${r.maxAge})` : g.noRelax ? " (no relaxation)" : ""}${r.ageKnown ? ` · you: ${S.profile.age}` : " · age unknown"}</div>
        <div>✅ Category: ${esc(S.profile.category)}${S.profile.pwd ? " + PwBD" : ""}</div>
      </div>
      ${r.reasons.length ? `<div class="notice">${r.reasons.map(esc).join(" · ")}</div>` : ""}
      <div class="details"><b class="small">Exam / role skill relevance</b>${chipsFor(r.sm.detail)}</div>
    </div>
    <div class="actions">${r.eligible ? ring(r.score) : `<span class="badge no">Not eligible</span>`}
      ${r.eligible ? `<button class="btn sm gov" ${applied ? "disabled" : ""} onclick="apply('govt','${g.id}',${r.score})">${applied ? "Tracking ✓" : "Apply / Track"}</button>` : ""}
      <button class="btn sm ghost" onclick="this.closest('.job').classList.toggle('open')">Details</button>
      ${r.eligible ? `<button class="btn sm soft" onclick="UI.roadGovt='${g.id}';UI.roadTab='govt';go('roadmap')">Prep plan</button>` : ""}
    </div></div>`;
}

function pMatches() {
  if (!S.profile) return needProfile();
  ensureMatches();
  const R = results(), f = UI.f;
  const filt = list => list.filter(r => {
    const j = r.job, c = company(j);
    return (!f.q || (j.title + " " + c.name + " " + j.skills.join(" ")).toLowerCase().includes(f.q.toLowerCase())) && (!f.dept || j.dept === f.dept) && (f.level === "" || j.level === +f.level) && r.score >= f.min;
  });
  const fit = filt(R.fit), str = filt(R.stretch);
  const depts = [...new Set(allPrivate().map(j => j.dept))].sort();
  let body;
  if (UI.tab === "private") {
    const levelsHit = [...new Set(R.fit.map(r => r.job.level))].sort();
    body = `<div class="row" style="margin-bottom:12px">
        <input placeholder="Search title, company, skill…" value="${esc(f.q)}" onchange="UI.f.q=this.value;render()" style="flex:2;min-width:180px;border:1px solid var(--line);border-radius:10px;padding:9px 11px">
        <select onchange="UI.f.dept=this.value;render()" style="border:1px solid var(--line);border-radius:10px;padding:9px"><option value="">All departments</option>${depts.map(d => `<option ${d === f.dept ? "selected" : ""}>${d}</option>`).join("")}</select>
        <select onchange="UI.f.level=this.value;render()" style="border:1px solid var(--line);border-radius:10px;padding:9px"><option value="">All levels</option>${LEVELS.map((l, i) => `<option value="${i}" ${String(i) === f.level ? "selected" : ""}>${l}</option>`).join("")}</select>
        <label class="small muted">Min match ${f.min}% <input type="range" min="0" max="90" step="5" value="${f.min}" onchange="UI.f.min=+this.value;render()"></label>
      </div>
      <p class="small muted">Positions suited to your seniority (<b>${LEVELS[candLevel(S.profile)]}</b>, ${S.profile.years} yrs): ${levelsHit.map(l => LEVELS[l]).join(" · ") || "—"}</p>
      ${fit.slice(0, UI.limit).map(r => privCard(r)).join("") || `<div class="card empty">No private matches with these filters.</div>`}
      ${fit.length > UI.limit ? `<div style="text-align:center"><button class="btn ghost" onclick="UI.limit+=20;render()">Show more (${fit.length - UI.limit} left)</button></div>` : ""}`;
  } else if (UI.tab === "govt") {
    body = `<p class="small muted">Eligibility checked against qualification, age limit (with ${esc(S.profile.category)}${S.profile.pwd ? " + PwBD" : ""} relaxation) and category. Sorted by match.</p>
      ${R.govOk.map(govCard).join("") || `<div class="card empty"><div class="big">🏛️</div>No eligible government posts with the current profile. Check age/degree in the panel.</div>`}
      <details class="card" style="margin-top:14px"><summary>Not eligible (${R.govNo.length}) — see why</summary>${R.govNo.map(r => `<div class="kv"><span>${esc(r.g.name)}</span><b class="small" style="color:var(--bad);text-align:right">${r.reasons.map(esc).join(" · ")}</b></div>`).join("")}</details>`;
  } else {
    body = `<p class="small muted">Higher positions you can grow into within the next few years. Close the skill gaps now.</p>${str.slice(0, 30).map(r => privCard(r, { stretch: true })).join("") || `<div class="card empty">No stretch roles — you're already at the top level for your profile! 🚀</div>`}`;
  }
  const top = R.fit[0], gtop = R.govOk[0];
  return `<div class="container page">
    <div class="page-title"><div><h1>Your job matches</h1><p>Based on ${S.profile.skills.length} skills, ${S.profile.degrees.length} qualification(s) and ${S.profile.years} years of experience${R.engine ? ` · engine: ${esc(R.engine)}` : ""}.</p></div></div>
    <div class="grid g4" style="margin-bottom:18px">
      <div class="card stat"><b>${R.fit.length}</b><span>Suitable private positions</span></div>
      <div class="card stat"><b>${R.govOk.length}</b><span>Eligible government recruitments</span></div>
      <div class="card stat"><b>${top ? top.score + "%" : "—"}</b><span>Best private match${top ? ": " + esc(top.job.title) : ""}</span></div>
      <div class="card stat"><b>${gtop ? gtop.score + "%" : "—"}</b><span>Best govt match${gtop ? ": " + esc(gtop.g.org) : ""}</span></div>
    </div>
    <div class="profile">${profilePanel()}
      <div>
        <div class="tabs">
          <button class="${UI.tab === "private" ? "on" : ""}" onclick="UI.tab='private';render()">🏢 Private Jobs<span class="count">${fit.length}</span></button>
          <button class="${UI.tab === "govt" ? "on" : ""}" onclick="UI.tab='govt';render()">🏛️ Government Jobs<span class="count">${R.govOk.length}</span></button>
          <button class="${UI.tab === "stretch" ? "on" : ""}" onclick="UI.tab='stretch';render()">🚀 Next-level roles<span class="count">${str.length}</span></button>
        </div>
        ${body}
      </div></div></div>`;
}

async function apply(kind, id, score) {
  if (S.apps.some(a => a.jobId === id)) return toast("Already applied");
  if (API_STATE.online && getToken()) {
    try {
      const res = await apiFetch("/api/applications", { method: "POST", json: { kind, jobId: id, score } });
      S.apps.unshift(res.application);
      save(); render();
      toast(kind === "govt" ? "Added to tracker — in production this opens the official notification" : `Applied to ${res.application.title} at ${res.application.company}!`);
      return;
    } catch (e) {
      return toast(e.message || "Could not submit application");
    }
  }
  let title, comp;
  if (kind === "private") { const j = allPrivate().find(x => x.id === id); title = j.title; comp = company(j).name; }
  else { const g = S.govt.find(x => x.id === id); title = g.name; comp = g.org; }
  S.apps.push({ id: uid(), kind, jobId: id, title, company: comp, score, date: new Date().toLocaleDateString("en-IN"), status: "Applied" });
  save(); render();
  toast(kind === "govt" ? "Added to tracker — in production this opens the official notification" : `Applied to ${title} at ${comp}!`);
}

// ---- jobs & companies
function pJobs() {
  const jf = UI.jf, p = S.profile;
  const counts = {};
  allPrivate().forEach(j => counts[j.company] = (counts[j.company] || 0) + 1);
  const companies = Object.entries(counts).sort((a, b) => b[1] - a[1]);
  let list = allPrivate().filter(j => {
    const c = company(j);
    return (!jf.q || (j.title + " " + c.name + " " + j.skills.join(" ") + " " + j.location).toLowerCase().includes(jf.q.toLowerCase())) && (!jf.company || j.company === jf.company) && (!jf.dept || j.dept === jf.dept) && (jf.level === "" || j.level === +jf.level);
  });
  let rows = list.map(j => p ? evalPrivate(p, j) : { job: j, score: null, sm: { detail: j.skills.map(s => ({ s, st: "" })), score: 0 }, need: j.minExp, y: 0 });
  if (p) rows.sort((a, b) => b.score - a.score); else rows.sort((a, b) => a.job.posted - b.job.posted);
  const depts = [...new Set(allPrivate().map(j => j.dept))].sort();
  const card = r => {
    if (p) return privCard(r);
    const j = r.job, c = company(j);
    return `<div class="job">${mono(c.name, c.color)}<div><h3>${esc(j.title)}</h3><div class="sub">${esc(c.name)} · ${esc(j.location)}</div>
      <div class="meta"><span class="badge lv">${LEVELS[j.level]}</span><span>💼 ${j.minExp}+ yrs</span><span>💰 ${lpa(j.salary)}</span><span>🗂 ${esc(j.dept)}</span><span>🕑 ${j.posted}d ago</span></div>
      <div class="chips">${j.skills.map(s => `<span class="chip">${esc(s)}</span>`).join("")}</div></div>
      <div class="actions"><button class="btn sm" onclick="switchRoleAndGo('candidate','analyze')">Check my match</button></div></div>`;
  };
  const gov = S.govt.map(g => p ? evalGovt(p, g) : null);
  return `<div class="container page">
    <div class="page-title"><div><h1>Jobs & Companies</h1><p>${allPrivate().length} private openings at ${companies.length} employers · ${S.govt.length} government recruitments${p ? " · sorted by your match" : ""}</p></div></div>
    <h3>Top hiring companies</h3>
    <div class="grid g4" style="margin-bottom:22px">${companies.slice(0, UI.allCos ? 99 : 12).map(([id, n]) => { const c = COMPANIES[id] || { name: allPrivate().find(j => j.company === id).companyName, color: "#5b3df5", sector: "" }; return `<div class="card row" style="padding:12px;cursor:pointer;${jf.company === id ? "outline:2px solid var(--brand)" : ""}" onclick="UI.jf.company=UI.jf.company==='${id}'?'':'${id}';UI.jf.tab='private';render()">${mono(c.name, c.color, 40)}<div style="flex:1;min-width:0"><b class="small" style="display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(c.name)}</b><span class="tiny muted">${esc(c.sector || "")} · ${n} jobs</span></div></div>`; }).join("")}</div>
    ${companies.length > 12 ? `<p><button class="btn sm ghost" onclick="UI.allCos=!UI.allCos;render()">${UI.allCos ? "Show fewer" : `Show all ${companies.length} companies`}</button></p>` : ""}
    <div class="tabs"><button class="${jf.tab === "private" ? "on" : ""}" onclick="UI.jf.tab='private';render()">🏢 Private<span class="count">${list.length}</span></button><button class="${jf.tab === "govt" ? "on" : ""}" onclick="UI.jf.tab='govt';render()">🏛️ Government<span class="count">${S.govt.length}</span></button></div>
    ${jf.tab === "private" ? `
    <div class="row" style="margin-bottom:14px">
      <input placeholder="Search job title, skill, company, city…" value="${esc(jf.q)}" onchange="UI.jf.q=this.value;render()" style="flex:2;min-width:200px;border:1px solid var(--line);border-radius:10px;padding:9px 11px">
      <select onchange="UI.jf.company=this.value;render()" style="border:1px solid var(--line);border-radius:10px;padding:9px"><option value="">All companies</option>${companies.map(([id]) => `<option value="${id}" ${id === jf.company ? "selected" : ""}>${esc(company({ company: id, companyName: (allPrivate().find(j => j.company === id) || {}).companyName }).name)}</option>`).join("")}</select>
      <select onchange="UI.jf.dept=this.value;render()" style="border:1px solid var(--line);border-radius:10px;padding:9px"><option value="">All departments</option>${depts.map(d => `<option ${d === jf.dept ? "selected" : ""}>${d}</option>`).join("")}</select>
      <select onchange="UI.jf.level=this.value;render()" style="border:1px solid var(--line);border-radius:10px;padding:9px"><option value="">All levels</option>${LEVELS.map((l, i) => `<option value="${i}" ${String(i) === jf.level ? "selected" : ""}>${l}</option>`).join("")}</select>
      ${jf.q || jf.company || jf.dept || jf.level !== "" ? `<button class="btn sm ghost" onclick="UI.jf={q:'',company:'',dept:'',level:'',tab:'private'};render()">Clear</button>` : ""}
    </div>
    ${rows.slice(0, UI.jlimit).map(card).join("") || `<div class="card empty">No jobs found.</div>`}
    ${rows.length > UI.jlimit ? `<div style="text-align:center"><button class="btn ghost" onclick="UI.jlimit+=30;render()">Load more (${rows.length - UI.jlimit})</button></div>` : ""}`
    : `<div class="card" style="padding:0;overflow:auto"><table><tr><th>Recruitment</th><th>Organisation</th><th>Posts</th><th>Qualification</th><th>Age</th><th>Pay</th>${p ? "<th>You</th>" : ""}</tr>
      ${S.govt.map((g, i) => `<tr><td><b>${esc(g.name)}</b><div class="tiny muted">${esc(g.sector)}</div></td><td>${esc(g.org)}</td><td class="small">${g.posts.map(esc).join(", ")}</td><td class="small">${esc(g.qual.text)}</td><td>${g.age[0]}–${g.age[1]}</td><td class="small">${esc(g.pay)}</td>${p ? `<td>${gov[i].eligible ? `<span class="badge ok">Eligible · ${gov[i].score}%</span>` : `<span class="badge no" title="${esc(gov[i].reasons.join("; "))}">Not eligible</span>`}</td>` : ""}</tr>`).join("")}
    </table></div>`}
  </div>`;
}

// ---- degrees → jobs explorer
function degreeJobs(id) {
  const d = DEG[id];
  const roles = ROLES.filter(r => r.d.includes(id));
  const gov = S.govt.map(g => {
    const hasAny = g.qual.any ? g.qual.any.includes(id) : true;
    const ok = g.qual.any ? hasAny && (!g.needAll || d.level >= g.qual.min) : d.level >= g.qual.min;
    const needsMore = !!(g.qual.any && hasAny && g.needAll && d.level < g.qual.min);
    return { g, ok, needsMore };
  });
  return { roles, gov: gov.filter(x => x.ok), cond: gov.filter(x => x.needsMore) };
}
function pDegrees() {
  const groups = {};
  DEGREES.filter(d => !UI.degQ || d.name.toLowerCase().includes(UI.degQ.toLowerCase())).forEach(d => (groups[d.group] = groups[d.group] || []).push(d));
  const d = DEG[UI.deg], J = degreeJobs(UI.deg);
  const skills = {};
  J.roles.forEach(r => r.s.forEach(s => skills[s] = (skills[s] || 0) + 1));
  const topSkills = Object.entries(skills).sort((a, b) => b[1] - a[1]).slice(0, 14);
  const byLevel = {};
  J.roles.forEach(r => (byLevel[r.lv] = byLevel[r.lv] || []).push(r));
  const mine = S.profile && S.profile.degrees.includes(UI.deg);
  return `<div class="container page">
    <div class="page-title"><div><h1>Degrees → Jobs explorer</h1><p>Every degree mapped to suitable private-sector positions (by seniority) and government posts it makes you eligible for.</p></div></div>
    <div class="profile">
      <div class="card sticky deg-list" style="max-height:calc(100vh - 110px);overflow:auto;padding:12px">
        <input placeholder="Search degree…" value="${esc(UI.degQ)}" oninput="UI.degQ=this.value;clearTimeout(window._dq);window._dq=setTimeout(()=>{render();const i=document.querySelector('.deg-list input');i.focus();i.setSelectionRange(i.value.length,i.value.length)},250)" style="width:100%;border:1px solid var(--line);border-radius:10px;padding:8px 10px">
        ${Object.entries(groups).map(([g, ds]) => `<h5>${g}</h5>${ds.map(x => `<button class="${x.id === UI.deg ? "on" : ""}" onclick="UI.deg='${x.id}';render();window.scrollTo(0,0)">${esc(x.name)}${S.profile && S.profile.degrees.includes(x.id) ? " ⭐" : ""}</button>`).join("")}`).join("")}
      </div>
      <div>
        <div class="card" style="margin-bottom:16px">
          <span class="chip brand">${esc(d.group)}</span>${mine ? ' <span class="chip have">Your degree</span>' : ""}
          <h2 style="margin-top:8px">${esc(d.name)}</h2>
          <div class="grid g3" style="margin-top:10px"><div class="stat" style="padding:0"><b>${J.roles.length}</b><span>Private job roles</span></div><div class="stat" style="padding:0"><b>${J.roles.reduce((a, r) => a + r.c.length, 0)}</b><span>Openings</span></div><div class="stat" style="padding:0"><b>${J.gov.length}</b><span>Govt recruitments eligible*</span></div></div>
          ${topSkills.length ? `<p class="small" style="margin-bottom:4px"><b>Most-demanded skills for this degree:</b></p><div class="chips">${topSkills.map(([s]) => `<span class="chip ${S.profile ? (S.profile.skills.includes(s) ? "have" : "miss") : ""}">${esc(s)}</span>`).join("")}</div>` : ""}
        </div>
        <h3>🏢 Private sector positions</h3>
        ${J.roles.length ? Object.keys(byLevel).sort().map(lv => `<div class="card" style="margin-bottom:10px"><span class="badge lv">${LEVELS[lv]}</span>
          <table style="margin-top:6px"><tr><th>Position</th><th>Experience</th><th>Salary (indicative)</th><th>Hiring companies</th></tr>
          ${byLevel[lv].map(r => `<tr><td><b>${esc(r.t)}</b><div class="tiny muted">${esc(r.dept)}</div></td><td>${r.x ? r.x + "+ yrs" : "Fresher"}</td><td>${lpa(r.sal)}</td><td class="small">${r.c.map(c => COMPANIES[c] ? COMPANIES[c].name : c).join(", ")}</td></tr>`).join("")}</table></div>`).join("")
          : `<div class="card muted small">This qualification mainly leads to government posts and further study. Consider a graduate degree to unlock private roles.</div>`}
        <h3 style="margin-top:22px">🏛️ Government jobs you're qualified for <span class="tiny muted">(*age limits still apply)</span></h3>
        <div class="card" style="padding:0;overflow:auto"><table><tr><th>Recruitment</th><th>Posts</th><th>Age</th><th>Pay</th></tr>
          ${J.gov.map(({ g }) => `<tr><td><b>${esc(g.name)}</b><div class="tiny muted">${esc(g.org)}</div></td><td class="small">${g.posts.map(esc).join(", ")}</td><td>${g.age[0]}–${g.age[1]}</td><td class="small">${esc(g.pay)}</td></tr>`).join("") || `<tr><td colspan="4" class="muted">No direct government recruitments in the list.</td></tr>`}
        </table></div>
        ${J.cond.length ? `<p class="small notice" style="margin-top:10px">Also possible with an additional qualification: ${J.cond.map(x => `<b>${esc(x.g.name)}</b> (${esc(x.g.qual.text)})`).join(", ")}</p>` : ""}
      </div></div></div>`;
}

// ---- ATS
async function ensureAts(text, role) {
  if (!API_STATE.online) return;
  const key = text + "||" + role;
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

function pAts() {
  if (!S.profile) return needProfile();
  const R = results();
  if (!UI.atsRole) UI.atsRole = R.fit[0] ? (ROLES.find(r => r.t === R.fit[0].job.title) || ROLES[0]).t : ROLES[0].t;
  ensureAts(S.text, UI.atsRole);
  const A = (API_STATE.online && API_STATE.ats && API_STATE.atsKey === (S.text + "||" + UI.atsRole))
    ? API_STATE.ats
    : atsCheck(S.text, UI.atsRole);
  const imp = A.improved || improveText(S.text);
  const icon = ok => ok === true ? `<div class="ic" style="background:var(--good)">✓</div>` : ok === "warn" ? `<div class="ic" style="background:var(--warn)">!</div>` : `<div class="ic" style="background:var(--bad)">✕</div>`;
  return `<div class="container page">
    <div class="page-title"><div><h1>ATS compatibility & resume mistakes</h1><p>How an Applicant Tracking System will read your resume — and how to fix it for a chosen role.</p></div>
      <div class="field" style="min-width:280px;margin:0"><label>Target job role</label><select onchange="UI.atsRole=this.value;render()">${[...new Set(ROLES.map(r => r.t))].map(t => `<option ${t === UI.atsRole ? "selected" : ""}>${esc(t)}</option>`).join("")}</select></div></div>
    <div class="grid" style="grid-template-columns:300px 1fr;gap:20px;align-items:start">
      <div class="card" style="text-align:center"><div style="display:flex;justify-content:center">${ring(A.score, 140)}</div>
        <h3 style="margin-top:12px">ATS score</h3><p class="muted small">${A.score >= 80 ? "Great — your resume is ATS-friendly." : A.score >= 60 ? "Good, but a few fixes will raise your shortlist rate." : "Needs work — fix the red items first."}</p>
        ${A.km ? `<div style="text-align:left"><b class="small">Keywords for ${esc(UI.atsRole)}</b>${chipsFor(A.km.detail)}</div>` : ""}
      </div>
      <div class="card">${A.checks.map(c => `<div class="check">${icon(c.ok)}<div><b>${esc(c.t)}</b><div class="small muted">${esc(c.d)}</div></div></div>`).join("")}</div>
    </div>
    <div class="card" style="margin-top:20px">
      <div class="row" style="justify-content:space-between"><h3 style="margin:0">✨ AI resume corrections (${imp.changes.length})</h3>
        <div class="row">${imp.changes.length ? `<button class="btn sm" onclick="applyFixes()">Apply fixes to my resume</button>` : ""}<button class="btn sm ghost" onclick="navigator.clipboard.writeText((API_STATE.ats?.improved?.text) || improveText(S.text).text);toast('Improved resume copied')">Copy improved text</button></div></div>
      ${imp.changes.length ? imp.changes.map(c => `<div class="diff small" style="padding:10px 0;border-bottom:1px solid var(--line)"><div><del>${esc(c.from)}</del></div><div><ins>${esc(c.to)}</ins></div></div>`).join("") : `<p class="muted small">No automatic corrections needed — nice!</p>`}
      ${A.km && A.km.detail.some(d => d.st !== "have") ? `<p class="small" style="margin-top:12px"><b>Role-specific suggestion:</b> if you genuinely have experience with <b>${A.km.detail.filter(d => d.st !== "have").map(d => d.s).join(", ")}</b>, mention it explicitly in Skills and in a project bullet — ATS filters for ${esc(UI.atsRole)} look for these exact terms.</p>` : ""}
    </div></div>`;
}
async function applyFixes() {
  if (API_STATE.online && getToken()) {
    try {
      const res = await apiFetch("/api/ats/apply-fixes", { method: "POST", json: { text: S.text, role: UI.atsRole } });
      S.text = res.text;
      S.profile = res.profile;
      API_STATE.ats = res.ats;
      API_STATE.atsKey = S.text + "||" + UI.atsRole;
      invalidateUserCaches();
      API_STATE.ats = res.ats;
      API_STATE.atsKey = S.text + "||" + UI.atsRole;
      save(); render();
      toast(`${res.changes.length} fixes applied — ATS score updated`);
      return;
    } catch (e) {
      toast(e.message || "Could not apply fixes");
      return;
    }
  }
  const r = improveText(S.text); S.text = r.text; S.profile = Object.assign(parseResume(S.text), { age: S.profile.age, category: S.profile.category, pwd: S.profile.pwd }); save(); render(); toast(`${r.changes.length} fixes applied — ATS score updated`);
}

// ---- roadmap
function pRoadmap() {
  if (!S.profile) return needProfile();
  const p = S.profile, R = results();
  const roleTitles = [...new Set(ROLES.map(r => r.t))];
  if (!UI.roadRole) UI.roadRole = R.fit[0] ? R.fit[0].job.title : roleTitles[0];
  const role = ROLES.find(r => r.t === UI.roadRole) || ROLES[0];
  const ev = evalPrivate(p, { ...role, id: "x", title: role.t, level: role.lv, minExp: role.x, degrees: role.d, skills: role.s, salary: role.sal, dept: role.dept });
  const gaps = ev.sm.detail.filter(d => d.st === "miss").concat(ev.sm.detail.filter(d => d.st === "partial"));
  const res = s => (RESOURCES[s] || RESOURCES.default);
  const phase = (t, w, items, extra = "") => `<div class="tl"><b>${t}</b> <span class="muted small">· ${w}</span><div class="card" style="margin-top:8px;padding:14px">${items}${extra}</div></div>`;
  const skillBlock = arr => arr.map(d => `<div style="margin-bottom:8px"><span class="chip ${d.st}">${d.st === "partial" ? "≈ deepen" : "✕ learn"} ${esc(d.s)}</span>${d.via ? `<span class="tiny muted"> (builds on your ${esc(d.via)})</span>` : ""}<ul class="small" style="margin:6px 0 0">${res(d.s).map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>`).join("");
  const ladder = ROLES.filter(r => r.dept === role.dept || (role.dept === "Leadership" || role.dept === "C-Suite") && (r.dept === "Leadership" || r.dept === "C-Suite")).sort((a, b) => a.lv - b.lv || a.x - b.x);
  const g1 = gaps.slice(0, 2), g2 = gaps.slice(2, 4), g3 = gaps.slice(4);
  const privHtml = `
    <div class="grid" style="grid-template-columns:1fr 340px;gap:20px;align-items:start">
      <div class="card"><div class="row" style="justify-content:space-between"><div><h2 style="margin:0">${esc(role.t)}</h2><p class="muted small" style="margin:4px 0 0">${LEVELS[role.lv]} · ${role.x}+ yrs · ${lpa(role.sal)} · hiring: ${role.c.map(c => COMPANIES[c] ? COMPANIES[c].name : c).join(", ")}</p></div>${ring(ev.score)}</div>
        ${ev.need > p.years ? `<div class="notice" style="margin-top:12px">Experience gap: this role needs ${ev.need}+ years (you have ${p.years}). Follow the skill plan and grow through the stepping-stone roles in the career ladder →</div>` : ""}
        <div class="timeline" style="margin-top:20px">
          ${gaps.length === 0 ? phase("You already have every core skill 🎉", "now", `<p class="small">Focus on proof: 2 strong portfolio projects, quantified resume bullets, and interview practice.</p>`) : ""}
          ${g1.length ? phase("Phase 1 — Foundations", "Weeks 1–4", skillBlock(g1)) : ""}
          ${g2.length ? phase("Phase 2 — Core skills + project", "Weeks 5–8", skillBlock(g2), `<p class="small"><b>Project:</b> build one end-to-end project using ${g1.concat(g2).map(d => d.s).join(", ")} and publish it on GitHub / portfolio.</p>`) : ""}
          ${g3.length ? phase("Phase 3 — Advanced & certification", "Weeks 9–12", skillBlock(g3), `<p class="small"><b>Certify:</b> one recognised certification related to ${esc(role.dept)}.</p>`) : ""}
          ${phase("Phase " + (1 + [g1, g2, g3].filter(x => x.length).length) + " — Apply & interview", "Final 4 weeks", `<ul class="small" style="margin:0"><li>Raise ATS score to 80%+ for “${esc(role.t)}” (<a href="#/ats" onclick="UI.atsRole='${esc(role.t)}'">open ATS check</a>)</li><li>Apply to ${role.c.length * 3}+ openings incl. ${role.c.slice(0, 3).map(c => COMPANIES[c] ? COMPANIES[c].name : c).join(", ")}</li><li>${role.lv >= 4 ? "Prepare leadership stories (STAR), a 90-day plan and business-case presentations" : "Practise 2 mock interviews per week (technical + HR)"}</li></ul>`)}
        </div></div>
      <div class="card sticky"><h3>Career ladder · ${esc(role.dept)}</h3>
        ${ladder.map(r => { const e = evalPrivate(p, { id: "y", title: r.t, level: r.lv, minExp: r.x, degrees: r.d, skills: r.s, salary: r.sal, dept: r.dept }); return `<div class="kv" style="cursor:pointer;${r.t === role.t ? "font-weight:700;color:var(--brand)" : ""}" onclick="UI.roadRole='${esc(r.t)}';render()"><div>${esc(r.t)}<div class="tiny muted">${LEVELS[r.lv]} · ${r.x}+ yrs</div></div><span class="badge ${e.bucket === "fit" ? "ok" : e.bucket === "stretch" ? "warn" : "lv"}">${e.bucket === "fit" ? "Ready" : e.bucket === "stretch" ? "Next" : "Later"}</span></div>`; }).join("")}
      </div></div>`;
  const elig = R.govOk;
  if (!UI.roadGovt || !elig.some(r => r.g.id === UI.roadGovt)) UI.roadGovt = elig[0] ? elig[0].g.id : "";
  const gr = elig.find(r => r.g.id === UI.roadGovt);
  const govHtml = !gr ? `<div class="card empty"><div class="big">🏛️</div>No eligible government recruitments with your current profile.</div>` : (() => {
    const g = gr.g, miss = gr.sm.detail.filter(d => d.st !== "have");
    const ageLeft = gr.ageKnown ? gr.maxAge - p.age : null;
    return `<div class="card"><div class="row" style="justify-content:space-between"><div><h2 style="margin:0">${esc(g.name)}</h2><p class="muted small" style="margin:4px 0 0">${esc(g.org)} · ${esc(g.pay)} · Posts: ${g.posts.map(esc).join(", ")}</p></div>${ring(gr.score)}</div>
      ${ageLeft != null ? `<div class="notice" style="margin-top:12px">You have <b>${ageLeft + 1}</b> more attempt-year(s) within the age limit (${g.age[0]}–${gr.maxAge}${gr.relax ? `, incl. ${p.category}${p.pwd ? "+PwBD" : ""} relaxation` : ""}).</div>` : ""}
      <div class="timeline" style="margin-top:20px">
        ${phase("Month 1 — Understand the exam", "Weeks 1–4", `<ul class="small" style="margin:0"><li>Read the latest official notification: eligibility, syllabus, exam pattern, cut-offs</li><li>Solve one previous-year paper to find your baseline</li><li>Prepare documents: degree certificates${p.category !== "General" ? `, ${p.category} certificate (current financial year)` : ""}${p.pwd ? ", disability certificate" : ""}, ID proof, photos</li></ul>`)}
        ${phase("Months 2–3 — Build core subjects", "Weeks 5–12", miss.length ? skillBlock(miss) : `<p class="small">You already show the core skills — focus on speed and accuracy.</p>`)}
        ${phase("Month 4 — Mocks & revision", "Weeks 13–16", `<ul class="small" style="margin:0"><li>2–3 full-length mock tests per week, analyse every mistake</li><li>Daily current-affairs revision (last 12 months)</li><li>Practise descriptive / interview stage if applicable</li></ul>`)}
        ${phase("Apply & appear", "As per notification", `<ul class="small" style="margin:0"><li>Apply on the official portal before the last date</li><li>Track admit card, exam date and results in <a href="#/tracker">Applications</a></li></ul>`)}
      </div></div>`;
  })();
  return `<div class="container page">
    <div class="page-title"><div><h1>Career & skill roadmap</h1><p>A personalised plan generated from your skill gaps.</p></div>
      ${UI.roadTab === "private" ? `<div class="field" style="min-width:280px;margin:0"><label>Target role</label><select onchange="UI.roadRole=this.value;render()">${roleTitles.map(t => `<option ${t === UI.roadRole ? "selected" : ""}>${esc(t)}</option>`).join("")}</select></div>`
      : elig.length ? `<div class="field" style="min-width:280px;margin:0"><label>Target exam</label><select onchange="UI.roadGovt=this.value;render()">${elig.map(r => `<option value="${r.g.id}" ${r.g.id === UI.roadGovt ? "selected" : ""}>${esc(r.g.name)}</option>`).join("")}</select></div>` : ""}</div>
    <div class="tabs"><button class="${UI.roadTab === "private" ? "on" : ""}" onclick="UI.roadTab='private';render()">🏢 Private career path</button><button class="${UI.roadTab === "govt" ? "on" : ""}" onclick="UI.roadTab='govt';render()">🏛️ Government exam prep</button></div>
    ${UI.roadTab === "private" ? privHtml : govHtml}</div>`;
}

// ---- assistant
function botReply(q) {
  const p = S.profile, s = q.toLowerCase();
  if (!p) return "Please upload your resume first (Upload Resume tab) so I can give personalised advice.";
  const R = results();
  const top = R.fit.slice(0, 5);
  if (/^(hi|hello|hey|namaste)\b/.test(s)) return `Hi ${p.name.split(" ")[0]}! 👋 I've read your resume: ${p.skills.length} skills, ${p.years} yrs experience, ${p.degrees.map(d => (DEG[d] || { name: d }).name).join(", ") || "no degree detected"}.\nAsk me about suitable jobs, government exams, skills to learn, ATS tips, salary or interviews.`;
  if (/gov|sarkari|upsc|ssc|bank|railway|psu|exam|ias/.test(s)) {
    if (!R.govOk.length) return "With your current profile I couldn't find eligible government recruitments. Check that your age, category and degree are correct in the profile panel.";
    return `You're eligible for ${R.govOk.length} government recruitments. Top picks:\n` + R.govOk.slice(0, 5).map((r, i) => `${i + 1}. ${r.g.name} (${r.g.org}) — ${r.score}% match · age limit ${r.g.age[0]}–${r.maxAge}`).join("\n") + `\n\nTip: open Roadmap → Government exam prep for a month-by-month plan.`;
  }
  if (/skill|learn|gap|improve my profile|upskill|course/.test(s)) {
    const cnt = {};
    top.forEach(r => r.sm.detail.filter(d => d.st !== "have").forEach(d => cnt[d.s] = (cnt[d.s] || 0) + 1));
    R.stretch.slice(0, 5).forEach(r => r.sm.detail.filter(d => d.st !== "have").forEach(d => cnt[d.s] = (cnt[d.s] || 0) + 1));
    const list = Object.entries(cnt).sort((a, b) => b[1] - a[1]).slice(0, 6);
    if (!list.length) return "You already cover the core skills of your top matches. Focus on projects and quantified achievements.";
    return "Skills that would unlock the most jobs for you:\n" + list.map(([k, n], i) => `${i + 1}. ${k} — appears in ${n} of your top/next-level roles · start with: ${(RESOURCES[k] || RESOURCES.default)[0]}`).join("\n");
  }
  if (/ats|resume|cv|mistake|keyword/.test(s)) {
    const A = atsCheck(S.text, top[0] ? top[0].job.title : ROLES[0].t);
    const bad = A.checks.filter(c => c.ok !== true).slice(0, 4);
    return `Your ATS score is ${A.score}%.` + (bad.length ? "\nFix these first:\n" + bad.map(c => `• ${c.t}: ${c.d}`).join("\n") : " Looks great!") + "\nOpen the ATS Check tab to apply automatic corrections.";
  }
  if (/salary|pay|package|ctc|lpa/.test(s)) return top.length ? "Indicative salary ranges for your best matches:\n" + top.map(r => `• ${r.job.title} @ ${company(r.job).name}: ${lpa(r.job.salary)}`).join("\n") + "\n(Ranges are sample data for the demo.)" : "No matches yet to estimate salary.";
  if (/interview|prepare|hr round/.test(s)) {
    const d = top[0] ? top[0].job.dept : "your field";
    return `Interview prep for ${d} roles:\n• Revise every project on your resume — be ready to explain decisions and numbers\n• ${/Software|Data|Cloud|Security/.test(d) ? "Practise DSA / SQL problems and one system-design question per day" : "Prepare 5 STAR stories: leadership, conflict, failure, impact, teamwork"}\n• Research the company's products and recent news\n• Prepare 3 smart questions for the interviewer\n• Do at least 2 mock interviews before the real one`;
  }
  if (/ceo|md\b|managing director|manager|promotion|senior|grow|next level|career/.test(s)) {
    const next = R.stretch.slice(0, 4);
    return `Your current level is "${LEVELS[candLevel(p)]}" (${p.years} yrs). Typical thresholds: Manager ≈ 8+ yrs, Director/GM ≈ 12+ yrs, MD/CEO ≈ 18–20+ yrs with P&L and board experience.\n` + (next.length ? "Next-level roles within reach:\n" + next.map(r => `• ${r.job.title} @ ${company(r.job).name} — needs ${r.need} yrs, missing: ${r.sm.detail.filter(d => d.st === "miss").map(d => d.s).join(", ") || "none"}`).join("\n") : "You're already matched at the top seniority level.");
  }
  if (/degree|master|mba|m\.?tech|study|higher education|qualification/.test(s)) {
    const gains = DEGREES.filter(d => !p.degrees.includes(d.id) && d.level >= 3).map(d => ({ d, n: ROLES.filter(r => r.d.includes(d.id) && r.lv >= candLevel(p) - 1).length })).sort((a, b) => b.n - a.n).slice(0, 4);
    return "Degrees that would open the most additional roles at your level:\n" + gains.map(g => `• ${g.d.name} — ${g.n} more role types`).join("\n") + "\nSee Degrees → Jobs for the full map.";
  }
  if (/job|suit|recommend|match|apply|role|position|company/.test(s)) {
    return top.length ? `Your best private-sector matches:\n` + top.map((r, i) => `${i + 1}. ${r.job.title} @ ${company(r.job).name} — ${r.score}% (${LEVELS[r.job.level]})`).join("\n") + (R.govOk[0] ? `\n\nBest government option: ${R.govOk[0].g.name} — ${R.govOk[0].score}%` : "") : "I couldn't find strong private matches — try adding more skills to your profile.";
  }
  return "I can help with: \n• “Which jobs suit me?”\n• “Which government exams am I eligible for?”\n• “What skills should I learn?”\n• “How do I improve my ATS score?”\n• “How do I become a manager / CEO?”\n• “Should I do an MBA?”\n• “Salary for my profile?”";
}

async function ensureChatHistory() {
  if (!API_STATE.online || !getToken() || S.chat.length) return;
  if (API_STATE.loading.has("chat")) return;
  API_STATE.loading.add("chat");
  try {
    const res = await apiFetch("/api/assistant/history");
    if (res.messages && res.messages.length) {
      S.chat = res.messages;
      save(); render();
    }
  } catch {}
  finally { API_STATE.loading.delete("chat"); }
}

async function send(text) {
  const inp = $("#chatIn"); text = (text || (inp && inp.value) || "").trim(); if (!text) return;
  if (inp) inp.value = "";
  if (API_STATE.online && getToken()) {
    S.chat.push({ me: 1, t: text }); render();
    try {
      const res = await apiFetch("/api/assistant/chat", { method: "POST", json: { message: text } });
      S.chat = res.messages;
      save(); render();
      setTimeout(() => $("#chatIn") && $("#chatIn").focus(), 0);
      return;
    } catch {}
  }
  S.chat.push({ me: 1, t: text }); S.chat.push({ me: 0, t: botReply(text) }); save(); render();
  setTimeout(() => $("#chatIn") && $("#chatIn").focus(), 0);
}

async function clearChatHistory() {
  if (API_STATE.online && getToken()) {
    try { await apiFetch("/api/assistant/history", { method: "DELETE" }); } catch {}
  }
  S.chat = []; save(); render();
}

function pAssistant() {
  ensureChatHistory();
  if (!S.chat.length && !API_STATE.online) S.chat.push({ me: 0, t: botReply("hi") });
  const sugg = ["Which jobs suit me?", "Which government exams am I eligible for?", "What skills should I learn?", "How do I improve my ATS score?", "How do I become a CEO?", "Should I do an MBA?", "Salary for my profile?", "Interview tips"];
  return `<div class="container page">
    <div class="page-title"><div><h1>AI Career Assistant</h1><p>Personalised answers based on your parsed resume${API_STATE.online ? " (served via FastAPI)" : ""}.</p></div><button class="btn sm ghost" onclick="clearChatHistory()">Clear chat</button></div>
    <div class="grid" style="grid-template-columns:1fr 280px;gap:20px;align-items:start">
      <div class="card chat"><div class="msgs" id="msgs">${S.chat.map(m => `<div class="msg ${m.me ? "me" : "bot"}">${esc(m.t)}</div>`).join("")}</div>
        <div class="chat-in"><input id="chatIn" placeholder="Ask about jobs, skills, government exams…" onkeydown="if(event.key==='Enter')send()"><button class="btn" onclick="send()">Send</button></div></div>
      <div class="card"><h3>Try asking</h3><div class="grid" style="gap:8px">${sugg.map(s => `<button class="btn sm ghost" style="justify-content:flex-start" onclick="send('${s.replace(/'/g, "\\'")}')">${s}</button>`).join("")}</div></div>
    </div></div>`;
}

// ---- tracker
const STAGES = ["Applied", "Under Review", "Shortlisted", "Interview", "Offer"];
async function advance(id) {
  if (API_STATE.online && getToken()) {
    try {
      const res = await apiFetch(`/api/applications/${id}/advance`, { method: "PATCH" });
      const idx = S.apps.findIndex(x => x.id === id);
      if (idx >= 0) S.apps[idx] = res.application;
      save(); render(); toast(`Status: ${res.application.status}`);
      return;
    } catch (e) { return toast(e.message || "Update failed"); }
  }
  const a = S.apps.find(x => x.id === id); const i = STAGES.indexOf(a.status); if (i < STAGES.length - 1) a.status = STAGES[i + 1]; save(); render(); toast(`Status: ${a.status}`);
}
async function withdraw(id) {
  if (API_STATE.online && getToken()) {
    try { await apiFetch(`/api/applications/${id}`, { method: "DELETE" }); } catch (e) { return toast(e.message || "Withdraw failed"); }
  }
  S.apps = S.apps.filter(x => x.id !== id); save(); render();
}
function pTracker() {
  const rej = S.apps.filter(a => a.status === "Rejected");
  return `<div class="container page">
    <div class="page-title"><div><h1>Application tracker</h1><p>${S.apps.length} application(s). Recruiter decisions on the Recruiter Dashboard update these statuses.</p></div></div>
    ${!S.apps.length ? `<div class="card empty"><div class="big">🗂️</div><h3>No applications yet</h3><p>Apply from <a href="#/matches">My Matches</a> or <a href="#/jobs">Jobs</a>.</p></div>` : `
    <div class="kanban">${STAGES.map(st => `<div class="kcol"><h4>${st} (${S.apps.filter(a => a.status === st).length})</h4>
      ${S.apps.filter(a => a.status === st).map(a => `<div class="kcard"><b>${esc(a.title)}</b><div class="muted tiny">${esc(a.company)} · ${a.kind === "govt" ? "Govt" : "Private"} · ${a.score}% · ${a.date}</div>
        <div class="row" style="margin-top:8px;gap:6px">${st !== "Offer" ? `<button class="btn sm soft" onclick="advance('${a.id}')" title="Advance stage">Next ▸</button>` : "🎉"}<button class="btn sm ghost" onclick="withdraw('${a.id}')">Withdraw</button></div></div>`).join("")}</div>`).join("")}</div>
    ${rej.length ? `<div class="card" style="margin-top:16px"><h4>Not selected</h4>${rej.map(a => `<div class="kv"><span>${esc(a.title)} · ${esc(a.company)}</span><button class="btn sm ghost" onclick="withdraw('${a.id}')">Remove</button></div>`).join("")}</div>` : ""}`}
  </div>`;
}

// ---- recruiter
function recruiterJobs() {
  if (API_STATE.online && API_STATE.recJobs) return API_STATE.recJobs;
  return S.customJobs.concat(ROLES.map((r, i) => PRIVATE_JOBS.find(j => j.id === `p${i}_0`)).filter(Boolean));
}
function pool() {
  const c = CANDIDATE_POOL.map(t => parseResume(t));
  if (S.profile) c.unshift(Object.assign({}, S.profile, { name: S.profile.name + " (you)", isUser: true }));
  return c;
}
const RSTAT = ["New", "Shortlisted", "Interview", "Offer", "Rejected"];

async function ensureRecruiterData(jobId) {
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
      const res = await apiFetch(`/api/recruiter/jobs/${target}/candidates`);
      API_STATE.recData[target] = res;
      render();
    } catch {}
    finally { API_STATE.loading.delete("rec_" + target); }
  }
}

async function setR(jobId, nameOrId, st, isUser) {
  if (API_STATE.online && getToken()) {
    try {
      await apiFetch(`/api/recruiter/jobs/${jobId}/candidates/${nameOrId}/status`, { method: "PATCH", json: { status: st } });
      delete API_STATE.recData[jobId];
      await ensureRecruiterData(jobId);
      toast(`Status updated to ${st}`);
      return;
    } catch (e) { return toast(e.message || "Status update failed"); }
  }
  S.rstatus[jobId + "|" + nameOrId] = st;
  if (isUser) {
    let a = S.apps.find(x => x.jobId === jobId);
    if (!a && st !== "New") { const j = allPrivate().find(x => x.id === jobId); a = { id: uid(), kind: "private", jobId, title: j.title, company: company(j).name, score: evalPrivate(S.profile, j).score, date: new Date().toLocaleDateString("en-IN"), status: "Applied" }; S.apps.push(a); }
    if (a) a.status = st === "New" ? "Under Review" : st;
  }
  save(); render();
}

async function autoShortlist(jobId) {
  if (API_STATE.online && getToken()) {
    try {
      const res = await apiFetch(`/api/recruiter/jobs/${jobId}/auto-shortlist`, { method: "POST" });
      delete API_STATE.recData[jobId];
      await ensureRecruiterData(jobId);
      toast(res.shortlistedCount ? `Auto-shortlisted ${res.shortlistedCount} candidate(s) with ≥60% match` : "No new candidates ≥60% to shortlist");
      return;
    } catch (e) { return toast(e.message || "Auto-shortlist failed"); }
  }
  const j = allPrivate().find(x => x.id === jobId);
  const ranked = pool().map(p => ({ p, r: evalPrivate(p, j) })).sort((a, b) => b.r.score - a.r.score);
  let n = 0;
  ranked.forEach(({ p, r }) => { if (n < 3 && r.score >= 60 && (S.rstatus[jobId + "|" + p.name] || "New") === "New") { S.rstatus[jobId + "|" + p.name] = "Shortlisted"; n++; if (p.isUser) setR(jobId, p.name, "Shortlisted", true); } });
  save(); render(); toast(n ? `Auto-shortlisted ${n} candidate(s) with ≥60% match` : "No new candidates ≥60% to shortlist");
}

function pRecruiter() {
  ensureRecruiterData(UI.recJob);
  const jobs = recruiterJobs();
  if (!jobs.length) return `<div class="container page"><div class="card empty"><div class="spinner"></div>Loading recruiter jobs…</div></div>`;
  if (!UI.recJob || !jobs.some(j => j.id === UI.recJob)) UI.recJob = jobs[0].id;
  const j = jobs.find(x => x.id === UI.recJob), c = company(j);

  let ranked, short, avg;
  if (API_STATE.online && API_STATE.recData[j.id]) {
    const rd = API_STATE.recData[j.id];
    ranked = rd.candidates.map(item => ({ p: item.profile, r: item.evaluation, status: item.status }));
    short = rd.stats.shortlisted;
    avg = rd.stats.avgScore;
  } else {
    ranked = pool().map(p => ({ p, r: evalPrivate(p, j), status: S.rstatus[j.id + "|" + p.name] || "New" })).sort((a, b) => b.r.score - a.r.score);
    short = ranked.filter(x => x.status === "Shortlisted" || x.status === "Interview" || x.status === "Offer").length;
    avg = Math.round(ranked.reduce((a, x) => a + x.r.score, 0) / Math.max(1, ranked.length));
  }

  return `<div class="container page">
    <div class="page-title"><div><h1>Recruiter dashboard</h1><p>Candidates are automatically parsed, scored and ranked for each job.</p></div>
      <div class="row"><div class="field" style="min-width:320px;margin:0"><label>Job posting</label><select onchange="UI.recJob=this.value;render()">${jobs.map(x => `<option value="${x.id}" ${x.id === j.id ? "selected" : ""}>${esc(x.title)} — ${esc(company(x).name)}${x.custom ? " (your post)" : ""}</option>`).join("")}</select></div><button class="btn" onclick="go('post')">+ Post a job</button></div></div>
    <div class="grid g4" style="margin-bottom:18px">
      <div class="card stat"><b>${ranked.length}</b><span>Applicants</span></div>
      <div class="card stat"><b>${avg}%</b><span>Average match</span></div>
      <div class="card stat"><b>${short}</b><span>Shortlisted / in process</span></div>
      <div class="card stat"><b>~${Math.round(ranked.length * 6)} min</b><span>Manual screening time saved</span></div>
    </div>
    <div class="card" style="margin-bottom:14px"><div class="row" style="justify-content:space-between">
      <div class="row">${mono(c.name, c.color, 40)}<div><b>${esc(j.title)}</b><div class="small muted">${esc(c.name)} · ${LEVELS[j.level]} · ${j.minExp}+ yrs · ${lpa(j.salary)}</div></div></div>
      <button class="btn" onclick="autoShortlist('${j.id}')">⚡ Auto-shortlist top matches</button></div>
      <div class="chips" style="margin-top:10px">${j.skills.map(s => `<span class="chip brand">${esc(s)}</span>`).join("")}</div></div>
    <div class="card" style="padding:0;overflow:auto"><table>
      <tr><th>#</th><th>Candidate</th><th>Match</th><th>Experience</th><th>Education</th><th>Skill fit</th><th>Status</th></tr>
      ${ranked.map(({ p, r, status }, i) => {
        const isCurrentUser = !!(p.isUser || (S.user && p.userId && p.userId === S.user.id));
        const candKey = API_STATE.online && p.id ? p.id : `'${esc(p.name).replace(/'/g, "\\'")}'`;
        return `<tr style="${isCurrentUser ? "background:#faf8ff" : ""}"><td><b>${i + 1}</b></td>
        <td><b>${esc(p.name)}</b><div class="tiny muted">${esc(p.email)}</div></td>
        <td style="min-width:120px"><b style="color:${scoreCol(r.score)}">${r.score}%</b><div class="meter"><i style="width:${r.score}%;background:${scoreCol(r.score)}"></i></div></td>
        <td>${p.years} yrs${r.y < r.need ? ` <span class="badge warn">needs ${r.need}</span>` : ""}</td>
        <td class="small">${p.degrees.filter(d => DEG[d] && DEG[d].level >= 2.5).map(d => DEG[d].name).join(", ") || "—"}${r.degOk ? ' <span class="badge ok">✓</span>' : ""}</td>
        <td style="min-width:240px">${chipsFor(r.sm.detail)}</td>
        <td><select onchange="setR('${j.id}',${candKey},this.value,${isCurrentUser})" style="border:1px solid var(--line);border-radius:8px;padding:6px">${RSTAT.map(s => `<option ${s === status ? "selected" : ""}>${s}</option>`).join("")}</select></td></tr>`;
      }).join("")}
    </table></div>
    <p class="tiny muted">Includes seeded pool candidates plus registered candidates who uploaded resumes. Status updates sync directly with the candidate's Applications tracker.</p>
  </div>`;
}

function pPost() {
  return `<div class="container page" style="max-width:820px">
    <div class="page-title"><div><h1>Post a job</h1><p>Your job is immediately matched against candidates and appears in candidate searches.</p></div></div>
    <div class="card">
      <div class="row"><div class="field"><label>Job title</label><input id="pj_t" placeholder="e.g. Python Developer"></div><div class="field"><label>Company</label><input id="pj_c" placeholder="Your company name"></div></div>
      <div class="row"><div class="field"><label>Department</label><input id="pj_d" placeholder="e.g. Software" value="Software"></div><div class="field"><label>Location</label><input id="pj_l" value="Bengaluru"></div></div>
      <div class="row"><div class="field"><label>Seniority level</label><select id="pj_lv">${LEVELS.map((l, i) => `<option value="${i}" ${i === 1 ? "selected" : ""}>${l}</option>`).join("")}</select></div><div class="field"><label>Min. experience (yrs)</label><input id="pj_x" type="number" value="0" min="0"></div>
        <div class="field"><label>Salary min (LPA)</label><input id="pj_s1" type="number" value="5"></div><div class="field"><label>Salary max (LPA)</label><input id="pj_s2" type="number" value="10"></div></div>
      <div class="field"><label>Required skills (comma separated)</label><input id="pj_sk" placeholder="python, django, sql, docker, aws"></div>
      <div class="field"><label>Preferred degrees (Ctrl/Cmd-click for multiple)</label><select id="pj_deg" multiple size="7">${DEGREES.map(d => `<option value="${d.id}" ${DG.CS.includes(d.id) ? "selected" : ""}>${esc(d.name)}</option>`).join("")}</select></div>
      <div class="field"><label>Job description</label><textarea id="pj_desc" rows="4" placeholder="Responsibilities, team, benefits…"></textarea></div>
      <button class="btn" onclick="postJob()">Publish job & rank candidates</button>
    </div>
    ${S.customJobs.length ? `<div class="card" style="margin-top:16px"><h3>Your posted jobs</h3>${S.customJobs.map(j => `<div class="kv"><span><b style="color:var(--ink)">${esc(j.title)}</b> · ${esc(j.companyName)} · ${LEVELS[j.level]}</span><span class="row"><button class="btn sm soft" onclick="UI.recJob='${j.id}';go('recruiter')">Candidates</button><button class="btn sm ghost" onclick="deletePostedJob('${j.id}')">Delete</button></span></div>`).join("")}</div>` : ""}
  </div>`;
}

async function deletePostedJob(id) {
  if (API_STATE.online && getToken()) {
    try {
      await apiFetch(`/api/jobs/private/${id}`, { method: "DELETE" });
      API_STATE.recJobs = null;
      await refreshBackendData();
      render();
      toast("Job deleted");
      return;
    } catch (e) { return toast(e.message || "Delete failed"); }
  }
  S.customJobs = S.customJobs.filter(x => x.id !== id); save(); render();
}

async function postJob() {
  const v = id => document.getElementById(id).value.trim();
  if (!v("pj_t") || !v("pj_c") || !v("pj_sk")) return toast("Title, company and skills are required");
  const skills = v("pj_sk").split(",").map(s => s.trim().toLowerCase()).filter(Boolean).map(s => SKILLS[s] ? s : (SKILL_RE.find(([, re]) => re.test(" " + s + " ")) || [s])[0]);
  const degrees = [...document.getElementById("pj_deg").selectedOptions].map(o => o.value);
  const payload = {
    title: v("pj_t"), companyName: v("pj_c"), dept: v("pj_d") || "General", location: v("pj_l") || "India",
    level: +v("pj_lv"), minExp: +v("pj_x") || 0, salary: [+v("pj_s1") || 0, +v("pj_s2") || 0],
    skills: [...new Set(skills)], degrees, desc: v("pj_desc"),
  };
  if (API_STATE.online && getToken()) {
    try {
      const res = await apiFetch("/api/jobs/private", { method: "POST", json: payload });
      API_STATE.recJobs = null;
      invalidateUserCaches();
      await refreshBackendData();
      UI.recJob = res.job.id;
      toast("Job published!");
      go("recruiter");
      return;
    } catch (e) { return toast(e.message || "Publish failed"); }
  }
  const job = Object.assign({ id: "c" + uid(), custom: true, company: "custom_" + payload.companyName.toLowerCase().replace(/\W+/g, "_"), type: "Full-time", posted: 0, openings: 1 }, payload);
  S.customJobs.unshift(job); UI.recJob = job.id; save(); toast("Job published!"); go("recruiter");
}

// ---- admin
async function ensureAdminStats() {
  if (!API_STATE.online || !getToken() || API_STATE.adminStats || API_STATE.loading.has("adminStats")) return;
  API_STATE.loading.add("adminStats");
  try {
    API_STATE.adminStats = await apiFetch("/api/admin/stats");
    render();
  } catch {}
  finally { API_STATE.loading.delete("adminStats"); }
}

function pAdmin() {
  ensureAdminStats();
  const st = API_STATE.adminStats;
  return `<div class="container page">
    <div class="page-title"><div><h1>Admin · Government job notifications</h1><p>Add, update or remove government recruitments and their eligibility criteria. Candidates are matched against these rules.</p></div>
      <button class="btn ghost" onclick="resetGovDefaults()">Reset defaults</button></div>
    <div class="grid g4" style="margin-bottom:18px">
      <div class="card stat"><b>${st ? st.govtJobs : S.govt.length}</b><span>Govt notifications</span></div>
      <div class="card stat"><b>${st ? st.privateJobs : allPrivate().length}</b><span>Private jobs</span></div>
      <div class="card stat"><b>${st ? st.candidates : CANDIDATE_POOL.length + (S.profile ? 1 : 0)}</b><span>Candidates</span></div>
      <div class="card stat"><b>${st ? st.customJobs : S.customJobs.length}</b><span>Recruiter-posted jobs</span></div>
    </div>
    <details class="card" style="margin-bottom:18px" ${UI.adminOpen ? "open" : ""}><summary onclick="UI.adminOpen=!UI.adminOpen">➕ Add government notification</summary>
      <div class="row"><div class="field"><label>Recruitment name</label><input id="ga_n" placeholder="e.g. SSC Stenographer Grade C"></div><div class="field"><label>Organisation</label><input id="ga_o" placeholder="SSC"></div><div class="field"><label>Sector</label><input id="ga_sec" value="Central Govt"></div></div>
      <div class="field"><label>Posts (comma separated)</label><input id="ga_p" placeholder="Stenographer Grade C, Stenographer Grade D"></div>
      <div class="row"><div class="field"><label>Minimum qualification</label><select id="ga_q"><option value="1">10th pass</option><option value="2">12th pass</option><option value="2.5">Diploma</option><option value="3" selected>Graduate</option><option value="4">Postgraduate</option></select></div>
        <div class="field"><label>Age min</label><input id="ga_a1" type="number" value="18"></div><div class="field"><label>Age max</label><input id="ga_a2" type="number" value="30"></div>
        <div class="field"><label>Category relaxation</label><select id="ga_r"><option value="1">Yes (OBC+3, SC/ST+5, PwBD+10)</option><option value="0">No</option></select></div></div>
      <div class="field"><label>Specific degrees required (optional — leave empty for any)</label><select id="ga_d" multiple size="6">${DEGREES.map(d => `<option value="${d.id}">${esc(d.name)}</option>`).join("")}</select></div>
      <div class="row"><div class="field"><label>Relevant skills / syllabus (comma separated)</label><input id="ga_s" value="quantitative aptitude, reasoning, english, general awareness"></div><div class="field"><label>Pay</label><input id="ga_pay" value="Level 4"></div><div class="field"><label>Vacancies</label><input id="ga_v" type="number" value="100"></div></div>
      <button class="btn gov" onclick="addGov()">Save notification</button>
    </details>
    <div class="card" style="padding:0;overflow:auto"><table><tr><th>Recruitment</th><th>Qualification</th><th>Age</th><th>Relaxation</th><th>Vacancies</th><th></th></tr>
      ${S.govt.map(g => `<tr><td><b>${esc(g.name)}</b><div class="tiny muted">${esc(g.org)} · ${g.posts.map(esc).join(", ")}</div></td><td class="small">${esc(g.qual.text)}</td>
        <td><input type="number" value="${g.age[0]}" style="width:52px;border:1px solid var(--line);border-radius:6px;padding:3px" onchange="updGov('${g.id}',0,this.value)"> – <input type="number" value="${g.age[1]}" style="width:52px;border:1px solid var(--line);border-radius:6px;padding:3px" onchange="updGov('${g.id}',1,this.value)"></td>
        <td>${g.noRelax ? "No" : "Yes"}</td><td>${(+g.vac).toLocaleString("en-IN")}</td><td><button class="btn sm ghost" onclick="removeGov('${g.id}')">Remove</button></td></tr>`).join("")}
    </table></div></div>`;
}

async function resetGovDefaults() {
  if (!confirm("Reset government jobs to defaults?")) return;
  if (API_STATE.online && getToken()) {
    try {
      const res = await apiFetch("/api/admin/govt/reset", { method: "POST" });
      S.govt = res.jobs;
      API_STATE.adminStats = null;
      invalidateUserCaches();
      save(); render(); toast("Reset to defaults");
      return;
    } catch (e) { return toast(e.message || "Reset failed"); }
  }
  S.govt = JSON.parse(JSON.stringify(GOVT_JOBS)); save(); render(); toast("Reset to defaults");
}

async function updGov(id, i, v) {
  const g = S.govt.find(x => x.id === id);
  g.age[i] = +v;
  if (API_STATE.online && getToken()) {
    try {
      await apiFetch(`/api/admin/govt/${id}`, { method: "PUT", json: { age: g.age } });
      invalidateUserCaches();
    } catch (e) { return toast(e.message || "Update failed"); }
  }
  save(); toast("Age limit updated");
}

async function removeGov(id) {
  if (API_STATE.online && getToken()) {
    try {
      await apiFetch(`/api/admin/govt/${id}`, { method: "DELETE" });
      API_STATE.adminStats = null;
      invalidateUserCaches();
    } catch (e) { return toast(e.message || "Delete failed"); }
  }
  S.govt = S.govt.filter(x => x.id !== id); save(); render(); toast("Removed");
}

async function addGov() {
  const v = id => document.getElementById(id).value.trim();
  if (!v("ga_n") || !v("ga_o")) return toast("Name and organisation are required");
  const any = [...document.getElementById("ga_d").selectedOptions].map(o => o.value);
  const min = +v("ga_q"), labels = { 1: "10th pass", 2: "12th pass", 2.5: "Diploma", 3: "Any graduate", 4: "Postgraduate" };
  const payload = {
    name: v("ga_n"), org: v("ga_o"), posts: v("ga_p").split(",").map(s => s.trim()).filter(Boolean),
    sector: v("ga_sec") || "Govt",
    qual: Object.assign({ min, text: any.length ? any.map(d => DEG[d].name).join(" / ") : labels[min] }, any.length ? { any } : {}),
    age: [+v("ga_a1"), +v("ga_a2")], noRelax: v("ga_r") === "0",
    skills: v("ga_s").split(",").map(s => s.trim().toLowerCase()).filter(Boolean),
    pay: v("ga_pay"), vac: +v("ga_v") || 0,
  };
  if (API_STATE.online && getToken()) {
    try {
      const res = await apiFetch("/api/admin/govt", { method: "POST", json: payload });
      S.govt.unshift(res.govtJob);
      API_STATE.adminStats = null;
      invalidateUserCaches();
      UI.adminOpen = false; save(); render();
      toast("Government notification added — candidates re-matched");
      return;
    } catch (e) { return toast(e.message || "Could not add notification"); }
  }
  S.govt.unshift(Object.assign({ id: "g" + uid() }, payload));
  UI.adminOpen = false; save(); render(); toast("Government notification added — candidates re-matched");
}

render();
initBackend();
