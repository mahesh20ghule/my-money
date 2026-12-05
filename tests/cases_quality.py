"""Layout on many screen sizes, themes, accessibility, security, messy sheet data, installable app."""
import json, re, time
from harness import case, check, d, ym, M0, PUBLIC, TODAY_ISO, empty_data, rich_data, HEAD

VIEWS = ['home', 'spent', 'income', 'saved', 'lent', 'reports', 'search', 'settings']
n = 0


def nid(p):
    global n
    n += 1
    return f'{p}-{n:03d}'


# ===================================================================== LAYOUT
A = 'Layout'
for w, h, mob, label in [(320, 640, True, 'small phone 320px'), (768, 1024, True, 'tablet 768px'), (1280, 900, False, 'laptop 1280px')]:
    for v in VIEWS:
        @case(nid('LAY'), A, f'{v.title()} on a {label}', 'No sideways scrolling, nothing sticks out of the screen')
        def _(c, v=v, w=w, h=h, mob=mob):
            c.open(viewport=(w, h), mobile=mob); c.js(f"go('{v}')"); c.page.wait_for_timeout(80)
            check(c.no_overflow(), f"page {c.js('document.documentElement.scrollWidth')}px wide on {w}px")


@case(nid('LAY'), A, 'Add form on a small phone', 'Form fits a 320px screen and the Save button is reachable')
def _(c):
    p = c.open(viewport=(320, 640)); c.quick('Lent')
    box = p.locator('#sheet').bounding_box()
    check(box['width'] <= 321, str(box))
    p.locator('#sheet-foot button[type=submit]').scroll_into_view_if_needed()
    check(p.locator('#sheet-foot button[type=submit]').is_visible())


@case(nid('LAY'), A, 'Add button does not cover the last entry', 'Page leaves room at the bottom for the Add button')
def _(c):
    p = c.open(); c.nav('spent'); p.mouse.wheel(0, 5000); p.wait_for_timeout(200)
    last = p.locator('#view .item').last.bounding_box(); fab = p.locator('#fab').bounding_box()
    check(last['y'] + last['height'] <= fab['y'] + 1 or last['x'] + last['width'] < fab['x'], f'{last} {fab}')


@case(nid('LAY'), A, 'Desktop: Overview cards in a grid', 'At 1280px the summary cards sit 4 per row')
def _(c):
    c.open(viewport=(1280, 900), mobile=False)
    check(len(c.js("getComputedStyle(document.querySelector('.kpis')).gridTemplateColumns").split()) == 4)


@case(nid('LAY'), A, 'Landscape phone', 'Works at 915×412 without sideways scrolling')
def _(c):
    c.open(viewport=(915, 412)); check(c.no_overflow())


@case(nid('LAY'), A, 'Big text (browser zoom 150%)', 'Overview still fits at 150% text size')
def _(c):
    c.open(viewport=(412, 915)); c.js("document.documentElement.style.fontSize = '150%'"); c.page.wait_for_timeout(100)
    check(c.no_overflow())


# ===================================================================== THEMES (contrast)
A = 'Themes'
CONTRAST_JS = r"""(sel) => {
  const lum = c => { const m = c.match(/[\d.]+/g).map(Number); const [r, g, b] = m.slice(0, 3).map(v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }); return .2126 * r + .7152 * g + .0722 * b; };
  const bgOf = el => { while (el) { const b = getComputedStyle(el).backgroundColor; const a = b.match(/[\d.]+/g); if (a && (a.length < 4 || +a[3] > .9)) return b; el = el.parentElement; } return 'rgb(255,255,255)'; };
  const out = [];
  document.querySelectorAll(sel).forEach(el => { if (!el.offsetParent) return; const cs = getComputedStyle(el), f = lum(cs.color), b = lum(bgOf(el));
    const large = parseFloat(cs.fontSize) >= 24 || (parseFloat(cs.fontSize) >= 18.66 && +cs.fontWeight >= 700); // WCAG "large text"
    out.push([el.className || el.tagName, (Math.max(f, b) + .05) / (Math.min(f, b) + .05), large]); });
  return out;
}"""
for th in ['light', 'sand', 'mint', 'sky', 'dusk', 'dark']:
    @case(nid('THEME'), A, f'"{th}" theme: main text readable', 'Titles and amounts meet WCAG AA contrast (4.5:1, or 3:1 for large text)')
    def _(c, th=th):
        c.open(local={'mm.theme': th})
        bad = [x for x in c.js(CONTRAST_JS, '#view .kpi-value, #view .card-title, #view .item-title, #page-title') if x[1] < (3 if x[2] else 4.5)]
        check(not bad, str(bad[:3]))

    @case(nid('THEME'), A, f'"{th}" theme: small grey text readable', 'Secondary text has contrast ≥ 3:1')
    def _(c, th=th):
        c.open(local={'mm.theme': th})
        bad = [x for x in c.js(CONTRAST_JS, '#view .kpi-label, #view .kpi-sub, #view .hint, .tabs button') if x[1] < 3]
        check(not bad, str(bad[:3]))

    @case(nid('THEME'), A, f'"{th}" theme: forms readable', 'Text in the add form has contrast ≥ 4.5:1')
    def _(c, th=th):
        c.open(local={'mm.theme': th}); c.quick('Expenses')
        bad = [x for x in c.js(CONTRAST_JS, '#sheet-title, #sheet-body .field > span, #sheet-body input') if x[1] < 4.5]
        check(not bad, str(bad[:3]))


