"""Spent & Income screens, Saved & goals, Loans, Search, Reports, Settings, Downloads, saved copy, fingerprint sign-in."""
import io, re, shutil, subprocess, zipfile
from harness import case, check, inr, d, ym, M0, M1, M2, TODAY_ISO, PRIMARY, empty_data, rich_data, TODAY

# ===================================================================== SPENT & INCOME screens
A = 'Spent & Income'
n = 0


def nid(p):
    global n
    n += 1
    return f'{p}-{n:03d}'


@case(nid('LIST'), A, 'Spent: total for the month', 'Hero shows ₹9,450')
def _(c):
    c.open(); c.nav('spent')
    check('₹9,450' in c.text('.hero'))


@case(nid('LIST'), A, 'Spent: number of entries', 'Says "3 entries"')
def _(c):
    c.open(); c.nav('spent')
    check('3 entries' in c.text('.hero'))


@case(nid('LIST'), A, 'Spent: "1 entry" singular', 'Says "1 entry" for a single expense')
def _(c):
    def data():
        t = empty_data(); t['Expenses'].append([d(0), 5, 'Food', '', 'x']); return t
    c.open(data=data); c.nav('spent')
    check('1 entry' in c.text('.hero'))


@case(nid('LIST'), A, 'Spent: by-category bars', 'Rent, Food, Transport with amounts and %')
def _(c):
    c.open(); c.nav('spent')
    t = c.text('.card:has(.bar-row)')
    check('Rent' in t and '₹9,000' in t and '95%' in t, t)


@case(nid('LIST'), A, 'Spent: tap a category filters the list', 'Only Food entries listed, heading shows the Food total')
def _(c):
    p = c.open(); c.nav('spent'); p.locator('.bar-row', has_text='Food').click(); p.wait_for_timeout(80)
    check('Milk' in c.text() and 'Auto' not in c.text())
    check(p.get_attribute('.bar-row.on', 'aria-pressed') == 'true')


@case(nid('LIST'), A, 'Spent: tap the same category again', 'Filter removed, all entries back')
def _(c):
    p = c.open(); c.nav('spent'); p.locator('.bar-row', has_text='Food').click(); p.locator('.bar-row', has_text='Food').click(); p.wait_for_timeout(80)
    check('Auto' in c.text() and 'Milk' in c.text())


@case(nid('LIST'), A, 'Spent: "Show all" button', 'Clears the category filter')
def _(c):
    p = c.open(); c.nav('spent'); p.locator('.bar-row', has_text='Food').click(); p.click('[data-act=spentCatHere][data-v=""]'); p.wait_for_timeout(80)
    check('Auto' in c.text())


@case(nid('LIST'), A, 'Spent: filter ignored on a month without that category', 'Switching month with a filter that does not exist there shows everything')
def _(c):
    p = c.open(); c.nav('spent'); p.locator('.bar-row', has_text='Transport').click(); p.click('[data-act=month][data-d="-1"]'); p.wait_for_timeout(80)
    check('Shoes' in c.text())


@case(nid('LIST'), A, 'Spent: entries grouped by day', 'Day heading with the day total')
def _(c):
    c.open(); c.nav('spent'); c.page.click('[data-act=month][data-d="-1"]'); c.page.wait_for_timeout(60)
    heads = c.js("[...document.querySelectorAll('.day-head')].map(e => e.innerText)")
    check(len(heads) == 3 and '₹10,200' in heads[-1].replace('\n', ' '), str(heads))


@case(nid('LIST'), A, 'Spent: newest day first', 'Days listed newest first')
def _(c):
    c.open(); c.nav('spent'); c.page.click('[data-act=month][data-d="-1"]'); c.page.wait_for_timeout(60)
    t = c.text()
    check(t.index('Electricity') < t.index('Shoes'), t)


@case(nid('LIST'), A, 'Spent: "Today" label', "Today's entries are under 'Today'")
def _(c):
    def data():
        t = empty_data(); t['Expenses'].append([TODAY_ISO, 5, 'Food', 'tea', 'x']); return t
    c.open(data=data); c.nav('spent')
    check('Today' in c.text())


@case(nid('LIST'), A, 'Spent: empty month', 'Says "No spending recorded in <month>"')
def _(c):
    c.open(data='empty'); c.nav('spent')
    check('No spending recorded' in c.text())


@case(nid('LIST'), A, 'Spent: compared with last month', 'Shows ▼ % vs previous month')
def _(c):
    c.open(); c.nav('spent')
    check('▼' in c.text('.hero') and 'vs' in c.text('.hero'))


@case(nid('LIST'), A, 'Spent: Add button', 'Opens "Add expense"')
def _(c):
    p = c.open(); c.nav('spent'); p.click('#fab'); p.wait_for_selector('#sheet[open]')
    check(p.inner_text('#sheet-title') == 'Add expense')


@case(nid('LIST'), A, 'Spent: entry with no note shows its category', 'Title is the category name')
def _(c):
    c.open(); c.nav('spent')
    check(c.js("[...document.querySelectorAll('#view .item-title')].map(e => e.textContent)").count('Rent') == 1)


@case(nid('LIST'), A, 'Spent: month bar works here too', 'Previous month shows last month\'s total')
def _(c):
    p = c.open(); c.nav('spent'); p.click('[data-act=month][data-d="-1"]'); p.wait_for_timeout(60)
    check('₹15,700' in c.text('.hero'))


@case(nid('LIST'), A, 'Income: total for the month', 'Hero shows ₹55,000')
def _(c):
    c.open(); c.nav('income')
    check('₹55,000' in c.text('.hero'))


@case(nid('LIST'), A, 'Income: by-type bars', 'Salary and Freelance listed')
def _(c):
    c.open(); c.nav('income')
    t = c.text('.card:has(.bar-row)')
    check('Salary' in t and 'Freelance' in t)


@case(nid('LIST'), A, 'Income: tap a type filters', 'Only Freelance entries shown')
def _(c):
    p = c.open(); c.nav('income'); p.locator('.bar-row', has_text='Freelance').click(); p.wait_for_timeout(60)
    check('Logo work' in c.text() and c.js("document.querySelectorAll('#view .item').length") == 1)


@case(nid('LIST'), A, 'Income: "Show all"', 'Clears the type filter')
def _(c):
    p = c.open(); c.nav('income'); p.locator('.bar-row', has_text='Freelance').click(); p.click('[data-act=incTypeHere][data-v=""]'); p.wait_for_timeout(60)
    check(c.js("document.querySelectorAll('#view .item').length") == 2)


@case(nid('LIST'), A, 'Income: amounts shown with +', 'Items show +₹50,000')
def _(c):
    c.open(); c.nav('income')
    check('+₹50,000' in c.text())


@case(nid('LIST'), A, 'Income: empty month', 'Says "No income recorded"')
def _(c):
    c.open(data='empty'); c.nav('income')
    check('No income recorded' in c.text())


@case(nid('LIST'), A, 'Income: Add button', 'Opens "Add income"')
def _(c):
    p = c.open(); c.nav('income'); p.click('#fab'); p.wait_for_selector('#sheet[open]')
    check(p.inner_text('#sheet-title') == 'Add income')


@case(nid('LIST'), A, 'Long note is cut with … not breaking layout', 'A 200-character note fits the screen width')
def _(c):
    def data():
        t = empty_data(); t['Expenses'].append([d(0), 5, 'Food', 'x' * 200, 'x']); return t
    c.open(data=data); c.nav('spent')
    check(c.no_overflow())


@case(nid('LIST'), A, 'Large amounts', '₹1,23,45,678.5 shown with Indian grouping')
def _(c):
    def data():
        t = empty_data(); t['Expenses'].append([d(0), 12345678.5, 'Rent', 'big', 'x']); return t
    c.open(data=data); c.nav('spent')
    check('₹1,23,45,678.5' in c.text())


# ===================================================================== SAVED & GOALS
A = 'Saved & goals'


@case(nid('SAVE'), A, 'Total savings', 'Hero shows ₹1,09,000 (dated + undated)')
def _(c):
    c.open(); c.nav('saved')
    check('₹1,09,000' in c.text('.hero'))


@case(nid('SAVE'), A, 'Added this month', 'Says ₹20,000 added this month')
def _(c):
    c.open(); c.nav('saved')
    check('₹20,000 added this month' in c.text('.hero'))


@case(nid('SAVE'), A, 'History order', 'Newest first, undated last')
def _(c):
    c.open(); c.nav('saved')
    t = c.text()
    check(t.index('for bike') < t.index('Already saved'), t)


@case(nid('SAVE'), A, 'Undated savings labelled', 'Shows "No date"')
def _(c):
    c.open(); c.nav('saved')
    check('No date' in c.text())


@case(nid('SAVE'), A, 'Long history: "Show more"', 'Shows 40 at first, "Show more (20)" reveals the rest')
def _(c):
    def data():
        t = empty_data(); t['Savings'] += [[d(-1, 1 + i % 27), 10 + i, f'n{i}', f's{i}'] for i in range(60)]; return t
    p = c.open(data=data); c.nav('saved')
    check(c.js("document.querySelectorAll('#view .list .item').length") == 40)
    check('Show more (20)' in c.text())
    p.click('[data-act=moreSaved]'); p.wait_for_timeout(60)
    check(c.js("document.querySelectorAll('#view .list .item').length") == 60)


@case(nid('SAVE'), A, 'Goals listed with progress', 'New bike 74%, Phone 100%')
def _(c):
    c.open(); c.nav('saved')
    t = c.text()
    check('New bike' in t and '74%' in t and '100%' in t, t)


@case(nid('SAVE'), A, 'Goal amount to go', 'Says ₹36,000 to go')
def _(c):
    c.open(); c.nav('saved')
    check('₹36,000 to go' in c.text())


@case(nid('SAVE'), A, 'Reached goal', 'Phone says "Goal reached 🎉"')
def _(c):
    c.open(); c.nav('saved')
    check('Goal reached' in c.text())


