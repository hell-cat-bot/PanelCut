/* PanelCut: Streamlit Custom Component v2 frontend (vanilla ES module, no dependencies). */

const CONTACT_EMAIL = 'ayandeep76@gmail.com';
const MAILTO_BULK = `mailto:${CONTACT_EMAIL}?subject=${encodeURIComponent('PanelCut bulk processing')}&body=${encodeURIComponent("Hi,\n\nI'd like to talk about processing more than one chapter with PanelCut.\n\nHow many chapters:\nWhat I'm making:\n\nThanks!")}`;
const FEEDBACK_CATS = [
  { key: 'feature', label: 'Feature idea' },
  { key: 'improve', label: 'Improve workflow' },
  { key: 'bug', label: 'Something broke' },
  { key: 'other', label: 'Other' },
];
const FEEDBACK_MAX = 1200;

const ICONS = {
  home: '<path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V20a1 1 0 0 0 1 1h4v-6h4v6h4a1 1 0 0 0 1-1V9.5"/>',
  mail: '<rect x="2" y="4" width="20" height="16" rx="2.5"/><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"/>',
  copy: '<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
  message: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
  send: '<path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/>',
  upload: '<path d="M12 16V4"/><path d="m7 9 5-5 5 5"/><path d="M4 16v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"/>',
  fileText: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><path d="M8 13h8"/><path d="M8 17h5"/>',
  image: '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-4.5-4.5L5 21"/>',
  x: '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
  arrowUp: '<path d="m5 12 7-7 7 7"/><path d="M12 19V5"/>',
  arrowDown: '<path d="M12 5v14"/><path d="m19 12-7 7-7-7"/>',
  arrowRight: '<path d="M5 12h14"/><path d="m13 6 6 6-6 6"/>',
  grip: '<circle cx="9" cy="6" r="1.2"/><circle cx="9" cy="12" r="1.2"/><circle cx="9" cy="18" r="1.2"/><circle cx="15" cy="6" r="1.2"/><circle cx="15" cy="12" r="1.2"/><circle cx="15" cy="18" r="1.2"/>',
  crop: '<path d="M6 2v14a2 2 0 0 0 2 2h14"/><path d="M18 22V8a2 2 0 0 0-2-2H2"/>',
  trash: '<path d="M3 6h18"/><path d="M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2"/><path d="m19 6-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/>',
  rotateCcw: '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/>',
  rotateCw: '<path d="M21 12a9 9 0 1 1-9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/>',
  download: '<path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 21h14"/>',
  check: '<path d="M20 6 9 17l-5-5"/>',
  alert: '<path d="m21.73 18-8-14a2 2 0 0 0-3.46 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5"/><path d="M12 8h.01"/>',
  layers: '<path d="m12 2 9 5-9 5-9-5 9-5Z"/><path d="m3 12 9 5 9-5"/><path d="m3 17 9 5 9-5"/>',
  chevronDown: '<path d="m6 9 6 6 6-6"/>',
  refresh: '<path d="M3 12a9 9 0 0 1 15-6.7L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-15 6.7L3 16"/><path d="M3 21v-5h5"/>',
  undo: '<path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/>',
  plus: '<path d="M12 5v14"/><path d="M5 12h14"/>',
  sliders: '<path d="M4 21v-7"/><path d="M4 10V3"/><path d="M12 21v-9"/><path d="M12 8V3"/><path d="M20 21v-5"/><path d="M20 12V3"/><path d="M1 14h6"/><path d="M9 8h6"/><path d="M17 16h6"/>',
  scissors: '<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M20 4 8.12 15.88"/><path d="M14.47 14.48 20 20"/><path d="M8.12 8.12 12 12"/>',
  rotate: '<path d="M21 12a9 9 0 1 1-2.64-6.36"/><path d="M21 3v6h-6"/>',
};

const state = {
  view: 'landing',
  cfg: {},
  files: [],
  fileSeq: 1,
  options: { merge_pages: true, rtl: false, keep_text: false },
  advancedOpen: false,
  fileError: '',
  fileNotice: '',
  notice: '',
  landingError: '',
  dragFileId: null,
  uploadXhr: null,
  uploadRun: null,
  job: null,             // { id, token }
  snapshot: null,        // latest server snapshot
  panels: [],
  stats: {},
  jobRev: 0,
  filter: 'kept',
  pollTimer: null,
  tickTimer: null,
  display: { progress: 0, eta: 0, wait: 0, tProgress: 0, tEta: 0, tWait: 0, snapAt: 0, announced: -1 },
  proc: { mode: 'upload', snap: null, uploadPct: 0, uploadLoaded: 0, uploadTotal: 0, errors: 0, cancelling: false },
  crop: null,
  feedback: null,
  feedbackTimer: null,
  downloadBusy: false,
  toast: null,
  pending: new Set(),
  busy: null,
  terminal: null,
  clientId: null,
};

let root = null;
let parentEl = null;
let compData = null;
let viewEl = null;
let overlayEl = null;
let toastEl = null;
let liveEl = null;
let fileInput = null;
let cleanupFns = [];
let clientIdMem = null;

/* ------------------------------------------------------------------ */
/* pure helpers                                                        */
/* ------------------------------------------------------------------ */
function icon(name, size = 18, extraClass = '') {
  return `<svg class="cl-icon ${extraClass}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${ICONS[name] || ''}</svg>`;
}

function brandMark(size = 34) {
  return `<svg class="cl-mark" width="${size}" height="${size}" viewBox="0 0 40 40" aria-hidden="true" focusable="false">
    <rect x="1" y="1" width="38" height="38" rx="10" fill="#12110F"/>
    <path d="M9.5 15.5V9.5h6M24.5 9.5h6v6M30.5 24.5v6h-6M15.5 30.5h-6v-6" stroke="#F3EDE1" stroke-width="2.4" fill="none" stroke-linecap="square"/>
    <path d="M13.5 26.5 26.5 13.5" stroke="#FF4D1A" stroke-width="3.4" stroke-linecap="round"/>
  </svg>`;
}

