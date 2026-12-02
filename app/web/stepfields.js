// ---------- ▲▼ arrows in the Selected panel's number boxes: X, Y, Height, the turn, the tilts, the scale ----------
// A click steps the number (1 unit, 1°, 0.01 of scale; Shift ten times as much, Ctrl a tenth), and holding repeats;
// ↑ and ↓ in the box do the same. The thing moves as you click, and a run of clicks is saved as one Undo a moment
// after the last one. Long numbers are cut off at the box's edge; widen the panel to see more of them.
const SF_FIELDS = {'s-x': ['x', 1], 's-y': ['y', 1], 's-z': ['z', 1], 's-r': ['turn', 1], 's-tx': ['tiltx', 1], 's-ty': ['tilty', 1], 's-s': ['scale', 0.01]};
const SF = {t: 0, hold: 0, rep: 0};

(function(){
  const st = document.createElement('style');
  st.textContent = `.sfw{position:relative}.sfw .inp{padding-right:18px;text-overflow:clip}
    .sfb{position:absolute;right:1px;top:1px;bottom:1px;width:15px;display:flex;flex-direction:column;border-left:1px solid var(--line2)}
    .sfb button{flex:1;min-height:0;padding:0;border:0;background:var(--panel2);color:var(--muted);font-size:8px;line-height:1;cursor:pointer}
    .sfb button:hover{color:var(--text);background:var(--line2)}.sfb button:first-child{border-bottom:1px solid var(--line2);border-top-right-radius:5px}
    .sfb button:last-child{border-bottom-right-radius:5px}`;
  document.head.appendChild(st);
})();

// the arrows round each of the boxes, once each time the panel is drawn
function sfAttach(){
  for (const id of Object.keys(SF_FIELDS)){
    const inp = document.getElementById(id);
    if (!inp || inp.parentElement.classList.contains('sfw')) continue;
    const w = document.createElement('div'); w.className = 'sfw';
    inp.parentElement.insertBefore(w, inp); w.appendChild(inp);
    const b = document.createElement('div'); b.className = 'sfb';
    b.innerHTML = `<button type="button" data-sfstep="${id}" data-sfdir="1" tabindex="-1" title="Up (Shift: ×10, Ctrl: ÷10; hold to repeat)">▲</button><button type="button" data-sfstep="${id}" data-sfdir="-1" tabindex="-1" title="Down (Shift: ×10, Ctrl: ÷10; hold to repeat)">▼</button>`;
    w.appendChild(b);
    inp.addEventListener('keydown', e => {
      if (e.key !== 'ArrowUp' && e.key !== 'ArrowDown') return;
      e.preventDefault(); e.stopPropagation();
      sfStep(id, e.key === 'ArrowUp' ? 1 : -1, e);
    });
  }
}
function sfStep(id, dir, e){
  const inp = document.getElementById(id); if (!inp) return;
  const [what, base] = SF_FIELDS[id], k = e && e.shiftKey ? 10 : e && (e.ctrlKey || e.metaKey) ? 0.1 : 1;
  const step = base * k, dp = Math.max(0, -Math.floor(Math.log10(step) + 1e-9));
  let v = parseFloat(inp.value);
  if (isNaN(v)) v = 0;
  // (a step from where it is, not snapped to whole steps: 123.4 goes to 124.4)
  v = +(v + dir * step).toFixed(Math.max(dp, 2));
  if (what === 'scale') v = Math.max(0.01, Math.min(10, v));
  inp.value = what === 'scale' || dp ? v.toFixed(Math.max(dp, what === 'scale' ? 2 : 1)) : String(Math.round(v));
  const now = sfPreview();
  if (!now) return;
  // (saved for the thing stepped, even if another is selected before the clicks' pause is over)
  if (SF.for && SF.for.k !== now.k) sfSave();
  SF.for = now;
  clearTimeout(SF.t);
  SF.t = setTimeout(sfSave, 600);
}
async function sfSave(){
  clearTimeout(SF.t);
  const f = SF.for; SF.for = null;
  if (!f || !await needProject()) return;
  await refAction('/api/ref/move', {cell: f.cell, ref: f.k, p: f.p, s: f.s}, f.cell, f.k, 'Updated ' + f.name);
}
// (as the numbers change: the thing shown there at once, on the map and in 3D; saved once the clicks stop)
function sfPreview(){
  const r = W.sel && findRef(W.sel.cell, W.sel.k); if (!r) return;
  const num = id => { const e = document.getElementById(id); return e ? parseFloat(e.value) : NaN; };
  const p = [num('s-x'), num('s-y'), num('s-z'), num('s-tx') * Math.PI / 180, num('s-ty') * Math.PI / 180, num('s-r') * Math.PI / 180], s = num('s-s');
  if (p.some(isNaN) || isNaN(s)) return null;
  r.p = p; r.s = s;
  if (typeof drawMap === 'function') drawMap();
  if (V3.on && typeof v3Refresh === 'function') v3Refresh();
  return {cell: W.sel.cell, k: W.sel.k, p: p.slice(), s, name: r.name || r.id};
}
document.addEventListener('pointerdown', e => {
  const b = e.target.closest && e.target.closest('[data-sfstep]'); if (!b || e.button !== 0) return;
  e.preventDefault();
  const id = b.dataset.sfstep, dir = +b.dataset.sfdir, mods = {shiftKey: e.shiftKey, ctrlKey: e.ctrlKey, metaKey: e.metaKey};
  sfStep(id, dir, mods);
  clearTimeout(SF.hold); clearInterval(SF.rep);
  SF.hold = setTimeout(() => { SF.rep = setInterval(() => sfStep(id, dir, mods), 60); }, 400);
  const stop = () => { clearTimeout(SF.hold); clearInterval(SF.rep); document.removeEventListener('pointerup', stop); document.removeEventListener('pointercancel', stop); };
  document.addEventListener('pointerup', stop); document.addEventListener('pointercancel', stop);
}, true);