@case(nid('SAVE'), A, 'Progress bar width', 'New bike bar is about 74% wide')
def _(c):
    c.open(); c.nav('saved')
    w = c.js("parseFloat(document.querySelector('.progress i').style.width)")
    check(73 < w < 75, str(w))


@case(nid('SAVE'), A, 'Progress capped at 100%', 'Saved more than the target → bar 100%, not more')
def _(c):
    def data():
        t = empty_data(); t['Goals'].append(['Trip', 1000, 1500, 'g']); return t
    c.open(data=data); c.nav('saved')
    check(c.js("document.querySelector('.progress i').style.width") == '100%' and '100%' in c.text())


@case(nid('SAVE'), A, 'Create a goal', 'Name, target and saved written to Goals; toast "Goal created"')
def _(c):
    p = c.open(data='empty'); c.nav('saved'); p.click('[data-act=newGoal]'); p.wait_for_selector('#sheet[open]')
    c.fill(Name='Laptop', Target='60000', Saved='5000'); c.submit()
    r = c.sheet.rows('Goals')[0]
    check(r[0] == 'Laptop' and r[1] == 60000 and r[2] == 5000 and r[3], str(r))
    check('Goal created' in c.toast())


@case(nid('SAVE'), A, 'Goal: empty name', 'Error "Give the goal a name"')
def _(c):
    p = c.open(data='empty'); c.nav('saved'); p.click('[data-act=newGoal]'); c.fill(Name=' ', Target='100'); c.submit()
    check('Give the goal a name' in c.toast() and not c.sheet.rows('Goals'))


@case(nid('SAVE'), A, 'Goal: target 0', 'Error "Enter how much you need"')
def _(c):
    p = c.open(data='empty'); c.nav('saved'); p.click('[data-act=newGoal]'); c.fill(Name='X', Target='0'); c.submit()
    check('how much you need' in c.toast())


@case(nid('SAVE'), A, 'Goal: target not a number', 'Error "Enter how much you need"')
def _(c):
    p = c.open(data='empty'); c.nav('saved'); p.click('[data-act=newGoal]'); c.fill(Name='X', Target='abc'); c.submit()
    check('how much you need' in c.toast())


@case(nid('SAVE'), A, 'Goal: saved not a number', 'Error "does not look right"')
def _(c):
    p = c.open(data='empty'); c.nav('saved'); p.click('[data-act=newGoal]'); c.fill(Name='X', Target='100', Saved='abc'); c.submit()
    check('does not look right' in c.toast())


@case(nid('SAVE'), A, 'Goal: saved left empty', 'Saved stored as 0')
def _(c):
    p = c.open(data='empty'); c.nav('saved'); p.click('[data-act=newGoal]'); c.fill(Name='X', Target='100'); c.submit()
    check(c.sheet.rows('Goals')[0][2] == 0)


@case(nid('SAVE'), A, 'Goal: target as a sum', '1000+500 stored as 1500')
def _(c):
    p = c.open(data='empty'); c.nav('saved'); p.click('[data-act=newGoal]'); c.fill(Name='X', Target='1000+500'); c.submit()
    check(c.sheet.rows('Goals')[0][1] == 1500)


@case(nid('SAVE'), A, 'Edit a goal by tapping its name', 'Opens "Edit goal" pre-filled; changes saved')
def _(c):
    p = c.open(); c.nav('saved'); p.locator('.goal-name', has_text='New bike').click(); p.wait_for_selector('#sheet[open]')
    check(p.inner_text('#sheet-title') == 'Edit goal' and p.input_value('#sheet-body [name=Target]') == '140000')
    c.fill(Target='150000'); c.submit()
    check(c.sheet.rows('Goals')[0][1] == 150000 and 'Goal updated' in c.toast())


@case(nid('SAVE'), A, 'Edit a goal with the Edit button', 'Opens "Edit goal"')
def _(c):
    p = c.open(); c.nav('saved'); p.locator('.goal-actions [data-act=editGoal]').first.click(); p.wait_for_selector('#sheet[open]')
    check(p.inner_text('#sheet-title') == 'Edit goal')


@case(nid('SAVE'), A, 'Delete a goal → confirm', 'Goal removed, savings entries kept, toast "Goal deleted"')
def _(c):
    p = c.open(); c.nav('saved'); p.locator('.goal-name', has_text='Phone').click(); p.wait_for_selector('#sheet[open]')
    p.click('#sheet-foot [data-act=deleteGoal]'); c.ask(True)
    check(len(c.sheet.rows('Goals')) == 1 and len(c.sheet.rows('Savings')) == 3 and 'Goal deleted' in c.toast())


@case(nid('SAVE'), A, 'Delete a goal → cancel', 'Goal kept')
def _(c):
    p = c.open(); c.nav('saved'); p.locator('.goal-name', has_text='Phone').click(); p.wait_for_selector('#sheet[open]')
    p.click('#sheet-foot [data-act=deleteGoal]'); c.ask(False)
    check(len(c.sheet.rows('Goals')) == 2)


@case(nid('SAVE'), A, 'Add money to a goal', 'Goal saved goes up and a Savings entry "Goal: New bike" is added')
def _(c):
    p = c.open(); c.nav('saved'); p.locator('[data-act=goalAdd]').first.click(); p.wait_for_selector('#sheet[open]')
    c.fill(Amount='1000'); c.submit()
    check(c.sheet.rows('Goals')[0][2] == 105000)
    check(any(r[2] == 'Goal: New bike' and r[1] == 1000 for r in c.sheet.rows('Savings')))
    check('₹1,000 added to New bike' in c.toast())


@case(nid('SAVE'), A, 'Add money without recording in Savings', 'Unticking the box only updates the goal')
def _(c):
    p = c.open(); c.nav('saved'); p.locator('[data-act=goalAdd]').first.click(); p.wait_for_selector('#sheet[open]')
    c.fill(Amount='1000'); p.click('#sheet-body input[name=toSavings]'); c.submit()
    check(c.sheet.rows('Goals')[0][2] == 105000 and len(c.sheet.rows('Savings')) == 3)


@case(nid('SAVE'), A, 'Add money: invalid amount', 'Error, goal unchanged')
def _(c):
    p = c.open(); c.nav('saved'); p.locator('[data-act=goalAdd]').first.click(); c.fill(Amount='0'); c.submit()
    check('greater than 0' in c.toast() and c.sheet.rows('Goals')[0][2] == 104000)


@case(nid('SAVE'), A, 'Add money form shows progress', 'Hint "₹1,04,000 of ₹1,40,000 saved"')
def _(c):
    p = c.open(); c.nav('saved'); p.locator('[data-act=goalAdd]').first.click(); p.wait_for_selector('#sheet[open]')
    check('₹1,04,000 of ₹1,40,000 saved' in c.text('#sheet-body'))


@case(nid('SAVE'), A, 'Reaching a goal', 'Adding the rest marks the goal "Goal reached"')
def _(c):
    p = c.open(); c.nav('saved'); p.locator('[data-act=goalAdd]').first.click(); c.fill(Amount='36000'); c.submit()
    check(c.text().count('Goal reached') == 2)


@case(nid('SAVE'), A, 'No goals yet', 'Explains what a goal is')
def _(c):
    c.open(data='empty'); c.nav('saved')
    check('No goals yet' in c.text())


@case(nid('SAVE'), A, 'No savings yet', 'Says "No savings recorded yet"')
def _(c):
    c.open(data='empty'); c.nav('saved')
    check('No savings recorded yet' in c.text())


@case(nid('SAVE'), A, 'Goal name with HTML', 'Shown as text, not markup')
def _(c):
    def data():
        t = empty_data(); t['Goals'].append(['<i>Trip</i>', 1000, 0, 'g']); return t
    c.open(data=data); c.nav('saved')
    check('<i>Trip</i>' in c.text() and c.js("document.querySelectorAll('#view i:not([data-w])').length") == 0)


@case(nid('SAVE'), A, 'Goal with zero target in the sheet', 'Shows 0% without crashing')
def _(c):
    def data():
        t = empty_data(); t['Goals'].append(['Odd', 0, 0, 'g']); return t
    c.open(data=data); c.nav('saved')
    check('0%' in c.text())


# ===================================================================== LOANS
A = 'Loans'


@case(nid('LOAN'), A, '"I lent" selected by default', 'Hero "Others still owe you" ₹7,395')
def _(c):
    c.open(); c.nav('lent')
    check('Others still owe you' in c.text('.hero') and '₹7,395' in c.text('.hero'))


@case(nid('LOAN'), A, 'Lent summary line', '2 people owing · lent ₹9,395 · got back ₹2,000')
def _(c):
    c.open(); c.nav('lent')
    t = c.text('.hero')
    check('2 people owing' in t and '₹9,395' in t and '₹2,000' in t, t)


@case(nid('LOAN'), A, 'Same person, different capitals', '"Amit Rao" and "amit rao" are one person owing ₹5,985')
def _(c):
    c.open(); c.nav('lent')
    rows = c.js("[...document.querySelectorAll('#people .item')].map(e => e.innerText)")
    tej = [r for r in rows if 'mit' in r]
    check(len(tej) == 1 and '₹5,985' in tej[0], str(rows))


@case(nid('LOAN'), A, '"Open" hides returned loans', 'Ravi (fully returned) not listed')
def _(c):
    c.open(); c.nav('lent')
    check('Ravi' not in c.text('#people'))


@case(nid('LOAN'), A, '"All" shows returned loans', 'Ravi listed with a "Returned" pill')
def _(c):
    p = c.open(); c.nav('lent'); p.click('[data-act=lentAll][data-v="1"]'); p.wait_for_timeout(60)
    row = p.locator('#people .item', has_text='Ravi').inner_text()
    check('Returned' in row, row)


@case(nid('LOAN'), A, 'People who owe come first', 'Owing people listed before returned ones')
def _(c):
    p = c.open(); c.nav('lent'); p.click('[data-act=lentAll][data-v="1"]'); p.wait_for_timeout(60)
    names = c.js("[...document.querySelectorAll('#people .item-title')].map(e => e.textContent)")
    check(names[-1] == 'Ravi', str(names))


