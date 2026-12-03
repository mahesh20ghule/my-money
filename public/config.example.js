/* My Money — your own settings.
   1. Copy this file to config.js (same folder).  config.js is in .gitignore, so it never goes to GitHub.
   2. Fill in the values below (README "Setup" explains where each one comes from).
   config.js is still uploaded with the site when you deploy, because the app needs it in the browser. */
window.MM_CONFIG = Object.freeze({
  // Google Cloud → APIs & Services → Credentials → OAuth 2.0 Client ID (type: Web application)
  CLIENT_ID: '<your-client-id>.apps.googleusercontent.com',

  // Google accounts allowed to open the app (lower case). Everyone else is turned away after sign-in.
  OWNER_EMAILS: ['<primary-account>@gmail.com', '<second-account>@gmail.com'],

  // The only account that creates and owns the "Finance Tracker" sheet. The other accounts use this one's sheet.
  PRIMARY_EMAIL: '<primary-account>@gmail.com',

  // Optional: only needed for a second account (README "Second account"). Leave '' if you use one account.
  PICKER_API_KEY: '',

  // Optional: Google Cloud project number. If left '', it is taken from the first part of CLIENT_ID.
  APP_ID: '',
});
