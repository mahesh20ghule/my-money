"""Test harness for My Money: serves public/ locally, signs in through the fake Google, runs cases in parallel."""
import functools, http.server, json, os, pathlib, socketserver, sys, threading, time, traceback
from datetime import date
from mock_google import Sheet, install

ROOT = pathlib.Path(__file__).resolve().parent.parent
PUBLIC = ROOT / 'public'
OUT = ROOT / 'tests' / 'out'
PRIMARY = 'owner@example.com'
SECOND = 'second@example.com'
TEST_CONFIG = f"""window.MM_CONFIG = Object.freeze({{
  CLIENT_ID: 'test-client.apps.googleusercontent.com',
  OWNER_EMAILS: ['{PRIMARY}', '{SECOND}'],
  PRIMARY_EMAIL: '{PRIMARY}',
  PICKER_API_KEY: '',
  APP_ID: '',
}});"""

# ---------------------------------------------------------------- dates relative to today
TODAY = date.today()


def ym(offset=0):
    y, m = TODAY.year, TODAY.month + offset
    while m < 1: m += 12; y -= 1
    while m > 12: m -= 12; y += 1
    return f'{y}-{m:02d}'


def d(offset=0, day=1):
    return f'{ym(offset)}-{day:02d}'


M0, M1, M2, M3 = ym(0), ym(-1), ym(-2), ym(-3)
TODAY_ISO = TODAY.isoformat()


def inr(v):
    """Same as the app's money(): Indian grouping, decimals only when needed, − for negatives."""
    neg = v < 0; v = round(abs(v) + 1e-9, 2)
    whole, frac = f'{v:.2f}'.split('.')
    if len(whole) > 3:
        head, tail, parts = whole[:-3], whole[-3:], []
        while len(head) > 2: parts.insert(0, head[-2:]); head = head[:-2]
        if head: parts.insert(0, head)
        whole = ','.join(parts + [tail])
    frac = frac.rstrip('0')
    return ('−₹' if neg else '₹') + whole + ('.' + frac if frac else '')


# ---------------------------------------------------------------- sample sheets
HEAD = {
    'Income': ['Date', 'Amount', 'Type', 'Note', 'ID'],
    'Expenses': ['Date', 'Amount', 'Category', 'Note', 'ID'],
    'Savings': ['Date', 'Amount', 'Note', 'ID'],
    'Goals': ['Name', 'Target', 'Saved', 'ID'],
    'Lent': ['Date', 'Name', 'Amount', 'Repaid', 'Note', 'ID'],
    'Repayments': ['Date', 'LentID', 'Name', 'Amount', 'Note', 'IncomeID', 'ID'],
    'Borrowed': ['Date', 'Name', 'Amount', 'Repaid', 'Note', 'ID'],
    'Paybacks': ['Date', 'BorrowedID', 'Name', 'Amount', 'Note', 'ExpenseID', 'ID'],
    'Settings': ['Key', 'Value'],
}


def empty_data():
    t = {k: [list(v)] for k, v in HEAD.items()}
    t['Settings'].append(['repaymentsMigrated', '1'])
    return t


def rich_data():
    """Six months of realistic data. Current-month entries are dated the 1st so they never fall in the future."""
    t = empty_data()
    t['Income'] += [
        [d(0), 50000, 'Salary', 'Salary', 'i0'], [d(0), 5000, 'Freelance', 'Logo work', 'i0b'],
        [d(-1), 48000, 'Salary', '', 'i1'], [d(-2), 48000, 'Salary', '', 'i2'], [d(-3), 45000, 'Salary', '', 'i3'],
    ]
    t['Expenses'] += [
        [d(0), 300, 'Food', 'Milk', 'e0a'], [d(0), 9000, 'Rent', '', 'e0b'], [d(0), 150, 'Transport', 'Auto', 'e0c'],
        [d(-1, 2), 1200, 'Food', '', 'e1a'], [d(-1, 2), 9000, 'Rent', '', 'e1b'], [d(-1, 15), 4000, 'Shopping', 'Shoes', 'e1c'], [d(-1, 20), 1500, 'Bills', 'Electricity', 'e1d'],
        [d(-2, 2), 9000, 'Rent', '', 'e2a'], [d(-2, 10), 6000, 'Entertainment', 'Goa trip', 'e2b'], [d(-2, 12), 900, 'Food', '', 'e2c'],
        [d(-3, 2), 9000, 'Rent', '', 'e3a'], [d(-3, 9), 1000, 'Food', '', 'e3b'],
    ]
    t['Savings'] += [['', 84000, 'Already saved', 's0'], [d(0), 20000, 'for bike', 's1'], [d(-1, 5), 5000, '', 's2']]
    t['Goals'] += [['New bike', 140000, 104000, 'g1'], ['Phone', 20000, 20000, 'g2']]
    t['Lent'] += [
        [d(-1, 28), 'Amit Rao', 4485, 0, '', 'l1'], [d(0), 'amit rao', 1500, 0, '', 'l2'],
        [d(-1, 28), 'Vikram', 1410, 0, 'Lunch', 'l3'], [d(-2, 3), 'Ravi', 2000, 2000, 'Bike repair', 'l4'],
    ]
    t['Repayments'] += [[d(-1, 3), 'l4', 'Ravi', 2000, '', '', 'r1']]
    t['Borrowed'] += [[d(-1, 10), 'Suresh', 10000, 4000, 'Deposit', 'b1']]
    t['Paybacks'] += [[d(0), 'b1', 'Suresh', 4000, '', '', 'p1']]
    return t


