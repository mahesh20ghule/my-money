/* My Money — app logic (vanilla JS, no build step).
   All financial data lives in ONE Google Sheet named "Finance Tracker" in your Drive.
   The device only keeps an encrypted copy (see "Saved copy" in the README); the Google token lives in memory. */
'use strict';

/* Your own values (Google client ID, your emails, Picker key) live in public/config.js, which is NOT in Git.
   Copy public/config.example.js to public/config.js and fill it in. See README "Setup". */
const MY = window.MM_CONFIG || {};
const CONFIG = {
  CLIENT_ID: String(MY.CLIENT_ID || ''),
  OWNER_EMAILS: (Array.isArray(MY.OWNER_EMAILS) ? MY.OWNER_EMAILS : []).map(e => String(e).trim().toLowerCase()).filter(Boolean),
  // The only account allowed to CREATE the sheet. Other accounts use this account's sheet (shared with them).
  PRIMARY_EMAIL: String(MY.PRIMARY_EMAIL || (MY.OWNER_EMAILS || [])[0] || '').trim().toLowerCase(),
  // Google Picker: lets your other account open the shared sheet once. See README "Second account".
  PICKER_API_KEY: String(MY.PICKER_API_KEY || ''),
  APP_ID: String(MY.APP_ID || String(MY.CLIENT_ID || '').split('-')[0]), // Google Cloud project number (first part of CLIENT_ID)
  FILE_NAME: 'Finance Tracker',
  SCOPES: 'openid email https://www.googleapis.com/auth/drive.file',
  LOCK_IDLE_MIN: 5,      // default auto-lock after inactivity (changeable in Settings, per device)
  LOCK_HIDDEN_SEC: 60,   // lock if the app stays in the background longer than this
  VERSION: '2.6.3',
};

const SHEETS = 'https://sheets.googleapis.com/v4/spreadsheets';
const DRIVE = 'https://www.googleapis.com/drive/v3/files';
const USERINFO = 'https://www.googleapis.com/oauth2/v3/userinfo';
const DRIVE_SCOPE = 'https://www.googleapis.com/auth/drive.file';

/* Columns each tab must have. Existing columns are kept; missing ones are added at the end.
   Every data tab gets an ID column so edits/deletes always hit the right row. */
const SCHEMA = {
  Income: ['Date', 'Amount', 'Type', 'Note', 'ID'],
  Expenses: ['Date', 'Amount', 'Category', 'Note', 'ID'],
  Savings: ['Date', 'Amount', 'Note', 'ID'],
  Goals: ['Name', 'Target', 'Saved', 'ID'],
  Lent: ['Date', 'Name', 'Amount', 'Repaid', 'Note', 'ID'],
  Repayments: ['Date', 'LentID', 'Name', 'Amount', 'Note', 'IncomeID', 'ID'],
  Borrowed: ['Date', 'Name', 'Amount', 'Repaid', 'Note', 'ID'],
  Paybacks: ['Date', 'BorrowedID', 'Name', 'Amount', 'Note', 'ExpenseID', 'ID'],
  Settings: ['Key', 'Value'],
};
const DEFAULT_SETTINGS = {
  expenseCategories: ['Food', 'Groceries', 'Transport', 'Bills', 'Rent', 'Shopping', 'Health', 'Entertainment', 'Other'],
  incomeTypes: ['Salary', 'Money back', 'Freelance', 'Interest', 'Gift', 'Other'],
};
const THEMES = [
  ['system', 'Auto'], ['light', 'Light'], ['sand', 'Sand'], ['mint', 'Mint'],
  ['sky', 'Sky'], ['dusk', 'Dusk'], ['dark', 'Dark'],
];
const VIEWS = {
  home: { title: 'Overview', fab: 'Expenses' },
  spent: { title: 'Spent', fab: 'Expenses' },
  income: { title: 'Income', fab: 'Income' },
  saved: { title: 'Saved', fab: 'Savings' },
  lent: { title: 'Loans', fab: 'Lent' },
  reports: { title: 'Reports' },
  search: { title: 'Search' },
  settings: { title: 'Settings' },
};
const FORM_TYPES = [['Expenses', 'Spent'], ['Income', 'Income'], ['Savings', 'Saved'], ['Lent', 'Lent'], ['Borrowed', 'Borrowed']];

/* Both kinds of loan work the same way; only the tabs and words differ. */
const LOANS = {
  lent: {
    tab: 'Lent', pay: 'Repayments', fk: 'LentID', link: 'Income', linkCol: 'IncomeID', cls: 'c-lend',
    owesLabel: 'owes you', heroLabel: 'Others still owe you', payVerb: 'Got money back', payTitle: n => `${n} paid back`,
    who: 'Who borrowed?', addTitle: ['Lend money', 'Edit loan'], payHist: 'Money you got back',
    linkLabel: 'Also add it to Income as “Money back”', linkDefault: true,
  },
  borrowed: {
    tab: 'Borrowed', pay: 'Paybacks', fk: 'BorrowedID', link: 'Expenses', linkCol: 'ExpenseID', cls: 'c-borrow',
    owesLabel: 'you owe', heroLabel: 'You still owe others', payVerb: 'I paid back', payTitle: n => `Paid back to ${n}`,
    who: 'Borrowed from?', addTitle: ['Borrow money', 'Edit borrowing'], payHist: 'Money you paid back',
    linkLabel: 'Also add it to Spent as “Loan repayment”', linkDefault: false,
  },
};

/* ---------- Small helpers ---------- */
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const h = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const enc = encodeURIComponent;
const pad = n => String(n).padStart(2, '0');
const toISO = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const today = () => toISO(new Date());
const thisMonth = () => today().slice(0, 7);
const addDays = (iso, n) => { const d = new Date(iso + 'T00:00'); d.setDate(d.getDate() + n); return toISO(d); };
const addMonths = (ym, n) => { const [y, m] = ym.split('-').map(Number); const d = new Date(y, m - 1 + n, 1); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}`; };
const monthName = (ym, short) => new Date(ym + '-01T00:00').toLocaleDateString('en-IN', short ? { month: 'short' } : { month: 'long', year: 'numeric' });
const fmtDate = iso => iso ? new Date(iso + 'T00:00').toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }) : 'No date';
const fmtDay = iso => {
  if (!iso) return 'No date';
  if (iso === today()) return 'Today';
  if (iso === addDays(today(), -1)) return 'Yesterday';
  return new Date(iso + 'T00:00').toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short' });
};
const money = n => (n < 0 ? '−₹' : '₹') + (Math.round(Math.abs(+n || 0) * 100) / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 });
const compact = n => {
  const a = Math.abs(n), s = n < 0 ? '−' : '';
  if (a >= 1e7) return `${s}₹${+(a / 1e7).toFixed(1)}Cr`;
  if (a >= 1e5) return `${s}₹${+(a / 1e5).toFixed(1)}L`;
  if (a >= 1e3) return `${s}₹${+(a / 1e3).toFixed(1)}k`;
  return `${s}₹${Math.round(a)}`;
};
const sum = (arr, f) => arr.reduce((s, x) => s + (+f(x) || 0), 0);
const num = v => typeof v === 'number' ? v : (parseFloat(String(v ?? '').replace(/[,₹\s]/g, '')) || 0);
const clean = v => String(v ?? '').replace(/[\u0000-\u001F\u007F]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 200);
const uid = () => Array.from(crypto.getRandomValues(new Uint8Array(10)), b => (b % 36).toString(36)).join('');
const colLetter = n => { let s = ''; while (n > 0) { const m = (n - 1) % 26; s = String.fromCharCode(65 + m) + s; n = Math.floor((n - 1) / 26); } return s; };
const rng = (tab, a1) => `'${tab.replace(/'/g, "''")}'!${a1}`;
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
const initial = s => (String(s || '?').trim()[0] || '?').toUpperCase();

/* "30+20-5" -> 45. Only digits, dots, + and - are accepted. */
function parseAmount(v) {
  const s = String(v ?? '').replace(/[,\s₹]/g, '');
  if (!/^[+-]?(\d+\.?\d*|\.\d+)([+-](\d+\.?\d*|\.\d+))*$/.test(s)) return NaN;
  return Math.round(s.match(/[+-]?(\d+\.?\d*|\.\d+)/g).reduce((a, x) => a + parseFloat(x), 0) * 100) / 100;
}

/* Dates are stored as YYYY-MM-DD text. Also accept sheet serial numbers and DD/MM/YYYY typed by hand. */
function normDate(v) {
  if (v === '' || v == null) return '';
  if (typeof v === 'number') return new Date(Date.UTC(1899, 11, 30) + Math.round(v * 86400000)).toISOString().slice(0, 10);
  const s = String(v).trim();
  if (/^\d{4}-\d{2}-\d{2}$/.test(s)) return s;
  const m = s.match(/^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})$/);
  if (m) return `${m[3]}-${pad(m[2])}-${pad(m[1])}`;
  const d = new Date(s);
  return isNaN(d) ? '' : toISO(d);
}