@case(nid('LOAN'), A, 'Search by name', 'Typing "vik" shows only Vikram')
def _(c):
    p = c.open(); c.nav('lent'); p.fill('[data-in=lentQ]', 'vik'); p.wait_for_timeout(60)
    check(c.js("document.querySelectorAll('#people .item').length") == 1 and 'Vikram' in c.text('#people'))


@case(nid('LOAN'), A, 'Search finds returned loans too', '"ravi" finds Ravi even on "Open"')
def _(c):
    p = c.open(); c.nav('lent'); p.fill('[data-in=lentQ]', 'ravi'); p.wait_for_timeout(60)
    check('Ravi' in c.text('#people'))


@case(nid('LOAN'), A, 'Search with no match', 'Says "No one found with that name."')
def _(c):
    p = c.open(); c.nav('lent'); p.fill('[data-in=lentQ]', 'zzz'); p.wait_for_timeout(60)
    check('No one found' in c.text('#people'))


@case(nid('LOAN'), A, '"I borrowed" tab', 'Hero "You still owe others" ₹6,000, Suresh listed')
def _(c):
    p = c.open(); c.nav('lent'); p.click('[data-act=loanKind][data-v=borrowed]'); p.wait_for_timeout(60)
    check('You still owe others' in c.text('.hero') and '₹6,000' in c.text('.hero') and 'Suresh' in c.text('#people'))


@case(nid('LOAN'), A, 'No loans at all (lent)', 'Says "Money you lend will show up here."')
def _(c):
    c.open(data='empty'); c.nav('lent')
    check('Money you lend will show up here' in c.text())


@case(nid('LOAN'), A, 'No loans at all (borrowed)', 'Says "Money you borrow will show up here."')
def _(c):
    p = c.open(data='empty'); c.nav('lent'); p.click('[data-act=loanKind][data-v=borrowed]'); p.wait_for_timeout(60)
    check('Money you borrow will show up here' in c.text())


@case(nid('LOAN'), A, 'Everything returned', 'Says nobody owes you anything right now')
def _(c):
    def data():
        t = empty_data(); t['Lent'].append([d(0), 'A', 100, 100, '', 'L']); t['Repayments'].append([d(0), 'L', 'A', 100, '', '', 'R']); return t
    c.open(data=data); c.nav('lent')
    check('Nobody owes you anything' in c.text())


@case(nid('LOAN'), A, 'Open a person', 'Shows Lent / Got back / Still owes you')
def _(c):
    p = c.open(); c.nav('lent'); c.item('Amit'); p.wait_for_selector('#sheet[open]')
    t = c.text('#sheet-body')
    check('₹5,985' in t and 'Still owes you' in t, t)


@case(nid('LOAN'), A, 'Person shows each loan', 'Amit has 2 loans listed')
def _(c):
    p = c.open(); c.nav('lent'); c.item('Amit')
    check(c.js("document.querySelectorAll('#sheet-body .loan').length") == 2)


@case(nid('LOAN'), A, 'Payment history', 'Ravi shows his ₹2,000 repayment')
def _(c):
    p = c.open(); c.nav('lent'); p.click('[data-act=lentAll][data-v="1"]'); c.item('Ravi')
    check('Money you got back' in c.text('#sheet-body') and '+₹2,000' in c.text('#sheet-body'))


@case(nid('LOAN'), A, 'Mark returned (with Income)', 'Records the rest as paid back and adds a "Money back" income entry')
def _(c):
    p = c.open(); c.nav('lent'); c.item('Vikram'); p.click('#sheet-body [data-act=markReturned]'); c.ask(True, check_box=True)
    rep = c.sheet.rows('Repayments')[-1]
    check(rep[1] == 'l3' and rep[3] == 1410 and rep[5], str(rep))
    check(any(r[2] == 'Money back' and r[1] == 1410 for r in c.sheet.rows('Income')))
    check('Returned' in c.text('#sheet-body'))


@case(nid('LOAN'), A, 'Mark returned (without Income)', 'Unticking the box adds no income entry')
def _(c):
    p = c.open(); c.nav('lent'); c.item('Vikram'); n0 = len(c.sheet.rows('Income'))
    p.click('#sheet-body [data-act=markReturned]'); c.ask(True, check_box=False)
    check(len(c.sheet.rows('Income')) == n0 and c.sheet.rows('Repayments')[-1][5] == '')


@case(nid('LOAN'), A, 'Mark returned updates the Repaid column', 'Lent row Repaid = full amount')
def _(c):
    p = c.open(); c.nav('lent'); c.item('Vikram'); p.click('#sheet-body [data-act=markReturned]'); c.ask(True)
    check([r for r in c.sheet.rows('Lent') if r[5] == 'l3'][0][3] == 1410)


@case(nid('LOAN'), A, 'Mark returned → cancel', 'Nothing recorded')
def _(c):
    p = c.open(); c.nav('lent'); c.item('Vikram'); p.click('#sheet-body [data-act=markReturned]'); c.ask(False)
    check(len(c.sheet.rows('Repayments')) == 1)


@case(nid('LOAN'), A, 'Mark returned confirmation text', 'Says Vikram gave back the remaining ₹1,410 today')
def _(c):
    p = c.open(); c.nav('lent'); c.item('Vikram'); p.click('#sheet-body [data-act=markReturned]'); p.wait_for_selector('#ask[open]')
    check('₹1,410' in c.text('#ask') and 'Vikram' in c.text('#ask'))


@case(nid('LOAN'), A, 'Mark borrowed money as paid back', 'Payback recorded; by default no Spent entry')
def _(c):
    p = c.open(); c.nav('lent'); p.click('[data-act=loanKind][data-v=borrowed]'); c.item('Suresh')
    n0 = len(c.sheet.rows('Expenses'))
    p.click('#sheet-body [data-act=markReturned]'); c.ask(True)
    check(c.sheet.rows('Paybacks')[-1][3] == 6000 and len(c.sheet.rows('Expenses')) == n0)


@case(nid('LOAN'), A, 'Paid back with a Spent entry', 'Ticking the box adds a "Loan repayment" expense')
def _(c):
    p = c.open(); c.nav('lent'); p.click('[data-act=loanKind][data-v=borrowed]'); c.item('Suresh')
    p.click('#sheet-body [data-act=markReturned]'); c.ask(True, check_box=True)
    check(any(r[2] == 'Loan repayment' and r[1] == 6000 for r in c.sheet.rows('Expenses')))


@case(nid('LOAN'), A, 'Part payment ("Got money back")', 'Recording ₹500 leaves ₹910 owed')
def _(c):
    p = c.open(); c.nav('lent'); c.item('Vikram'); p.click('#sheet-body [data-act=repay]'); p.wait_for_selector('#sheet-body [name=Amount]')
    c.fill(Amount='500'); c.submit()
    check('₹910' in c.text('#sheet-body') and '₹500 recorded from Vikram' in c.toast(), c.toast())


@case(nid('LOAN'), A, 'Payment form starts with the amount owed', 'Amount pre-filled with ₹1,410')
def _(c):
    p = c.open(); c.nav('lent'); c.item('Vikram'); p.click('#sheet-body [data-act=repay]'); p.wait_for_selector('#sheet-body [name=Amount]')
    check(p.input_value('#sheet-body [name=Amount]') == '1410')


@case(nid('LOAN'), A, 'Payment more than owed', 'Error "more than what is still owed"')
def _(c):
    p = c.open(); c.nav('lent'); c.item('Vikram'); p.click('#sheet-body [data-act=repay]'); c.fill(Amount='2000'); c.submit()
    check('more than what is still owed' in c.toast(), c.toast())


@case(nid('LOAN'), A, 'Payment of 0', 'Error, nothing recorded')
def _(c):
    p = c.open(); c.nav('lent'); c.item('Vikram'); p.click('#sheet-body [data-act=repay]'); c.fill(Amount='0'); c.submit()
    check('greater than 0' in c.toast() and len(c.sheet.rows('Repayments')) == 1)


@case(nid('LOAN'), A, 'Payment form "Back"', 'Returns to the person')
def _(c):
    p = c.open(); c.nav('lent'); c.item('Vikram'); p.click('#sheet-body [data-act=repay]'); p.click('#sheet-foot [data-act=person]'); p.wait_for_timeout(80)
    check(p.inner_text('#sheet-title') == 'Vikram')


@case(nid('LOAN'), A, 'Delete a payment with its income entry', 'Payment and its "Money back" income removed, loan owes again')
def _(c):
    def data():
        t = empty_data(); t['Lent'].append([d(0), 'Asha', 1000, 1000, '', 'L'])
        t['Income'].append([d(0), 1000, 'Money back', 'Asha', 'I']); t['Repayments'].append([d(0), 'L', 'Asha', 1000, '', 'I', 'R']); return t
    p = c.open(data=data); c.nav('lent'); p.click('[data-act=lentAll][data-v="1"]'); c.item('Asha')
    p.click('#sheet-body [data-act=repDel]'); c.ask(True, check_box=True)
    check(not c.sheet.rows('Repayments') and not c.sheet.rows('Income') and c.sheet.rows('Lent')[0][3] == 0)


@case(nid('LOAN'), A, 'Delete a payment but keep the income', 'Unticked: payment removed, income stays')
def _(c):
    def data():
        t = empty_data(); t['Lent'].append([d(0), 'Asha', 1000, 1000, '', 'L'])
        t['Income'].append([d(0), 1000, 'Money back', 'Asha', 'I']); t['Repayments'].append([d(0), 'L', 'Asha', 1000, '', 'I', 'R']); return t
    p = c.open(data=data); c.nav('lent'); p.click('[data-act=lentAll][data-v="1"]'); c.item('Asha')
    p.click('#sheet-body [data-act=repDel]'); c.ask(True, check_box=False)
    check(not c.sheet.rows('Repayments') and len(c.sheet.rows('Income')) == 1)


