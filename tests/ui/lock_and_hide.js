// The eye and lock in the Objects list: lock a row, Select all skips it, hide a whole kind, show and unlock again;
// the bar docks and floats.
(async () => {
  const out = {}, wait = ms => new Promise(r => setTimeout(r, ms));
  out.key = W.key; out.v3 = V3.on; out.dock = $('#world').classList.contains('tb-dock');
  const box = $('#w-olist'); out.rows = box ? box.querySelectorAll('[data-ok]').length : -1;
  // lock the first row
  const row = box.querySelector('[data-ok]'), k = row.dataset.ok;
  row.querySelector('[data-olock]').click(); await wait(300);
  out.lockedOne = W.locks.has(W.key + '|' + k);
  const r = W.cells[W.key].refs.find(x => String(x.k) === k);
  out.refLocked = refLocked(W.key, r);
  // select all skips it
  cfSelectAll(); await wait(200);
  out.selAllHasLocked = W.multi.has(mkey(W.key, r.k));
  out.selAllCount = W.multi.size;
  W.multi.clear();
  // hide a whole kind by its heading
  const sec = $('#w-olist').querySelector('[data-osec]'), lab = sec.dataset.osec;
  sec.querySelector('[data-oeye]').click(); await wait(400);
  const ofKind = W.cells[W.key].refs.filter(x => (S.typeLabels[x.type] || x.type || 'Other') === lab);
  out.hidKind = lab + ' ' + ofKind.filter(x => W.hide.has(mkey(W.key, x.k))).length + '/' + ofKind.length;
  out.v3hidden = ofKind.filter(x => { const o = V3.objs.get(W.key + '|' + x.k); return o && o.g.visible; }).length;
  out.status = $('#cfstatus') ? $('#cfstatus').textContent : [...document.querySelectorAll('.cfbar, .cf-status, #wstatus')].map(e => e.textContent).join('|');
  // show them again, unlock
  $('#w-olist').querySelector('[data-osec]').querySelector('[data-oeye]').click(); await wait(300);
  out.unhid = W.hide.size;
  $('#w-olist').querySelector(`[data-ok="${k}"] [data-olock]`).click(); await wait(200);
  out.unlocked = !W.locks.has(W.key + '|' + k);
  // the bar: what went under ⋯, and floating and back
  out.over = [...document.querySelectorAll('#v3tools .tb-over')].map(b => b.dataset.v3);
  out.moreShown = !!$('#vbar-more') && $('#vbar-more').style.display !== 'none';
  const t3 = $('#v3tools'); out.fits = t3.scrollWidth <= t3.clientWidth + 1;
  out.flatOnlyVisible = [...document.querySelectorAll('#world .flatonly')].filter(e => e.offsetParent).length;
  out.v3wrapTop = Math.round($('#v3wrap').getBoundingClientRect().top - $('#world .mapwrap').getBoundingClientRect().top);
  TB.float = true; tbApply(); await wait(300);
  out.floatDock = $('#world').classList.contains('tb-dock'); out.floatSwParent = $('#viewsw').parentNode.className; out.floatV3Top = Math.round($('#v3wrap').getBoundingClientRect().top - $('#world .mapwrap').getBoundingClientRect().top);
  TB.float = false; tbApply(); await wait(300);
  out.backDock = $('#world').classList.contains('tb-dock') && $('#viewsw').parentNode.id === 'vbar';
  return JSON.stringify(out);
})()