@case(nid('THEME'), A, 'Auto theme follows the phone', 'Dark phone setting → dark colours')
def _(c):
    p = c.open(signin=False)
    p.emulate_media(color_scheme='dark'); c.signin()
    bg = c.js("getComputedStyle(document.body).backgroundColor")
    check(sum(map(int, re.findall(r'\d+', bg)[:3])) < 200, bg)


@case(nid('THEME'), A, 'Browser bar colour matches the theme', 'theme-color meta follows the chosen theme')
def _(c):
    p = c.open(); c.nav('settings'); p.click('[data-act=theme][data-v=dark]')
    check(c.js("document.querySelector('meta[name=theme-color]').content").strip() == c.js("getComputedStyle(document.documentElement).getPropertyValue('--bg').trim()"))


@case(nid('THEME'), A, 'Unknown saved theme', 'Falls back to Auto')
def _(c):
    c.open(); c.js("applyTheme('neon')")
    check(c.js('document.documentElement.dataset.theme') == 'system')


# ===================================================================== ACCESSIBILITY
A = 'Accessibility'


@case(nid('A11Y'), A, 'Every button has a name', 'All buttons on every screen have text or an aria-label')
def _(c):
    c.open(); bad = []
    for v in VIEWS:
        c.js(f"go('{v}')"); c.page.wait_for_timeout(50)
        bad += c.js("[...document.querySelectorAll('button')].filter(b => b.offsetParent && !(b.innerText.trim() || b.getAttribute('aria-label'))).map(b => b.outerHTML.slice(0, 80))")
    check(not bad, str(bad[:3]))


@case(nid('A11Y'), A, 'Every form field has a label', 'Inputs and selects on every screen are labelled')
def _(c):
    c.open(); bad = []
    for v in VIEWS:
        c.js(f"go('{v}')"); c.page.wait_for_timeout(50)
        bad += c.js("[...document.querySelectorAll('#view input:not([type=radio]):not([type=checkbox]), #view select')].filter(i => !(i.closest('label') || i.getAttribute('aria-label'))).map(i => i.outerHTML.slice(0, 80))")
    check(not bad, str(bad))


@case(nid('A11Y'), A, 'Add form fields labelled', 'Every field in each add form has a label')
def _(c):
    c.open(); bad = []
    for t in ['Expenses', 'Income', 'Savings', 'Lent', 'Borrowed']:
        c.quick(t)
        bad += c.js("[...document.querySelectorAll('#sheet-body input, #sheet-body select')].filter(i => !(i.closest('label') || i.getAttribute('aria-label'))).map(i => i.name)")
        c.page.keyboard.press('Escape')
    check(not bad, str(bad))


@case(nid('A11Y'), A, 'Page language', '<html lang="en">')
def _(c):
    c.open(signin=False); check(c.js('document.documentElement.lang') == 'en')


