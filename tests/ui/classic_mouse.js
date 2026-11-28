// The Classic editor mouse: select a thing, right-drag over it, left-drag it. With no mod open nothing turns or
// moves and no "start a mod" window opens; with a mod open it turns.
(async () => {
  const out = {}, wait = ms => new Promise(r => setTimeout(r, ms));
  for (let i = 0; i < 60 && !(V3.on && V3.objs && V3.objs.size); i++) await wait(500);
  out.v3 = V3.on; out.objs = V3.objs.size; out.project = !!(S.summary && S.summary.project);
  cfMouseSet ? cfMouseSet('classic') : null;
  try { localStorage.setItem('ws-mouse', 'classic'); } catch (e){}
  CF.mouse = 'classic';
  out.mouse = cfMouse();
  const el = V3.renderer.domElement, rc = el.getBoundingClientRect();
  // the thing nearest the middle of the view that a pick finds
  let hit = null, at = null;
  for (let dy = -150; dy <= 150 && !hit; dy += 30) for (let dx = -300; dx <= 300 && !hit; dx += 30){
    const e = {clientX: rc.x + rc.width / 2 + dx, clientY: rc.y + rc.height / 2 + dy};
    const h = v3Pick(e, false); if (h && h.obj){ hit = h; at = e; }
  }
  out.found = !!hit;
  if (!hit) return out;
  const fire = (t, x, y, b, bs) => (t === 'mousedown' ? el : window).dispatchEvent(new MouseEvent(t, {bubbles: true, clientX: x, clientY: y, button: b, buttons: bs}));
  // select it with a click, as Show me does
  fire('mousedown', at.clientX, at.clientY, 0, 1); fire('mouseup', at.clientX, at.clientY, 0, 0); el.dispatchEvent(new MouseEvent('click', {bubbles: true, clientX: at.clientX, clientY: at.clientY, button: 0}));
  await wait(400);
  out.selected = !!W.sel;
  const modals = () => [...document.querySelectorAll('.modal, .modalbg, .mbg')].filter(m => m.offsetParent !== null).length;
  out.modalsBefore = modals();
  // right-drag over it: should look around, not turn it and ask for a mod
  const yaw0 = V3.yaw, o = W.sel && V3.objs.get(W.sel.cell + '|' + W.sel.k), rot0 = o ? o.g.rotation.z : null;
  fire('mousedown', at.clientX, at.clientY, 2, 2);
  for (let k = 1; k <= 8; k++){ fire('mousemove', at.clientX + k * 12, at.clientY, 2, 2); await wait(20); }
  fire('mouseup', at.clientX + 96, at.clientY, 2, 0);
  await wait(500);
  out.yawChanged = Math.abs(V3.yaw - yaw0) > 0.01;
  out.objTurned = o ? Math.abs(o.g.rotation.z - rot0) > 1e-4 : null;
  out.grab = !!V3.grab;
  out.modalsAfterRight = modals();
  // left-drag on it: nothing moves, a note says why (once)
  const toasts0 = document.querySelectorAll('.toast').length;
  const p0 = o ? o.g.position.clone() : null;
  fire('mousedown', at.clientX, at.clientY, 0, 1);
  for (let k = 1; k <= 8; k++){ fire('mousemove', at.clientX + k * 12, at.clientY + k * 4, 0, 1); await wait(20); }
  fire('mouseup', at.clientX + 96, at.clientY + 32, 0, 0);
  await wait(500);
  out.objMoved = o ? o.g.position.distanceTo(p0) > 0.05 : null;
  out.modalsAfterLeft = modals();
  out.toast = [...document.querySelectorAll('.toast')].map(t => t.textContent).slice(-2);
  return out;
})()