function esc(value) {
  return String(value ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

function pad2(n) { return String(n).padStart(2, '0'); }
function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
function round4(v) { return Math.round(v * 10000) / 10000; }

const NUM = new Intl.NumberFormat(undefined);
const COLLATOR = new Intl.Collator(undefined, { numeric: true, sensitivity: 'base' });

function fmtBytes(bytes) {
  const n = Number(bytes) || 0;
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(n < 10240 ? 1 : 0)} KB`;
  return `${(n / (1024 * 1024)).toFixed(n < 10 * 1024 * 1024 ? 1 : 2).replace(/\.0+$/, '')} MB`;
}

function fmtDuration(sec) {
  if (!Number.isFinite(sec) || sec < 0) return '0s';
  const s = Math.ceil(sec);
  if (s < 1) return 'under 1s';
  if (s < 60) return `${s}s`;
  const m = Math.floor(s / 60);
  const r = s % 60;
  if (m < 60) return r ? `${m}m ${r}s` : `${m}m`;
  const h = Math.floor(m / 60);
  const rm = m % 60;
  return rm ? `${h}h ${rm}m` : `${h}h`;
}

function fmtClock(ms) {
  try {
    return new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit' }).format(new Date(ms));
  } catch (_e) { return ''; }
}

function fmtDims(w, h) { return `${NUM.format(Math.round(w))} × ${NUM.format(Math.round(h))}`; }

function extOf(name) {
  const i = String(name).lastIndexOf('.');
  return i >= 0 ? String(name).slice(i).toLowerCase() : '';
}

function isPdf(file) { return extOf(file.name) === '.pdf'; }
function isImageExt(name) { return ['.jpg', '.jpeg', '.png', '.webp'].includes(extOf(name)); }

function transformCrop(crop, delta) {
  const d = ((delta % 360) + 360) % 360;
  const x = crop.x, y = crop.y, w = crop.w, h = crop.h;
  if (d === 0) return { x, y, w, h };
  if (d === 90) return { x: round4(1 - (y + h)), y: round4(x), w: round4(h), h: round4(w) };
  if (d === 180) return { x: round4(1 - (x + w)), y: round4(1 - (y + h)), w: round4(w), h: round4(h) };
  return { x: round4(y), y: round4(1 - (x + w)), w: round4(h), h: round4(w) };
}

function rotatedDims(panel, rotation) {
  return rotation % 180 === 90 ? [panel.orig_height, panel.orig_width] : [panel.orig_width, panel.orig_height];
}

/* ------------------------------------------------------------------ */
/* demo artwork (abstract, brand-owned)                                */
/* ------------------------------------------------------------------ */
const DEMO_PANELS = [
  `<svg viewBox="0 0 320 200" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
    <defs>
      <linearGradient id="clg1" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FF7A3D"/><stop offset=".55" stop-color="#D8481A"/><stop offset="1" stop-color="#3A1C5C"/></linearGradient>
      <pattern id="clh1" width="8" height="8" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.4" fill="#12110F" opacity=".55"/></pattern>
    </defs>
    <rect width="320" height="200" fill="url(#clg1)"/>
    <circle cx="232" cy="66" r="42" fill="#F7E9C8"/>
    <rect x="20" y="112" width="88" height="70" fill="url(#clh1)"/>
    <path d="M0 150 L60 112 L112 142 L170 104 L230 146 L286 118 L320 140 L320 200 L0 200Z" fill="#17141F"/>
    <path d="M0 172 L78 140 L140 170 L208 138 L272 166 L320 150 L320 200 L0 200Z" fill="#0D0B12"/>
    <g stroke="#F7E9C8" stroke-width="2" stroke-linecap="round" opacity=".85"><path d="M18 90h58"/><path d="M18 100h36"/><path d="M18 110h48"/></g>
    <g fill="#12110F"><circle cx="204" cy="146" r="12"/><path d="M192 200c0-24 6-38 12-38s12 14 12 38z"/></g>
  </svg>`,
  `<svg viewBox="0 0 320 150" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
    <defs>
      <linearGradient id="clg2" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0E2A33"/><stop offset="1" stop-color="#1D4C4B"/></linearGradient>
      <pattern id="clh2" width="7" height="7" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.2" fill="#F3EDE1" opacity=".32"/></pattern>
    </defs>
    <rect width="320" height="150" fill="url(#clg2)"/>
    <circle cx="82" cy="46" r="28" fill="#F7E9C8"/>
    <rect x="180" y="16" width="120" height="58" fill="url(#clh2)"/>
    <g fill="#0A161B"><rect x="0" y="88" width="44" height="62"/><rect x="52" y="70" width="36" height="80"/><rect x="96" y="96" width="48" height="54"/><rect x="152" y="62" width="40" height="88"/><rect x="200" y="84" width="54" height="66"/><rect x="262" y="56" width="42" height="94"/></g>
    <g fill="#FFB23E"><rect x="60" y="82" width="7" height="9"/><rect x="72" y="98" width="7" height="9"/><rect x="162" y="76" width="7" height="9"/><rect x="176" y="94" width="7" height="9"/><rect x="212" y="98" width="7" height="9"/><rect x="272" y="70" width="7" height="9"/><rect x="284" y="104" width="7" height="9"/></g>
  </svg>`,
  `<svg viewBox="0 0 320 210" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
    <defs><linearGradient id="clg3" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFD35C"/><stop offset="1" stop-color="#FF8A3D"/></linearGradient></defs>
    <rect width="320" height="210" fill="url(#clg3)"/>
    <g stroke="#12110F" stroke-width="2.5" stroke-linecap="round"><path d="M0 30L150 105"/><path d="M0 62L136 112"/><path d="M320 18L168 104"/><path d="M320 52L182 112"/><path d="M0 186L142 122"/><path d="M320 190L180 124"/><path d="M154 46L166 80"/><path d="M186 128L174 168"/></g>
    <circle cx="160" cy="112" r="46" fill="#FF4D1A" stroke="#12110F" stroke-width="3"/>
    <path d="M132 170c10-30 18-44 28-44s18 14 28 44z" fill="#12110F"/>
    <circle cx="160" cy="102" r="20" fill="#12110F"/>
    <path d="M146 102l14 14 18-26" stroke="#F3EDE1" stroke-width="5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
    <rect x="3" y="3" width="314" height="204" fill="none" stroke="#12110F" stroke-width="6"/>
  </svg>`,
];

function heroArtHTML() {
  return `<div class="cl-art" aria-hidden="true">
    <span class="cl-regmark cl-regmark-tl"></span>
    <span class="cl-regmark cl-regmark-tr"></span>
    <span class="cl-regmark cl-regmark-bl"></span>
    <span class="cl-regmark cl-regmark-br"></span>
    <div class="cl-art-sheet">
      <div class="cl-art-bar">
        <span class="cl-mono">chapter_07.pdf</span>
        <span class="cl-art-bar-chip">Webtoon</span>
      </div>
      <div class="cl-art-strip">
        <div class="cl-art-panel cl-art-panel-1">
          ${DEMO_PANELS[0]}
          <span class="cl-art-bubble"><i></i><i></i><i></i><b>${icon('x', 11)} TEXT CUT</b></span>
        </div>
        <div class="cl-art-cut"><span></span><em>CUT 01</em></div>
        <div class="cl-art-panel cl-art-panel-2">${DEMO_PANELS[1]}</div>
        <div class="cl-art-cut"><span></span><em>STITCHED</em></div>
        <div class="cl-art-panel cl-art-panel-3">${DEMO_PANELS[2]}</div>
      </div>
      <div class="cl-art-scan"></div>
    </div>
    <div class="cl-art-badge cl-art-badge-a">
      <span class="cl-art-badge-num">12</span>
      <span class="cl-art-badge-label">panels<br>kept</span>
    </div>
    <div class="cl-art-badge cl-art-badge-b">${icon('check', 14)} 19 bubbles removed</div>
    <div class="cl-art-note cl-mono">800 × 14,400 px native · q95 export</div>
  </div>`;
}

/* ------------------------------------------------------------------ */
/* small DOM helpers                                                   */
/* ------------------------------------------------------------------ */
function setText(id, text) {
  const el = root && root.querySelector(`#${id}`);
  if (el && el.textContent !== text) el.textContent = text;
}
function setHTML(id, html) {
  const el = root && root.querySelector(`#${id}`);
  if (el) el.innerHTML = html;
}
function setClass(el, name, on) { if (el) el.classList.toggle(name, !!on); }
function activeEl() {
  try {
    if (parentEl && parentEl.activeElement) return parentEl.activeElement;
    const node = root && root.getRootNode ? root.getRootNode() : null;
    if (node && node.activeElement) return node.activeElement;
    return document.activeElement;
  } catch (_e) { return null; }
}
function reducedMotion() {
  try { return window.matchMedia('(prefers-reduced-motion: reduce)').matches; } catch (_e) { return false; }
}
function isDevMode() {
  if (state.cfg && state.cfg.devMode) return true;
  const h = String(window.location.hostname || '').toLowerCase();
  return h === 'localhost' || h === '127.0.0.1' || h === '::1' || h === '[::1]' || h === '0.0.0.0' || h.endsWith('.local');
}
function announce(msg) {
  if (!liveEl) return;
  liveEl.textContent = '';
  window.setTimeout(() => { if (liveEl) liveEl.textContent = msg; }, 30);
}

/* ------------------------------------------------------------------ */
/* API + URL helpers                                                   */
/* ------------------------------------------------------------------ */
function apiBase() {
  // Community Cloud mounts the app under a base path (e.g. /~/+/), so resolve
  // API calls against the page's own directory instead of the domain root.
  const path = String(window.location.pathname || '/');
  const dir = path.endsWith('/') ? path : path.replace(/[^/]*$/, '');
  return new URL('api/', `${window.location.origin}${dir}`).href;
}
function apiUrl(path) { return new URL(path, apiBase()).href; }
function jobUrl(suffix = '') {
  return apiUrl(`jobs/${encodeURIComponent(state.job.id)}${suffix}`);
}
function withToken(url) {
  const u = new URL(url);
  u.searchParams.set('token', state.job.token);
  return u.toString();
}
function previewUrl(panel) {
  return withToken(`${jobUrl(`/panels/${encodeURIComponent(panel.id)}/preview`)}?r=${encodeURIComponent(panel.rev)}`);
}
function fullPreviewUrl(panelId, rotation) {
  return withToken(`${jobUrl(`/panels/${encodeURIComponent(panelId)}/preview`)}?variant=full&rotation=${encodeURIComponent(rotation)}`);
}

function getClientId() {
  if (clientIdMem) return clientIdMem;
  try {
    const key = 'panelcut.client_id';
    let val = window.localStorage.getItem(key) || window.localStorage.getItem('cutline.client_id');
    if (!val) {
      val = (window.crypto && crypto.randomUUID) ? crypto.randomUUID() : `c-${Date.now()}-${Math.random().toString(36).slice(2)}`;
      window.localStorage.setItem(key, val);
    }
    clientIdMem = val;
    return val;
  } catch (_e) {
    clientIdMem = clientIdMem || `c-${Date.now()}-${Math.random().toString(36).slice(2)}`;
    return clientIdMem;
  }
}

function setUrlJob(jobId, token) {
  try {
    const url = new URL(window.location.href);
    url.searchParams.set('job', jobId);
    url.searchParams.set('token', token);
    window.history.replaceState(null, '', url.toString());
  } catch (_e) { /* no-op */ }
}
function clearUrlJob() {
  try {
    const url = new URL(window.location.href);
    url.searchParams.delete('job');
    url.searchParams.delete('token');
    window.history.replaceState(null, '', url.toString());
  } catch (_e) { /* no-op */ }
}
function readUrlJob() {
  try {
    const params = new URLSearchParams(window.location.search);
    const job = params.get('job');
    const token = params.get('token');
    return job && token ? { job, token } : null;
  } catch (_e) { return null; }
}

/* ------------------------------------------------------------------ */
/* anonymous product analytics (PostHog, optional)                     */
/* ------------------------------------------------------------------ */
/* Browser events are sent by posthog-js directly to PostHog (client-side,  */
/* so Streamlit compute is untouched). Session recording is explicitly off. */
/* This module only queues events until the async script is ready and       */
/* sanitizes/redacts anything URL-like before it leaves the page.           */
const ANALYTICS_INTERNAL_KEY = 'panelcut.internal';
const ANALYTICS_MAX_QUEUE = 80;
const ANALYTICS_PRIVATE_PARAMS = ['token', 'job', 'internal'];
let analyticsRuntime = null;

function readInternalFlag() {
  try { return window.localStorage.getItem(ANALYTICS_INTERNAL_KEY) === '1'; } catch (_e) { return false; }
}

function applyInternalParam() {
  try {
    const url = new URL(window.location.href);
    if (!url.searchParams.has('internal')) return;
    const raw = String(url.searchParams.get('internal') || '').trim().toLowerCase();
    if (['0', 'false', 'off', 'no'].includes(raw)) {
      window.localStorage.removeItem(ANALYTICS_INTERNAL_KEY);
    } else {
      window.localStorage.setItem(ANALYTICS_INTERNAL_KEY, '1');
    }
    url.searchParams.delete('internal');
    window.history.replaceState(null, '', url.toString());
  } catch (_e) { /* ignore */ }
}

function isInternalSession() {
  // Local development is always excluded; use ?internal=1 once on a deployed
  // browser to opt that browser out permanently (persisted in localStorage).
  // Do Not Track / Global Privacy Control opt the browser out as well.
  if (state.cfg && state.cfg.devMode) return true;
  try {
    const dnt = navigator.doNotTrack || window.doNotTrack || navigator.msDoNotTrack;
    if (dnt === '1' || dnt === 'yes') return true;
    if (navigator.globalPrivacyControl === true) return true;
  } catch (_e) { /* ignore */ }
  return readInternalFlag();
}

function sanitizeAnalyticsUrl(value) {
  if (typeof value !== 'string' || !value) return value;
  try {
    const u = new URL(value, window.location.origin);
    let touched = false;
    for (const key of ANALYTICS_PRIVATE_PARAMS) {
      if (u.searchParams.has(key)) {
        u.searchParams.set(key, 'redacted');
        touched = true;
      }
    }
    return touched ? u.toString() : value;
  } catch (_e) { return value; }
}

function sanitizeAnalyticsEvent(cr) {
  if (!cr) return cr;
  if (!cr.properties || typeof cr.properties !== 'object') cr.properties = {};
  const props = cr.properties;
  // Skip GeoIP enrichment for this event (also set "Discard client IP data"
  // in the PostHog project settings so the IP is never stored at all).
  props.$geoip_disable = true;
  for (const key of Object.keys(props)) {
    // PostHog requires the public project key in `token` for ingestion; always
    // write the configured key here so a job token can never slip through.
    if (key === 'token') {
      if (analyticsRuntime && analyticsRuntime.key) props.token = analyticsRuntime.key;
      else delete props.token;
      continue;
    }
    if (['job', 'job_token', 'internal'].includes(key)) {
      delete props[key];
      continue;
    }
    const value = props[key];
    if (typeof value === 'string' && (key.indexOf('url') !== -1 || key.indexOf('referrer') !== -1)) {
      props[key] = sanitizeAnalyticsUrl(value);
    }
  }
  return cr;
}

function analyticsEntryProps() {
  const props = {};
  try {
    const params = new URLSearchParams(window.location.search);
    for (const key of ['utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term']) {
      const value = params.get(key);
      if (value) props[key] = String(value).slice(0, 120);
    }
    const ref = document.referrer || '';
    if (ref) {
      const u = new URL(ref);
      if (u.hostname && u.hostname !== window.location.hostname) props.referrer_host = u.hostname.slice(0, 120);
    }
  } catch (_e) { /* ignore */ }
  if (!props.referrer_host) props.referrer_host = 'direct';
  return props;
}

function startAnalytics() {
  const cfg = (state.cfg && state.cfg.analytics) || {};
  const internal = isInternalSession();
  const enabled = !!(cfg.enabled && cfg.key) && !internal;
  analyticsRuntime = {
    enabled,
    internal,
    key: enabled ? String(cfg.key) : '',
    host: enabled ? String(cfg.host || 'https://us.i.posthog.com') : '',
    queue: [],
    ready: false,
    failed: false,
    exports: 0,
    uploadStartedAt: 0,
    uploadBytes: 0,
    uploadFiles: 0,
    reviewOpenedAt: 0,
  };
  if (!enabled) {
    if (internal && isDevMode()) console.info('[PanelCut] analytics disabled for internal/development session');
    return;
  }
  const registerSuperProps = (ph) => {
    try { ph.register({ app: 'panelcut', app_version: (state.cfg && state.cfg.version) || '1.1.0' }); } catch (_e) { /* ignore */ }
  };
  const existing = window.posthog;
  if (existing && existing.__loaded) {
    analyticsRuntime.ready = true;
    registerSuperProps(existing);
    flushAnalytics();
    return;
  }
  const posthogConfig = {
    api_host: analyticsRuntime.host,
    persistence: 'localStorage',
    person_profiles: 'never',
    respect_dnt: true,
    autocapture: false,
    rageclick: false,
    capture_dead_clicks: false,
    capture_heatmaps: false,
    capture_pageview: false,
    capture_pageleave: false,
    capture_exceptions: false,
    capture_performance: false,
    disable_surveys: true,
    disable_product_tours: true,
    disable_conversations: true,
    // Session recording/replay is never used. Also skip feature flags and
    // remote config entirely so posthog-js never fetches recorder settings.
    disable_session_recording: true,
    advanced_disable_flags: true,
    advanced_disable_feature_flags: true,
    advanced_disable_feature_flags_on_first_load: true,
    advanced_disable_toolbar_metrics: true,
    bootstrap: { distinctID: getClientId(), isIdentifiedID: false },
    custom_personal_data_properties: ANALYTICS_PRIVATE_PARAMS,
    mask_personal_data_properties: true,
    before_send: sanitizeAnalyticsEvent,
    loaded: (ph) => {
      if (!analyticsRuntime) return;
      analyticsRuntime.ready = true;
      registerSuperProps(ph);
      flushAnalytics();
    },
  };
  // Minimal posthog-js stub: array.js consumes _i = [[token, config]] and then
  // replaces window.posthog with the real instance (see posthog-js loader).
  const stub = [];
  stub._i = [[analyticsRuntime.key, posthogConfig]];
  stub.people = [];
  window.posthog = stub;
  const script = document.createElement('script');
  script.async = true;
  script.crossOrigin = 'anonymous';
  const assetsHost = analyticsRuntime.host
    .replace('.i.posthog.com', '-assets.i.posthog.com')
    .replace(/\/+$/, '');
  script.src = `${assetsHost}/static/array.js`;
  script.onerror = () => { if (analyticsRuntime) analyticsRuntime.failed = true; };
  script.onload = () => {
    const waitLoaded = (attempts) => {
      const rt = analyticsRuntime;
      if (!rt || rt.failed) return;
      const ph = window.posthog;
      if (ph && ph.__loaded) { rt.ready = true; flushAnalytics(); return; }
      if (attempts > 0) window.setTimeout(() => waitLoaded(attempts - 1), 100);
    };
    waitLoaded(100);
  };
  (document.head || document.documentElement).appendChild(script);
}

function flushAnalytics() {
  const rt = analyticsRuntime;
  if (!rt || !rt.enabled) return;
  const ph = window.posthog;
  if (!ph || !ph.__loaded || typeof ph.capture !== 'function') return;
  rt.ready = true;
  const pending = rt.queue.splice(0, rt.queue.length);
  for (const [event, props] of pending) {
    try { ph.capture(event, props || {}); } catch (_e) { /* ignore */ }
  }
}

function analyticsTrack(event, props) {
  const rt = analyticsRuntime;
  if (!rt || !rt.enabled) return;
  const payload = props || {};
  const ph = window.posthog;
  if (ph && ph.__loaded && typeof ph.capture === 'function') {
    rt.ready = true;
    try { ph.capture(event, payload); } catch (_e) { /* ignore */ }
    return;
  }
  if (rt.queue.length >= ANALYTICS_MAX_QUEUE) return;
  rt.queue.push([event, payload]);
}

function analyticsSessionId() {
  try {
    const ph = window.posthog;
    if (ph && ph.__loaded && typeof ph.get_session_id === 'function') {
      const sid = ph.get_session_id();
      if (typeof sid === 'string' && sid) return sid.slice(0, 128);
    }
  } catch (_e) { /* ignore */ }
  return null;
}

function analyticsElapsed(from) {
  return from && from > 0 ? Math.max(0, Math.round(Date.now() - from)) : 0;
}

function fileBytesBucket(bytes) {
  const mb = Number(bytes || 0) / (1024 * 1024);
  if (mb < 1) return 'under_1mb';
  if (mb < 3) return '1_3mb';
  if (mb < 6) return '3_6mb';
  if (mb < 10) return '6_10mb';
  return '10_15mb';
}

async function readError(res, fallback) {
  let data = null;
  try { data = await res.json(); } catch (_e) { /* ignore */ }
  const err = data && data.error ? data.error : null;
  return {
    message: (err && err.message) || data && data.message || fallback,
    code: err && err.code || data && data.code || 'error',
    data,
  };
}

/* ------------------------------------------------------------------ */
/* toast                                                               */
/* ------------------------------------------------------------------ */
function clearToast() {
  if (state.toast && state.toast.timer) window.clearTimeout(state.toast.timer);
  state.toast = null;
  if (toastEl) toastEl.innerHTML = '';
}

function showToast(message, opts = {}) {
  const type = opts.type || 'info';
  const duration = opts.duration || (opts.action ? 7000 : (type === 'error' ? 5600 : 4200));
  clearToast();
  const id = ++showToast._seq || (showToast._seq = 1);
  const t = { id, message, type, action: opts.action || null, timer: null };
  state.toast = t;
  if (!toastEl) return;
  const ic = type === 'error' ? 'alert' : type === 'success' ? 'check' : 'info';
  toastEl.innerHTML = `<div class="cl-toast cl-toast-${type}" role="${type === 'error' ? 'alert' : 'status'}">
    <span class="cl-toast-icon">${icon(ic, 18)}</span>
    <span class="cl-toast-msg">${esc(message)}</span>
    ${opts.action ? `<button type="button" class="cl-toast-action" data-action="toast-action">${esc(opts.actionLabel || 'Undo')}</button>` : ''}
    <button type="button" class="cl-icon-btn cl-toast-close" data-action="toast-close" aria-label="Dismiss notification">${icon('x', 15)}</button>
  </div>`;
  t.timer = window.setTimeout(() => { if (state.toast && state.toast.id === id) clearToast(); }, duration);
}

/* ------------------------------------------------------------------ */
/* file queue                                                          */
/* ------------------------------------------------------------------ */
function maxImages() { return state.cfg.maxImages || 10; }
function maxBytes() { return state.cfg.maxUploadBytes || 15 * 1024 * 1024; }
function maxImagePixels() { return state.cfg.maxImagePixels || 36_000_000; }

function revokeFileUrls() {
  for (const f of state.files) {
    if (f.url) { try { URL.revokeObjectURL(f.url); } catch (_e) { /* ignore */ } }
  }
}

function totalQueueBytes() { return state.files.reduce((sum, f) => sum + f.file.size, 0); }

function loadImageDims(entry) {
  const img = new Image();
  img.onload = () => {
    entry.width = img.naturalWidth;
    entry.height = img.naturalHeight;
    if (entry.width * entry.height > maxImagePixels()) {
      analyticsTrack('file_rejected', {
        reason: 'image_too_many_pixels',
        megapixels: Math.round((entry.width * entry.height / 1e6) * 10) / 10,
        limit_mp: Math.round(maxImagePixels() / 1e6),
      });
      removeFile(entry.id);
      setFileError(`“${entry.file.name}” is ${(entry.width * entry.height / 1e6).toFixed(1)} megapixels. The limit is ${(maxImagePixels() / 1e6).toFixed(0)} MP per image.`);
      return;
    }
    const row = root.querySelector(`.cl-file-row[data-file-id="${entry.id}"] .cl-file-meta`);
    if (row) row.textContent = `${fmtBytes(entry.file.size)} · ${fmtDims(entry.width, entry.height)}`;
  };
  img.onerror = () => {};
  img.src = entry.url;
}

function addFiles(fileList) {
  const incoming = Array.from(fileList || []);
  if (!incoming.length) return;
  state.landingError = '';
  let error = '';
  let notice = '';
  const valid = [];
  const badNames = [];
  for (const file of incoming) {
    if (isPdf(file) || isImageExt(file.name)) valid.push(file);
    else badNames.push(file.name);
  }
  if (badNames.length) {
    error = `Skipped ${badNames.length === 1 ? `“${badNames[0]}”` : `${badNames.length} unsupported files`}. Upload one PDF or JPG, PNG, or WebP images.`;
    analyticsTrack('file_rejected', { reason: 'unsupported_type', count: badNames.length });
  }
  const pdfs = valid.filter(isPdf);
  const images = valid.filter((f) => isImageExt(f.name));
  if (pdfs.length && images.length) {
    analyticsTrack('file_rejected', { reason: 'mixed_pdf_images', count: pdfs.length + images.length });
    setFileError('One PDF or up to 10 images, not both. Nothing was added.');
    return;
  }
  if (pdfs.length > 1) {
    analyticsTrack('file_rejected', { reason: 'multiple_pdfs', count: pdfs.length });
    setFileError('One PDF per job. Add a single PDF and try again.');
    return;
  }
  if (pdfs.length === 1) {
    if (state.files.length) {
      analyticsTrack('file_rejected', { reason: 'pdf_with_queue', queued_files: state.files.length });
      setFileError(`Clear the queue first, then add your PDF. PanelCut takes one PDF or up to ${maxImages()} images per job.`);
      return;
    }
    const file = pdfs[0];
    if (file.size > maxBytes()) {
      analyticsTrack('file_rejected', { reason: 'pdf_too_large', bytes: file.size, limit_bytes: maxBytes() });
      setFileError(`“${file.name}” is ${fmtBytes(file.size)}. The limit is ${state.cfg.maxUploadMb || 15} MB per job.`);
      return;
    }
    if (file.size === 0) {
      analyticsTrack('file_rejected', { reason: 'empty_file', file_kind: 'pdf' });
      setFileError(`“${file.name}” is empty.`);
      return;
    }
    state.files = [{ id: state.fileSeq++, file, kind: 'pdf', url: null, width: 0, height: 0 }];
    state.fileError = '';
    state.fileNotice = '';
    analyticsTrack('file_added', { file_kind: 'pdf', added_count: 1, added_bytes: file.size, total_files: 1, total_bytes: file.size });
    renderLandingStudio();
    return;
  }
  // images
  if (!images.length) {
    if (error) setFileError(error);
    return;
  }
  if (state.files.some((f) => f.kind === 'pdf')) {
    analyticsTrack('file_rejected', { reason: 'images_with_pdf', count: images.length });
    setFileError('Remove the queued PDF first to add images.');
    return;
  }
  images.sort((a, b) => COLLATOR.compare(a.name, b.name));
  let count = state.files.length;
  let bytes = totalQueueBytes();
  const added = [];
  let skippedCount = 0;
  let skippedSize = 0;
  for (const file of images) {
    if (count >= maxImages()) { skippedCount++; continue; }
    if (file.size === 0) { skippedCount++; continue; }
    if (bytes + file.size > maxBytes()) { skippedSize++; continue; }
    const entry = { id: state.fileSeq++, file, kind: 'image', url: URL.createObjectURL(file), width: 0, height: 0 };
    state.files.push(entry);
    added.push(entry);
    count++; bytes += file.size;
  }
  if (skippedCount) notice = `Only ${maxImages()} images fit in one job. ${skippedCount} extra ${skippedCount === 1 ? 'file was' : 'files were'} skipped.`;
  if (skippedSize) {
    const b = `The ${state.cfg.maxUploadMb || 15} MB limit was reached. ${skippedSize} ${skippedSize === 1 ? 'file was' : 'files were'} skipped.`;
    error = error ? `${error} ${b}` : b;
  }
  if (added.length) {
    const addedBytes = added.reduce((sum, entry) => sum + entry.file.size, 0);
    analyticsTrack('file_added', {
      file_kind: 'images',
      added_count: added.length,
      added_bytes: addedBytes,
      total_files: state.files.length,
      total_bytes: totalQueueBytes(),
    });
  }
  if (skippedCount) analyticsTrack('file_rejected', { reason: 'image_count_limit', count: skippedCount });
  if (skippedSize) analyticsTrack('file_rejected', { reason: 'size_limit', count: skippedSize, file_kind: 'images' });
  state.fileError = error;
  state.fileNotice = notice;
  state.notice = '';
  renderLandingStudio();
  for (const entry of added) loadImageDims(entry);
}

function removeFile(id) {
  const idx = state.files.findIndex((f) => f.id === id);
  if (idx < 0) return;
  const [removed] = state.files.splice(idx, 1);
  if (removed.url) { try { URL.revokeObjectURL(removed.url); } catch (_e) { /* ignore */ } }
  state.fileError = '';
  state.fileNotice = '';
  analyticsTrack('file_removed', { file_kind: removed.kind, remaining: state.files.length });
  renderLandingStudio({ focusAction: 'browse' });
}

function moveFile(id, dir) {
  const idx = state.files.findIndex((f) => f.id === id);
  const to = idx + dir;
  if (idx < 0 || to < 0 || to >= state.files.length) return;
  [state.files[idx], state.files[to]] = [state.files[to], state.files[idx]];
  renderLandingStudio({ focusAction: 'move-file', focusFileId: id, focusDir: dir });
}

function reorderByDrag(dragId, targetId) {
  const from = state.files.findIndex((f) => f.id === dragId);
  const to = state.files.findIndex((f) => f.id === targetId);
  if (from < 0 || to < 0 || from === to) return;
  const [moved] = state.files.splice(from, 1);
  state.files.splice(to, 0, moved);
  renderLandingStudio({ focusAction: 'move-file', focusFileId: dragId, focusDir: 0 });
}

function clearFiles() {
  const cleared = state.files.length;
  revokeFileUrls();
  state.files = [];
  state.fileError = '';
  state.fileNotice = '';
  if (cleared) analyticsTrack('files_cleared', { count: cleared });
  renderLandingStudio();
}

function setFileError(message) {
  state.fileError = message || '';
  state.fileNotice = '';
  renderLandingStudio();
}

function validateQueue() {
  if (!state.files.length) return 'Choose a PDF or at least one image first.';
  const bytes = totalQueueBytes();
  if (bytes > maxBytes()) return `That upload is ${fmtBytes(bytes)}. The limit is ${state.cfg.maxUploadMb || 15} MB per job.`;
  if (state.files.some((f) => f.kind === 'pdf')) {
    if (state.files.length !== 1) return 'Upload one PDF per job.';
  } else {
    if (state.files.length > maxImages()) return `Up to ${maxImages()} images per job.`;
  }
  return '';
}

/* ------------------------------------------------------------------ */
/* landing templates                                                   */
/* ------------------------------------------------------------------ */
function dropzoneHTML() {
  const has = state.files.length > 0;
  const pdf = state.files.some((f) => f.kind === 'pdf');
  const max = state.cfg.maxUploadMb || 15;
  if (!has) {
    return `<button type="button" class="cl-dropzone cl-dropzone-big" id="cl-dropzone" data-action="browse" data-testid="dropzone">
      <span class="cl-corner cl-corner-tl" aria-hidden="true"></span><span class="cl-corner cl-corner-tr" aria-hidden="true"></span><span class="cl-corner cl-corner-bl" aria-hidden="true"></span><span class="cl-corner cl-corner-br" aria-hidden="true"></span>
      <span class="cl-dropzone-icon">${icon('upload', 26)}</span>
      <span class="cl-dropzone-title">Drag &amp; drop your chapter</span>
      <span class="cl-dropzone-sub">or <span class="cl-link-like">browse files</span> from your device</span>
      <span class="cl-dropzone-chips">
        <span class="cl-chip">${icon('fileText', 13)} 1 PDF · ≤ ${max} MB · ≤ ${state.cfg.maxPdfPages || 40} pages</span>
        <span class="cl-chip">${icon('image', 13)} 1–${maxImages()} images · ≤ ${max} MB total</span>
      </span>
    </button>`;
  }
  if (pdf) {
    return `<div class="cl-dropzone cl-dropzone-compact cl-dropzone-locked">
      <span class="cl-dropzone-icon cl-dropzone-icon-sm">${icon('fileText', 20)}</span>
      <span class="cl-dropzone-copy"><strong>One PDF queued</strong><span>Remove it from the queue to switch to images.</span></span>
    </div>`;
  }
  const full = state.files.length >= maxImages();
  if (full) {
    return `<div class="cl-dropzone cl-dropzone-compact cl-dropzone-locked">
      <span class="cl-dropzone-icon cl-dropzone-icon-sm">${icon('check', 20)}</span>
      <span class="cl-dropzone-copy"><strong>${maxImages()} of ${maxImages()} images queued</strong><span>Remove one to add another, or reorder them in the list.</span></span>
    </div>`;
  }
  return `<button type="button" class="cl-dropzone cl-dropzone-compact" id="cl-dropzone" data-action="browse">
    <span class="cl-dropzone-icon cl-dropzone-icon-sm">${icon('plus', 20)}</span>
    <span class="cl-dropzone-copy"><strong>Add more images</strong><span>${state.files.length} of ${maxImages()} queued · new images are sorted by name and added in order.</span></span>
  </button>`;
}

function readingNotesHTML() {
  const pages = state.cfg.maxPdfPages || 40;
  const imgs = state.cfg.maxImages || 10;
  return `<div class="cl-notes" aria-label="What happens next">
    <p class="cl-kicker cl-notes-kicker">What happens next</p>
    <div class="cl-note"><span class="cl-note-num">01</span><div><strong>Upload your chapter</strong><p>One PDF up to ${pages} pages, or up to ${imgs} images in reading order.</p></div></div>
    <div class="cl-note"><span class="cl-note-num">02</span><div><strong>PanelCut does the cutting</strong><p>Every panel is trimmed, bubbles and gutters are dropped, and split scenes are joined.</p></div></div>
    <div class="cl-note"><span class="cl-note-num">03</span><div><strong>Review and download</strong><p>Crop or bin anything you don’t need, then grab the full-quality JPGs + manifest.json in one ZIP.</p></div></div>
  </div>`;
}

function queueCardHTML() {
  const pdf = state.files.find((f) => f.kind === 'pdf');
  const imgs = state.files.filter((f) => f.kind === 'image');
  const countLabel = !state.files.length ? 'Nothing queued yet' : pdf ? '1 PDF ready' : `${imgs.length} image${imgs.length === 1 ? '' : 's'} ready`;
  let body = '';
  if (!state.files.length) {
    body = `<div class="cl-queue-empty">
      <span class="cl-queue-empty-icon">${icon('layers', 24)}</span>
      <p><strong>No files yet.</strong></p>
      <p>Add a chapter PDF or up to ${maxImages()} images. Images appear here in reading order. Drag rows or use the arrows to reorder.</p>
    </div>`;
  } else if (pdf) {
    body = `<div class="cl-file-row cl-file-row-pdf" data-file-id="${pdf.id}">
      <span class="cl-pdf-badge">PDF</span>
      <div class="cl-file-info"><span class="cl-file-name" title="${esc(pdf.file.name)}">${esc(pdf.file.name)}</span><span class="cl-file-meta">${fmtBytes(pdf.file.size)} · pages checked when you start</span></div>
      <button type="button" class="cl-icon-btn cl-icon-btn-sm" data-action="remove-file" data-file-id="${pdf.id}" aria-label="Remove ${esc(pdf.file.name)}">${icon('x', 16)}</button>
    </div>`;
  } else {
    body = `<ol class="cl-file-list" aria-label="Images in reading order">
      ${imgs.map((f, i) => {
        const upDisabled = i === 0 ? 'disabled' : '';
        const downDisabled = i === imgs.length - 1 ? 'disabled' : '';
        return `<li class="cl-file-row" draggable="true" data-file-id="${f.id}">
          <span class="cl-drag-handle" aria-hidden="true">${icon('grip', 16)}</span>
          <span class="cl-file-seq">${pad2(i + 1)}</span>
          <span class="cl-file-thumb"><img src="${f.url}" alt="" width="40" height="40" loading="lazy"></span>
          <div class="cl-file-info">
            <span class="cl-file-name" title="${esc(f.file.name)}">${esc(f.file.name)}</span>
            <span class="cl-file-meta">${fmtBytes(f.file.size)}${f.width ? ` · ${fmtDims(f.width, f.height)}` : ''}</span>
          </div>
          <div class="cl-file-tools">
            <button type="button" class="cl-icon-btn cl-icon-btn-sm" data-action="move-file" data-dir="-1" data-file-id="${f.id}" aria-label="Move ${esc(f.file.name)} up" ${upDisabled}>${icon('arrowUp', 15)}</button>
            <button type="button" class="cl-icon-btn cl-icon-btn-sm" data-action="move-file" data-dir="1" data-file-id="${f.id}" aria-label="Move ${esc(f.file.name)} down" ${downDisabled}>${icon('arrowDown', 15)}</button>
            <button type="button" class="cl-icon-btn cl-icon-btn-sm cl-danger-hover" data-action="remove-file" data-file-id="${f.id}" aria-label="Remove ${esc(f.file.name)}">${icon('x', 15)}</button>
          </div>
        </li>`;
      }).join('')}
    </ol>`;
  }

  const o = state.options;
  const summary = [
    `Merge ${o.merge_pages ? 'on' : 'off'}`,
    o.rtl ? 'RTL pages' : 'LTR pages',
    o.keep_text ? 'Text kept' : 'Text dropped',
  ].join(' · ');

  return `<div class="cl-queue-head">
      <div><p class="cl-kicker">Your files</p><h3 class="cl-queue-title">${countLabel}</h3></div>
      ${state.files.length ? `<button type="button" class="cl-text-btn" data-action="clear-files">Clear all</button>` : ''}
    </div>
    <div class="cl-queue-body">${body}</div>
    <div class="cl-settings">
      <button type="button" class="cl-settings-toggle" data-action="toggle-advanced" aria-expanded="${state.advancedOpen}" aria-controls="cl-advanced">
        <span class="cl-settings-label">${icon('sliders', 16)} Cutting options</span>
        <span class="cl-settings-summary">${summary} ${icon('chevronDown', 15, 'cl-chev')}</span>
      </button>
      <div class="cl-advanced" id="cl-advanced" ${state.advancedOpen ? '' : 'hidden'}>
        <label class="cl-toggle-row">
          <span class="cl-toggle-copy"><span class="cl-toggle-title">Merge split scenes</span><span class="cl-toggle-desc">Rejoin a panel cut across a page or image break.</span></span>
          <input type="checkbox" data-option="merge_pages" ${o.merge_pages ? 'checked' : ''}>
          <span class="cl-switch" aria-hidden="true"></span>
        </label>
        <label class="cl-toggle-row">
          <span class="cl-toggle-copy"><span class="cl-toggle-title">Keep text &amp; speech bubbles</span><span class="cl-toggle-desc">Leave speech bubbles and text-only crops in the output.</span></span>
          <input type="checkbox" data-option="keep_text" ${o.keep_text ? 'checked' : ''}>
          <span class="cl-switch" aria-hidden="true"></span>
        </label>
        <label class="cl-toggle-row">
          <span class="cl-toggle-copy"><span class="cl-toggle-title">Right-to-left page order</span><span class="cl-toggle-desc">For classic manga pages. Webtoon strips always read top to bottom.</span></span>
          <input type="checkbox" data-option="rtl" ${o.rtl ? 'checked' : ''}>
          <span class="cl-switch" aria-hidden="true"></span>
        </label>
      </div>
    </div>
    <div class="cl-queue-cta">
      <button type="button" class="cl-btn cl-btn-primary cl-btn-xl cl-start" id="cl-start-btn" data-action="start" data-testid="start-btn" ${state.files.length ? '' : 'disabled'}>
        <span>Extract panels</span>${icon('arrowRight', 20)}
      </button>
      <p class="cl-privacy">${icon('shield', 14)} <span>Private to your session. Files auto-delete after ${state.cfg.ttlMinutes || 45} min idle.</span></p>
    </div>`;
}

function studioBodyHTML() {
  const fileAlert = state.fileError
    ? `<div class="cl-inline-alert cl-inline-alert-error" role="alert" tabindex="-1" data-testid="file-error"><span class="cl-inline-alert-icon">${icon('alert', 18)}</span><p>${esc(state.fileError)}</p><button type="button" class="cl-icon-btn cl-icon-btn-sm" data-action="dismiss-file-error" aria-label="Dismiss file error">${icon('x', 15)}</button></div>`
    : state.fileNotice
      ? `<div class="cl-inline-alert cl-inline-alert-info" role="status" tabindex="-1"><span class="cl-inline-alert-icon">${icon('info', 18)}</span><p>${esc(state.fileNotice)}</p><button type="button" class="cl-icon-btn cl-icon-btn-sm" data-action="dismiss-file-error" aria-label="Dismiss notice">${icon('x', 15)}</button></div>`
      : '';
  const banner = state.landingError
    ? `<div class="cl-inline-alert cl-inline-alert-error cl-studio-banner" role="alert" tabindex="-1" data-testid="landing-error"><span class="cl-inline-alert-icon">${icon('alert', 18)}</span><p>${esc(state.landingError)}</p><button type="button" class="cl-icon-btn cl-icon-btn-sm" data-action="dismiss-landing-error" aria-label="Dismiss error">${icon('x', 15)}</button></div>`
    : state.notice
      ? `<div class="cl-inline-alert cl-inline-alert-info cl-studio-banner" role="status" tabindex="-1" data-testid="landing-notice"><span class="cl-inline-alert-icon">${icon('info', 18)}</span><p>${esc(state.notice)}</p><button type="button" class="cl-icon-btn cl-icon-btn-sm" data-action="dismiss-landing-notice" aria-label="Dismiss notice">${icon('x', 15)}</button></div>`
      : '';
  return `${banner}
    <div class="cl-studio-grid">
      <div class="cl-studio-left">
        ${dropzoneHTML()}
        ${fileAlert}
        ${readingNotesHTML()}
      </div>
      <aside class="cl-queue-card" aria-label="Upload queue and extraction settings">${queueCardHTML()}</aside>
    </div>`;
}

function landingNavHTML() {
  return `<header class="cl-nav">
    <div class="cl-nav-in">
      <a class="cl-brand" href="#top" data-action="scroll-top" aria-label="PanelCut home">
        ${brandMark(34)}
        <span class="cl-brand-text"><span class="cl-brand-name">PANELCUT</span><span class="cl-brand-sub">STUDIO</span></span>
      </a>
      <nav class="cl-nav-links" aria-label="On this page">
        <a href="#cl-how" data-action="scroll-how">Why PanelCut</a>
        <a href="#cl-what" data-action="scroll-what">What you get</a>
        <a href="#cl-bulk" data-action="scroll-bulk">Bulk &amp; custom</a>
      </nav>
      <button type="button" class="cl-btn cl-btn-small cl-btn-ink" data-action="focus-upload">${icon('upload', 15)} Upload files</button>
    </div>
  </header>`;
}

function bulkHTML() {
  return `<section class="cl-bulk" id="cl-bulk">
    <div class="cl-wrap">
      <div class="cl-bulk-card">
        <div class="cl-bulk-copy">
          <p class="cl-kicker"><span class="cl-kicker-bar"></span> Bulk &amp; custom workflows</p>
          <h2 class="cl-bulk-title">Got a whole series to cut?</h2>
          <p class="cl-bulk-lead">The free studio handles one chapter at a time. If you need to process a whole series, batch a folder of PDFs, or fit PanelCut into your own recap workflow, get in touch and we’ll work out a setup that suits you.</p>
          <ul class="cl-bulk-list">
            <li>${icon('check', 15)} <span>Multiple chapters in one go</span></li>
            <li>${icon('check', 15)} <span>Bigger batches &amp; custom limits</span></li>
            <li>${icon('check', 15)} <span>Options shaped around your workflow</span></li>
          </ul>
        </div>
        <div class="cl-bulk-contact">
          <p class="cl-mono cl-bulk-label">Email me directly</p>
          <a class="cl-bulk-email" href="${MAILTO_BULK}">${CONTACT_EMAIL}</a>
          <div class="cl-bulk-actions">
            <a class="cl-btn cl-btn-primary" href="${MAILTO_BULK}">${icon('mail', 17)} <span>Send an email</span></a>
            <button type="button" class="cl-btn cl-btn-outline-light" data-action="copy-email" data-testid="copy-email">${icon('copy', 16)} <span>Copy address</span></button>
          </div>
          <p class="cl-bulk-note">Tell me roughly how many chapters you’re working with and what you’re making. I’ll get back to you.</p>
        </div>
      </div>
    </div>
  </section>`;
}

function landingHTML() {
  const max = state.cfg.maxUploadMb || 15;
  const pages = state.cfg.maxPdfPages || 40;
  const imgs = state.cfg.maxImages || 10;
  const ttl = state.cfg.ttlMinutes || 45;
  const year = new Date().getFullYear();
  return `<div class="cl-page cl-page-landing" id="cl-main">
    ${landingNavHTML()}
    <section class="cl-hero" id="top">
      <div class="cl-wrap cl-hero-grid">
        <div class="cl-hero-copy">
          <p class="cl-kicker cl-reveal"><span class="cl-kicker-bar"></span> Manhwa · Manga · Webtoon panel extractor</p>
          <h1 class="cl-hero-title cl-reveal">One chapter in.<br><span class="cl-hero-em">Every <em>panel out.</em></span></h1>
          <p class="cl-hero-sub cl-reveal">PanelCut turns a manga, manhwa, or webtoon PDF into clean, individual panels and scenes, ready for recaps, videos, threads, or whatever you’re making. What used to take an hour of screenshots and manual cropping now takes seconds.</p>
          <ul class="cl-points cl-reveal">
            <li>${icon('check', 16)} <span>Every panel trimmed and cleaned up</span></li>
            <li>${icon('check', 16)} <span>Bubbles, filler and blank gutters removed</span></li>
            <li>${icon('check', 16)} <span>Scenes split across pages stitched back together</span></li>
          </ul>
          <div class="cl-hero-cta cl-reveal">
            <button type="button" class="cl-btn cl-btn-primary cl-btn-xl" data-action="focus-upload">${icon('upload', 19)} <span>Upload your chapter</span></button>
            <a class="cl-hero-link" href="#cl-how" data-action="scroll-how">See how it works ${icon('arrowDown', 15)}</a>
          </div>
          <p class="cl-hero-note cl-reveal">Free to use · no account · files auto-delete</p>
        </div>
        <div class="cl-hero-visual cl-reveal">${heroArtHTML()}</div>
      </div>
    </section>

    <section class="cl-studio cl-wrap" id="cl-upload">
      <div class="cl-studio-card">
        <div class="cl-sec-head">
          <div>
            <p class="cl-kicker"><span class="cl-kicker-bar"></span> Start a cut</p>
            <h2 class="cl-sec-title">Drop in your chapter.</h2>
          </div>
          <p class="cl-sec-note">One PDF or up to ${imgs} ordered images. You’ll review every panel before you download.</p>
        </div>
        <div id="cl-studio-body">${studioBodyHTML()}</div>
      </div>
    </section>

    <section class="cl-steps cl-wrap" id="cl-how">
      <div class="cl-sec-head">
        <div>
          <p class="cl-kicker"><span class="cl-kicker-bar"></span> Why PanelCut</p>
          <h2 class="cl-sec-title">Less time cropping.<br><em>More time creating.</em></h2>
        </div>
        <p class="cl-sec-note">Built for recaps, Shorts, threads, carousels and reviews. For anyone who needs the panels without the busywork.</p>
      </div>
      <ol class="cl-step-grid">
        <li class="cl-step-card">
          <div class="cl-step-card-top"><span class="cl-step-index">01</span><span class="cl-step-card-icon">${icon('clock', 22)}</span></div>
          <h3>Skip the screenshot grind</h3>
          <p>No more scrolling, snipping and straightening panels by hand. Drop in a chapter and get every panel back in reading order, already trimmed.</p>
          <p class="cl-step-tag cl-mono">Seconds, not hours</p>
        </li>
        <li class="cl-step-card">
          <div class="cl-step-card-top"><span class="cl-step-index">02</span><span class="cl-step-card-icon">${icon('scissors', 22)}</span></div>
          <h3>Clean cuts, whole scenes</h3>
          <p>Speech bubbles, filler strips and blank gutters are removed, while scenes split across a page or image break are stitched back together at native resolution.</p>
          <p class="cl-step-tag cl-mono">Artwork left intact</p>
        </li>
        <li class="cl-step-card">
          <div class="cl-step-card-top"><span class="cl-step-index">03</span><span class="cl-step-card-icon">${icon('layers', 22)}</span></div>
          <h3>Ready for your editor</h3>
          <p>Scroll the results, crop or rotate anything that needs a second look, and bin the rest. Download full-quality JPGs plus a manifest.json in one ZIP.</p>
          <p class="cl-step-tag cl-mono">Drop into any editor</p>
        </li>
      </ol>
    </section>

    <section class="cl-limits" id="cl-what">
      <div class="cl-wrap">
        <div class="cl-limits-head">
          <div>
            <p class="cl-kicker cl-kicker-light"><span class="cl-kicker-bar"></span> Free to use</p>
            <h2 class="cl-sec-title cl-sec-title-light">Simple limits.<br><em>Serious quality.</em></h2>
          </div>
          <p class="cl-limits-intro">No account, no watermark, no resize. Every export is a ZIP of full-quality JPGs at native resolution, plus a manifest.json listing each panel’s order, source page and size.</p>
        </div>
        <div class="cl-limits-grid">
          <div class="cl-limit"><span class="cl-limit-num">${max}<small>MB</small></span><span class="cl-limit-label">max upload per cut</span></div>
          <div class="cl-limit"><span class="cl-limit-num">${pages}<small>pages</small></span><span class="cl-limit-label">max per PDF chapter</span></div>
          <div class="cl-limit"><span class="cl-limit-num">${imgs}<small>images</small></span><span class="cl-limit-label">or ordered slices per cut</span></div>
          <div class="cl-limit"><span class="cl-limit-num">${ttl}<small>min</small></span><span class="cl-limit-label">idle before files auto-delete</span></div>
        </div>
        <div class="cl-limits-foot">
          <p>${icon('shield', 18)} <span>Your files stay private to your session, live only in temporary storage, and are deleted automatically. Anonymous usage analytics help improve PanelCut. Files and filenames are never sent.</span></p>
          <p class="cl-mono">One chapter per cut · q95 JPG + manifest.json</p>
        </div>
      </div>
    </section>

    ${bulkHTML()}

    <footer class="cl-footer">
      <div class="cl-wrap cl-footer-in">
        <div class="cl-footer-brand">
          <a class="cl-brand" href="#top" data-action="scroll-top" aria-label="PanelCut home">${brandMark(26)}<span class="cl-brand-name">PANELCUT</span></a>
          <p>Turn chapter PDFs into editor-ready panels.</p>
        </div>
        <nav class="cl-footer-links" aria-label="Footer">
          <a href="#cl-how" data-action="scroll-how">Why PanelCut</a>
          <a href="#cl-what" data-action="scroll-what">What you get</a>
          <a href="#cl-bulk" data-action="scroll-bulk">Bulk &amp; custom</a>
          <a href="${MAILTO_BULK}">${CONTACT_EMAIL}</a>
        </nav>
        <p class="cl-mono cl-footer-meta">© ${year} PanelCut · v${esc(state.cfg.version || '1.1.0')}</p>
      </div>
    </footer>
  </div>`;
}

function renderLandingStudio(opts = {}) {
  const body = root.querySelector('#cl-studio-body');
  if (!body) return;
  const active = activeEl();
  const activeId = active && active.id;
  const activeAction = active && active.dataset ? active.dataset.action : '';
  const activeFileId = active && active.dataset ? active.dataset.fileId : '';
  const advancedWasOpen = state.advancedOpen;
  body.innerHTML = studioBodyHTML();
  if (advancedWasOpen) {
    const chev = body.querySelector('.cl-chev');
    if (chev) chev.style.transform = 'rotate(180deg)';
  }
  // keep keyboard focus stable across queue re-renders
  let target = null;
  if (opts.focusAction === 'browse') target = body.querySelector('#cl-dropzone');
  else if (opts.focusAction === 'move-file') {
    const rows = Array.from(body.querySelectorAll(`.cl-file-row[data-file-id="${opts.focusFileId}"]`));
    const row = rows[0];
    if (row) {
      const dir = opts.focusDir;
      const btns = row.querySelectorAll('[data-action="move-file"]');
      if (dir > 0) target = !btns[1].disabled ? btns[1] : (row.querySelector('[data-action="remove-file"]') || body.querySelector('#cl-dropzone'));
      else if (dir < 0) target = !btns[0].disabled ? btns[0] : row.querySelector('[data-action="remove-file"]');
      else target = row.querySelector('[data-action="move-file"]:not([disabled])') || body.querySelector('#cl-start-btn');
    }
  } else if (activeId) target = body.querySelector(`#${activeId}`);
  else if (activeAction) target = body.querySelector(`[data-action="${activeAction}"]${activeFileId ? `[data-file-id="${activeFileId}"]` : ''}`);
  if (target && typeof target.focus === 'function') {
    try { target.focus({ preventScroll: true }); } catch (_e) { /* ignore */ }
  }
}

function renderLanding() {
  stopAllTimers();
  closeCrop({ restoreFocus: false, silent: true });
  state.feedback = null;
  state.view = 'landing';
  root.dataset.view = 'landing';
  root.classList.remove('cl-modal-open');
  overlayEl.innerHTML = '';
  viewEl.inert = false;
  viewEl.innerHTML = landingHTML();
  root.scrollTop = 0;
  announce('PanelCut home page');
}

/* ------------------------------------------------------------------ */
/* processing / progress                                               */
/* ------------------------------------------------------------------ */
function stepsHTML() {
  const names = ['Upload', 'Queue', 'Extract', 'Review'];
  const nums = ['1', '2', '3', '4'];
  return names.map((n, i) => `<li class="cl-step" id="cl-step-${i + 1}" data-state="waiting">
      <span class="cl-step-dot">${nums[i]}</span>
      <span class="cl-step-text"><span class="cl-step-name">${n}</span><span class="cl-step-state">Waiting</span></span>
    </li>`).join('');
}

function updateSteps(states) {
  states.forEach((st, i) => {
    const el = root.querySelector(`#cl-step-${i + 1}`);
    if (!el) return;
    el.dataset.state = st.state;
    const dot = el.querySelector('.cl-step-dot');
    if (dot) dot.innerHTML = st.state === 'done' ? icon('check', 14) : String(i + 1);
    const txt = el.querySelector('.cl-step-state');
    if (txt) txt.textContent = st.label;
  });
}

function procArtHTML() {
  return `<div class="cl-proc-art-in">
    <div class="cl-proc-art-head"><span class="cl-mono">LIVE CUTTING TABLE</span><span class="cl-proc-art-live"><i></i> Processing</span></div>
    <div class="cl-proc-art-stage">${heroArtHTML()}</div>
    <div class="cl-proc-art-foot">
      <span class="cl-mono">${icon('layers', 13)} Native resolution</span>
      <span class="cl-mono">${icon('shield', 13)} Private session</span>
    </div>
  </div>`;
}

function procMetaHTML() {
  return `<div class="cl-proc-meta">
    <div class="cl-meta-tile"><span class="cl-meta-label">Pages cut</span><span class="cl-meta-value" id="cl-proc-pages">…</span></div>
    <div class="cl-meta-tile"><span class="cl-meta-label">Elapsed</span><span class="cl-meta-value" id="cl-proc-elapsed">0s</span></div>
    <div class="cl-meta-tile"><span class="cl-meta-label">Queue</span><span class="cl-meta-value" id="cl-proc-queue">…</span></div>
  </div>`;
}

function processingNavHTML() {
  return `<header class="cl-nav cl-nav-dark">
    <div class="cl-nav-in">
      <button type="button" class="cl-brand cl-brand-btn" data-action="go-home" aria-label="PanelCut, back to home">${brandMark(34)}<span class="cl-brand-text"><span class="cl-brand-name">PANELCUT</span><span class="cl-brand-sub">STUDIO</span></span></button>
      <div class="cl-nav-actions">
        <button type="button" class="cl-btn cl-btn-small cl-btn-outline-light" data-action="go-home" data-testid="home-btn">${icon('home', 15)} <span>Home</span></button>
        <button type="button" class="cl-btn cl-btn-small cl-btn-outline-light" data-action="cancel-current" id="cl-nav-cancel">${icon('x', 15)} <span id="cl-nav-cancel-label">Cancel</span></button>
      </div>
    </div>
  </header>`;
}

function processingHTML() {
  return `<div class="cl-page cl-page-proc">
    ${processingNavHTML()}
    <main class="cl-proc" id="cl-main">
      <div class="cl-proc-head">
        <p class="cl-kicker cl-kicker-light"><span class="cl-kicker-bar"></span> Cutting table</p>
        <h1 class="cl-proc-title" id="cl-proc-title">Cutting your panels.</h1>
        <p class="cl-proc-sub" id="cl-proc-sub">Keep this tab open. PanelCut updates live as each page is processed.</p>
      </div>
      <div class="cl-proc-grid">
        <section class="cl-proc-panel" aria-label="Extraction progress">
          <div class="cl-proc-top">
            <div class="cl-proc-num-wrap" aria-hidden="true"><span id="cl-progress-num" data-testid="progress-num">0</span><span class="cl-pct">%</span></div>
            <div class="cl-proc-status">
              <div class="cl-proc-phase" id="cl-phase-label" data-testid="phase-label">Preparing upload</div>
              <div class="cl-proc-eta" id="cl-eta-main">Sending files…</div>
              <div class="cl-proc-eta-sub" id="cl-eta-sub">ETA appears as soon as the upload lands.</div>
            </div>
          </div>
          <div class="cl-progress-track" id="cl-progress-track" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="0" aria-label="Extraction progress">
            <div class="cl-progress-fill" id="cl-progress-bar"></div>
            <div class="cl-cutter" id="cl-cutter"><span></span></div>
          </div>
          <div class="cl-progress-scale" aria-hidden="true"><span>0</span><span>25</span><span>50</span><span>75</span><span>100</span></div>
          <ol class="cl-proc-steps" id="cl-steps">${stepsHTML()}</ol>
          ${procMetaHTML()}
          <div class="cl-proc-alert" id="cl-proc-alert" role="status" hidden></div>
          <div class="cl-proc-actions">
            <button type="button" class="cl-btn cl-btn-outline-light" data-action="cancel-current" id="cl-cancel-btn" data-testid="cancel-btn">Cancel job</button>
            <span class="cl-mono cl-proc-note">If this page closes, reopen the URL to resume.</span>
          </div>
        </section>
        <aside class="cl-proc-art" aria-hidden="true">${procArtHTML()}</aside>
      </div>
    </main>
  </div>`;
}

function currentFileLabel() {
  if (!state.files.length && state.snapshot) return state.snapshot.name || 'chapter';
  if (state.files.length === 1) return state.files[0].file.name;
  if (state.files.length > 1) return `${state.files.length} images: ${state.files[0].file.name} → ${state.files[state.files.length - 1].file.name}`;
  return state.snapshot && state.snapshot.name || 'chapter';
}

function renderProcessing() {
  stopPollTimer();
  closeCrop({ restoreFocus: false, silent: true });
  state.view = 'processing';
  root.dataset.view = 'processing';
  overlayEl.innerHTML = '';
  viewEl.inert = false;
  viewEl.innerHTML = processingHTML();
  root.scrollTop = 0;
  updateProcessingUI();
  startTicker();
}

function updateStepsForMode(procSnap) {
  const uploadDone = procSnap && procSnap.state !== 'queued' ? true : false;
  if (state.proc.mode === 'upload') {
    updateSteps([
      { state: 'active', label: 'Uploading' },
      { state: 'waiting', label: 'Waiting' },
      { state: 'waiting', label: 'Waiting' },
      { state: 'waiting', label: 'Waiting' },
    ]);
    return;
  }
  const snap = state.proc.snap;
  if (!snap) return;
  if (snap.state === 'queued') {
    updateSteps([
      { state: 'done', label: 'Uploaded' },
      { state: 'active', label: `#${snap.queue_position || '?'} in line` },
      { state: 'waiting', label: 'Waiting' },
      { state: 'waiting', label: 'Waiting' },
    ]);
  } else if (snap.state === 'processing') {
    const isFinal = snap.phase === 'finalizing';
    updateSteps([
      { state: 'done', label: 'Uploaded' },
      { state: 'done', label: 'Started' },
      { state: 'active', label: isFinal ? 'Previews' : `${snap.pages_done}/${snap.pages_total} pages` },
      { state: 'waiting', label: 'Waiting' },
    ]);
  } else {
    updateSteps([
      { state: 'done', label: 'Uploaded' },
      { state: 'done', label: 'Started' },
      { state: 'done', label: 'Cut' },
      { state: 'done', label: 'Ready' },
    ]);
  }
}

function updateProcessingUI() {
  if (state.view !== 'processing') return;
  const p = state.proc;
  if (p.mode === 'upload') {
    const pct = clamp(p.uploadPct || 0, 0, 99);
    setText('cl-progress-num', String(Math.floor(pct)));
    const bar = root.querySelector('#cl-progress-bar');
    const cutter = root.querySelector('#cl-cutter');
    const track = root.querySelector('#cl-progress-track');
    if (bar) bar.style.width = `${pct}%`;
    if (cutter) cutter.style.left = `${pct}%`;
    if (track) track.setAttribute('aria-valuenow', String(Math.floor(pct)));
    setText('cl-phase-label', 'Uploading your files');
    const up = p.uploadTotal > 0 ? `${fmtBytes(p.uploadLoaded)} of ${fmtBytes(p.uploadTotal)} sent` : 'Sending files…';
    setText('cl-eta-main', up);
    setText('cl-eta-sub', `Max ${state.cfg.maxUploadMb || 15} MB per job · ETA and queue position appear next.`);
    setText('cl-proc-pages', `${state.files.length || 1} ${state.files.length === 1 ? 'file' : 'files'}`);
    setText('cl-proc-elapsed', '0s');
    setText('cl-proc-queue', 'Sending');
    setText('cl-proc-title', 'Sending your files.');
    setText('cl-proc-sub', currentFileLabel());
    const navLabel = root.querySelector('#cl-nav-cancel-label');
    if (navLabel) navLabel.textContent = 'Cancel upload';
    const cancelBtn = root.querySelector('#cl-cancel-btn');
    if (cancelBtn) cancelBtn.textContent = 'Cancel upload';
    setStepLabelsForUpload();
    updateStepsForMode(null);
    return;
  }
  const snap = p.snap;
  if (!snap) return;
  const d = state.display;
  const shown = clamp(d.progress, 0, snap.state === 'processing' ? 98.9 : 100);
  const pctFloor = Math.floor(shown);
  setText('cl-progress-num', String(pctFloor));
  const bar = root.querySelector('#cl-progress-bar');
  const cutter = root.querySelector('#cl-cutter');
  const track = root.querySelector('#cl-progress-track');
  if (bar) bar.style.width = `${shown}%`;
  if (cutter) cutter.style.left = `${shown}%`;
  if (track) track.setAttribute('aria-valuenow', String(pctFloor));

  const navLabel = root.querySelector('#cl-nav-cancel-label');
  if (navLabel) navLabel.textContent = 'Cancel';
  const cancelBtn = root.querySelector('#cl-cancel-btn');
  const navCancel = root.querySelector('#cl-nav-cancel');
  if (p.cancelling || snap.cancel_requested) {
    if (cancelBtn) { cancelBtn.disabled = true; cancelBtn.textContent = 'Cancelling…'; }
    if (navCancel) navCancel.disabled = true;
  } else {
    if (cancelBtn) { cancelBtn.disabled = false; cancelBtn.textContent = 'Cancel job'; }
    if (navCancel) navCancel.disabled = false;
  }

  const isPdfJob = snap.kind === 'pdf';
  const totalPages = snap.pages_total || 0;
  const pageWord = isPdfJob ? 'page' : 'image';
  setText('cl-proc-title', snap.state === 'queued' ? 'Waiting for the cutter.' : 'Cutting your panels.');
  setText('cl-proc-sub', isPdfJob
    ? `${snap.name} · ${totalPages} ${pageWord}${totalPages === 1 ? '' : 's'} · q95 export`
    : `${totalPages} ordered ${pageWord}${totalPages === 1 ? '' : 's'} · q95 export`);

  const elapsed = snap.started_at ? Math.max(0, Date.now() / 1000 - snap.started_at) : 0;
  setText('cl-proc-elapsed', snap.started_at ? fmtDuration(elapsed) : '0s');
  setText('cl-proc-pages', `${snap.pages_done || 0} / ${snap.pages_total}`);

  const alertEl = root.querySelector('#cl-proc-alert');
  if (p.errors > 0) {
    if (alertEl) { alertEl.hidden = false; alertEl.innerHTML = `${icon('alert', 16)} <span>Connection interrupted. Retrying… (${p.errors})</span>`; }
  } else if (alertEl) { alertEl.hidden = true; alertEl.innerHTML = ''; }

  if (snap.state === 'queued') {
    const pos = snap.queue_position || 1;
    const wait = Math.max(0, d.wait);
    setText('cl-phase-label', p.cancelling || snap.cancel_requested ? 'Leaving the queue…' : `In queue: position ${pos} of ${snap.queue_length || pos}`);
    setText('cl-eta-main', `Starts in ~${fmtDuration(wait)}`);
    setText('cl-eta-sub', `Finishes in ~${fmtDuration(Math.max(0, d.eta))} · ${snap.queue_length || 1} waiting · 1 at the cutter`);
    setText('cl-proc-queue', `#${pos} in line`);
    updateStepsForMode(snap);
    return;
  }

  if (snap.phase === 'finalizing') {
    setText('cl-phase-label', p.cancelling || snap.cancel_requested ? 'Cancelling…' : 'Preparing previews');
    setText('cl-eta-main', `~${fmtDuration(Math.max(0, d.eta))} left`);
    setText('cl-eta-sub', 'Wrapping up so you can review every panel.');
    setText('cl-proc-queue', 'Cutting');
    updateStepsForMode(snap);
    return;
  }

  setText('cl-phase-label', p.cancelling || snap.cancel_requested ? 'Cancelling after the current page' : (snap.phase_label || 'Extracting panels'));
  setText('cl-eta-main', `~${fmtDuration(Math.max(0, d.eta))} left`);
  setText('cl-eta-sub', `Done around ${fmtClock(Date.now() + Math.max(0, d.eta) * 1000)} · ${snap.pages_done || 0} of ${totalPages} ${pageWord}${totalPages === 1 ? '' : 's'} cut`);
  setText('cl-proc-queue', 'Cutting');
  updateStepsForMode(snap);
  const pctAnn = Math.floor(shown / 10) * 10;
  if (pctAnn !== d.announced && pctAnn > 0) {
    d.announced = pctAnn;
    announce(`${pctFloor} percent. About ${fmtDuration(Math.max(0, d.eta))} left.`);
  }
}

function setStepLabelsForUpload() {
  // labels handled by updateSteps; kept for clarity
}

function startTicker() {
  stopTickTimer();
  state.tickTimer = window.setInterval(tickDisplay, 100);
}

function stopTickTimer() {
  if (state.tickTimer) { window.clearInterval(state.tickTimer); state.tickTimer = null; }
}

function tickDisplay() {
  if (state.view !== 'processing') return;
  const p = state.proc;
  if (p.mode === 'upload') { updateProcessingUI(); return; }
  const snap = p.snap;
  if (!snap) return;
  const d = state.display;
  const now = performance.now();
  const elapsed = Math.min(12, Math.max(0, (now - d.snapAt) / 1000));
  if (snap.state === 'processing') {
    const eta = Math.max(0.5, d.tEta);
    const rate = Math.max(0, (99.0 - d.tProgress)) / Math.max(eta, 1.2);
    const goal = Math.min(98.9, Math.max(d.tProgress, d.tProgress + elapsed * rate));
    const monotonic = Math.max(d.progress, d.tProgress);
    d.progress = monotonic + (Math.max(goal, monotonic) - monotonic) * 0.22;
    if (d.progress > 98.9) d.progress = 98.9;
    const etaNow = Math.max(0.6, d.tEta - elapsed);
    d.eta += (etaNow - d.eta) * 0.16;
  } else if (snap.state === 'queued') {
    d.progress = 0;
    d.wait = Math.max(0, d.tWait - elapsed);
    d.eta = Math.max(d.wait, d.tEta - elapsed);
  }
  updateProcessingUI();
}

function resetDisplayFromSnap(snap, keepProgress = true) {
  const d = state.display;
  const now = performance.now();
  const prev = d.progress;
  const serverProgress = Math.max(0, Number(snap.progress) || 0);
  // Monotonic: the displayed value never moves backwards, but it does pick up
  // server jumps (e.g. 10% → 62% when a page finishes) and eases toward them
  // in tickDisplay() instead of crawling at the old rate.
  d.tProgress = keepProgress ? Math.max(prev, serverProgress) : serverProgress;
  d.tEta = Math.max(0, Number(snap.eta_seconds) || 0);
  d.tWait = Math.max(0, Number(snap.wait_seconds) || 0);
  d.snapAt = now;
  if (snap.state === 'queued') {
    d.progress = 0;
    d.wait = d.tWait;
    d.eta = d.tEta;
  } else if (snap.state === 'processing') {
    if (!keepProgress || d.progress === 0) d.progress = Math.min(98.9, Math.max(prev, snap.progress));
    if (d.eta === 0 || Math.abs(d.eta - d.tEta) > Math.max(20, d.tEta * 0.6)) d.eta = d.tEta;
  }
}

/* ------------------------------------------------------------------ */
/* upload / job lifecycle                                              */
/* ------------------------------------------------------------------ */
function stopPollTimer() {
  if (state.pollTimer) { window.clearTimeout(state.pollTimer); state.pollTimer = null; }
}
function stopAllTimers() {
  stopPollTimer();
  stopTickTimer();
  clearFeedbackTimer();
  cancelUploadRun(true);
  if (state.uploadXhr) {
    const xhr = state.uploadXhr;
    state.uploadXhr = null;
    try { xhr.abort(); } catch (_e) { /* ignore */ }
  }
}

function cancelUploadRun(notifyServer) {
  const run = state.uploadRun;
  state.uploadRun = null;
  if (!run) return;
  run.cancelled = true;
  if (run.xhr) {
    const xhr = run.xhr;
    run.xhr = null;
    if (state.uploadXhr === xhr) state.uploadXhr = null;
    try { xhr.abort(); } catch (_e) { /* ignore */ }
  }
  if (notifyServer && run.uploadId && run.uploadToken) {
    try {
      fetch(apiUrl(`uploads/${encodeURIComponent(run.uploadId)}?token=${encodeURIComponent(run.uploadToken)}`), {
        method: 'DELETE',
        cache: 'no-store',
        keepalive: true,
      }).catch(() => {});
    } catch (_e) { /* ignore */ }
  }
}

function stopPolling() { stopPollTimer(); }

function setBusyUploading(flag) { root.dataset.busy = flag ? 'true' : 'false'; }

/* Uploads are sent in small chunks: Streamlit Community Cloud's front proxy
   rejects any single request body over 1 MiB before it reaches the app. */
const UPLOAD_CHUNK_BYTES = 512 * 1024;
const UPLOAD_REQUEST_TIMEOUT_MS = 60000;

function uploadErrorMessage(status, data, totalBytes) {
  if (data && data.error && data.error.message) return data.error.message;
  if (status === 413) {
    return totalBytes > maxBytes()
      ? `That upload is over the ${state.cfg.maxUploadMb || 15} MB limit. Trim the PDF or remove a few images, then try again.`
      : 'The server refused that upload as too large. Refresh the page and try again.';
  }
  return `Upload failed (HTTP ${status || 'error'}). Try again.`;
}

function finishUploadFailure(run, status, data, totalBytes, fallbackMessage) {
  if (state.uploadRun !== run) return;
  const errorCode = (data && data.error && data.error.code)
    || (status === 503 ? 'busy' : (status ? `http_${status}` : 'network'));
  analyticsTrack('upload_failed', {
    error_code: errorCode,
    http_status: status || 0,
    file_kind: (state.files[0] && state.files[0].kind) || 'unknown',
    file_count: state.files.length,
    total_bytes: totalBytes,
  });
  if (status === 503 && data) {
    const eta = data.eta_seconds || (data.error && data.error.eta_seconds);
    state.busy = {
      eta_seconds: Number(eta) || 0,
      message: (data.error && data.error.message) || 'Server busy. The queue is full right now.',
    };
    cancelUploadRun(true);
    renderBusy();
    return;
  }
  const message = fallbackMessage || uploadErrorMessage(status, data, totalBytes);
  cancelUploadRun(true);
  returnToLandingWithError(message);
}

function sendUploadChunk(url, form, run, onProgress) {
  return new Promise((resolve) => {
    const xhr = new XMLHttpRequest();
    let settled = false;
    run.xhr = xhr;
    state.uploadXhr = xhr;
    xhr.open('POST', url);
    // The upload token travels in the query string, not a custom header:
    // Cloud's front proxy answers requests carrying an unknown header with a 500.
    xhr.responseType = 'json';
    xhr.timeout = UPLOAD_REQUEST_TIMEOUT_MS;
    xhr.upload.onprogress = (e) => {
      if (state.uploadRun !== run || !e.lengthComputable) return;
      onProgress(e.loaded);
    };
    const settle = (kind) => {
      if (settled) return;
      settled = true;
      if (run.xhr === xhr) run.xhr = null;
      if (state.uploadXhr === xhr) state.uploadXhr = null;
      if (run.cancelled || kind === 'abort') { resolve({ kind: 'cancelled' }); return; }
      if (kind === 'load') {
        const data = xhr.response && typeof xhr.response === 'object' ? xhr.response : null;
        resolve({ kind: 'load', status: xhr.status, data });
      } else if (kind === 'timeout') {
        resolve({ kind: 'error', message: 'The upload timed out. Check your connection and try again.' });
      } else {
        resolve({ kind: 'error', message: 'Upload failed. Check your connection and try again.' });
      }
    };
    xhr.onload = () => settle('load');
    xhr.onerror = () => settle('error');
    xhr.ontimeout = () => settle('timeout');
    xhr.onabort = () => settle('abort');
    xhr.send(form);
  });
}

async function runChunkedUpload(files, meta, totalBytes, run) {
  try {
    let uploadId = '';
    let token = '';
    let first = true;
    let bytesBeforeFile = 0;
    for (let fi = 0; fi < files.length; fi++) {
      const file = files[fi];
      let chunkIndex = 0;
      for (let start = 0; start < file.size; start += UPLOAD_CHUNK_BYTES) {
        if (run.cancelled) return;
        const end = Math.min(file.size, start + UPLOAD_CHUNK_BYTES);
        const chunkBytes = end - start;
        const form = new FormData();
        form.append('chunk', file.slice(start, end), 'chunk');
        let url;
        if (first) {
          form.append('meta', JSON.stringify(meta));
          url = apiUrl('uploads');
        } else {
          form.append('file_index', String(fi));
          form.append('chunk_index', String(chunkIndex));
          url = apiUrl(`uploads/${encodeURIComponent(uploadId)}?token=${encodeURIComponent(token)}`);
        }
        const baseSent = bytesBeforeFile + start;
        const res = await sendUploadChunk(url, form, run, (loaded) => {
          const sent = baseSent + Math.min(loaded, chunkBytes);
          state.proc.uploadLoaded = sent;
          state.proc.uploadTotal = totalBytes;
          state.proc.uploadPct = Math.min(99, (sent / Math.max(1, totalBytes)) * 100);
          updateProcessingUI();
        });
        if (res.kind === 'cancelled') return;
        if (res.kind === 'error') {
          finishUploadFailure(run, 0, null, totalBytes, res.message);
          return;
        }
        const doneJob = res.status === 201 && res.data && res.data.id && res.data.token;
        if (doneJob) {
          state.proc.uploadLoaded = totalBytes;
          state.proc.uploadPct = 100;
          if (state.uploadRun === run) state.uploadRun = null;
          beginJob(res.data);
          return;
        }
        if (first) {
          if (res.status === 201 && res.data && res.data.upload_id && res.data.token) {
            uploadId = res.data.upload_id;
            token = res.data.token;
            run.uploadId = uploadId;
            run.uploadToken = token;
            first = false;
          } else {
            finishUploadFailure(run, res.status, res.data, totalBytes);
            return;
          }
        } else if (res.status !== 200) {
          finishUploadFailure(run, res.status, res.data, totalBytes);
          return;
        }
        state.proc.uploadLoaded = baseSent + chunkBytes;
        state.proc.uploadPct = Math.min(99, (state.proc.uploadLoaded / Math.max(1, totalBytes)) * 100);
        updateProcessingUI();
        chunkIndex += 1;
      }
      bytesBeforeFile += file.size;
    }
    if (!run.cancelled) finishUploadFailure(run, 0, null, totalBytes, 'Upload did not finish. Try again.');
  } catch (_e) {
    finishUploadFailure(run, 0, null, totalBytes, 'Upload failed. Check your connection and try again.');
  }
}

function startUpload() {
  if (state.view !== 'landing') return;
  const err = validateQueue();
  if (err) { setFileError(err); return; }
  state.landingError = '';
  state.notice = '';
  state.fileError = '';
  state.fileNotice = '';
  const files = state.files.map((f) => f.file);
  const totalBytes = files.reduce((sum, f) => sum + f.size, 0);
  const fileKind = state.files[0] && state.files[0].kind === 'pdf' ? 'pdf' : 'images';
  if (analyticsRuntime) {
    analyticsRuntime.uploadStartedAt = Date.now();
    analyticsRuntime.uploadBytes = totalBytes;
    analyticsRuntime.uploadFiles = files.length;
    analyticsRuntime.reviewOpenedAt = 0;
    analyticsRuntime.exports = 0;
  }
  analyticsTrack('upload_started', {
    file_kind: fileKind,
    file_count: files.length,
    total_bytes: totalBytes,
    size_bucket: fileBytesBucket(totalBytes),
    merge_pages: !!state.options.merge_pages,
    rtl: !!state.options.rtl,
    keep_text: !!state.options.keep_text,
  });
  state.proc = { mode: 'upload', snap: null, uploadPct: 0, uploadLoaded: 0, uploadTotal: totalBytes, errors: 0, cancelling: false };
  state.busy = null;
  state.terminal = null;
  const meta = {
    files: files.map((f) => ({ name: f.name, size: f.size })),
    options: {
      merge_pages: !!state.options.merge_pages,
      keep_text: !!state.options.keep_text,
      rtl: !!state.options.rtl,
    },
    client_id: getClientId(),
    internal: isInternalSession(),
    analytics_session_id: analyticsSessionId(),
  };
  const run = { cancelled: false, xhr: null, uploadId: '', uploadToken: '' };
  state.uploadRun = run;
  renderProcessing();
  updateProcessingUI();
  runChunkedUpload(files, meta, totalBytes, run);
}

function returnToLandingWithError(message) {
  stopAllTimers();
  state.proc = { mode: 'upload', snap: null, uploadPct: 0, uploadLoaded: 0, uploadTotal: 0, errors: 0, cancelling: false };
  state.landingError = message;
  renderLanding();
  window.setTimeout(() => trapFocusTo('.cl-studio-banner'), 60);
}

function trapFocusTo(sel) {
  try {
    const el = root.querySelector(sel);
    if (!el) return;
    scrollRootToEl(el, { block: 'center' });
    if (typeof el.focus === 'function') el.focus({ preventScroll: true });
  } catch (_e) { /* ignore */ }
}

function beginJob(snap) {
  state.job = { id: snap.id, token: snap.token };
  delete snap.token;
  state.snapshot = snap;
  state.jobRev = snap.rev || 0;
  state.proc = { mode: 'job', snap, uploadPct: 100, uploadLoaded: 0, uploadTotal: 0, errors: 0, cancelling: false };
  state.display = { progress: 0, eta: snap.eta_seconds || 0, wait: snap.wait_seconds || 0, tProgress: snap.progress || 0, tEta: snap.eta_seconds || 0, tWait: snap.wait_seconds || 0, snapAt: performance.now(), announced: -1 };
  resetDisplayFromSnap(snap, false);
  setUrlJob(snap.id, snap.token || state.job.token);
  if (state.view !== 'processing' || state.proc.mode === 'upload') {
    renderProcessing();
  } else {
    updateProcessingUI();
  }
  analyticsTrack('upload_completed', {
    file_kind: snap.kind || ((state.files[0] && state.files[0].kind) || 'unknown'),
    pages: snap.pages_total || 0,
    file_count: (analyticsRuntime && analyticsRuntime.uploadFiles) || state.files.length || 1,
    total_bytes: (analyticsRuntime && analyticsRuntime.uploadBytes) || 0,
    upload_ms: analyticsElapsed(analyticsRuntime && analyticsRuntime.uploadStartedAt),
    queue_position: snap.queue_position || 0,
  });
  schedulePoll(200);
}

function wsFailCountLabel(n) { return n > 1 ? ` (${n})` : ''; }

function schedulePoll(delay = 480) {
  stopPollTimer();
  state.pollTimer = window.setTimeout(pollOnce, delay);
}

async function pollOnce() {
  if (!state.job || !state.proc || state.proc.mode !== 'job') return;
  let res;
  try {
    res = await fetch(withToken(jobUrl('')), { cache: 'no-store' });
  } catch (_e) {
    onPollFailure();
    return;
  }
  if (res.status === 404) {
    handleExpired('This session has expired or no longer exists. Upload your files again.');
    return;
  }
  let data = null;
  try { data = await res.json(); } catch (_e) { /* ignore */ }
  if (!res.ok || !data || !data.id) {
    if (res.status >= 500) { onPollFailure(); return; }
    stopPolling();
    state.terminal = { kind: 'failed', message: (data && data.error && data.error.message) || 'Could not load this job.', canRetry: false, errorCode: (data && data.error && data.error.code) || 'load_failed' };
    renderTerminal();
    return;
  }
  state.proc.errors = 0;
  handleSnapshot(data);
}

function onPollFailure() {
  if (!state.proc) return;
  state.proc.errors = (state.proc.errors || 0) + 1;
  if (state.proc.errors >= 14) {
    stopPolling();
    state.terminal = {
      kind: 'network',
      message: 'We lost connection to the server. Your files are still queued if the job was accepted. Reopen this page to resume, or start a new upload.',
      canRetry: !!state.files.length,
      errorCode: 'network',
    };
    renderTerminal();
    return;
  }
  updateProcessingUI();
  schedulePoll(700 + Math.min(2000, state.proc.errors * 250));
}

function handleSnapshot(snap) {
  if (!snap) return;
  if (snap.state === 'completed') {
    stopAllTimers();
    state.snapshot = snap;
    state.jobRev = snap.rev || 0;
    enterReview(snap);
    return;
  }
  if (snap.state === 'failed' || snap.state === 'cancelled') {
    stopAllTimers();
    state.snapshot = snap;
    state.terminal = {
      kind: snap.state,
      message: snap.state === 'cancelled' ? 'Stopped cleanly. Nothing was kept on the server.' : ((snap.error && snap.error.message) || 'Extraction failed unexpectedly.'),
      canRetry: !!state.files.length,
      errorCode: snap.state === 'cancelled' ? 'cancelled' : ((snap.error && snap.error.code) || 'extraction_failed'),
    };
    clearUrlJob();
    renderTerminal();
    return;
  }
  state.snapshot = snap;
  state.proc.snap = snap;
  state.proc.mode = 'job';
  state.proc.cancelling = !!snap.cancel_requested;
  resetDisplayFromSnap(snap, true);
  if (state.view === 'processing') updateProcessingUI();
  schedulePoll(450);
}

function cancelCurrent() {
  if (state.view !== 'processing') return;
  if (state.proc.mode === 'upload') {
    analyticsTrack('upload_cancelled', {
      bytes_sent: state.proc.uploadLoaded || 0,
      bytes_total: state.proc.uploadTotal || 0,
    });
    stopAllTimers();
    state.notice = 'Upload cancelled. Your files are still queued here.';
    renderLanding();
    return;
  }
  cancelServerJob();
}

async function cancelServerJob() {
  if (!state.job || !state.proc || state.proc.mode !== 'job' || state.proc.cancelling) return;
  state.proc.cancelling = true;
  const snap = state.proc.snap;
  if (snap && snap.state === 'queued') {
    updateProcessingUI();
  }
  try {
    const res = await fetch(withToken(jobUrl('/cancel')), { method: 'POST', cache: 'no-store' });
    const data = await res.json().catch(() => null);
    if (res.ok && data && data.id) {
      stopPolling();
      if (data.state === 'cancelled') {
        state.terminal = { kind: 'cancelled', message: 'Stopped cleanly. Nothing was kept on the server.', canRetry: !!state.files.length, errorCode: 'cancelled' };
        clearUrlJob();
        renderTerminal();
      } else {
        state.proc.cancelling = false;
        handleSnapshot(data);
      }
    } else if (res.status === 404) {
      handleExpired('This session has expired or no longer exists. Upload your files again.');
    } else {
      state.proc.cancelling = false;
      showToast((data && data.error && data.error.message) || 'Could not cancel right now. Try again.', { type: 'error' });
      updateProcessingUI();
    }
  } catch (_e) {
    state.proc.cancelling = false;
    showToast('Could not reach the server to cancel. Check your connection.', { type: 'error' });
    updateProcessingUI();
  }
}

function handleExpired(message) {
  analyticsTrack('session_expired', { from_view: state.view || 'unknown' });
  stopAllTimers();
  clearUrlJob();
  state.job = null;
  state.snapshot = null;
  state.panels = [];
  state.stats = {};
  state.busy = null;
  state.terminal = null;
  state.notice = message || 'This session expired. Upload your files again.';
  state.landingError = '';
  renderLanding();
  window.setTimeout(() => trapFocusTo('.cl-studio-banner'), 80);
}

/* ------------------------------------------------------------------ */
/* busy / terminal / resume                                            */
/* ------------------------------------------------------------------ */
function simpleNavHTML(dark = false) {
  return `<header class="cl-nav ${dark ? 'cl-nav-dark' : ''}">
    <div class="cl-nav-in">
      <button type="button" class="cl-brand cl-brand-btn" data-action="go-home" aria-label="PanelCut, back to home">${brandMark(34)}<span class="cl-brand-text"><span class="cl-brand-name">PANELCUT</span><span class="cl-brand-sub">STUDIO</span></span></button>
      <button type="button" class="cl-btn cl-btn-small cl-nav-home ${dark ? 'cl-btn-outline-light' : 'cl-btn-ink'}" data-action="go-home" data-testid="home-btn">${icon('home', 15)} <span>Home</span></button>
    </div>
  </header>`;
}

function fileChipsHTML() {
  if (!state.files.length) return '';
  return `<div class="cl-kept-files"><span class="cl-mono">Still in this tab</span><div class="cl-kept-list">${state.files.map((f) => `<span class="cl-chip">${icon(f.kind === 'pdf' ? 'fileText' : 'image', 13)} ${esc(f.file.name)}</span>`).join('')}</div></div>`;
}

function renderBusy() {
  stopAllTimers();
  state.view = 'busy';
  root.dataset.view = 'busy';
  overlayEl.innerHTML = '';
  viewEl.inert = false;
  const eta = state.busy ? state.busy.eta_seconds : 0;
  const cap = state.cfg.queueCapacity || 6;
  viewEl.innerHTML = `<div class="cl-page cl-page-plain">
    ${simpleNavHTML()}
    <main class="cl-plain-main cl-wrap" id="cl-main">
      <section class="cl-plain-card cl-busy-card" data-testid="busy-view">
        <p class="cl-kicker"><span class="cl-kicker-bar"></span> Queue at capacity</p>
        <h1 class="cl-plain-title">Server busy.<br>Your files are <em>safe here.</em></h1>
        <p class="cl-plain-copy">All ${cap} waiting spots at the cutting table are taken right now. The queue should clear in about <strong>${fmtDuration(eta)}</strong>, around ${fmtClock(Date.now() + eta * 1000)}.</p>
        <p class="cl-plain-copy cl-plain-copy-small">Nothing was lost: your files are still held in this tab, so pressing <strong>Try again</strong> resends them as soon as there’s room.</p>
        <div class="cl-plain-actions">
          <button type="button" class="cl-btn cl-btn-primary cl-btn-xl" data-action="retry-upload">${icon('refresh', 18)} <span>Try again</span></button>
          <button type="button" class="cl-btn cl-btn-secondary" data-action="busy-back">Choose different files</button>
        </div>
        ${fileChipsHTML()}
      </section>
      <aside class="cl-busy-side" aria-hidden="true">
        <div class="cl-queue-art">
          ${[1, 2, 3, 4].map((n) => `<div class="cl-queue-slot cl-queue-slot-${n}"><span class="cl-mono">#${n}</span></div>`).join('')}
          <span class="cl-queue-art-live">${icon('scissors', 16)} cutting now</span>
        </div>
        <p class="cl-mono cl-busy-side-note">First come, first served · queue clears in order</p>
      </aside>
    </main>
  </div>`;
  root.scrollTop = 0;
  announce(`Server busy. Estimated wait ${fmtDuration(eta)}.`);
}

function renderTerminal() {
  stopAllTimers();
  state.view = 'terminal';
  root.dataset.view = 'terminal';
  overlayEl.innerHTML = '';
  viewEl.inert = false;
  const t = state.terminal || { kind: 'failed', message: 'Extraction failed unexpectedly.', canRetry: !!state.files.length };
  analyticsTrack('terminal_viewed', { reason: t.kind, error_code: t.errorCode || t.kind });
  const cancelled = t.kind === 'cancelled';
  const title = cancelled ? 'Stopped cleanly.' : t.kind === 'network' ? 'Connection lost.' : 'That cut didn’t finish.';
  const kicker = cancelled ? 'Job cancelled' : t.kind === 'network' ? 'Connection interrupted' : 'Extraction failed';
  const em = cancelled ? 'Nothing kept.' : 'Here’s what happened.';
  viewEl.innerHTML = `<div class="cl-page cl-page-plain">
    ${simpleNavHTML()}
    <main class="cl-plain-main cl-wrap" id="cl-main">
      <section class="cl-plain-card cl-terminal-card" data-testid="terminal-view">
        <span class="cl-terminal-icon ${cancelled ? 'is-cancelled' : ''}">${icon(cancelled ? 'x' : 'alert', 26)}</span>
        <p class="cl-kicker"><span class="cl-kicker-bar"></span> ${kicker}</p>
        <h1 class="cl-plain-title">${title}<br><em>${em}</em></h1>
        <p class="cl-plain-copy">${esc(t.message)}</p>
        <div class="cl-plain-actions">
          ${t.canRetry ? `<button type="button" class="cl-btn cl-btn-primary cl-btn-xl" data-action="retry-upload">${icon('refresh', 18)} <span>Try this chapter again</span></button>` : ''}
          <button type="button" class="cl-btn ${t.canRetry ? 'cl-btn-secondary' : 'cl-btn-primary cl-btn-xl'}" data-action="new-upload">${t.canRetry ? 'Choose new files' : 'Start a new upload'}</button>
        </div>
        ${fileChipsHTML()}
      </section>
    </main>
  </div>`;
  root.scrollTop = 0;
  announce(`${kicker}. ${t.message}`);
}

function busyBack() {
  state.busy = null;
  state.view = 'landing';
  renderLanding();
}

function retryUpload() {
  analyticsTrack('retry_upload', { from_view: state.view || 'unknown', file_count: state.files.length });
  if (!state.files.length) { state.busy = null; state.terminal = null; renderLanding(); return; }
  state.busy = null;
  state.terminal = null;
  state.view = 'landing'; // startUpload expects landing state
  startUpload();
}

function newUpload() {
  analyticsTrack('new_upload_started', { from_view: state.view || 'unknown' });
  stopAllTimers();
  closeCrop({ restoreFocus: false, silent: true });
  revokeFileUrls();
  clearUrlJob();
  state.files = [];
  state.job = null;
  state.snapshot = null;
  state.panels = [];
  state.stats = {};
  state.jobRev = 0;
  state.filter = 'kept';
  state.notice = '';
  state.landingError = '';
  state.fileError = '';
  state.fileNotice = '';
  state.busy = null;
  state.terminal = null;
  state.pending = new Set();
  state.proc = { mode: 'upload', snap: null, uploadPct: 0, uploadLoaded: 0, uploadTotal: 0, errors: 0, cancelling: false };
  clearToast();
  renderLanding();
}

function goHome() {
  // Leaving a live job? Ask the server to cancel it (best effort) so the queue
  // frees up. Completed jobs are simply forgotten and expire on their own.
  const job = state.job;
  const live = !!job && (state.view === 'processing' || state.view === 'resuming'
    || (state.snapshot && (state.snapshot.state === 'queued' || state.snapshot.state === 'processing')));
  if (live) {
    try {
      fetch(withToken(apiUrl(`jobs/${encodeURIComponent(job.id)}/cancel`)), { method: 'POST', keepalive: true, cache: 'no-store' }).catch(() => {});
    } catch (_e) { /* ignore */ }
  }
  newUpload();
}

async function copyEmail() {
  let ok = false;
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(CONTACT_EMAIL);
      ok = true;
    }
  } catch (_e) { ok = false; }
  if (!ok) {
    try {
      const ta = document.createElement('textarea');
      ta.value = CONTACT_EMAIL;
      ta.setAttribute('readonly', '');
      ta.style.position = 'fixed';
      ta.style.top = '-1000px';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      ta.setSelectionRange(0, CONTACT_EMAIL.length);
      ok = document.execCommand('copy');
      ta.remove();
    } catch (_e) { ok = false; }
  }
  analyticsTrack('contact_email_copied', { success: !!ok });
  if (ok) showToast(`Email address copied: ${CONTACT_EMAIL}`, { type: 'success' });
  else showToast(`Couldn’t copy automatically. The address is ${CONTACT_EMAIL}`, { type: 'error', duration: 7000 });
}

function renderResume() {
  stopAllTimers();
  state.view = 'resuming';
  root.dataset.view = 'resuming';
  overlayEl.innerHTML = '';
  viewEl.inert = false;
  viewEl.innerHTML = `<div class="cl-page cl-page-plain">
    ${simpleNavHTML()}
    <main class="cl-plain-main cl-wrap" id="cl-main">
      <section class="cl-plain-card cl-resume-card" role="status" aria-live="polite">
        <span class="cl-spinner cl-spinner-lg" aria-hidden="true"></span>
        <p class="cl-kicker"><span class="cl-kicker-bar"></span> Restoring session</p>
        <h1 class="cl-plain-title">Reopening your <em>cutting table.</em></h1>
        <p class="cl-plain-copy">Fetching the latest progress from the server…</p>
      </section>
    </main>
  </div>`;
  root.scrollTop = 0;
}

async function resumeJob(jobId, token) {
  state.job = { id: jobId, token };
  renderResume();
  try {
    const res = await fetch(withToken(jobUrl('')), { cache: 'no-store' });
    const data = await res.json().catch(() => null);
    if (res.status === 404) {
      handleExpired('That session expired or no longer exists. Upload your files again.');
      return;
    }
    if (!res.ok || !data || !data.id) {
      throw new Error((data && data.error && data.error.message) || 'Could not restore this session.');
    }
    analyticsTrack('job_resumed', { state: data.state || 'unknown', file_kind: data.kind || 'unknown' });
    state.jobRev = data.rev || 0;
    if (data.state === 'completed') {
      state.snapshot = data;
      enterReview(data);
    } else if (data.state === 'failed' || data.state === 'cancelled') {
      state.snapshot = data;
      state.terminal = {
        kind: data.state,
        message: data.state === 'cancelled' ? 'Stopped cleanly. Nothing was kept on the server.' : ((data.error && data.error.message) || 'Extraction failed unexpectedly.'),
        canRetry: false,
        errorCode: data.state === 'cancelled' ? 'cancelled' : ((data.error && data.error.code) || 'extraction_failed'),
      };
      clearUrlJob();
      renderTerminal();
    } else {
      state.snapshot = data;
      state.proc = { mode: 'job', snap: data, uploadPct: 100, uploadLoaded: 0, uploadTotal: 0, errors: 0, cancelling: false };
      state.display = { progress: data.progress || 0, eta: data.eta_seconds || 0, wait: data.wait_seconds || 0, tProgress: data.progress || 0, tEta: data.eta_seconds || 0, tWait: data.wait_seconds || 0, snapAt: performance.now(), announced: -1 };
      resetDisplayFromSnap(data, false);
      renderProcessing();
      schedulePoll(250);
    }
  } catch (_e) {
    handleExpired('Could not restore that session. It may have expired. Upload your files again.');
  }
}

/* ------------------------------------------------------------------ */
/* review studio                                                       */
/* ------------------------------------------------------------------ */
function getPanel(id) {
  const pid = Number(id);
  return state.panels.find((p) => p.id === pid);
}
function keptPanels() { return state.panels.filter((p) => !p.deleted); }
function deletedPanels() { return state.panels.filter((p) => p.deleted); }
function currentList() { return state.filter === 'deleted' ? deletedPanels() : keptPanels(); }

function statNum(key, fallback = 0) {
  return Number(state.stats && state.stats[key] != null ? state.stats[key] : fallback) || 0;
}

function reviewHeaderHTML() {
  const snap = state.snapshot || {};
  const isImages = snap.kind === 'images';
  const totalSrc = Number(snap.pages_total) || 0;
  const unit = isImages ? 'image' : 'page';
  return `<header class="cl-review-bar">
    <div class="cl-review-bar-in">
      <button type="button" class="cl-brand cl-brand-btn" data-action="go-home" aria-label="PanelCut, back to home">${brandMark(32)}<span class="cl-brand-text cl-brand-text-compact"><span class="cl-brand-name">PANELCUT</span><span class="cl-brand-sub">STUDIO</span></span></button>
      <span class="cl-review-divider" aria-hidden="true"></span>
      <div class="cl-review-file">
        <span class="cl-review-name" title="${esc(snap.name || 'chapter')}">${esc(snap.name || 'chapter')}</span>
        <span class="cl-mono cl-review-sub">${NUM.format(totalSrc)} ${unit}${totalSrc === 1 ? '' : 's'} · q95 export</span>
      </div>
      <div class="cl-review-actions">
        <span class="cl-saved-chip" id="cl-saved-chip" aria-live="polite">${icon('check', 13)} <span>All changes saved</span></span>
        <button type="button" class="cl-btn cl-btn-small cl-btn-ghost cl-home-btn" data-action="go-home" data-testid="home-btn" aria-label="Home, back to the upload page" title="Back to home">${icon('home', 15)} <span class="cl-btn-label">Home</span></button>
        <button type="button" class="cl-btn cl-btn-small cl-btn-primary cl-zip-btn" data-action="download-zip" id="cl-download-btn" data-testid="download-btn">${icon('download', 16)} <span id="cl-download-label">Download ZIP</span></button>
      </div>
    </div>
  </header>`;
}

function railHTML() {
  const s = state.stats;
  const ttl = state.cfg.ttlMinutes || 45;
  const sourceWord = state.snapshot && state.snapshot.kind === 'images' ? 'Images read' : 'Pages read';
  return `<aside class="cl-rail" aria-label="Chapter summary and filters">
    <section class="cl-rail-card cl-summary">
      <p class="cl-kicker">Chapter summary</p>
      <div class="cl-summary-big"><span id="cl-kept-big">${statNum('panels_kept')}</span><span class="cl-summary-big-label">panels kept</span></div>
      <p class="cl-summary-file" title="${esc((state.snapshot && state.snapshot.name) || '')}">${esc((state.snapshot && state.snapshot.name) || 'chapter')}</p>
      <dl class="cl-stat-list">
        <div><dt>Extracted</dt><dd id="cl-stat-total">${statNum('panels_total')}</dd></div>
        <div><dt>${sourceWord}</dt><dd>${statNum('pages')}</dd></div>
        <div><dt>Bubbles / text dropped</dt><dd>${statNum('dropped_text')}</dd></div>
        <div><dt>Filler bands dropped</dt><dd>${statNum('dropped_filler')}</dd></div>
        <div><dt>Scenes stitched</dt><dd>${statNum('merged_scenes')}</dd></div>
        <div><dt>Edited panels</dt><dd id="cl-stat-edited">${statNum('panels_edited')}</dd></div>
      </dl>
    </section>
    <section class="cl-rail-card cl-filters" aria-label="Filter panels">
      <p class="cl-kicker">Show</p>
      <div class="cl-filter-tabs">
        <button type="button" class="cl-filter-tab" data-action="filter" data-filter="kept" aria-pressed="${state.filter === 'kept'}">Kept <span id="cl-count-kept">${keptPanels().length}</span></button>
        <button type="button" class="cl-filter-tab" data-action="filter" data-filter="deleted" aria-pressed="${state.filter === 'deleted'}">Deleted <span id="cl-count-deleted">${deletedPanels().length}</span></button>
      </div>
    </section>
    <section class="cl-rail-card cl-tips">
      <p class="cl-kicker">Quick tools</p>
      <ul>
        <li>${icon('crop', 15)} <span>Click any panel to crop, rotate, or reset it.</span></li>
        <li>${icon('trash', 15)} <span>Trash removes instantly. Undo stays for 7 seconds.</span></li>
        <li>${icon('download', 15)} <span>ZIP holds full-quality JPEGs (q95) plus manifest.json.</span></li>
      </ul>
      <p class="cl-rail-expiry">${icon('clock', 14)} <span>Files auto-delete after ${ttl} min idle</span></p>
      ${state.cfg.feedbackEnabled === false ? '' : `<button type="button" class="cl-rail-feedback" data-action="feedback-open" data-testid="feedback-open">${icon('message', 14)} <span>Share feedback</span></button>`}
    </section>
  </aside>`;
}

function panelCardHTML(p) {
  const deletedView = state.filter === 'deleted';
  const isDeleted = !!p.deleted;
  const badges = [
    p.merged ? `<span class="cl-badge cl-badge-merged">${icon('layers', 11)} Merged</span>` : '',
    p.edited ? `<span class="cl-badge cl-badge-edited">Edited</span>` : '',
    p.copy && p.copy > 1 ? `<span class="cl-badge cl-badge-copy">Copy ${p.copy}</span>` : '',
    isDeleted ? `<span class="cl-badge cl-badge-deleted">In trash</span>` : '',
  ].join('');
  const actionButtons = deletedView
    ? `<button type="button" class="cl-btn cl-btn-small cl-btn-card cl-btn-restore" data-action="restore" data-id="${p.id}" data-testid="restore-btn-${p.id}">${icon('undo', 15)} <span>Restore panel</span></button>`
    : `<button type="button" class="cl-btn cl-btn-small cl-btn-card cl-crop-btn" data-action="crop" data-id="${p.id}" data-testid="crop-btn-${p.id}" aria-label="Crop or rotate panel ${pad2(p.id)}">${icon('crop', 15)} <span>Crop</span></button>
       <button type="button" class="cl-btn cl-btn-small cl-btn-card cl-dup-btn" data-action="duplicate" data-id="${p.id}" data-testid="duplicate-btn-${p.id}" aria-label="Duplicate panel ${pad2(p.id)}" title="Duplicate panel ${pad2(p.id)}">${icon('copy', 15)} <span>Duplicate</span></button>
       <button type="button" class="cl-icon-btn cl-icon-btn-danger cl-del-btn" data-action="delete" data-id="${p.id}" data-testid="delete-btn-${p.id}" aria-label="Delete panel ${pad2(p.id)}" title="Delete panel ${pad2(p.id)}">${icon('trash', 17)}</button>`;
  const media = deletedView
    ? `<div class="cl-card-media cl-card-media-static">
         <img src="${previewUrl(p)}" width="${p.width}" height="${p.height}" loading="lazy" decoding="async" alt="Deleted artwork panel ${pad2(p.id)}">
       </div>`
    : `<button type="button" class="cl-card-media" data-action="crop" data-id="${p.id}" aria-label="Open crop editor for panel ${pad2(p.id)}">
         <img src="${previewUrl(p)}" width="${p.width}" height="${p.height}" loading="lazy" decoding="async" alt="Extracted artwork panel ${pad2(p.id)}${p.merged ? ', stitched across a page break' : ''} from page ${p.page}">
         <span class="cl-card-media-hint">${icon('crop', 15)} Click to crop</span>
       </button>`;
  const sourceLabel = p.merged ? `Stitched across a break · starts p.${p.page}` : `From page ${p.page}`;
  const foot = deletedView
    ? `<footer class="cl-card-foot cl-card-foot-deleted"><span>${icon('info', 14)} Removed from the ZIP. Restore it to bring it back into the feed and export.</span></footer>`
    : '';
  return `<article class="cl-card ${isDeleted ? 'is-deleted' : ''}" data-panel-id="${p.id}" aria-labelledby="cl-card-title-${p.id}">
    <div class="cl-card-inner">
      <header class="cl-card-head">
        <div class="cl-card-id">
          <span class="cl-card-num" aria-hidden="true">${pad2(p.id)}</span>
          <div class="cl-card-titles">
            <h2 class="cl-card-name" id="cl-card-title-${p.id}">Panel ${pad2(p.id)}</h2>
            <div class="cl-card-meta">
              <span>${sourceLabel}</span><span class="cl-dot" aria-hidden="true">·</span><span>${fmtDims(p.width, p.height)} px</span>
              ${badges}
              ${p.file ? `<span class="cl-card-file" data-testid="card-file-${p.id}">${esc(p.file)}</span>` : ''}
            </div>
          </div>
        </div>
        <div class="cl-card-actions">${actionButtons}</div>
      </header>
      ${media}
      ${foot}
    </div>
  </article>`;
}

function visibleRangeText(total) {
  if (!total) return state.filter === 'deleted' ? 'Trash is empty' : 'No panels to show';
  return `Showing all ${NUM.format(total)} ${total === 1 ? 'panel' : 'panels'}`;
}

function reviewHTML() {
  return `<div class="cl-page cl-page-review" id="cl-main">
    ${reviewHeaderHTML()}
    <div class="cl-review-layout">
      ${railHTML()}
      <main class="cl-feed-wrap" id="cl-feed-main" tabindex="-1">
        <div class="cl-feed-head">
          <div>
            <p class="cl-kicker">Review</p>
            <h1 class="cl-feed-title" id="cl-feed-title">Your panels, top to bottom.</h1>
          </div>
          <p class="cl-feed-count cl-mono" id="cl-feed-count" aria-live="polite"></p>
        </div>
        <div class="cl-feed" id="cl-feed"></div>
        <div class="cl-feed-empty" id="cl-feed-empty" hidden></div>
      </main>
    </div>
  </div>`;
}

function enterReview(snap) {
  const fromView = state.view;
  stopAllTimers();
  closeCrop({ restoreFocus: false, silent: true });
  state.snapshot = snap;
  state.panels = Array.isArray(snap.panels) ? snap.panels : [];
  state.stats = Object.assign({}, snap.stats || {});
  state.jobRev = snap.rev || 0;
  state.filter = keptPanels().length || !deletedPanels().length ? 'kept' : 'kept';
  state.feedback = null;
  state.view = 'review';
  root.dataset.view = 'review';
  root.classList.remove('cl-modal-open');
  overlayEl.innerHTML = '';
  viewEl.inert = false;
  viewEl.innerHTML = reviewHTML();
  root.scrollTop = 0;
  renderFeed({ preserveScroll: false });
  updateReviewChrome();
  announce(`Review ready. ${keptPanels().length} panels kept.`);
  if (analyticsRuntime) analyticsRuntime.reviewOpenedAt = Date.now();
  const st = snap.stats || {};
  analyticsTrack('review_opened', {
    from: fromView === 'resuming' ? 'resume' : (fromView || 'processing'),
    file_kind: snap.kind || 'unknown',
    pages: Number(snap.pages_total) || 0,
    panels_total: Number(st.panels_total) || state.panels.length,
    panels_kept: Number(st.panels_kept) || keptPanels().length,
    merged_scenes: Number(st.merged_scenes) || 0,
    dropped_text: Number(st.dropped_text) || 0,
  });
}

function renderFeed(opts = {}) {
  const feed = root.querySelector('#cl-feed');
  const empty = root.querySelector('#cl-feed-empty');
  if (!feed || !empty) return;
  const scrollBefore = opts.preserveScroll ? root.scrollTop : null;
  const list = currentList();
  const total = state.panels.length;
  feed.innerHTML = list.map(panelCardHTML).join('');
  if (list.length === 0) {
    feed.hidden = true;
    empty.hidden = false;
    empty.innerHTML = state.filter === 'deleted'
      ? `<span class="cl-empty-icon">${icon('trash', 28)}</span>
         <h2>Nothing in the trash.</h2>
         <p>Deleted panels land here so you can restore them. Your full set is still in the kept feed.</p>
         <button type="button" class="cl-btn cl-btn-primary" data-action="filter" data-filter="kept">${icon('arrowRight', 17)} <span>Back to kept panels</span></button>`
      : `<span class="cl-empty-icon">${icon('trash', 28)}</span>
         <h2>Every panel is in the trash.</h2>
         <p>Restore them to bring your panels back into the feed and the ZIP export.</p>
         <button type="button" class="cl-btn cl-btn-primary" data-action="restore-all" data-testid="empty-restore-all">${icon('undo', 17)} <span>Restore all panels</span></button>`;
  } else {
    feed.hidden = false;
    empty.hidden = true;
    empty.innerHTML = '';
  }
  // Titles depend on the active filter.
  const title = root.querySelector('#cl-feed-title');
  if (title) title.textContent = state.filter === 'deleted' ? 'Deleted panels.' : 'Your panels, top to bottom.';
  const count = root.querySelector('#cl-feed-count');
  if (count) count.textContent = visibleRangeText(list.length) + (state.filter === 'deleted' && list.length ? ` · ${NUM.format(total)} extracted` : '');
  if (scrollBefore != null) root.scrollTop = scrollBefore;
  updateReviewChrome();
}

function updateReviewChrome() {
  if (state.view !== 'review') return;
  const kept = keptPanels().length;
  const deleted = deletedPanels().length;
  setText('cl-kept-big', NUM.format(kept));
  setText('cl-stat-edited', NUM.format(statNum('panels_edited')));
  setText('cl-stat-total', NUM.format(statNum('panels_total')));
  setText('cl-count-kept', NUM.format(kept));
  setText('cl-count-deleted', NUM.format(deleted));
  root.querySelectorAll('.cl-filter-tab').forEach((btn) => {
    btn.setAttribute('aria-pressed', String(btn.dataset.filter === state.filter));
  });
  const dl = root.querySelector('#cl-download-btn');
  if (dl) {
    const baseDisabled = kept === 0 || state.downloadBusy;
    if (!state.downloadBusy) {
      dl.disabled = kept === 0;
      dl.title = kept === 0 ? 'No kept panels to export. Restore or keep at least one panel.' : 'Download a ZIP of full-quality JPEGs (q95) + manifest.json';
      setText('cl-download-label', kept === 0 ? 'Nothing to export' : 'Download ZIP');
    }
  }
  const saved = root.querySelector('#cl-saved-chip');
  if (saved) {
    if (state.pending.size > 0) saved.innerHTML = `<span class="cl-spinner cl-spinner-xs" aria-hidden="true"></span> <span>Saving…</span>`;
    else saved.innerHTML = `${icon('check', 13)} <span>All changes saved</span>`;
  }
}

function setSavedBusy() { updateReviewChrome(); }

function applyPanelResult(res) {
  if (!res || !res.panel) return;
  const idx = state.panels.findIndex((p) => p.id === res.panel.id);
  if (idx >= 0) state.panels[idx] = res.panel;
  if (res.stats) state.stats = Object.assign({}, state.stats, res.stats);
  if (typeof res.rev === 'number') state.jobRev = res.rev;
}

function syncCardInDom(panel) {
  const old = root.querySelector(`.cl-card[data-panel-id="${panel.id}"]`);
  if (!old) return;
  const tmp = document.createElement('div');
  tmp.innerHTML = panelCardHTML(panel);
  const fresh = tmp.firstElementChild;
  old.replaceWith(fresh);
}

function scrollToFeedTop() {
  scrollRootToEl(root.querySelector('#cl-feed-main'), { block: 'start' });
}

function changeFilter(filter) {
  if (filter !== 'kept' && filter !== 'deleted') return;
  state.filter = filter;
  renderFeed({ preserveScroll: false });
  scrollToFeedTop();
  announce(filter === 'deleted' ? 'Showing deleted panels' : 'Showing kept panels');
  analyticsTrack('filter_changed', {
    filter,
    kept: keptPanels().length,
    deleted: deletedPanels().length,
  });
}

function collapseCard(card) {
  if (!card) return Promise.resolve();
  if (reducedMotion()) { card.remove(); return Promise.resolve(); }
  const h = card.offsetHeight;
  const mb = parseFloat(getComputedStyle(card).marginBottom) || 0;
  card.style.overflow = 'hidden';
  const anim = card.animate(
    [
      { height: `${h}px`, marginBottom: `${mb}px`, opacity: 1, transform: 'translateX(0) scale(1)' },
      { height: '0px', marginBottom: '0px', opacity: 0, transform: 'translateX(14px) scale(.985)' },
    ],
    { duration: 230, easing: 'cubic-bezier(.4, 0, .2, 1)', fill: 'forwards' }
  );
  return anim.finished.catch(() => {}).then(() => { card.remove(); });
}

async function apiPatch(panelId, payload) {
  const res = await fetch(withToken(jobUrl(`/panels/${encodeURIComponent(panelId)}`)), {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    cache: 'no-store',
  });
  if (res.status === 404) {
    const e = await readError(res, 'This session has expired.');
    const err = new Error(e.message); err.expired = true; err.code = e.code; throw err;
  }
  if (!res.ok) {
    const e = await readError(res, 'Could not save that change. Try again.');
    const err = new Error(e.message); err.code = e.code; throw err;
  }
  return res.json();
}

function finishFeedAfterRemoval() {
  const kept = keptPanels().length;
  const del = deletedPanels().length;
  updateReviewChrome();
  const visible = currentList();
  if (state.filter === 'kept' && kept === 0) {
    renderFeed({ preserveScroll: false });
    scrollToFeedTop();
    const btn = root.querySelector('#cl-feed-empty [data-action="restore-all"]');
    if (btn) btn.focus({ preventScroll: true });
  } else if (state.filter === 'deleted' && del === 0) {
    renderFeed({ preserveScroll: true });
  } else {
    const count = root.querySelector('#cl-feed-count');
    if (count) count.textContent = visibleRangeText(visible.length) + (state.filter === 'deleted' ? ` · ${NUM.format(state.panels.length)} extracted` : '');
  }
}

async function deletePanel(id) {
  const p = getPanel(id);
  if (!p || p.deleted || state.pending.has(`del-${id}`) || state.view !== 'review' || state.filter !== 'kept') return;
  state.pending.add(`del-${id}`);
  updateReviewChrome();
  const card = root.querySelector(`.cl-card[data-panel-id="${p.id}"]`);
  try {
    const res = await apiPatch(p.id, { deleted: true });
    applyPanelResult(res);
    analyticsTrack('panel_deleted', { panel_id: p.id, kept_remaining: keptPanels().length });
    const removing = collapseCard(card);
    showToast(`Panel ${pad2(p.id)} moved to trash.`, {
      actionLabel: 'Undo',
      duration: 7000,
      action: () => { undoDelete(p.id); },
    });
    await removing;
    state.pending.delete(`del-${id}`);
    finishFeedAfterRemoval();
  } catch (err) {
    state.pending.delete(`del-${id}`);
    if (card) card.style.opacity = '';
    updateReviewChrome();
    if (err.expired) { handleExpired(err.message); return; }
    showToast(err.message || 'Could not delete that panel. Try again.', { type: 'error' });
  }
}

async function undoDelete(id) {
  clearToast();
  await restorePanel(id, { silentUndo: true });
}

async function duplicatePanel(id) {
  if (state.view !== 'review' || state.filter !== 'kept') return;
  if (state.pending.has(`dup-${id}`)) return;
  const src = getPanel(id);
  if (!src || src.deleted) return;
  state.pending.add(`dup-${id}`);
  updateReviewChrome();
  const btn = root.querySelector(`.cl-card[data-panel-id="${id}"] [data-action="duplicate"]`);
  if (btn) btn.disabled = true;
  try {
    const res = await fetch(withToken(jobUrl(`/panels/${encodeURIComponent(id)}/duplicate`)), {
      method: 'POST',
      cache: 'no-store',
    });
    if (res.status === 404) {
      const e = await readError(res, 'This session has expired.');
      handleExpired(e.message);
      return;
    }
    if (!res.ok) {
      const e = await readError(res, 'Could not duplicate that panel. Try again.');
      throw new Error(e.message);
    }
    const data = await res.json();
    if (Array.isArray(data.panels)) state.panels = data.panels;
    if (data.stats) state.stats = Object.assign({}, state.stats, data.stats);
    if (typeof data.rev === 'number') state.jobRev = data.rev;
    analyticsTrack('panel_duplicated', { panel_id: id, kept_total: keptPanels().length });
    renderFeed({ preserveScroll: true });
    updateReviewChrome();
    const newId = data.new_panel_id;
    const newCard = root.querySelector(`.cl-card[data-panel-id="${newId}"]`);
    if (newCard) {
      scrollRootToEl(newCard, { block: 'start' });
      const dup = newCard.querySelector('[data-action="duplicate"]');
      if (dup) { try { dup.focus({ preventScroll: true }); } catch (_e) { /* ignore */ } }
    }
    const newP = getPanel(newId);
    const newName = newP && newP.file ? String(newP.file).replace(/\.jpg$/i, '') : '';
    showToast(`Panel ${pad2(id)} duplicated${newName ? ` as ${newName}.jpg` : ''}. The copy sits right after it.`, { type: 'success', duration: 3800 });
    announce(`Panel ${pad2(id)} duplicated. The copy sits right after it.`);
  } catch (err) {
    if (btn) btn.disabled = false;
    if (err.expired) { handleExpired(err.message); return; }
    showToast(err.message || 'Could not duplicate that panel. Try again.', { type: 'error' });
  } finally {
    state.pending.delete(`dup-${id}`);
    updateReviewChrome();
  }
}

async function restorePanel(id, opts = {}) {
  const p = getPanel(id);
  if (!p || !p.deleted) return;
  if (state.pending.has(`res-${id}`)) return;
  state.pending.add(`res-${id}`);
  updateReviewChrome();
  try {
    const res = await apiPatch(p.id, { deleted: false });
    applyPanelResult(res);
    analyticsTrack('panel_restored', { panel_id: p.id, via_undo: !!opts.silentUndo });
    state.pending.delete(`res-${id}`);
    renderFeed({ preserveScroll: true });
    if (!opts.silentUndo) {
      showToast(`Panel ${pad2(p.id)} restored.`, { type: 'success' });
    } else {
      showToast(`Panel ${pad2(p.id)} is back in the kept feed.`, { type: 'success', duration: 3000 });
    }
  } catch (err) {
    state.pending.delete(`res-${id}`);
    updateReviewChrome();
    if (err.expired) { handleExpired(err.message); return; }
    showToast(err.message || 'Could not restore that panel.', { type: 'error' });
  }
}

async function restoreAll() {
  if (state.pending.has('restore-all')) return;
  state.pending.add('restore-all');
  updateReviewChrome();
  try {
    const res = await fetch(withToken(jobUrl('/panels/restore-all')), { method: 'POST', cache: 'no-store' });
    if (res.status === 404) {
      const e = await readError(res, 'This session has expired.');
      handleExpired(e.message);
      return;
    }
    if (!res.ok) {
      const e = await readError(res, 'Could not restore panels.');
      throw new Error(e.message);
    }
    const data = await res.json();
    if (Array.isArray(data.panels)) state.panels = data.panels;
    if (data.stats) state.stats = Object.assign({}, state.stats, data.stats);
    if (typeof data.rev === 'number') state.jobRev = data.rev;
    analyticsTrack('all_panels_restored', { kept_total: keptPanels().length });
    state.pending.delete('restore-all');
    state.filter = 'kept';
    renderFeed({ preserveScroll: false });
    scrollToFeedTop();
    showToast('All panels restored.', { type: 'success' });
  } catch (err) {
    state.pending.delete('restore-all');
    updateReviewChrome();
    showToast(err.message || 'Could not restore panels.', { type: 'error' });
  }
}

function setDownloadBusy(busy, label) {
  state.downloadBusy = busy;
  const dl = root.querySelector('#cl-download-btn');
  if (!dl) return;
  dl.disabled = busy || keptPanels().length === 0;
  dl.classList.toggle('is-busy', busy);
  const lab = dl.querySelector('#cl-download-label');
  if (lab) lab.textContent = label || (busy ? 'Packing panels…' : 'Download ZIP');
  if (busy) dl.setAttribute('aria-busy', 'true'); else dl.removeAttribute('aria-busy');
  if (!busy) updateReviewChrome();
}

function filenameFromDisposition(header, fallback) {
  if (!header) return fallback;
  const star = /filename\*=UTF-8''([^;]+)/i.exec(header);
  if (star) { try { return decodeURIComponent(star[1]); } catch (_e) { /* ignore */ } }
  const plain = /filename="?([^";]+)"?/i.exec(header);
  return plain ? plain[1] : fallback;
}

async function downloadZip() {
  if (state.downloadBusy || state.view !== 'review') return;
  const kept = keptPanels().length;
  if (!kept) { showToast('No kept panels to export. Restore or keep at least one panel.', { type: 'error' }); return; }
  const exportStart = Date.now();
  const exportSummary = {
    panels_kept: kept,
    panels_deleted: deletedPanels().length,
    panels_total: state.panels.length,
    panels_edited: state.panels.filter((p) => p.edited).length,
    review_ms: analyticsElapsed(analyticsRuntime && analyticsRuntime.reviewOpenedAt),
    repeat_export: !!(analyticsRuntime && analyticsRuntime.exports > 0),
  };
  analyticsTrack('export_clicked', exportSummary);
  setDownloadBusy(true, 'Packing panels…');
  let failReason = 'network';
  try {
    const res = await fetch(withToken(jobUrl('/export.zip')), { cache: 'no-store' });
    if (res.status === 404) {
      const e = await readError(res, 'This session has expired.');
      analyticsTrack('export_failed', { error_code: e.code || 'expired' });
      handleExpired(e.message);
      return;
    }
    if (!res.ok) {
      const e = await readError(res, 'Could not build the ZIP. Try again.');
      failReason = e.code || `http_${res.status}`;
      throw new Error(e.message);
    }
    const total = Number(res.headers.get('content-length')) || 0;
    let blob;
    if (res.body && typeof res.body.getReader === 'function') {
      const reader = res.body.getReader();
      const chunks = [];
      let received = 0;
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        chunks.push(value);
        received += value.length;
        if (total > 0) setDownloadBusy(true, `Fetching ZIP… ${Math.min(99, Math.round((received / total) * 100))}%`);
      }
      blob = new Blob(chunks, { type: 'application/zip' });
    } else {
      blob = await res.blob();
    }
    const name = filenameFromDisposition(res.headers.get('content-disposition'), (state.snapshot && state.snapshot.download_name) || 'panelcut_panels.zip');
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = name;
    a.rel = 'noopener';
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.setTimeout(() => { try { URL.revokeObjectURL(url); } catch (_e) { /* ignore */ } }, 15000);
    if (analyticsRuntime) analyticsRuntime.exports = (analyticsRuntime.exports || 0) + 1;
    analyticsTrack('export_completed', {
      panels_kept: kept,
      panels_total: state.panels.length,
      panels_edited: state.panels.filter((p) => p.edited).length,
      zip_bytes: blob.size,
      download_ms: analyticsElapsed(exportStart),
      review_ms: analyticsElapsed(analyticsRuntime && analyticsRuntime.reviewOpenedAt),
    });
    showToast(`ZIP ready. ${kept} panel${kept === 1 ? '' : 's'} exported as q95 JPEGs.`, { type: 'success' });
    scheduleFeedbackPrompt();
  } catch (err) {
    analyticsTrack('export_failed', { error_code: failReason });
    showToast(err.message || 'Download failed. Check your connection and try again.', { type: 'error' });
  } finally {
    setDownloadBusy(false, 'Download ZIP');
  }
}

/* ------------------------------------------------------------------ */
/* feedback modal                                                      */
/* ------------------------------------------------------------------ */
function clearFeedbackTimer() {
  if (state.feedbackTimer) {
    window.clearTimeout(state.feedbackTimer);
    state.feedbackTimer = null;
  }
}

function scheduleFeedbackPrompt() {
  if (state.cfg.feedbackEnabled === false) return;
  const jobId = state.job && state.job.id;
  clearFeedbackTimer();
  state.feedbackTimer = window.setTimeout(() => {
    state.feedbackTimer = null;
    if (state.view === 'review' && state.job && state.job.id === jobId && !state.crop && !state.feedback) {
      const dl = root.querySelector('#cl-download-btn');
      openFeedback({ trigger: 'download', opener: dl && root.contains(dl) ? dl : null });
    }
  }, 900);
}

function feedbackMailto(message, category) {
  const cat = FEEDBACK_CATS.find((c) => c.key === category) || FEEDBACK_CATS[FEEDBACK_CATS.length - 1];
  const body = (message || '').trim() || `What I'd like to see next:\n\nWhat felt clunky:\n\n`;
  return `mailto:${CONTACT_EMAIL}?subject=${encodeURIComponent(`PanelCut feedback: ${cat.label}`)}&body=${encodeURIComponent(body)}`;
}

function feedbackHTML() {
  const fb = state.feedback;
  const max = state.cfg.feedbackMaxChars || FEEDBACK_MAX;
  if (!fb) return '';
  if (fb.done) {
    return `<div class="cl-modal-backdrop" id="cl-feedback-backdrop">
      <div class="cl-modal cl-feedback-modal" role="dialog" aria-modal="true" aria-labelledby="cl-feedback-title" data-testid="feedback-modal">
        <header class="cl-modal-head">
          <div>
            <p class="cl-kicker">PanelCut feedback</p>
            <h2 class="cl-modal-title" id="cl-feedback-title">Note sent.</h2>
          </div>
          <button type="button" class="cl-icon-btn cl-modal-close" data-action="feedback-close" aria-label="Close feedback" data-testid="feedback-close-x">${icon('x', 20)}</button>
        </header>
        <div class="cl-feedback-body">
          <div class="cl-feedback-done" data-testid="feedback-success">
            <span class="cl-feedback-done-icon">${icon('check', 27)}</span>
            <h3>Got it. Thank you.</h3>
            <p>Your note is on its way to the maker’s inbox. If you’d like a reply, email <a href="${feedbackMailto('', 'other')}">${CONTACT_EMAIL}</a>. Otherwise it’s read anonymously.</p>
          </div>
          <div class="cl-feedback-actions">
            <button type="button" class="cl-btn cl-btn-primary" data-action="feedback-close" data-testid="feedback-done">Back to my panels</button>
          </div>
        </div>
      </div>
    </div>`;
  }
  const cats = FEEDBACK_CATS.map((c) => `<button type="button" class="cl-feedback-cat" data-action="feedback-category" data-cat="${c.key}" aria-pressed="${fb.category === c.key}" data-testid="feedback-cat-${c.key}">${esc(c.label)}</button>`).join('');
  const err = fb.error ? `<div class="cl-feedback-error" role="alert" data-testid="feedback-error"><span>${esc(fb.error)}</span>${fb.errorDetail ? `<code class="cl-feedback-error-detail" data-testid="feedback-error-detail">${esc(fb.errorDetail)}</code>` : ''}${fb.message.trim() ? `<a href="${esc(feedbackMailto(fb.message, fb.category))}">Email it instead: ${CONTACT_EMAIL}</a>` : ''}</div>` : '';
  const wait = `<p class="cl-feedback-wait" data-testid="feedback-wait" id="cl-feedback-wait" ${fb.sending ? '' : 'hidden'}>${icon('clock', 15)} <span>Sending your note…</span></p>`;
  const count = `${fb.message.length} / ${max}`;
  return `<div class="cl-modal-backdrop" id="cl-feedback-backdrop">
    <div class="cl-modal cl-feedback-modal" role="dialog" aria-modal="true" aria-labelledby="cl-feedback-title" data-testid="feedback-modal">
      <header class="cl-modal-head">
        <div>
          <p class="cl-kicker">Feedback · optional</p>
          <h2 class="cl-modal-title" id="cl-feedback-title">What should PanelCut do next?</h2>
        </div>
        <button type="button" class="cl-icon-btn cl-modal-close" data-action="feedback-close" aria-label="Close feedback" data-testid="feedback-close-x" ${fb.sending ? 'disabled' : ''}>${icon('x', 20)}</button>
      </header>
      <div class="cl-feedback-body">
        <p class="cl-feedback-lead">Your ZIP is on its way. While it saves: what’s missing, what felt clunky, or what would you add next? Every note is read and shapes what gets built.</p>
        ${err}
        ${wait}
        <div>
          <span class="cl-feedback-label" id="cl-feedback-kind-label">What kind of note is this?</span>
          <div class="cl-feedback-cats" role="group" aria-labelledby="cl-feedback-kind-label">${cats}</div>
        </div>
        <div>
          <label class="cl-feedback-label" for="cl-feedback-text">Your note</label>
          <textarea class="cl-feedback-text" id="cl-feedback-text" data-testid="feedback-text" maxlength="${max}" rows="5" placeholder="What would make PanelCut better for you?" aria-describedby="cl-feedback-count" ${fb.sending ? 'disabled' : ''}>${esc(fb.message)}</textarea>
          <div class="cl-feedback-text-foot"><span>Feature requests, workflow gripes, bugs: all welcome.</span><span id="cl-feedback-count" data-testid="feedback-count" aria-live="polite">${count}</span></div>
        </div>
        <p class="cl-feedback-privacy">${icon('shield', 15)} <span>Anonymous. No name, email, or files are attached. Only your category, note and app version are sent to the maker’s inbox via SilentForms.</span></p>
        <div class="cl-feedback-actions">
          <button type="button" class="cl-btn cl-btn-ghost" data-action="feedback-close" data-testid="feedback-dismiss" ${fb.sending ? 'disabled' : ''}>No thanks</button>
          <button type="button" class="cl-btn cl-btn-primary" data-action="feedback-submit" id="cl-feedback-submit" data-testid="feedback-submit" ${fb.sending || fb.message.trim().length < 4 ? 'disabled' : ''}>${icon('send', 16)} <span>${fb.sending ? 'Sending…' : 'Send feedback'}</span></button>
        </div>
      </div>
    </div>
  </div>`;
}

function renderFeedbackModal(focusSel) {
  if (!state.feedback) return;
  overlayEl.innerHTML = feedbackHTML();
  updateFeedbackUI();
  if (focusSel) {
    window.setTimeout(() => {
      const el = overlayEl.querySelector(focusSel);
      if (el && state.feedback) { try { el.focus({ preventScroll: true }); } catch (_e) { /* ignore */ } }
    }, 30);
  }
}

function updateFeedbackUI() {
  const fb = state.feedback;
  if (!fb || fb.done) return;
  const modal = overlayEl.querySelector('.cl-feedback-modal');
  if (!modal) return;
  modal.querySelectorAll('.cl-feedback-cat').forEach((b) => {
    b.setAttribute('aria-pressed', String(b.dataset.cat === fb.category));
    b.disabled = !!fb.sending;
  });
  const ta = modal.querySelector('#cl-feedback-text');
  if (ta && ta.disabled !== !!fb.sending) ta.disabled = !!fb.sending;
  const counter = modal.querySelector('#cl-feedback-count');
  if (counter) counter.textContent = `${fb.message.length} / ${state.cfg.feedbackMaxChars || FEEDBACK_MAX}`;
  const submit = modal.querySelector('#cl-feedback-submit');
  if (submit) {
    submit.disabled = !!fb.sending || fb.message.trim().length < 4;
    submit.innerHTML = `${icon('send', 16)} <span>${fb.sending ? 'Sending…' : 'Send feedback'}</span>`;
  }
  const waitEl = modal.querySelector('#cl-feedback-wait');
  if (waitEl) waitEl.hidden = !fb.sending;
  modal.querySelectorAll('[data-action="feedback-close"]').forEach((b) => { b.disabled = !!fb.sending; });
}

async function submitFeedbackToSilentForms(fb) {
  // Default deployment: SilentForms' CORS-enabled endpoint answers in about a
  // second, so the UI waits for its real JSON confirmation.  The body is
  // form-encoded (a CORS "simple" request) to skip the preflight round trip,
  // and keepalive lets the request finish even if the tab closes right after
  // Send.  Same anonymous fields as feedback.build_payload(): no job, token or
  // file data.
  const cat = FEEDBACK_CATS.find((c) => c.key === fb.category) || FEEDBACK_CATS[FEEDBACK_CATS.length - 1];
  const label = cat.label;
  const endpoint = state.cfg.feedbackEndpoint || 'https://silentforms.com/api/submit';
  const form = new URLSearchParams({
    accessKey: state.cfg.feedbackKey || '',
    subject: `PanelCut feedback - ${label}`,
    from_name: 'PanelCut feedback',
    category: label,
    message: fb.message,
    app: 'PanelCut',
    version: (state.cfg && state.cfg.version) || '1.1.0',
    submitted_at: `${new Date().toISOString().slice(0, 19)}+00:00`,
    sf_extra: '',
  });
  const failedMsg = 'Couldn’t send that just now. Email ayandeep76@gmail.com directly and it won’t get lost.';
  const controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
  const timer = controller ? window.setTimeout(() => controller.abort(), 30000) : null;
  try {
    const res = await fetch(endpoint, {
      method: 'POST',
      headers: { 'Accept': 'application/json' },
      // URLSearchParams (not a string) so the browser also sets
      // Content-Type: application/x-www-form-urlencoded and skips preflight.
      body: form,
      cache: 'no-store',
      keepalive: true,
      ...(controller ? { signal: controller.signal } : {}),
    });
    const rawText = await res.text();
    let data = null;
    if (rawText) {
      try { data = JSON.parse(rawText); } catch (_e) { data = null; }
    }
    const snippet = String(rawText || '').replace(/\s+/g, ' ').trim();
    if (data && typeof data === 'object') {
      const ok = data.status === 'success' || data.success === true || data.ok === true;
      const bad = data.status === 'error' || String(data.success).toLowerCase() === 'false' || String(data.ok).toLowerCase() === 'false';
      if (res.ok && ok) {
        if (isDevMode()) console.info('[PanelCut] feedback delivered to SilentForms');
        return { ok: true };
      }
      if (bad) {
        const reason = typeof data.message === 'string' ? data.message : '';
        console.error('[PanelCut] feedback rejected', res.status, data);
        return { ok: false, error: {
          message: failedMsg,
          detail: isDevMode() ? `Feedback service rejected the note: ${reason || 'unknown reason'} (HTTP ${res.status})` : '',
        } };
      }
    }
    console.error('[PanelCut] feedback submit failed', res.status, snippet.slice(0, 500));
    return { ok: false, error: {
      message: failedMsg,
      detail: isDevMode() ? `Unexpected response: HTTP ${res.status}${snippet ? ': ' + snippet.slice(0, 240) : ''}` : '',
    } };
  } catch (err) {
    console.error('[PanelCut] feedback submit network error', err);
    const aborted = !!(err && (err.name === 'AbortError' || String(err).includes('AbortError')));
    return { ok: false, error: {
      message: aborted
        ? 'The feedback service took too long to respond. Email ayandeep76@gmail.com directly and it won’t get lost.'
        : 'Couldn’t reach the feedback service. Check your connection, or email it instead.',
      detail: isDevMode() ? String((err && err.message) || err) : '',
    } };
  } finally {
    if (timer) window.clearTimeout(timer);
  }
}

function openFeedback(opts = {}) {
  if (state.view !== 'review' || state.crop || state.feedback) return;
  if (state.cfg.feedbackEnabled === false) return;
  clearFeedbackTimer();
  clearToast();
  const active = activeEl();
  const opener = opts.opener || (active && root.contains(active) ? active : null);
  state.feedback = {
    opener,
    savedScroll: root.scrollTop,
    trigger: opts.trigger || 'manual',
    category: 'feature',
    message: '',
    sending: false,
    error: '',
    errorDetail: '',
    done: false,
  };
  root.classList.add('cl-modal-open');
  if (viewEl) viewEl.inert = true;
  analyticsTrack('feedback_opened', { trigger: state.feedback.trigger });
  renderFeedbackModal('#cl-feedback-text');
}

function closeFeedback(opts = {}) {
  const fb = state.feedback;
  if (!fb) return;
  if (fb.sending && opts.force !== true) return;
  state.feedback = null;
  overlayEl.innerHTML = '';
  root.classList.remove('cl-modal-open');
  if (viewEl) viewEl.inert = false;
  if (!opts.silent && typeof fb.savedScroll === 'number' && state.view === 'review') root.scrollTop = fb.savedScroll;
  if (!opts.silent && opts.restoreFocus !== false) {
    if (fb.opener && fb.opener.isConnected && root.contains(fb.opener)) {
      try { fb.opener.focus({ preventScroll: true }); return; } catch (_e) { /* ignore */ }
    }
    const dl = root.querySelector('#cl-download-btn');
    if (dl && state.view === 'review') { try { dl.focus({ preventScroll: true }); } catch (_e) { /* ignore */ } }
  }
}

function setFeedbackCategory(cat) {
  const fb = state.feedback;
  if (!fb || fb.sending || fb.done) return;
  if (!FEEDBACK_CATS.some((c) => c.key === cat)) return;
  fb.category = cat;
  if (fb.error) { fb.error = ''; fb.errorDetail = ''; renderFeedbackModal('[data-testid="feedback-cat-' + cat + '"]'); return; }
  updateFeedbackUI();
}

async function submitFeedback() {
  const fb = state.feedback;
  if (!fb || fb.sending || fb.done) return;
  const ta = overlayEl.querySelector('#cl-feedback-text');
  if (ta) fb.message = ta.value;
  const max = state.cfg.feedbackMaxChars || FEEDBACK_MAX;
  fb.message = fb.message.slice(0, max);
  if (fb.message.trim().length < 4) {
    fb.error = 'Add a few more words so the note is useful.';
    renderFeedbackModal('#cl-feedback-text');
    return;
  }
  fb.sending = true;
  fb.error = '';
  fb.errorDetail = '';
  updateFeedbackUI();
  const fbRef = fb;
  const isCurrent = () => state.feedback === fbRef;
  const fail = (message, detail) => {
    if (!isCurrent()) return;
    analyticsTrack('feedback_failed', { category: fbRef.category, trigger: fbRef.trigger });
    fbRef.sending = false;
    fbRef.error = message;
    fbRef.errorDetail = detail || '';
    renderFeedbackModal('#cl-feedback-text');
  };
  const succeed = () => {
    if (!isCurrent()) return;
    analyticsTrack('feedback_submitted', { category: fbRef.category, trigger: fbRef.trigger });
    fbRef.sending = false;
    fbRef.done = true;
    fbRef.error = '';
    fbRef.errorDetail = '';
    renderFeedbackModal('[data-testid="feedback-done"]');
    announce('Feedback sent. Thank you.');
  };
  try {
    if ((state.cfg.feedbackTransport || 'browser') !== 'server') {
      // Default SilentForms endpoint: the browser posts directly and waits
      // about a second for the service's real confirmation.
      const out = await submitFeedbackToSilentForms(fbRef);
      if (!isCurrent()) return;
      if (out.ok) succeed();
      else fail(out.error.message, out.error.detail);
      return;
    }
    // Custom webhook: our API validates the note, forwards it and answers.
    const res = await fetch(withToken(jobUrl('/feedback')), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
      body: JSON.stringify({ category: fbRef.category, message: fbRef.message }),
      cache: 'no-store',
    });
    if (!isCurrent()) return;
    const rawText = await res.text();
    let data = null;
    if (rawText) {
      try { data = JSON.parse(rawText); } catch (_e) { data = null; }
    }
    const apiErr = data && typeof data === 'object' && data.error ? data.error : null;
    if (res.status === 404) {
      console.error('[PanelCut] feedback submit failed (session expired)', 404, apiErr || rawText.slice(0, 500));
      fail((apiErr && apiErr.message) || 'This session expired.', apiErr && apiErr.detail);
      return;
    }
    if (!res.ok) {
      const msg = (apiErr && apiErr.message) || 'Couldn’t send feedback right now. Try again, or email it instead.';
      let detail = apiErr && typeof apiErr.detail === 'string' ? apiErr.detail : '';
      if (!detail && isDevMode()) {
        const snippet = String(rawText || '').replace(/\s+/g, ' ').trim().slice(0, 240);
        detail = `HTTP ${res.status}${snippet ? ': ' + snippet : ''}`;
      }
      console.error('[PanelCut] feedback submit failed', res.status, apiErr || String(rawText || '').slice(0, 500));
      fail(msg, detail);
      return;
    }
    succeed();
  } catch (err) {
    console.error('[PanelCut] feedback submit network error', err);
    const detail = isDevMode() ? String((err && err.message) || err) : '';
    fail('Couldn’t reach the server. Check your connection, or email it instead.', detail);
  }
}