const store = {
  get(k) { try { return localStorage.getItem(k); } catch { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch { /* storage blocked */ } },
  del(k) { try { localStorage.removeItem(k); } catch { /* storage blocked */ } },
};

class Silent extends Error { constructor(m) { super(m); this.silent = true; } }
class Stale extends Error { constructor() { super('stale'); this.stale = true; } }

const ICON = p => `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true">${p}</svg>`;
const I = {
  left: ICON('<path d="M15 6l-6 6 6 6"/>'),
  right: ICON('<path d="M9 6l6 6-6 6"/>'),
  x: ICON('<path d="M6 6l12 12M18 6L6 18"/>'),
  lock: ICON('<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 018 0v3"/>'),
  trash: ICON('<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>'),
  ext: ICON('<path d="M14 4h6v6"/><path d="M20 4l-9 9"/><path d="M18 14v5a1 1 0 01-1 1H5a1 1 0 01-1-1V7a1 1 0 011-1h5"/>'),
  refresh: ICON('<path d="M20 11a8 8 0 10-2.3 5.7"/><path d="M20 4v7h-7"/>'),
  plus: ICON('<path d="M12 5v14M5 12h14"/>'),
  back: ICON('<path d="M9 14l-5-5 5-5"/><path d="M4 9h10a6 6 0 010 12h-2"/>'),
  edit: ICON('<path d="M4 20h4L19 9l-4-4L4 16z"/>'),
  receipt: ICON('<path d="M6 3h12v18l-3-2-3 2-3-2-3 2z"/><path d="M9 8h6M9 12h6"/>'),
  coins: ICON('<ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v6c0 1.7 3.1 3 7 3s7-1.3 7-3V6"/><path d="M5 12v6c0 1.7 3.1 3 7 3s7-1.3 7-3v-6"/>'),
  users: ICON('<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.8-3.5 3.4-5.5 6.5-5.5s5.7 2 6.5 5.5"/><path d="M16 4.5a3.5 3.5 0 010 7"/><path d="M18 14.7c1.9.7 3.1 2.6 3.5 5.3"/>'),
  search: ICON('<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>'),
  target: ICON('<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r="1"/>'),
  check: ICON('<path d="M5 12.5l4.5 4.5L19 7.5"/>'),
  download: ICON('<path d="M12 4v11"/><path d="M7 10l5 5 5-5"/><path d="M4 20h16"/>'),
  sheet: ICON('<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M4 9h16M4 15h16M10 3v18"/>'),
  file: ICON('<path d="M14 3H6a1 1 0 00-1 1v16a1 1 0 001 1h12a1 1 0 001-1V8z"/><path d="M14 3v5h5"/><path d="M9 13h6M9 17h6"/>'),
  print: ICON('<path d="M6 9V3h12v6"/><rect x="3" y="9" width="18" height="8" rx="2"/><path d="M6 14h12v7H6z"/>'),
  out: ICON('<path d="M7 17L17 7"/><path d="M9 7h8v8"/>'),
  in: ICON('<path d="M17 7L7 17"/><path d="M15 17H7V9"/>'),
  handOut: ICON('<path d="M3 12h4l3 3h4a2 2 0 000-4h-3"/><path d="M7 12v7H3"/><path d="M14 4l3 3-3 3"/><path d="M11 7h6"/>'),
  handIn: ICON('<path d="M3 12h4l3 3h4a2 2 0 000-4h-3"/><path d="M7 12v7H3"/><path d="M14 4l-3 3 3 3"/><path d="M17 7h-6"/>'),
};

/* Category / type icons. Unknown names fall back to their first letter. */
const CAT_ICON = {
  food: '<path d="M7 3v8a2 2 0 002 2v8"/><path d="M5 3v6M9 3v6"/><path d="M16 21V3c-2 1.5-3 4-3 7h3"/>',
  groceries: '<path d="M4 7h16l-1.5 9a2 2 0 01-2 1.7H7.5a2 2 0 01-2-1.7z"/><path d="M9 7l3-4 3 4"/>',
  transport: '<rect x="4" y="4" width="16" height="13" rx="3"/><path d="M4 11h16"/><path d="M7 20v-3M17 20v-3"/><circle cx="8" cy="14" r=".5"/><circle cx="16" cy="14" r=".5"/>',
  fuel: '<path d="M5 21V5a2 2 0 012-2h6a2 2 0 012 2v16"/><path d="M4 21h12"/><path d="M5 10h10"/><path d="M15 8l3 3v6a1.5 1.5 0 003 0V9l-3-3"/>',
  bills: '<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',
  rent: '<path d="M3 11l9-7 9 7"/><path d="M5 10v10h14V10"/><path d="M10 20v-5h4v5"/>',
  shopping: '<path d="M6 7h12l1 14H5z"/><path d="M9 10V6a3 3 0 016 0v4"/>',
  health: '<path d="M12 20s-7-4.4-7-10a4 4 0 017-2.6A4 4 0 0119 10c0 5.6-7 10-7 10z"/><path d="M9 11h6M12 8v6"/>',
  entertainment: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M10 9l5 3-5 3z"/>',
  education: '<path d="M2 9l10-5 10 5-10 5z"/><path d="M6 11v5c3 2 9 2 12 0v-5"/>',
  travel: '<path d="M10.5 13.5L3 11l1.5-1.5 8 1 4-4.5a2 2 0 013 3l-4.5 4 1 8L15 22.5 12.5 15z"/>',
  phone: '<rect x="7" y="2" width="10" height="20" rx="2"/><path d="M11 18h2"/>',
  other: '<circle cx="6" cy="12" r="1.3"/><circle cx="12" cy="12" r="1.3"/><circle cx="18" cy="12" r="1.3"/>',
  salary: '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M9 7V5a2 2 0 012-2h2a2 2 0 012 2v2"/><path d="M3 13h18"/>',
  'money back': '<path d="M9 14l-5-5 5-5"/><path d="M4 9h10a6 6 0 010 12h-2"/>',
  freelance: '<rect x="3" y="5" width="18" height="11" rx="2"/><path d="M2 20h20"/>',
  interest: '<path d="M19 5L5 19"/><circle cx="7" cy="7" r="2.5"/><circle cx="17" cy="17" r="2.5"/>',
  gift: '<rect x="3" y="8" width="18" height="5" rx="1"/><path d="M5 13v8h14v-8M12 8v13"/><path d="M12 8c-2-4-6-4-6-1.5S10 8 12 8c2 0 6 1 6-1.5S14 4 12 8z"/>',
  savings: '<ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v6c0 1.7 3.1 3 7 3s7-1.3 7-3V6"/><path d="M5 12v6c0 1.7 3.1 3 7 3s7-1.3 7-3v-6"/>',
};
CAT_ICON['loan repayment'] = CAT_ICON['money back'];
const catIcon = name => { const p = CAT_ICON[String(name || '').trim().toLowerCase()]; return p ? ICON(p) : ''; };
const avatar = (t, name, extra = '') => { const ic = catIcon(name); return `<span class="avatar t-${t} ${extra}" aria-hidden="true">${ic || h(initial(name))}</span>`; };

/* ---------- State (memory only) ---------- */
const S = {
  tc: null, tok: null, tokExp: 0, email: null,
  sid: null, sheetIds: {}, head: {}, col: {},
  D: {}, settings: { ...DEFAULT_SETTINGS },
  unlocked: false,
  view: 'home', month: thisMonth(), year: null,
  rp: { mode: 'month', from: '', to: '' },
  f: { spentCat: '', incType: '', lentQ: '', lentAll: false, loanKind: 'lent', q: '', qType: 'all', savedLimit: 40 },
  lastCat: null, lastType: null,
};

/* ---------- UI feedback ---------- */
let toastTimer;
function toast(msg, { kind = 'info', action = null, onAction = null, ms = 3500 } = {}) {
  const t = $('#toast');
  t.className = `toast show ${kind}`;
  t.innerHTML = `<span>${h(msg)}</span>${action ? `<button type="button" class="toast-act">${h(action)}</button>` : ''}`;
  if (action) $('.toast-act', t).onclick = () => { hideToast(); run(onAction); };
  clearTimeout(toastTimer);
  toastTimer = setTimeout(hideToast, action ? 7000 : ms);
}
function hideToast() { $('#toast').className = 'toast'; }

let busyN = 0;
function busy(on) { busyN = Math.max(0, busyN + (on ? 1 : -1)); document.body.classList.toggle('busy', busyN > 0); }

function friendly(e) {
  const m = String(e?.message || e || 'Something went wrong');
  if (/Failed to fetch|NetworkError|Load failed|network/i.test(m)) return 'No internet connection. Check your network and try again.';
  return m.length > 180 ? m.slice(0, 180) + '…' : m;
}

async function run(fn) {
  try { return await fn(); }
  catch (e) {
    if (e?.silent) return;
    if (e?.stale) {
      closeSheet();
      await run(async () => { await loadAll(); render(); });
      toast('Your sheet was changed somewhere else, so I reloaded the latest data. Please try again.', { ms: 6000 });
      return;
    }
    console.error(e);
    toast(friendly(e), { kind: 'error', ms: 6000 });
  }
}

/* ---------- Google sign-in ---------- */
function whenGis() {
  return new Promise((resolve, reject) => {
    let n = 0;
    const t = setInterval(() => {
      if (window.google?.accounts?.oauth2) { clearInterval(t); resolve(); }
      else if (++n > 300) { clearInterval(t); reject(new Error('Could not load Google sign-in. Check your internet connection and reload the page.')); }
    }, 50);
  });
}

let tokWaiter = null;
function initAuth() {
  S.tc = google.accounts.oauth2.initTokenClient({
    client_id: CONFIG.CLIENT_ID,
    scope: CONFIG.SCOPES,
    callback: r => tokWaiter?.(r),
    error_callback: e => tokWaiter?.({ error: e?.type || 'unknown' }),
  });
}

/* Must be called straight from a tap, otherwise the browser blocks the Google pop-up. */
function requestToken(prompt) {
  return new Promise((resolve, reject) => {
    tokWaiter = r => {
      tokWaiter = null;
      if (r.error) {
        if (r.error === 'popup_closed') return reject(new Silent('closed'));
        return reject(new Error(r.error === 'popup_failed_to_open'
          ? 'The Google sign-in pop-up was blocked. Allow pop-ups for this site and try again.'
          : `Google sign-in failed (${r.error}).`));
      }
      if (!google.accounts.oauth2.hasGrantedAllScopes(r, DRIVE_SCOPE)) {
        return reject(new Error('Please allow access to "files this app uses", otherwise your sheet cannot be opened.'));
      }
      S.tok = r.access_token;
      S.tokExp = Date.now() + (Number(r.expires_in) || 3600) * 1000;
      scheduleRememberSave();
      hideSyncBar();
      resolve();
    };
    const opts = { prompt };
    if (S.email) opts.login_hint = S.email;
    S.tc.requestAccessToken(opts);
  });
}

function revokeToken() {
  return new Promise(res => {
    const t = S.tok;
    S.tok = null; S.tokExp = 0;
    if (!t) return res();
    try { google.accounts.oauth2.revoke(t, () => res()); } catch { res(); }
    setTimeout(res, 1500);
  });
}

/* Tokens last about an hour. When one expires, ask before opening the Google pop-up
   (a pop-up opened from a tap is never blocked on phones). */
let reauthP = null;
function ensureToken() {
  if (S.tok && Date.now() < S.tokExp - 60000) return Promise.resolve();
  if (!S.unlocked) return Promise.reject(new Silent('locked'));
  reauthP ||= (async () => {
    try {
      const ok = await ask({
        title: 'Continue your session?',
        text: 'Your Google session has ended (they last about an hour). Tap Continue to sign in again.',
        ok: 'Continue', cancel: 'Lock app',
      });
      if (!ok) { lock(); throw new Silent('locked'); }
      await requestToken('');
    } finally { reauthP = null; }
  })();
  return reauthP;
}

async function api(url, opt = {}, retried = false) {
  await ensureToken();
  busy(true);
  let r;
  try {
    r = await fetch(url, {
      method: opt.method || 'GET',
      body: opt.body ? JSON.stringify(opt.body) : undefined,
      headers: { Authorization: 'Bearer ' + S.tok, ...(opt.body ? { 'Content-Type': 'application/json' } : {}) },
      cache: 'no-store',
      referrerPolicy: 'no-referrer',
    });
  } finally { busy(false); }
  if (r.status === 401 && !retried) { S.tok = null; S.tokExp = 0; return api(url, opt, true); }
  if (!r.ok) {
    let m = '';
    try { m = (await r.json()).error?.message || ''; } catch { /* not JSON */ }
    throw new Error(`Google returned an error (${r.status})${m ? ': ' + m : ''}`);
  }
  return r.status === 204 ? null : r.json();
}

/* ---------- The sheet ---------- */
async function loadMeta() {
  const m = await api(`${SHEETS}/${enc(S.sid)}?fields=sheets.properties(sheetId,title)`);
  S.sheetIds = {};
  m.sheets.forEach(s => { S.sheetIds[s.properties.title] = s.properties.sheetId; });
}

/* Always the same file: saved ID first, then search Drive by name, and only create after asking. */
class NeedPick extends Error { constructor() { super('pick'); this.needPick = true; } }
const sidKey = () => 'mm.sid.' + (S.email || '');
const isPrimary = () => S.email === CONFIG.PRIMARY_EMAIL.toLowerCase();

/* Every account must use the sheet OWNED by the primary account. A sheet the other account
   created by itself (e.g. with an older version of the app) is ignored. */
const primaryEmail = () => CONFIG.PRIMARY_EMAIL.toLowerCase();
async function ownedByPrimary(id) {
  const f = await api(`${DRIVE}/${enc(id)}?fields=id,trashed,owners(emailAddress)`);
  return !f.trashed && (f.owners || []).some(o => String(o.emailAddress).toLowerCase() === primaryEmail());
}

async function openFile() {
  const saved = store.get(sidKey());
  if (saved) {
    S.sid = saved;
    try {
      if (await ownedByPrimary(saved)) { await loadMeta(); return; }
    } catch (e) { if (e.silent) throw e; }
    store.del(sidKey());
    S.sid = null;
  }
  const q = enc(`name='${CONFIG.FILE_NAME.replace(/'/g, "\\'")}' and mimeType='application/vnd.google-apps.spreadsheet' and trashed=false and '${primaryEmail()}' in owners`);
  const f = await api(`${DRIVE}?q=${q}&orderBy=${enc('modifiedTime desc')}&fields=files(id,name)&pageSize=10`);
  if (f.files?.length) {
    S.sid = f.files[0].id;
    if (f.files.length > 1) toast(`Found ${f.files.length} files named "${CONFIG.FILE_NAME}". Using the most recently changed one.`, { ms: 6000 });
  } else if (!isPrimary()) {
    throw new NeedPick(); // other accounts never create a sheet: they pick the shared one
  } else {
    const ok = await ask({
      title: `Create "${CONFIG.FILE_NAME}"?`,
      text: `No sheet named "${CONFIG.FILE_NAME}" was found in your Google Drive. Create a new one now?`,
      ok: 'Create sheet',
    });
    if (!ok) throw new Error('No sheet opened. Sign in again when you are ready.');
    const c = await api(SHEETS, { method: 'POST', body: { properties: { title: CONFIG.FILE_NAME }, sheets: Object.keys(SCHEMA).map(t => ({ properties: { title: t } })) } });
    S.sid = c.spreadsheetId;
  }
  store.set(sidKey(), S.sid);
  await loadMeta();
}

/* Google Picker (loaded only when needed). Picking the shared sheet gives this app access to that one file. */
function loadPicker() {
  return new Promise((resolve, reject) => {
    if (window.google?.picker) return resolve();
    const sc = document.createElement('script');
    sc.src = 'https://apis.google.com/js/api.js';
    sc.onload = () => window.gapi.load('picker', { callback: resolve, onerror: () => reject(new Error('Could not load the Google file picker.')) });
    sc.onerror = () => reject(new Error('Could not load the Google file picker. Check your connection.'));
    document.head.append(sc);
  });
}
async function pickSheet() {
  if (!CONFIG.PICKER_API_KEY) throw new Error(`This account can't see your sheet yet. Sign in with ${CONFIG.PRIMARY_EMAIL}, or finish the "Second account" setup in the README.`);
  await loadPicker();
  return new Promise(resolve => {
    const P = google.picker;
    const shared = new P.DocsView(P.ViewId.SPREADSHEETS).setOwnedByMe(false).setIncludeFolders(false).setMode(P.DocsViewMode.LIST);
    const mine = new P.DocsView(P.ViewId.SPREADSHEETS).setMode(P.DocsViewMode.LIST);
    new P.PickerBuilder()
      .setTitle(`Choose "${CONFIG.FILE_NAME}"`)
      .setAppId(CONFIG.APP_ID).setDeveloperKey(CONFIG.PICKER_API_KEY).setOAuthToken(S.tok)
      .addView(shared).addView(mine)
      .setCallback(d => {
        if (d.action === P.Action.PICKED) resolve(d.docs?.[0]?.id || null);
        else if (d.action === P.Action.CANCEL) resolve(null);
      })
      .build().setVisible(true);
  });
}

/* Adds missing tabs and missing columns (e.g. ID) without touching existing data. */
async function ensureSchema() {
  const tabs = Object.keys(SCHEMA);
  const missing = tabs.filter(t => !(t in S.sheetIds));
  if (missing.length) {
    await api(`${SHEETS}/${enc(S.sid)}:batchUpdate`, { method: 'POST', body: { requests: missing.map(t => ({ addSheet: { properties: { title: t } } })) } });
    await loadMeta();
  }
  const r = await api(`${SHEETS}/${enc(S.sid)}/values:batchGet?${tabs.map(t => 'ranges=' + enc(rng(t, 'A1:Z1'))).join('&')}`);
  const writes = [];
  tabs.forEach((t, i) => {
    const cur = (r.valueRanges[i].values?.[0] || []).map(x => String(x).trim());
    while (cur.length && !cur[cur.length - 1]) cur.pop();
    const next = [...cur];
    SCHEMA[t].forEach(c => { if (!next.some(x => x.toLowerCase() === c.toLowerCase())) next.push(c); });
    if (next.length !== cur.length) writes.push({ range: rng(t, 'A1'), values: [next] });
    S.head[t] = next;
    S.col[t] = Object.fromEntries(SCHEMA[t].map(c => [c, next.findIndex(x => x.toLowerCase() === c.toLowerCase())]));
  });
  if (writes.length) await api(`${SHEETS}/${enc(S.sid)}/values:batchUpdate`, { method: 'POST', body: { valueInputOption: 'RAW', data: writes } });
}

function fromRow(t, raw) {
  const rec = { _raw: [...raw], _t: t };
  for (const [k, i] of Object.entries(S.col[t])) rec[k] = raw[i] ?? '';
  if ('Date' in S.col[t]) rec.Date = normDate(rec.Date);
  for (const k of ['Amount', 'Target', 'Saved', 'Repaid']) if (k in S.col[t]) rec[k] = num(rec[k]);
  for (const k of ['Name', 'Note', 'Category', 'Type', 'ID', 'LentID', 'IncomeID', 'BorrowedID', 'ExpenseID', 'Key', 'Value']) if (k in S.col[t]) rec[k] = String(rec[k]).trim();
  return rec;
}

function toRow(t, rec) {
  const row = S.head[t].map((_, i) => rec._raw?.[i] ?? '');
  for (const [k, i] of Object.entries(S.col[t])) if (k in rec) row[i] = rec[k] ?? '';
  return row;
}

async function loadAll() {
  const tabs = Object.keys(SCHEMA);
  const r = await api(`${SHEETS}/${enc(S.sid)}/values:batchGet?valueRenderOption=UNFORMATTED_VALUE&dateTimeRenderOption=SERIAL_NUMBER&${tabs.map(t => 'ranges=' + enc(rng(t, 'A2:Z'))).join('&')}`);
  const idWrites = [];
  const D = {};
  tabs.forEach((t, i) => {
    D[t] = [];
    (r.valueRanges[i].values || []).forEach((raw, k) => {
      if (!raw.some(v => String(v ?? '').trim() !== '')) return; // blank row
      const rec = fromRow(t, raw);
      if (t !== 'Settings' && !rec.ID) {
        rec.ID = uid();
        rec._raw[S.col[t].ID] = rec.ID;
        idWrites.push({ range: rng(t, colLetter(S.col[t].ID + 1) + (k + 2)), values: [[rec.ID]] });
      }
      D[t].push(rec);
    });
  });
  if (idWrites.length) await api(`${SHEETS}/${enc(S.sid)}/values:batchUpdate`, { method: 'POST', body: { valueInputOption: 'RAW', data: idWrites } });
  S.D = D;
  readSettings();
  await migrateRepayments();
}

function readSettings() {
  const m = Object.fromEntries(S.D.Settings.map(r => [r.Key, r.Value]));
  const list = k => { try { const v = JSON.parse(m[k]); if (Array.isArray(v) && v.length) return v.map(x => clean(x)).filter(Boolean); } catch { /* not set */ } return null; };
  S.settings.expenseCategories = list('expenseCategories') || [...DEFAULT_SETTINGS.expenseCategories];
  S.settings.incomeTypes = list('incomeTypes') || [...DEFAULT_SETTINGS.incomeTypes];
  S.settings.repaymentsMigrated = m.repaymentsMigrated === '1';
}

/* One-time: old "Repaid" totals become entries in the new Repayments history. */
async function migrateRepayments() {
  if (S.settings.repaymentsMigrated) return;
  const have = new Set(S.D.Repayments.map(r => r.LentID));
  const recs = S.D.Lent.filter(l => l.Repaid > 0 && !have.has(l.ID)).map(l => ({
    Date: '', LentID: l.ID, Name: l.Name, Amount: l.Repaid, Note: 'Paid back before repayment history was added', IncomeID: '',
  }));
  if (recs.length) await appendRecs('Repayments', recs);
  await saveSetting('repaymentsMigrated', '1');
}

async function saveSetting(key, value) {
  const rec = S.D.Settings.find(r => r.Key === key);
  if (rec) await updateRec('Settings', rec, { Value: value }, 'Key');
  else await appendRecs('Settings', [{ Key: key, Value: value }]);
  readSettings();
}

async function appendRecs(t, recs) {
  recs.forEach(r => { if (S.col[t].ID !== undefined && !r.ID) r.ID = uid(); r._raw ||= []; r._t = t; });
  const values = recs.map(r => toRow(t, r));
  await api(`${SHEETS}/${enc(S.sid)}/values/${enc(rng(t, 'A1'))}:append?valueInputOption=RAW&insertDataOption=INSERT_ROWS`, { method: 'POST', body: { values } });
  recs.forEach((r, i) => { r._raw = values[i]; S.D[t].push(r); });
  scheduleCacheSave();
  return recs;
}
const addRec = async (t, fields) => (await appendRecs(t, [{ ...fields }]))[0];

/* Finds the current sheet row of each key by reading the ID column fresh, so a row moved or
   deleted on another device can never cause the wrong row to be changed. */
async function locate(t, keys, keyCol = 'ID') {
  const c = colLetter(S.col[t][keyCol] + 1);
  const r = await api(`${SHEETS}/${enc(S.sid)}/values/${enc(rng(t, `${c}1:${c}`))}?valueRenderOption=UNFORMATTED_VALUE`);
  const col = (r.values || []).map(v => String(v?.[0] ?? '').trim());
  return keys.map(k => {
    const i = col.indexOf(String(k));
    if (!k || i < 1) throw new Stale();
    return i + 1; // 1-based sheet row
  });
}

async function updateRec(t, rec, changes, keyCol = 'ID') {
  const [row] = await locate(t, [rec[keyCol]], keyCol);
  const values = [toRow(t, { ...rec, ...changes })];
  const last = colLetter(S.head[t].length);
  await api(`${SHEETS}/${enc(S.sid)}/values/${enc(rng(t, `A${row}:${last}${row}`))}?valueInputOption=RAW`, { method: 'PUT', body: { values } });
  Object.assign(rec, changes);
  rec._raw = values[0];
  scheduleCacheSave();
  return rec;
}

async function deleteRecs(list) { // [{ t, rec }]
  const byTab = {};
  list.forEach(({ t, rec }) => (byTab[t] ||= []).push(rec));
  const rows = [];
  for (const [t, recs] of Object.entries(byTab)) {
    (await locate(t, recs.map(r => r.ID))).forEach(row => rows.push({ t, row }));
  }
  rows.sort((a, b) => b.row - a.row); // bottom-up so earlier deletes don't shift later ones
  await api(`${SHEETS}/${enc(S.sid)}:batchUpdate`, {
    method: 'POST',
    body: { requests: rows.map(({ t, row }) => ({ deleteDimension: { range: { sheetId: S.sheetIds[t], dimension: 'ROWS', startIndex: row - 1, endIndex: row } } })) },
  });
  for (const [t, recs] of Object.entries(byTab)) S.D[t] = S.D[t].filter(r => !recs.includes(r));
  scheduleCacheSave();
}

/* ---------- Encrypted cache on this device ----------
   A copy of your data is kept in this browser (IndexedDB), encrypted with AES-256-GCM.
   The key is stored in your Google Sheet (Settings → cacheKey), NOT on the device, so the
   cached copy is unreadable until you sign in to Google. Used to open instantly; the app
   still checks the sheet's "last changed" time and downloads fresh data when it changed. */
const IDB = {
  db: null,
  open() {
    return this.db ||= new Promise((resolve, reject) => {
      const r = indexedDB.open('my-money', 1);
      r.onupgradeneeded = () => r.result.createObjectStore('cache');
      r.onsuccess = () => resolve(r.result);
      r.onerror = () => reject(r.error);
    }).catch(e => { this.db = null; throw e; });
  },
  async run(mode, fn) {
    const db = await this.open();
    return new Promise((resolve, reject) => {
      const tx = db.transaction('cache', mode), st = tx.objectStore('cache');
      const req = fn(st);
      tx.oncomplete = () => resolve(req?.result);
      tx.onerror = tx.onabort = () => reject(tx.error);
    });
  },
  get(k) { return this.run('readonly', st => st.get(k)).catch(() => null); },
  set(k, v) { return this.run('readwrite', st => st.put(v, k)).catch(() => null); },
  clear() { return this.run('readwrite', st => st.clear()).catch(() => null); },
};
const cacheId = () => 'c:' + (S.email || '');
const b64 = u8 => btoa(String.fromCharCode(...u8));
const unb64 = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));

/* Reads (or, when create=true, makes) the cache key stored in the sheet's Settings tab. */
async function cacheKey(create) {
  if (S.cacheKey) return S.cacheKey;
  let raw = null;
  const known = S.D.Settings?.find(r => r.Key === 'cacheKey')?.Value;
  if (known) raw = known;
  else {
    const r = await api(`${SHEETS}/${enc(S.sid)}/values/${enc(rng('Settings', 'A1:B500'))}`);
    raw = (r.values || []).find(row => String(row[0]).trim() === 'cacheKey')?.[1] || null;
  }
  if (!raw && create) {
    raw = b64(crypto.getRandomValues(new Uint8Array(32)));
    await saveSetting('cacheKey', raw);
  }
  if (!raw) return null;
  try { S.cacheKey = await importCacheKey(raw); S.cacheKeyRaw = String(raw).trim(); scheduleRememberSave(); }
  catch { return null; }
  return S.cacheKey;
}