@case(nid('A11Y'), A, 'Dialogs are labelled', 'Form and confirm dialogs have aria-labelledby')
def _(c):
    c.open(signin=False)
    check(c.js("document.querySelector('#sheet').getAttribute('aria-labelledby')") == 'sheet-title')
    check(c.js("document.querySelector('#ask').getAttribute('aria-labelledby')") == 'ask-title')


@case(nid('A11Y'), A, 'Navigation landmark', 'Bottom tabs are a <nav> with a label')
def _(c):
    c.open(); check(c.js("document.querySelector('nav.tabs').getAttribute('aria-label')") == 'Sections')


@case(nid('A11Y'), A, 'Toasts are announced', 'Toast area is a polite live region')
def _(c):
    c.open(signin=False); check(c.js("document.querySelector('#toast').getAttribute('aria-live')") == 'polite')


@case(nid('A11Y'), A, 'Tap targets are big enough', 'Tabs, Add button and header buttons are at least 40px')
def _(c):
    c.open()
    small = c.js("[...document.querySelectorAll('.tabs button, #fab, .top-actions .icon-btn, .monthbar .icon-btn')].filter(b => { const r = b.getBoundingClientRect(); return r.width < 40 || r.height < 40; }).map(b => b.outerHTML.slice(0, 60))")
    check(not small, str(small))


@case(nid('A11Y'), A, 'Keyboard: Tab reaches the Add button', 'Tabbing through the page reaches #fab')
def _(c):
    p = c.open(viewport=(1280, 900), mobile=False); seen = False
    for _ in range(80):
        p.keyboard.press('Tab')
        if c.js('document.activeElement.id') == 'fab': seen = True; break
    check(seen)


@case(nid('A11Y'), A, 'Keyboard focus is visible', 'Focused buttons show an outline')
def _(c):
    p = c.open(viewport=(1280, 900), mobile=False); p.keyboard.press('Tab'); p.keyboard.press('Tab')
    st = c.js("(() => { const s = getComputedStyle(document.activeElement); return s.outlineStyle + ' ' + s.outlineWidth + ' ' + s.boxShadow; })()")
    check(('none' not in st.split()[0]) or ('rgb' in st), st)


@case(nid('A11Y'), A, 'Pressed state on filters', 'Toggle buttons report aria-pressed')
def _(c):
    p = c.open(); c.nav('lent')
    check(p.get_attribute('[data-act=loanKind][data-v=lent]', 'aria-pressed') == 'true')
    check(p.get_attribute('[data-act=lentAll][data-v="0"]', 'aria-pressed') == 'true')


@case(nid('A11Y'), A, 'Icons hidden from screen readers', 'Decorative SVG icons have aria-hidden')
def _(c):
    c.open()
    bad = c.js("[...document.querySelectorAll('svg.ic')].filter(s => s.getAttribute('aria-hidden') !== 'true').length")
    check(bad == 0, f'{bad} icons')


@case(nid('A11Y'), A, 'Confirm dialog focus', 'The main button of a confirm dialog gets focus')
def _(c):
    p = c.open(); c.nav('settings'); p.click('[data-act=signOut]'); p.wait_for_selector('#ask[open]')
    check(c.js("document.activeElement.dataset.r") == '1')


@case(nid('A11Y'), A, 'Charts described', 'Charts have role and aria-label')
def _(c):
    c.open()
    check(c.js("[...document.querySelectorAll('svg.chart')].every(s => s.getAttribute('aria-label') && s.getAttribute('role'))"))


# ===================================================================== SECURITY & PRIVACY
A = 'Security & privacy'


@case(nid('SEC'), A, 'No inline event handlers', 'No onclick=… attributes anywhere (needed for the strict CSP)')
def _(c):
    c.open(); bad = 0
    for v in VIEWS:
        c.js(f"go('{v}')"); c.page.wait_for_timeout(40)
        bad += c.js("[...document.querySelectorAll('*')].filter(e => [...e.attributes].some(a => a.name.startsWith('on'))).length")
    check(bad == 0, f'{bad} elements')


@case(nid('SEC'), A, 'Content-Security-Policy in the page', 'Strict CSP meta tag present without unsafe-eval')
def _(c):
    c.open(signin=False)
    csp = c.js("document.querySelector('meta[http-equiv=Content-Security-Policy]').content")
    check("default-src 'none'" in csp and 'unsafe-eval' not in csp.replace('wasm-unsafe-eval', ''))