/* ------------------------------------------------------------------ */
/* crop modal                                                          */
/* ------------------------------------------------------------------ */
const CROP_MIN = 0.03;

function cropHTML(p) {
  const c = state.crop;
  const [rw, rh] = rotatedDims(p, c.rotation);
  return `<div class="cl-modal-backdrop" id="cl-crop-backdrop">
    <div class="cl-modal cl-crop-modal" role="dialog" aria-modal="true" aria-labelledby="cl-crop-title" tabindex="-1" data-testid="crop-modal">
      <header class="cl-modal-head">
        <div>
          <p class="cl-kicker">Crop &amp; rotate</p>
          <h2 class="cl-modal-title" id="cl-crop-title">Panel ${pad2(p.id)} <span class="cl-mono cl-modal-meta">${fmtDims(p.orig_width, p.orig_height)} master · ${p.merged ? 'stitched' : `page ${p.page}`}</span></h2>
        </div>
        <button type="button" class="cl-icon-btn cl-modal-close" data-action="crop-close" aria-label="Close crop editor" data-testid="crop-close">${icon('x', 20)}</button>
      </header>
      <div class="cl-crop-body">
        <div class="cl-crop-stage" id="cl-crop-stage">
          <div class="cl-crop-canvas" id="cl-crop-canvas">
            <img id="cl-crop-img" src="${fullPreviewUrl(p.id, c.rotation)}" alt="Full artwork of panel ${pad2(p.id)} for cropping" draggable="false" width="${rw}" height="${rh}">
            <div class="cl-crop-box" id="cl-crop-box" tabindex="0" role="application" aria-label="Crop rectangle for panel ${pad2(p.id)}. Use arrow keys to move it; hold Shift for larger steps. Adjust width and height with the crop fields.">
              <span class="cl-crop-grid" aria-hidden="true"></span>
              ${['nw', 'n', 'ne', 'e', 'se', 's', 'sw', 'w'].map((h) => `<span class="cl-handle cl-handle-${h}" data-handle="${h}" aria-hidden="true"></span>`).join('')}
            </div>
            <div class="cl-crop-loading" id="cl-crop-loading"><span class="cl-spinner"></span><span class="cl-mono">Loading full artwork…</span></div>
          </div>
        </div>
        <aside class="cl-crop-side">
          <div class="cl-crop-group">
            <p class="cl-kicker">Rotate</p>
            <div class="cl-crop-rotate">
              <button type="button" class="cl-btn cl-btn-small cl-btn-card" data-action="crop-rotate" data-dir="-1" data-testid="crop-rotate-left">${icon('rotateCcw', 16)} <span>Left 90°</span></button>
              <button type="button" class="cl-btn cl-btn-small cl-btn-card" data-action="crop-rotate" data-dir="1" data-testid="crop-rotate-right"><span>Right 90°</span> ${icon('rotateCw', 16)}</button>
            </div>
            <p class="cl-hint">Rotation saves right away. The crop box follows the artwork.</p>
          </div>
          <div class="cl-crop-group">
            <p class="cl-kicker">Crop box <span class="cl-kicker-note">% of full frame</span></p>
            <div class="cl-crop-nums">
              ${['x', 'y', 'w', 'h'].map((f) => `<label class="cl-num-field" for="cl-crop-${f}"><span>${f === 'w' ? 'Width' : f === 'h' ? 'Height' : f.toUpperCase()}</span><div class="cl-num-input-wrap"><input id="cl-crop-${f}" name="crop-${f}" data-crop-field="${f}" data-testid="crop-${f}" type="number" inputmode="decimal" min="0" max="100" step="0.5" autocomplete="off" spellcheck="false"><span>%</span></div></label>`).join('')}
            </div>
            <p class="cl-hint">Drag inside the frame to move it, or pull a handle to resize. Focus the frame and use arrow keys (Shift = 5%).</p>
          </div>
          <div class="cl-crop-readout">
            <span class="cl-mono">Output size</span>
            <strong class="cl-mono" id="cl-crop-out-dims">…</strong>
          </div>
          <div class="cl-crop-actions">
            <button type="button" class="cl-btn cl-btn-small cl-btn-ghost" data-action="crop-reset" id="cl-crop-reset" data-testid="crop-reset">${icon('refresh', 15)} <span>Reset crop</span></button>
            <button type="button" class="cl-btn cl-btn-small cl-btn-ghost cl-crop-restore" data-action="crop-restore" id="cl-crop-restore" data-testid="crop-restore" hidden>${icon('undo', 15)} <span>Restore original</span></button>
          </div>
          <div class="cl-crop-footer">
            <button type="button" class="cl-btn cl-btn-secondary" data-action="crop-close">Cancel</button>
            <button type="button" class="cl-btn cl-btn-primary" data-action="crop-apply" id="cl-crop-apply" data-testid="crop-apply">${icon('check', 18)} <span>Apply crop</span></button>
          </div>
        </aside>
      </div>
    </div>
  </div>`;
}

