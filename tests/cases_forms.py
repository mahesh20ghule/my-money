"""Add / edit / delete forms for every entry type: validation, saving, editing, deleting."""
from harness import case, check, inr, d, ym, M0, M1, TODAY_ISO, empty_data, rich_data

A = 'Entry forms'
TYPES = ['Expenses', 'Income', 'Savings', 'Lent', 'Borrowed']
TITLE = {'Expenses': 'Add expense', 'Income': 'Add income', 'Savings': 'Add savings', 'Lent': 'Lend money', 'Borrowed': None}
NAMED = {'Lent', 'Borrowed'}


def base_fields(t, amount='100', note='Test note'):
    f = {'Amount': amount, 'Note': note}
    if t in NAMED: f['Name'] = 'Kiran'
    return f


def last_row(c, t):
    rows = c.sheet.rows(t)
    return dict(zip(c.sheet.header(t), rows[-1])) if rows else {}


n = 0


def nid():
    global n
    n += 1
    return f'FORM-{n:03d}'


# ---------------------------------------------------------------- opening forms
for t in TYPES:
    @case(nid(), A, f'Open "{t}" form', 'Form opens' + (f' titled "{TITLE[t]}"' if TITLE[t] else '') + ' with today\'s date')
    def _(c, t=t):
        p = c.open(); c.quick(t)
        if TITLE[t]: check(p.inner_text('#sheet-title') == TITLE[t], p.inner_text('#sheet-title'))
        check(p.input_value('#sheet-body [name=Date]') == TODAY_ISO, p.input_value('#sheet-body [name=Date]'))

for t in TYPES:
    @case(nid(), A, f'Type switcher → "{t}"', f'Switching type inside the form shows the {t} fields')
    def _(c, t=t):
        p = c.open(); c.quick('Expenses' if t != 'Expenses' else 'Income')
        p.click(f'#sheet-body [data-act=switchType][data-t={t}]'); p.wait_for_timeout(60)
        check(c.js("document.querySelector('#sheet-body .seg .on').dataset.t") == t)
        check(p.locator('#sheet-body [name=Name]').count() == (1 if t in NAMED else 0))


@case(nid(), A, 'Expense form shows category chips', 'All 9 default categories, first one selected')
def _(c):
    p = c.open(); c.quick('Expenses')
    vals = c.js("[...document.querySelectorAll('#sheet-body input[name=Category]')].map(i => i.value)")
    check(len(vals) == 9 and vals[0] == 'Food', str(vals))
    check(p.is_checked('#sheet-body input[name=Category][value=Food]'))


@case(nid(), A, 'Income form shows type chips', 'Default income types shown, Salary selected')
def _(c):
    p = c.open(); c.quick('Income')
    check(p.is_checked('#sheet-body input[name=Type][value=Salary]'))
    check(c.js("document.querySelectorAll('#sheet-body input[name=Type]').length") == 6)


@case(nid(), A, 'Amount field gets focus', 'Cursor starts in Amount for Spent/Income/Saved')
def _(c):
    c.open(); c.quick('Expenses')
    check(c.js("document.activeElement.name") == 'Amount')


@case(nid(), A, 'Name field gets focus for loans', 'Cursor starts in "Who borrowed?" for Lent')
def _(c):
    c.open(); c.quick('Lent')
    check(c.js("document.activeElement.name") == 'Name')


@case(nid(), A, 'Amount uses a number keypad', 'Amount input has inputmode="decimal"')
def _(c):
    p = c.open(); c.quick('Expenses')
    check(p.get_attribute('#sheet-body [name=Amount]', 'inputmode') == 'decimal')


@case(nid(), A, 'Sum tip shown on new entries', 'Tip "type sums like 120+45" visible')
def _(c):
    c.open(); c.quick('Expenses')
    check('120+45' in c.text('#sheet-body'))


@case(nid(), A, 'Savings date is optional', 'Savings date label says (optional)')
def _(c):
    c.open(); c.quick('Savings')
    check('(optional)' in c.text('#sheet-body'))


@case(nid(), A, 'Name suggestions for loans', 'Name field suggests people already in Loans')
def _(c):
    c.open(); c.quick('Lent')
    opts = c.js("[...document.querySelectorAll('#names-dl option')].map(o => o.value)")
    check('Vikram' in opts and 'Suresh' in opts, str(opts))


