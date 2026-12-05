# My Money

Private personal finance tracker. Static files only: no server, no database. Your data lives in one Google Sheet
("Finance Tracker") in your own Google Drive. Entries are typed by hand; the app never touches UPI apps, SMS,
notifications or payments.

**Features:** spending, income, savings and goals, money lent and borrowed (with "Mark returned"), reports with charts for
any period, styled Excel / PDF / CSV exports with an optional password, an encrypted copy on the device for fast opening,
fingerprint / screen-lock sign-in, 7 themes, installable on the phone's home screen.

## Files

| File | What it is |
|---|---|
| `public/index.html` | Page structure |
| `public/app.js` | All app logic (sign-in, sheet access, screens, reports) |
| `public/config.example.js` | Template for your own settings. Copy to `public/config.js` (not in Git) |
| `public/app.css` | Styles and the 7 themes |
| `public/theme.js` | Applies the saved theme before the page shows |
| `public/sw.js` | Lets the app install on the home screen. Caches only app files, never your data |
| `public/manifest.webmanifest`, `public/icon*` | Home-screen app name and icons |
| `public/export.js`, `public/vendor/` | Excel / PDF / CSV export (loaded only when you export) |
| `public/_headers` | Security headers Cloudflare adds to every response |
| `wrangler.example.jsonc` | Template for the Cloudflare deploy settings. Copy to `wrangler.jsonc` (not in Git) |

`public/config.js`, `wrangler.jsonc` and `backup/` are in `.gitignore`: they hold your own values and stay on your computer.

## Setup

### 1. Google Cloud (free, no billing account needed)