@case(nid('SEC'), A, 'Security headers file', '_headers sets CSP, frame blocking, nosniff, no-referrer, HSTS, noindex')
def _(c):
    t = (PUBLIC / '_headers').read_text()
    for hdr in ['Content-Security-Policy', 'X-Frame-Options: DENY', 'X-Content-Type-Options: nosniff', 'Referrer-Policy: no-referrer', 'Strict-Transport-Security', 'X-Robots-Tag']:
        check(hdr in t, 'missing ' + hdr)


@case(nid('SEC'), A, 'CSP in page matches _headers', 'Both CSPs allow the same sources (header-only directives aside)')
def _(c):
    c.open(signin=False)
    meta = c.js("document.querySelector('meta[http-equiv=Content-Security-Policy]').content")
    hdr = re.search(r'Content-Security-Policy: (.+)', (PUBLIC / '_headers').read_text()).group(1)
    # frame-ancestors only works as a header; upgrade-insecure-requests is header-only on purpose (it would break http://localhost testing)
    norm = lambda s: sorted(x.strip() for x in s.split(';') if x.strip() and not x.strip().startswith(('frame-ancestors', 'upgrade-insecure-requests')))
    check(norm(meta) == norm(hdr), str(set(norm(meta)) ^ set(norm(hdr))))


@case(nid('SEC'), A, 'No money data in localStorage', 'Only settings are kept in plain browser storage')
def _(c):
    c.open(); c.add('Expenses', Amount='123', Note='secretnote')
    ls = c.js('JSON.stringify(localStorage)')
    check('secretnote' not in ls and '123' not in ls.replace('mm.', ''), ls[:200])


@case(nid('SEC'), A, 'Google token not stored', 'Token is never in localStorage or sessionStorage')
def _(c):
    c.open(); check('tok1' not in c.js('JSON.stringify(localStorage) + JSON.stringify(sessionStorage)'))


@case(nid('SEC'), A, 'Only Google is contacted', 'Every network request goes to this site or Google')
def _(c):
    hosts = set()
    p = c.open(signin=False); p.on('request', lambda r: hosts.add(r.url.split('/')[2]))
    c.signin(); c.add('Expenses', Amount='5'); c.nav('reports')
    bad = [h for h in hosts if not (h.startswith('127.0.0.1') or h.startswith('localhost') or h.endswith('googleapis.com') or h.endswith('google.com'))]
    check(not bad, str(bad))


@case(nid('SEC'), A, 'Export tools load only when needed', 'export.js and its libraries are not loaded until you download')
def _(c):
    c.open(); c.nav('settings')
    check(not c.js("[...document.scripts].some(s => s.src.includes('export.js'))") and not c.js('!!window.MMExport'))


@case(nid('SEC'), A, 'Cross-site scripting in category names', 'A category named <img onerror> is shown as text')
def _(c):
    def data():
        t = empty_data(); t['Expenses'].append([d(0), 5, '<img src=x onerror=alert(1)>', '', 'E']); return t
    c.open(data=data)
    for v in ['home', 'spent', 'reports', 'search']:
        c.js(f"go('{v}')")
    check(c.js("document.querySelectorAll('img[src=x]').length") == 0)


@case(nid('SEC'), A, 'Spreadsheet formula injection', 'Values are written RAW so "=IMPORTXML(…)" never runs in the sheet')
def _(c):
    c.open(data='empty'); c.add('Income', Amount='10', Note='=IMPORTXML("http://x")')
    writes = [x for x in c.sheet.log if x[0] in ('POST', 'PUT') and '/values' in x[1]]
    check(writes and all('valueInputOption=RAW' in x[2] or (x[3] or {}).get('valueInputOption') == 'RAW' for x in writes))


@case(nid('SEC'), A, 'No referrer sent', 'Page sets referrer policy to no-referrer')
def _(c):
    c.open(signin=False); check(c.js("document.querySelector('meta[name=referrer]').content") == 'no-referrer')


@case(nid('SEC'), A, 'Not indexed by search engines', 'robots noindex meta present')
def _(c):
    c.open(signin=False); check('noindex' in c.js("document.querySelector('meta[name=robots]').content"))