@case(nid(), A, 'Close button (X)', 'Closes the form without saving')
def _(c):
    p = c.open(); n0 = len(c.sheet.rows('Expenses')); c.quick('Expenses'); c.fill(Amount='5')
    p.click('#sheet [data-act=closeSheet]'); p.wait_for_timeout(80)
    check(not c.sheet_open() and len(c.sheet.rows('Expenses')) == n0)


@case(nid(), A, 'Escape key', 'Escape closes the form')
def _(c):
    p = c.open(); c.quick('Expenses'); p.keyboard.press('Escape'); p.wait_for_timeout(80)
    check(not c.sheet_open())


# ---------------------------------------------------------------- amount parsing (Spent form)
AMOUNTS = [
    ('120+45', 165), ('1,200', 1200), ('₹500', 500), (' 250 ', 250), ('100-30', 70), ('0.5', 0.5), ('.5', 0.5),
    ('1+2+3', 6), ('12.50', 12.5), ('1 000', 1000), ('+50', 50), ('9999999999', 9999999999), ('45.99', 45.99),
]
for raw, want in AMOUNTS:
    @case(nid(), A, f'Amount "{raw}"', f'Saved as {want}')
    def _(c, raw=raw, want=want):
        c.open(data='empty'); c.add('Expenses', Amount=raw, Note='amt')
        r = last_row(c, 'Expenses')
        check(abs(float(r.get('Amount', -1)) - want) < 1e-6, f'stored {r.get("Amount")}')

BAD = ['', '0', '-5', 'abc', '1e5', '5-10', '99999999999', '10..5', '12abc', '₹', '0.00', '--5']
for raw in BAD:
    @case(nid(), A, f'Invalid amount "{raw}"', 'Not saved; message "Enter an amount greater than 0"; form stays open')
    def _(c, raw=raw):
        c.open(data='empty'); c.quick('Expenses'); c.fill(Amount=raw); c.submit()
        check(c.sheet_open() and 'greater than 0' in c.toast(), c.toast())
        check(len(c.sheet.rows('Expenses')) == 0)

for t in ['Income', 'Savings', 'Lent', 'Borrowed']:
    for raw in ['', '0']:
        @case(nid(), A, f'{t}: invalid amount "{raw}"', 'Not saved, error shown')
        def _(c, t=t, raw=raw):
            c.open(data='empty'); n0 = len(c.sheet.rows(t)); c.quick(t); c.fill(**base_fields(t, raw)); c.submit()
            check(c.sheet_open() and 'greater than 0' in c.toast() and len(c.sheet.rows(t)) == n0)

    @case(nid(), A, f'{t}: sum in amount "200+50"', 'Saved as 250')
    def _(c, t=t):
        c.open(data='empty'); c.add(t, **base_fields(t, '200+50'))
        check(float(last_row(c, t)['Amount']) == 250)


@case(nid(), A, 'Fix an error and save again', 'After an amount error, correcting it saves once')
def _(c):
    c.open(data='empty'); c.quick('Expenses'); c.fill(Amount='abc'); c.submit()
    c.fill(Amount='80'); c.submit()
    check(not c.sheet_open() and len(c.sheet.rows('Expenses')) == 1)


# ---------------------------------------------------------------- dates
for t in ['Expenses', 'Income', 'Lent', 'Borrowed']:
    @case(nid(), A, f'{t}: date is required', 'Empty date → "Pick a date.", not saved')
    def _(c, t=t):
        c.open(data='empty'); c.quick(t); c.fill(**base_fields(t), Date=''); c.submit()
        check(c.sheet_open() and 'Pick a date' in c.toast(), c.toast())


@case(nid(), A, 'Savings without a date', 'Saved with an empty date (opening balance)')
def _(c):
    c.open(data='empty'); c.add('Savings', Amount='5000', Note='old', Date='')
    check(last_row(c, 'Savings')['Date'] == '')


@case(nid(), A, 'Past date', 'Entry saved with the chosen date and shown in that month')
def _(c):
    c.open(data='empty'); c.add('Expenses', Amount='60', Note='old bill', Date=d(-2, 7))
    check(last_row(c, 'Expenses')['Date'] == d(-2, 7))
    c.js(f"S.month = '{ym(-2)}'; go('spent')")
    check('old bill' in c.text())


@case(nid(), A, 'Entry dated last month is not in this month', 'Spent this month unchanged')
def _(c):
    c.open(data='empty'); c.add('Expenses', Amount='60', Date=d(-1, 7))
    c.nav('spent')
    check('₹0' in c.text('.hero'))