function initCropModal() {
  const img = overlayEl.querySelector('#cl-crop-img');
  const canvas = overlayEl.querySelector('#cl-crop-canvas');
  const loading = overlayEl.querySelector('#cl-crop-loading');
  const box = overlayEl.querySelector('#cl-crop-box');
  if (!img || !canvas || !box) return;
  canvas.classList.remove('is-ready');
  img.onload = () => {
    if (!state.crop) return;
    state.crop.imgReady = true;
    canvas.classList.add('is-ready');
    if (loading) loading.hidden = true;
    fitCropCanvas();
    updateCropUI();
  };
  img.onerror = () => {
    if (loading) loading.innerHTML = `<span class="cl-mono">Couldn’t load the full artwork. Close and try again.</span>`;
    showToast('Couldn’t load the full artwork preview. Close the editor and try again.', { type: 'error' });
  };
  if (img.complete && img.naturalWidth > 0) img.onload();
}

function openCrop(panelId) {
  if (state.view !== 'review') return;
  const p = getPanel(panelId);
  if (!p || p.deleted || state.filter !== 'kept') return;
  if (state.crop) return;
  const active = activeEl();
  state.crop = {
    panelId: p.id,
    crop: { ...p.crop },
    rotation: p.rotation % 360,
    opener: active && active.closest ? active.closest('[data-action="crop"]') : null,
    savedScroll: root.scrollTop,
    imgReady: false,
    saving: false,
    removing: false,
    drag: null,
    openedAt: Date.now(),
  };
  root.classList.add('cl-modal-open');
  viewEl.inert = true;
  overlayEl.innerHTML = cropHTML(p);
  initCropModal();
  updateCropUI();
  analyticsTrack('panel_editor_opened', { panel_id: p.id, was_edited: !!p.edited });
  window.setTimeout(() => {
    const boxEl = overlayEl.querySelector('#cl-crop-box');
    if (boxEl) boxEl.focus({ preventScroll: true });
  }, 30);
}