1. [console.cloud.google.com](https://console.cloud.google.com) → create a project.
2. APIs & Services → Library → enable **Google Sheets API** and **Google Drive API**.
3. OAuth consent screen: User type **External**, leave it in **Testing**. Under Audience → **Test users**, add every
   Google account that will use the app.
4. Credentials → Create credentials → **OAuth client ID** → Web application.
   Authorized JavaScript origins: your site address, for example `https://<your-worker-name>.<your-subdomain>.workers.dev`.
   Copy the **Client ID**.

### 2. Your settings

Copy `public/config.example.js` to `public/config.js` and fill in:

| Setting | What to put |
|---|---|
| `CLIENT_ID` | The OAuth Client ID from step 1.4 |
| `OWNER_EMAILS` | Every Google account allowed to open the app |
| `PRIMARY_EMAIL` | The one account that creates and owns the sheet |
| `PICKER_API_KEY` | Only for a second account (see below), otherwise `''` |
| `APP_ID` | Optional. Leave `''` to use the first part of `CLIENT_ID` |

If `config.js` is missing, the app shows "Setup needed" instead of the sign-in button.

### 3. Deploy to Cloudflare (free plan)

Copy `wrangler.example.jsonc` to `wrangler.jsonc` and set `name`. Then from this folder:

```
npx wrangler deploy          (Windows PowerShell: npx.cmd wrangler deploy)
```

The first run opens the browser to sign in to Cloudflare. Wrangler uploads everything in `public/`, including your
`config.js` (the browser needs it), even though Git ignores it.

After changing any file in `public`, bump `CACHE` in `public/sw.js` and `VERSION` in `public/app.js` so phones pick up the update.

## Second account

Only `PRIMARY_EMAIL` creates the sheet. Other accounts in `OWNER_EMAILS` use the primary account's sheet:

1. Share "Finance Tracker" from the primary account's Google Drive with the other account as **Editor**.
2. Google Cloud → OAuth consent screen → Audience → **Test users**: add the other account.
3. Google Cloud → APIs & Services → Library → enable **Google Picker API**.
4. Google Cloud → Credentials → Create credentials → **API key**. Restrict it to the website
   `https://<your-worker-name>.<your-subdomain>.workers.dev/*` and to the **Google Picker API** only.
   Put it in `PICKER_API_KEY` in `public/config.js` and deploy.
5. Sign in with the other account, tap **Choose "Finance Tracker" from Drive**, pick it from "Shared with me". Done once per account.

The app only ever uses the "Finance Tracker" **owned by** `PRIMARY_EMAIL`. A sheet another account created on its own is ignored.

## The sheet

Tabs: Income, Expenses, Savings, Goals, Lent, Repayments (money you got back), Borrowed, Paybacks (money you paid back),
Settings. Each data tab has an `ID` column the app uses to find rows; don't edit or delete that column. You can still add or
edit rows by hand; new rows get an ID the next time the app loads.

## How the numbers work

- **Left over** = income − spent − saved − lent, for the chosen month or period. Money that comes back from a loan counts
  again (through Income as "Money back", or directly if it wasn't added to Income). Borrowed money isn't counted as yours.
- **Savings without a date** are an opening balance: they count in Total savings but don't reduce any month's left over.
- **Opening balance** (an income type you can add in Settings): use it once for money you had before you started tracking.
  Don't carry over leftovers every month; the app already tracks them.

## Reports

The Reports tab works on any period: a month, 3 months, a year or custom dates, always compared with the period just before.
It shows totals with ▲▼ changes, plain-language highlights (more or less spending, usual month, borrowing share, biggest
category and expense, highest and lowest month), a spending-pace chart, income vs spent and saved/lent/borrowed bars per month,
categories vs the previous period, the 5 biggest expenses and all months ranked by spending. Everything is computed on the device.

## Downloads

Settings → Download your data. Each export asks for a password first (any password, or none):
- **Excel workbook**: Summary + one styled sheet per tab. Password = Excel's AES-256 encryption
  (opens in Excel / LibreOffice; Google Sheets can't open protected files).
- **PDF report** for a month, a year or all time. Password = AES-256 (opens in any PDF reader).
- **CSV** for one tab. With a password it comes inside an AES-256 zip (7-Zip / WinRAR / ZArchiver).

Files are built on the device; libraries in `public/vendor` load only when exporting (see `vendor/LICENSES.txt`).

## Tests

`tests/` holds an automated UI test suite: 616 cases covering sign-in and lock, every screen, every form and its
validation, loans, search, reports, settings, downloads, the saved copy, fingerprint sign-in, layout from 320px phones
to laptops, theme contrast, accessibility, security and messy sheet data. It runs the real app in Chromium against a fake
Google (`tests/mock_google.py`), so it needs no Google account, no internet and no `config.js`.

```
pip install playwright
python -m playwright install chromium
python tests/run_tests.py                  # everything (about 4 minutes)
python tests/run_tests.py --only LOAN,REP  # just some areas, by ID prefix
```

Results go to `tests/out/results.csv` (one row per case: ID, area, test, expected, result), with a screenshot of each
failure. Add a case with the `@case(id, area, title, expected)` decorator in one of the `tests/cases_*.py` files.

## Security

- Google OAuth app in Testing mode: only listed test users can sign in. `drive.file` scope: the app sees only files it created or opened.
- The app also checks the signed-in email against `OWNER_EMAILS`.
- Values are written as plain text (RAW), so nothing typed into the app can run as a formula.
- Saved copy on the device (Settings, on by default): encrypted with AES-256-GCM in the browser's IndexedDB. The key is the
  `cacheKey` row in the sheet's Settings tab, so the copy can't be read without signing in. Deleting that row just makes the app
  rebuild the copy with a new key. Sign out deletes the copy.
- The Google token and decrypted data live only in memory. Auto-lock (Settings) wipes both after inactivity or time in the background.
- Stay signed in (Settings, offered once after Google sign-in): creates a passkey on the device ("My Money" in the phone's /
  Windows password manager). Opening the app then asks for fingerprint / screen PIN / Windows Hello. On devices with the passkey
  PRF feature the fingerprint itself produces the key; otherwise a non-exportable device key is used. Kept encrypted in IndexedDB:
  email, sheet ID, cache key and the current Google token (valid at most 1 hour; after that a "Tap to sync" bar reconnects).
  Auto-lock defaults to Never on such a device. Sign out or "Turn off" deletes it; the passkey itself can be removed from the password manager.
- `_headers`: strict Content-Security-Policy (only this site's scripts and Google sign-in can run; data can only go to Google),
  no framing, no referrer, no search indexing, camera/mic/location/payment disabled.
- The Client ID and the (website-restricted) Picker key are visible to anyone who opens the site; that is normal for browser
  apps. They are kept out of Git only so the repository stays generic.
- No UPI, SMS, notification or payment access of any kind.
