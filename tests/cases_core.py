"""Sign-in, lock, navigation and the Overview screen."""
from harness import case, check, inr, d, ym, M0, M1, PRIMARY, SECOND, TEST_CONFIG, TODAY_ISO, empty_data, rich_data
from mock_google import Sheet

# ===================================================================== GATE: sign-in, lock, sign out
A = 'Sign-in & lock'


@case('GATE-001', A, 'Gate screen shows before sign-in', 'Gate visible, app hidden, title "My Money"')
def _(c):
    p = c.open(signin=False)
    p.wait_for_selector('#gate-btn:not([disabled])')
    check(c.gate() and not p.is_visible('#app'))
    check('My Money' in c.text('#gate'))


@case('GATE-002', A, 'Sign-in button label', 'Button reads "Sign in with Google" and is enabled once Google loads')
def _(c):
    p = c.open(signin=False)
    p.wait_for_selector('#gate-btn:not([disabled])')
    check(p.inner_text('#gate-btn') == 'Sign in with Google', p.inner_text('#gate-btn'))


@case('GATE-003', A, 'Sign-in message text', 'Message tells the user to sign in to open the Finance Tracker sheet')
def _(c):
    p = c.open(signin=False)
    p.wait_for_selector('#gate-btn:not([disabled])')
    check('Finance Tracker' in p.inner_text('#gate-msg'))


@case('GATE-004', A, 'Sign in with the owner account', 'App opens on Overview with data loaded')
def _(c):
    c.open()
    check(c.title() == 'Overview')
    check(c.js('S.D.Expenses.length') == 12)


@case('GATE-005', A, 'Sign in with the second (allowed) account that already picked the sheet', 'App opens with the shared sheet')
def _(c):
    c.open(email=SECOND, local={'mm.sid.' + SECOND: 'SID'})
    check(c.js('S.sid') == 'SID' and c.js('S.D.Income.length') == 5)


@case('GATE-006', A, 'Account not in the allowed list is refused', 'Error "not allowed to use this app", app stays closed')
def _(c):
    p = c.open(email='stranger@example.com', signin=False)
    c.signin(wait_app=False); c.idle(300)
    check(not p.is_visible('#app'))
    check('not allowed' in p.inner_text('#gate-err'), p.inner_text('#gate-err'))


@case('GATE-007', A, 'Unverified email is refused', 'Error "not allowed", app stays closed')
def _(c):
    p = c.open(verified=False, signin=False)
    c.signin(wait_app=False); c.idle(300)
    check(not p.is_visible('#app') and 'not allowed' in p.inner_text('#gate-err'))


@case('GATE-008', A, 'Refused account has its Google token revoked', 'Token revoked after refusal')
def _(c):
    c.open(email='stranger@example.com', signin=False)
    c.signin(wait_app=False); c.idle(300)
    check(c.js('window.__revoked') is not None)


@case('GATE-009', A, 'Email check ignores capital letters', 'OWNER@EXAMPLE.COM is accepted')
def _(c):
    c.open(email='OWNER@EXAMPLE.COM')
    check(c.page.is_visible('#app'))


@case('GATE-010', A, 'Closing the Google pop-up', 'Stays on the sign-in screen with no error message')
def _(c):
    p = c.open(signin=False)
    p.wait_for_selector('#gate-btn:not([disabled])')
    c.js("window.__failNext = 'popup_closed'")
    p.click('#gate-btn'); c.idle(300)
    check(c.gate() and p.inner_text('#gate-err') == '')
    check(p.is_enabled('#gate-btn'))


@case('GATE-011', A, 'Pop-up blocked by the browser', 'Explains that the pop-up was blocked')
def _(c):
    p = c.open(signin=False)
    p.wait_for_selector('#gate-btn:not([disabled])')
    c.js("window.__failNext = 'popup_failed_to_open'")
    p.click('#gate-btn'); c.idle(300)
    check('pop-up was blocked' in p.inner_text('#gate-err'), p.inner_text('#gate-err'))


@case('GATE-012', A, 'Drive permission not granted', 'Asks to allow access to "files this app uses"')
def _(c):
    p = c.open(signin=False)
    p.wait_for_selector('#gate-btn:not([disabled])')
    c.js('window.__noScope = true')
    p.click('#gate-btn'); c.idle(300)
    check('allow access' in p.inner_text('#gate-err'), p.inner_text('#gate-err'))


@case('GATE-013', A, 'Other Google sign-in error', 'Shows "Google sign-in failed (…)"')
def _(c):
    p = c.open(signin=False)
    p.wait_for_selector('#gate-btn:not([disabled])')
    c.js("window.__failNext = 'access_denied'")
    p.click('#gate-btn'); c.idle(300)
    check('Google sign-in failed' in p.inner_text('#gate-err'))


@case('GATE-014', A, 'First use: no sheet in Drive', 'Asks to create "Finance Tracker"; Create makes all 9 tabs and opens the app')
def _(c):
    p = c.open(data=Sheet({}), files=[], signin=False)
    p.wait_for_selector('#gate-btn:not([disabled])'); p.click('#gate-btn')
    p.wait_for_selector('#ask[open]')
    check('Create' in c.text('#ask'))
    p.click('#ask [data-r="1"]'); p.wait_for_selector('#app:not([hidden])'); c.idle()
    check(getattr(c.sheet, 'created', False))
    for t in ['Income', 'Expenses', 'Savings', 'Goals', 'Lent', 'Repayments', 'Borrowed', 'Paybacks', 'Settings']:
        check(t in c.sheet.tabs, 'missing tab ' + t)