const importCacheKey = raw => crypto.subtle.importKey('raw', unb64(String(raw).trim()), 'AES-GCM', false, ['encrypt', 'decrypt']);
let cacheTimer = null;
function scheduleCacheSave() { clearTimeout(cacheTimer); cacheTimer = setTimeout(() => saveCache(), 1500); }

async function saveCache() {
  clearTimeout(cacheTimer);
  if (!S.unlocked && !S.loading) return;
  if (store.get('mm.cacheOff') === '1' || !window.indexedDB || !crypto.subtle) return;
  try {
    const key = await cacheKey(true);
    const meta = await api(`${DRIVE}/${enc(S.sid)}?fields=modifiedTime`);
    const snap = JSON.stringify({ sheetIds: S.sheetIds, head: S.head, col: S.col, D: S.D });
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const ct = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, new TextEncoder().encode(snap)));
    await IDB.set(cacheId(), { v: 1, sid: S.sid, mod: meta.modifiedTime, iv, ct });
  } catch (e) { if (!e?.silent) console.warn('Cache not saved:', e?.message || e); }
}

/* Opens from the cache when possible. Returns null (no usable cache) or { stale } */
async function openFromCache() {
  if (store.get('mm.cacheOff') === '1' || !window.indexedDB || !crypto.subtle) return null;
  const sid = store.get(sidKey());
  const entry = sid && await IDB.get(cacheId());
  if (!entry || entry.sid !== sid || entry.v !== 1) return null;
  const f = await api(`${DRIVE}/${enc(sid)}?fields=id,trashed,modifiedTime,owners(emailAddress)`);
  if (f.trashed || !(f.owners || []).some(o => String(o.emailAddress).toLowerCase() === primaryEmail())) return null;
  S.sid = sid;
  const key = await cacheKey(false);
  if (!key) return null;
  let snap;
  try { snap = JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: entry.iv }, key, entry.ct))); }
  catch { return null; } // wrong key (e.g. cacheKey changed) -> fall back to a normal load
  S.sheetIds = snap.sheetIds; S.head = snap.head; S.col = snap.col; S.D = snap.D;
  readSettings();
  return { stale: f.modifiedTime !== entry.mod };
}

/* ---------- Stay signed in on this device (passkey: fingerprint / screen lock) ----------
   A passkey is created on this device. Where the device supports the passkey "PRF" feature, the
   fingerprint itself produces the key that decrypts what is remembered (strong). Otherwise a
   device-only key is kept in the browser and the fingerprint acts as the lock. What is remembered:
   your email, which sheet, the cache key and the current Google session (max 1 hour). */
const RM = { rec: null, timer: null };
const enc8 = new TextEncoder();
const rnd = n => crypto.getRandomValues(new Uint8Array(n));
const remembered = () => store.get('mm.remember') === '1';
async function deviceLockAvailable() {
  try { return !!(window.PublicKeyCredential && window.indexedDB && await PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable()); }
  catch { return false; }
}
async function hkdfKey(bytes) {
  const base = await crypto.subtle.importKey('raw', bytes, 'HKDF', false, ['deriveKey']);
  return crypto.subtle.deriveKey({ name: 'HKDF', hash: 'SHA-256', salt: enc8.encode('my-money-remember-v1'), info: new Uint8Array() }, base, { name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
}
async function sealJSON(key, obj) {
  const iv = rnd(12);
  return { iv, ct: new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, enc8.encode(JSON.stringify(obj)))) };
}
async function openJSON(key, box) {
  return JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: box.iv }, key, box.ct)));
}
/* Asks for fingerprint / screen lock. Returns the PRF secret when the device supports it. */
async function passkeyCheck(credId, salt) {
  const a = await navigator.credentials.get({ publicKey: {
    challenge: rnd(32), rpId: location.hostname, userVerification: 'required', timeout: 60000,
    allowCredentials: [{ type: 'public-key', id: credId }],
    ...(salt ? { extensions: { prf: { eval: { first: salt } } } } : {}),
  } });
  const out = a.getClientExtensionResults?.()?.prf?.results?.first;
  return out ? new Uint8Array(out) : null;
}

/* Must run straight from a tap (browsers require it to create a passkey). */
async function enableRemember() {
  const salt = rnd(32);
  let cred;
  try {
    cred = await navigator.credentials.create({ publicKey: {
      challenge: rnd(32),
      rp: { name: 'My Money', id: location.hostname },
      user: { id: rnd(16), name: S.email, displayName: `My Money (${S.email})` },
      pubKeyCredParams: [{ type: 'public-key', alg: -7 }, { type: 'public-key', alg: -257 }],
      authenticatorSelection: { authenticatorAttachment: 'platform', userVerification: 'required', residentKey: 'preferred' },
      timeout: 60000,
      extensions: { prf: { eval: { first: salt } } },
    } });
  } catch (e) {
    if (e?.name === 'NotAllowedError' || e?.name === 'AbortError') throw new Silent('cancelled');
    throw new Error('This device could not set up fingerprint / screen-lock sign-in.');
  }
  const ext = cred.getClientExtensionResults?.() || {};
  let out = ext.prf?.results?.first ? new Uint8Array(ext.prf.results.first) : null;
  if (!out && ext.prf?.enabled) { try { out = await passkeyCheck(new Uint8Array(cred.rawId), salt); } catch { out = null; } }
  const prf = !!out;
  const key = prf ? await hkdfKey(out) : await crypto.subtle.generateKey({ name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
  RM.rec = { v: 1, email: S.email, credId: new Uint8Array(cred.rawId), salt: prf ? salt : null, prf, key: prf ? null : key };
  S.devKey = key;
  await cacheKey(true);
  await saveRememberNow();
  store.set('mm.remember', '1');
  return prf;
}

function scheduleRememberSave() { if (!RM.rec || !S.devKey) return; clearTimeout(RM.timer); RM.timer = setTimeout(saveRememberNow, 500); }
async function saveRememberNow() {
  clearTimeout(RM.timer);
  if (!RM.rec || !S.devKey) return;
  try {
    RM.rec.secrets = await sealJSON(S.devKey, { sid: S.sid, cacheKey: S.cacheKeyRaw || '', tok: S.tok || '', tokExp: S.tokExp || 0 });
    await IDB.set('remember', RM.rec);
  } catch (e) { console.warn('Could not remember this device:', e?.message || e); }
}

async function forgetDevice() {
  RM.rec = null; S.devKey = null; clearTimeout(RM.timer);
  await IDB.run('readwrite', st => st.delete('remember')).catch(() => null);
  store.del('mm.remember');
}

/* Opens the app with fingerprint / screen lock only. */
async function deviceUnlock() {
  $('#gate-err').textContent = '';
  const rec = await IDB.get('remember');
  if (!rec?.secrets) { store.del('mm.remember'); setGate('signin'); return; }
  setGate('loading', 'Checking your fingerprint or screen lock…');
  try {
    let key;
    if (rec.prf) {
      const out = await passkeyCheck(rec.credId, rec.salt);
      if (!out) throw new Error('This device did not unlock the saved key. Sign in with Google instead.');
      key = await hkdfKey(out);
    } else {
      await passkeyCheck(rec.credId, null);
      key = rec.key;
    }
    const sec = await openJSON(key, rec.secrets);
    RM.rec = rec; S.devKey = key; S.email = rec.email;
    if (sec.sid) { S.sid = sec.sid; store.set(sidKey(), sec.sid); }
    if (sec.tok && sec.tokExp > Date.now() + 60000) { S.tok = sec.tok; S.tokExp = sec.tokExp; }
    if (sec.cacheKey) { S.cacheKeyRaw = sec.cacheKey; S.cacheKey = await importCacheKey(sec.cacheKey); }
    setGate('loading');
    const entry = await IDB.get(cacheId());
    let snap = null;
    if (entry && S.cacheKey && entry.sid === S.sid) {
      try { snap = JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: entry.iv }, S.cacheKey, entry.ct))); } catch { snap = null; }
    }
    if (!snap) {
      if (!S.tok) { setGate('locked', 'Your saved copy is missing. Sign in with Google once to rebuild it.'); return; }
      await enterApp();
      return;
    }
    S.sheetIds = snap.sheetIds; S.head = snap.head; S.col = snap.col; S.D = snap.D;
    readSettings();
    showApp();
    if (S.tok) checkForChanges(entry.mod); else showSyncBar();
  } catch (e) {
    S.tok = null; S.tokExp = 0; S.D = {}; S.devKey = null;
    setGate('remembered');
    if (e?.name === 'NotAllowedError' || e?.name === 'AbortError') { console.info('Unlock cancelled:', e.name, e.message); return; } // cancelled the fingerprint prompt
    $('#gate-err').textContent = friendly(e);
  }
}

async function checkForChanges(knownMod) {
  try {
    const f = await api(`${DRIVE}/${enc(S.sid)}?fields=modifiedTime`);
    if (f.modifiedTime !== knownMod) await backgroundRefresh();
  } catch (e) { if (!e?.silent) showSyncBar(); }
}

function showSyncBar() { const b = $('#syncbar'); if (b) b.hidden = false; }
function hideSyncBar() { const b = $('#syncbar'); if (b) b.hidden = true; }

/* ---------- Derived numbers ---------- */
const inMonth = (arr, m) => arr.filter(r => r.Date && r.Date.startsWith(m));
const spentIn = m => sum(inMonth(S.D.Expenses, m), r => r.Amount);
const incomeIn = m => sum(inMonth(S.D.Income, m), r => r.Amount);
const savedIn = m => sum(inMonth(S.D.Savings, m), r => r.Amount);
const kindOf = t => (t === 'Borrowed' || t === 'Paybacks') ? 'borrowed' : 'lent';
const repaymentsOf = loan => { const L = LOANS[kindOf(loan._t)]; return S.D[L.pay].filter(p => p[L.fk] === loan.ID); };
const repaidOf = loan => sum(repaymentsOf(loan), p => p.Amount);
const owedOf = loan => Math.max(0, Math.round((loan.Amount - repaidOf(loan)) * 100) / 100);
const returnedOn = loan => { const ps = repaymentsOf(loan).map(p => p.Date).filter(Boolean).sort(); return ps[ps.length - 1] || ''; };
const sortDesc = arr => [...arr].sort((a, b) => (b.Date || '').localeCompare(a.Date || ''));
const personKey = name => clean(name).toLowerCase();

function people(k = 'lent') {
  const map = new Map();
  S.D[LOANS[k].tab].forEach(l => {
    const key = personKey(l.Name);
    if (!map.has(key)) map.set(key, { key, name: clean(l.Name) || 'Unknown', loans: [], last: '' });
    const p = map.get(key);
    p.loans.push(l);
    if ((l.Date || '') >= p.last) { p.last = l.Date || ''; p.name = clean(l.Name) || p.name; }
  });
  return [...map.values()]
    .map(p => ({ ...p, lent: sum(p.loans, l => l.Amount), back: sum(p.loans, repaidOf), owes: sum(p.loans, owedOf) }))
    .sort((a, b) => (b.owes > 0) - (a.owes > 0) || b.last.localeCompare(a.last));
}

function delta(cur, prev, goodWhenUp, label) {
  if (!prev) return `<span class="delta flat">${cur ? `Nothing in ${h(label)} to compare` : '&nbsp;'}</span>`;
  const p = Math.round((cur - prev) / prev * 100);
  if (p === 0) return `<span class="delta flat">Same as ${h(label)}</span>`;
  const up = p > 0;
  return `<span class="delta ${up === goodWhenUp ? 'good' : 'bad'}">${up ? '▲' : '▼'} ${Math.abs(p)}% vs ${h(label)}</span>`;
}

/* ---------- Building blocks ---------- */
const kpi = (label, value, cls = '', sub = '', act = '', wide = false, icon = '') =>
  `<${act ? 'button' : 'div'} class="kpi card${wide ? ' wide' : ''} tint-${cls}" ${act}><span class="kpi-label">${icon ? `<span class="kpi-ic">${icon}</span>` : ''}${h(label)}</span><span class="kpi-value ${cls}">${h(value)}</span>${sub ? `<span class="kpi-sub">${sub}</span>` : ''}</${act ? 'button' : 'div'}>`;

function monthBar() {
  const m = S.month, max = thisMonth();
  return `<div class="monthbar">
    <button class="icon-btn" data-act="month" data-d="-1" aria-label="Previous month">${I.left}</button>
    <label class="month-label"><span>${h(monthName(m))}</span><input type="month" value="${m}" max="${max}" data-ch="pickMonth" aria-label="Choose a month"></label>
    <button class="icon-btn" data-act="month" data-d="1" aria-label="Next month" ${m >= max ? 'disabled' : ''}>${I.right}</button>
  </div>`;
}

function empty(icon, text) { return `<div class="empty">${icon}<div>${h(text)}</div></div>`; }

function itemHTML(t, r) {
  let title, sub = '', amt, cls, av;
  if (t === 'Expenses') { title = r.Note || r.Category || 'Expense'; sub = r.Note ? r.Category : ''; amt = money(r.Amount); cls = 'c-out'; av = avatar(t, r.Category); }
  else if (t === 'Income') { title = r.Note || r.Type || 'Income'; sub = r.Note ? r.Type : ''; amt = '+' + money(r.Amount); cls = 'c-in'; av = avatar(t, r.Type); }
  else if (t === 'Savings') { title = r.Note || 'Savings'; amt = money(r.Amount); cls = 'c-sv'; av = avatar(t, 'savings'); }
  else if (t === 'Lent' || t === 'Borrowed') {
    const o = owedOf(r), lent = t === 'Lent';
    title = lent ? `Lent to ${r.Name}` : `Borrowed from ${r.Name}`;
    sub = o > 0 ? `${money(o)} ${lent ? 'still owed' : 'still to pay'}` : 'Returned ✓';
    amt = money(r.Amount); cls = lent ? 'c-lend' : 'c-borrow';
    av = `<span class="avatar t-${t}" aria-hidden="true">${lent ? I.out : I.in}</span>`;
  } else {
    const back = t === 'Repayments';
    title = back ? `${r.Name} paid you back` : `You paid back ${r.Name}`; sub = r.Note || '';
    amt = (back ? '+' : '') + money(r.Amount); cls = back ? 'c-in' : 'c-borrow';
    av = `<span class="avatar t-${t}" aria-hidden="true">${I.check}</span>`;
  }
  return `<button class="item" data-act="edit" data-t="${t}" data-id="${h(r.ID)}">${av}
    <span class="item-main"><span class="item-title">${h(title)}</span>${sub || r.showDate ? `<span class="item-sub">${h([sub, r.showDate ? fmtDate(r.Date) : ''].filter(Boolean).join(' · '))}</span>` : ''}</span>
    <span class="item-amt ${cls}">${h(amt)}</span>
  </button>`;
}

/* Entries grouped by day, newest first */
function dayList(t, recs, emptyText) {
  if (!recs.length) return empty(t === 'Income' ? I.coins : I.receipt, emptyText);
  const groups = new Map();
  recs.forEach(r => { const k = r.Date || ''; if (!groups.has(k)) groups.set(k, []); groups.get(k).push(r); });
  return [...groups.entries()].map(([d, rs]) =>
    `<div class="day-head"><span>${h(fmtDay(d))}</span><span class="num">${h(money(sum(rs, r => r.Amount)))}</span></div>
     <div class="card list">${rs.map(r => itemHTML(t, r)).join('')}</div>`).join('');
}

function breakdown(recs, key, fallback, barCls, act, selected) {
  const total = sum(recs, r => r.Amount);
  if (!total) return '';
  const by = {};
  recs.forEach(r => { const k = r[key] || fallback; by[k] = (by[k] || 0) + r.Amount; });
  return Object.entries(by).sort((a, b) => b[1] - a[1]).map(([k, v]) => {
    const st = selected ? (selected === k ? 'on' : 'dim') : '';
    return `<button class="bar-row ${st}" data-act="${act}" data-v="${h(k)}" aria-pressed="${selected === k}">
      <span class="bar-top"><span class="bar-name">${catIcon(k)}${h(k)}</span><span class="amt">${h(money(v))}<small>${Math.round(v / total * 100)}%</small></span></span>
      <span class="bar ${barCls}"><i data-w="${(v / total * 100).toFixed(1)}"></i></span>
    </button>`;
  }).join('');
}

function monthsChart(endM) {
  const data = [-5, -4, -3, -2, -1, 0].map(o => addMonths(endM, o)).map(m => ({ m, inc: incomeIn(m), sp: spentIn(m) }));
  const max = Math.max(1, ...data.flatMap(d => [d.inc, d.sp]));
  const W = 336, H = 176, top = 10, bottom = 40, gw = W / 6, bw = Math.min(18, gw / 2 - 7), ch = H - top - bottom;
  const bars = data.map((d, i) => {
    const x = i * gw + gw / 2;
    const hi = d.inc ? Math.max(2, d.inc / max * ch) : 0, hs = d.sp ? Math.max(2, d.sp / max * ch) : 0;
    const net = leftInMonth(d.m);
    return `<g class="mgroup${d.m === S.month ? ' sel' : ''}" data-act="setMonth" data-m="${d.m}" role="button" tabindex="0"
      aria-label="${h(monthName(d.m))}: income ${h(money(d.inc))}, spent ${h(money(d.sp))}">
      <rect class="hit" x="${i * gw + 2}" y="0" width="${gw - 4}" height="${H}" rx="10"/>
      <rect class="b-in" x="${x - bw - 1.5}" y="${top + ch - hi}" width="${bw}" height="${hi}" rx="3"/>
      <rect class="b-out" x="${x + 1.5}" y="${top + ch - hs}" width="${bw}" height="${hs}" rx="3"/>
      <text class="t-month" x="${x}" y="${H - 22}" text-anchor="middle">${h(monthName(d.m, true))}</text>
      <text class="t-net ${net >= 0 ? 'good' : 'bad'}" x="${x}" y="${H - 6}" text-anchor="middle">${d.inc || d.sp ? h(compact(net)) : '–'}</text>
    </g>`;
  }).join('');
  return `<svg viewBox="0 0 ${W} ${H}" class="chart" role="group" aria-label="Income and spending for six months">
    <line class="axis" x1="0" x2="${W}" y1="${top + ch + .5}" y2="${top + ch + .5}"/>${bars}</svg>
    <div class="legend"><span><i class="l-in"></i>Income</span><span><i class="l-out"></i>Spent</span><span>Number under month = what was left after saving &amp; lending</span></div>`;
}