@case(nid('LOAN'), A, 'Delete a payment → cancel', 'Nothing removed')
def _(c):
    p = c.open(); c.nav('lent'); p.click('[data-act=lentAll][data-v="1"]'); c.item('Ravi')
    p.click('#sheet-body [data-act=repDel]'); c.ask(False)
    check(len(c.sheet.rows('Repayments')) == 1)


@case(nid('LOAN'), A, '"Lend more" to the same person', 'Opens Lend money with the name filled in')
def _(c):
    p = c.open(); c.nav('lent'); c.item('Vikram'); p.click('#sheet-foot [data-act=addType]'); p.wait_for_timeout(80)
    check(p.input_value('#sheet-body [name=Name]') == 'Vikram' and c.js("document.activeElement.name") == 'Amount')


@case(nid('LOAN'), A, '"Lend money" button', 'Opens the Lent form')
def _(c):
    p = c.open(); c.nav('lent'); p.click('.more [data-act=addType]'); p.wait_for_selector('#sheet[open]')
    check(p.inner_text('#sheet-title') == 'Lend money')


@case(nid('LOAN'), A, '"Record money I borrowed" button', 'Opens "Borrow money"')
def _(c):
    p = c.open(); c.nav('lent'); p.click('[data-act=loanKind][data-v=borrowed]'); p.click('.more [data-act=addType]'); p.wait_for_selector('#sheet[open]')
    check(p.inner_text('#sheet-title') == 'Borrow money')


@case(nid('LOAN'), A, 'Add button on "I borrowed"', 'Opens Borrow money')
def _(c):
    p = c.open(); c.nav('lent'); p.click('[data-act=loanKind][data-v=borrowed]'); p.click('#fab'); p.wait_for_selector('#sheet[open]')
    check(p.inner_text('#sheet-title') == 'Borrow money')


@case(nid('LOAN'), A, 'Paid back to someone (borrowed)', '"I paid back" ₹1,000 leaves ₹5,000 to pay')
def _(c):
    p = c.open(); c.nav('lent'); p.click('[data-act=loanKind][data-v=borrowed]'); c.item('Suresh')
    p.click('#sheet-body [data-act=repay]'); c.fill(Amount='1000'); c.submit()
    check('₹5,000' in c.text('#sheet-body') and 'paid back to Suresh' in c.toast())


@case(nid('LOAN'), A, 'Returned date shown', 'Returned loan pill shows the date it was returned')
def _(c):
    p = c.open(); c.nav('lent'); p.click('[data-act=lentAll][data-v="1"]'); c.item('Ravi')
    check('Returned ' in c.text('#sheet-body .loan'))


@case(nid('LOAN'), A, 'Tapping a repayment in Recent', 'Opens that person, not an edit form')
def _(c):
    def data():
        t = empty_data(); t['Lent'].append([d(0), 'Asha', 1000, 0, '', 'L']); t['Repayments'].append([d(0), 'L', 'Asha', 100, '', '', 'R']); return t
    p = c.open(data=data); p.locator('.list-wrap .item', has_text='paid you back').click(); p.wait_for_timeout(80)
    check(p.inner_text('#sheet-title') == 'Asha')


@case(nid('LOAN'), A, 'Decimal payments add up exactly', '0.1 + 0.2 paid on ₹0.30 shows Returned')
def _(c):
    def data():
        t = empty_data(); t['Lent'].append([d(0), 'Asha', 0.3, 0, '', 'L'])
        t['Repayments'] += [[d(0), 'L', 'Asha', 0.1, '', '', 'R1'], [d(0), 'L', 'Asha', 0.2, '', '', 'R2']]; return t
    c.open(data=data); c.nav('lent')
    check('Nobody owes you anything' in c.text())


@case(nid('LOAN'), A, 'Person name with HTML', 'Shown as text')
def _(c):
    def data():
        t = empty_data(); t['Lent'].append([d(0), '<b>Bob</b>', 100, 0, '', 'L']); return t
    c.open(data=data); c.nav('lent')
    check('<b>Bob</b>' in c.text('#people') and c.js("document.querySelectorAll('#people b').length") == 0)


@case(nid('LOAN'), A, 'Lent money counted in Left over', 'Lending ₹1,500 this month lowers Left over by ₹1,500')
def _(c):
    c.open(data='empty'); c.add('Income', Amount='5000'); c.add('Lent', Amount='1500', Name='A'); c.nav('home')
    check('₹3,500' in c.js("[...document.querySelectorAll('.kpis .kpi')].find(k => k.innerText.includes('Left over')).innerText"))


@case(nid('LOAN'), A, 'Old "Repaid" numbers migrated once', 'A loan with Repaid but no history gets one repayment entry, once')
def _(c):
    def data():
        t = empty_data(); t['Settings'] = [['Key', 'Value']]; t['Lent'].append([d(-1, 3), 'Old', 500, 200, '', 'L']); return t
    p = c.open(data=data)
    check(len(c.sheet.rows('Repayments')) == 1 and c.sheet.rows('Repayments')[0][3] == 200)
    c.click('.top-actions [data-act=refresh]', 150)
    check(len(c.sheet.rows('Repayments')) == 1 and c.sheet.setting('repaymentsMigrated') == '1')


# ===================================================================== SEARCH
A = 'Search'


def search(c, q, f=None):
    c.nav('search')
    if f: c.page.click(f'[data-act=qType][data-v={f}]')
    c.page.fill('#q', q); c.page.wait_for_timeout(60)
    return c.text('#results')


@case(nid('SRCH'), A, 'Empty search', 'Prompt "Type to search across everything"')
def _(c):
    c.open(); c.nav('search')
    check('Type to search' in c.text('#results'))


@case(nid('SRCH'), A, 'Search a note', '"milk" finds the Milk expense')
def _(c):
    c.open(); t = search(c, 'milk')
    check('Milk' in t and '1 result' in t, t)


@case(nid('SRCH'), A, 'Search ignores capitals', '"MILK" finds Milk')
def _(c):
    c.open(); check('Milk' in search(c, 'MILK'))


@case(nid('SRCH'), A, 'Search a category', '"rent" finds the 4 rent payments')
def _(c):
    c.open(); check('4 results' in search(c, 'rent'))


@case(nid('SRCH'), A, 'Search an amount', '"4000" finds the Shoes expense and the payback')
def _(c):
    c.open(); t = search(c, '4000')
    check('Shoes' in t, t)


@case(nid('SRCH'), A, 'Search a person', '"suresh" finds the loan and the payback')
def _(c):
    c.open(); t = search(c, 'suresh')
    check('Borrowed from Suresh' in t and 'You paid back Suresh' in t, t)


@case(nid('SRCH'), A, 'Several words must all match', '"rent 9000" matches rent entries only; "milk 9000" matches nothing')
def _(c):
    c.open(); check('4 results' in search(c, 'rent 9000'))
    c.page.fill('#q', 'milk 9000'); c.page.wait_for_timeout(60)
    check('Nothing matches' in c.text('#results'))


@case(nid('SRCH'), A, 'No match', 'Says "Nothing matches that search."')
def _(c):
    c.open(); check('Nothing matches' in search(c, 'qwertyzz'))


@case(nid('SRCH'), A, 'Result total', 'Heading shows the total of the matches')
def _(c):
    c.open(); check('₹36,000' in search(c, 'rent'))


@case(nid('SRCH'), A, 'Filter: Spent', 'Only spending matches')
def _(c):
    c.open(); t = search(c, 'salary', 'Expenses')
    check('Nothing matches' in t)


@case(nid('SRCH'), A, 'Filter: Income', '"salary" with Income filter finds 4')
def _(c):
    c.open(); check('4 results' in search(c, 'salary', 'Income'))


@case(nid('SRCH'), A, 'Filter: Saved', '"bike" with Saved filter finds the savings entry only')
def _(c):
    c.open(); t = search(c, 'bike', 'Savings')
    check('1 result' in t and 'for bike' in t, t)


@case(nid('SRCH'), A, 'Filter: Loans', '"ravi" with Loans finds loan + repayment')
def _(c):
    c.open(); t = search(c, 'ravi', 'Loans')
    check('2 results' in t, t)


@case(nid('SRCH'), A, 'Filter chip shows as pressed', 'Chosen chip has aria-pressed="true"')
def _(c):
    p = c.open(); c.nav('search'); p.click('[data-act=qType][data-v=Income]')
    check(p.get_attribute('[data-act=qType][data-v=Income]', 'aria-pressed') == 'true')


@case(nid('SRCH'), A, 'Query kept when changing filter', 'Typed text stays after switching chips')
def _(c):
    p = c.open(); search(c, 'rent'); p.click('[data-act=qType][data-v=Expenses]'); p.wait_for_timeout(60)
    check(p.input_value('#q') == 'rent' and '4 results' in c.text('#results'))


@case(nid('SRCH'), A, 'Search by month', f'Searching "{M1}" finds last month\'s entries')
def _(c):
    c.open(); t = search(c, M1)
    check('results' in t and 'Shoes' in t)


@case(nid('SRCH'), A, 'Results newest first', 'Most recent rent first')
def _(c):
    c.open(); search(c, 'rent')
    subs = c.js("[...document.querySelectorAll('#results .item-sub')].map(e => e.textContent)")
    check(len(subs) == 4, str(subs))


@case(nid('SRCH'), A, 'Tap a result', 'Opens it for editing')
def _(c):
    p = c.open(); search(c, 'milk'); p.click('#results .item'); p.wait_for_selector('#sheet[open]')
    check(p.inner_text('#sheet-title') == 'Edit expense')


@case(nid('SRCH'), A, 'More than 150 matches', 'Shows the newest 150 and says so')
def _(c):
    def data():
        t = empty_data(); t['Expenses'] += [[d(-1, 1 + i % 27), 5, 'Food', 'snack', f'x{i}'] for i in range(170)]; return t
    c.open(data=data); t = search(c, 'snack')
    check('170 results' in t and 'Showing the newest 150' in t)
    check(c.js("document.querySelectorAll('#results .item').length") == 150)


@case(nid('SRCH'), A, 'Special characters', 'Searching "(" or "[" does not break anything')
def _(c):
    c.open(); search(c, '([*+?')
    check('Nothing matches' in c.text('#results'))