function closeCrop(opts = {}) {
  if (!state.crop) return;
  const c = state.crop;
  state.crop = null;
  overlayEl.innerHTML = '';
  root.classList.remove('cl-modal-open');
  if (viewEl) viewEl.inert = false;
  if (typeof c.savedScroll === 'number' && state.view === 'review') root.scrollTop = c.savedScroll;
  if (!opts.silent && opts.restoreFocus !== false) {
    const p = getPanel(c.panelId);
    if (p && state.view === 'review') {
      const btn = root.querySelector(`.cl-card[data-panel-id="${p.id}"] [data-action="crop"]`);
      if (btn) { try { btn.focus({ preventScroll: true }); return; } catch (_e) { /* ignore */ } }
    }
    if (c.opener && c.opener.isConnected) { try { c.opener.focus({ preventScroll: true }); } catch (_e) { /* ignore */ } }
  }
}

function fitCropCanvas() {
  if (!state.crop) return;
  const stage = overlayEl.querySelector('#cl-crop-stage');
  const canvas = overlayEl.querySelector('#cl-crop-canvas');
  const img = overlayEl.querySelector('#cl-crop-img');
  if (!stage || !canvas || !img) return;
  const sw = stage.clientWidth - 32;
  const sh = stage.clientHeight - 32;
  if (sw <= 10 || sh <= 10) return;
  const nw = (img.naturalWidth || 800);
  const nh = (img.naturalHeight || 1000);
  const scale = Math.min(sw / nw, sh / nh);
  const w = Math.max(40, Math.floor(nw * scale));
  const h = Math.max(40, Math.floor(nh * scale));
  canvas.style.width = `${w}px`;
  canvas.style.height = `${h}px`;
}

