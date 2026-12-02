// Landing each piece on its own, leaning with the ground, the ▲▼ arrows, and Scatter's Not on each other (2026-12-02):
// three things lifted and moved, then landed, each sit on the ground under itself; with Lean on, one on a slope leans;
// a group about to be placed gets each piece's own drop; three ▲ clicks move a thing 3 units as one Undo, which puts it
// back; a scatter stroke with Not on each other has no two footprints overlapping. Outdoors, in 3D.
(async () => {
  const out = {}, wait = ms => new Promise(r => setTimeout(r, ms));
  const until = async (f, ms = 60000) => { const t = Date.now(); while (Date.now() - t < ms){ const v = f(); if (v) return v; await wait(100); } return null; };
  const errs = []; window.addEventListener('error', e => errs.push(String(e.message)));
  if (!V3.on) await v3Enable(true);
  await until(() => V3.objs && V3.objs.size > 30 && Object.values(V3.lands).some(l => l.mesh), 90000);
  await wait(3000);
  const T = THREE;
  const cands = [...V3.objs.values()].filter(o => o.r && !o.r.arch && ['STAT', 'MISC', 'CONT', 'ACTI'].includes(o.r.type) && o.g.children.length);
  const pick = cands.filter(o => { const b = new T.Box3().setFromObject(o.g); return b.max.x - b.min.x < 300 && b.max.y - b.min.y < 300; }).slice(0, 3);
  out.found = pick.length === 3;
  const ground = g => { const b = new T.Box3().setFromObject(g), c = b.getCenter(new T.Vector3()); const z = v3GroundAt(c.x + V3.origin[0], c.y + V3.origin[1]); return z == null ? null : [b.min.z + V3.origin[2], z]; };
  if (pick.length === 3){
    const members = pick.map(o => ({o}));
    // lifted 400 and slid 600 east, then landed: each on the ground under itself (or on something there)
    for (const m of members){ m.o.g.position.z += 400; m.o.g.position.x += 600; m.o.g.updateMatrixWorld(true); }
    V3.lean = false;
    v3LandEach(members);
    const gaps = members.map(m => { const g = ground(m.o.g); return g ? g[0] - g[1] : null; });
    out.gaps = gaps;
    out.eachLanded = gaps.every(d => d != null && d > -40 && d < 260);     // (on the ground, or on a rock or such there)
    out.notTogether = new Set(members.map(m => Math.round(m.o.g.position.z))).size > 1 || gaps.every(d => Math.abs(d) < 3);
    // Lean with the ground: lifted again, landed with leaning: upright where flat, tilted where it slopes
    for (const m of members){ m.o.g.position.z += 400; m.o.g.updateMatrixWorld(true); }
    V3.lean = true;
    v3LandEach(members);
    const tl = a => Math.abs(((a + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI);
    out.tilts = members.map(m => Math.round(Math.max(tl(m.o.g.rotation.x), tl(m.o.g.rotation.y)) * 180 / Math.PI));
    out.leanOK = out.tilts.every(t => t <= 35);
    V3.lean = false;
    for (const m of members) v3Place(m.o.g, m.o.r);           // (back where they're saved: nothing was committed)
    // a group about to be placed: its pieces each get their own drop
    let items = null;
    try { items = (await post('/api/group/copy', {refs: pick.map(o => ({cell: o.ck, ref: o.r.k}))})).items; } catch (e){ out.copyErr = e.message; }
    if (items){
      W.groupPlace = {items, label: 'test', yaw: 0}; v3GhostGroup(items);
      await until(() => V3.ghost && V3.ghost.ready, 20000);
      const c = pick[0].g.position;
      V3.ghost.g.position.set(c.x + 900, c.y, c.z + 500); V3.ghost.g.rotation.set(0, 0, 0); V3.ghost.g.updateMatrixWorld(true);
      const landed = v3LandItems(items);
      out.groupItems = landed.length === items.length && landed.every(it => isFinite(it.dz));
      out.groupDropped = landed.some((it, i) => Math.abs((it.dz || 0) - (items[i].dz || 0)) > 50);
      V3.scene.remove(V3.ghost.g); V3.ghost = null; W.groupPlace = null;
    }
  }
  // the arrows: three ▲ on X, one Undo
  const r0 = pick[0] && pick[0].r;
  if (r0){
    selectRef(pick[0].ck, r0.k);
    const up = await until(() => document.querySelector('[data-sfstep="s-x"][data-sfdir="1"]'), 10000);
    out.arrows = !!up && !!document.querySelector('[data-sfstep="s-s"]');
    const d0 = ((await api('/api/status')).project || {}).undo_depth || 0, x0 = parseFloat($('#s-x').value), p00 = r0.p[0];
    for (let i = 0; i < 3; i++){ up.dispatchEvent(new PointerEvent('pointerdown', {button: 0, bubbles: true})); document.dispatchEvent(new PointerEvent('pointerup', {bubbles: true})); await wait(80); }
    await wait(1500);
    const s1 = (await api('/api/status')).project || {};
    const r1 = findRef(pick[0].ck, r0.k);
    out.stepped = r1 && Math.abs(r1.p[0] - (x0 + 3)) < 0.06;
    out.oneUndo = (s1.undo_depth || 0) === d0 + 1;
    await doUndo(); await wait(1500);
    const r2 = findRef(pick[0].ck, r0.k);
    out.undone = r2 && Math.abs(r2.p[0] - p00) < 0.01;
    out.undoDbg = [p00, x0, r1 && r1.p[0], r2 && r2.p[0], d0, s1.undo_depth];
    // (left with nothing selected, for the tests after it in the same page)
    W.sel = null; W.multi.clear(); renderWside(); drawMap(); v3Refresh();
  }
  // Not on each other: a stroke of ferns 150 wide, none inside another
  const keepItems = window.v3ScatterItems, keepLand = V3.land, keepStroke = V3.stroke;
  try {
    window.v3ScatterItems = () => [{id: 'flora_bc_fern_01', n: 1, smin: 1, smax: 1, size: [150, 150, 80], sink: 0, zmin: 0}];
    const at = [V3.pos.x + V3.origin[0], V3.pos.y + V3.origin[1]];
    const run = apart => {
      V3.land = Object.assign({}, keepLand || {}, {tool: 'scatter', size: 700, scatThick: 10, scatSet: '__test', scatApart: apart});
      V3.stroke = {cells: new Map(), scatter: true, grass: false, circles: [], add: [], gone: new Map(), near: [], last: 0};
      for (let i = 0; i < 12; i++) v3ScatterDab(at, false);
      const A = V3.stroke.add; let bad = 0;
      for (let i = 0; i < A.length; i++) for (let j = i + 1; j < A.length; j++) if (Math.hypot(A[i].x - A[j].x, A[i].y - A[j].y) < 150 * 0.8) bad++;
      return [A.length, bad];
    };
    out.apartOn = run(true); out.apartOff = run(false);
    out.apart = out.apartOn[0] > 5 && out.apartOn[1] === 0 && out.apartOff[1] > 0;
  } catch (e){ out.apartErr = e.message; }
  window.v3ScatterItems = keepItems; V3.land = keepLand; V3.stroke = keepStroke;
  if (V3.scatDots){ V3.scene.remove(V3.scatDots); V3.scatDots = null; }
  // the What's this? pointer: none
  if (typeof hmSet === 'function'){ hmSet(true); await wait(200); out.noHelpCursor = getComputedStyle(document.querySelector('button')).cursor !== 'help'; hmSet(false); }
  else out.noHelpCursor = true;
  out.errors = errs;
  return JSON.stringify(out);
})()
