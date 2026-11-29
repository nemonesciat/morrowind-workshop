// Every tool and every View, Pivot and Make control can be reached and clicked (hit-tested with elementFromPoint)
// in all three bar layouts: names under icons, icons only, groups to drag about. Returns {problems}.
(async () => {
  const wait = ms => new Promise(r => setTimeout(r, ms)), res = {};
  const hit = el => { if (!el || (!el.offsetParent && getComputedStyle(el).position !== 'fixed')) return false; const r = el.getBoundingClientRect(); if (r.width < 2 || r.height < 2) return false;
    const t = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!t && (t === el || el.contains(t) || t.contains(el)); };
  // (no windows over the view left from another check: the Classic mouse check opens the Health check over it)
  if (typeof VW !== 'undefined') for (const v of Object.keys(VW.wins)) vwClose(v);
  // (what is on top of a button that can't be reached, for the report)
  const covers = {}, under = el => { const r = el.getBoundingClientRect(), t = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    if (!t) return 'nothing (off the window?)'; const w = t.closest('[id]'), m = t.closest('.modal-bg');
    // (a dialog over it: named by its heading, to tell which one came up)
    const h = m && m.querySelector('h2, h3, b'); return (t.id || t.className || t.tagName) + (w && w !== t ? ' in #' + w.id : '') + (h ? ' "' + m.textContent.replace(/\s+/g, ' ').slice(0, 160) + '" (mod open: ' + ((S.summary || {}).project || {}).name + ')' : ''); };
  const reach = el => hit(el) ? 'bar' : (el && el.classList.contains('tb-over') && hit($('#vbar-more')) ? 'more' : 'NO');
  for (const mode of ['words', 'icons', 'float']){
    TB.float = mode === 'float'; TB.words = mode === 'words'; tbApply(); v3Tools(); await wait(400);
    const want = ['translate', 'rotate', 'tilt', 'scale', 'pivotmenu', 'space', 'floor', 'physics', 'makemenu', 'light', 'view', 'show', 'lock'];
    if (mode !== 'float') want.push('pieces', 'rest'); else want.push('snapmenu');
    const r = {};
    r.doubles = [...document.querySelectorAll('#vbar-r .flatonly')].filter(e => e.offsetParent).length ? 'NO' : 'none';
    for (const k of want){ const el = document.querySelector(`[data-v3="${k}"]`); r[k] = el ? reach(el) : 'MISSING'; if (r[k] === 'NO') covers[mode + ':' + k] = under(el); }
    if (mode !== 'float') for (const q of ['grid', 'angle']) r['steps-' + q] = hit(document.querySelector(`[data-q="${q}"]`)) ? 'bar' : 'NO';
    for (const id of ['w-panels', 'w-full']) r[id] = hit(document.getElementById(id)) ? 'bar' : 'NO';
    r['map/3d'] = hit(document.querySelector('[data-view3d="0"]')) && hit(document.querySelector('[data-view3d="1"]')) ? 'bar' : 'NO';
    // the View menu: everything in it can be clicked
    document.querySelector('[data-v3="view"]').click(); await wait(400);
    const vm = [...document.querySelectorAll('#v3tools .v3viewmenu')].find(m => m.style.display === 'block');
    const items = {};
    if (vm){
      for (const b of vm.querySelectorAll('[data-v3="camsnap"]')) items['cam ' + b.dataset.k] = hit(b);
      for (const c of vm.querySelectorAll('input')){ const k = c.dataset.v3v || c.id; c.scrollIntoView({block: 'nearest'}); items[k] = hit(c); }
      const sky = vm.querySelector('[data-v3v="sky"]');
      if (sky){ const before = V3.view.sky !== false; sky.click(); await wait(200); const mid = V3.view.sky !== false; document.querySelector('#v3tools [data-v3v="sky"]').click(); await wait(200); items['sky toggles'] = before !== mid && (V3.view.sky !== false) === before; }
    } else items.MENU = 'not open';
    r.viewMenu = items;
    document.querySelector('[data-v3="view"]').click(); await wait(300);
    document.querySelector('[data-v3="pivotmenu"]').click(); await wait(400);
    const pm = [...document.querySelectorAll('#v3tools .v3viewmenu')].find(m => m.style.display === 'block');
    r.pivotMenu = pm ? [...pm.querySelectorAll('input')].map(hit) : 'not open';
    document.querySelector('[data-v3="pivotmenu"]').click(); await wait(300);
    res[mode] = r;
  }
  TB.float = false; TB.words = true; tbApply(); v3Tools();
  const bad = [];
  for (const [m, r] of Object.entries(res)) for (const [k, v] of Object.entries(r)){
    if (v === 'NO' || v === 'MISSING') bad.push(m + ':' + k + (covers[m + ':' + k] ? ' (under ' + covers[m + ':' + k] + ')' : ''));
    if (k === 'viewMenu') for (const [i, ok] of Object.entries(v)) if (ok !== true) bad.push(m + ':view:' + i);
    if (k === 'pivotMenu' && (!Array.isArray(v) || v.some(x => !x))) bad.push(m + ':pivot');
  }
  return JSON.stringify({ext: W.ext, problems: bad, words: res.words, icons_more: Object.entries(res.icons).filter(([k, v]) => v === 'more').map(e => e[0]), words_more: Object.entries(res.words).filter(([k, v]) => v === 'more').map(e => e[0])});
})()