function cropOverlay() {
  return overlayEl.querySelector('#cl-crop-box');
}

function updateCropUI() {
  if (!state.crop) return;
  const c = state.crop;
  const p = getPanel(c.panelId);
  if (!p) return;
  const box = cropOverlay();
  if (box) {
    box.style.left = `${(c.crop.x * 100).toFixed(3)}%`;
    box.style.top = `${(c.crop.y * 100).toFixed(3)}%`;
    box.style.width = `${(c.crop.w * 100).toFixed(3)}%`;
    box.style.height = `${(c.crop.h * 100).toFixed(3)}%`;
  }
  for (const f of ['x', 'y', 'w', 'h']) {
    const inp = overlayEl.querySelector(`[data-crop-field="${f}"]`);
    if (inp && activeEl() !== inp) inp.value = round4(c.crop[f] * 100).toFixed(2).replace(/\.?0+$/, '');
  }
  const dims = overlayEl.querySelector('#cl-crop-out-dims');
  if (dims) {
    const [rw, rh] = rotatedDims(p, c.rotation);
    dims.textContent = `${fmtDims(Math.max(1, Math.round(rw * c.crop.w)), Math.max(1, Math.round(rh * c.crop.h)))} px · q95`;
  }
  const resetBtn = overlayEl.querySelector('#cl-crop-reset');
  const isFull = Math.abs(c.crop.x) < 1e-4 && Math.abs(c.crop.y) < 1e-4 && Math.abs(c.crop.w - 1) < 1e-4 && Math.abs(c.crop.h - 1) < 1e-4;
  if (resetBtn) resetBtn.disabled = isFull;
  const restoreBtn = overlayEl.querySelector('#cl-crop-restore');
  if (restoreBtn) restoreBtn.hidden = !(p.edited || p.rotation % 360 !== 0 || !isFull);
}

