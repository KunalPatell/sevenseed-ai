/* Sevenseed brand pages: theme toggle, mobile menu, signed-in state. */
(function () {
  'use strict';
  var root = document.documentElement;

  function setTheme(t) {
    root.setAttribute('data-theme', t);
    try { localStorage.setItem('ss-theme', t); } catch (e) {}
    var b = document.getElementById('themeToggle');
    if (b) {
      b.innerHTML = t === 'dark' ? '<i class="fas fa-sun" aria-hidden="true"></i>' : '<i class="fas fa-moon" aria-hidden="true"></i>';
      b.setAttribute('aria-label', t === 'dark' ? 'Switch to light theme' : 'Switch to dark theme');
    }
  }
  // The classic Sevenseed look is dark only.
  setTheme('dark');
  var tt = document.getElementById('themeToggle');
  if (tt) tt.addEventListener('click', function () { setTheme(root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark'); });

  var menu = document.getElementById('menuToggle'), links = document.getElementById('navLinks');
  if (menu && links) {
    menu.addEventListener('click', function () {
      var open = links.classList.toggle('open');
      menu.setAttribute('aria-expanded', String(open));
    });
    links.addEventListener('click', function (e) { if (e.target.closest('a')) links.classList.remove('open'); });
  }

  // Signed in? Show the account link (with unread alerts) instead of "Sign in".
  var acct = document.getElementById('accountLink');
  if (!acct) return;
  fetch('/api/auth/session', { credentials: 'same-origin' }).then(function (r) { return r.ok ? r.json() : null; }).then(function (me) {
    if (!me || !me.signed_in) return;
    var name = (me.user.full_name || me.user.email || '').split(' ')[0];
    acct.innerHTML = '<i class="fas fa-circle-user" aria-hidden="true"></i> ' + name.replace(/[<>&"]/g, '');
    acct.classList.remove('btn-primary');
    document.querySelectorAll('[data-signed-out]').forEach(function (el) { el.hidden = true; });
    document.querySelectorAll('[data-signed-in]').forEach(function (el) { el.hidden = false; });
    return fetch('/api/platform/notifications', { credentials: 'same-origin' }).then(function (r) { return r.ok ? r.json() : null; }).then(function (n) {
      if (n && n.unread) acct.insertAdjacentHTML('beforeend', ' <span style="background:var(--bad);color:#fff;border-radius:99px;padding:0 7px;font-size:12px">' + n.unread + '</span>');
    });
  }).catch(function () {});
})();