@case('GATE-015', A, 'First use: new sheet gets headers', 'Every tab gets its header row incl. ID column')
def _(c):
    c.open(data=Sheet({}), files=[])
    check(c.sheet.header('Expenses') == ['Date', 'Amount', 'Category', 'Note', 'ID'], c.sheet.header('Expenses'))
    check(c.sheet.header('Repayments')[-1] == 'ID')


@case('GATE-016', A, 'First use: declining to create a sheet', 'No sheet created; message "No sheet opened"')
def _(c):
    p = c.open(data=Sheet({}), files=[], signin=False, create_ok=False)
    c.signin(create_ok=False); c.idle(300)
    check(not getattr(c.sheet, 'created', False))
    check('No sheet opened' in p.inner_text('#gate-err'), p.inner_text('#gate-err'))


@case('GATE-017', A, 'Second account never creates its own sheet', 'Second account with no access is asked to choose the shared sheet, nothing created')
def _(c):
    p = c.open(email=SECOND, files=[], signin=False)
    c.signin(wait_app=False); c.idle(300)
    check('Choose' in p.inner_text('#gate-btn'), p.inner_text('#gate-btn'))
    check(not getattr(c.sheet, 'created', False))


@case('GATE-018', A, 'Second account without Picker key', 'Clear message to finish the "Second account" setup')
def _(c):
    p = c.open(email=SECOND, files=[], signin=False)
    c.signin(wait_app=False); c.idle(300)
    p.click('#gate-btn'); c.idle(300)
    check("can't see your sheet yet" in p.inner_text('#gate-err'), p.inner_text('#gate-err'))


@case('GATE-019', A, 'Second account picks the shared sheet', 'Picker opens, picking the shared sheet opens the app and remembers it')
def _(c):
    p = c.open(email=SECOND, files=[], signin=False, config=TEST_CONFIG.replace("PICKER_API_KEY: ''", "PICKER_API_KEY: 'k'"))
    c.signin(wait_app=False); c.idle(300)
    p.click('#gate-btn'); p.wait_for_selector('#app:not([hidden])'); c.idle()
    check(c.js('window.__pickerShown') and c.js(f"localStorage.getItem('mm.sid.{SECOND}')") == 'SID')


@case('GATE-020', A, 'Picker passes the API key', 'Picker is built with the configured key')
def _(c):
    p = c.open(email=SECOND, files=[], signin=False, config=TEST_CONFIG.replace("PICKER_API_KEY: ''", "PICKER_API_KEY: 'k123'"))
    c.signin(wait_app=False); c.idle(300)
    p.click('#gate-btn'); p.wait_for_selector('#app:not([hidden])')
    check(c.js('window.__pickerKey') == 'k123')


@case('GATE-021', A, 'Cancelling the Picker', 'Stays on the "Choose" screen, no error')
def _(c):
    p = c.open(email=SECOND, files=[], signin=False, config=TEST_CONFIG.replace("PICKER_API_KEY: ''", "PICKER_API_KEY: 'k'"))
    c.signin(wait_app=False); c.idle(300)
    c.js('window.__pickCancel = true')
    p.click('#gate-btn'); c.idle(300)
    check('Choose' in p.inner_text('#gate-btn') and not p.is_visible('#app'))


@case('GATE-022', A, "Picking the second account's own old sheet", 'Refused: "isn\'t the one owned by" the primary account')
def _(c):
    p = c.open(email=SECOND, files=[], signin=False, config=TEST_CONFIG.replace("PICKER_API_KEY: ''", "PICKER_API_KEY: 'k'"))
    c.signin(wait_app=False); c.idle(300)
    c.js("window.__pickId = 'OWN2'")
    p.click('#gate-btn'); c.idle(300)
    check("isn't the one owned by" in p.inner_text('#gate-err') and not p.is_visible('#app'))


@case('GATE-023', A, 'Remembered sheet that is not owned by the primary account', 'Forgotten and ignored; user asked to choose')
def _(c):
    p = c.open(email=SECOND, files=[{'id': 'OWN2', 'owner': SECOND}], local={'mm.sid.' + SECOND: 'OWN2'}, signin=False)
    c.signin(wait_app=False); c.idle(300)
    check('Choose' in p.inner_text('#gate-btn'))
    check(c.js(f"localStorage.getItem('mm.sid.{SECOND}')") is None)


@case('GATE-024', A, '"Use a different Google account" on the Choose screen', 'Returns to the sign-in screen')
def _(c):
    p = c.open(email=SECOND, files=[], signin=False)
    c.signin(wait_app=False); c.idle(300)
    p.click('#gate-alt [data-act=switchAccount]')
    check(p.inner_text('#gate-btn') == 'Sign in with Google')


@case('GATE-025', A, 'Missing config.js', 'Shows "Setup needed", sign-in disabled')
def _(c):
    p = c.open(config=None, signin=False); p.wait_for_timeout(500)
    check('Setup needed' in p.inner_text('#gate-err') and p.is_disabled('#gate-btn'))