def make(data):
    if data == 'rich': return Sheet(rich_data())
    if data == 'empty': return Sheet(empty_data())
    if isinstance(data, Sheet): return data
    if callable(data): return Sheet(data())
    return Sheet(data)


# ---------------------------------------------------------------- registry
CASES = []


def case(cid, area, title, expected):
    def deco(fn):
        CASES.append({'id': cid, 'area': area, 'title': title, 'expected': expected, 'fn': fn})
        return fn
    return deco


class Fail(AssertionError):
    pass


def check(cond, msg='check failed'):
    if not cond: raise Fail(msg)


# ---------------------------------------------------------------- per-test context
class Ctx:
    def __init__(self, browser, base):
        self.browser, self.base = browser, base
        self.contexts = []
        self.errors, self.csp = [], []
        self.page = self.sheet = None

    def open(self, data='rich', email=PRIMARY, viewport=(412, 915), mobile=True, signin=True, local=None,
             verified=True, files=None, config=TEST_CONFIG, fail=None, sw=False, init=None, create_ok=True, dpr=1):
        ctx = self.browser.new_context(viewport={'width': viewport[0], 'height': viewport[1]}, is_mobile=mobile, has_touch=mobile,
                                       accept_downloads=True, service_workers='allow' if sw else 'block', device_scale_factor=dpr)
        self.contexts.append(ctx)
        self.vw = viewport[0]
        page = ctx.new_page()
        page.on('pageerror', lambda e: self.errors.append(str(e)))
        page.on('console', lambda m: self.csp.append(m.text) if ('Content Security Policy' in m.text or 'Refused to' in m.text) else None)
        if config is not None:
            page.route('**/config.js', lambda r: r.fulfill(status=200, content_type='application/javascript', body=config))
        else:
            page.route('**/config.js', lambda r: r.fulfill(status=404, body=''))
        if local:
            page.add_init_script('(() => { try { const v = ' + json.dumps(local) + '; for (const k in v) localStorage.setItem(k, v[k]); } catch {} })();')
        if init:
            page.add_init_script(init)
        self.sheet = make(data)
        self.fail = fail if fail is not None else {}
        self.mstate = install(page, self.sheet, email=email, verified=verified, fail=self.fail, files=files)
        self.page = page
        page.goto(self.base + '/')
        if signin:
            self.signin(create_ok=create_ok)
        return page

    def signin(self, create_ok=True, wait_app=True):
        p = self.page
        p.wait_for_selector('#gate-btn:not([disabled])', timeout=8000)
        p.click('#gate-btn')
        if not wait_app: return
        t0 = time.time()
        while time.time() - t0 < 8:
            if p.is_visible('#app'): break
            if p.evaluate("!!document.querySelector('#ask[open]')"):
                p.click('#ask [data-r="1"]' if create_ok else '#ask [data-r="0"]')
                if not create_ok: return
            p.wait_for_timeout(50)
        check(p.is_visible('#app'), 'app did not open after sign-in: ' + p.inner_text('#gate-err'))
        self.idle()

    # ---------- waiting
    def idle(self, extra=60):
        """Wait until the app has no request in flight."""
        p = self.page
        t0 = time.time()
        p.wait_for_timeout(30)
        while time.time() - t0 < 10:
            try:
                if not p.evaluate("!!document.body && document.body.classList.contains('busy')"): break
            except Exception:
                pass  # page is navigating
            p.wait_for_timeout(30)
        p.wait_for_timeout(extra)

    def until(self, fn, timeout=6, msg='timed out'):
        t0 = time.time()
        while time.time() - t0 < timeout:
            try:
                if fn(): return True
            except Exception: pass
            self.page.wait_for_timeout(50)
        raise Fail(msg)

    # ---------- reading
    def text(self, sel='#view'):
        return self.page.inner_text(sel)

    def toast(self):
        return self.page.inner_text('#toast')

    def title(self):
        return self.page.inner_text('#page-title')

    def js(self, expr, arg=None):
        return self.page.evaluate(expr, arg) if arg is not None else self.page.evaluate(expr)

    def sheet_open(self):
        return self.js("!!document.querySelector('#sheet[open]')")

    def ask_open(self):
        return self.js("!!document.querySelector('#ask[open]')")

    def gate(self):
        return self.page.is_visible('#gate')

    # ---------- doing
    def nav(self, view):
        self.page.click(f'.tabs [data-view={view}]' if view in ('home', 'spent', 'income', 'saved', 'lent', 'reports') else f'.top-actions [data-view={view}]')
        self.page.wait_for_timeout(60)

    def click(self, sel, wait=60):
        self.page.click(sel)
        self.idle(wait)

    def quick(self, t):
        """Open the add form for tab t from the Overview quick buttons."""
        if self.js('S.view') != 'home': self.nav('home')
        self.page.click(f'.quick [data-t={t}]')
        self.page.wait_for_selector('#sheet[open]')

    def fill(self, **f):
        p = self.page
        for k, v in f.items():
            if k in ('Category', 'Type'):
                p.locator(f'#sheet-body label.chip:has(input[name={k}][value="{v}"])').click()
            elif k == 'link':
                box = p.locator('#sheet-body input[name=link]')
                if box.is_checked() != v: box.click()
            else:
                p.fill(f'#sheet-body [name={k}]', str(v))

    def submit(self, wait=80):
        self.page.click('#sheet-foot button[type=submit]')
        self.idle(wait)

    def add(self, t, **f):
        self.quick(t)
        self.fill(**f)
        self.submit()

    def ask(self, ok=True, check_box=None):
        p = self.page
        p.wait_for_selector('#ask[open]', timeout=5000)
        if check_box is not None:
            box = p.locator('#ask-check')
            if box.is_checked() != check_box: box.click()
        p.click('#ask [data-r="1"]' if ok else '#ask [data-r="0"]')
        self.idle()

    def item(self, text):
        """Click the list item containing text."""
        self.page.locator('#view .item', has_text=text).first.click()
        self.page.wait_for_timeout(80)

    def no_overflow(self):
        """Nothing wider than the real screen. (Phone emulation silently widens the page to fit, so compare with the set width.)"""
        return self.js("document.documentElement.scrollWidth") <= self.vw + 1

    def close(self):
        for c in self.contexts:
            try: c.close()
            except Exception: pass