/* ---------- Views ---------- */
const R = {};

R.home = () => {
  const m = S.month, pm = addMonths(m, -1), cur = m === thisMonth(), pmName = monthName(pm, true);
  const sp = spentIn(m), inc = incomeIn(m), net = leftInMonth(m);
  let week = '';
  if (cur) {
    const w0 = addDays(today(), -((new Date().getDay() + 6) % 7)), w1 = addDays(w0, -7);
    const tw = sum(S.D.Expenses.filter(r => r.Date >= w0), r => r.Amount);
    const lw = sum(S.D.Expenses.filter(r => r.Date >= w1 && r.Date < w0), r => r.Amount);
    week = kpi('Spent this week', money(tw), 'c-out', delta(tw, lw, false, 'last week'), 'data-act="nav" data-view="spent"', false, ICON('<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>'));
  }
  const owed = sum(S.D.Lent, owedOf), owe = sum(S.D.Borrowed, owedOf), totalSaved = sum(S.D.Savings, r => r.Amount);
  const monthRecs = inMonth(S.D.Expenses, m);
  const recent = sortDesc([
    ...inMonth(S.D.Expenses, m).map(r => ['Expenses', r]), ...inMonth(S.D.Income, m).map(r => ['Income', r]),
    ...inMonth(S.D.Savings, m).map(r => ['Savings', r]), ...inMonth(S.D.Lent, m).map(r => ['Lent', r]),
    ...inMonth(S.D.Repayments, m).map(r => ['Repayments', r]), ...inMonth(S.D.Borrowed, m).map(r => ['Borrowed', r]),
    ...inMonth(S.D.Paybacks, m).map(r => ['Paybacks', r]),
  ].map(([t, r]) => ({ t, r, Date: r.Date }))).slice(0, 6);

  const quick = [['Expenses', 'Spent', I.receipt, 'q-out'], ['Income', 'Income', ICON('<path d="M12 4v11"/><path d="M7 10l5 5 5-5"/><path d="M4 19h16"/>'), 'q-in'],
    ['Savings', 'Saved', I.coins, 'q-sv'], ['Lent', 'Lent', I.out, 'q-lend'], ['Borrowed', 'Borrowed', I.in, 'q-borrow']];
  return monthBar() + `
  <div class="quick" role="group" aria-label="Quick add">${quick.map(([t, l, ic, c]) =>
    `<button class="quick-btn" data-act="addType" data-t="${t}"><span class="quick-ic ${c}">${ic}</span><span>${l}</span></button>`).join('')}</div>
  <div class="kpis">
    ${kpi(cur ? 'Spent this month' : 'Spent', money(sp), 'c-out', delta(sp, spentIn(pm), false, pmName), 'data-act="nav" data-view="spent"', false, I.receipt)}
    ${kpi(cur ? 'Income this month' : 'Income', money(inc), 'c-in', delta(inc, incomeIn(pm), true, pmName), 'data-act="nav" data-view="income"', false, ICON('<path d="M12 4v11"/><path d="M7 10l5 5 5-5"/><path d="M4 19h16"/>'))}
    ${kpi('Left over', money(net), net >= 0 ? 'c-in' : 'c-out', 'after spending, saving &amp; lending', '', !cur, ICON('<path d="M4 7h16v12H4z"/><path d="M16 13h.01"/><path d="M4 7l12-4v4"/>'))}
    ${week}
    ${kpi('Total savings', money(totalSaved), 'c-sv', savedIn(m) ? `${h(money(savedIn(m)))} added in ${h(monthName(m, true))}` : '', 'data-act="nav" data-view="saved"', true, I.coins)}
    <button class="kpi card wide loans-card" data-act="nav" data-view="lent">
      <span class="kpi-label"><span class="kpi-ic">${I.users}</span>Loans</span>
      <span class="loans-split"><span><small>Others owe you</small><b class="c-lend">${h(money(owed))}</b></span><span><small>You owe</small><b class="c-borrow">${h(money(owe))}</b></span></span>
    </button>
  </div>
  <div class="home-grid">
    <section class="card span2"><h2 class="card-title">Last 6 months <small>tap a month</small></h2>${monthsChart(m)}</section>
    <section class="card"><h2 class="card-title">Where it went <small>${h(monthName(m, true))}</small></h2>
      ${breakdown(monthRecs, 'Category', 'Other', '', 'goSpentCat', '') || `<p class="hint">No spending in ${h(monthName(m))}.</p>`}</section>
    <section class="card list-wrap"><h2 class="card-title">Recent <small>${h(monthName(m, true))}</small></h2>
      ${recent.length ? `<div class="list">${recent.map(({ t, r }) => itemHTML(t, { ...r, showDate: true })).join('')}</div>` : '<p class="hint">Nothing recorded yet this month.</p>'}</section>
    <section class="card span2">${yearTable()}</section>
  </div>`;
};

const yearsList = () => [...new Set([thisMonth().slice(0, 4), ...['Income', 'Expenses', 'Savings', 'Lent', 'Borrowed']
  .flatMap(t => S.D[t].map(r => (r.Date || '').slice(0, 4))).filter(y => /^\d{4}$/.test(y))])].sort().reverse();

function yearTable() {
  const years = yearsList();
  const y = years.includes(S.year) ? S.year : S.month.slice(0, 4);
  const rows = [...Array(12)].map((_, k) => {
    const m = `${y}-${pad(k + 1)}`;
    return { m, inc: incomeIn(m), sp: spentIn(m), sv: savedIn(m) };
  });
  return `<div class="year-pick"><h2 class="card-title">Year overview</h2>
    <select data-ch="pickYear" aria-label="Year">${years.map(x => `<option ${x === y ? 'selected' : ''}>${x}</option>`).join('')}</select></div>
  <div class="tw"><table>
    <thead><tr><th>Month</th><th>Income</th><th>Spent</th><th>Saved</th></tr></thead>
    <tbody>${rows.map(r => `<tr class="${r.m === S.month ? 'sel' : ''}" data-act="setMonth" data-m="${r.m}" tabindex="0"><td>${h(monthName(r.m, true))}</td><td>${h(money(r.inc))}</td><td>${h(money(r.sp))}</td><td>${h(money(r.sv))}</td></tr>`).join('')}</tbody>
    <tfoot><tr><th>Total</th><th>${h(money(sum(rows, r => r.inc)))}</th><th>${h(money(sum(rows, r => r.sp)))}</th><th>${h(money(sum(rows, r => r.sv)))}</th></tr></tfoot>
  </table></div>
  <p class="hint">Savings without a date count in your total but not in this table.</p>`;
}

R.spent = () => {
  const m = S.month, rows = inMonth(S.D.Expenses, m), total = sum(rows, r => r.Amount), pm = addMonths(m, -1);
  const f = rows.some(r => (r.Category || 'Other') === S.f.spentCat) ? S.f.spentCat : '';
  const shown = sortDesc(f ? rows.filter(r => (r.Category || 'Other') === f) : rows);
  return monthBar() + `
  <div class="card hero"><span class="kpi-label">Spent in ${h(monthName(m))}</span>
    <span class="hero-value c-out">${h(money(total))}</span>${delta(total, spentIn(pm), false, monthName(pm, true))}
    <span class="kpi-sub">${plural(rows.length, 'entry', 'entries')}</span></div>
  ${rows.length ? `<section class="card"><h2 class="card-title">By category ${f ? `<button class="btn sm ghost" data-act="spentCatHere" data-v="">Show all</button>` : '<small>tap to filter</small>'}</h2>${breakdown(rows, 'Category', 'Other', '', 'spentCatHere', f)}</section>` : ''}
  ${f ? `<h2 class="section-title">${h(f)} <span class="num">${h(money(sum(shown, r => r.Amount)))}</span></h2>` : ''}
  ${dayList('Expenses', shown, `No spending recorded in ${monthName(m)}. Tap Add to record one.`)}`;
};

R.income = () => {
  const m = S.month, rows = inMonth(S.D.Income, m), total = sum(rows, r => r.Amount), pm = addMonths(m, -1);
  const f = rows.some(r => (r.Type || 'Other') === S.f.incType) ? S.f.incType : '';
  const shown = sortDesc(f ? rows.filter(r => (r.Type || 'Other') === f) : rows);
  return monthBar() + `
  <div class="card hero"><span class="kpi-label">Income in ${h(monthName(m))}</span>
    <span class="hero-value c-in">${h(money(total))}</span>${delta(total, incomeIn(pm), true, monthName(pm, true))}
    <span class="kpi-sub">${plural(rows.length, 'entry', 'entries')}</span></div>
  ${rows.length ? `<section class="card"><h2 class="card-title">By type ${f ? `<button class="btn sm ghost" data-act="incTypeHere" data-v="">Show all</button>` : '<small>tap to filter</small>'}</h2>${breakdown(rows, 'Type', 'Other', 'in', 'incTypeHere', f)}</section>` : ''}
  ${dayList('Income', shown, `No income recorded in ${monthName(m)}.`)}`;
};

R.saved = () => {
  const total = sum(S.D.Savings, r => r.Amount);
  const hist = [...S.D.Savings].sort((a, b) => (b.Date || '0').localeCompare(a.Date || '0'));
  const shown = hist.slice(0, S.f.savedLimit);
  const goals = S.D.Goals.map(g => {
    const pct = g.Target ? Math.min(100, g.Saved / g.Target * 100) : 0, left = Math.max(0, g.Target - g.Saved);
    return `<section class="card">
      <div class="goal-head"><button class="goal-name" data-act="editGoal" data-id="${h(g.ID)}">${h(g.Name || 'Goal')}</button><span class="num c-sv"><b>${Math.round(pct)}%</b></span></div>
      <div class="progress ${left ? '' : 'done'}"><i data-w="${pct.toFixed(1)}"></i></div>
      <div class="kpi-sub">${h(money(g.Saved))} of ${h(money(g.Target))} · <b>${left ? h(money(left)) + ' to go' : 'Goal reached 🎉'}</b></div>
      <div class="goal-actions"><button class="btn sm primary" data-act="goalAdd" data-id="${h(g.ID)}">${I.plus} Add money</button><button class="btn sm" data-act="editGoal" data-id="${h(g.ID)}">${I.edit} Edit</button></div>
    </section>`;
  }).join('');
  return `
  <div class="card hero"><span class="kpi-label">Total savings</span><span class="hero-value c-sv">${h(money(total))}</span>
    <span class="kpi-sub">${h(money(savedIn(thisMonth())))} added this month</span></div>
  <h2 class="section-title">Goals <button class="btn sm" data-act="newGoal">${I.plus} New goal</button></h2>
  ${goals || empty(I.target, 'No goals yet. A goal shows how much more you need for something.')}
  <h2 class="section-title">Savings history</h2>
  ${shown.length ? `<div class="card list">${shown.map(r => itemHTML('Savings', { ...r, showDate: true })).join('')}</div>` : empty(I.coins, 'No savings recorded yet.')}
  ${hist.length > shown.length ? `<div class="more"><button class="btn" data-act="moreSaved">Show more (${hist.length - shown.length})</button></div>` : ''}`;
};

R.lent = () => {
  const k = S.f.loanKind, L = LOANS[k], ps = people(k), owing = ps.filter(p => p.owes > 0);
  const lent = k === 'lent';
  return `
  <div class="seg kind" role="group" aria-label="Loan type">
    <button class="${lent ? 'on' : ''}" data-act="loanKind" data-v="lent" aria-pressed="${lent}">${I.out} I lent</button>
    <button class="${lent ? '' : 'on'}" data-act="loanKind" data-v="borrowed" aria-pressed="${!lent}">${I.in} I borrowed</button>
  </div>
  <div class="card hero tint-${L.cls}"><span class="kpi-label">${h(L.heroLabel)}</span><span class="hero-value ${L.cls}">${h(money(sum(ps, p => p.owes)))}</span>
    <span class="kpi-sub">${lent
      ? `${plural(owing.length, 'person', 'people')} owing · lent ${h(money(sum(ps, p => p.lent)))} in total · got back ${h(money(sum(ps, p => p.back)))}`
      : `to ${plural(owing.length, 'person', 'people')} · borrowed ${h(money(sum(ps, p => p.lent)))} in total · paid back ${h(money(sum(ps, p => p.back)))}`}</span></div>
  <div class="toolbar">
    <input type="search" placeholder="Search by name" aria-label="Search by name" data-in="lentQ" value="${h(S.f.lentQ)}">
    <div class="seg small" role="group" aria-label="Show"><button class="${S.f.lentAll ? '' : 'on'}" data-act="lentAll" data-v="0" aria-pressed="${!S.f.lentAll}">Open</button><button class="${S.f.lentAll ? 'on' : ''}" data-act="lentAll" data-v="1" aria-pressed="${S.f.lentAll}">All</button></div>
  </div>
  <div id="people">${peopleHTML()}</div>
  <div class="more"><button class="btn" data-act="addType" data-t="${L.tab}">${I.plus} ${lent ? 'Lend money' : 'Record money I borrowed'}</button></div>`;
};

/* ---------- Reports ---------- */
const inRange = (arr, a, b) => arr.filter(r => r.Date && r.Date >= a && r.Date <= b);
const lastDay = ym => { const [y, m] = ym.split('-').map(Number); return `${ym}-${pad(new Date(y, m, 0).getDate())}`; };
const daysBetween = (a, b) => Math.round((new Date(b + 'T00:00') - new Date(a + 'T00:00')) / 864e5) + 1;
const monthsBetween = (a, b) => { const out = []; for (let m = a.slice(0, 7); m <= b.slice(0, 7) && out.length < 240; m = addMonths(m, 1)) out.push(m); return out; };
const catOf = r => r.Category || 'Other';
/* Left over = money still in hand: income − spent − put into savings − lent out.
   Money that comes back from a loan counts again: through Income ("Money back"), or directly when it wasn't added to Income.
   Savings without a date (an opening balance) are not taken off. */
const leftFrom = pick => sum(pick(S.D.Income), r => r.Amount) - sum(pick(S.D.Expenses), r => r.Amount)
  - sum(pick(S.D.Savings).filter(r => r.Date), r => r.Amount) - sum(pick(S.D.Lent).filter(r => r.Date), r => r.Amount)
  + sum(pick(S.D.Repayments).filter(r => !r.IncomeID), r => r.Amount);
const leftIn = (a, b) => leftFrom(arr => inRange(arr, a, b));
const leftInMonth = m => leftIn(`${m}-01`, lastDay(m));
const byCat = rows => rows.reduce((o, r) => { o[catOf(r)] = (o[catOf(r)] || 0) + r.Amount; return o; }, {});

/* The chosen period and the period just before it (same length) */
function reportRange() {
  const m = S.month, mode = S.rp.mode;
  if (mode === 'q') {
    const a = addMonths(m, -2);
    return { from: `${a}-01`, to: lastDay(m), pfrom: `${addMonths(a, -3)}-01`, pto: lastDay(addMonths(a, -1)),
      label: `${monthName(a, true)} – ${monthName(m)}`, prevLabel: 'the 3 months before', short: 'these 3 months' };
  }
  if (mode === 'year') {
    const y = +(S.year || m.slice(0, 4));
    return { from: `${y}-01-01`, to: `${y}-12-31`, pfrom: `${y - 1}-01-01`, pto: `${y - 1}-12-31`, label: String(y), prevLabel: String(y - 1), short: String(y), year: y };
  }
  if (mode === 'custom') {
    let a = S.rp.from || `${m}-01`, b = S.rp.to || today();
    if (a > b) [a, b] = [b, a];
    const n = daysBetween(a, b);
    return { from: a, to: b, pfrom: addDays(a, -n), pto: addDays(a, -1), label: `${fmtDate(a)} – ${fmtDate(b)}`,
      prevLabel: `the ${plural(n, 'day', 'days')} before`, short: 'this period' };
  }
  const pm = addMonths(m, -1);
  return { from: `${m}-01`, to: lastDay(m), pfrom: `${pm}-01`, pto: lastDay(pm), label: monthName(m),
    prevLabel: monthName(pm, true), short: m === thisMonth() ? 'this month' : monthName(m, true) };
}

function totalsIn(a, b) {
  const D = S.D, exp = inRange(D.Expenses, a, b), inc = inRange(D.Income, a, b);
  return {
    exp, inc, spent: sum(exp, r => r.Amount), income: sum(inc, r => r.Amount),
    saved: sum(inRange(D.Savings, a, b), r => r.Amount),
    lent: sum(inRange(D.Lent, a, b), r => r.Amount), borrowed: sum(inRange(D.Borrowed, a, b), r => r.Amount),
    gotBack: sum(inRange(D.Repayments, a, b), r => r.Amount), paidBack: sum(inRange(D.Paybacks, a, b), r => r.Amount),
    left: leftIn(a, b),
  };
}
const monthTotals = m => totalsIn(`${m}-01`, lastDay(m));

/* Months that have anything recorded, oldest first */
function activeMonths() {
  const set = new Set();
  ['Expenses', 'Income', 'Savings', 'Lent', 'Borrowed'].forEach(t => S.D[t].forEach(r => r.Date && set.add(r.Date.slice(0, 7))));
  return [...set].filter(m => m <= thisMonth()).sort();
}

function trendMonths(r) {
  if (S.rp.mode === 'year') return [...Array(12)].map((_, k) => `${r.year}-${pad(k + 1)}`);
  let ms = monthsBetween(r.from, r.to);
  if (ms.length < 6) { const end = ms[ms.length - 1]; ms = [-5, -4, -3, -2, -1, 0].map(o => addMonths(end, o)); }
  return ms.slice(-24);
}