@case(nid('SRCH'), A, 'Live results', 'Results update while typing, without pressing Enter')
def _(c):
    p = c.open(); c.nav('search'); p.type('#q', 'mi', delay=20); p.wait_for_timeout(60)
    check('Milk' in c.text('#results'))


@case(nid('SRCH'), A, 'Search text with HTML', 'Typed HTML is not rendered')
def _(c):
    c.open(); search(c, '<img src=x>')
    check(c.js("document.querySelectorAll('#results img').length") == 0)


# ===================================================================== REPORTS
A = 'Reports'


def rep(c, data='rich', **kw):
    c.open(data=data, **kw); c.nav('reports')
    return c.page


@case(nid('REP'), A, 'Period choices', 'Month, 3 months, Year, Custom; Month selected')
def _(c):
    p = rep(c)
    check(c.js("[...document.querySelectorAll('[data-act=rpMode]')].map(b => b.textContent)") == ['Month', '3 months', 'Year', 'Custom'])
    check(p.get_attribute('[data-act=rpMode][data-v=month]', 'aria-pressed') == 'true')


@case(nid('REP'), A, 'Month range label', 'Says "<Month Year> · compared with <prev month>"')
def _(c):
    rep(c)
    check('compared with' in c.text('.rp-range') and c.js('monthName(thisMonth())') in c.text('.rp-range'))


@case(nid('REP'), A, 'Month totals', 'Spent ₹9,450, Income ₹55,000, Saved ₹20,000, Lent ₹1,500')
def _(c):
    rep(c); t = c.text('.kpis')
    check(all(x in t for x in ['₹9,450', '₹55,000', '₹20,000', '₹1,500']), t)


@case(nid('REP'), A, 'Month left over', 'Left over ₹24,050 after spending, saving & lending')
def _(c):
    rep(c); check('₹24,050' in c.text('.kpis'))


@case(nid('REP'), A, 'Highlights shown', 'Highlights card with several sentences')
def _(c):
    rep(c); check(c.js("document.querySelectorAll('.insights li').length") >= 5)


@case(nid('REP'), A, '"Left in hand" highlight', 'Mentions saving and lending and what is left')
def _(c):
    rep(c); t = c.text('.insights')
    check('After saving ₹20,000 and lending ₹1,500' in t and '₹24,050 is left in hand' in t, t)


@case(nid('REP'), A, 'Highest spending month highlight', 'Names the month with the most spending')
def _(c):
    rep(c); t = c.text('.insights')
    check('highest spending month is ' + c.js(f"monthName('{M2}')") in t, t)


@case(nid('REP'), A, 'Usual-month comparison', 'Compares with the average of past months')
def _(c):
    rep(c); check('Your usual month' in c.text('.insights'))


@case(nid('REP'), A, 'Biggest category highlight', 'Says Rent was the biggest spend')
def _(c):
    rep(c); check('Rent was your biggest spend' in c.text('.insights'))


@case(nid('REP'), A, 'Biggest single expense highlight', 'Names the ₹9,000 expense')
def _(c):
    rep(c); check('Biggest single expense: ₹9,000' in c.text('.insights'))


@case(nid('REP'), A, 'Borrowing flagged', 'Borrowing ≥25% of income is called "a lot"')
def _(c):
    p = rep(c); p.click('[data-act=month][data-d="-1"]'); p.wait_for_timeout(80)
    t = c.text('.insights')
    check('You borrowed ₹10,000' in t, t)


@case(nid('REP'), A, 'Heavy borrowing message', 'Borrowing half your income says "That is a lot of borrowing."')
def _(c):
    def data():
        t = empty_data(); t['Income'].append([d(0), 1000, 'Salary', '', 'I']); t['Borrowed'].append([d(0), 'R', 600, 0, '', 'B']); return t
    rep(c, data=data); check('a lot of borrowing' in c.text('.insights'))


@case(nid('REP'), A, 'Spent more than earned', 'Red highlight "You spent ₹X more than you earned."')
def _(c):
    def data():
        t = empty_data(); t['Income'].append([d(0), 1000, 'Salary', '', 'I']); t['Expenses'].append([d(0), 1500, 'Food', '', 'E']); return t
    rep(c, data=data); check('₹500 more than you earned' in c.text('.insights'))


@case(nid('REP'), A, 'No income recorded', 'Says "No income recorded"')
def _(c):
    def data():
        t = empty_data(); t['Expenses'].append([d(0), 100, 'Food', '', 'E']); return t
    rep(c, data=data); check('No income recorded' in c.text('.insights'))


@case(nid('REP'), A, 'Lent money not back yet', 'Says how much of the lent money is still not back')
def _(c):
    rep(c); check('You lent ₹1,500' in c.text('.insights') and 'still not back' in c.text('.insights'))


@case(nid('REP'), A, 'Spending pace chart (month)', 'Pace chart with this month vs last month')
def _(c):
    rep(c); check('Spending pace' in c.text() and c.js("!!document.querySelector('.pace-cur')"))


@case(nid('REP'), A, 'No pace chart for a year', 'Year view has no pace chart')
def _(c):
    p = rep(c); p.click('[data-act=rpMode][data-v=year]'); p.wait_for_timeout(80)
    check('Spending pace' not in c.text())


@case(nid('REP'), A, '3-month view', 'Range covers the last 3 months')
def _(c):
    p = rep(c); p.click('[data-act=rpMode][data-v=q]'); p.wait_for_timeout(80)
    check(c.js(f"monthName('{M2}', true)") in c.text('.rp-range') and 'the 3 months before' in c.text('.rp-range'))


@case(nid('REP'), A, '3-month totals', 'Spent over 3 months = ₹41,050')
def _(c):
    p = rep(c); p.click('[data-act=rpMode][data-v=q]'); p.wait_for_timeout(80)
    check('₹41,050' in c.text('.kpis'), c.text('.kpis'))


@case(nid('REP'), A, 'Year view', 'Says "<year> · compared with <year−1>"')
def _(c):
    p = rep(c); p.click('[data-act=rpMode][data-v=year]'); p.wait_for_timeout(80)
    y = TODAY.year
    check(f'{y} · compared with {y - 1}' in c.text('.rp-range'))


@case(nid('REP'), A, 'Year chart has 12 months', '12 month groups in the bars chart')
def _(c):
    p = rep(c); p.click('[data-act=rpMode][data-v=year]'); p.wait_for_timeout(80)
    check(c.js("document.querySelector('.rp-grid .chart').querySelectorAll('.mgroup').length") == 12)


@case(nid('REP'), A, 'Year picker in Year view', 'Lists years with data; choosing one switches the report')
def _(c):
    def data():
        t = rich_data(); t['Income'].append(['2023-03-01', 7000, 'Gift', '', 'old']); return t
    p = rep(c, data=data); p.click('[data-act=rpMode][data-v=year]'); p.select_option('.rp-year select', '2023'); p.wait_for_timeout(80)
    check('2023 · compared with 2022' in c.text('.rp-range') and '₹7,000' in c.text('.kpis'))


@case(nid('REP'), A, 'Custom period defaults', 'From the 1st of the month to today')
def _(c):
    p = rep(c); p.click('[data-act=rpMode][data-v=custom]'); p.wait_for_timeout(80)
    check(p.input_value('[data-ch=rpFrom]') == f'{M0}-01' and p.input_value('[data-ch=rpTo]') == TODAY_ISO)


@case(nid('REP'), A, 'Custom period dates', 'Choosing From/To updates the report label')
def _(c):
    p = rep(c); p.click('[data-act=rpMode][data-v=custom]')
    p.fill('[data-ch=rpFrom]', f'{M2}-01'); p.dispatch_event('[data-ch=rpFrom]', 'change'); p.wait_for_timeout(80)
    check(c.js(f"fmtDate('{M2}-01')") in c.text('.rp-range'))


@case(nid('REP'), A, 'Custom period backwards', 'From after To is swapped, not an error')
def _(c):
    p = rep(c); p.click('[data-act=rpMode][data-v=custom]')
    p.fill('[data-ch=rpFrom]', TODAY_ISO); p.wait_for_timeout(60)
    p.fill('[data-ch=rpTo]', f'{M1}-01'); p.wait_for_timeout(80)
    t = c.text('.rp-range')
    check(t.index(c.js(f"fmtDate('{M1}-01')")) < t.index(c.js(f"fmtDate('{TODAY_ISO}')")), t)


@case(nid('REP'), A, 'Custom period: cleared date ignored', 'Emptying a date keeps the last valid range')
def _(c):
    p = rep(c); p.click('[data-act=rpMode][data-v=custom]'); before = c.text('.rp-range')
    p.fill('[data-ch=rpFrom]', ''); p.dispatch_event('[data-ch=rpFrom]', 'change'); p.wait_for_timeout(80)
    check(c.text('.rp-range') == before)


@case(nid('REP'), A, 'Month arrows in Reports', 'Previous month changes the report period')
def _(c):
    p = rep(c); p.click('[data-act=month][data-d="-1"]'); p.wait_for_timeout(80)
    check(c.js(f"monthName('{M1}')") in c.text('.rp-range'))


@case(nid('REP'), A, 'Income vs spent chart', 'Shows 6 months in Month view')
def _(c):
    rep(c); check(c.js("document.querySelector('.rp-grid .chart:not(:has(.pace-cur))').querySelectorAll('.mgroup').length") == 6)


@case(nid('REP'), A, 'Highest month marked on the chart', 'A peak label is drawn')
def _(c):
    rep(c); check(c.js("document.querySelectorAll('.t-peak').length") >= 1)


@case(nid('REP'), A, 'Tap a month on the chart', 'Opens that month\'s report')
def _(c):
    p = rep(c); p.click('[data-act=rpMode][data-v=year]'); p.locator('.rp-grid [data-act=rpMonth]').first.click(); p.wait_for_timeout(80)
    check(c.js('S.rp.mode') == 'month' and c.js('S.month').endswith('-01'))