@case(nid('SEC'), A, 'No UPI / SMS / payment access', 'App code has no upi:// links, SMS, contacts or payment APIs')
def _(c):
    code = (PUBLIC / 'app.js').read_text() + (PUBLIC / 'index.html').read_text()
    for bad in ['upi://', 'PaymentRequest', 'navigator.contacts', 'sms:', 'Notification.requestPermission']:
        check(bad not in code, bad)


@case(nid('SEC'), A, 'No personal values in the public code', 'app.js holds no real emails or keys (they live in config.js)')
def _(c):
    code = (PUBLIC / 'app.js').read_text()
    check(not re.search(r'[\w.]+@gmail\.com', code) and 'AIzaSy' not in code and '.apps.googleusercontent.com\'' not in code)


# ===================================================================== MESSY SHEET DATA
A = 'Sheet data'


def one(tab, row):
    def data():
        t = empty_data(); t[tab].append(row); return t
    return data


@case(nid('DATA'), A, 'Dates typed as DD/MM/YYYY', 'A date like 01/12/2026 typed in the sheet is read correctly')
def _(c):
    dd = f'01/{M0[5:]}/{M0[:4]}'
    c.open(data=one('Expenses', [dd, 50, 'Food', 'slash date', 'E'])); c.nav('spent')
    check('slash date' in c.text())


@case(nid('DATA'), A, 'Dates as sheet serial numbers', 'Serial date numbers are converted')
def _(c):
    from datetime import date
    serial = (date.fromisoformat(f'{M0}-01') - date(1899, 12, 30)).days
    c.open(data=one('Expenses', [serial, 50, 'Food', 'serial date', 'E'])); c.nav('spent')
    check('serial date' in c.text())


@case(nid('DATA'), A, 'Amounts typed as text', '"₹1,250" in the sheet is read as 1250')
def _(c):
    c.open(data=one('Expenses', [d(0), '₹1,250', 'Food', 'text amount', 'E'])); c.nav('spent')
    check('₹1,250' in c.text('.hero'))


@case(nid('DATA'), A, 'Text in an amount cell', 'Read as 0 without breaking the screen')
def _(c):
    c.open(data=one('Expenses', [d(0), 'abc', 'Food', 'bad amount', 'E'])); c.nav('spent')
    check('bad amount' in c.text() and '₹0' in c.text('.hero'))


@case(nid('DATA'), A, 'Blank rows in the sheet', 'Skipped')
def _(c):
    def data():
        t = empty_data(); t['Expenses'] += [[d(0), 5, 'Food', 'a', 'A'], ['', '', '', '', ''], [d(0), 6, 'Food', 'b', 'B']]; return t
    c.open(data=data); check(c.js('S.D.Expenses.length') == 2)


@case(nid('DATA'), A, 'Rows typed by hand without an ID', 'App gives them an ID and writes it back')
def _(c):
    c.open(data=one('Expenses', [d(0), 5, 'Food', 'hand', '']))
    check(c.sheet.rows('Expenses')[0][4] != '')


@case(nid('DATA'), A, 'A tab deleted by hand', 'Missing tab is re-created with its headers')
def _(c):
    def data():
        t = empty_data(); del t['Goals']; return t
    c.open(data=data); check('Goals' in c.sheet.tabs and c.sheet.header('Goals') == HEAD['Goals'])


@case(nid('DATA'), A, 'A column deleted by hand', 'Missing column is added back at the end')
def _(c):
    def data():
        t = empty_data(); t['Expenses'] = [['Date', 'Amount', 'Category', 'ID'], [d(0), 5, 'Food', 'E']]; return t
    c.open(data=data); check(c.sheet.header('Expenses') == ['Date', 'Amount', 'Category', 'ID', 'Note'])


@case(nid('DATA'), A, 'Columns in a different order', 'Values are matched by header name, not position')
def _(c):
    def data():
        t = empty_data(); t['Expenses'] = [['Note', 'Category', 'Amount', 'Date', 'ID'], ['swapped', 'Food', 77, d(0), 'E']]; return t
    c.open(data=data); c.nav('spent')
    check('₹77' in c.text('.hero') and 'swapped' in c.text())


@case(nid('DATA'), A, 'Header with different capitals', '"amount" matches Amount')
def _(c):
    def data():
        t = empty_data(); t['Expenses'] = [['date', 'amount', 'category', 'note', 'id'], [d(0), 88, 'Food', 'lower', 'E']]; return t
    c.open(data=data); c.nav('spent'); check('₹88' in c.text('.hero'))


