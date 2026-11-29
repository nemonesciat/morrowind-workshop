// Make scriptable (scriptable.js): the right-click entries for one static and for a group, the window for one of the
// game's statics (this one, every one here, every one in the game), the group window counting statics and leaving
// others out, Make turning the group into activators, and one Undo bringing them back.
(async () => {
  const out = {}, wait = ms => new Promise(r => setTimeout(r, ms));
  const ck = W.key, cell = W.cells[ck];
  const live = cell.refs.filter(r => !r.gone && r.p);
  const statics = live.filter(r => r.type === 'STAT');
  const other = live.find(r => r.type && r.type !== 'STAT');
  out.found = statics.length >= 3 && !!other;
  if (!out.found) return JSON.stringify(out);
  const r = statics[0];
  // (the menu's entries as it was given them: groups fold them into lists beside it)
  const menuText = (hit, ev) => {
    const orig = window.cmMenu; let got = [];
    window.cmMenu = (pt, items, o) => { got = items; return orig(pt, items, o); };
    try { cfMenuAt(ev, hit, null, null, {}); } finally { window.cmMenu = orig; }
    if (cfMenuOpen) cfMenuOpen.remove();
    return got.filter(x => x && x.label).map(x => x.label).join(' | ');
  };
  const ev = {clientX: 300, clientY: 300, shiftKey: false, preventDefault(){}, stopPropagation(){}};
  // right-click entries
  W.multi.clear(); selectRef(ck, r.k, true); await wait(300);
  out.menuOne = menuText([ck, r], ev).includes('Make scriptable');
  // the window for one
  msOpen({cell: ck, ref: r});
  for (let i = 0; i < 40 && !document.getElementById('ms-box'); i++) await wait(250);
  const box = () => document.getElementById('ms-box');
  out.oneBox = !!box();
  out.oneChoices = box() ? box().querySelectorAll('[name=ms-where]').length : 0;
  out.oneScript = !!(box() && box().querySelector('#ms-script'));
  if (box()) box().querySelector('#ms-no').click();
  await wait(200);
  out.closed = !box();
  // a group: three statics and one other thing
  const pick = [...statics.slice(0, 3), other];
  W.multi.clear(); for (const x of pick) W.multi.set(mkey(ck, x.k), {cell: ck, k: x.k});
  W.sel = {cell: ck, k: pick[0].k};
  out.menuGroup = menuText([ck, pick[0]], ev).includes('Make the statics scriptable');
  msOpen({group: true, cell: ck});
  for (let i = 0; i < 40 && !document.getElementById('ms-box'); i++) await wait(250);
  out.groupText = box() ? box().textContent.replace(/\s+/g, ' ') : '';
  out.groupCounts = /The selected things: 3 statics/.test(out.groupText) && /1 other thing/.test(out.groupText);
  // a script written for them: gone once a quest reaches a stage
  if (box()){
    const how = box().querySelector('#ms-how'); how.value = 'gone'; how.onchange();
    out.writeShown = box().querySelector('.ms-write').style.display === 'flex';
    box().querySelector('#ms-quest').value = 'A1_1_FindSpymaster'; box().querySelector('#ms-stage').value = '10';
    box().querySelector('#ms-ok').click();
  }
  for (let i = 0; i < 40 && box(); i++) await wait(250);
  await wait(800);
  const now = id => W.cells[ck].refs.find(x => x.k === id);
  out.made = statics.slice(0, 3).every(x => now(x.k) && now(x.k).type === 'ACTI') && now(other.k).type === other.type;
  // one Undo
  out.said = TOASTS.slice(-2).map(t => t.msg);
  out.wrote = out.said.some(m => /go once A1_1_FindSpymaster reaches 10/.test(m));
  try { await post('/api/undo', {}); } catch (e){ out.undoErr = e.message; }
  await worldReloadCell(ck); await wait(500);
  out.undone = statics.slice(0, 3).every(x => now(x.k) && now(x.k).type === 'STAT');
  W.multi.clear(); W.sel = null; renderWside(); drawMap();          // (left as found: the tests after this one)
  return JSON.stringify(out);
})()
