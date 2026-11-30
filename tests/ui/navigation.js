// Getting about in 3D (a tester's asks, 2026-11-29): from an interior to an outdoor cell picked in the Cells list,
// no 3D frame drawn at the interior's coordinates (they lie near cell 0, 0: it flashed up first); the compass turns
// with the view and a click faces north; the minimap's lock keeps the view still on a click, and unlocked a click goes.
(async () => {
  const out = {}, wait = ms => new Promise(r => setTimeout(r, ms));
  const until = async (f, ms = 60000) => { const t = Date.now(); while (Date.now() - t < ms){ const v = f(); if (v) return v; await wait(100); } return null; };
  const errs = []; window.addEventListener('error', e => errs.push(String(e.message)));
  if (!V3.on) await v3Enable(true);
  // ---- leaving an interior through the Cells list
  await worldOpen("balmora, caius cosades' house");
  await until(() => W.info && W.info.interior && V3.homeFor === W.key); await wait(2500);
  const m = await api('/api/cellmap?key=' + encodeURIComponent('#-3,-2'));
  const R = V3.renderer, bad = [];
  let drawn = 0, f0 = R.info.render.frame, stop = false;
  const watch = () => {
    if (stop) return;
    const f = R.info.render.frame;
    if (f !== f0){
      f0 = f; drawn++;
      const x = V3.origin[0] + V3.pos.x, y = V3.origin[1] + V3.pos.y;
      if (W.ext && (Math.floor(x / 8192) !== -3 || Math.floor(y / 8192) > -1)) bad.push([Math.floor(x / 8192), Math.floor(y / 8192)]);
    }
    requestAnimationFrame(watch);
  };
  requestAnimationFrame(watch);
  clOpen({i: m.i});
  await until(() => W.key === '#-3,-2' && V3.homeFor === '#-3,-2'); await wait(1500);
  stop = true;
  out.arrived = W.key === '#-3,-2' && V3.homeFor === '#-3,-2';
  out.drawn = drawn; out.offCell = bad.slice(0, 5); out.offCount = bad.length;
  // ---- the compass
  const c = await until(() => $('#v3compass'));
  out.compass = !!c;
  if (c){
    V3.yaw = Math.PI / 2; await wait(400);
    out.eastTurn = (c.querySelector('.v3c-ring').getAttribute('transform') || '').includes('rotate(-90');
    c.click(); await wait(300);
    out.facesNorth = Math.abs(V3.yaw) < 1e-6;
    const b = c.getBoundingClientRect(), wr = $('#v3wrap').getBoundingClientRect();
    out.compassInView = b.width > 20 && b.right <= wr.right + 1 && b.bottom <= wr.bottom + 1;
  }
  // ---- the minimap's lock
  PNL.show('world', 'minimap'); await until(() => MM.cv && MM.cv.clientWidth > 50);
  const lk = document.querySelector('.mm-lock');
  out.lockButton = !!lk;
  const clickMap = (dx, dy) => {
    const r = MM.cv.getBoundingClientRect(), x = r.left + r.width / 2 + dx, y = r.top + r.height / 2 + dy;
    MM.cv.dispatchEvent(new MouseEvent('mousedown', {clientX: x, clientY: y, button: 0, bubbles: true}));
    document.dispatchEvent(new MouseEvent('mouseup', {clientX: x, clientY: y, button: 0, bubbles: true}));
  };
  if (lk){
    if (MM.lock) lk.click();
    if (!MM.lock) lk.click();
    out.locked = MM.lock && lk.classList.contains('on');
    const p0 = V3.pos.clone(); clickMap(40, -30); await wait(300);
    out.lockedStays = V3.pos.distanceTo(p0) < 1 && MM.at && !MM.follow;
    lk.click(); out.unlocked = !MM.lock;
    const p1 = V3.pos.clone(); clickMap(40, -30); await wait(300);
    out.unlockedGoes = V3.pos.distanceTo(p1) > 100;
    try { PNL.close('world', 'minimap'); } catch (e){}
  }
  out.errors = errs;
  return JSON.stringify(out);
})()
