/* Sevenseed professionals network UI (pairs with backend partners.py).
 *
 *  Partners.apply({ api, root, intro, regLabel, showListing, kindLabel, aboutLabel, hideExperience, hideReg })  -> application form + status check
 *  Partners.list({ api, root, emptyHtml })                       -> public list of verified, opted-in partners
 *  Partners.staff({ api, root, keyName })                        -> team view: verify, reject, pause, notes
 */
(function () {
  'use strict';
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function req(url, opts, keyName) {
    opts = opts || {}; opts.credentials = 'same-origin'; opts.headers = { 'Content-Type': 'application/json' };
    if (keyName) { var k = sessionStorage.getItem(keyName); if (k) opts.headers['X-Admin-Key'] = k; }
    if (opts.body && typeof opts.body !== 'string') opts.body = JSON.stringify(opts.body);
    return fetch(url, opts).then(function (r) { return r.json().catch(function () { return {}; }).then(function (d) {
      if (!r.ok) { var m = d.detail, e = new Error(typeof m === 'string' ? m : Array.isArray(m) ? m.map(function (x) { return (x.loc || []).slice(-1)[0] + ': ' + x.msg; }).join('; ') : 'Request failed (' + r.status + ')'); e.status = r.status; throw e; }
      return d; }); });
  }
  var CSS = '.pt-f{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px}.pt-f label{font-weight:600;font-size:14px;color:var(--tx-2)}' +
    '.pt-f input,.pt-f select,.pt-f textarea,.pt-bar input,.pt-bar select{display:block;width:100%;margin-top:5px;padding:10px 12px;border:1px solid var(--line-2);border-radius:10px;background:var(--bg-2);color:var(--tx);font:inherit;font-size:15px}' +
    '.pt-f .full{grid-column:1/-1}.pt-chk{display:flex!important;gap:8px;align-items:flex-start;font-weight:400!important}.pt-chk input{width:auto!important;margin-top:3px!important}' +
    '.pt-err{color:#dc2626;min-height:1.2em;margin-top:6px}.pt-ok{padding:12px 14px;border-radius:10px;border:1px solid var(--accent);margin-top:10px}' +
    '.pt-card{border:1px solid var(--line);border-radius:14px;padding:14px 16px;background:var(--bg-2)}.pt-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:10px}' +
    '.pt-bar{display:flex;gap:8px;flex-wrap:wrap;align-items:end;margin:10px 0}.pt-bar>*{width:auto}.pt-tag{display:inline-block;font-size:12px;padding:1px 8px;border-radius:99px;border:1px solid var(--line-2);margin-left:6px}';
  function style() { if (document.getElementById('pt-css')) return; var s = document.createElement('style'); s.id = 'pt-css'; s.textContent = CSS; document.head.appendChild(s); }

  function apply(o) {
    style();
    var root = o.root, api = o.api;
    root.innerHTML = '<form class="pt-f" novalidate>' +
      '<label>Your name *<input name="name" required maxlength="80" autocomplete="name"></label>' +
      '<label>Mobile number *<input name="phone" required inputmode="tel" maxlength="16" autocomplete="tel"></label>' +
      '<label>Email<input name="email" type="email" maxlength="120" autocomplete="email"></label>' +
      '<label>' + esc(o.kindLabel || 'What do you do?') + ' *<select name="kind" required><option value="">Choose</option></select></label>' +
      '<label>City *<input name="city" required maxlength="80"></label>' +
      '<label>PIN code<input name="pincode" inputmode="numeric" maxlength="6"></label>' +
      '<label>Areas you cover<input name="areas" maxlength="300" placeholder="Neighbourhoods or nearby towns"></label>' +
      (o.hideExperience ? '' : '<label>Years of experience<input name="experience_years" type="number" min="0" max="70" value="0"></label>') +
      (o.hideReg ? '' : '<label>' + esc(o.regLabel || 'Licence / registration number (if any)') + '<input name="registration_no" maxlength="80"></label>') +
      '<label>Languages<input name="languages" maxlength="120" placeholder="Hindi, Gujarati, English"></label>' +
      '<label class="full">When are you available?<input name="availability" maxlength="200" placeholder="e.g. Weekdays 9–6, Sundays off"></label>' +
      '<label class="full">' + esc(o.aboutLabel || 'About your work') + '<textarea name="about" rows="3" maxlength="1500"></textarea></label>' +
      (o.showListing ? '<label class="full pt-chk"><input type="checkbox" name="list_publicly"> After I am verified, list my name, city, work, availability and phone number publicly so people can contact me.</label>' : '') +
      '<label class="full pt-chk"><input type="checkbox" name="consent"> The team may call me and check my documents before I am verified.</label>' +
      '<div class="full"><button class="btn btn-primary" type="submit">' + esc(o.submitText || 'Apply') + '</button><div class="pt-err" role="alert"></div><div class="pt-out" role="status"></div></div></form>' +
      '<form class="pt-bar pt-st" style="margin-top:18px"><strong style="flex-basis:100%">Already applied? Check your status</strong><input name="code" placeholder="Code" required aria-label="Application code"><input name="l4" placeholder="Last 4 digits of phone" maxlength="4" inputmode="numeric" required aria-label="Last 4 digits of your phone"><button class="btn btn-sm" type="submit">Check</button><div class="pt-so" role="status" style="flex-basis:100%"></div></form>';
    var f = root.querySelector('.pt-f'), st = root.querySelector('.pt-st');
    req(api + '/meta').then(function (m) { m.kinds.forEach(function (k) { f.kind.add(new Option(k.label, k.key)); }); });
    f.addEventListener('submit', function (e) {
      e.preventDefault();
      var err = f.querySelector('.pt-err'); err.textContent = '';
      if (!f.name.value.trim() || !f.phone.value.trim() || !f.kind.value || !f.city.value.trim()) { err.textContent = 'Please fill in the fields marked *.'; return; }
      if (!f.consent.checked) { err.textContent = 'Please tick the last box so the team can verify you.'; return; }
      var b = { name: f.name.value.trim(), phone: f.phone.value.trim(), email: f.email.value.trim(), kind: f.kind.value, city: f.city.value.trim(), pincode: f.pincode.value.trim(),
        areas: f.areas.value.trim(), experience_years: f.experience_years ? parseInt(f.experience_years.value, 10) || 0 : 0, registration_no: f.registration_no ? f.registration_no.value.trim() : '', languages: f.languages.value.trim(),
        availability: f.availability.value.trim(), about: f.about.value.trim(), list_publicly: !!(f.list_publicly && f.list_publicly.checked), consent: true };
      req(api + '/apply', { method: 'POST', body: b }).then(function (d) {
        f.querySelector('.pt-out').innerHTML = '<div class="pt-ok"><b>' + (d.already ? 'You have already applied.' : 'Application received.') + '</b> Your code: <b>' + esc(d.code) + '</b>. ' + esc(o.afterText || 'The team will call you to verify your details.') + '</div>';
        st.code.value = d.code; st.l4.value = vc4(b.phone);
      }).catch(function (e2) { err.textContent = e2.message; });
    });
    function vc4(p) { return p.replace(/\D/g, '').slice(-4); }
    st.addEventListener('submit', function (e) {
      e.preventDefault(); var out = st.querySelector('.pt-so');
      req(api + '/status?code=' + encodeURIComponent(st.code.value.trim()) + '&phone_last4=' + encodeURIComponent(st.l4.value.trim())).then(function (d) {
        var lbl = { pending: 'Waiting for verification', verified: 'Verified — welcome!', rejected: 'Not approved', paused: 'Paused' }[d.status] || d.status;
        out.innerHTML = '<b>' + esc(d.code) + '</b> · ' + esc(d.name) + ' · ' + esc(d.kind_label) + ' · <b>' + esc(lbl) + '</b>';
      }).catch(function (e2) { out.textContent = e2.message; });
    });
  }

  function list(o) {
    style();
    var root = o.root, api = o.api;
    root.innerHTML = '<div class="pt-bar"><select class="pt-k" aria-label="Kind"><option value="">Everyone</option></select><input class="pt-c" placeholder="City" aria-label="City"><button class="btn btn-sm pt-go" type="button">Show</button></div><div class="pt-grid pt-l"></div>';
    var q = function (s) { return root.querySelector(s); };
    req(api + '/meta').then(function (m) { m.kinds.forEach(function (k) { q('.pt-k').add(new Option(k.label, k.key)); }); });
    function load() {
      req(api + '/public?kind=' + encodeURIComponent(q('.pt-k').value) + '&city=' + encodeURIComponent(q('.pt-c').value.trim())).then(function (d) {
        q('.pt-l').innerHTML = d.partners.length ? d.partners.map(function (p) {
          return '<div class="pt-card"><b>' + esc(p.name) + '</b><span class="pt-tag">Verified</span><div class="mut" style="font-size:14px">' + esc(p.kind_label) + ' · ' + esc(p.city) + (p.experience_years ? ' · ' + p.experience_years + ' yrs' : '') + '</div>' +
            (p.availability ? '<div style="font-size:14px;margin-top:6px"><i class="fas fa-clock" aria-hidden="true"></i> ' + esc(p.availability) + '</div>' : '') +
            (p.languages ? '<div style="font-size:14px"><i class="fas fa-language" aria-hidden="true"></i> ' + esc(p.languages) + '</div>' : '') +
            (p.about ? '<p style="font-size:14px;margin-top:6px">' + esc(p.about) + '</p>' : '') +
            '<div style="margin-top:8px;display:flex;gap:6px"><a class="btn btn-sm" href="tel:' + esc(p.phone) + '"><i class="fas fa-phone" aria-hidden="true"></i> Call</a><a class="btn btn-sm" href="https://wa.me/91' + esc(p.phone) + '" target="_blank" rel="noopener"><i class="fab fa-whatsapp" aria-hidden="true"></i> WhatsApp</a></div></div>';
        }).join('') : (o.emptyHtml || '<p class="mut">Nobody listed yet.</p>');
      }).catch(function (e) { q('.pt-l').textContent = e.message; });
    }
    q('.pt-go').addEventListener('click', load); q('.pt-k').addEventListener('change', load);
    load();
  }

  function staff(o) {
    style();
    var root = o.root, api = o.api, kn = o.keyName, status = 'pending';
    root.innerHTML = '<div class="pt-bar pt-key" hidden><input type="password" placeholder="Admin key" autocomplete="off" aria-label="Admin key"><button class="btn btn-sm" type="button">Use key</button></div><div class="pt-err" role="alert"></div>' +
      '<div class="pt-main" hidden><div class="pt-bar"><select class="pt-s" aria-label="Status"><option value="pending">Waiting</option><option value="verified">Verified</option><option value="paused">Paused</option><option value="rejected">Rejected</option><option value="">All</option></select>' +
      '<select class="pt-k" aria-label="Kind"><option value="">All kinds</option></select><input class="pt-c" placeholder="City" aria-label="City"><button class="btn btn-sm pt-go" type="button">Refresh</button><span class="pt-n mut"></span></div><div class="pt-grid pt-l"></div></div>';
    var q = function (s) { return root.querySelector(s); }, kindsLoaded = false;
    q('.pt-key button').addEventListener('click', function () { sessionStorage.setItem(kn, q('.pt-key input').value.trim()); load(); });
    function load() {
      q('.pt-err').textContent = '';
      req(api + '/admin?status=' + encodeURIComponent(q('.pt-s').value) + '&kind=' + encodeURIComponent(q('.pt-k').value) + '&city=' + encodeURIComponent(q('.pt-c').value.trim()), {}, kn).then(function (d) {
        q('.pt-key').hidden = true; q('.pt-main').hidden = false;
        if (!kindsLoaded) { d.kinds.forEach(function (k) { q('.pt-k').add(new Option(k.label, k.key)); }); kindsLoaded = true; }
        q('.pt-n').textContent = 'Waiting ' + d.counts.pending + ' · Verified ' + d.counts.verified + ' · Paused ' + d.counts.paused + ' · Rejected ' + d.counts.rejected;
        q('.pt-l').innerHTML = d.partners.map(function (p) {
          var acts = ['verified', 'paused', 'rejected'].filter(function (s) { return s !== p.status; }).map(function (s) { return '<button type="button" class="btn btn-sm" data-id="' + esc(p.id) + '" data-s="' + s + '">' + { verified: 'Verify', paused: 'Pause', rejected: 'Reject' }[s] + '</button>'; }).join(' ');
          return '<div class="pt-card"><b>' + esc(p.name) + '</b><span class="pt-tag">' + esc(p.status) + '</span>' + (p.list_publicly ? '<span class="pt-tag">wants public listing</span>' : '') +
            '<div class="mut" style="font-size:14px">' + esc(p.code) + ' · ' + esc(p.kind_label) + ' · ' + esc(p.city) + ' ' + esc(p.pincode) + ' · ' + p.experience_years + ' yrs</div>' +
            '<div style="font-size:14px;margin-top:4px"><a href="tel:' + esc(p.phone) + '">' + esc(p.phone) + '</a>' + (p.email ? ' · <a href="mailto:' + esc(p.email) + '">' + esc(p.email) + '</a>' : '') + '</div>' +
            (p.registration_no ? '<div style="font-size:14px">Registration: <b>' + esc(p.registration_no) + '</b></div>' : '') +
            (p.areas ? '<div style="font-size:14px">Areas: ' + esc(p.areas) + '</div>' : '') + (p.availability ? '<div style="font-size:14px">Available: ' + esc(p.availability) + '</div>' : '') +
            (p.about ? '<p style="font-size:14px;margin-top:4px">' + esc(p.about) + '</p>' : '') +
            '<textarea class="pt-note" data-id="' + esc(p.id) + '" rows="2" placeholder="Private team note (documents checked, calls...)" style="width:100%;margin-top:6px;padding:8px;border:1px solid var(--line-2);border-radius:8px;background:var(--bg);color:var(--tx);font:inherit">' + esc(p.staff_note) + '</textarea>' +
            '<div style="margin-top:6px;display:flex;gap:6px;flex-wrap:wrap">' + acts + ' <button type="button" class="btn btn-sm" data-id="' + esc(p.id) + '" data-note="1">Save note</button></div></div>';
        }).join('') || '<p class="mut">Nobody here.</p>';
      }).catch(function (e) { q('.pt-err').textContent = e.message; if (e.status === 403 || e.status === 401) q('.pt-key').hidden = false; });
    }
    q('.pt-l').addEventListener('click', function (e) {
      var b = e.target.closest('button[data-id]'); if (!b) return;
      var body = b.dataset.note ? { staff_note: root.querySelector('.pt-note[data-id="' + b.dataset.id + '"]').value } : { status: b.dataset.s };
      req(api + '/admin/' + encodeURIComponent(b.dataset.id), { method: 'PATCH', body: body }, kn).then(load).catch(function (e2) { q('.pt-err').textContent = e2.message; });
    });
    q('.pt-go').addEventListener('click', load); q('.pt-s').addEventListener('change', load); q('.pt-k').addEventListener('change', load);
    load();
  }
  window.Partners = { apply: apply, list: list, staff: staff };
})();
