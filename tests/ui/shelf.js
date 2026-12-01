// The shelf (shelf.js): opened from ⇲ beside the palette, For this place shows the palette's tiles, Everything shows a
// kind's things and searches them, a pressed tile is the brush, and it closes again.
(async () => {
  const out = {}, wait = ms => new Promise(r => setTimeout(r, ms));
  const until = async (f, ms = 60000) => { const t = Date.now(); while (Date.now() - t < ms){ const v = f(); if (v) return v; await wait(100); } return null; };
  const errs = []; window.addEventListener('error', e => errs.push(String(e.message)));
  shToggle(false);
  await until(() => W.palette && W.palette.groups && W.palette.groups.length, 90000);
  if (typeof renderWside === 'function') renderWside();
  const btn = await until(() => document.querySelector('[data-shelfopen]'), 10000);
  out.button = !!btn;
  if (btn) btn.click(); else shToggle(true);
  const el = await until(() => $('#wshelf'));
  out.opened = !!el;
  document.querySelector('[data-shmode="place"]').click();
  out.placeTiles = !!(await until(() => document.querySelectorAll('#wshelf .tile').length > 3, 10000));
  document.querySelector('[data-shmode="all"]').click();
  await wait(200);
  document.querySelector('[data-shkind="LIGH"]').click();
  out.lights = !!(await until(() => SH.rows.length > 10 && SH.rows.every(r => r.type === 'LIGH'), 20000));
  const q = $('#sh-q'); q.value = 'candle'; q.oninput();
  out.searched = !!(await until(() => SH.rows.length && SH.rows.every(r => (r.id + ' ' + r.name).toLowerCase().includes('candle')), 20000));
  const t = await until(() => document.querySelector('#wshelf .tile'));
  if (t) t.dispatchEvent(new PointerEvent('pointerdown', {button: 0, bubbles: true}));
  await wait(400);
  out.brush = W.mode === 'place' && t && W.placeId === t.dataset.pid;
  const r = el.getBoundingClientRect(), v = document.querySelector('#world .mapwrap').getBoundingClientRect();
  out.fits = r.bottom <= v.bottom + 1 && r.left >= v.left - 1 && r.right <= v.right + 1;
  setMode(null);
  // the other sources: a style's pieces, prefabs, the Library; every kind at once
  document.querySelector('[data-shmode="pieces"]').click();
  // (a fresh test Workshop may still be learning the game's buildings: then the shelf says so)
  out.pieces = !!(await until(() => (SH.pieces && SH.pieces.kinds && document.querySelectorAll('#wshelf .tile').length > 3) || /still learning/i.test(SH.piecesMsg || ''), 30000));
  document.querySelector('[data-shmode="prefabs"]').click();
  out.prefabs = !!(await until(() => document.querySelector('#wshelf [data-shpf], #wshelf .shbody .msg'), 10000));
  document.querySelector('[data-shmode="library"]').click();
  out.library = !!(await until(() => SH.lib && document.querySelector('#wshelf [data-shlib], #wshelf .shbody .msg'), 10000));
  // the Place panel's search, Enter: on the shelf, every kind
  const wp = $('#w-place');
  if (wp){ wp.value = 'barrel'; wp.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true})); }
  out.placeSearch = !!(await until(() => SH.mode === 'all' && SH.kind === 'ALL' && SH.q === 'barrel' && SH.rows.length && SH.rows.some(r => r.type === 'CONT'), 20000));
  if (wp) wp.value = '';
  // Go to, empty: the places been to lately; Find gaps is in Check place now
  const g = $('#w-goto');
  if (g && WP.places.length){ g.value = ''; g.blur(); g.dispatchEvent(new FocusEvent('focus')); out.recent = !!(await until(() => document.querySelector('[data-gorecent]'), 3000)); g.blur(); }
  else out.recent = true;
  out.noFindGaps = !$('#w-fixit') && !!$('#w-check');
  // the layout that showed the Places panel shows the Cells list there
  try { const ps = PNL.spaces.world.opts.presets; PNL.useLayout('world', ps['Two sides']); await wait(800); out.twoSides = PNL.isShown('world', 'cells'); PNL.useLayout('world', ps['Editor']); await wait(500); }
  catch (e){ out.twoSides = 'no PNL.apply: ' + e.message; }
  document.querySelector('[data-shclose]').click();
  out.closed = !(await until(() => $('#wshelf'), 500));
  out.errors = errs;
  return JSON.stringify(out);
})()