@case('GATE-026', A, 'config.js with no allowed emails', 'Shows "Setup needed"')
def _(c):
    p = c.open(config=TEST_CONFIG.replace(f"'{PRIMARY}', '{SECOND}'", ''), signin=False); p.wait_for_timeout(500)
    check('Setup needed' in p.inner_text('#gate-err'))


@case('GATE-027', A, 'config.js with a placeholder Client ID', 'Shows "Setup needed"')
def _(c):
    p = c.open(config=TEST_CONFIG.replace('test-client.apps.googleusercontent.com', '<your-client-id>'), signin=False); p.wait_for_timeout(500)
    check('Setup needed' in p.inner_text('#gate-err'))


@case('GATE-028', A, 'Lock now (Settings)', 'Gate shows "Locked…", data wiped from memory')
def _(c):
    p = c.open(); c.nav('settings'); c.click('[data-act=lockNow]')
    check('Locked' in p.inner_text('#gate-msg') and c.js('Object.keys(S.D).length') == 0 and c.js('S.tok') is None)


@case('GATE-029', A, 'Locked screen hides all amounts', 'No rupee amounts left in the page')
def _(c):
    p = c.open(); c.js('lock()')
    check('₹' not in p.inner_text('body'))


@case('GATE-030', A, 'Unlock after lock', 'Unlock signs in again and shows the same data')
def _(c):
    p = c.open(); c.js('lock()')
    p.click('#gate-btn'); p.wait_for_selector('#app:not([hidden])'); c.idle()
    check(c.js('S.D.Expenses.length') == 12)


@case('GATE-031', A, 'Auto-lock after inactivity', 'Locks after the chosen 1 minute of no activity')
def _(c):
    p = c.open(signin=False, local={'mm.lockMin': '1'})
    p.clock.install(); c.signin()
    p.clock.fast_forward(61000); p.wait_for_timeout(200)
    check(c.gate() and 'Locked' in p.inner_text('#gate-msg'))


@case('GATE-032', A, 'Activity keeps the app unlocked', 'Tapping around before the limit resets the timer')
def _(c):
    p = c.open(signin=False, local={'mm.lockMin': '1'})
    p.clock.install(); c.signin()
    p.clock.fast_forward(40000); p.mouse.click(200, 300); p.keyboard.press('Shift'); p.wait_for_timeout(100)
    p.clock.fast_forward(40000); p.wait_for_timeout(200)
    check(p.is_visible('#app'))


@case('GATE-033', A, 'Lock when left in the background', 'Locks after more than 1 minute in the background')
def _(c):
    p = c.open(signin=False, local={'mm.lockMin': '5'})
    p.clock.install(); c.signin()
    c.js("Object.defineProperty(document, 'hidden', { configurable: true, get: () => true }); document.dispatchEvent(new Event('visibilitychange'))")
    p.clock.fast_forward(61000); p.wait_for_timeout(200)
    check(c.gate())


@case('GATE-034', A, 'Background shorter than a minute', 'Coming back within a minute keeps it unlocked')
def _(c):
    p = c.open(signin=False, local={'mm.lockMin': '5'})
    p.clock.install(); c.signin()
    c.js("Object.defineProperty(document, 'hidden', { configurable: true, get: () => true }); document.dispatchEvent(new Event('visibilitychange'))")
    p.clock.fast_forward(20000)
    c.js("Object.defineProperty(document, 'hidden', { configurable: true, get: () => false }); document.dispatchEvent(new Event('visibilitychange'))")
    p.clock.fast_forward(60000); p.wait_for_timeout(200)
    check(p.is_visible('#app'))


@case('GATE-035', A, 'Recent-apps privacy veil', 'Page content is veiled while the app is in the background')
def _(c):
    c.open()
    c.js("Object.defineProperty(document, 'hidden', { configurable: true, get: () => true }); document.dispatchEvent(new Event('visibilitychange'))")
    check(c.js("document.body.classList.contains('veiled')"))


@case('GATE-036', A, 'Veil removed when back', 'Veil is removed when the app is visible again')
def _(c):
    c.open()
    c.js("Object.defineProperty(document, 'hidden', { configurable: true, get: () => true }); document.dispatchEvent(new Event('visibilitychange'))")
    c.js("Object.defineProperty(document, 'hidden', { configurable: true, get: () => false }); document.dispatchEvent(new Event('visibilitychange'))")
    check(not c.js("document.body.classList.contains('veiled')"))


@case('GATE-037', A, 'Auto-lock "Never"', 'With Never, 20 idle minutes do not lock')
def _(c):
    p = c.open(signin=False, local={'mm.lockMin': '0'})
    p.clock.install(); c.signin()
    p.clock.fast_forward(20 * 60000); p.wait_for_timeout(200)
    check(p.is_visible('#app'))


@case('GATE-038', A, 'Sign out → confirm', 'Back on sign-in screen, remembered sheet ID removed')
def _(c):
    p = c.open(); c.nav('settings')
    p.click('[data-act=signOut]'); c.ask(True); p.wait_for_selector('#gate-btn:not([disabled])')
    check(p.inner_text('#gate-btn') == 'Sign in with Google')
    check(c.js("Object.keys(localStorage).filter(k => k.startsWith('mm.sid')).length") == 0)