# ---------------------------------------------------------------- saving each type
SAVE_TOAST = {'Expenses': 'Saved ₹100 · Food', 'Income': 'Saved ₹100', 'Savings': 'Saved ₹100', 'Lent': 'Saved ₹100 lent to Kiran', 'Borrowed': 'Saved ₹100 borrowed from Kiran'}
for t in TYPES:
    @case(nid(), A, f'Save a new {t} entry', 'Row added to the sheet with the typed values and an ID')
    def _(c, t=t):
        c.open(data='empty'); c.add(t, **base_fields(t))
        r = last_row(c, t)
        check(float(r['Amount']) == 100 and r['Note'] == 'Test note' and r['ID'] and r['Date'] == TODAY_ISO, str(r))
        if t in NAMED: check(r['Name'] == 'Kiran' and float(r['Repaid']) == 0)

    @case(nid(), A, f'{t} save confirmation', f'Toast "{SAVE_TOAST[t]}"')
    def _(c, t=t):
        c.open(data='empty'); c.add(t, **base_fields(t))
        check(SAVE_TOAST[t] in c.toast(), c.toast())

    @case(nid(), A, f'{t}: form closes after saving', 'Form closed, screen refreshed')
    def _(c, t=t):
        c.open(data='empty'); c.add(t, **base_fields(t))
        check(not c.sheet_open())


@case(nid(), A, 'New expense appears on Spent', 'Shows in today\'s list with its note')
def _(c):
    c.open(data='empty'); c.add('Expenses', Amount='42', Note='Chai'); c.nav('spent')
    check('Chai' in c.text() and 'Today' in c.text())


@case(nid(), A, 'New income appears on Income', 'Shows with + amount')
def _(c):
    c.open(data='empty'); c.add('Income', Amount='900', Note='Bonus'); c.nav('income')
    check('Bonus' in c.text() and '+₹900' in c.text())


@case(nid(), A, 'New savings appear on Saved', 'Total savings goes up')
def _(c):
    c.open(data='empty'); c.add('Savings', Amount='700', Note='RD'); c.nav('saved')
    check('₹700' in c.text('.hero'))


@case(nid(), A, 'New loan appears on Loans', 'Person listed with amount owed')
def _(c):
    c.open(data='empty'); c.add('Lent', Amount='300', Name='Kiran'); c.nav('lent')
    check('Kiran' in c.text() and '₹300' in c.text())


@case(nid(), A, 'Chosen category is saved', 'Picking Health stores Category=Health')
def _(c):
    c.open(data='empty'); c.add('Expenses', Amount='10', Category='Health')
    check(last_row(c, 'Expenses')['Category'] == 'Health')


@case(nid(), A, 'Chosen income type is saved', 'Picking Gift stores Type=Gift')
def _(c):
    c.open(data='empty'); c.add('Income', Amount='10', Type='Gift')
    check(last_row(c, 'Income')['Type'] == 'Gift')


@case(nid(), A, 'Last category is remembered', 'Next new expense pre-selects the last used category')
def _(c):
    p = c.open(data='empty'); c.add('Expenses', Amount='10', Category='Bills'); c.quick('Expenses')
    check(p.is_checked('#sheet-body input[name=Category][value=Bills]'))


@case(nid(), A, 'Last income type is remembered', 'Next income pre-selects the last used type')
def _(c):
    p = c.open(data='empty'); c.add('Income', Amount='10', Type='Interest'); c.quick('Income')
    check(p.is_checked('#sheet-body input[name=Type][value=Interest]'))


@case(nid(), A, 'Note spaces are tidied', 'Leading/trailing/double spaces removed')
def _(c):
    c.open(data='empty'); c.add('Expenses', Amount='10', Note='   two   spaces  ')
    check(last_row(c, 'Expenses')['Note'] == 'two spaces', repr(last_row(c, 'Expenses')['Note']))


@case(nid(), A, 'Note limited to 200 characters', 'Field accepts at most 200 characters')
def _(c):
    p = c.open(data='empty'); c.quick('Expenses')
    check(p.get_attribute('#sheet-body [name=Note]', 'maxlength') == '200')


@case(nid(), A, 'Empty note is fine', 'Entry saved with an empty note; list shows the category')
def _(c):
    c.open(data='empty'); c.add('Expenses', Amount='10', Category='Groceries', Note=''); c.nav('spent')
    check(last_row(c, 'Expenses')['Note'] == '' and 'Groceries' in c.text())