function setCropField(field, raw) {
  if (!state.crop) return;
  const num = parseFloat(String(raw).replace(',', '.'));
  if (!Number.isFinite(num)) { updateCropUI(); return; }
  const v = clamp(num / 100, 0, 1);
  const c = state.crop.crop;
  if (field === 'x') c.x = clamp(v, 0, 1 - c.w);
  else if (field === 'y') c.y = clamp(v, 0, 1 - c.h);
  else if (field === 'w') c.w = clamp(v, CROP_MIN, 1 - c.x);
  else if (field === 'h') c.h = clamp(v, CROP_MIN, 1 - c.y);
  c.x = round4(c.x); c.y = round4(c.y); c.w = round4(c.w); c.h = round4(c.h);
  updateCropUI();
}

function startCropDrag(e) {
  if (!state.crop || state.crop.saving || !state.crop.imgReady) return;
  if (e.button !== undefined && e.button !== 0 && e.pointerType === 'mouse') return;
  const handle = e.target.closest ? e.target.closest('[data-handle]') : null;
  const box = e.target.closest ? e.target.closest('#cl-crop-box') : null;
  if (!box) return;
  if (e.target.closest && e.target.closest('.cl-handle') && !handle) return;
  const canvas = overlayEl.querySelector('#cl-crop-canvas');
  if (!canvas) return;
  const rect = canvas.getBoundingClientRect();
  if (rect.width < 10 || rect.height < 10) return;
  const mode = handle ? handle.dataset.handle : 'move';
  state.crop.drag = {
    mode, pointerId: e.pointerId,
    startX: e.clientX, startY: e.clientY,
    rectW: rect.width, rectH: rect.height,
    start: { ...state.crop.crop },
  };
  try { box.setPointerCapture(e.pointerId); } catch (_e) { /* ignore */ }
  e.preventDefault();
  box.classList.add('is-dragging');
}

function moveCropDrag(e) {
  const c = state.crop;
  if (!c || !c.drag || c.drag.pointerId !== e.pointerId) return;
  const d = c.drag;
  const dx = (e.clientX - d.startX) / d.rectW;
  const dy = (e.clientY - d.startY) / d.rectH;
  const s = d.start;
  let { x, y, w, h } = s;
  const mode = d.mode;
  if (mode === 'move') {
    x = clamp(s.x + dx, 0, 1 - s.w);
    y = clamp(s.y + dy, 0, 1 - s.h);
  } else {
    if (mode.includes('w')) {
      const right = s.x + s.w;
      x = clamp(s.x + dx, 0, right - CROP_MIN);
      w = right - x;
    }
    if (mode.includes('e')) {
      w = clamp(s.w + dx, CROP_MIN, 1 - s.x);
    }
    if (mode.includes('n')) {
      const bottom = s.y + s.h;
      y = clamp(s.y + dy, 0, bottom - CROP_MIN);
      h = bottom - y;
    }
    if (mode.includes('s')) {
      h = clamp(s.h + dy, CROP_MIN, 1 - s.y);
    }
  }
  c.crop = { x: round4(clamp(x, 0, 1)), y: round4(clamp(y, 0, 1)), w: round4(clamp(w, CROP_MIN, 1)), h: round4(clamp(h, CROP_MIN, 1)) };
  updateCropUI();
  e.preventDefault();
}

function endCropDrag(e) {
  const c = state.crop;
  if (!c || !c.drag) return;
  if (e && e.pointerId !== undefined && c.drag.pointerId !== e.pointerId) return;
  const box = cropOverlay();
  c.drag = null;
  if (box) {
    box.classList.remove('is-dragging');
    if (e && e.pointerId !== undefined) { try { box.releasePointerCapture(e.pointerId); } catch (_err) { /* ignore */ } }
  }
}

function nudgeCropBox(e) {
  if (!state.crop || state.crop.saving || !state.crop.imgReady) return;
  if (!(e.target && e.target.id === 'cl-crop-box')) return;
  const step = e.shiftKey ? 0.05 : 0.01;
  const c = state.crop.crop;
  let handled = true;
  if (e.key === 'ArrowLeft') c.x = round4(clamp(c.x - step, 0, 1 - c.w));
  else if (e.key === 'ArrowRight') c.x = round4(clamp(c.x + step, 0, 1 - c.w));
  else if (e.key === 'ArrowUp') c.y = round4(clamp(c.y - step, 0, 1 - c.h));
  else if (e.key === 'ArrowDown') c.y = round4(clamp(c.y + step, 0, 1 - c.h));
  else handled = false;
  if (handled) { e.preventDefault(); updateCropUI(); }
}

