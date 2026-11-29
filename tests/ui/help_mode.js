// What's this? (helpmode.js): the ? turns it on, a card follows the mouse over the top, the World map's bar and the
// panels, a thing in the 3D view and on the map gets its own card, clicks still work, Esc ends it. Lists the controls
// in sight that still have no entry of their own (they show their short tip instead).
(async () => {
  const out = {}, wait = ms => new Promise(r => setTimeout(r, ms));
  const card = () => document.querySelector('.hmcard');
  const shown = () => { const c = card(); return c && c.classList.contains('on') ? c : null; };
  const over = (el, x, y) => {
    const r = el.getBoundingClientRect();
    el.dispatchEvent(new PointerEvent('pointermove', {bubbles: true, clientX: x != null ? x : r.left + r.width / 2, clientY: y != null ? y : r.top + r.height / 2}));
  };
  const titleOf = el => { over(el); const c = shown(); return c ? c.querySelector('.hm-t').textContent : null; };
  out.btn = !!$('#hmbtn');
  $('#hmbtn').click(); await wait(100);
  out.on = HM.on && $('#hmbtn').classList.contains('on');
  // entries of their own
  out.undo = titleOf($('#undobtn'));
  out.world = titleOf(document.querySelector('[data-view="world"]'));
  out.lock = titleOf(document.querySelector('#v3tools [data-v3="lock"]'));
  out.move = titleOf(document.querySelector('#v3tools [data-v3="translate"]'));
  out.moveKeys = shown() ? !!shown().querySelector('kbd') : false;
  out.inCard = shown() ? shown().getBoundingClientRect().right <= innerWidth && shown().getBoundingClientRect().bottom <= innerHeight : false;
  const tab = document.querySelector('[data-ptab]'); out.tab = tab ? [tab.dataset.ptab, titleOf(tab)] : null;
  // the old short tip stays away while it is on
  out.shortTip = [...document.querySelectorAll('.wstip.on')].length;
  // a thing in the 3D view
  const cv = V3.renderer.domElement, cr = cv.getBoundingClientRect();
  let ref3 = null;
  for (const [k, o] of V3.objs){
    if (!o.g || !o.g.visible || !o.r) continue;
    const b = new THREE.Box3().setFromObject(o.g), c = b.getCenter(new THREE.Vector3()), p = c.clone().project(V3.camera);
    if (p.z > 1 || Math.abs(p.x) > 0.8 || Math.abs(p.y) > 0.8) continue;
    const x = cr.left + (p.x + 1) / 2 * cr.width, y = cr.top + (1 - p.y) / 2 * cr.height;
    HM.pick = 0; over(cv, x, y);
    const c2 = shown();
    if (c2 && c2.querySelector('.hm-row')){ ref3 = c2.querySelector('.hm-t').textContent; out.ref3Rows = [...c2.querySelectorAll('.hm-row')].map(r => r.textContent); break; }
  }
  out.ref3 = ref3;
  // clicks still work: Map and back
  document.querySelector('[data-view3d="0"]').click(); await wait(1500);
  out.mapOn = !V3.on && HM.on;
  // a thing on the map
  const mc = $('#map'), mr = mc.getBoundingClientRect();
  let refMap = null;
  for (const [ck, r] of visibleRefs()){
    const p = refPos(r), [sx, sy] = toScreen(p[0], p[1]);
    if (sx < 20 || sy < 20 || sx > mr.width - 20 || sy > mr.height - 20) continue;
    HM.pick = 0; over(mc, mr.left + sx, mr.top + sy);
    const c3 = shown(); if (c3 && c3.querySelector('.hm-row')){ refMap = c3.querySelector('.hm-t').textContent; break; }
  }
  out.refMap = refMap;
  out.maptipHidden = !$('#maptip') || $('#maptip').style.display === 'none';
  document.querySelector('[data-view3d="1"]').click(); await wait(2500);
  // in sight with no entry of their own
  const own = el => { const h = hmEntry(el); return !!(h && !h.own); };
  const seen = [...document.querySelectorAll('header button, header input, #vbar button, #v3tools button, #viewsw button, .ptab, #wstatus span[title]')]
    .filter(el => el.offsetParent && !own(el));
  const name = el => el.id ? '#' + el.id : el.dataset.v3 ? 'v3:' + el.dataset.v3 : el.dataset.ptab ? 'tab:' + el.dataset.ptab : el.dataset.view ? 'view:' + el.dataset.view
    : (Object.keys(el.dataset)[0] ? `[data-${Object.keys(el.dataset)[0]}]` : '') + (el.textContent || el.placeholder || el.title || el.tagName).trim().slice(0, 24);
  out.missing = seen.map(name);
  // every other page: what's in sight there
  for (const v of ['browse', 'createv', 'library', 'chars', 'dialog', 'scripts', 'rules', 'mymod', 'health', 'plugins']){
    showView(v); await wait(1800);
    const miss = [...document.querySelectorAll('.view.on button, .view.on input, .view.on select, .view.on textarea')].filter(el => el.offsetParent && !own(el));
    for (const n of new Set(miss.map(name))) out.missing.push(v + ' ' + n);
  }
  showView('world'); await wait(1500);
  // Esc ends it
  document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true}));
  await wait(100);
  out.off = !HM.on && !shown();
  return JSON.stringify(out);
})()