@case(nid(), A, 'Formula-looking note stays text', '"=SUM(A1)" is written RAW, never as a formula')
def _(c):
    c.open(data='empty'); c.add('Expenses', Amount='10', Note='=SUM(A1)')
    check(last_row(c, 'Expenses')['Note'] == '=SUM(A1)')
    appends = [x for x in c.sheet.log if ':append' in x[1]]
    check(appends and all('valueInputOption=RAW' in x[2] for x in appends))


@case(nid(), A, 'HTML in a note is shown as text', '<b>bold</b> appears literally, no tag created')
def _(c):
    c.open(data='empty'); c.add('Expenses', Amount='10', Note='<b>bold</b><img src=x>'); c.nav('spent')
    check('<b>bold</b>' in c.text() and c.js("document.querySelectorAll('#view img, #view b').length") == 0)


@case(nid(), A, 'Unicode / emoji notes', 'Hindi/Marathi text and emoji saved and shown correctly')
def _(c):
    c.open(data='empty'); c.add('Expenses', Amount='10', Note='दूध 🥛 पाव'); c.nav('spent')
    check(last_row(c, 'Expenses')['Note'] == 'दूध 🥛 पाव' and 'दूध 🥛 पाव' in c.text())


@case(nid(), A, 'Double-tap Save', 'Saves only once')
def _(c):
    p = c.open(data='empty'); c.quick('Expenses'); c.fill(Amount='10', Note='once')
    c.js("(() => { const b = document.querySelector('#sheet-foot button[type=submit]'); b.click(); b.click(); b.click(); })()")
    c.idle(300)
    check(len(c.sheet.rows('Expenses')) == 1, str(c.sheet.rows('Expenses')))


@case(nid(), A, 'Enter key saves', 'Pressing Enter in Amount submits the form')
def _(c):
    p = c.open(data='empty'); c.quick('Expenses'); c.fill(Amount='33'); p.press('#sheet-body [name=Amount]', 'Enter'); c.idle(100)
    check(len(c.sheet.rows('Expenses')) == 1)


for t in NAMED:
    @case(nid(), A, f'{t}: name is required', 'Empty name → asks who, not saved')
    def _(c, t=t):
        c.open(data='empty'); c.quick(t); c.fill(Amount='100', Name='  '); c.submit()
        check(c.sheet_open() and 'Enter who' in c.toast(), c.toast())


# ---------------------------------------------------------------- editing
@case(nid(), A, 'Tap an expense to edit', 'Opens "Edit expense" with its values filled in, no type switcher')
def _(c):
    p = c.open(); c.nav('spent'); c.item('Milk')
    check(p.inner_text('#sheet-title') == 'Edit expense')
    check(p.input_value('#sheet-body [name=Amount]') == '300' and p.input_value('#sheet-body [name=Note]') == 'Milk')
    check(p.locator('#sheet-body [data-act=switchType]').count() == 0)


@case(nid(), A, 'Edit amount', 'Changing 300 → 350 updates the same row')
def _(c):
    c.open(); c.nav('spent'); c.item('Milk'); c.fill(Amount='350'); c.submit()
    r = [x for x in c.sheet.rows('Expenses') if x[4] == 'e0a'][0]
    check(r[1] == 350 and len(c.sheet.rows('Expenses')) == 12)


@case(nid(), A, 'Edit shows "Changes saved"', 'Toast confirms')
def _(c):
    c.open(); c.nav('spent'); c.item('Milk'); c.fill(Note='Milk 2L'); c.submit()
    check('Changes saved' in c.toast())


@case(nid(), A, 'Edit category', 'Food → Groceries is saved')
def _(c):
    c.open(); c.nav('spent'); c.item('Milk'); c.fill(Category='Groceries'); c.submit()
    check([x for x in c.sheet.rows('Expenses') if x[4] == 'e0a'][0][2] == 'Groceries')


@case(nid(), A, 'Edit date to last month', 'Entry moves out of this month')
def _(c):
    c.open(); c.nav('spent'); c.item('Milk'); c.fill(Date=d(-1, 9)); c.submit()
    check('Milk' not in c.text())


@case(nid(), A, 'Edit keeps extra sheet columns', 'A column the user added by hand is not wiped by an edit')
def _(c):
    def data():
        t = empty_data(); t['Expenses'][0] = ['Date', 'Amount', 'Category', 'Note', 'ID', 'MyCol']
        t['Expenses'].append([d(0), 10, 'Food', 'x', 'E', 'keep me']); return t
    c.open(data=data); c.nav('spent'); c.item('x'); c.fill(Amount='11'); c.submit()
    check(c.sheet.rows('Expenses')[0][5] == 'keep me', str(c.sheet.rows('Expenses')))


