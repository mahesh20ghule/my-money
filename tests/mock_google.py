"""Fake Google for testing My Money locally: sign-in (GIS), Picker, Drive and Sheets APIs.
Nothing leaves the machine. Every request the app makes to Google is answered here, from an in-memory sheet."""
import json, re, urllib.parse

GIS_STUB = r"""
window.__tokCount = 0;
window.google = { accounts: { oauth2: {
  initTokenClient(cfg) { return { requestAccessToken(o) { window.__lastReq = o; setTimeout(() => {
      if (window.__failNext) { const t = window.__failNext; window.__failNext = null; cfg.error_callback({ type: t }); return; }
      window.__tokCount++; cfg.callback({ access_token: 'tok' + window.__tokCount, expires_in: 3599, scope: cfg.scope }); }, 30); } }; },
  hasGrantedAllScopes() { return !window.__noScope; },
  revoke(t, cb) { window.__revoked = t; cb && cb(); },
} } };
"""

PICKER_STUB = r"""
window.gapi = { load(name, o) { const P = { ViewId: { SPREADSHEETS: 's' }, DocsViewMode: { LIST: 'l' }, Action: { PICKED: 'picked', CANCEL: 'cancel' } };
  P.DocsView = function () { const v = { setOwnedByMe: () => v, setIncludeFolders: () => v, setMode: () => v }; return v; };
  P.PickerBuilder = function () { const b = {}; let cb; ['setTitle','setAppId','setDeveloperKey','setOAuthToken','addView'].forEach(k => b[k] = (x) => { if (k === 'setDeveloperKey') window.__pickerKey = x; return b; });
    b.setCallback = f => { cb = f; return b; }; b.build = () => ({ setVisible() { window.__pickerShown = true; setTimeout(() => cb(window.__pickCancel ? { action: 'cancel' } : { action: 'picked', docs: [{ id: window.__pickId || 'SID' }] }), 30); } }); return b; };
  window.google.picker = P; setTimeout(o.callback, 10); } };
"""


class Sheet:
    """An in-memory Google Sheet: {tab: [[row], ...]} with row 1 as the header."""

    def __init__(self, tabs):
        self.tabs = {t: [list(r) for r in rows] for t, rows in tabs.items()}
        self.ids = {t: i + 1 for i, t in enumerate(tabs)}
        self.log = []      # (method, path, query, body)
        self.ver = 0       # bumps on every write: used as Drive modifiedTime

    @staticmethod
    def col_num(s):
        n = 0
        for ch in s: n = n * 26 + ord(ch) - 64
        return n

    def parse(self, a1):
        m = re.match(r"^'((?:[^']|'')+)'!(.*)$", a1) or re.match(r"^([^!]+)!(.*)$", a1)
        tab = m.group(1).replace("''", "'"); ref = m.group(2)
        parts = ref.split(':')

        def cell(p):
            mm = re.match(r'^([A-Z]*)(\d*)$', p); c, r = mm.group(1), mm.group(2)
            return (self.col_num(c) if c else None, int(r) if r else None)
        a = cell(parts[0]); b = cell(parts[1]) if len(parts) > 1 else a
        return tab, a, b

    def grid(self, tab):
        return self.tabs.setdefault(tab, [])

    def get(self, a1):
        tab, (c1, r1), (c2, r2) = self.parse(a1)
        g = self.grid(tab)
        r1 = r1 or 1; r2 = r2 or len(g); c1 = c1 or 1; c2 = c2 or 26
        out = []
        for r in range(r1, min(r2, len(g)) + 1):
            row = g[r - 1][c1 - 1:c2]
            while row and row[-1] in ('', None): row = row[:-1]
            out.append(row)
        while out and not out[-1]: out.pop()
        return {'range': a1, 'majorDimension': 'ROWS', **({'values': out} if out else {})}

    def put(self, a1, values):
        self.ver += 1
        tab, (c1, r1), _ = self.parse(a1)
        g = self.grid(tab)
        for i, row in enumerate(values):
            rr = (r1 or 1) + i
            while len(g) < rr: g.append([])
            line = g[rr - 1]
            for j, v in enumerate(row):
                cc = (c1 or 1) + j
                while len(line) < cc: line.append('')
                line[cc - 1] = v

    def append(self, a1, values):
        self.ver += 1
        tab, _, _ = self.parse(a1)
        g = self.grid(tab)
        while g and not any(str(x).strip() for x in g[-1]): g.pop()
        for row in values: g.append(list(row))

    # helpers for tests
    def rows(self, tab):
        return self.tabs.get(tab, [[]])[1:]

    def header(self, tab):
        return self.tabs.get(tab, [[]])[0]

    def col(self, tab, name):
        h = [str(x).lower() for x in self.header(tab)]
        i = h.index(name.lower())
        return [r[i] if i < len(r) else '' for r in self.rows(tab)]

    def setting(self, key):
        for r in self.rows('Settings'):
            if r and r[0] == key: return r[1] if len(r) > 1 else ''
        return None