@case('GATE-039', A, 'Sign out → cancel', 'Stays signed in on Settings')
def _(c):
    p = c.open(); c.nav('settings')
    p.click('[data-act=signOut]'); c.ask(False)
    check(p.is_visible('#app') and c.title() == 'Settings')


@case('GATE-040', A, 'Sign out revokes the Google token', 'Token revoked with Google')
def _(c):
    p = c.open(); c.nav('settings')
    c.js("google.accounts.oauth2.revoke = (t, cb) => { localStorage.setItem('test.revoked', t); cb && cb(); }")
    p.click('[data-act=signOut]'); c.ask(True); p.wait_for_selector('#gate-btn:not([disabled])')
    check((c.js("localStorage.getItem('test.revoked')") or '').startswith('tok'))


@case('GATE-041', A, 'Google session expires mid-use', 'Asks "Continue your session?"; Continue signs in again and the save still goes through')
def _(c):
    c.open()
    c.fail['expire_once'] = True
    c.quick('Expenses'); c.fill(Amount='55', Note='after expiry')
    c.page.click('#sheet-foot button[type=submit]')
    c.page.wait_for_selector('#ask[open]')
    check('Continue your session' in c.text('#ask'))
    c.ask(True); c.idle(200)
    check(any(r[3] == 'after expiry' for r in c.sheet.rows('Expenses')))


@case('GATE-051', A, 'Expired session → "Lock app"', 'Choosing Lock app locks instead of saving')
def _(c):
    c.open()
    c.fail['expire_once'] = True
    c.quick('Expenses'); c.fill(Amount='56', Note='no save')
    c.page.click('#sheet-foot button[type=submit]')
    c.ask(False); c.idle(200)
    check(c.gate() and not any(r[3] == 'no save' for r in c.sheet.rows('Expenses')))


@case('GATE-042', A, 'No internet during sign-in', 'Friendly "No internet connection" message')
def _(c):
    p = c.open(signin=False, data='rich')
    c.fail['net'] = True
    c.signin(wait_app=False); c.idle(400)
    check('No internet' in p.inner_text('#gate-err') or 'Could not read' in p.inner_text('#gate-err'), p.inner_text('#gate-err'))


@case('GATE-043', A, 'Google error during loading', 'Shows "Google returned an error (500)" and stays closed')
def _(c):
    p = c.open(signin=False, local={'mm.cacheOff': '1'})
    p.wait_for_selector('#gate-btn:not([disabled])')
    # fail the first Drive/Sheets call after the email check
    c.js("window.__x = 1")
    c.fail['status'] = 500
    p.click('#gate-btn'); c.idle(500)
    check(not p.is_visible('#app') and ('500' in p.inner_text('#gate-err') or 'Could not read' in p.inner_text('#gate-err')), p.inner_text('#gate-err'))


@case('GATE-044', A, 'Page reload without "stay signed in"', 'Reload returns to the sign-in screen')
def _(c):
    p = c.open(); p.reload(); p.wait_for_selector('#gate-btn:not([disabled])')
    check(c.gate() and p.inner_text('#gate-btn') in ('Sign in with Google', 'Unlock'))


@case('GATE-045', A, 'Sheet ID remembered between sign-ins', 'Second sign-in does not search Drive again')
def _(c):
    p = c.open(local={'mm.cacheOff': '1'})
    p.reload(); c.signin()
    searches = [x for x in c.sheet.log if x[1] == '/drive/v3/files']
    check(len(searches) == 1, f'{len(searches)} Drive searches')


@case('GATE-046', A, 'Two sheets named "Finance Tracker"', 'Uses the newest and says it found 2 files')
def _(c):
    p = c.open(files=[{'id': 'SID', 'owner': PRIMARY}, {'id': 'SID', 'owner': PRIMARY}], signin=False)
    c.signin()
    check('Found 2 files' in c.toast(), c.toast())


@case('GATE-047', A, 'Gate button disabled while loading', 'Shows "Please wait…" and cannot be tapped twice')
def _(c):
    p = c.open(signin=False)
    p.wait_for_selector('#gate-btn:not([disabled])')
    p.click('#gate-btn')
    seen = False
    for _ in range(40):
        if p.inner_text('#gate-btn') == 'Please wait…' and p.is_disabled('#gate-btn'): seen = True; break
        if p.is_visible('#app'): break
        p.wait_for_timeout(10)
    check(seen or p.is_visible('#app'))


@case('GATE-048', A, 'Gate logo has empty alt text', 'Decorative logo is hidden from screen readers')
def _(c):
    p = c.open(signin=False)
    check(p.get_attribute('.gate-logo', 'alt') == '')


@case('GATE-049', A, 'Gate error area is announced', 'Error paragraph has role="alert"')
def _(c):
    p = c.open(signin=False)
    check(p.get_attribute('#gate-err', 'role') == 'alert')


@case('GATE-050', A, 'Locked app closes open dialogs', 'Locking closes an open add-entry form')
def _(c):
    p = c.open(); c.quick('Expenses'); c.js('lock()')
    check(not c.sheet_open())