@case(nid(), A, 'Edit income', 'Changing a salary amount saves it')
def _(c):
    c.open(); c.nav('income'); c.item('Logo work'); c.fill(Amount='5500'); c.submit()
    check([x for x in c.sheet.rows('Income') if x[4] == 'i0b'][0][1] == 5500)


@case(nid(), A, 'Edit savings', 'Changing a savings note saves it')
def _(c):
    c.open(); c.nav('saved'); c.item('for bike'); c.fill(Note='bike fund'); c.submit()
    check([x for x in c.sheet.rows('Savings') if x[3] == 's1'][0][2] == 'bike fund')


@case(nid(), A, 'Edit a loan amount', 'Lent amount change saved')
def _(c):
    p = c.open(); c.nav('lent'); c.item('Vikram'); p.locator('#sheet-body .loan [data-act=edit]').first.click(); p.wait_for_timeout(80)
    c.fill(Amount='1500'); c.submit()
    check([x for x in c.sheet.rows('Lent') if x[5] == 'l3'][0][2] == 1500)


@case(nid(), A, 'Loan amount below what was paid back', 'Refused: "can\'t be lower than that"')
def _(c):
    def data():
        t = empty_data(); t['Lent'].append([d(0), 'Asha', 1000, 600, '', 'L']); t['Repayments'].append([d(0), 'L', 'Asha', 600, '', '', 'R']); return t
    p = c.open(data=data); c.nav('lent'); c.page.click('[data-act=lentAll][data-v="1"]'); c.item('Asha')
    p.locator('#sheet-body .loan [data-act=edit]').first.click(); p.wait_for_timeout(80)
    c.fill(Amount='500'); c.submit()
    check("can't be lower" in c.toast(), c.toast())


@case(nid(), A, 'Renaming a loan renames its payments', 'Repayment rows get the new name too')
def _(c):
    def data():
        t = empty_data(); t['Lent'].append([d(0), 'Asha', 1000, 600, '', 'L']); t['Repayments'].append([d(0), 'L', 'Asha', 600, '', '', 'R']); return t
    p = c.open(data=data); c.nav('lent'); c.item('Asha')
    p.locator('#sheet-body .loan [data-act=edit]').first.click(); p.wait_for_timeout(80)
    c.fill(Name='Asha K'); c.submit()
    check(c.sheet.rows('Repayments')[0][2] == 'Asha K' and c.sheet.rows('Lent')[0][1] == 'Asha K')


@case(nid(), A, 'Edit a borrowed loan', 'Borrowed note change saved')
def _(c):
    p = c.open(); c.nav('lent'); p.click('[data-act=loanKind][data-v=borrowed]'); c.item('Suresh')
    p.locator('#sheet-body .loan [data-act=edit]').first.click(); p.wait_for_timeout(80)
    c.fill(Note='Room deposit'); c.submit()
    check(c.sheet.rows('Borrowed')[0][4] == 'Room deposit')


@case(nid(), A, 'Entry changed elsewhere before editing', 'Edit of a row deleted on another device reloads data and explains')
def _(c):
    c.open(); c.nav('spent'); c.item('Milk')
    c.sheet.tabs['Expenses'] = [r for r in c.sheet.tabs['Expenses'] if 'e0a' not in r]
    c.fill(Amount='999'); c.submit(200)
    check('changed somewhere else' in c.toast(), c.toast())
    check(not any(999 in r for r in c.sheet.rows('Expenses')))


@case(nid(), A, 'Rows moved in the sheet', 'Editing after rows were re-ordered by hand changes the right row')
def _(c):
    c.open(); c.nav('spent'); c.item('Milk')
    rows = c.sheet.tabs['Expenses']; c.sheet.tabs['Expenses'] = [rows[0]] + list(reversed(rows[1:]))
    c.fill(Amount='301'); c.submit()
    check([x for x in c.sheet.rows('Expenses') if x[4] == 'e0a'][0][1] == 301)
    check(sum(1 for x in c.sheet.rows('Expenses') if x[1] == 301) == 1)


