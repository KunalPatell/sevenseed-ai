/* Shows a friendly notice while a sleeping venture server starts up.
 *
 * Each venture's API runs in its own server that the hub stops when idle (memory
 * limit). The first request after a quiet spell can take up to ~1 minute while it
 * boots; without a notice the page just looks frozen. This wraps fetch(): if a
 * request to a venture API takes longer than a few seconds, a small status
 * banner explains the wait, and it disappears as soon as the response arrives.
 */
(function () {
  if (window.__ventureWake || !window.fetch) return;
  window.__ventureWake = true;

  var VENTURE_API = /^\/(avp-emart|avpu|breakdown|trust|pharmacy|sevenforce|rakshak-ai|comonk-ai)\/api\//;
  var DELAY_MS = 3500;
  var pending = 0;
  var timer = null;
  var box = null;

  function pathOf(input) {
    try {
      var raw = typeof input === 'string' ? input : (input && input.url) || '';
      var u = new URL(raw, location.href);
      return u.origin === location.origin ? u.pathname : '';
    } catch (e) { return ''; }
  }

  function show() {
    if (box || !document.body) return;
    box = document.createElement('div');
    box.setAttribute('role', 'status');
    box.setAttribute('aria-live', 'polite');
    box.style.cssText = 'position:fixed;left:50%;bottom:20px;transform:translateX(-50%);z-index:2147483000;' +
      'max-width:min(92vw,460px);padding:12px 16px;border-radius:12px;background:#0f172a;color:#e2e8f0;' +
      'border:1px solid rgba(56,189,248,.45);box-shadow:0 10px 30px rgba(0,0,0,.35);' +
      'font:500 13.5px/1.45 system-ui,-apple-system,Segoe UI,sans-serif;display:flex;gap:10px;align-items:center;';
    box.innerHTML = '<span style="width:14px;height:14px;flex:none;border-radius:50%;border:2px solid #38bdf8;' +
      'border-top-color:transparent;animation:vwspin .8s linear infinite"></span>' +
      '<span>Waking up this tool&rsquo;s server &mdash; the first request after a quiet spell can take up to a minute. ' +
      'Please keep this page open.</span>';
    if (!document.getElementById('vw-style')) {
      var st = document.createElement('style');
      st.id = 'vw-style';
      st.textContent = '@keyframes vwspin{to{transform:rotate(360deg)}}';
      document.head.appendChild(st);
    }
    document.body.appendChild(box);
  }

  function hide() {
    if (timer) { clearTimeout(timer); timer = null; }
    if (box) { box.remove(); box = null; }
  }

  var original = window.fetch;
  window.fetch = function (input, init) {
    if (!VENTURE_API.test(pathOf(input))) return original.apply(this, arguments);
    pending += 1;
    if (!timer && !box) timer = setTimeout(function () { timer = null; if (pending) show(); }, DELAY_MS);
    var done = function () { pending = Math.max(0, pending - 1); if (!pending) hide(); };
    var p = original.apply(this, arguments);
    p.then(done, done);
    return p;
  };
})();