/* Grouped bars per month. series: [{ key, cls, name }]; the first series gets a "highest" label. */
function barsChart(months, series, r, aria) {
  const data = months.map(m => ({ m, t: monthTotals(m) }));
  const max = Math.max(1, ...data.flatMap(d => series.map(x => d.t[x.key])));
  const n = months.length, W = 336, H = 190, top = 20, bottom = 26, gw = W / n, ch = H - top - bottom;
  const bw = Math.max(3, Math.min(16, (gw - 6) / series.length - 2));
  const k0 = series[0].key, peak = data.reduce((b, d) => d.t[k0] > b.t[k0] ? d : b, data[0]);
  const every = n > 16 ? 3 : n > 9 ? 2 : 1;
  const groups = data.map((d, i) => {
    const cx = i * gw + gw / 2, x0 = cx - (series.length * (bw + 2) - 2) / 2;
    const inR = d.m >= r.from.slice(0, 7) && d.m <= r.to.slice(0, 7);
    const bars = series.map((x, j) => {
      const v = d.t[x.key], hh = v ? Math.max(2, v / max * ch) : 0;
      return `<rect class="${x.cls}" x="${(x0 + j * (bw + 2)).toFixed(1)}" y="${(top + ch - hh).toFixed(1)}" width="${bw.toFixed(1)}" height="${hh.toFixed(1)}" rx="2"/>`;
    }).join('');
    const isPeak = d === peak && d.t[k0] > 0, gmax = Math.max(...series.map(x => d.t[x.key]));
    return `<g class="mgroup${inR ? ' in-range' : ''}" data-act="rpMonth" data-m="${d.m}" role="button" tabindex="0"
      aria-label="${h(monthName(d.m))}: ${h(series.map(x => `${x.name} ${money(d.t[x.key])}`).join(', '))}">
      <rect class="hit" x="${(i * gw + 1).toFixed(1)}" y="0" width="${(gw - 2).toFixed(1)}" height="${H}" rx="8"/>${bars}
      ${isPeak ? `<text class="t-peak ${series[0].cls}" x="${cx.toFixed(1)}" y="${(top + ch - Math.max(2, gmax / max * ch) - 6).toFixed(1)}" text-anchor="middle">${h(compact(d.t[k0]))}</text>` : ''}
      ${i % every === 0 || i === n - 1 ? `<text class="t-month" x="${cx.toFixed(1)}" y="${H - 8}" text-anchor="middle">${h(monthName(d.m, true))}${n > 12 || months[0].slice(0, 4) !== months[n - 1].slice(0, 4) ? (d.m.endsWith('-01') || i === 0 ? ` ’${d.m.slice(2, 4)}` : '') : ''}</text>` : ''}
    </g>`;
  }).join('');
  return `<svg viewBox="0 0 ${W} ${H}" class="chart" role="group" aria-label="${h(aria)}">
    <line class="axis" x1="0" x2="${W}" y1="${top + ch + .5}" y2="${top + ch + .5}"/>${groups}</svg>
    <div class="legend">${series.map(x => `<span><i class="l-${x.cls.slice(2)}"></i>${h(x.name)}</span>`).join('')}<span>Tap a month to open it</span></div>`;
}

/* Running total of spending, day by day, against the period before */
function paceChart(r) {
  if (r.from > today()) return '';
  const n = daysBetween(r.from, r.to), pn = daysBetween(r.pfrom, r.pto);
  if (n > 92) return '';
  const cum = (a, len) => { const by = new Array(len).fill(0); inRange(S.D.Expenses, a, addDays(a, len - 1)).forEach(e => { by[daysBetween(a, e.Date) - 1] += e.Amount; }); let t = 0; return by.map(v => (t += v)); };
  const live = r.to >= today(), stop = live ? daysBetween(r.from, today()) : n;
  const cur = cum(r.from, n).slice(0, stop), prev = cum(r.pfrom, pn);
  if (!cur[cur.length - 1] && !prev[prev.length - 1]) return '';
  const len = Math.max(n, pn), max = Math.max(1, ...cur, ...prev);
  const W = 336, H = 170, top = 12, bottom = 24, ch = H - top - bottom, Rm = 52;
  const x = i => (len > 1 ? i / (len - 1) : 0) * (W - Rm - 4) + 2, y = v => top + ch - v / max * ch;
  const pts = a => a.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(' ');
  const cEnd = cur[cur.length - 1] || 0, pEnd = prev[prev.length - 1] || 0;
  let yc = y(cEnd) + 4, yp = y(pEnd) + 4;
  if (Math.abs(yc - yp) < 13) { if (cEnd >= pEnd) yc = yp - 13; else yp = yc - 13; }
  const same = prev[Math.min(stop, pn) - 1] || 0;
  const sentence = live
    ? `By day ${stop}: <b>${h(money(cEnd))}</b> spent, vs <b>${h(money(same))}</b> by day ${Math.min(stop, pn)} of ${h(r.prevLabel)}.`
    : `Total: <b>${h(money(cEnd))}</b>, vs <b>${h(money(pEnd))}</b> in ${h(r.prevLabel)}.`;
  return `<section class="card span2"><h2 class="card-title">Spending pace <small>running total by day</small></h2>
    <svg viewBox="0 0 ${W} ${H}" class="chart" role="img" aria-label="Running total of spending. ${h(sentence.replace(/<[^>]+>/g, ''))}">
      <line class="grid" x1="0" x2="${W - Rm}" y1="${top + .5}" y2="${top + .5}"/><line class="grid" x1="0" x2="${W - Rm}" y1="${(top + ch / 2).toFixed(1)}" y2="${(top + ch / 2).toFixed(1)}"/>
      <line class="axis" x1="0" x2="${W - Rm}" y1="${top + ch + .5}" y2="${top + ch + .5}"/>
      <polyline class="pace-prev" points="${pts(prev)}"/>
      ${cur.length ? `<polygon class="pace-area" points="${x(0).toFixed(1)},${top + ch} ${pts(cur)} ${x(cur.length - 1).toFixed(1)},${top + ch}"/><polyline class="pace-cur" points="${pts(cur)}"/>
      <circle class="pace-dot" cx="${x(cur.length - 1).toFixed(1)}" cy="${y(cEnd).toFixed(1)}" r="3.5"/>` : ''}
      <text class="t-cur" x="${W - Rm + 6}" y="${yc.toFixed(1)}">${h(compact(cEnd))}</text>
      <text class="t-prev" x="${W - Rm + 6}" y="${yp.toFixed(1)}">${h(compact(pEnd))}</text>
      <text x="2" y="${H - 6}">Day 1</text><text x="${W - Rm}" y="${H - 6}" text-anchor="end">Day ${len}</text>
    </svg>
    <div class="legend"><span><i class="l-out"></i>${h(r.short[0].toUpperCase() + r.short.slice(1))}</span><span><i class="l-prev"></i>${h(r.prevLabel[0].toUpperCase() + r.prevLabel.slice(1))}</span></div>
    <p class="hint">${sentence}</p></section>`;
}

function categoryCompare(cur, prev, r) {
  const c = byCat(cur.exp), p = byCat(prev.exp);
  const keys = [...new Set([...Object.keys(c), ...Object.keys(p)])].sort((a, b) => (c[b] || 0) - (c[a] || 0) || (p[b] || 0) - (p[a] || 0));
  if (!keys.length) return '';
  const max = Math.max(...keys.map(k => Math.max(c[k] || 0, p[k] || 0)));
  return keys.map(k => {
    const a = c[k] || 0, b = p[k] || 0, d = Math.round((a - b) * 100) / 100;
    const ch = !b ? (a ? '<span class="delta bad">new</span>' : '')
      : !d ? '<span class="delta flat">same</span>'
      : `<span class="delta ${d > 0 ? 'bad' : 'good'}">${d > 0 ? '▲' : '▼'} ${h(money(Math.abs(d)))}</span>`;
    return `<div class="cmp-row"><span class="bar-top"><span class="bar-name">${catIcon(k)}${h(k)}</span><span class="amt">${h(money(a))}${ch}</span></span>
      <span class="bar"><i data-w="${(a / max * 100).toFixed(1)}"></i></span><span class="bar prev"><i data-w="${(b / max * 100).toFixed(1)}"></i></span></div>`;
  }).join('') + `<div class="legend"><span><i class="l-out"></i>${h(r.short[0].toUpperCase() + r.short.slice(1))}</span><span><i class="l-prev"></i>${h(r.prevLabel[0].toUpperCase() + r.prevLabel.slice(1))}</span></div>`;
}

function insights(r, cur, prev) {
  const out = [], B = v => `<b>${h(v)}</b>`;
  const add = (kind, icon, html) => out.push(`<li class="ins ins-${kind}"><span class="ins-ic">${icon}</span><span>${html}</span></li>`);
  const cal = ICON('<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>');
  const live = r.from <= today() && r.to >= today();
  const elapsed = live ? daysBetween(r.from, today()) : daysBetween(r.from, r.to);

  // Spending compared with the period before (same point in time when the period is still running)
  if (cur.spent || prev.spent) {
    const base = live ? totalsIn(r.pfrom, addDays(r.pfrom, elapsed - 1)).spent : prev.spent;
    const when = live ? `by this point in ${r.prevLabel}` : r.prevLabel;
    if (!base) add('info', I.receipt, `You spent ${B(money(cur.spent))} in ${h(r.short)}. Nothing was spent ${h(when)}, so there is nothing to compare.`);
    else {
      const d = cur.spent - base, pct = Math.round(Math.abs(d) / base * 100);
      if (Math.abs(d) < 1) add('info', I.receipt, `You spent about the same as ${h(when)}: ${B(money(cur.spent))}.`);
      else add(d > 0 ? 'bad' : 'good', d > 0 ? I.out : I.in, `You spent ${B(money(Math.abs(d)))} ${d > 0 ? 'more' : 'less'} than ${h(when)} (${pct}% ${d > 0 ? 'up' : 'down'}).`);
    }
  }
  // Against your usual month
  if (S.rp.mode === 'month') {
    const past = activeMonths().filter(m => m < S.month).slice(-6);
    if (past.length >= 2) {
      const avg = Math.round(sum(past, spentIn) / past.length);
      if (avg) {
        const pct = Math.round((cur.spent - avg) / avg * 100);
        add(pct > 10 ? 'bad' : pct < -10 ? 'good' : 'info', cal, `Your usual month (average of the last ${past.length}) is ${B(money(avg))}. ${h(r.short[0].toUpperCase() + r.short.slice(1))} is ${pct === 0 ? 'right on it' : `${Math.abs(pct)}% ${pct > 0 ? 'above' : 'below'} it`}${live ? ' so far' : ''}.`);
      }
    }
  }
  // Income vs spending
  if (cur.income) {
    const pct = Math.round(cur.spent / cur.income * 100);
    if (cur.spent > cur.income) add('bad', I.receipt, `You spent ${B(money(cur.spent - cur.income))} more than you earned.`);
    else add(pct > 80 ? 'bad' : 'good', I.coins, `You spent ${pct}% of your income.${cur.saved || cur.lent ? ` After ${[cur.saved ? `saving ${h(money(cur.saved))}` : '', cur.lent ? `lending ${h(money(cur.lent))}` : ''].filter(Boolean).join(' and ')},` : ''} ${B(money(cur.left))} is left in hand.`);
  } else if (cur.spent) add('info', I.coins, `No income recorded in ${h(r.short)}.`);
  // Savings
  if (cur.saved) add('good', I.coins, `You saved ${B(money(cur.saved))}${cur.income ? ` (${Math.round(cur.saved / cur.income * 100)}% of your income)` : ''}${prev.saved ? `, ${cur.saved >= prev.saved ? 'up' : 'down'} from ${h(money(prev.saved))} in ${h(r.prevLabel)}` : ''}.`);
  else if (cur.income) add('info', I.coins, `Nothing was added to savings in ${h(r.short)}.`);
  // Borrowing
  if (cur.borrowed) {
    const share = cur.income ? cur.borrowed / cur.income : 1, more = prev.borrowed && cur.borrowed > prev.borrowed;
    add(share >= .25 || more ? 'bad' : 'info', I.in, `You borrowed ${B(money(cur.borrowed))}${cur.income ? ` (${Math.round(share * 100)}% of your income)` : ''}${prev.borrowed ? `, ${more ? 'more' : 'less'} than ${h(money(prev.borrowed))} in ${h(r.prevLabel)}` : ''}.${share >= .25 ? ' That is a lot of borrowing.' : ''}`);
  }
  if (cur.paidBack) add('good', I.check, `You paid back ${B(money(cur.paidBack))} of what you owed.`);
  // Lending
  if (cur.lent) {
    const open = sum(inRange(S.D.Lent, r.from, r.to), owedOf);
    add(open ? 'info' : 'good', I.out, `You lent ${B(money(cur.lent))}. ${open ? `${B(money(open))} of it is still not back.` : 'All of it is back.'}`);
  }
  if (cur.gotBack) add('good', I.check, `${B(money(cur.gotBack))} came back from people who owed you.`);
  // Categories
  const c = byCat(cur.exp), p = byCat(prev.exp), ks = Object.keys(c).sort((a, b) => c[b] - c[a]);
  if (ks.length && cur.spent) add('info', catIcon(ks[0]) || I.receipt, `${B(ks[0])} was your biggest spend: ${B(money(c[ks[0]]))} (${Math.round(c[ks[0]] / cur.spent * 100)}% of spending).`);
  if (prev.spent && !live) {
    const rise = ks.map(k => [k, c[k] - (p[k] || 0)]).sort((a, b) => b[1] - a[1])[0];
    if (rise && rise[1] >= 1) add('bad', catIcon(rise[0]) || I.out, `${B(rise[0])} went up the most: ${B(money(rise[1]))} more than ${h(r.prevLabel)}.`);
  }
  // Biggest single expense and daily average
  if (cur.exp.length > 1) {
    const big = cur.exp.reduce((a, b) => b.Amount > a.Amount ? b : a);
    add('info', I.receipt, `Biggest single expense: ${B(money(big.Amount))} on ${h(fmtDate(big.Date))} (${h(big.Note || catOf(big))}).`);
  }
  if (cur.spent && elapsed > 1) add('info', cal, `On average you spent ${B(money(Math.round(cur.spent / elapsed)))} a day${live ? ' so far' : ''}.`);
  // Highest / lowest month ever
  const ms = activeMonths();
  if (ms.length >= 2) {
    const sp = ms.map(m => [m, spentIn(m)]), hi = sp.reduce((a, b) => b[1] > a[1] ? b : a);
    const done = sp.filter(([m]) => m < thisMonth()), lo = done.length ? done.reduce((a, b) => b[1] < a[1] ? b : a) : null;
    add('info', I.target, `Your highest spending month is ${B(monthName(hi[0]))} (${h(money(hi[1]))})${lo && lo[0] !== hi[0] ? `; the lowest is ${B(monthName(lo[0]))} (${h(money(lo[1]))})` : ''}.`);
  }
  return out.length ? `<ul class="insights">${out.join('')}</ul>` : '<p class="hint">Nothing recorded in this period yet.</p>';
}

function rankTable() {
  const ms = activeMonths();
  if (ms.length < 2) return '';
  const rows = ms.map(m => { const t = monthTotals(m); return { m, sp: t.spent, inc: t.income, sv: t.saved, left: t.left }; }).sort((a, b) => b.sp - a.sp);
  const done = rows.filter(x => x.m < thisMonth()), least = done.length > 1 ? done[done.length - 1].m : '';
  const shown = S.f.rankAll ? rows : rows.slice(0, 6);
  return `<section class="card span2"><h2 class="card-title">Months ranked by spending <small>most first</small></h2>
    <div class="tw"><table class="rank"><thead><tr><th>Month</th><th>Spent</th><th class="wide-only">Income</th><th>Left</th></tr></thead>
    <tbody>${shown.map((x, i) => `<tr class="${x.m === S.month && S.rp.mode === 'month' ? 'sel' : ''}" data-act="rpMonth" data-m="${x.m}" tabindex="0">
      <td><span class="rank-n">${rows.indexOf(x) + 1}</span>${h(monthName(x.m, true))} ${x.m.slice(0, 4)}${i === 0 ? '<span class="badge most">Most</span>' : ''}${x.m === least ? '<span class="badge least">Least</span>' : ''}${x.m === thisMonth() ? ' <small>so far</small>' : ''}</td>
      <td>${h(money(x.sp))}</td><td class="wide-only">${h(money(x.inc))}</td><td class="${x.left >= 0 ? 'c-in' : 'c-out'}">${h(money(x.left))}</td></tr>`).join('')}</tbody></table></div>
    ${rows.length > 6 ? `<div class="more"><button class="btn sm" data-act="rankAll">${S.f.rankAll ? 'Show top 6' : `Show all ${rows.length} months`}</button></div>` : ''}
  </section>`;
}