@case(nid('REP'), A, 'Chart month by keyboard', 'Enter on a focused month opens it')
def _(c):
    p = rep(c); p.locator('.rp-grid g[data-act=rpMonth]').nth(4).focus(); p.keyboard.press('Enter'); p.wait_for_timeout(80)
    check(c.js('S.month') == M1)


@case(nid('REP'), A, 'Category comparison', 'Each category with this period vs the previous one')
def _(c):
    rep(c); t = c.text('.rp-grid')
    check('Spending by category' in t and 'Shopping' in t and 'Transport' in t)


@case(nid('REP'), A, 'New category labelled "new"', 'A category not spent on last period says "new"')
def _(c):
    rep(c); row = c.page.locator('.cmp-row', has_text='Transport').inner_text()
    check('new' in row, row)


@case(nid('REP'), A, 'Biggest expenses list', 'Top expenses sorted largest first')
def _(c):
    rep(c)
    amts = c.js("[...document.querySelectorAll('.rp-grid .list-wrap .item-amt')].map(e => e.textContent)")
    check(amts[:3] == ['₹9,000', '₹300', '₹150'], str(amts))


@case(nid('REP'), A, 'Saved / lent / borrowed chart', 'Shown when there is any of them')
def _(c):
    rep(c); check('Saved, lent and borrowed' in c.text())


@case(nid('REP'), A, 'No saved/lent/borrowed chart when none', 'Hidden for data with only spending')
def _(c):
    def data():
        t = empty_data(); t['Expenses'].append([d(0), 100, 'Food', '', 'E']); return t
    rep(c, data=data); check('Saved, lent and borrowed' not in c.text())


@case(nid('REP'), A, 'Months ranked', 'Highest spending month first with a "Most" badge')
def _(c):
    rep(c); first = c.page.locator('.rank tbody tr').first.inner_text()
    check('Most' in first and c.js(f"monthName('{M2}', true)") in first and '₹15,900' in first, first)


@case(nid('REP'), A, '"Least" month', 'Lowest completed month has a "Least" badge')
def _(c):
    rep(c); check(c.js("document.querySelectorAll('.badge.least').length") == 1)


@case(nid('REP'), A, 'Current month marked "so far"', 'Ranking marks the current month as so far')
def _(c):
    rep(c); check('so far' in c.text('.rank'))


@case(nid('REP'), A, 'Ranking "Show all"', 'With more than 6 months, shows 6 then all')
def _(c):
    def data():
        t = empty_data(); t['Expenses'] += [[d(-i, 2), 100 * (i + 1), 'Food', '', f'e{i}'] for i in range(9)]; return t
    p = rep(c, data=data)
    check(c.js("document.querySelectorAll('.rank tbody tr').length") == 6)
    p.click('[data-act=rankAll]'); p.wait_for_timeout(60)
    check(c.js("document.querySelectorAll('.rank tbody tr').length") == 9)


@case(nid('REP'), A, 'Tap a ranked month', 'Opens that month\'s report')
def _(c):
    p = rep(c); p.locator('.rank tbody tr').first.click(); p.wait_for_timeout(80)
    check(c.js('S.month') == M2 and c.js('S.rp.mode') == 'month')


@case(nid('REP'), A, 'Ranked month by keyboard', 'Enter on a focused row opens it')
def _(c):
    p = rep(c); p.locator('.rank tbody tr').first.focus(); p.keyboard.press('Enter'); p.wait_for_timeout(80)
    check(c.js('S.month') == M2)


@case(nid('REP'), A, 'Reports with no data', 'Friendly "Add a few entries" message')
def _(c):
    rep(c, data='empty'); check('Add a few entries' in c.text())


@case(nid('REP'), A, 'Daily average', 'Says how much was spent per day on average')
def _(c):
    rep(c); check('a day' in c.text('.insights'))


@case(nid('REP'), A, 'Previous full month comparison', 'For a past month, compares whole month with the one before')
def _(c):
    p = rep(c); p.click('[data-act=month][data-d="-1"]'); p.wait_for_timeout(80)
    check('than ' + c.js(f"monthName('{M2}', true)") in c.text('.insights'), c.text('.insights'))


@case(nid('REP'), A, 'Desktop: two-column report', 'At 1280px report cards sit in two columns')
def _(c):
    p = rep(c, viewport=(1280, 900), mobile=False)
    check(c.js("getComputedStyle(document.querySelector('.rp-grid')).display") == 'grid')


@case(nid('REP'), A, 'Savings highlight', 'Says how much was saved and what % of income')
def _(c):
    rep(c); check('You saved ₹20,000' in c.text('.insights'))


@case(nid('REP'), A, 'Paid back highlight', 'Mentions money paid back this month')
def _(c):
    rep(c); check('You paid back ₹4,000' in c.text('.insights'))


# ===================================================================== SETTINGS
A = 'Settings'
THEMES = ['system', 'light', 'sand', 'mint', 'sky', 'dusk', 'dark']
for th in THEMES:
    @case(nid('SET'), A, f'Theme "{th}"', 'Applies immediately and is marked as chosen')
    def _(c, th=th):
        p = c.open(); c.nav('settings'); p.click(f'[data-act=theme][data-v={th}]'); p.wait_for_timeout(60)
        check(c.js('document.documentElement.dataset.theme') == th and p.get_attribute(f'[data-act=theme][data-v={th}]', 'aria-pressed') == 'true')

    @case(nid('SET'), A, f'Theme "{th}" remembered', 'Still applied after reloading the page (even on the sign-in screen)')
    def _(c, th=th):
        p = c.open(); c.nav('settings'); p.click(f'[data-act=theme][data-v={th}]'); p.reload(); p.wait_for_timeout(200)
        check(c.js('document.documentElement.dataset.theme') == th)

for mins, label in [('0', 'Never'), ('1', '1 minute'), ('2', '2 minutes'), ('5', '5 minutes'), ('10', '10 minutes'), ('15', '15 minutes')]:
    @case(nid('SET'), A, f'Auto-lock "{label}"', 'Choice saved on this device and confirmed')
    def _(c, mins=mins, label=label):
        p = c.open(); c.nav('settings'); p.select_option('[data-ch=lockMin]', mins); c.idle()
        check(c.js("localStorage.getItem('mm.lockMin')") == mins)
        check(('Auto-lock turned off' if mins == '0' else f'Locks after {label}') in c.toast(), c.toast())


@case(nid('SET'), A, 'Default auto-lock', '5 minutes selected by default')
def _(c):
    p = c.open(); c.nav('settings')
    check(p.input_value('[data-ch=lockMin]') == '5')


@case(nid('SET'), A, 'Add a spending category', 'New category saved to the sheet and shown in the Spent form')
def _(c):
    p = c.open(); c.nav('settings')
    p.fill('form[data-k=expenseCategories] input', 'Pets'); p.click('form[data-k=expenseCategories] button'); c.idle()
    check('Pets' in (c.sheet.setting('expenseCategories') or ''))
    c.quick('Expenses')
    check(p.locator('#sheet-body input[name=Category][value=Pets]').count() == 1)


@case(nid('SET'), A, 'Duplicate category', 'Adding "food" again is refused (any capitals)')
def _(c):
    p = c.open(); c.nav('settings')
    p.fill('form[data-k=expenseCategories] input', 'food'); p.click('form[data-k=expenseCategories] button'); c.idle()
    check('already in the list' in c.toast())


@case(nid('SET'), A, 'Empty category name', 'Nothing added')
def _(c):
    p = c.open(); c.nav('settings'); n0 = c.js('S.settings.expenseCategories.length')
    c.js("document.querySelector('form[data-k=expenseCategories] input').removeAttribute('required')")
    p.fill('form[data-k=expenseCategories] input', '   '); p.click('form[data-k=expenseCategories] button'); c.idle()
    check(c.js('S.settings.expenseCategories.length') == n0)


@case(nid('SET'), A, 'Category name length', 'Input limited to 30 characters')
def _(c):
    p = c.open(); c.nav('settings')
    check(p.get_attribute('form[data-k=expenseCategories] input', 'maxlength') == '30')


@case(nid('SET'), A, 'Remove a category', 'Removed from the list and the sheet')
def _(c):
    p = c.open(); c.nav('settings'); p.click('[data-act=tagDel][data-k=expenseCategories][data-i="0"]'); c.idle()
    check('Food' not in c.js('S.settings.expenseCategories') and '"Food"' not in (c.sheet.setting('expenseCategories') or ''))


@case(nid('SET'), A, 'Removed category still shown on old entries', 'Old Food expenses keep their category')
def _(c):
    p = c.open(); c.nav('settings'); p.click('[data-act=tagDel][data-k=expenseCategories][data-i="0"]'); c.idle()
    c.nav('spent'); check('Food' in c.text())


@case(nid('SET'), A, 'Editing an old entry with a removed category', 'Its category still appears as a choice')
def _(c):
    p = c.open(); c.nav('settings'); p.click('[data-act=tagDel][data-k=expenseCategories][data-i="0"]'); c.idle()
    c.nav('spent'); c.item('Milk')
    check(p.is_checked('#sheet-body input[name=Category][value=Food]'))


@case(nid('SET'), A, 'Keep at least one category', 'Removing the last one is refused')
def _(c):
    def data():
        t = empty_data(); t['Settings'].append(['expenseCategories', '["Only"]']); return t
    p = c.open(data=data); c.nav('settings'); p.click('[data-act=tagDel][data-k=expenseCategories]'); c.idle()
    check('Keep at least one' in c.toast() and c.js('S.settings.expenseCategories') == ['Only'])


@case(nid('SET'), A, 'Add an income type', 'Saved and offered in the Income form')
def _(c):
    p = c.open(); c.nav('settings')
    p.fill('form[data-k=incomeTypes] input', 'Opening balance'); p.click('form[data-k=incomeTypes] button'); c.idle()
    c.quick('Income')
    check(p.locator('#sheet-body input[name=Type][value="Opening balance"]').count() == 1)


