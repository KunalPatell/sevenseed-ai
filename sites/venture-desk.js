/* Sevenseed request desk UI (pairs with backend venture_desk.py).
 *
 *  VentureDesk.customer({ api: '/api/trust/help', root: el, storageKey: 'trust_help', noun: 'request',
 *                         amountLabel: 'Amount needed (optional)', extraFields: [{key, label}] })
 *    -> a request form, a confirmation with the tracking code, and a tracking panel.
 *  VentureDesk.staff({ api: '/api/trust/help', root: el, keyName: 'trust_admin_key' })
 *    -> the team's queue: filter, open, change status, message the requester, private notes.
 */
(function () {
  'use strict';
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function req(url, opts, adminKey) {
    opts = opts || {}; opts.credentials = 'same-origin'; opts.headers = { 'Content-Type': 'application/json' };
    if (adminKey) { var k = sessionStorage.getItem(adminKey); if (k) opts.headers['X-Admin-Key'] = k; }
    return fetch(url, opts).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        if (!r.ok) { var m = d.detail; var e = new Error(typeof m === 'string' ? m : Array.isArray(m) ? m.map(function (x) { return (x.loc || []).slice(-1)[0] + ': ' + x.msg; }).join('; ') : 'Request failed (' + r.status + ')'); e.status = r.status; throw e; }
        return d;
      });
    });
  }
  function shrink(file) {
    return new Promise(function (res, rej) {
      var img = new Image(), url = URL.createObjectURL(file);
      img.onload = function () { var s = Math.min(1, 1000 / Math.max(img.width, img.height)), c = document.createElement('canvas'); c.width = Math.round(img.width * s); c.height = Math.round(img.height * s); c.getContext('2d').drawImage(img, 0, 0, c.width, c.height); URL.revokeObjectURL(url); res(c.toDataURL('image/jpeg', 0.7)); };
      img.onerror = function () { rej(new Error('That file is not a photo we can read.')); }; img.src = url;
    });
  }
  var CSS = '.vd-f{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px}.vd-f label,.vd-l{font:600 14px var(--font);color:var(--tx-2)}' +
    '.vd-f input,.vd-f select,.vd-f textarea,.vd-l input,.vd-l textarea,.vd-bar input,.vd-bar select{display:block;width:100%;margin-top:5px;padding:10px 12px;border:1px solid var(--line-2);border-radius:10px;background:var(--bg-2);color:var(--tx);font:400 15px var(--font)}' +
    '.vd-l{display:block;margin-top:12px}.vd-l textarea{min-height:100px}.vd-err{color:var(--bad);font-weight:600;margin-top:8px}.vd-ok{padding:14px;border-radius:12px;background:color-mix(in srgb,var(--good) 12%,transparent);border-left:4px solid var(--good)}' +
    '.vd-code{font:700 28px var(--display);letter-spacing:.06em;margin:10px 0}.vd-tl{list-style:none;padding:0;margin:12px 0 0;border-left:3px solid var(--line-2)}.vd-tl li{padding:6px 0 6px 16px;position:relative}.vd-tl li:before{content:"";position:absolute;left:-8px;top:12px;width:13px;height:13px;border-radius:50%;background:var(--accent)}' +
    '.vd-bar{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:10px 0}.vd-bar input{flex:1;min-width:180px;width:auto;margin:0}.vd-bar select{width:auto;margin:0}' +
    '.vd-lay{display:grid;grid-template-columns:minmax(260px,380px) 1fr;gap:16px}@media(max-width:820px){.vd-lay{grid-template-columns:1fr}}' +
    '.vd-it{display:block;width:100%;text-align:left;border:1px solid var(--line);background:var(--bg-2);border-radius:12px;padding:10px 12px;margin-bottom:8px;cursor:pointer;color:var(--tx);font:inherit}.vd-it.on{border-color:var(--accent);box-shadow:var(--shadow)}' +
    '.vd-det{background:var(--bg-2);border:1px solid var(--line);border-radius:16px;padding:18px;min-height:180px}.vd-det img{max-width:200px;border-radius:10px;margin:6px 6px 0 0}' +
    '.vd-counts{display:flex;gap:6px;flex-wrap:wrap}.vd-counts button{border:1px solid var(--line-2);background:var(--bg-2);color:var(--tx);border-radius:999px;padding:5px 11px;font:500 13px var(--font);cursor:pointer}.vd-counts button.on{background:var(--accent);color:#fff;border-color:var(--accent)}';
  function style() { if (document.getElementById('vd-css')) return; var s = document.createElement('style'); s.id = 'vd-css'; s.textContent = CSS; document.head.appendChild(s); }

  function customer(o) {
    style();
    var root = o.root, api = o.api, key = o.storageKey || 'vd_requests', photos = [];
    root.innerHTML =
      '<form class="vd-form" novalidate><div class="vd-f">' +
      '<label>Your name *<input name="name" required maxlength="80" autocomplete="name"></label>' +
      '<label>Phone (WhatsApp if possible) *<input name="phone" required inputmode="tel" maxlength="20" autocomplete="tel"></label>' +
      '<label>Email<input name="email" type="email" maxlength="120" autocomplete="email"></label>' +
      '<label>City / village *<input name="city" required maxlength="60" autocomplete="address-level2"></label>' +
      '<label>PIN code<input name="pincode" maxlength="10" inputmode="numeric" autocomplete="postal-code"></label>' +
      '<label>What do you need? *<select name="category" required><option value="">Choose</option></select></label>' +
      (o.amountLabel ? '<label>' + esc(o.amountLabel) + '<input name="amount" type="number" min="0" step="1"></label>' : '') +
      (o.extraFields || []).map(function (f) { return '<label>' + esc(f.label) + '<input data-extra="' + esc(f.key) + '" maxlength="300"></label>'; }).join('') +
      '</div><label class="vd-l">In one line *<input name="title" required maxlength="160" placeholder="' + esc(o.titlePlaceholder || '') + '"></label>' +
      '<label class="vd-l">Tell us more<textarea name="details" maxlength="4000" placeholder="' + esc(o.detailsPlaceholder || '') + '"></textarea></label>' +
      '<div class="vd-l">Photos of documents or the situation (optional, up to 3)<input type="file" accept="image/*" multiple class="vd-ph" style="margin-top:6px"><div class="vd-phs mut" style="font-size:13px"></div></div>' +
      '<label style="display:flex;gap:10px;margin-top:14px;align-items:flex-start;font-weight:400"><input type="checkbox" name="consent" style="margin-top:5px;width:18px;height:18px"><span>' + esc(o.consentText || 'I agree that the team may call, WhatsApp or email me about this, and see what I send.') + '</span></label>' +
      '<div style="margin-top:14px"><button class="btn btn-primary btn-lg" type="submit">' + esc(o.submitText || 'Send request') + '</button></div><div class="vd-err" role="alert"></div></form>' +
      '<div class="vd-done" hidden></div>' +
      '<div class="vd-track" style="margin-top:26px"><h3 style="font-size:20px">Track a ' + esc(o.noun || 'request') + '</h3><div class="vd-bar"><input class="vd-tc" placeholder="Code" maxlength="12"><input class="vd-tp" placeholder="Last 4 digits of phone" maxlength="4" inputmode="numeric" style="max-width:200px"><button class="btn btn-primary" type="button">Check</button></div><div class="vd-terr vd-err" role="alert"></div><div class="vd-tout"></div><div class="vd-mine"></div></div>';
    var f = root.querySelector('form'), q = function (s) { return root.querySelector(s); };
    req(api + '/meta').then(function (m) { m.categories.forEach(function (c) { f.category.add(new Option(c.label, c.key)); }); if (o.defaultCategory) f.category.value = o.defaultCategory; });
    q('.vd-ph').addEventListener('change', function () {
      var files = Array.prototype.slice.call(this.files, 0, 3); this.value = '';
      Promise.all(files.map(shrink)).then(function (a) { photos = photos.concat(a).slice(0, 3); q('.vd-phs').textContent = photos.length + ' photo(s) attached'; }).catch(function (e) { q('.vd-err').textContent = e.message; });
    });
    function saved() { try { return JSON.parse(localStorage.getItem(key) || '[]'); } catch (e) { return []; } }
    function remember(code, l4, title) { var a = saved().filter(function (x) { return x.code !== code; }); a.unshift({ code: code, last4: l4, title: title }); try { localStorage.setItem(key, JSON.stringify(a.slice(0, 20))); } catch (e) {} }
    function mine() { var a = saved(); q('.vd-mine').innerHTML = a.length ? '<p class="mut" style="margin-top:12px">From this device: ' + a.map(function (x) { return '<button class="btn btn-sm" type="button" data-c="' + esc(x.code) + '" data-l="' + esc(x.last4) + '">' + esc(x.code) + '</button>'; }).join(' ') + '</p>' : ''; }
    q('.vd-mine').addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; q('.vd-tc').value = b.dataset.c; q('.vd-tp').value = b.dataset.l; track(); });
    f.addEventListener('submit', function (e) {
      e.preventDefault(); var err = q('.vd-err'); err.textContent = '';
      if (!f.name.value.trim() || !f.phone.value.trim() || !f.city.value.trim() || !f.category.value || !f.title.value.trim()) { err.textContent = 'Please fill in the fields marked *.'; return; }
      if (!f.consent.checked) { err.textContent = 'Please tick the box so the team can contact you.'; return; }
      var extra = {}; Array.prototype.forEach.call(root.querySelectorAll('[data-extra]'), function (i) { if (i.value.trim()) extra[i.dataset.extra] = i.value.trim(); });
      var body = { name: f.name.value.trim(), phone: f.phone.value.trim(), email: f.email.value.trim(), city: f.city.value.trim(), pincode: f.pincode.value.trim(), category: f.category.value,
        title: f.title.value.trim(), details: f.details.value.trim(), amount: f.amount ? (+f.amount.value || 0) : 0, extra: extra, photos: photos, consent: true };
      var btn = f.querySelector('[type=submit]'); btn.disabled = true;
      req(api, { method: 'POST', body: JSON.stringify(body) }).then(function (d) {
        var l4 = body.phone.replace(/\D/g, '').slice(-4); remember(d.code, l4, body.title);
        f.hidden = true; var done = q('.vd-done'); done.hidden = false;
        done.innerHTML = '<div class="vd-ok"><b>Received.</b> Keep this code to track it:</div><p class="vd-code">' + esc(d.code) + '</p><p class="mut">' + esc(o.afterText || "We'll contact you on the phone number you gave.") + '</p>';
        q('.vd-tc').value = d.code; q('.vd-tp').value = l4; mine(); track();
      }).catch(function (e2) { err.textContent = e2.message; btn.disabled = false; });
    });
    function track() {
      var terr = q('.vd-terr'), out = q('.vd-tout'); terr.textContent = ''; out.innerHTML = '';
      var code = q('.vd-tc').value.trim(), l4 = q('.vd-tp').value.trim();
      if (!code || l4.length !== 4) { terr.textContent = 'Enter the code and the last 4 digits of your phone.'; return; }
      req(api + '/track?code=' + encodeURIComponent(code) + '&phone_last4=' + encodeURIComponent(l4)).then(function (d) {
        out.innerHTML = '<p style="margin-top:10px"><b>' + esc(d.code) + ': ' + esc(d.status_label) + '</b><br>' + esc(d.category_label) + ' · ' + esc(d.title) + '</p><ol class="vd-tl">' +
          d.history.slice().reverse().map(function (h) { return '<li>' + esc(h.note) + '<br><small class="mut">' + new Date(h.at).toLocaleString() + '</small></li>'; }).join('') + '</ol>' +
          (['cancelled', 'helped', 'declined', 'referred', 'completed', 'done', 'closed'].indexOf(d.status) < 0 ? '<p style="margin-top:10px"><button class="btn btn-sm vd-cancel" type="button">Cancel this request</button></p>' : '');
        var c = out.querySelector('.vd-cancel'); if (c) c.onclick = function () { if (confirm('Cancel this request?')) req(api + '/cancel', { method: 'POST', body: JSON.stringify({ code: code, phone_last4: l4 }) }).then(track).catch(function (e) { terr.textContent = e.message; }); };
      }).catch(function (e) { terr.textContent = e.message; });
    }
    q('.vd-track .btn-primary').addEventListener('click', track);
    mine();
    var m = location.hash.match(/track=([A-Z]{2}-[A-Z0-9]+)/i);
    if (m) { q('.vd-tc').value = m[1].toUpperCase(); var s = saved().filter(function (x) { return x.code === m[1].toUpperCase(); })[0]; if (s) { q('.vd-tp').value = s.last4; track(); } q('.vd-track').scrollIntoView(); }
  }

  function staff(o) {
    style();
    var root = o.root, api = o.api, kn = o.keyName || 'vd_admin_key', meta = null, status = '', sel = null;
    root.innerHTML = '<div class="vd-bar vd-key" hidden><input type="password" placeholder="Admin key" autocomplete="off"><button class="btn btn-sm" type="button">Use key</button></div><div class="vd-err" role="alert"></div>' +
      '<div class="vd-main" hidden><div class="vd-bar"><div class="vd-counts"></div></div><div class="vd-bar"><select class="vd-cat"><option value="">All kinds</option></select><input class="vd-q" placeholder="Search code, name, city, phone"><button class="btn btn-sm vd-ref" type="button">Refresh</button></div>' +
      '<div class="vd-lay"><div class="vd-lst"></div><div class="vd-det"><p class="mut">Choose a request.</p></div></div></div>';
    var q = function (s) { return root.querySelector(s); };
    function load() {
      q('.vd-err').textContent = '';
      var p = meta ? Promise.resolve(meta) : req(api + '/meta', {}, kn).then(function (m) { meta = m; m.categories.forEach(function (c) { q('.vd-cat').add(new Option(c.label, c.key)); }); return m; });
      p.then(function () { return req(api + '/admin?status=' + encodeURIComponent(status) + '&category=' + encodeURIComponent(q('.vd-cat').value) + '&q=' + encodeURIComponent(q('.vd-q').value.trim()), {}, kn); }).then(function (d) {
        q('.vd-main').hidden = false; q('.vd-key').hidden = true;
        q('.vd-counts').innerHTML = '<button type="button" data-s="" class="' + (status ? '' : 'on') + '">All</button>' + meta.statuses.map(function (s) { return '<button type="button" data-s="' + s.key + '" class="' + (status === s.key ? 'on' : '') + '">' + esc(s.label) + ' (' + (d.counts[s.key] || 0) + ')</button>'; }).join('');
        q('.vd-lst').innerHTML = d.requests.map(function (r) { return '<button type="button" class="vd-it' + (r.id === sel ? ' on' : '') + '" data-id="' + r.id + '"><b>' + esc(r.code) + '</b> · ' + esc(r.category_label) + '<br>' + esc(r.title) + '<br><small class="mut">' + esc(r.name) + ' · ' + esc(r.city) + ' · ' + esc(r.status_label) + ' · ' + new Date(r.created_at).toLocaleString() + '</small></button>'; }).join('') || '<p class="mut">Nothing here.</p>';
      }).catch(function (e) { q('.vd-err').textContent = e.message; if (e.status === 403) q('.vd-key').hidden = false; });
    }
    function open(id) {
      sel = id;
      Array.prototype.forEach.call(root.querySelectorAll('.vd-it'), function (x) { x.classList.toggle('on', x.dataset.id === id); });
      req(api + '/admin/' + id, {}, kn).then(function (r) {
        var ph = r.phone.length === 10 ? '91' + r.phone : r.phone;
        q('.vd-det').innerHTML = '<h2 style="font-size:20px">' + esc(r.code) + ' · ' + esc(r.title) + '</h2><p><b>' + esc(r.name) + '</b> · <a href="tel:' + esc(r.phone) + '">' + esc(r.phone) + '</a> · <a target="_blank" rel="noopener" href="https://wa.me/' + esc(ph) + '">WhatsApp</a>' + (r.email ? ' · <a href="mailto:' + esc(r.email) + '">' + esc(r.email) + '</a>' : '') + '</p>' +
          '<p>' + esc(r.category_label) + ' · ' + esc(r.city) + ' ' + esc(r.pincode) + (r.amount ? ' · ₹' + Number(r.amount).toLocaleString('en-IN') : '') + '</p>' +
          (r.details ? '<p style="white-space:pre-wrap;margin-top:8px">' + esc(r.details) + '</p>' : '') +
          Object.keys(r.extra || {}).map(function (k) { return '<p class="mut">' + esc(k) + ': ' + esc(r.extra[k]) + '</p>'; }).join('') +
          '<div>' + (r.photos || []).filter(function (p) { return /^data:image\/(jpeg|png|webp);base64,/.test(p); }).map(function (p) { return '<a href="' + p + '" target="_blank" rel="noopener"><img src="' + p + '" alt="Attached photo"></a>'; }).join('') + '</div>' +
          '<form class="vd-f vd-up" style="margin-top:12px"><label>Status<select name="status">' + meta.statuses.map(function (s) { return '<option value="' + s.key + '"' + (s.key === r.status ? ' selected' : '') + '>' + esc(s.label) + '</option>'; }).join('') + '</select></label>' +
          '<label style="grid-column:1/-1">Message to the requester (shown when they track)<input name="note" maxlength="300"></label><label style="grid-column:1/-1">Private team notes<textarea name="staff_note" maxlength="4000" rows="3">' + esc(r.staff_note) + '</textarea></label><div><button class="btn btn-primary" type="submit">Save</button><div class="vd-err vd-uerr"></div></div></form>' +
          '<h3 style="font-size:16px;margin-top:12px">History</h3><ol style="font-size:14px">' + r.history.map(function (h) { return '<li>' + new Date(h.at).toLocaleString() + ' — ' + esc(h.note) + '</li>'; }).join('') + '</ol>';
        q('.vd-up').addEventListener('submit', function (e) {
          e.preventDefault(); var f = this, b = { note: f.note.value.trim(), staff_note: f.staff_note.value };
          if (f.status.value !== r.status) b.status = f.status.value;
          req(api + '/admin/' + r.id, { method: 'PATCH', body: JSON.stringify(b) }, kn).then(function () { load(); open(r.id); }).catch(function (er) { q('.vd-uerr').textContent = er.message; });
        });
      }).catch(function (e) { q('.vd-err').textContent = e.message; });
    }
    root.addEventListener('click', function (e) {
      var c = e.target.closest('.vd-counts button'); if (c) { status = c.dataset.s; load(); return; }
      var it = e.target.closest('.vd-it'); if (it) { open(it.dataset.id); return; }
      if (e.target.closest('.vd-ref')) load();
      if (e.target.closest('.vd-key button')) { sessionStorage.setItem(kn, q('.vd-key input').value.trim()); load(); }
    });
    q('.vd-cat').addEventListener('change', load);
    q('.vd-q').addEventListener('keydown', function (e) { if (e.key === 'Enter') load(); });
    load();
  }
  window.VentureDesk = { customer: customer, staff: staff };
})();