R.reports = () => {
  const mode = S.rp.mode, r = reportRange(), cur = totalsIn(r.from, r.to), prev = totalsIn(r.pfrom, r.pto);
  const modes = [['month', 'Month'], ['q', '3 months'], ['year', 'Year'], ['custom', 'Custom']];
  const years = yearsList();
  const picker = `<div class="seg rp-mode" role="group" aria-label="Report period">${modes.map(([k, l]) =>
      `<button class="${mode === k ? 'on' : ''}" data-act="rpMode" data-v="${k}" aria-pressed="${mode === k}">${l}</button>`).join('')}</div>
    ${mode === 'month' || mode === 'q' ? monthBar() : ''}
    ${mode === 'year' ? `<div class="rp-year card"><b>Year</b><select data-ch="pickYear" aria-label="Year">${years.map(x => `<option ${+x === r.year ? 'selected' : ''}>${x}</option>`).join('')}</select></div>` : ''}
    ${mode === 'custom' ? `<div class="rp-custom">
      <label class="field"><span>From</span><input type="date" value="${h(r.from)}" max="${today()}" data-ch="rpFrom"></label>
      <label class="field"><span>To</span><input type="date" value="${h(r.to)}" data-ch="rpTo"></label></div>` : ''}
    <p class="rp-range">${h(r.label)} · compared with ${h(r.prevLabel)}</p>`;
  const any = cur.spent || cur.income || cur.saved || cur.lent || cur.borrowed || prev.spent || prev.income;
  if (!any && !activeMonths().length) return picker + empty(I.receipt, 'Add a few entries and your reports will show up here.');
  const net = cur.left, pl = r.prevLabel;
  const months = trendMonths(r);
  const top = [...cur.exp].sort((a, b) => b.Amount - a.Amount).slice(0, 5);
  const hasLoans = months.some(m => { const t = monthTotals(m); return t.saved || t.lent || t.borrowed; });
  return picker + `
  <div class="kpis">
    ${kpi('Spent', money(cur.spent), 'c-out', delta(cur.spent, prev.spent, false, pl), '', false, I.receipt)}
    ${kpi('Income', money(cur.income), 'c-in', delta(cur.income, prev.income, true, pl), '', false, ICON('<path d="M12 4v11"/><path d="M7 10l5 5 5-5"/><path d="M4 19h16"/>'))}
    ${kpi('Left over', money(net), net >= 0 ? 'c-in' : 'c-out', 'after spending, saving &amp; lending', '', false, ICON('<path d="M4 7h16v12H4z"/><path d="M16 13h.01"/><path d="M4 7l12-4v4"/>'))}
    ${kpi('Saved', money(cur.saved), 'c-sv', delta(cur.saved, prev.saved, true, pl), '', false, I.coins)}
    ${kpi('Lent', money(cur.lent), 'c-lend', cur.gotBack ? `${h(money(cur.gotBack))} came back` : '', '', false, I.out)}
    ${kpi('Borrowed', money(cur.borrowed), 'c-borrow', delta(cur.borrowed, prev.borrowed, false, pl), '', false, I.in)}
  </div>
  <div class="rp-grid">
    <section class="card span2"><h2 class="card-title">Highlights <small>${h(r.label)}</small></h2>${insights(r, cur, prev)}</section>
    ${paceChart(r)}
    <section class="card span2"><h2 class="card-title">Income vs spent <small>by month</small></h2>
      ${barsChart(months, [{ key: 'spent', cls: 'b-out', name: 'Spent' }, { key: 'income', cls: 'b-in', name: 'Income' }], r, 'Income and spending by month')}
      <p class="hint">The number on top marks the month you spent the most.</p></section>
    ${cur.exp.length || prev.exp.length ? `<section class="card"><h2 class="card-title">Spending by category <small>vs ${h(pl)}</small></h2>${categoryCompare(cur, prev, r)}</section>` : ''}
    ${top.length ? `<section class="card list-wrap"><h2 class="card-title">Biggest expenses <small>${h(r.label)}</small></h2><div class="list">${top.map(x => itemHTML('Expenses', { ...x, showDate: true })).join('')}</div></section>` : ''}
    ${hasLoans ? `<section class="card span2"><h2 class="card-title">Saved, lent and borrowed <small>by month</small></h2>
      ${barsChart(months, [{ key: 'borrowed', cls: 'b-borrow', name: 'Borrowed' }, { key: 'lent', cls: 'b-lend', name: 'Lent' }, { key: 'saved', cls: 'b-sv', name: 'Saved' }], r, 'Saved, lent and borrowed by month')}
      <p class="hint">The number on top marks the month you borrowed the most.</p></section>` : ''}
    ${rankTable()}
  </div>`;
};

function peopleHTML() {
  const k = S.f.loanKind, L = LOANS[k], q = S.f.lentQ.toLowerCase().trim();
  const ps = people(k).filter(p => (S.f.lentAll || p.owes > 0 || q) && (!q || p.key.includes(q)));
  if (!ps.length) {
    const none = !S.D[L.tab].length;
    return empty(I.users, q ? 'No one found with that name.' : none
      ? (k === 'lent' ? 'Money you lend will show up here.' : 'Money you borrow will show up here.')
      : (k === 'lent' ? 'Nobody owes you anything right now. 🎉 Tap “All” to see returned loans.' : 'You don’t owe anyone right now. 🎉 Tap “All” to see returned loans.'));
  }
  return `<div class="card list">${ps.map(p => `<button class="item" data-act="person" data-k="${h(p.key)}" data-kind="${k}">
    <span class="avatar t-${L.tab} letter" aria-hidden="true">${h(initial(p.name))}</span>
    <span class="item-main"><span class="item-title">${h(p.name)}</span><span class="item-sub">${k === 'lent' ? 'Lent' : 'Borrowed'} ${h(money(p.lent))} · ${k === 'lent' ? 'got back' : 'paid back'} ${h(money(p.back))}</span></span>
    <span class="item-amt ${p.owes > 0 ? L.cls : 'c-in'}">${p.owes > 0 ? h(money(p.owes)) + `<small>${h(L.owesLabel)}</small>` : `<span class="pill ok">${I.check}Returned</span>`}</span>
  </button>`).join('')}</div>`;
}

R.search = () => `
  <div class="toolbar"><input type="search" id="q" placeholder="Search notes, categories, names, amounts" aria-label="Search" data-in="q" value="${h(S.f.q)}" enterkeyhint="search"></div>
  <div class="chips" role="group" aria-label="Filter">${[['all', 'All'], ['Expenses', 'Spent'], ['Income', 'Income'], ['Savings', 'Saved'], ['Loans', 'Loans']]
    .map(([k, l]) => `<button class="chip ${S.f.qType === k ? 'on' : ''}" data-act="qType" data-v="${k}" aria-pressed="${S.f.qType === k}">${l}</button>`).join('')}</div>
  <div id="results">${resultsHTML()}</div>`;

function resultsHTML() {
  const words = S.f.q.toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return empty(I.search, 'Type to search across everything you have recorded.');
  const LT = ['Lent', 'Repayments', 'Borrowed', 'Paybacks'];
  const tabs = S.f.qType === 'all' ? ['Expenses', 'Income', 'Savings', ...LT] : S.f.qType === 'Loans' ? LT : [S.f.qType];
  const hits = sortDesc(tabs.flatMap(t => S.D[t].map(r => ({ t, r, Date: r.Date })))
    .filter(({ r }) => {
      const hay = [r.Note, r.Category, r.Type, r.Name, String(r.Amount), fmtDate(r.Date), r.Date].join(' ').toLowerCase();
      return words.every(w => hay.includes(w));
    }));
  if (!hits.length) return empty(I.search, 'Nothing matches that search.');
  const shown = hits.slice(0, 150);
  return `<h2 class="section-title"><span>${plural(hits.length, 'result', 'results')}</span><span class="num">${h(money(sum(hits, x => x.r.Amount)))}</span></h2>
    <div class="card list">${shown.map(({ t, r }) => itemHTML(t, { ...r, showDate: true })).join('')}</div>
    ${hits.length > shown.length ? `<p class="hint">Showing the newest 150. Add more words to narrow it down.</p>` : ''}`;
}

R.settings = () => {
  const cur = document.documentElement.dataset.theme || 'system', lm = lockMinutes();
  return `
  <section class="card"><h2 class="card-title">Theme</h2>
    <div class="themes">${THEMES.map(([id, name]) => `<button class="theme-swatch ${cur === id ? 'on' : ''}" data-act="theme" data-v="${id}" aria-pressed="${cur === id}">
      <span class="sw sw-${id}"><i></i><i></i><i></i></span><span>${name}</span></button>`).join('')}</div>
    <p class="hint">Auto follows your phone's light or dark setting. Dusk is a soft dark theme that is easy on the eyes.</p>
  </section>
  <section class="card"><h2 class="card-title">Security</h2>
    <label class="field"><span>Lock after inactivity</span>
      <select data-ch="lockMin"><option value="0" ${lm === 0 ? 'selected' : ''}>Never</option>${[1, 2, 5, 10, 15].map(n => `<option value="${n}" ${n === lm ? 'selected' : ''}>${plural(n, 'minute', 'minutes')}</option>`).join('')}</select></label>
    <p class="hint">${lm ? 'The app also locks when it stays in the background for more than a minute. ' : ''}Locking wipes your data from memory; unlocking needs ${remembered() ? 'your fingerprint or screen lock' : 'your Google account'}.</p>
    <div class="cache-row">
      <span><b>Stay signed in on this device</b><small>${remembered() ? 'On: opens with your fingerprint or screen lock, even after closing the app.' : 'Off: opening the app needs Google sign-in.'}</small></span>
      ${remembered() ? '<button class="btn sm" data-act="rememberOff">Turn off</button>' : '<button class="btn sm primary" data-act="rememberOn">Turn on</button>'}
    </div>
    <div class="goal-actions"><button class="btn" data-act="lockNow">${I.lock} Lock now</button></div>
  </section>
  <section class="card"><h2 class="card-title">Spending categories</h2>${tagEditor('expenseCategories')}</section>
  <section class="card"><h2 class="card-title">Income types</h2>${tagEditor('incomeTypes')}</section>
  ${exportCard()}
  <section class="card"><h2 class="card-title">Your data</h2>
    <p class="hint">Everything is stored in your Google Sheet “${h(CONFIG.FILE_NAME)}”.</p>
    <div class="cache-row">
      <span><b>Saved copy on this device</b><small>Opens the app instantly. Encrypted with AES-256; the key stays in your Google Sheet, so it can't be read without signing in.</small></span>
      <div class="seg small" role="group" aria-label="Saved copy"><button class="${store.get('mm.cacheOff') === '1' ? '' : 'on'}" data-act="cacheOff" data-v="0">On</button><button class="${store.get('mm.cacheOff') === '1' ? 'on' : ''}" data-act="cacheOff" data-v="1">Off</button></div>
    </div>
    <div class="goal-actions"><a class="btn" href="https://docs.google.com/spreadsheets/d/${enc(S.sid || '')}/edit" target="_blank" rel="noopener noreferrer">${I.ext} Open sheet</a>
    <button class="btn" data-act="refresh">${I.refresh} Reload data</button></div>
  </section>
  <section class="card"><h2 class="card-title">Account</h2>
    <p>Signed in as <b>${h(S.email)}</b></p>
    <button class="btn danger" data-act="signOut">Sign out</button>
  </section>
  <p class="about">My Money ${h(CONFIG.VERSION)} · data stays in your Google Drive</p>`;
};

const EXPORT_TABS = [['Expenses', 'Spent'], ['Income', 'Income'], ['Savings', 'Saved'], ['Goals', 'Goals'], ['Lent', 'Lent'], ['Repayments', 'Lent – paid back'], ['Borrowed', 'Borrowed'], ['Paybacks', 'Borrowed – paid back']];

function exportCard() {
  const months = [...Array(12)].map((_, i) => addMonths(thisMonth(), -i));
  const years = [...new Set([thisMonth().slice(0, 4), ...['Income', 'Expenses', 'Savings'].flatMap(t => S.D[t].map(r => (r.Date || '').slice(0, 4))).filter(y => /^\d{4}$/.test(y))])].sort().reverse();
  return `<section class="card"><h2 class="card-title">Download your data</h2>
    <div class="dl-item">
      <span class="dl-ic q-in">${I.sheet}</span>
      <span class="dl-text"><b>Excel workbook</b><small>Everything, one sheet per tab, with totals and filters</small></span>
      <button class="btn" data-act="exportXlsx">${I.download} Excel</button>
    </div>
    <div class="dl-item">
      <span class="dl-ic q-out">${I.file}</span>
      <span class="dl-text"><b>PDF report</b><small>Summary, categories, loans, goals and every entry</small>
        <select id="report-period" aria-label="Report period">
          ${months.map(m => `<option value="m:${m}" ${m === S.month ? 'selected' : ''}>${h(monthName(m))}</option>`).join('')}
          ${years.map(y => `<option value="y:${y}">Whole year ${y}</option>`).join('')}
          <option value="a:">All time</option></select></span>
      <button class="btn" data-act="exportPdf">${I.download} PDF</button>
    </div>
    <div class="dl-item">
      <span class="dl-ic q-sv">${I.receipt}</span>
      <span class="dl-text"><b>CSV</b><small>One tab, for other apps. With a password it comes as a protected zip.</small>
        <select id="csv-tab" aria-label="Tab to download">${EXPORT_TABS.map(([t, l]) => `<option value="${t}">${l}</option>`).join('')}</select></span>
      <button class="btn" data-act="exportCsv">${I.download} CSV</button>
    </div>
    <p class="hint">You'll be asked for a password each time (or leave it empty for none). Files are made on this device and saved to your Downloads.</p>
  </section>`;
}

/* Downloads a file the browser builds (blob) without leaving the app. */
function saveBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = filename; a.rel = 'noopener';
  document.body.append(a); a.click();
  setTimeout(() => { URL.revokeObjectURL(url); a.remove(); }, 4000);
}

/* Asks for a password before every export. Any password is allowed, including none. Returns null if cancelled. */
function askPassword(what, note = '') {
  return new Promise(resolve => {
    const d = $('#ask');
    d.innerHTML = `<h2 id="ask-title">Protect this ${h(what)}?</h2>
      <p>Type a password to lock the file, or leave it empty to download without one.${note ? ' ' + h(note) : ''}</p>
      <label class="field"><span>Password (optional)</span>
        <input type="password" id="ask-pw" autocomplete="new-password" autocapitalize="off" spellcheck="false" maxlength="128" placeholder="No password"></label>
      <label class="check"><input type="checkbox" id="ask-show"><span>Show password</span></label>
      <p class="hint">Write it down: if you forget it, the file can't be opened (your data stays safe in your Google Sheet).</p>
      <div class="ask-actions"><button type="button" class="btn ghost" data-r="0">Cancel</button><button type="button" class="btn primary" data-r="1">${I.download} Download</button></div>`;
    let result = null;
    const pw = $('#ask-pw', d);
    $('#ask-show', d).onchange = e => { pw.type = e.target.checked ? 'text' : 'password'; };
    pw.onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); result = pw.value; d.close(); } };
    $$('[data-r]', d).forEach(b => { b.onclick = () => { result = b.dataset.r === '1' ? pw.value : null; d.close(); }; });
    d.onclose = () => { d.onclose = null; const v = result; pw.value = ''; resolve(v); };
    d.showModal();
    pw.focus();
  });
}

async function loadExporter() {
  if (window.MMExport) return;
  await new Promise((resolve, reject) => {
    const sc = document.createElement('script');
    sc.src = '/export.js?v=' + CONFIG.VERSION;
    sc.onload = resolve;
    sc.onerror = () => reject(new Error('Could not load the export tools. Check your internet connection.'));
    document.head.append(sc);
  });
}

async function runExport(what, note, fn) {
  const pw = await askPassword(what, note);
  if (pw === null) return;
  toast('Preparing your file…', { ms: 20000 });
  busy(true);
  try {
    await loadExporter();
    await fn(pw);
    toast(pw ? 'Downloaded · password protected' : 'Downloaded (no password)');
  } finally { busy(false); }
}

function tagEditor(key) {
  return `<div class="tags">${S.settings[key].map((c, i) => `<span class="tag">${h(c)}<button class="tag-x" data-act="tagDel" data-k="${key}" data-i="${i}" aria-label="Remove ${h(c)}">${I.x}</button></span>`).join('')}</div>
  <form class="tag-add" data-form="tagAdd" data-k="${key}"><input name="v" maxlength="30" placeholder="Add new" aria-label="New name" required><button class="btn" type="submit">Add</button></form>`;
}

/* ---------- Render & navigation ---------- */
function render() {
  if (!S.unlocked) return;
  const v = VIEWS[S.view] || VIEWS.home;
  $('#page-title').textContent = v.title;
  $$('.tabs [data-view]').forEach(b => {
    const on = b.dataset.view === S.view;
    b.classList.toggle('on', on);
    if (on) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
  });
  $('#fab').hidden = !v.fab;
  $('#view').innerHTML = R[S.view]();
  paintBars();
}
function paintBars() { $$('[data-w]').forEach(el => { el.style.width = Math.max(0, Math.min(100, +el.dataset.w || 0)) + '%'; }); }

function go(view) {
  if (!VIEWS[view]) return;
  if (view !== S.view) history.pushState({ view }, '');
  S.view = view;
  render();
  window.scrollTo(0, 0);
  if (view === 'search') $('#q')?.focus();
}
addEventListener('popstate', e => {
  if (!S.unlocked) return;
  if ($('#sheet').open) { $('#sheet').close(); }
  S.view = e.state?.view || 'home';
  render();
});

/* ---------- Dialogs ---------- */
function ask({ title, text, ok = 'OK', cancel = 'Cancel', danger = false, check = null }) {
  return new Promise(resolve => {
    const d = $('#ask');
    d.innerHTML = `<h2 id="ask-title">${h(title)}</h2><p>${h(text)}</p>
      ${check ? `<label class="check"><input type="checkbox" id="ask-check" ${check.checked ? 'checked' : ''}><span>${h(check.label)}</span></label>` : ''}
      <div class="ask-actions"><button type="button" class="btn ghost" data-r="0">${h(cancel)}</button><button type="button" class="btn ${danger ? 'danger-solid' : 'primary'}" data-r="1">${h(ok)}</button></div>`;
    let result = false;
    $$('[data-r]', d).forEach(b => { b.onclick = () => { result = b.dataset.r === '1'; d.close(); }; });
    d.onclose = () => {
      const checked = $('#ask-check', d)?.checked;
      d.onclose = null;
      resolve(check ? (result ? { checked } : false) : result);
    };
    d.showModal();
    $('[data-r="1"]', d).focus();
  });
}

let sheetSubmit = null;
function openSheet({ title, body, foot = '', onSubmit = null, focus = null }) {
  const d = $('#sheet');
  $('#sheet-title').textContent = title;
  $('#sheet-body').innerHTML = body;
  $('#sheet-foot').innerHTML = foot;
  sheetSubmit = onSubmit;
  if (!d.open) d.showModal();
  $('#sheet-body').scrollTop = 0;
  paintBars();
  if (focus) $(focus, d)?.focus();
}
function closeSheet() { const d = $('#sheet'); if (d.open) d.close(); sheetSubmit = null; }