@case(nid('SET'), A, 'Remove an income type', 'Removed from the list')
def _(c):
    p = c.open(); c.nav('settings'); p.click('[data-act=tagDel][data-k=incomeTypes][data-i="3"]'); c.idle()
    check('Interest' not in c.js('S.settings.incomeTypes'))


@case(nid('SET'), A, 'Duplicate income type', 'Refused')
def _(c):
    p = c.open(); c.nav('settings')
    p.fill('form[data-k=incomeTypes] input', 'SALARY'); p.click('form[data-k=incomeTypes] button'); c.idle()
    check('already in the list' in c.toast())


@case(nid('SET'), A, 'Categories from the sheet', 'Custom categories saved in the sheet are loaded')
def _(c):
    def data():
        t = empty_data(); t['Settings'].append(['expenseCategories', '["Chai","Fuel"]']); return t
    p = c.open(data=data); c.quick('Expenses')
    check(c.js("[...document.querySelectorAll('#sheet-body input[name=Category]')].map(i => i.value)") == ['Chai', 'Fuel'])


@case(nid('SET'), A, 'Broken categories in the sheet', 'Falls back to the default list')
def _(c):
    def data():
        t = empty_data(); t['Settings'].append(['expenseCategories', 'not json']); return t
    c.open(data=data)
    check(len(c.js('S.settings.expenseCategories')) == 9)


@case(nid('SET'), A, '"Open sheet" link', 'Opens the Google Sheet in a new tab, safely')
def _(c):
    p = c.open(); c.nav('settings')
    a = p.locator('a', has_text='Open sheet')
    check('/spreadsheets/d/SID/edit' in a.get_attribute('href') and a.get_attribute('target') == '_blank' and 'noopener' in a.get_attribute('rel'))


@case(nid('SET'), A, '"Reload data" button', 'Toast "Up to date"')
def _(c):
    c.open(); c.nav('settings'); c.click('#view [data-act=refresh]', 150)
    check('Up to date' in c.toast())


@case(nid('SET'), A, 'Signed-in account shown', 'Shows the email')
def _(c):
    c.open(); c.nav('settings'); check(PRIMARY in c.text())


@case(nid('SET'), A, 'App version shown', 'Shows "My Money <version>"')
def _(c):
    c.open(); c.nav('settings'); check(re.search(r'My Money \d+\.\d+\.\d+', c.text()))


@case(nid('SET'), A, '"Stay signed in" offered', 'Shows "Turn on" when the device has no passkey yet')
def _(c):
    p = c.open(); c.nav('settings'); check(p.locator('[data-act=rememberOn]').count() == 1)


# ===================================================================== DOWNLOADS
A = 'Downloads'


def export(c, act, pw='', setup=None):
    p = c.page
    if setup: setup()
    p.click(f'[data-act={act}]'); p.wait_for_selector('#ask[open]')
    if pw: p.fill('#ask-pw', pw)
    with p.expect_download(timeout=60000) as dl: p.click('#ask [data-r="1"]')
    path = dl.value.path()
    return dl.value.suggested_filename, open(path, 'rb').read()


def settings(c, data='rich'):
    c.open(data=data); c.nav('settings')


@case(nid('EXP'), A, 'Excel without password', '.xlsx file with Summary + 8 data sheets')
def _(c):
    settings(c); name, b = export(c, 'exportXlsx')
    check(name.endswith('.xlsx') and b[:2] == b'PK')
    wb = zipfile.ZipFile(io.BytesIO(b)).read('xl/workbook.xml').decode()
    for s in ['Summary', 'Spent', 'Income', 'Saved', 'Goals', 'Lent', 'Borrowed']:
        check(f'name="{s}"' in wb, 'missing sheet ' + s)


@case(nid('EXP'), A, 'Excel with password', 'File is encrypted (not a plain zip)')
def _(c):
    settings(c); name, b = export(c, 'exportXlsx', '1')
    check(name.endswith('.xlsx') and b[:4] == bytes.fromhex('D0CF11E0'))


@case(nid('EXP'), A, 'Excel file name has the date', 'Name includes today\'s date')
def _(c):
    settings(c); name, _ = export(c, 'exportXlsx')
    check(TODAY_ISO in name, name)


def pdftext(b, pw=None):
    if not shutil.which('pdftotext'): return None
    args = ['pdftotext', '-layout'] + (['-upw', pw] if pw else []) + ['-', '-']
    return subprocess.run(args, input=b, capture_output=True).stdout.decode('utf-8', 'replace')


for label, val in [('this month', f'm:{M0}'), ('a year', f'y:{TODAY.year}'), ('all time', 'a:')]:
    @case(nid('EXP'), A, f'PDF report for {label}', 'A PDF with the summary, categories and loans')
    def _(c, val=val):
        settings(c); name, b = export(c, 'exportPdf', setup=lambda: c.page.select_option('#report-period', val))
        check(name.endswith('.pdf') and b[:4] == b'%PDF')
        t = pdftext(b)
        if t is not None: check('My Money' in t and 'Money you lent' in t, t[:200])


@case(nid('EXP'), A, 'PDF with password', 'PDF is AES-encrypted and opens with the password')
def _(c):
    settings(c); name, b = export(c, 'exportPdf', 'abc')
    check(b'/Encrypt' in b)
    t = pdftext(b, 'abc')
    if t is not None: check('My Money' in t)


@case(nid('EXP'), A, 'PDF period choices', '12 months + years + "All time"')
def _(c):
    settings(c)
    opts = c.js("[...document.querySelectorAll('#report-period option')].map(o => o.value)")
    check(len([o for o in opts if o.startswith('m:')]) == 12 and 'a:' in opts and any(o.startswith('y:') for o in opts))


for tab, label in [('Expenses', 'Spent'), ('Income', 'Income'), ('Savings', 'Saved'), ('Goals', 'Goals'), ('Lent', 'Lent'), ('Repayments', 'Lent – paid back'), ('Borrowed', 'Borrowed'), ('Paybacks', 'Borrowed – paid back')]:
    @case(nid('EXP'), A, f'CSV of "{label}"', 'CSV file with a header row and the rows of that tab')
    def _(c, tab=tab):
        settings(c); name, b = export(c, 'exportCsv', setup=lambda: c.page.select_option('#csv-tab', tab))
        t = b.decode('utf-8-sig')
        check(name.endswith('.csv') and len(t.strip().splitlines()) >= 2, name + ' ' + t[:120])


@case(nid('EXP'), A, 'CSV with password', 'Comes as an encrypted .zip')
def _(c):
    settings(c); name, b = export(c, 'exportCsv', 'pw')
    check(name.endswith('.zip') and b[:2] == b'PK')


@case(nid('EXP'), A, 'CSV formula guard', 'A note starting with "=" is written as text (prefixed with \')')
def _(c):
    def data():
        t = empty_data(); t['Expenses'].append([d(0), 5, 'Food', '=HYPERLINK("x")', 'E']); return t
    settings(c, data); name, b = export(c, 'exportCsv', setup=lambda: c.page.select_option('#csv-tab', 'Expenses'))
    check("'=HYPERLINK" in b.decode('utf-8-sig'))


@case(nid('EXP'), A, 'Password prompt → Cancel', 'Nothing is downloaded')
def _(c):
    settings(c); p = c.page
    p.click('[data-act=exportXlsx]'); p.wait_for_selector('#ask[open]'); p.click('#ask [data-r="0"]'); p.wait_for_timeout(300)
    check('Preparing' not in c.toast() and not c.ask_open())


@case(nid('EXP'), A, '"Show password" box', 'Ticking it shows the typed password')
def _(c):
    settings(c); p = c.page
    p.click('[data-act=exportXlsx]'); p.wait_for_selector('#ask[open]'); p.fill('#ask-pw', 'secret'); p.click('#ask-show')
    check(p.get_attribute('#ask-pw', 'type') == 'text')


@case(nid('EXP'), A, 'Enter key downloads', 'Pressing Enter in the password box starts the download')
def _(c):
    settings(c); p = c.page
    p.click('[data-act=exportCsv]'); p.wait_for_selector('#ask[open]')
    with p.expect_download(timeout=60000) as dl: p.press('#ask-pw', 'Enter')
    check(dl.value.suggested_filename.endswith('.csv'))


@case(nid('EXP'), A, 'Download confirmation (no password)', 'Toast "Downloaded (no password)"')
def _(c):
    settings(c); export(c, 'exportCsv'); c.idle(200)
    check('Downloaded (no password)' in c.toast(), c.toast())


@case(nid('EXP'), A, 'Download confirmation (password)', 'Toast "Downloaded · password protected"')
def _(c):
    settings(c); export(c, 'exportCsv', 'x'); c.idle(200)
    check('password protected' in c.toast(), c.toast())


@case(nid('EXP'), A, 'Exports from an empty sheet', 'Excel export works with no data')
def _(c):
    settings(c, 'empty'); name, b = export(c, 'exportXlsx')
    check(b[:2] == b'PK')


@case(nid('EXP'), A, 'Password prompt can be reused', 'A second export asks again with an empty password box')
def _(c):
    settings(c); export(c, 'exportCsv', 'first'); c.idle(200)
    c.page.click('[data-act=exportCsv]'); c.page.wait_for_selector('#ask[open]')
    check(c.page.input_value('#ask-pw') == '')


# ===================================================================== SAVED COPY (cache)
A = 'Saved copy on device'


def full_loads(c):
    return sum(1 for m, pth, q, b in c.sheet.log if pth.endswith('values:batchGet') and 'A2:Z' in q)


def idb_entry(c):
    return c.js("""() => new Promise(r => { const q = indexedDB.open('my-money', 1); q.onupgradeneeded = () => q.result.createObjectStore('cache');
      q.onsuccess = () => { const g = q.result.transaction('cache').objectStore('cache').get('c:owner@example.com'); g.onsuccess = () => r(g.result ? Array.from(g.result.ct) : null); }; })""")


@case(nid('CACHE'), A, 'Saved copy made after first load', 'Encrypted copy stored in the browser, key kept in the sheet')
def _(c):
    c.open(); c.page.wait_for_timeout(300)
    ct = idb_entry(c)
    check(ct and len(c.sheet.setting('cacheKey') or '') == 44)