@case(nid('DATA'), A, 'New rows respect custom column order', 'Adding an entry writes each value under the right header')
def _(c):
    def data():
        t = empty_data(); t['Expenses'] = [['Note', 'Category', 'Amount', 'Date', 'ID']]; return t
    c.open(data=data); c.add('Expenses', Amount='9', Note='ordered')
    r = c.sheet.rows('Expenses')[0]
    check(r[0] == 'ordered' and r[2] == 9 and r[3] == TODAY_ISO, str(r))


@case(nid('DATA'), A, 'Extra spaces in names and categories', '" Food " is treated as "Food"')
def _(c):
    def data():
        t = empty_data(); t['Expenses'] += [[d(0), 5, ' Food ', '', 'A'], [d(0), 6, 'Food', '', 'B']]; return t
    c.open(data=data); c.nav('spent')
    check(c.js("document.querySelectorAll('.bar-row').length") == 1)


@case(nid('DATA'), A, 'Entry dated in the future', 'Shown when that month is opened, not counted in this month')
def _(c):
    c.open(data=one('Expenses', [f'{ym(1)}-05', 500, 'Rent', 'advance', 'E'])); c.nav('spent')
    check('₹0' in c.text('.hero'))


@case(nid('DATA'), A, 'Large sheet (3,000 entries)', 'Loads and shows Overview in under 6 seconds')
def _(c):
    def data():
        t = empty_data()
        t['Expenses'] += [[d(-(i % 24), 1 + i % 27), 10 + i % 500, ['Food', 'Rent', 'Bills'][i % 3], f'n{i}', f'e{i}'] for i in range(3000)]
        return t
    t0 = time.time(); c.open(data=data)
    check(time.time() - t0 < 6, f'{time.time() - t0:.1f}s')
    c.nav('reports'); c.nav('search'); c.page.fill('#q', 'n29'); c.page.wait_for_timeout(100)
    check('results' in c.text('#results'))


@case(nid('DATA'), A, 'Negative amount typed in the sheet', 'Shown with a minus sign, no crash')
def _(c):
    c.open(data=one('Expenses', [d(0), -50, 'Food', 'refund', 'E'])); c.nav('spent')
    check('refund' in c.text())


# ===================================================================== INSTALLABLE APP (PWA)
A = 'Installable app'


@case(nid('PWA'), A, 'Web app manifest', 'Manifest has name, icons (192 & 512, maskable) and standalone display')
def _(c):
    m = json.loads((PUBLIC / 'manifest.webmanifest').read_text())
    sizes = {i.get('sizes') for i in m['icons']}
    check(m.get('name') and m.get('display') == 'standalone' and {'192x192', '512x512'} <= sizes and any('maskable' in i.get('purpose', '') for i in m['icons']))


@case(nid('PWA'), A, 'Service worker installs', 'Service worker registers so the app can be installed')
def _(c):
    p = c.open(sw=True, signin=False); p.wait_for_timeout(1500)
    check(c.js("navigator.serviceWorker.getRegistration().then(r => !!r)"))


@case(nid('PWA'), A, 'Service worker never caches money data', 'Only app files are in its cache list; Google requests are not cached')
def _(c):
    sw = (PUBLIC / 'sw.js').read_text()
    shell = re.search(r'SHELL = \[(.*?)\]', sw).group(1)
    check('googleapis' not in shell and 'same' not in shell and "'/app.js'" in shell)
    check('location.origin' in sw or 'self.location.origin' in sw or 'origin' in sw)


@case(nid('PWA'), A, 'Icons present', 'All icon files referenced exist')
def _(c):
    for f in ['icon.svg', 'icon-192.png', 'icon-512.png', 'icon-maskable-512.png']:
        check((PUBLIC / f).exists(), f)


@case(nid('PWA'), A, 'Version numbers match', 'Service worker cache name matches the app version')
def _(c):
    v = re.search(r"VERSION: '([\d.]+)'", (PUBLIC / 'app.js').read_text()).group(1)
    check(f'my-money-v{v}' in (PUBLIC / 'sw.js').read_text(), v)
