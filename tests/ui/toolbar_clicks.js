// Presses every tool and menu on the bar over the map and 3D view, one at a time, and checks what each click did:
// menus open one at a time, Esc and a click outside close them, the steps and toggles change. Returns {bad, log}.
(async () => {
  const wait = ms => new Promise(r => setTimeout(r, ms)), log = [], bad = [];
  const okk = 0; const ok = (what, cond) => { log.push((cond ? 'ok   ' : 'FAIL ') + what); if (!cond) bad.push(what); };
  const hit = el => { if (!el || (!el.offsetParent && getComputedStyle(el).position !== 'fixed')) return false; const r = el.getBoundingClientRect(); if (r.width < 2) return false;
    const t = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!t && (t === el || el.contains(t) || t.contains(el)); };
  const press = async (el, ms = 350) => { const r = el.getBoundingClientRect(), o = {bubbles: true, clientX: r.left + r.width / 2, clientY: r.top + r.height / 2};
    el.dispatchEvent(new MouseEvent('mousedown', o)); el.dispatchEvent(new MouseEvent('mouseup', o)); el.dispatchEvent(new MouseEvent('click', o)); await wait(ms); };
  const q = s => document.querySelector(s), open = () => [...document.querySelectorAll('#v3tools .v3viewmenu')].filter(m => m.style.display === 'block');
  // (no windows over the view left from another check: the Classic mouse check opens the Health check over it)
  if (typeof VW !== 'undefined') for (const v of Object.keys(VW.wins)) vwClose(v);
  try { localStorage.removeItem("ws-mouse"); } catch (e){} CF.mouse = ""; TB.float = false; TB.words = true; tbApply(); v3Tools(); await wait(400);
  const out = [...document.querySelectorAll('#v3tools .tb-over')].map(b => b.dataset.v3);
  ok('nothing under ⋯ (' + innerWidth + ' wide, ' + (W.ext ? 'outdoors' : 'indoors') + ')' + (out.length ? ': ' + out : ''), out.length === 0);
  for (const k of ['translate', 'rotate', 'tilt', 'scale', 'pivotmenu', 'space', 'pieces', 'rest', 'floor', 'physics', 'makemenu', 'light', 'view', 'show', 'lock'])
    ok('on the bar: ' + k, hit(q(`[data-v3="${k}"]`)));
  // View: open, every control there, clicks that keep it open
  await press(q('[data-v3="view"]'));
  ok('View opens', open().length === 1 && hit(open()[0]));
  const vp = open()[0];
  for (const s of ['[data-k="top"]', '[data-k="nw"]', '[data-k="free"]', '[data-v3="home"]', '#v3flat', '#v3fov', '[data-v3v="wire"]', '[data-v3l]', '[data-v3v="grid"]', '[data-v3="help"]'].concat(W.ext ? ['[data-v3v="sky"]', '[data-v3v="fog"]', '[data-v3v="ground"]', '[data-v3v="water"]', '[data-v3v="cells"]', '#v3dist'] : []))
    { const el = vp.querySelector(s); if (el) el.scrollIntoView({block: 'nearest'}); ok('View shows ' + s, hit(el)); }
  await press(open()[0].querySelector('[data-k="top"]'));
  ok('Top camera, View stays open', V3.camSnap === 'top' && open().length === 1);
  await press(open()[0].querySelector('[data-k="free"]'));
  if (W.ext){ const sky0 = V3.view.sky !== false; await press(open()[0].querySelector('[data-v3v="sky"]'));
    ok('Sky toggles, View stays open', (V3.view.sky !== false) !== sky0 && open().length === 1);
    await press(open()[0].querySelector('[data-v3v="sky"]')); }
  const g0 = !!V3.view.grid; await press(open()[0].querySelector('[data-v3v="grid"]'), 450);
  ok('Grid ticks and Through walls comes on with it', !!V3.view.grid !== g0 && open().length === 1 && !open()[0].querySelector('[data-v3v="gridThrough"]').disabled === !!V3.view.grid);
  await press(open()[0].querySelector('[data-v3v="grid"]'), 450);
  const fov = open()[0].querySelector('#v3fov'); fov.value = 90; fov.dispatchEvent(new Event('input', {bubbles: true})); await wait(150);
  ok('Field of view slider works', V3.fov === 90); fov.value = 60; fov.dispatchEvent(new Event('input', {bubbles: true}));
  // another button with View open: View closes and the button works
  await press(q('[data-v3="rotate"]'));
  ok('Turn pressed with View open: View closes, Turn is on', open().length === 0 && V3.mode === 'rotate');
  await press(q('[data-v3="translate"]'));
  ok('Move back on', V3.mode === 'translate');
  // Make: open, a row runs it and closes the menu
  await press(q('[data-v3="makemenu"]'));
  ok('Make opens', open().length === 1 && hit(open()[0]));
  for (const k of ['create', 'style', 'quests', W.ext ? 'land' : 'extend']) ok('Make shows ' + k, hit(open()[0].querySelector(`[data-v3="${k}"]`)));
  const qm0 = typeof QM !== 'undefined' && !!QM.dock;
  await press(open()[0].querySelector('[data-v3="quests"]'), 900);
  // (on a first start the quests are still being read: the maker opens once they are, so up to 8 s)
  for (let t = 0; t < 32 && !(typeof QM !== 'undefined' && !!QM.dock !== qm0); t++) await wait(250);
  ok('Make › Quests opens the quest maker and closes the menu', open().length === 0 && typeof QM !== 'undefined' && !!QM.dock !== qm0);
  await press(q('[data-v3="makemenu"]')); await press(open()[0].querySelector('[data-v3="quests"]'), 900);
  ok('Make › Quests again closes it', typeof QM !== 'undefined' && !!QM.dock === qm0);
  // one menu at a time; outside click and Esc close
  await press(q('[data-v3="view"]')); await press(q('[data-v3="makemenu"]'));
  ok('Make with View open: only Make is open', open().length === 1 && open()[0].classList.contains('v3make'));
  await press(q('#v3wrap canvas') || q('#v3wrap'));
  ok('a click on the view closes the menu', open().length === 0);
  await press(q('[data-v3="view"]')); document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true})); await wait(300);
  ok('Esc closes the menu', open().length === 0);
  await press(q('[data-v3="pivotmenu"]'));
  ok('Pivot opens with its choices', open().length === 1 && [...open()[0].querySelectorAll('input')].every(hit));
  await press(q('[data-v3="pivotmenu"]'));
  ok('Pivot closes again', open().length === 0);
  // the steps and toggles on the bar
  const gs = q('[data-q="grid"]'); gs.value = '64'; gs.dispatchEvent(new Event('change', {bubbles: true})); await wait(300);
  ok('Move steps set to 64', V3.grid === 64);
  q('[data-q="grid"]').value = '0'; q('[data-q="grid"]').dispatchEvent(new Event('change', {bubbles: true})); await wait(300);
  const p0 = !!V3.pieces; await press(q('[data-v3="pieces"]')); ok('Pieces toggles', !!V3.pieces !== p0); await press(q('[data-v3="pieces"]'));
  const l0 = v3LightMode(); await press(q('[data-v3="light"]')); ok('Game light toggles', v3LightMode() !== l0); await press(q('[data-v3="light"]'));
  const k0 = !!W.lockArch; await press(q('[data-v3="lock"]')); ok('Lock walls toggles', !!W.lockArch !== k0); await press(q('[data-v3="lock"]'));
  return JSON.stringify({bad, log});
})()