# ---------------------------------------------------------------- deleting
@case(nid(), A, 'Delete an expense → confirm', 'Row removed from the sheet')
def _(c):
    c.open(); c.nav('spent'); c.item('Milk'); c.page.click('#sheet-foot [data-act=deleteEntry]'); c.ask(True)
    check(not any(x[4] == 'e0a' for x in c.sheet.rows('Expenses')) and len(c.sheet.rows('Expenses')) == 11)


@case(nid(), A, 'Delete confirmation text', 'Dialog shows amount, note and date')
def _(c):
    p = c.open(); c.nav('spent'); c.item('Milk'); p.click('#sheet-foot [data-act=deleteEntry]'); p.wait_for_selector('#ask[open]')
    t = c.text('#ask')
    check('₹300' in t and 'Milk' in t, t)


@case(nid(), A, 'Delete → cancel', 'Nothing deleted, form still open')
def _(c):
    c.open(); c.nav('spent'); c.item('Milk'); c.page.click('#sheet-foot [data-act=deleteEntry]'); c.ask(False)
    check(len(c.sheet.rows('Expenses')) == 12 and c.sheet_open())


@case(nid(), A, 'Undo a delete', 'Undo in the toast puts the entry back')
def _(c):
    p = c.open(); c.nav('spent'); c.item('Milk'); p.click('#sheet-foot [data-act=deleteEntry]'); c.ask(True)
    check('Entry deleted' in c.toast())
    p.click('#toast .toast-act'); c.idle(150)
    check(any(x[3] == 'Milk' for x in c.sheet.rows('Expenses')) and 'Milk' in c.text())


@case(nid(), A, 'Delete removes only that row', 'Neighbouring rows untouched')
def _(c):
    c.open(); before = [r[4] for r in c.sheet.rows('Expenses')]
    c.nav('spent'); c.item('Auto'); c.page.click('#sheet-foot [data-act=deleteEntry]'); c.ask(True)
    after = [r[4] for r in c.sheet.rows('Expenses')]
    check(after == [x for x in before if x != 'e0c'], str(after))


@case(nid(), A, 'Delete an income entry', 'Row removed')
def _(c):
    c.open(); c.nav('income'); c.item('Logo work'); c.page.click('#sheet-foot [data-act=deleteEntry]'); c.ask(True)
    check(not any(x[4] == 'i0b' for x in c.sheet.rows('Income')))


@case(nid(), A, 'Delete a savings entry', 'Row removed, total drops')
def _(c):
    c.open(); c.nav('saved'); c.item('for bike'); c.page.click('#sheet-foot [data-act=deleteEntry]'); c.ask(True)
    check(not any(x[3] == 's1' for x in c.sheet.rows('Savings')) and '₹89,000' in c.text('.hero'))


@case(nid(), A, 'Delete a loan with payments', 'Asks, then deletes the loan and its payments (income stays)')
def _(c):
    p = c.open(); c.nav('lent'); p.click('[data-act=lentAll][data-v="1"]'); c.item('Ravi')
    p.locator('#sheet-body .loan [data-act=edit]').first.click(); p.wait_for_timeout(80)
    p.click('#sheet-foot [data-act=deleteEntry]'); p.wait_for_selector('#ask[open]')
    check('payment' in c.text('#ask'))
    c.ask(True)
    check(not any(x[5] == 'l4' for x in c.sheet.rows('Lent')) and not any(x[1] == 'l4' for x in c.sheet.rows('Repayments')))
    check('Loan deleted' in c.toast())


@case(nid(), A, 'Delete a borrowed loan', 'Borrowed row and its paybacks removed')
def _(c):
    p = c.open(); c.nav('lent'); p.click('[data-act=loanKind][data-v=borrowed]'); c.item('Suresh')
    p.locator('#sheet-body .loan [data-act=edit]').first.click(); p.wait_for_timeout(80)
    p.click('#sheet-foot [data-act=deleteEntry]'); c.ask(True)
    check(len(c.sheet.rows('Borrowed')) == 0 and len(c.sheet.rows('Paybacks')) == 0)


@case(nid(), A, 'Delete an entry already deleted elsewhere', 'Reloads and explains instead of deleting a wrong row')
def _(c):
    c.open(); c.nav('spent'); c.item('Milk')
    c.sheet.tabs['Expenses'] = [r for r in c.sheet.tabs['Expenses'] if 'e0a' not in r]
    n0 = len(c.sheet.rows('Expenses'))
    c.page.click('#sheet-foot [data-act=deleteEntry]'); c.ask(True); c.idle(200)
    check(len(c.sheet.rows('Expenses')) == n0 and 'changed somewhere else' in c.toast(), c.toast())