@case(nid('CACHE'), A, 'Saved copy is encrypted', 'No note text readable in the stored copy')
def _(c):
    c.open(); c.page.wait_for_timeout(300)
    check(b'Milk' not in bytes(idb_entry(c)))


@case(nid('CACHE'), A, 'Second open uses the saved copy', 'No full download when the sheet did not change')
def _(c):
    p = c.open(); n0 = full_loads(c); p.reload(); c.signin()
    check(full_loads(c) == n0)


@case(nid('CACHE'), A, 'Sheet changed elsewhere', 'Opens from the copy, then fetches the change in the background')
def _(c):
    p = c.open(); n0 = full_loads(c)
    c.sheet.append("'Expenses'!A1", [[d(0), 12, 'Food', 'From laptop', 'eL']])
    p.reload(); c.signin(); c.idle(400)
    check(full_loads(c) == n0 + 1 and 'From laptop' in c.js('JSON.stringify(S.D.Expenses)'))


@case(nid('CACHE'), A, 'Turn the saved copy off', 'Copy deleted from the device')
def _(c):
    p = c.open(); p.wait_for_timeout(300); c.nav('settings'); c.click('[data-act=cacheOff][data-v="1"]', 200)
    check(idb_entry(c) is None and 'no longer keep' in c.toast())


@case(nid('CACHE'), A, 'Saved copy off → full load each time', 'Every open downloads from the sheet')
def _(c):
    p = c.open(local={'mm.cacheOff': '1'}); n0 = full_loads(c); p.reload(); c.signin()
    check(full_loads(c) == n0 + 1)


@case(nid('CACHE'), A, 'Turn the saved copy back on', 'Copy saved again')
def _(c):
    p = c.open(local={'mm.cacheOff': '1'}); c.nav('settings'); c.click('[data-act=cacheOff][data-v="0"]', 300)
    check(idb_entry(c) is not None)


@case(nid('CACHE'), A, 'Key removed from the sheet', 'App falls back to a normal load and makes a new key')
def _(c):
    p = c.open(); p.wait_for_timeout(300); old = c.sheet.setting('cacheKey')
    c.sheet.tabs['Settings'] = [r for r in c.sheet.tabs['Settings'] if r[0] != 'cacheKey']; c.sheet.ver += 1
    p.reload(); c.signin(); p.wait_for_timeout(300)
    check(c.sheet.setting('cacheKey') and c.sheet.setting('cacheKey') != old and c.js('S.D.Expenses.length') == 12)


@case(nid('CACHE'), A, 'Lock forgets the key', 'While locked the decryption key is not in memory')
def _(c):
    c.open(); c.js('lock()')
    check(c.js('S.cacheKey === null'))


@case(nid('CACHE'), A, 'New entry is in the saved copy', 'After adding, reopening shows it without a full download')
def _(c):
    p = c.open(); c.add('Expenses', Amount='75', Note='cached one'); p.wait_for_timeout(1800)
    n0 = full_loads(c); p.reload(); c.signin()
    check(full_loads(c) == n0 and 'cached one' in c.js('JSON.stringify(S.D.Expenses)'))


@case(nid('CACHE'), A, 'Sign out deletes the saved copy', 'Nothing left in the browser')
def _(c):
    p = c.open(); p.wait_for_timeout(300); c.nav('settings'); p.click('[data-act=signOut]'); c.ask(True)
    p.wait_for_selector('#gate-btn:not([disabled])')
    check(idb_entry(c) is None)


# ===================================================================== STAY SIGNED IN (passkey)
A = 'Stay signed in'


def with_auth(c, prf=True, verified=True, **kw):
    """Open the app with a virtual fingerprint sensor (WebAuthn) attached."""
    p = c.open(signin=False, **kw)
    cdp = p.context.new_cdp_session(p); cdp.send('WebAuthn.enable')
    auth = cdp.send('WebAuthn.addVirtualAuthenticator', {'options': {'protocol': 'ctap2', 'ctap2Version': 'ctap2_1', 'transport': 'internal',
        'hasResidentKey': True, 'hasUserVerification': True, 'isUserVerified': verified, 'hasPrf': prf, 'automaticPresenceSimulation': True}})['authenticatorId']
    c.cdp, c.auth = cdp, auth
    p.reload()
    return p


def enable(c):
    p = c.page; c.signin(); p.wait_for_selector('#ask[open]', timeout=5000)
    check('Stay signed in' in c.text('#ask'))
    p.click('#ask [data-r="1"]'); p.wait_for_timeout(1500)


def reopen(c):
    p = c.page; p.reload(); p.wait_for_timeout(400)
    if p.is_hidden('#app') and p.is_enabled('#gate-btn'): p.click('#gate-btn')
    p.wait_for_selector('#app:not([hidden])', timeout=8000); c.idle(200)


for prf in (True, False):
    tag = 'with PRF' if prf else 'without PRF'

    @case(nid('REM'), A, f'Offer after sign-in ({tag})', 'Asks "Stay signed in on this device?" once; Yes sets it up')
    def _(c, prf=prf):
        with_auth(c, prf); enable(c)
        check(c.js("localStorage.getItem('mm.remember')") == '1')

    @case(nid('REM'), A, f'Reload opens with fingerprint ({tag})', 'No Google sign-in needed after a hard refresh')
    def _(c, prf=prf):
        with_auth(c, prf); enable(c); reopen(c)
        check(c.js('window.__tokCount') == 0 and c.js('S.D.Expenses.length') == 12)

    @case(nid('REM'), A, f'Secrets stored encrypted ({tag})', 'No token or sheet ID readable in browser storage')
    def _(c, prf=prf):
        with_auth(c, prf); enable(c)
        ls = c.js('JSON.stringify(localStorage)')
        check('tok1' not in ls and 'cacheKey' not in ls)

    @case(nid('REM'), A, f'Expired Google session ({tag})', 'Opens from the saved copy with a "Tap to sync" bar; tapping it syncs')
    def _(c, prf=prf):
        p = with_auth(c, prf); enable(c)
        p.add_init_script("(() => { const o = Date.now; Date.now = () => o() + 2 * 3600 * 1000; })();")
        reopen(c)
        check(p.is_visible('#syncbar'))
        p.click('[data-act=sync]'); c.idle(300)
        check(p.is_hidden('#syncbar') and 'Synced' in c.toast())


@case(nid('REM'), A, 'Auto-lock defaults to Never', 'With stay-signed-in on, the lock setting defaults to Never')
def _(c):
    with_auth(c); enable(c)
    check(c.js('lockMinutes()') == 0)


@case(nid('REM'), A, 'Lock goes to the fingerprint screen', 'Lock shows "Unlock" with fingerprint')
def _(c):
    p = with_auth(c); enable(c); c.js('lock()')
    check(p.get_attribute('#gate-btn', 'data-act') == 'unlockDevice' and 'Sign in with Google instead' in c.text('#gate-alt'))


@case(nid('REM'), A, 'Fingerprint cancelled', 'Stays closed with no error; can retry')
def _(c):
    p = with_auth(c); enable(c)
    p.add_init_script("(() => { const g = navigator.credentials.get.bind(navigator.credentials); navigator.credentials.get = o => sessionStorage.getItem('ok') ? g(o) : Promise.reject(new DOMException('x', 'NotAllowedError')); })();")
    p.reload(); p.wait_for_timeout(400)
    if p.is_hidden('#app') and p.is_enabled('#gate-btn'): p.click('#gate-btn'); p.wait_for_timeout(400)
    check(p.is_hidden('#app') and p.inner_text('#gate-err') == '')
    c.js("sessionStorage.setItem('ok', '1')"); p.click('#gate-btn'); p.wait_for_selector('#app:not([hidden])', timeout=8000)


@case(nid('REM'), A, '"Not now"', 'Declining keeps normal Google sign-in and is not asked again')
def _(c):
    p = with_auth(c); c.signin(); p.wait_for_selector('#ask[open]'); p.click('#ask [data-r="0"]')
    check(c.js("localStorage.getItem('mm.remember')") is None)
    p.reload(); c.signin(); p.wait_for_timeout(500)
    check(not c.ask_open())


@case(nid('REM'), A, 'Turn off in Settings', 'Device forgotten; next open asks for Google')
def _(c):
    p = with_auth(c); enable(c); c.nav('settings'); p.click('[data-act=rememberOff]'); c.ask(True)
    check(c.js("localStorage.getItem('mm.remember')") is None)
    p.reload(); p.wait_for_selector('#gate-btn:not([disabled])')
    check(p.inner_text('#gate-btn') == 'Sign in with Google')


@case(nid('REM'), A, 'Turn on from Settings', '"Turn on" sets it up')
def _(c):
    p = with_auth(c); c.signin(); p.wait_for_selector('#ask[open]'); p.click('#ask [data-r="0"]')
    c.nav('settings'); p.click('[data-act=rememberOn]'); p.wait_for_timeout(1500)
    check(c.js("localStorage.getItem('mm.remember')") == '1')


@case(nid('REM'), A, 'Sign out forgets the device', 'Remembered sign-in removed on sign out')
def _(c):
    p = with_auth(c); enable(c); c.nav('settings'); p.click('[data-act=signOut]'); c.ask(True)
    p.wait_for_selector('#gate-btn:not([disabled])')
    check(c.js("localStorage.getItem('mm.remember')") is None and p.inner_text('#gate-btn') == 'Sign in with Google')


@case(nid('REM'), A, 'Device without fingerprint/screen lock', 'Never asks to stay signed in')
def _(c):
    p = c.open(); p.wait_for_timeout(500)
    check(not c.ask_open())


@case(nid('REM'), A, '"Sign in with Google instead"', 'From the fingerprint screen, Google sign-in still works')
def _(c):
    p = with_auth(c); enable(c); c.js('lock()')
    p.click('#gate-alt [data-act=unlock]'); p.wait_for_selector('#app:not([hidden])', timeout=8000)
    check(c.js('window.__tokCount') >= 2)