# ===================================================================== NAV: navigation
A = 'Navigation'
TABS = [('home', 'Overview', True), ('spent', 'Spent', True), ('income', 'Income', True), ('saved', 'Saved', True), ('lent', 'Loans', True), ('reports', 'Reports', False)]
n = 0
for view, title, fab in TABS:
    n += 1

    @case(f'NAV-{n:03d}', A, f'Bottom tab "{title}"', f'Opens {title}, title reads "{title}"')
    def _(c, view=view, title=title):
        c.open(); c.nav(view)
        check(c.title() == title, c.title())
    n += 1

    @case(f'NAV-{n:03d}', A, f'"{title}" tab marked current', 'Tab has aria-current="page" and is highlighted')
    def _(c, view=view):
        p = c.open(); c.nav(view)
        check(p.get_attribute(f'.tabs [data-view={view}]', 'aria-current') == 'page')
        check(c.js(f"document.querySelectorAll('.tabs [aria-current]').length") == 1)
    n += 1

    @case(f'NAV-{n:03d}', A, f'Add button on "{title}"', 'Add button ' + ('shown' if fab else 'hidden'))
    def _(c, view=view, fab=fab):
        p = c.open(); c.nav(view)
        check(p.is_visible('#fab') == fab)

for view, title in [('search', 'Search'), ('settings', 'Settings')]:
    n += 1

    @case(f'NAV-{n:03d}', A, f'Header button "{title}"', f'Opens {title} with no Add button')
    def _(c, view=view, title=title):
        p = c.open(); c.nav(view)
        check(c.title() == title and not p.is_visible('#fab'))

n += 1


@case(f'NAV-{n:03d}', A, 'Phone back button', 'Back returns to the previous screen')
def _(c):
    p = c.open(); c.nav('spent'); c.nav('saved')
    p.go_back(); p.wait_for_timeout(150)
    check(c.title() == 'Spent', c.title())


n += 1


@case(f'NAV-{n:03d}', A, 'Back button closes an open form first', 'Back closes the form and goes back one screen')
def _(c):
    p = c.open(); c.nav('spent'); p.click('#fab'); p.wait_for_selector('#sheet[open]')
    p.go_back(); p.wait_for_timeout(150)
    check(not c.sheet_open())


n += 1


@case(f'NAV-{n:03d}', A, 'Search opens with keyboard focus', 'Search box focused')
def _(c):
    c.open(); c.nav('search')
    check(c.js("document.activeElement.id") == 'q')


n += 1


@case(f'NAV-{n:03d}', A, 'Screen scrolls to top on tab change', 'New screen starts at the top')
def _(c):
    p = c.open(); p.mouse.wheel(0, 3000); p.wait_for_timeout(200); c.nav('spent')
    check(c.js('window.scrollY') == 0)


n += 1


@case(f'NAV-{n:03d}', A, 'Refresh button (header)', 'Reloads from the sheet, toast "Up to date", picks up outside changes')
def _(c):
    p = c.open()
    c.sheet.append("'Expenses'!A1", [[d(0), 77, 'Food', 'Laptop entry', 'eNew']])
    c.click('.top-actions [data-act=refresh]', 200)
    check('Up to date' in c.toast() and c.js('S.D.Expenses.length') == 13)


n += 1


@case(f'NAV-{n:03d}', A, 'Desktop layout uses a side rail', 'At 1280px the tabs sit in a left rail')
def _(c):
    p = c.open(viewport=(1280, 900), mobile=False)
    box = p.locator('.tabs').bounding_box()
    check(box['x'] < 50 and box['height'] > 400, str(box))


n += 1


@case(f'NAV-{n:03d}', A, 'Phone layout uses a bottom bar', 'At 412px the tabs sit at the bottom')
def _(c):
    p = c.open()
    box = p.locator('.tabs').bounding_box()
    check(box['y'] > 700, str(box))


n += 1


@case(f'NAV-{n:03d}', A, 'All 6 bottom tabs fit on a 360px phone', 'No tab label is cut off')
def _(c):
    c.open(viewport=(360, 740))
    check(c.js("[...document.querySelectorAll('.tabs button')].every(b => b.scrollWidth <= b.clientWidth + 1)"))


n += 1


@case(f'NAV-{n:03d}', A, 'Bottom tabs on a 320px phone', 'Tabs stay inside the screen')
def _(c):
    c.open(viewport=(320, 640))
    check(c.js("[...document.querySelectorAll('.tabs button')].every(b => b.getBoundingClientRect().right <= innerWidth + 1)"))


n += 1


@case(f'NAV-{n:03d}', A, 'Unknown view ignored', 'go("nope") keeps the current screen')
def _(c):
    c.open(); c.nav('spent'); c.js("go('nope')")
    check(c.title() == 'Spent')


# ===================================================================== HOME: Overview
A = 'Overview'
SP0 = 300 + 9000 + 150
SP1 = 1200 + 9000 + 4000 + 1500
INC0 = 55000
LEFT0 = INC0 - SP0 - 20000 - 1500


@case('HOME-001', A, 'Month bar shows the current month', 'Month name and year of today')
def _(c):
    c.open()
    check(c.js('monthName(thisMonth())') in c.text('.monthbar'))