/* ---------- Forms ---------- */
const radioChips = (name, list, val) => `<div class="chips wrap" role="radiogroup" aria-label="${h(name)}">${list.map((c, i) =>
  `<label class="chip"><input type="radio" name="${h(name)}" value="${h(c)}" ${(val ? c === val : i === 0) ? 'checked' : ''}><span>${catIcon(c)}${h(c)}</span></label>`).join('')}</div>`;

const amountField = (v, label = 'Amount') => `<label class="field"><span>${h(label)}</span>
  <span class="amount-input"><span>₹</span><input name="Amount" inputmode="decimal" placeholder="0" value="${v ? h(v) : ''}" aria-label="${h(label)} in rupees" required></span></label>`;
const textField = (name, label, v, ph, extra = '') => `<label class="field"><span>${h(label)}</span><input type="text" name="${name}" value="${h(v || '')}" placeholder="${h(ph || '')}" maxlength="200" ${extra}></label>`;
const dateField = (v, label = 'Date', optional = false) => `<label class="field"><span>${h(label)}${optional ? ' (optional)' : ''}</span><input type="date" name="Date" value="${h(v || '')}" max="2100-12-31" ${optional ? '' : 'required'}></label>`;

function withCurrent(list, val) { return val && !list.includes(val) ? [...list, val] : list; }

function entryForm(t, rec = null, preset = {}) {
  const v = rec || { Date: today(), ...preset };
  let body = rec ? '' : `<div class="seg" role="group" aria-label="Type of entry">${FORM_TYPES.map(([k, l]) =>
    `<button type="button" class="${k === t ? 'on' : ''}" data-act="switchType" data-t="${k}" aria-pressed="${k === t}">${l}</button>`).join('')}</div>`;
  if (t === 'Lent' || t === 'Borrowed') {
    const names = [...new Set([...S.D.Lent, ...S.D.Borrowed].map(l => clean(l.Name)).filter(Boolean))].sort();
    body += textField('Name', LOANS[kindOf(t)].who, v.Name, 'Name', 'list="names-dl" required autocapitalize="words"') +
      `<datalist id="names-dl">${names.map(n => `<option value="${h(n)}">`).join('')}</datalist>`;
  }
  body += amountField(rec ? v.Amount : '');
  if (t === 'Expenses') body += `<div class="field"><span>Category</span>${radioChips('Category', withCurrent(S.settings.expenseCategories, v.Category), v.Category || S.lastCat)}</div>`;
  if (t === 'Income') body += `<div class="field"><span>Type</span>${radioChips('Type', withCurrent(S.settings.incomeTypes, v.Type), v.Type || S.lastType)}</div>`;
  const ph = { Expenses: 'What for? e.g. Milk', Income: 'e.g. December salary', Savings: 'e.g. FD, or existing savings', Lent: 'Optional', Borrowed: 'Optional, e.g. for rent' }[t];
  body += textField('Note', 'Note', v.Note, ph);
  body += dateField(v.Date, 'Date', t === 'Savings');
  if (!rec) body += `<p class="hint">Tip: you can type sums like 120+45 in the amount.</p>`;
  const foot = rec
    ? `<button type="button" class="btn danger" data-act="deleteEntry" data-t="${t}" data-id="${h(rec.ID)}">${I.trash} Delete</button><button type="submit" class="btn primary">Save changes</button>`
    : `<button type="submit" class="btn primary">Save</button>`;
  const titles = { Expenses: ['Add expense', 'Edit expense'], Income: ['Add income', 'Edit income'], Savings: ['Add savings', 'Edit savings'], Lent: LOANS.lent.addTitle, Borrowed: LOANS.borrowed.addTitle };
  openSheet({
    title: titles[t][rec ? 1 : 0], body, foot,
    focus: rec ? null : ((t === 'Lent' || t === 'Borrowed') && !preset.Name ? '[name=Name]' : '[name=Amount]'),
    onSubmit: fd => submitEntry(t, rec, fd),
  });
}

function readAmount(fd, max = null) {
  const a = parseAmount(fd.get('Amount'));
  if (!(a > 0) || a > 1e10) throw new Error('Enter an amount greater than 0. You can also type sums like 120+45.');
  if (max != null && a > max + 0.001) throw new Error(`That is more than what is still owed (${money(max)}).`);
  return a;
}
function readDate(fd, optional) {
  const d = String(fd.get('Date') || '');
  if (!d) { if (optional) return ''; throw new Error('Pick a date.'); }
  if (!/^\d{4}-\d{2}-\d{2}$/.test(d)) throw new Error('That date does not look right.');
  return d;
}

async function submitEntry(t, rec, fd) {
  const Amount = readAmount(fd), Date = readDate(fd, t === 'Savings'), Note = clean(fd.get('Note'));
  let f;
  if (t === 'Expenses') { f = { Date, Amount, Category: clean(fd.get('Category')) || 'Other', Note }; S.lastCat = f.Category; }
  else if (t === 'Income') { f = { Date, Amount, Type: clean(fd.get('Type')) || 'Other', Note }; S.lastType = f.Type; }
  else if (t === 'Savings') f = { Date, Amount, Note };
  else {
    const Name = clean(fd.get('Name'));
    if (!Name) throw new Error(t === 'Lent' ? 'Enter who borrowed the money.' : 'Enter who you borrowed from.');
    f = { Date, Name, Amount, Note };
    if (rec && Amount < repaidOf(rec)) throw new Error(`${money(repaidOf(rec))} has already been paid back, so the amount can't be lower than that.`);
  }
  if (rec) {
    const oldName = rec.Name;
    await updateRec(t, rec, f);
    if ((t === 'Lent' || t === 'Borrowed') && oldName !== f.Name) for (const p of repaymentsOf(rec)) await updateRec(LOANS[kindOf(t)].pay, p, { Name: f.Name });
    closeSheet(); render(); toast('Changes saved');
  } else {
    await addRec(t, (t === 'Lent' || t === 'Borrowed') ? { ...f, Repaid: 0 } : f);
    closeSheet(); render();
    const what = t === 'Expenses' ? ` · ${f.Category}` : t === 'Lent' ? ` lent to ${f.Name}` : t === 'Borrowed' ? ` borrowed from ${f.Name}` : '';
    toast(`Saved ${money(Amount)}${what}`);
  }
}

function findRec(t, id) { return S.D[t]?.find(r => r.ID === id); }

async function deleteEntry(t, rec) {
  if (t === 'Lent' || t === 'Borrowed') {
    const reps = repaymentsOf(rec), L = LOANS[kindOf(t)];
    const what = t === 'Lent' ? `Lent ${money(rec.Amount)} to ${rec.Name}` : `Borrowed ${money(rec.Amount)} from ${rec.Name}`;
    const ok = await ask({ title: 'Delete this loan?', text: `${what} on ${fmtDate(rec.Date)}.${reps.length ? ` Its ${plural(reps.length, 'payment', 'payments')} will be deleted too (${t === 'Lent' ? 'income' : 'spent'} entries stay).` : ''}`, ok: 'Delete', danger: true });
    if (!ok) return;
    await deleteRecs([{ t, rec }, ...reps.map(r => ({ t: L.pay, rec: r }))]);
    closeSheet(); render(); toast('Loan deleted');
    return;
  }
  const ok = await ask({ title: 'Delete this entry?', text: `${money(rec.Amount)}${rec.Note ? ' · ' + rec.Note : ''} · ${fmtDate(rec.Date)}`, ok: 'Delete', danger: true });
  if (!ok) return;
  const copy = { ...rec, _raw: [...rec._raw] };
  await deleteRecs([{ t, rec }]);
  closeSheet(); render();
  toast('Entry deleted', { action: 'Undo', onAction: async () => { await appendRecs(t, [copy]); render(); toast('Restored'); } });
}

/* Loans: one person's detail */
function openPerson(k, key) {
  const L = LOANS[k], lent = k === 'lent';
  const p = people(k).find(x => x.key === key);
  if (!p) { closeSheet(); render(); return; }
  const loans = sortDesc(p.loans);
  const reps = sortDesc(p.loans.flatMap(repaymentsOf));
  const body = `
    <div class="summary3"><div><small>${lent ? 'Lent' : 'Borrowed'}</small><b>${h(money(p.lent))}</b></div><div><small>${lent ? 'Got back' : 'Paid back'}</small><b class="c-in">${h(money(p.back))}</b></div><div><small>${lent ? 'Still owes you' : 'You still owe'}</small><b class="${L.cls}">${h(money(p.owes))}</b></div></div>
    <h3 class="section-title">${lent ? 'Loans' : 'Borrowings'}</h3>
    ${loans.map(l => { const o = owedOf(l), ret = returnedOn(l); return `<div class="loan ${o > 0 ? '' : 'done'}">
      <div class="loan-top"><div><b class="num">${h(money(l.Amount))}</b><div class="kpi-sub">${h(fmtDate(l.Date))}${l.Note ? ' · ' + h(l.Note) : ''}</div></div>
      <div class="num">${o > 0 ? `<b class="${L.cls}">${h(money(o))} ${lent ? 'owed' : 'to pay'}</b>` : `<span class="pill ok">${I.check}Returned${ret ? ' ' + h(fmtDate(ret)) : ''}</span>`}</div></div>
      <div class="loan-actions">${o > 0 ? `<button type="button" class="btn sm primary" data-act="markReturned" data-kind="${k}" data-id="${h(l.ID)}">${I.check} Mark returned</button>
        <button type="button" class="btn sm" data-act="repay" data-kind="${k}" data-id="${h(l.ID)}">${lent ? I.back : I.out} ${h(L.payVerb)}</button>` : ''}
      <button type="button" class="btn sm ghost" data-act="edit" data-t="${L.tab}" data-id="${h(l.ID)}">${I.edit} Edit</button></div></div>`; }).join('')}
    <h3 class="section-title">${h(L.payHist)}</h3>
    ${reps.length ? `<div class="list card">${reps.map(r => `<button type="button" class="item" data-act="repDel" data-kind="${k}" data-id="${h(r.ID)}">
      <span class="avatar t-${L.pay}" aria-hidden="true">${I.check}</span>
      <span class="item-main"><span class="item-title">${h(fmtDate(r.Date))}</span><span class="item-sub">${h(r.Note || (lent ? 'Paid back to you' : 'You paid back'))}</span></span>
      <span class="item-amt ${lent ? 'c-in' : 'c-borrow'}">${lent ? '+' : ''}${h(money(r.Amount))}</span></button>`).join('')}</div><p class="hint">Tap a payment to delete it (for example if you marked something returned by mistake).</p>`
      : `<p class="hint">Nothing paid back yet.</p>`}`;
  openSheet({ title: p.name, body, foot: `<button type="button" class="btn primary" data-act="addType" data-t="${L.tab}" data-name="${h(p.name)}">${I.plus} ${lent ? 'Lend more' : 'Borrow more'}</button>` });
}

/* Saves a payment against a loan and keeps the sheet's Repaid column up to date. */
async function recordPayment(loan, { Date, Amount, Note, link }) {
  const k = kindOf(loan._t), L = LOANS[k];
  let linkId = '';
  if (link) {
    linkId = k === 'lent'
      ? (await addRec('Income', { Date, Amount, Type: 'Money back', Note: loan.Name + (Note ? ' · ' + Note : '') })).ID
      : (await addRec('Expenses', { Date, Amount, Category: 'Loan repayment', Note: `Paid back ${loan.Name}` + (Note ? ' · ' + Note : '') })).ID;
  }
  await addRec(L.pay, { Date, [L.fk]: loan.ID, Name: loan.Name, Amount, Note, [L.linkCol]: linkId });
  await updateRec(L.tab, loan, { Repaid: repaidOf(loan) });
}

function repayForm(loan) {
  const k = kindOf(loan._t), L = LOANS[k], o = owedOf(loan);
  openSheet({
    title: L.payTitle(loan.Name),
    body: `<p class="hint">${k === 'lent' ? 'Lent' : 'Borrowed'} ${h(money(loan.Amount))} on ${h(fmtDate(loan.Date))} · ${h(money(o))} ${k === 'lent' ? 'still owed' : 'still to pay'}</p>
      ${amountField(o)}${dateField(today())}${textField('Note', 'Note', '', 'Optional, e.g. paid by cash')}
      <label class="check"><input type="checkbox" name="link" ${L.linkDefault ? 'checked' : ''}><span>${h(L.linkLabel)}</span></label>`,
    foot: `<button type="button" class="btn" data-act="person" data-kind="${k}" data-k="${h(personKey(loan.Name))}">Back</button><button type="submit" class="btn primary">Save</button>`,
    focus: '[name=Amount]',
    onSubmit: async fd => {
      const Amount = readAmount(fd, o), Date = readDate(fd), Note = clean(fd.get('Note'));
      await recordPayment(loan, { Date, Amount, Note, link: !!fd.get('link') });
      render(); openPerson(k, personKey(loan.Name));
      toast(k === 'lent' ? `${money(Amount)} recorded from ${loan.Name}` : `${money(Amount)} paid back to ${loan.Name}`);
    },
  });
}

async function markReturned(loan) {
  const k = kindOf(loan._t), L = LOANS[k], o = owedOf(loan);
  if (!(o > 0)) return;
  const r = await ask({
    title: 'Mark as returned?',
    text: k === 'lent' ? `${loan.Name} gave back the remaining ${money(o)} today. The loan stays in your history, marked returned.`
      : `You paid back the remaining ${money(o)} to ${loan.Name} today. It stays in your history, marked returned.`,
    ok: 'Mark returned', check: { label: L.linkLabel, checked: L.linkDefault },
  });
  if (!r) return;
  await recordPayment(loan, { Date: today(), Amount: o, Note: 'Marked as returned', link: r.checked });
  render(); openPerson(k, personKey(loan.Name));
  toast(k === 'lent' ? `Marked returned · ${loan.Name}` : `Marked as paid back · ${loan.Name}`);
}

/* Goals */
function goalForm(goal = null) {
  openSheet({
    title: goal ? 'Edit goal' : 'New goal',
    body: textField('Name', 'Goal', goal?.Name, 'e.g. New phone', 'required') +
      `<label class="field"><span>Amount needed</span><span class="amount-input"><span>₹</span><input name="Target" inputmode="decimal" placeholder="0" value="${goal ? h(goal.Target) : ''}" required></span></label>` +
      `<label class="field"><span>Already saved for it</span><span class="amount-input"><span>₹</span><input name="Saved" inputmode="decimal" placeholder="0" value="${goal ? h(goal.Saved) : ''}"></span></label>`,
    foot: goal
      ? `<button type="button" class="btn danger" data-act="deleteGoal" data-id="${h(goal.ID)}">${I.trash} Delete</button><button type="submit" class="btn primary">Save changes</button>`
      : `<button type="submit" class="btn primary">Create goal</button>`,
    focus: goal ? null : '[name=Name]',
    onSubmit: async fd => {
      const Name = clean(fd.get('Name')), Target = parseAmount(fd.get('Target'));
      const Saved = String(fd.get('Saved') || '').trim() ? parseAmount(fd.get('Saved')) : 0;
      if (!Name) throw new Error('Give the goal a name.');
      if (!(Target > 0)) throw new Error('Enter how much you need (more than 0).');
      if (!(Saved >= 0)) throw new Error('The saved amount does not look right.');
      if (goal) await updateRec('Goals', goal, { Name, Target, Saved });
      else await addRec('Goals', { Name, Target, Saved });
      closeSheet(); render(); toast(goal ? 'Goal updated' : 'Goal created');
    },
  });
}

function goalAddForm(goal) {
  openSheet({
    title: `Add to “${goal.Name}”`,
    body: `<p class="hint">${h(money(goal.Saved))} of ${h(money(goal.Target))} saved</p>${amountField('')}${dateField(today())}
      <label class="check"><input type="checkbox" name="toSavings" checked><span>Also record it in Savings</span></label>`,
    foot: `<button type="submit" class="btn primary">Add</button>`,
    focus: '[name=Amount]',
    onSubmit: async fd => {
      const Amount = readAmount(fd), Date = readDate(fd);
      await updateRec('Goals', goal, { Saved: Math.round((goal.Saved + Amount) * 100) / 100 });
      if (fd.get('toSavings')) await addRec('Savings', { Date, Amount, Note: 'Goal: ' + goal.Name });
      closeSheet(); render(); toast(`${money(Amount)} added to ${goal.Name}`);
    },
  });
}

