/* Sevenseed account sync for browser-saved progress.
   <script src="/sync.js" data-ns="avpu" data-prefixes="avpu_,avpu-"></script>
   Load it before the page's own scripts. For a signed-in user, localStorage keys
   starting with a listed prefix are mirrored to the account, so progress shows
   up on every device. The newest change to each key wins. Visitors: no effect. */
(function () {
  'use strict';
  var me = document.currentScript;
  var ns = me && me.getAttribute('data-ns');
  var prefixes = ((me && me.getAttribute('data-prefixes')) || '').split(',').map(function (s) { return s.trim(); }).filter(Boolean);
  if (!ns || !prefixes.length || !window.localStorage || !window.fetch) return;
  var API = '/api/platform/sync/' + encodeURIComponent(ns);
  var STAMP = '__sssync:' + ns, RELOADED = '__sssync_reloaded:' + ns;
  var ls = window.localStorage, rawSet = Storage.prototype.setItem, rawRemove = Storage.prototype.removeItem;
  var signedIn = false, pending = {}, timer = null;
  // A browser that has never synced this tool: the account's copy wins on the
  // first sync, even over defaults the page writes while it starts up.
  var fresh = !ls.getItem(STAMP);

  function ours(k) { return typeof k === 'string' && prefixes.some(function (p) { return k.indexOf(p) === 0; }); }
  function stamps() { try { return JSON.parse(ls.getItem(STAMP) || '{}'); } catch (e) { return {}; } }
  function setStamp(k, t) { var s = stamps(); s[k] = t; rawSet.call(ls, STAMP, JSON.stringify(s)); }

  function flush() {
    timer = null;
    if (!signedIn) return;
    var items = pending; pending = {};
    if (!Object.keys(items).length) return;
    fetch(API, { method: 'PUT', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' },
                 body: JSON.stringify({ items: items }), keepalive: true }).catch(function () {
      Object.keys(items).forEach(function (k) { if (!pending[k]) pending[k] = items[k]; });  // retry on the next change
    });
  }
  function queue(k, v) {
    var t = Date.now(); setStamp(k, t);
    pending[k] = { v: v, t: t };
    if (signedIn) { clearTimeout(timer); timer = setTimeout(flush, 1500); }
  }

  // Record every change the page makes to our keys.
  Storage.prototype.setItem = function (k, v) {
    rawSet.call(this, k, v);
    if (this === ls && ours(k)) queue(k, String(v));
  };
  Storage.prototype.removeItem = function (k) {
    rawRemove.call(this, k);
    if (this === ls && ours(k)) queue(k, null);
  };
  window.addEventListener('pagehide', flush);

  fetch(API, { credentials: 'same-origin' }).then(function (r) { return r.ok ? r.json() : null; }).then(function (d) {
    if (!d) return;  // visitor: nothing to sync
    signedIn = true;
    var s = stamps(), changed = false, local = {};
    Object.keys(d.items).forEach(function (k) {
      var it = d.items[k];
      if (!ours(k) || (!fresh && it.t <= (s[k] || 0))) return;
      if (it.v === null) rawRemove.call(ls, k); else rawSet.call(ls, k, it.v);
      s[k] = it.t; delete pending[k]; changed = true;
    });
    rawSet.call(ls, STAMP, JSON.stringify(s));
    // Push local progress the account doesn't have yet (e.g. made before signing in).
    for (var i = 0; i < ls.length; i++) { var k = ls.key(i); if (ours(k)) local[k] = 1; }
    Object.keys(local).forEach(function (k) {
      var server = d.items[k];
      if (!server || (!fresh && (s[k] || 0) > server.t)) pending[k] = { v: ls.getItem(k), t: s[k] || Date.now() };
    });
    flush();
    // The page read its data before the account's copy arrived; show the synced copy once.
    if (changed && !sessionStorage.getItem(RELOADED)) {
      sessionStorage.setItem(RELOADED, '1');
      location.reload();
    }
  }).catch(function () {});
})();