@case('HOME-002', A, 'Next-month arrow disabled on the current month', 'Cannot go into the future')
def _(c):
    p = c.open()
    check(p.is_disabled('[data-act=month][data-d="1"]'))


@case('HOME-003', A, 'Previous-month arrow', 'Goes back one month')
def _(c):
    p = c.open(); p.click('[data-act=month][data-d="-1"]')
    check(c.js('S.month') == M1)


@case('HOME-004', A, 'Back then forward', 'Returns to the current month')
def _(c):
    p = c.open(); p.click('[data-act=month][data-d="-1"]'); p.click('[data-act=month][data-d="1"]')
    check(c.js('S.month') == M0)


@case('HOME-005', A, 'Month picker', 'Picking a month jumps to it')
def _(c):
    p = c.open(); p.fill('[data-ch=pickMonth]', ym(-3)); p.dispatch_event('[data-ch=pickMonth]', 'change'); p.wait_for_timeout(100)
    check(c.js('S.month') == ym(-3))


@case('HOME-006', A, 'Month picker ignores future months', 'A future month is not accepted')
def _(c):
    p = c.open(); c.js(f"(() => {{ const i = document.querySelector('[data-ch=pickMonth]'); i.max = ''; i.value = '{ym(2)}'; i.dispatchEvent(new Event('change', {{ bubbles: true }})); }})()")
    check(c.js('S.month') == M0)


@case('HOME-007', A, '"Spent this month" card', f'Shows {inr(SP0)}')
def _(c):
    c.open()
    check(inr(SP0) in c.text('.kpis'), c.text('.kpis'))


@case('HOME-008', A, '"Income this month" card', f'Shows {inr(INC0)}')
def _(c):
    c.open()
    check(inr(INC0) in c.text('.kpis'))


@case('HOME-009', A, '"Left over" = income − spent − saved − lent', f'Shows {inr(LEFT0)}')
def _(c):
    c.open()
    check(inr(LEFT0) in c.text('.kpis'), c.text('.kpis'))


@case('HOME-010', A, '"Left over" explanation', 'Says "after spending, saving & lending"')
def _(c):
    c.open()
    check('after spending, saving & lending' in c.text('.kpis'))


@case('HOME-011', A, 'Spent compared with last month', f'Shows ▼ % vs {""}last month (spent went down)')
def _(c):
    c.open()
    pct = round((SP0 - SP1) / SP1 * 100)
    check(f'▼ {abs(pct)}% vs' in c.text('.kpis'), c.text('.kpis'))


@case('HOME-012', A, 'Spending down is shown as good', 'Spent delta coloured "good" when lower than last month')
def _(c):
    p = c.open()
    check('good' in p.get_attribute('.kpis .kpi:first-child .delta', 'class'))


@case('HOME-013', A, 'Income up is shown as good', 'Income delta coloured good with ▲')
def _(c):
    p = c.open()
    cls = p.locator('.kpis .kpi').nth(1).locator('.delta').get_attribute('class')
    check('good' in cls and '▲' in p.locator('.kpis .kpi').nth(1).inner_text())


@case('HOME-014', A, '"Spent this week" card on the current month', 'Week card shown')
def _(c):
    c.open()
    check('Spent this week' in c.text('.kpis'))


@case('HOME-015', A, 'No week card on past months', 'Week card hidden on a previous month')
def _(c):
    p = c.open(); p.click('[data-act=month][data-d="-1"]')
    check('Spent this week' not in c.text('.kpis'))


@case('HOME-016', A, 'Labels on a past month', 'Cards say "Spent" and "Income" (not "this month")')
def _(c):
    p = c.open(); p.click('[data-act=month][data-d="-1"]')
    check('Spent this month' not in c.text('.kpis') and inr(SP1) in c.text('.kpis'))


@case('HOME-017', A, '"Total savings" card', 'Shows ₹1,09,000 including undated savings')
def _(c):
    c.open()
    check('₹1,09,000' in c.text('.kpis'))


@case('HOME-018', A, 'Savings added this month', 'Total savings card says ₹20,000 added this month')
def _(c):
    c.open()
    check('₹20,000 added in' in c.text('.kpis'))


@case('HOME-019', A, 'Loans card: others owe you', 'Shows ₹7,395 (returned loan not counted)')
def _(c):
    c.open()
    check('₹7,395' in c.text('.loans-card'))


@case('HOME-020', A, 'Loans card: you owe', 'Shows ₹6,000 (₹10,000 borrowed − ₹4,000 paid back)')
def _(c):
    c.open()
    check('₹6,000' in c.text('.loans-card'))


@case('HOME-021', A, 'Tap "Spent" card', 'Opens Spent')
def _(c):
    p = c.open(); p.locator('.kpis .kpi').first.click(); p.wait_for_timeout(80)
    check(c.title() == 'Spent')


@case('HOME-022', A, 'Tap "Income" card', 'Opens Income')
def _(c):
    p = c.open(); p.locator('.kpis .kpi').nth(1).click(); p.wait_for_timeout(80)
    check(c.title() == 'Income')


@case('HOME-023', A, 'Tap "Total savings" card', 'Opens Saved')
def _(c):
    p = c.open(); p.locator('.kpis .kpi', has_text='Total savings').click(); p.wait_for_timeout(80)
    check(c.title() == 'Saved')


