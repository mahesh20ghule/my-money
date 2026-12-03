/* Applies the saved theme before the page paints (avoids a flash of the wrong colours). */
(function () {
  var t = 'system';
  try { t = localStorage.getItem('mm.theme') || 'system'; } catch (e) {}
  document.documentElement.setAttribute('data-theme', t);
})();