def install(page, sheet, email='owner@example.com', verified=True, fail=None, files=None):
    """Route every Google URL the app uses to the fake. fail: {'status': 500} fails the next call once,
    {'net': True} drops the next call, {'expire_once': True} answers 401 once (expired token)."""
    fail = fail if fail is not None else {}
    all_files = [{'id': 'SID', 'owner': 'owner@example.com'}, {'id': 'OWN2', 'owner': 'second@example.com'}]
    state = {'visible': [{'id': 'SID', 'owner': 'owner@example.com'}] if files is None else files}

    def handle(route):
        req = route.request
        url = urllib.parse.urlparse(req.url)
        qs = urllib.parse.parse_qs(url.query)
        body = json.loads(req.post_data) if req.post_data else None
        path = urllib.parse.unquote(url.path)
        sheet.log.append((req.method, path, urllib.parse.unquote(url.query), body))

        def ok(obj, status=200):
            route.fulfill(status=status, content_type='application/json', body=json.dumps(obj), headers={'access-control-allow-origin': '*'})
        if req.method == 'OPTIONS':
            return route.fulfill(status=204, headers={'access-control-allow-origin': '*', 'access-control-allow-headers': '*', 'access-control-allow-methods': '*'})
        if fail.get('net'):
            fail.pop('net'); return route.abort('internetdisconnected')
        if fail.get('status'):
            s = fail.pop('status'); return ok({'error': {'message': 'mock failure'}}, s)
        auth = req.headers.get('authorization', '')
        if url.netloc != 'oauth2.googleapis.com' and not auth.startswith('Bearer tok'):
            return ok({'error': {'message': 'no auth'}}, 401)
        if fail.get('expire_once') and 'spreadsheets' in path:
            fail.pop('expire_once'); return ok({'error': {'message': 'expired'}}, 401)
        if url.netloc == 'www.googleapis.com' and path.endswith('/userinfo'):
            return ok({'email': email, 'email_verified': verified})
        if url.netloc == 'www.googleapis.com' and path.startswith('/drive/v3/files/'):
            fid = path.split('/')[4]
            f = [x for x in all_files if x['id'] == fid]
            if not f: return ok({'error': {'message': 'not found'}}, 404)
            return ok({'id': fid, 'trashed': False, 'modifiedTime': f'2026-12-03T00:00:00.{sheet.ver:03d}Z', 'owners': [{'emailAddress': f[0]['owner']}]})
        if url.netloc == 'www.googleapis.com' and path == '/drive/v3/files':
            q = qs.get('q', [''])[0]
            m = re.search(r"'([^']+)' in owners", q)
            out = [x for x in state['visible'] if not m or x['owner'] == m.group(1)]
            return ok({'files': [{'id': x['id'], 'name': 'Finance Tracker'} for x in out]})
        if url.netloc == 'sheets.googleapis.com' and path == '/v4/spreadsheets' and req.method == 'POST':
            sheet.ver += 1
            for s in body.get('sheets', []):
                t = s['properties']['title']
                if t not in sheet.tabs: sheet.tabs[t] = []; sheet.ids[t] = max(sheet.ids.values() or [0]) + 1
            state['visible'] = [{'id': 'SID', 'owner': 'owner@example.com'}]
            sheet.created = True
            return ok({'spreadsheetId': 'SID'})
        m = re.match(r'^/v4/spreadsheets/SID(.*)$', path)
        if url.netloc != 'sheets.googleapis.com' or not m:
            return ok({'error': {'message': 'unknown ' + req.url}}, 404)
        rest = m.group(1)
        if rest == '' and req.method == 'GET':
            return ok({'sheets': [{'properties': {'sheetId': sheet.ids[t], 'title': t}} for t in sheet.tabs]})
        if rest == ':batchUpdate':
            sheet.ver += 1
            for rq in body['requests']:
                if 'addSheet' in rq:
                    t = rq['addSheet']['properties']['title']; sheet.tabs[t] = []; sheet.ids[t] = max(sheet.ids.values() or [0]) + 1
                elif 'deleteDimension' in rq:
                    r = rq['deleteDimension']['range']; t = [k for k, v in sheet.ids.items() if v == r['sheetId']][0]
                    del sheet.tabs[t][r['startIndex']:r['endIndex']]
            return ok({'replies': []})
        if rest == '/values:batchGet':
            return ok({'valueRanges': [sheet.get(a) for a in qs['ranges']]})
        if rest == '/values:batchUpdate':
            for d in body['data']: sheet.put(d['range'], d['values'])
            return ok({})
        m2 = re.match(r'^/values/(.+?)(:append)?$', rest)
        if m2:
            a1 = m2.group(1)
            if m2.group(2): sheet.append(a1, body['values']); return ok({})
            if req.method == 'PUT': sheet.put(a1, body['values']); return ok({})
            return ok(sheet.get(a1))
        return ok({'error': {'message': 'unhandled ' + rest}}, 400)

    page.route('https://apis.google.com/js/api.js', lambda r: r.fulfill(status=200, content_type='application/javascript', body=PICKER_STUB))
    page.route('https://accounts.google.com/gsi/client', lambda r: r.fulfill(status=200, content_type='application/javascript', body=GIS_STUB))
    for host in ['https://sheets.googleapis.com/**', 'https://www.googleapis.com/**', 'https://oauth2.googleapis.com/**']:
        page.route(host, handle)
    return state