/* ---------- Actions (all clicks go through here; no inline handlers, so the strict CSP holds) ---------- */
const ACT = {
  unlock: () => unlockFlow(),
  pickFile: () => pickFlow(),
  switchAccount: () => { S.tok = null; S.tokExp = 0; S.email = null; S.col = {}; S.head = {}; S.sid = null; S.cacheKey = null; setGate('signin'); },
  nav: el => { closeSheet(); go(el.dataset.view); },
  refresh: async () => { await loadAll(); render(); await saveCache(); toast('Up to date'); },
  unlockDevice: () => deviceUnlock(),
  sync: async () => { await requestToken(''); hideSyncBar(); await loadAll(); render(); await saveCache(); toast('Synced with your sheet'); },
  rememberOn: async () => { const strong = await enableRemember(); render(); toast(strong ? 'This device will open with your fingerprint.' : 'This device will open with your fingerprint or screen lock.'); },
  rememberOff: async () => {
    if (!await ask({ title: 'Stop staying signed in?', text: 'Next time this device will ask you to sign in with Google.', ok: 'Turn off' })) return;
    await forgetDevice(); render(); toast('This device will ask for Google sign-in next time');
  },
  clearCache: async () => { await IDB.clear(); toast('Saved copy removed from this device'); },
  cacheOff: async el => { const off = el.dataset.v === '1'; store.set('mm.cacheOff', off ? '1' : '0'); if (off) await IDB.clear(); else await saveCache(); render(); toast(off ? 'This device will no longer keep a saved copy' : 'Saved copy turned on'); },
  month: el => { const n = addMonths(S.month, +el.dataset.d); if (n <= thisMonth()) { S.month = n; render(); } },
  setMonth: el => { S.month = el.dataset.m; S.year = S.month.slice(0, 4); render(); },
  rpMode: el => {
    S.rp.mode = el.dataset.v;
    if (S.rp.mode === 'custom' && !S.rp.from) { S.rp.from = `${S.month}-01`; S.rp.to = lastDay(S.month) < today() ? lastDay(S.month) : today(); }
    if (S.rp.mode === 'year') S.year = S.year || S.month.slice(0, 4);
    render();
  },
  rpMonth: el => { S.month = el.dataset.m; S.year = S.month.slice(0, 4); S.rp.mode = 'month'; render(); window.scrollTo(0, 0); },
  rankAll: () => { S.f.rankAll = !S.f.rankAll; render(); },
  goSpentCat: el => { S.f.spentCat = el.dataset.v; go('spent'); },
  spentCatHere: el => { S.f.spentCat = S.f.spentCat === el.dataset.v ? '' : el.dataset.v; render(); },
  incTypeHere: el => { S.f.incType = S.f.incType === el.dataset.v ? '' : el.dataset.v; render(); },
  moreSaved: () => { S.f.savedLimit += 40; render(); },
  lentAll: el => { S.f.lentAll = el.dataset.v === '1'; render(); },
  qType: el => { S.f.qType = el.dataset.v; render(); },
  add: () => entryForm(S.view === 'lent' ? LOANS[S.f.loanKind].tab : (VIEWS[S.view]?.fab || 'Expenses')),
  addType: el => entryForm(el.dataset.t, null, el.dataset.name ? { Name: el.dataset.name } : {}),
  loanKind: el => { S.f.loanKind = el.dataset.v; render(); },
  markReturned: async el => { const loan = findRec(LOANS[el.dataset.kind].tab, el.dataset.id); if (!loan) throw new Stale(); await markReturned(loan); },
  switchType: el => entryForm(el.dataset.t),
  closeSheet: () => closeSheet(),
  edit: el => {
    const t = el.dataset.t, rec = findRec(t, el.dataset.id);
    if (!rec) throw new Stale();
    if (t === 'Repayments' || t === 'Paybacks') {
      const k = kindOf(t), loan = findRec(LOANS[k].tab, rec[LOANS[k].fk]);
      if (loan) { S.f.loanKind = k; return openPerson(k, personKey(loan.Name)); }
      return;
    }
    entryForm(t, rec);
  },
  deleteEntry: async el => { const rec = findRec(el.dataset.t, el.dataset.id); if (!rec) throw new Stale(); await deleteEntry(el.dataset.t, rec); },
  person: el => openPerson(el.dataset.kind || S.f.loanKind, el.dataset.k),
  repay: el => { const loan = findRec(LOANS[el.dataset.kind].tab, el.dataset.id); if (!loan) throw new Stale(); repayForm(loan); },
  repDel: async el => {
    const k = el.dataset.kind, L = LOANS[k];
    const rep = findRec(L.pay, el.dataset.id); if (!rep) throw new Stale();
    const linked = rep[L.linkCol] ? findRec(L.link, rep[L.linkCol]) : null;
    const r = await ask({
      title: 'Delete this payment?', text: `${money(rep.Amount)} · ${rep.Name} · ${fmtDate(rep.Date)}`, ok: 'Delete', danger: true,
      check: linked ? { label: k === 'lent' ? 'Also delete the matching “Money back” income entry' : 'Also delete the matching “Loan repayment” spent entry', checked: true } : null,
    });
    if (!r) return;
    await deleteRecs([{ t: L.pay, rec: rep }, ...(linked && r.checked ? [{ t: L.link, rec: linked }] : [])]);
    const loan = findRec(L.tab, rep[L.fk]);
    if (loan) await updateRec(L.tab, loan, { Repaid: repaidOf(loan) });
    render(); openPerson(k, personKey(rep.Name)); toast('Payment deleted');
  },
  newGoal: () => goalForm(),
  editGoal: el => { const g = findRec('Goals', el.dataset.id); if (!g) throw new Stale(); goalForm(g); },
  goalAdd: el => { const g = findRec('Goals', el.dataset.id); if (!g) throw new Stale(); goalAddForm(g); },
  deleteGoal: async el => {
    const g = findRec('Goals', el.dataset.id); if (!g) throw new Stale();
    if (!await ask({ title: 'Delete this goal?', text: `“${g.Name}”. Your Savings entries stay as they are.`, ok: 'Delete', danger: true })) return;
    await deleteRecs([{ t: 'Goals', rec: g }]); closeSheet(); render(); toast('Goal deleted');
  },
  theme: el => { applyTheme(el.dataset.v); render(); },
  tagDel: async el => {
    const k = el.dataset.k, list = [...S.settings[k]];
    if (list.length <= 1) throw new Error('Keep at least one.');
    list.splice(+el.dataset.i, 1);
    await saveSetting(k, JSON.stringify(list)); render();
  },
  lockNow: () => lock(),
  signOut: () => signOut(),
  exportXlsx: () => runExport('Excel file', 'Excel and LibreOffice can open protected files; Google Sheets cannot.', pw => MMExport.excel(pw)),
  exportPdf: () => { const period = $('#report-period').value; return runExport('PDF', '', pw => MMExport.pdf(period, pw)); },
  exportCsv: () => {
    const t = $('#csv-tab').value, label = EXPORT_TABS.find(([k]) => k === t)?.[1] || t;
    return runExport('CSV', 'With a password the CSV comes inside an encrypted zip; open it with 7-Zip or WinRAR (Windows) or ZArchiver (Android).', pw => MMExport.csv(t, label, pw));
  },
};
const CH = {
  pickMonth: el => { if (/^\d{4}-\d{2}$/.test(el.value) && el.value <= thisMonth()) { S.month = el.value; render(); } },
  pickYear: el => { S.year = el.value; render(); },
  rpFrom: el => { if (/^\d{4}-\d{2}-\d{2}$/.test(el.value)) { S.rp.from = el.value; render(); } },
  rpTo: el => { if (/^\d{4}-\d{2}-\d{2}$/.test(el.value)) { S.rp.to = el.value; render(); } },
  lockMin: el => { store.set('mm.lockMin', el.value); armIdle(); render(); toast(+el.value ? `Locks after ${plural(+el.value, 'minute', 'minutes')} of inactivity` : 'Auto-lock turned off'); },
};
const IN = {
  q: el => { S.f.q = el.value; $('#results').innerHTML = resultsHTML(); },
  lentQ: el => { S.f.lentQ = el.value; $('#people').innerHTML = peopleHTML(); },
};
const FORMS = {
  tagAdd: async (form, fd) => {
    const k = form.dataset.k, v = clean(fd.get('v')).slice(0, 30);
    if (!v) return;
    if (S.settings[k].some(x => x.toLowerCase() === v.toLowerCase())) throw new Error(`“${v}” is already in the list.`);
    await saveSetting(k, JSON.stringify([...S.settings[k], v])); render();
  },
};

function bindEvents() {
  document.addEventListener('click', e => {
    const el = e.target.closest('[data-act]');
    if (!el || el.disabled) return;
    const fn = ACT[el.dataset.act];
    if (!fn) return;
    e.preventDefault();
    run(() => fn(el, e));
  });
  document.addEventListener('keydown', e => {
    if ((e.key === 'Enter' || e.key === ' ') && e.target.matches('g[data-act], tr[data-act]')) { e.preventDefault(); e.target.dispatchEvent(new MouseEvent('click', { bubbles: true })); }
  });
  document.addEventListener('input', e => { const el = e.target.closest('[data-in]'); if (el) IN[el.dataset.in]?.(el); });
  document.addEventListener('change', e => { const el = e.target.closest('[data-ch]'); if (el) run(() => CH[el.dataset.ch]?.(el)); });
  document.addEventListener('submit', e => {
    e.preventDefault();
    const form = e.target;
    if (form.id === 'sheet-form') {
      if (!sheetSubmit) return;
      const btn = $('button[type=submit]', form);
      if (btn?.disabled) return;
      if (btn) btn.disabled = true;
      run(() => sheetSubmit(new FormData(form))).finally(() => { if (btn) btn.disabled = false; });
    } else if (form.dataset.form && FORMS[form.dataset.form]) {
      run(() => FORMS[form.dataset.form](form, new FormData(form)));
    }
  });
  $('#sheet').addEventListener('close', () => { sheetSubmit = null; S.personOpen = null; });
}

/* ---------- Themes ---------- */
function applyTheme(t) {
  if (!THEMES.some(([id]) => id === t)) t = 'system';
  document.documentElement.dataset.theme = t;
  store.set('mm.theme', t);
  syncThemeColor();
}
function syncThemeColor() {
  const bg = getComputedStyle(document.documentElement).getPropertyValue('--bg').trim();
  if (bg) $('meta[name="theme-color"]').setAttribute('content', bg);
}
matchMedia('(prefers-color-scheme: dark)').addEventListener?.('change', syncThemeColor);

/* ---------- Lock, unlock, sign out ---------- */
const lockMinutes = () => {
  const v = store.get('mm.lockMin');
  if (v !== null && [0, 1, 2, 5, 10, 15].includes(+v)) return +v;
  return remembered() ? 0 : CONFIG.LOCK_IDLE_MIN; // 0 = never (default when this device stays signed in)
};
let idleT, hiddenT, hiddenAt = 0, lastActive = Date.now(), lastArm = 0;

function armIdle() {
  clearTimeout(idleT);
  if (S.unlocked && lockMinutes()) idleT = setTimeout(() => lock(), lockMinutes() * 60000);
}
function poke() {
  lastActive = Date.now();
  if (lastActive - lastArm > 2000) { lastArm = lastActive; armIdle(); }
}

function setGate(mode, msg) {
  const btn = $('#gate-btn');
  const text = {
    signin: ['Sign in with Google to open your Finance Tracker sheet.', 'Sign in with Google'],
    remembered: ['Use your fingerprint or screen lock to open My Money.', 'Unlock'],
    locked: ['Locked to keep your money details private.', 'Unlock'],
    loading: ['Opening your sheet…', 'Please wait…'],
    pick: ['', `Choose "${CONFIG.FILE_NAME}" from Drive`],
  }[mode];
  btn.dataset.act = mode === 'pick' ? 'pickFile' : mode === 'remembered' ? 'unlockDevice' : 'unlock';
  $('#gate-msg').textContent = msg || text[0];
  btn.textContent = text[1];
  btn.disabled = mode === 'loading' || (mode !== 'remembered' && !S.tc);
  const alt = $('#gate-alt');
  alt.hidden = !(mode === 'pick' || mode === 'remembered');
  alt.innerHTML = mode === 'pick' ? '<button class="btn ghost" data-act="switchAccount">Use a different Google account</button>'
    : mode === 'remembered' ? '<button class="btn ghost" data-act="unlock">Sign in with Google instead</button>' : '';
}

function showGate(mode) {
  $('#app').hidden = true;
  $('#gate').hidden = false;
  setGate(mode);
}

function lock() {
  if (!S.unlocked) return;
  S.unlocked = false;
  S.tok = null; S.tokExp = 0; // the token is simply forgotten; it expires on Google's side within the hour
  S.D = {}; S.cacheKey = null;
  clearTimeout(idleT); clearTimeout(hiddenT); clearTimeout(cacheTimer);
  $$('dialog[open]').forEach(d => d.close());
  $('#view').replaceChildren();
  $('#print')?.replaceChildren();
  document.body.classList.remove('printing');
  hideToast();
  hideSyncBar();
  S.devKey = null;
  showGate(remembered() ? 'remembered' : 'locked');
}

async function unlockFlow() {
  $('#gate-err').textContent = '';
  const btn = $('#gate-btn');
  btn.disabled = true;
  try {
    await requestToken(S.email ? '' : 'select_account'); // first, so the tap still counts for the pop-up
    setGate('loading');
    const res = await fetch(USERINFO, { headers: { Authorization: 'Bearer ' + S.tok }, cache: 'no-store', referrerPolicy: 'no-referrer' });
    if (!res.ok) throw new Error('Could not read your Google account. Please try again.');
    const u = await res.json();
    const email = String(u.email || '').toLowerCase();
    if (!(u.email_verified === true || u.email_verified === 'true') || !CONFIG.OWNER_EMAILS.map(e => e.toLowerCase()).includes(email)) {
      await revokeToken();
      S.email = null;
      throw new Error('This Google account is not allowed to use this app.');
    }
    if (S.email && S.email !== email) { S.col = {}; S.head = {}; S.sid = null; S.cacheKey = null; } // switched account
    S.email = email;
    await enterApp();
  } catch (e) { gateFail(e); }
}

async function enterApp() {
  let cached = null;
  try { cached = await openFromCache(); } catch (e) { if (e?.silent) throw e; cached = null; }
  if (!cached) {
    S.loading = true;
    try {
      if (!S.col.Income || !S.sid) { await openFile(); await ensureSchema(); }
      await loadAll();
      await saveCache();
    } finally { S.loading = false; }
  }
  showApp();
  if (cached?.stale) backgroundRefresh();
  offerRemember();
}

function showApp() {
  S.unlocked = true;
  $('#gate').hidden = true;
  $('#app').hidden = false;
  if (!history.state) history.replaceState({ view: S.view }, '');
  render();
  armIdle();
}

/* After a Google sign-in, offer once per device to stay signed in. */
async function offerRemember() {
  if (remembered() || store.get('mm.rememberAsked') === '1' || !await deviceLockAvailable()) return;
  store.set('mm.rememberAsked', '1');
  const ok = await ask({
    title: 'Stay signed in on this device?',
    text: 'Next time, open My Money with your fingerprint or screen lock instead of signing in to Google. You can turn this off in Settings.',
    ok: 'Yes, use fingerprint', cancel: 'Not now',
  });
  if (!ok) return;
  await run(async () => {
    const strong = await enableRemember();
    render();
    toast(strong ? 'Done. This device will open with your fingerprint.' : 'Done. This device will open with your fingerprint or screen lock.');
  });
}

/* The sheet changed somewhere else since the cache was saved: fetch fresh data without blocking the screen. */
async function backgroundRefresh() {
  try {
    await loadAll();
    if (!S.unlocked) return;
    render();
    await saveCache();
  } catch (e) {
    if (!e?.silent) toast('Showing saved data. Could not check your sheet for changes — tap ↻ to try again.', { ms: 6000 });
  }
}

function gateFail(e) {
  if (e?.needPick) { // keep the token: the picker needs it
    setGate('pick', `This account (${S.email}) can't see your "${CONFIG.FILE_NAME}" sheet yet. If it's shared with this account, choose it once and the app will remember it.`);
    return;
  }
  S.tok = null; S.tokExp = 0; S.D = {}; S.unlocked = false; S.cacheKey = null;
  setGate(remembered() ? 'remembered' : S.email ? 'locked' : 'signin');
  if (!e?.silent) $('#gate-err').textContent = friendly(e);
}

async function pickFlow() {
  $('#gate-err').textContent = '';
  try {
    const id = await pickSheet();
    if (!id) return;
    setGate('loading');
    if (!await ownedByPrimary(id)) {
      setGate('pick');
      $('#gate-err').textContent = `That file isn't the one owned by ${CONFIG.PRIMARY_EMAIL}. Choose the "${CONFIG.FILE_NAME}" shared by that account (look under "Shared with me").`;
      return;
    }
    S.sid = id;
    store.set(sidKey(), id);
    await loadMeta();
    await ensureSchema();
    await enterApp();
  } catch (e) {
    store.del(sidKey());
    if (e?.needPick || e?.silent) return gateFail(e);
    setGate('pick');
    $('#gate-err').textContent = friendly(e);
  }
}

async function signOut() {
  const ok = await ask({ title: 'Sign out?', text: 'You will need to sign in with Google again next time. Your data stays safe in your Google Sheet.', ok: 'Sign out', danger: true });
  if (!ok) return;
  await revokeToken();
  await forgetDevice();
  await IDB.clear();
  store.del('mm.rememberAsked');
  try { Object.keys(localStorage).filter(k => k.startsWith('mm.sid')).forEach(k => store.del(k)); } catch { /* storage blocked */ }
  location.replace('/');
}

/* ---------- Start ---------- */
const configMissing = () => !/\.apps\.googleusercontent\.com$/.test(CONFIG.CLIENT_ID) || !CONFIG.OWNER_EMAILS.length;

async function boot() {
  syncThemeColor();
  if (configMissing()) {
    showGate('signin');
    $('#gate-btn').disabled = true;
    $('#gate-err').textContent = 'Setup needed: copy public/config.example.js to public/config.js and fill in your Google client ID and emails (see README "Setup").';
    return;
  }
  bindEvents();
  ['pointerdown', 'keydown', 'wheel', 'touchstart'].forEach(ev => addEventListener(ev, poke, { capture: true, passive: true }));
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) {
      document.body.classList.add('veiled'); // hides money details in the recent-apps preview
      hiddenAt = Date.now();
      if (S.unlocked && lockMinutes()) hiddenT = setTimeout(() => lock(), CONFIG.LOCK_HIDDEN_SEC * 1000);
    } else {
      clearTimeout(hiddenT);
      const now = Date.now();
      if (S.unlocked && lockMinutes() && ((hiddenAt && now - hiddenAt > CONFIG.LOCK_HIDDEN_SEC * 1000) || now - lastActive > lockMinutes() * 60000)) lock();
      hiddenAt = 0;
      document.body.classList.remove('veiled');
      if (S.unlocked) poke();
    }
  });
  if ('serviceWorker' in navigator && window.isSecureContext) navigator.serviceWorker.register('/sw.js').catch(() => { /* app still works without it */ });
  const rec = remembered() ? await IDB.get('remember') : null;
  if (remembered() && !rec) store.del('mm.remember');
  showGate(rec ? 'remembered' : 'signin');
  if (rec) { S.email = rec.email; if (document.hasFocus()) deviceUnlock(); }
  try {
    await whenGis();
    initAuth();
    if (!rec && !S.unlocked) setGate('signin');
    else if (rec && !S.unlocked && $('#gate-btn').textContent === 'Unlock') setGate('remembered');
  } catch (e) {
    if (!rec) $('#gate-err').textContent = friendly(e);
  }
}

boot();