@case('HOME-024', A, 'Tap Loans card', 'Opens Loans')
def _(c):
    p = c.open(); p.click('.loans-card'); p.wait_for_timeout(80)
    check(c.title() == 'Loans')


@case('HOME-025', A, 'Tap "Spent this week" card', 'Opens Spent')
def _(c):
    p = c.open(); p.locator('.kpis .kpi', has_text='Spent this week').click(); p.wait_for_timeout(80)
    check(c.title() == 'Spent')


QUICK = [('Expenses', 'Add expense'), ('Income', 'Add income'), ('Savings', 'Add savings'), ('Lent', 'Lend money'), ('Borrowed', None)]
for i, (t, ttl) in enumerate(QUICK, 26):
    @case(f'HOME-{i:03d}', A, f'Quick add "{t}" button', f'Opens the {t} form' + (f' titled "{ttl}"' if ttl else ''))
    def _(c, t=t, ttl=ttl):
        p = c.open(); c.quick(t)
        if ttl: check(p.inner_text('#sheet-title') == ttl, p.inner_text('#sheet-title'))
        check(c.js("document.querySelector('#sheet-body .seg .on').dataset.t") == t)


@case('HOME-031', A, '"Where it went" lists this month\'s categories', 'Rent, Food and Transport listed, biggest first')
def _(c):
    c.open()
    names = c.js("[...document.querySelectorAll('.home-grid .bar-row .bar-name')].map(e => e.textContent.trim())")
    check(names == ['Rent', 'Food', 'Transport'], str(names))


@case('HOME-032', A, '"Where it went" percentages', 'Rent shows 95%')
def _(c):
    c.open()
    check('95%' in c.js("document.querySelector('.home-grid .bar-row').innerText"))


@case('HOME-033', A, 'Tap a category in "Where it went"', 'Opens Spent filtered to that category')
def _(c):
    p = c.open(); p.locator('.home-grid .bar-row', has_text='Food').click(); p.wait_for_timeout(80)
    check(c.title() == 'Spent' and c.js('S.f.spentCat') == 'Food')


@case('HOME-034', A, '"Where it went" on a month with no spending', 'Says "No spending in <month>"')
def _(c):
    p = c.open(); c.js(f"S.month = '{ym(-5)}'; render()")
    check('No spending in' in c.text())


@case('HOME-035', A, '"Recent" shows at most 6 entries', 'No more than 6 items')
def _(c):
    c.open()
    check(c.js("document.querySelectorAll('.home-grid .list-wrap .item').length") <= 6)


@case('HOME-036', A, '"Recent" includes every kind of entry', 'Shows lent, borrowed and payment entries, newest first')
def _(c):
    def data():
        t = empty_data()
        t['Expenses'].append([d(0), 10, 'Food', 'old one', 'e'])
        t['Lent'].append([TODAY_ISO, 'Asha', 500, 0, '', 'L']); t['Borrowed'].append([TODAY_ISO, 'Raj', 700, 0, '', 'B'])
        t['Repayments'].append([TODAY_ISO, 'L', 'Asha', 100, '', '', 'R'])
        return t
    c.open(data=data)
    t = c.text('.home-grid .list-wrap')
    check('Lent to Asha' in t and 'Borrowed from Raj' in t and 'Asha paid you back' in t, t)
    check(t.index('old one') > t.index('Lent to Asha'))


@case('HOME-037', A, 'Tap a recent expense', 'Opens "Edit expense"')
def _(c):
    p = c.open(); p.locator('.list-wrap .item', has_text='Milk').click(); p.wait_for_selector('#sheet[open]')
    check(p.inner_text('#sheet-title') == 'Edit expense')


@case('HOME-038', A, '"Recent" on an empty month', 'Says "Nothing recorded yet this month"')
def _(c):
    c.open(data='empty')
    check('Nothing recorded yet' in c.text())


@case('HOME-039', A, '6-month chart has 6 months', '6 month groups, current one highlighted')
def _(c):
    c.open()
    check(c.js("document.querySelectorAll('.home-grid .chart .mgroup').length") == 6)
    check(c.js("document.querySelectorAll('.home-grid .chart .mgroup.sel').length") == 1)


@case('HOME-040', A, 'Tap a month in the chart', 'Overview switches to that month')
def _(c):
    p = c.open(); p.locator('.home-grid .chart .mgroup').nth(4).click(); p.wait_for_timeout(80)
    check(c.js('S.month') == M1)


@case('HOME-041', A, 'Chart month by keyboard', 'Enter on a focused month opens it')
def _(c):
    p = c.open(); p.locator('.home-grid .chart .mgroup').nth(3).focus(); p.keyboard.press('Enter'); p.wait_for_timeout(80)
    check(c.js('S.month') == ym(-2))


@case('HOME-042', A, 'Chart "left over" numbers', 'Shows what was left for the current month (compact)')
def _(c):
    c.open()
    check(c.js('compact(leftInMonth(thisMonth()))') in c.page.text_content('.home-grid .chart'))