function setCropSaving(flag) {
  if (!state.crop) return;
  state.crop.saving = flag;
  const btn = overlayEl.querySelector('#cl-crop-apply');
  if (btn) {
    btn.disabled = flag;
    btn.classList.toggle('is-busy', flag);
    btn.innerHTML = flag ? `<span class="cl-spinner cl-spinner-xs" aria-hidden="true"></span> <span>Saving…</span>` : `${icon('check', 18)} <span>Apply crop</span>`;
  }
  overlayEl.querySelectorAll('[data-action="crop-rotate"], [data-action="crop-reset"], [data-action="crop-restore"], [data-action="crop-close"], [data-crop-field]').forEach((el) => { el.disabled = flag; });
  const box = cropOverlay();
  if (box) box.style.pointerEvents = flag ? 'none' : '';
}

function reloadCropImage() {
  const img = overlayEl.querySelector('#cl-crop-img');
  const canvas = overlayEl.querySelector('#cl-crop-canvas');
  const loading = overlayEl.querySelector('#cl-crop-loading');
  if (!img || !state.crop) return;
  state.crop.imgReady = false;
  if (canvas) canvas.classList.remove('is-ready');
  if (loading) { loading.hidden = false; loading.innerHTML = `<span class="cl-spinner"></span><span class="cl-mono">Loading full artwork…</span>`; }
  img.src = fullPreviewUrl(state.crop.panelId, state.crop.rotation);
  if (img.complete && img.naturalWidth > 0) {
    // Cached image may not fire onload again in some engines; force through handler.
    state.crop.imgReady = true;
    if (canvas) canvas.classList.add('is-ready');
    if (loading) loading.hidden = true;
    fitCropCanvas();
  }
  updateCropUI();
}

async function cropRotate(dir) {
  const c = state.crop;
  if (!c || c.saving) return;
  const panel = getPanel(c.panelId);
  if (!panel) return;
  const delta = dir > 0 ? 90 : 270;
  const newRot = (c.rotation + delta) % 360;
  const newCrop = transformCrop(c.crop, delta);
  setCropSaving(true);
  try {
    const res = await apiPatch(panel.id, { rotation: newRot, crop: newCrop });
    applyPanelResult(res);
    analyticsTrack('panel_rotated', { panel_id: panel.id, direction: dir > 0 ? 'right' : 'left' });
    if (!state.crop) return;
    c.rotation = newRot;
    c.crop = { ...newCrop };
    syncCardInDom(res.panel);
    updateReviewChrome();
    setCropSaving(false);
    reloadCropImage();
    updateCropUI();
    updateCropModalMeta(res.panel);
  } catch (err) {
    setCropSaving(false);
    if (err.expired) { closeCrop({ restoreFocus: false, silent: true }); handleExpired(err.message); return; }
    showToast(err.message || 'Could not rotate the panel. Try again.', { type: 'error' });
  }
}

function updateCropModalMeta(panel) {
  const title = overlayEl.querySelector('#cl-crop-title');
  if (title) title.innerHTML = `Panel ${pad2(panel.id)} <span class="cl-mono cl-modal-meta">${fmtDims(panel.orig_width, panel.orig_height)} master · ${panel.merged ? 'stitched' : `page ${panel.page}`}</span>`;
}

async function cropRestoreOriginal() {
  const c = state.crop;
  if (!c || c.saving) return;
  const panel = getPanel(c.panelId);
  if (!panel) return;
  setCropSaving(true);
  try {
    const res = await apiPatch(panel.id, { rotation: 0, crop: { x: 0, y: 0, w: 1, h: 1 } });
    applyPanelResult(res);
    analyticsTrack('panel_restored_original', { panel_id: panel.id });
    if (!state.crop) return;
    c.rotation = 0;
    c.crop = { x: 0, y: 0, w: 1, h: 1 };
    syncCardInDom(res.panel);
    updateReviewChrome();
    setCropSaving(false);
    reloadCropImage();
    updateCropUI();
    updateCropModalMeta(res.panel);
    showToast(`Panel ${pad2(panel.id)} restored to the original crop.`, { type: 'success', duration: 3000 });
  } catch (err) {
    setCropSaving(false);
    if (err.expired) { closeCrop({ restoreFocus: false, silent: true }); handleExpired(err.message); return; }
    showToast(err.message || 'Could not restore the original panel.', { type: 'error' });
  }
}

function cropReset() {
  const c = state.crop;
  if (!c || c.saving) return;
  c.crop = { x: 0, y: 0, w: 1, h: 1 };
  updateCropUI();
  const box = cropOverlay();
  if (box) box.focus({ preventScroll: true });
}

async function cropApply() {
  const c = state.crop;
  if (!c || c.saving) return;
  const panel = getPanel(c.panelId);
  if (!panel) return;
  const unchanged = ['x', 'y', 'w', 'h'].every((k) => Math.abs(c.crop[k] - panel.crop[k]) < 1e-5);
  if (unchanged) { closeCrop(); return; }
  setCropSaving(true);
  try {
    const res = await apiPatch(panel.id, { crop: { ...c.crop } });
    applyPanelResult(res);
    analyticsTrack('panel_cropped', {
      panel_id: panel.id,
      crop_area_pct: Math.round(c.crop.w * c.crop.h * 1000) / 10,
      editor_ms: analyticsElapsed(c.openedAt),
    });
    syncCardInDom(res.panel);
    updateReviewChrome();
    closeCrop({ restoreFocus: true });
    showToast(`Crop applied to panel ${pad2(panel.id)}. Full quality preserved.`, { type: 'success', duration: 3200 });
    announce(`Crop applied to panel ${pad2(panel.id)}.`);
  } catch (err) {
    setCropSaving(false);
    if (err.expired) { closeCrop({ restoreFocus: false, silent: true }); handleExpired(err.message); return; }
    showToast(err.message || 'Could not apply that crop. Try again.', { type: 'error' });
  }
}

/* ------------------------------------------------------------------ */
/* event handling                                                      */
/* ------------------------------------------------------------------ */
/* Self-heal: the Streamlit wrappers around #cl-app must never hold a scroll
   offset (this is what used to shift the app up and leave a blank block below
   after in-page navigation). #cl-app is the only scroll container. */
function resetOuterScroll() {
  try {
    const sels = ['#root', '.stApp', '[data-testid="stAppViewContainer"]', '[data-testid="stMain"]',
      '.stMainBlockContainer', '.block-container', '[data-testid="stElementContainer"]'];
    for (const sel of sels) {
      for (const el of document.querySelectorAll(sel)) {
        if (el.scrollTop) el.scrollTop = 0;
        if (el.scrollLeft) el.scrollLeft = 0;
      }
    }
    if (window.scrollX || window.scrollY) window.scrollTo(0, 0);
  } catch (_e) { /* ignore */ }
}

/* Scroll ONLY #cl-app so a target element lands below the sticky header.
   Never use element.scrollIntoView() here: it also scrolls ancestor elements
   (Streamlit's overflow-hidden shells), which breaks the full-viewport shell. */
function scrollRootToEl(el, opts) {
  if (!el) return;
  resetOuterScroll();
  const mode = (opts && opts.block) || 'start';
  const rootRect = root.getBoundingClientRect();
  const elRect = el.getBoundingClientRect();
  const top = (elRect.top - rootRect.top) + root.scrollTop;
  const viewH = root.clientHeight;
  const header = root.querySelector('.cl-nav, .cl-review-bar');
  let headerH = 0;
  if (header) {
    const pos = getComputedStyle(header).position;
    if (pos === 'sticky' || pos === 'fixed') headerH = header.getBoundingClientRect().height;
  }
  let target;
  if (mode === 'center') {
    target = top - headerH - Math.max(12, (viewH - headerH - elRect.height) / 2);
  } else {
    target = top - headerH - 10;
  }
  const max = Math.max(0, root.scrollHeight - viewH);
  target = Math.max(0, Math.min(max, Math.round(target)));
  root.scrollTo({ top: target, behavior: reducedMotion() ? 'auto' : 'smooth' });
}

function scrollToSel(sel, opts) {
  scrollRootToEl(root.querySelector(sel), opts);
}

function onRootClick(e) {
  // modal backdrop click closes only when clicking the backdrop itself
  if (e.target && e.target.classList && e.target.classList.contains('cl-modal-backdrop')) {
    if (state.crop) closeCrop();
    else if (state.feedback) closeFeedback();
    return;
  }
  // Contact links have no data-action; record the click and let the browser open the mail app.
  const mailLink = e.target && e.target.closest ? e.target.closest('a[href^="mailto:"]') : null;
  if (mailLink) {
    const location = mailLink.closest('.cl-bulk') ? 'bulk_section' : mailLink.closest('.cl-footer') ? 'footer' : 'feedback_dialog';
    analyticsTrack('contact_email_clicked', { location });
  }
  const target = e.target && e.target.closest ? e.target.closest('[data-action]') : null;
  if (!target) return;
  const action = target.dataset.action;
  if (action === 'scroll-top') { e.preventDefault(); root.scrollTo({ top: 0, behavior: reducedMotion() ? 'auto' : 'smooth' }); return; }
  if (action === 'scroll-how') { e.preventDefault(); scrollToSel('#cl-how'); return; }
  if (action === 'scroll-what') { e.preventDefault(); scrollToSel('#cl-what'); return; }
  if (action === 'scroll-bulk') { e.preventDefault(); scrollToSel('#cl-bulk'); return; }
  if (action === 'scroll-limits') { e.preventDefault(); scrollToSel('#cl-what'); return; }
  if (action === 'copy-email') { copyEmail(); return; }
  if (action === 'go-home') { goHome(); return; }
  if (action === 'skip-main') { e.preventDefault(); const m = root.querySelector('#cl-main'); if (m) { m.setAttribute('tabindex', '-1'); m.focus({ preventScroll: true }); } return; }
  if (action === 'focus-upload') {
    scrollToSel('#cl-upload');
    window.setTimeout(() => {
      const dz = root.querySelector('#cl-dropzone');
      if (dz && dz.dataset.action === 'browse') dz.focus({ preventScroll: true });
      else { const q = root.querySelector('.cl-queue-card'); if (q) { q.setAttribute('tabindex', '-1'); q.focus({ preventScroll: true }); } }
    }, reducedMotion() ? 0 : 420);
    return;
  }
  if (action === 'browse') {
    if (state.view !== 'landing') return;
    if (fileInput) { try { fileInput.value = ''; } catch (_e) { /* ignore */ } fileInput.click(); }
    return;
  }
  if (action === 'remove-file') { removeFile(Number(target.dataset.fileId)); return; }
  if (action === 'move-file') { moveFile(Number(target.dataset.fileId), Number(target.dataset.dir)); return; }
  if (action === 'clear-files') { clearFiles(); return; }
  if (action === 'toggle-advanced') {
    state.advancedOpen = !state.advancedOpen;
    const region = root.querySelector('#cl-advanced');
    if (region) region.hidden = !state.advancedOpen;
    target.setAttribute('aria-expanded', String(state.advancedOpen));
    const chev = target.querySelector('.cl-chev');
    if (chev) chev.style.transform = state.advancedOpen ? 'rotate(180deg)' : '';
    return;
  }
  if (action === 'dismiss-file-error') { state.fileError = ''; state.fileNotice = ''; renderLandingStudio(); return; }
  if (action === 'dismiss-landing-error') { state.landingError = ''; renderLandingStudio(); return; }
  if (action === 'dismiss-landing-notice') { state.notice = ''; renderLandingStudio(); return; }
  if (action === 'start') { startUpload(); return; }
  if (action === 'retry-upload') { retryUpload(); return; }
  if (action === 'busy-back') { busyBack(); return; }
  if (action === 'cancel-current') { cancelCurrent(); return; }
  if (action === 'new-upload') { newUpload(); return; }
  if (action === 'filter') { changeFilter(target.dataset.filter); return; }
  if (action === 'crop') { openCrop(Number(target.dataset.id)); return; }
  if (action === 'duplicate') { duplicatePanel(Number(target.dataset.id)); return; }
  if (action === 'delete') { deletePanel(Number(target.dataset.id)); return; }
  if (action === 'restore') { restorePanel(Number(target.dataset.id)); return; }
  if (action === 'restore-all') { restoreAll(); return; }
  if (action === 'feedback-open') { openFeedback({ trigger: 'manual', opener: target }); return; }
  if (action === 'feedback-close') { closeFeedback(); return; }
  if (action === 'feedback-category') { setFeedbackCategory(target.dataset.cat); return; }
  if (action === 'feedback-submit') { submitFeedback(); return; }
  if (action === 'download-zip') { downloadZip(); return; }
  if (action === 'toast-action') {
    const t = state.toast;
    if (t && typeof t.action === 'function') { const fn = t.action; clearToast(); fn(); }
    return;
  }
  if (action === 'toast-close') { clearToast(); return; }
  if (action === 'crop-close') { closeCrop(); return; }
  if (action === 'crop-apply') { cropApply(); return; }
  if (action === 'crop-rotate') { cropRotate(Number(target.dataset.dir)); return; }
  if (action === 'crop-reset') { cropReset(); return; }
  if (action === 'crop-restore') { cropRestoreOriginal(); return; }
}

function onRootChange(e) {
  const t = e.target;
  if (!t) return;
  if (t === fileInput) {
    addFiles(t.files);
    try { fileInput.value = ''; } catch (_e) { /* ignore */ }
    return;
  }
  if (t.matches && t.matches('input[data-option]')) {
    const key = t.dataset.option;
    if (['merge_pages', 'rtl', 'keep_text'].includes(key)) {
      state.options[key] = !!t.checked;
      analyticsTrack('option_changed', { option: key, value: !!t.checked });
      // update the summary text without rebuilding inputs (preserves focus)
      const summary = root.querySelector('.cl-settings-summary');
      if (summary) {
        const o = state.options;
        summary.innerHTML = `${[`Merge ${o.merge_pages ? 'on' : 'off'}`, o.rtl ? 'RTL pages' : 'LTR pages', o.keep_text ? 'Text kept' : 'Text dropped'].join(' · ')} ${icon('chevronDown', 15, 'cl-chev')}`;
        const chev = summary.querySelector('.cl-chev');
        if (chev) chev.style.transform = state.advancedOpen ? 'rotate(180deg)' : '';
      }
    }
    return;
  }
  if (t.matches && t.matches('input[data-crop-field]')) {
    setCropField(t.dataset.cropField, t.value);
    return;
  }
}

function onRootInput(e) {
  const t = e.target;
  if (!t || !state.feedback || t.id !== 'cl-feedback-text') return;
  state.feedback.message = t.value;
  updateFeedbackUI();
}

function onRootKeyDown(e) {
  if (state.crop) {
    if (e.key === 'Escape') { e.preventDefault(); closeCrop(); return; }
    if (e.key === 'Enter' && e.target && e.target.matches && e.target.matches('input[data-crop-field]')) {
      e.preventDefault();
      e.target.blur();
      return;
    }
    nudgeCropBox(e);
  }
}

function onWindowKeyDown(e) {
  if (!state.crop && !state.feedback) return;
  if (e.key === 'Escape') {
    e.preventDefault();
    if (state.crop) closeCrop();
    else closeFeedback();
    return;
  }
  if (e.key === 'Tab') {
    const modal = overlayEl.querySelector('.cl-modal');
    if (!modal) return;
    const current = activeEl();
    const focusables = Array.from(modal.querySelectorAll('button:not([disabled]), input:not([disabled]), textarea:not([disabled]), [tabindex="0"]')).filter((el) => el.offsetParent !== null || el === current);
    if (!focusables.length) { e.preventDefault(); return; }
    const active = current;
    const idx = focusables.indexOf(active);
    if (e.shiftKey) {
      if (idx <= 0) { e.preventDefault(); focusables[focusables.length - 1].focus(); }
    } else if (idx === -1 || idx === focusables.length - 1) {
      e.preventDefault(); focusables[0].focus();
    }
  }
}

function onWindowResize() {
  if (state.crop) fitCropCanvas();
}

function onRootDragStart(e) {
  if (state.view !== 'landing') return;
  const row = e.target.closest ? e.target.closest('.cl-file-row[draggable="true"]') : null;
  if (!row || !e.dataTransfer) return;
  if (!state.files.some((f) => f.id === Number(row.dataset.fileId) && f.kind === 'image')) { e.preventDefault(); return; }
  state.dragFileId = Number(row.dataset.fileId);
  e.dataTransfer.effectAllowed = 'move';
  try { e.dataTransfer.setData('text/plain', String(state.dragFileId)); } catch (_e) { /* ignore */ }
  row.classList.add('is-dragging');
}

function onRootDragOver(e) {
  if (state.view !== 'landing') return;
  const dz = e.target.closest ? e.target.closest('#cl-dropzone') : null;
  if (state.dragFileId) {
    const row = e.target.closest ? e.target.closest('.cl-file-row[draggable="true"]') : null;
    if (row) {
      e.preventDefault();
      if (e.dataTransfer) e.dataTransfer.dropEffect = 'move';
      root.querySelectorAll('.cl-file-row.is-drop-target').forEach((r) => { if (r !== row) r.classList.remove('is-drop-target'); });
      if (Number(row.dataset.fileId) !== state.dragFileId) row.classList.add('is-drop-target');
    }
    return;
  }
  if (dz) {
    const types = e.dataTransfer && e.dataTransfer.types ? Array.from(e.dataTransfer.types) : [];
    if (types.includes('Files')) {
      e.preventDefault();
      if (e.dataTransfer) e.dataTransfer.dropEffect = 'copy';
      dz.classList.add('is-dragover');
    }
  }
}

function onRootDragLeave(e) {
  const dz = e.target.closest ? e.target.closest('#cl-dropzone') : null;
  if (dz && !(e.relatedTarget && dz.contains(e.relatedTarget))) dz.classList.remove('is-dragover');
}

function onRootDrop(e) {
  if (state.view !== 'landing') return;
  if (state.dragFileId) {
    const row = e.target.closest ? e.target.closest('.cl-file-row[draggable="true"]') : null;
    e.preventDefault();
    const dragId = state.dragFileId;
    state.dragFileId = null;
    root.querySelectorAll('.cl-file-row.is-drop-target, .cl-file-row.is-dragging').forEach((r) => r.classList.remove('is-drop-target', 'is-dragging'));
    if (row) reorderByDrag(dragId, Number(row.dataset.fileId));
    return;
  }
  const dz = e.target.closest ? e.target.closest('#cl-dropzone') : null;
  if (dz) {
    e.preventDefault();
    dz.classList.remove('is-dragover');
    if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length) addFiles(e.dataTransfer.files);
  }
}

function onRootDragEnd() {
  state.dragFileId = null;
  root.querySelectorAll('.cl-file-row.is-drop-target, .cl-file-row.is-dragging').forEach((r) => r.classList.remove('is-drop-target', 'is-dragging'));
  root.querySelectorAll('#cl-dropzone.is-dragover').forEach((el) => el.classList.remove('is-dragover'));
}

function onRootScroll() { /* reserved */ }

/* ------------------------------------------------------------------ */
/* init + cleanup                                                      */
/* ------------------------------------------------------------------ */
function applyConfig() {
  const defaults = {
    version: '1.1.0', maxUploadMb: 15, maxUploadBytes: 15 * 1024 * 1024, maxPdfPages: 40,
    maxImages: 10, queueCapacity: 6, ttlMinutes: 45, maxImagePixels: 36_000_000,
  };
  state.cfg = Object.assign(defaults, (compData && compData.config) || {});
}

function init() {
  root = parentEl.querySelector('#cl-app');
  if (!root) return;
  resetOuterScroll();
  viewEl = root.querySelector('#cl-view');
  overlayEl = root.querySelector('#cl-overlay');
  toastEl = root.querySelector('#cl-toasts');
  liveEl = root.querySelector('#cl-live');
  fileInput = root.querySelector('#cl-file-input');

  applyConfig();
  applyInternalParam();
  state.options = { merge_pages: true, rtl: false, keep_text: false };
  state.files = [];
  state.fileError = '';
  state.fileNotice = '';
  state.notice = '';
  state.landingError = '';
  state.crop = null;
  state.pending = new Set();
  state.toast = null;

  root.onclick = onRootClick;
  root.onchange = onRootChange;
  root.oninput = onRootInput;
  root.onkeydown = onRootKeyDown;
  root.ondragstart = onRootDragStart;
  root.ondragover = onRootDragOver;
  root.ondragleave = onRootDragLeave;
  root.ondrop = onRootDrop;
  root.ondragend = onRootDragEnd;
  root.onpointerdown = startCropDrag;
  root.onpointermove = moveCropDrag;
  root.onpointerup = endCropDrag;
  root.onpointercancel = endCropDrag;
  root.onscroll = onRootScroll;

  window.addEventListener('keydown', onWindowKeyDown);
  window.addEventListener('resize', onWindowResize);
  const ro = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(() => { if (state.crop) fitCropCanvas(); }) : null;
  if (ro) { ro.observe(root); cleanupFns.push(() => ro.disconnect()); }

  const urlJob = readUrlJob();
  startAnalytics();
  analyticsTrack('app_opened', Object.assign({ entry: urlJob ? 'resume' : 'landing' }, analyticsEntryProps()));
  if (urlJob) {
    resumeJob(urlJob.job, urlJob.token);
  } else {
    renderLanding();
  }
}

function cleanup() {
  stopAllTimers();
  clearToast();
  if (state.crop) {
    state.crop = null;
    root.classList.remove('cl-modal-open');
    if (viewEl) viewEl.inert = false;
  }
  window.removeEventListener('keydown', onWindowKeyDown);
  window.removeEventListener('resize', onWindowResize);
  for (const fn of cleanupFns) { try { fn(); } catch (_e) { /* ignore */ } }
  cleanupFns = [];
  revokeFileUrls();
  if (overlayEl) overlayEl.innerHTML = '';
  if (root) {
    root.onclick = null; root.onchange = null; root.oninput = null; root.onkeydown = null;
    root.ondragstart = null; root.ondragover = null; root.ondragleave = null; root.ondrop = null; root.ondragend = null;
    root.onpointerdown = null; root.onpointermove = null; root.onpointerup = null; root.onpointercancel = null;
    root.onscroll = null;
  }
}

export default function (component) {
  const { data, parentElement } = component || {};
  if (!parentElement) return undefined;
  parentEl = parentElement;
  compData = data || {};
  // Streamlit re-runs the default export whenever data/theme changes. If the
  // previous mount is still live, keep the active session (upload, poll, crop
  // editor) untouched and only refresh configuration.
  if (parentElement.__panelcutCleanup && root && root.isConnected && parentElement.contains(root)) {
    applyConfig();
    return parentElement.__panelcutCleanup;
  }
  if (parentElement.__panelcutCleanup) {
    try { parentElement.__panelcutCleanup(); } catch (_e) { /* ignore */ }
  }
  init();
  const myCleanup = () => {
    cleanup();
    if (parentElement.__panelcutCleanup === myCleanup) delete parentElement.__panelcutCleanup;
  };
  parentElement.__panelcutCleanup = myCleanup;
  return myCleanup;
}