# ---------------------------------------------------------------- local web server
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()


def serve():
    handler = functools.partial(Quiet, directory=str(PUBLIC))
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f'http://localhost:{srv.server_address[1]}'  # passkeys need a host name, not an IP


# ---------------------------------------------------------------- running
def run_one(browser, base, c):
    ctx = Ctx(browser, base)
    t0 = time.time()
    status, msg = 'PASS', ''
    try:
        c['fn'](ctx)
        if ctx.errors: status, msg = 'FAIL', 'page error: ' + ctx.errors[0][:300]
        elif ctx.csp: status, msg = 'FAIL', 'CSP violation: ' + ctx.csp[0][:300]
    except Exception as e:
        status = 'FAIL'
        msg = (str(e) or e.__class__.__name__).split('\n')[0][:400]
        if not isinstance(e, Fail): msg = f'{e.__class__.__name__}: {msg}'
        try:
            OUT.mkdir(exist_ok=True)
            if ctx.page: ctx.page.screenshot(path=str(OUT / f"fail-{c['id']}.png"))
        except Exception: pass
        if os.environ.get('MM_TRACE'): traceback.print_exc()
    finally:
        ctx.close()
    return {'id': c['id'], 'area': c['area'], 'title': c['title'], 'expected': c['expected'],
            'status': status, 'message': msg, 'seconds': round(time.time() - t0, 2)}


def worker(args):
    ids, base = args
    from playwright.sync_api import sync_playwright
    by_id = {c['id']: c for c in CASES}
    out = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for i in ids:
            r = run_one(browser, base, by_id[i])
            out.append(r)
            print(f"{r['status']} {r['id']:<10} {r['title'][:70]}" + (f"  -> {r['message'][:160]}" if r['status'] != 'PASS' else ''), flush=True)
        browser.close()
    return out