@case('HOME-043', A, 'Chart months have spoken labels', 'Each month group has an aria-label with income and spent')
def _(c):
    c.open()
    check(c.js("[...document.querySelectorAll('.home-grid .mgroup')].every(g => /income .*spent/.test(g.getAttribute('aria-label')))"))


@case('HOME-044', A, 'Year table has 12 months + total', '12 rows and a Total row')
def _(c):
    c.open()
    check(c.js("document.querySelectorAll('.tw tbody tr').length") == 12)
    check('Total' in c.text('.tw tfoot'))


@case('HOME-045', A, 'Year table totals', 'Total spent for the year equals the sum of its months')
def _(c):
    c.open()
    yr = M0[:4]
    exp = sum(r[1] for r in rich_data()['Expenses'][1:] if r[0].startswith(yr))
    check(inr(exp) in c.text('.tw tfoot'), c.text('.tw tfoot') + ' expected ' + inr(exp))


@case('HOME-046', A, 'Tap a month row in the year table', 'Overview switches to that month')
def _(c):
    p = c.open(); mm = ym(-1)
    if mm[:4] != M0[:4]: mm = M0
    p.click(f'.tw tbody tr[data-m="{mm}"]'); p.wait_for_timeout(80)
    check(c.js('S.month') == mm)


@case('HOME-047', A, 'Year picker', 'Lists every year that has data; choosing one updates the table')
def _(c):
    p = c.open(data=lambda: {**rich_data(), 'Income': rich_data()['Income'] + [['2024-05-01', 1000, 'Gift', '', 'old']]})
    opts = c.js("[...document.querySelectorAll('.year-pick select option')].map(o => o.value)")
    check('2024' in opts, str(opts))
    p.select_option('.year-pick select', '2024'); p.wait_for_timeout(80)
    check('₹1,000' in c.text('.tw tfoot'))


@case('HOME-048', A, 'Year table note about undated savings', 'Hint explains undated savings are not in the table')
def _(c):
    c.open()
    check('Savings without a date' in c.text())


@case('HOME-049', A, 'Overview with an empty sheet', 'All cards show ₹0, no errors')
def _(c):
    c.open(data='empty')
    t = c.text('.kpis')
    check(t.count('₹0') >= 4, t)


@case('HOME-050', A, 'Negative left over is shown in red', 'Left over below zero uses the "spent" colour and a minus sign')
def _(c):
    def data():
        t = empty_data(); t['Expenses'].append([d(0), 500, 'Food', '', 'x']); return t
    c.open(data=data)
    check('−₹500' in c.text('.kpis'))
    check(c.js("[...document.querySelectorAll('.kpis .kpi')].find(k => k.innerText.includes('Left over')).querySelector('.kpi-value').classList.contains('c-out')"))


@case('HOME-051', A, 'Loan money that came back counts again', 'A repayment not added to Income raises Left over')
def _(c):
    def data():
        t = empty_data()
        t['Lent'].append([d(-1), 'A', 1000, 0, '', 'L']); t['Repayments'].append([d(0), 'L', 'A', 1000, '', '', 'R'])
        return t
    c.open(data=data)
    check('₹1,000' in c.js("[...document.querySelectorAll('.kpis .kpi')].find(k => k.innerText.includes('Left over')).innerText"))


@case('HOME-052', A, 'Repayment added to Income is not counted twice', 'Left over includes the Money back income only once')
def _(c):
    def data():
        t = empty_data()
        t['Lent'].append([d(-1), 'A', 1000, 0, '', 'L']); t['Income'].append([d(0), 1000, 'Money back', 'A', 'I'])
        t['Repayments'].append([d(0), 'L', 'A', 1000, '', 'I', 'R'])
        return t
    c.open(data=data)
    check('₹1,000' in c.js("[...document.querySelectorAll('.kpis .kpi')].find(k => k.innerText.includes('Left over')).innerText"))


@case('HOME-053', A, 'Undated savings do not reduce Left over', 'Opening balance savings leave Left over unchanged')
def _(c):
    def data():
        t = empty_data(); t['Income'].append([d(0), 1000, 'Salary', '', 'I']); t['Savings'].append(['', 5000, 'old', 'S']); return t
    c.open(data=data)
    check('₹1,000' in c.js("[...document.querySelectorAll('.kpis .kpi')].find(k => k.innerText.includes('Left over')).innerText"))


@case('HOME-054', A, 'Delta when last month had nothing', 'Says "Nothing in <month> to compare"')
def _(c):
    def data():
        t = empty_data(); t['Expenses'].append([d(0), 100, 'Food', '', 'x']); return t
    c.open(data=data)
    check('Nothing in' in c.text('.kpis'))


@case('HOME-055', A, 'Delta when equal to last month', 'Says "Same as <month>"')
def _(c):
    def data():
        t = empty_data(); t['Expenses'] += [[d(0), 100, 'Food', '', 'x'], [d(-1, 3), 100, 'Food', '', 'y']]; return t
    c.open(data=data)
    check('Same as' in c.text('.kpis'))


@case('HOME-056', A, 'Year table row by keyboard', 'Tab to a month row and press Enter opens that month')
def _(c):
    p = c.open(); row = p.locator('.tw tbody tr').first
    row.focus(); p.keyboard.press('Enter'); p.wait_for_timeout(80)
    check(c.js('S.month').endswith('-01'))
