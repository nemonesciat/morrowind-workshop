// ---------- The shelf: things to place, as a strip along the bottom of the map and the 3D view ----------
// Two ways to fill it: *For this place*, the Place panel's palette (what places like this one hold, by purpose), and
// *Everything*, every kind of thing in the game as tabs, with a search. Its tiles are the palette's own (tileHtml): a
// press makes one the brush, a drag drops it into the view. View › Shelf, or ⇲ beside the palette, opens it.
const SH_KINDS = [['ALL', 'All kinds'], ['STAT', 'Statics'], ['ACTI', 'Activators'], ['CONT', 'Containers'], ['DOOR', 'Doors'], ['LIGH', 'Lights'],
  ['MISC', 'Misc'], ['WEAP', 'Weapons'], ['ARMO', 'Armour'], ['CLOT', 'Clothing'], ['BOOK', 'Books'], ['ALCH', 'Potions'],
  ['INGR', 'Ingredients'], ['APPA', 'Apparatus'], ['LOCK', 'Lockpicks'], ['PROB', 'Probes'], ['REPA', 'Repair'],
  ['NPC_', 'People'], ['CREA', 'Creatures'], ['LEVC', 'Levelled creatures'], ['LEVI', 'Levelled items']];
const SH = (() => {
  let s = {};
  try { s = JSON.parse(localStorage.getItem('ws-shelf') || '{}') || {}; } catch (e){}
  return {open: !!s.open, mode: ['all', 'pieces', 'prefabs', 'library'].includes(s.mode) ? s.mode : 'place', kind: s.kind || 'STAT', h: Math.max(120, Math.min(480, +s.h || 240)),
          big: s.big !== false, q: '', rows: [], total: 0, seq: 0, t: 0};
})();
function shKeep(){ try { localStorage.setItem('ws-shelf', JSON.stringify({open: SH.open, mode: SH.mode, kind: SH.kind, h: SH.h, big: SH.big})); } catch (e){} }

(function(){
  const st = document.createElement('style');
  st.textContent = `#wshelf{position:absolute;left:0;right:0;bottom:0;z-index:6;background:var(--panel);border-top:1px solid var(--line2);display:flex;flex-direction:column;box-shadow:0 -4px 14px #0006}
    #wshelf .shgrip{height:6px;cursor:ns-resize;flex:none}#wshelf .shgrip:hover{background:var(--line2)}
    #wshelf .shbar{display:flex;gap:6px;align-items:center;padding:2px 8px 6px;flex:none;flex-wrap:nowrap;min-width:0}
    #wshelf .shtab{background:none;border:1px solid var(--line2);color:var(--muted);border-radius:6px;padding:3px 9px;font:inherit;font-size:12.5px;cursor:pointer}
    #wshelf .shtab.on{color:var(--text);border-color:var(--gold);background:var(--panel2)}
    #wshelf .shkinds{display:flex;gap:3px;flex-wrap:nowrap;overflow-x:auto;flex:1 1 auto;min-width:0;scrollbar-width:thin}#wshelf .shkinds button{white-space:nowrap}#wshelf .shkinds button{background:none;border:0;color:var(--muted);font:inherit;font-size:12px;padding:2px 6px;border-radius:5px;cursor:pointer}
    #wshelf .shkinds button.on{color:var(--text);background:var(--panel2)}
    #wshelf .shq{width:150px;flex:none;padding:3px 8px}#wshelf .shtab{flex:none;white-space:nowrap}
    #wshelf .shbody{flex:1;overflow-y:auto;padding:0 8px 8px}
    #wshelf .tiles.shtiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(84px,1fr));gap:4px}
    #wshelf.big .tiles.shtiles{grid-template-columns:repeat(auto-fill,minmax(108px,1fr))}
    #wshelf .shtiles .tile img.thumb{width:100%;height:auto;aspect-ratio:1}
    #wshelf .shtiles .tile span{font-size:11px}
    .mapwrap.shelfon #v3compass{bottom:calc(var(--shelfh, 190px) + 12px)}`;
  document.head.appendChild(st);
})();

function shTiles(items){ return `<div class="tiles shtiles">${items.map(it => tileHtml(it)).join('')}</div>`; }
function shRender(){
  const wrap = document.querySelector('#world .mapwrap'); if (!wrap) return;
  let el = $('#wshelf');
  wrap.classList.toggle('shelfon', SH.open);
  if (!SH.open){ if (el) el.remove(); return; }
  if (!el){ el = document.createElement('div'); el.id = 'wshelf'; wrap.appendChild(el); }
  el.style.height = SH.h + 'px'; wrap.style.setProperty('--shelfh', SH.h + 'px');
  el.classList.toggle('big', SH.big);
  const P = W.palette;
  let bar = `<button class="shtab ${SH.mode === 'place' ? 'on' : ''}" data-shmode="place" title="What places like this one hold, by purpose (the Place panel's palette)">For this place${P && P.style ? ' · ' + esc(P.style) : ''}</button>
    <button class="shtab ${SH.mode === 'all' ? 'on' : ''}" data-shmode="all" title="Every kind of thing in the game, with a search">Everything</button>
    <button class="shtab ${SH.mode === 'pieces' ? 'on' : ''}" data-shmode="pieces" title="Building pieces of a style, the ones the game's buildings use most first">Pieces</button>
    <button class="shtab ${SH.mode === 'prefabs' ? 'on' : ''}" data-shmode="prefabs" title="Groups of things you saved, placed whole">Prefabs</button>
    <button class="shtab ${SH.mode === 'library' ? 'on' : ''}" data-shmode="library" title="Your own models and sounds">Library</button>`;
  let body = '';
  if (SH.mode === 'place'){
    if (!P || !P.groups || !P.groups.length) body = `<div class="msg" style="padding:8px">${W.key ? 'Looking at places like this one…' : 'Open a place on the map first.'}</div>`;
    else {
      const g = P.groups.find(x => x.name === W.palTab) || P.groups[0];
      bar += `<div class="shkinds">${P.groups.map(x => `<button class="${x === g ? 'on' : ''}" data-shpal="${esc(x.name)}" title="${esc(x.name)} (${x.items.length})">${esc(PAL_SHORT[x.name] || x.name)}</button>`).join('')}</div>`;
      body = `<div class="tiles shtiles">${palTilesHtml(g, 400)}</div>`;
    }
  } else if (SH.mode === 'pieces'){
    const sh = SH.pieces;
    bar += `<select class="inp" id="sh-style" style="width:auto;flex:none" title="The style of the pieces">${(SH.styles || [SH.style || '']).map(x => `<option ${x === SH.style ? 'selected' : ''}>${esc(x)}</option>`).join('')}</select>`;
    if (sh && sh.kinds){
      const k = sh.kinds.find(x => x.kind === SH.pkind) || sh.kinds[0];
      bar += `<div class="shkinds">${sh.kinds.map(x => `<button class="${x === k ? 'on' : ''}" data-shpk="${esc(x.kind)}">${esc(x.label)}</button>`).join('')}</div>`;
      body = k ? shTiles(k.pieces.map(p => ({id: p.id, name: p.id, type: p.tag}))) : '<div class="msg" style="padding:8px">No pieces in this style.</div>';
    } else body = `<div class="msg" style="padding:8px">${SH.loading ? 'Reading the pieces…' : esc(SH.piecesMsg || 'No pieces for this style.')}</div>`;
  } else if (SH.mode === 'prefabs'){
    const L = W.prefabs || [];
    body = L.length ? `<div class="tiles shtiles">${L.map((p, n) => `<div class="tile" data-shpf="${n}" title="${esc(p.name)}: ${p.items.length} objects. Click, then click where it goes">${typeof prefabPlan === 'function' ? prefabPlan(p.items) : ''}<span>${esc(p.name)}</span></div>`).join('')}</div>`
      : '<div class="msg" style="padding:8px">No prefabs yet: select a few things (Shift+click) and use Save as a prefab in Selected.</div>';
  } else if (SH.mode === 'library'){
    const L = SH.lib || [];
    body = L.length ? `<div class="tiles shtiles">${L.map(x => { const rec = x.records && Object.entries(x.records)[0];
        return `<div class="tile" data-shlib="${esc(x.id)}" title="${esc(x.name)}">${rec ? thumbImg(rec[1], rec[0]) : `<span style="font-size:30px;text-align:center">${x.type === 'sound' ? '🔊' : '📦'}</span>`}<span>${esc(x.name)}</span></div>`; }).join('')}</div>`
      : `<div class="msg" style="padding:8px">${SH.loading ? 'Reading your Library…' : 'Your Library is empty: bring in your own models and sounds on the Library page.'}</div>`;
  } else {
    bar += `<div class="shkinds">${SH_KINDS.map(([k, l]) => `<button class="${SH.kind === k ? 'on' : ''}" data-shkind="${k}">${esc(l)}</button>`).join('')}</div>
      <input class="inp shq" id="sh-q" placeholder="Search ${esc((SH_KINDS.find(k => k[0] === SH.kind) || ['', ''])[1].toLowerCase())}…" value="${esc(SH.q)}" autocomplete="off">`;
    body = SH.rows.length ? shTiles(SH.rows) + (SH.total > SH.rows.length ? `<div class="msg" style="padding:6px">The ${fmtN(SH.rows.length)} most used of ${fmtN(SH.total)}: search to find the rest.</div>` : '')
      : `<div class="msg" style="padding:8px">${SH.loading ? 'Looking…' : 'Nothing matches.'}</div>`;
  }
  bar += `<button class="btn sm" style="flex:none" data-shbig title="Bigger or smaller pictures">${SH.big ? '▫' : '▢'}</button><button class="btn sm" style="flex:none" data-shclose title="Put the shelf away">✕</button>`;
  const q = $('#sh-q'), focused = q && document.activeElement === q, pos = q ? q.selectionStart : 0;
  const scroll = el.querySelector('.shbody') ? el.querySelector('.shbody').scrollTop : 0;
  el.innerHTML = `<div class="shgrip" title="Drag to make the shelf taller or shorter"></div><div class="shbar">${bar}</div><div class="shbody">${body}</div>`;
  el.querySelector('.shbody').scrollTop = scroll;
  if (focused){ const nq = $('#sh-q'); nq.focus(); try { nq.setSelectionRange(pos, pos); } catch (e){} }
  if (typeof renderPlacing === 'function') renderPlacing();
  if (typeof v3ThumbScan === 'function') v3ThumbScan(el);
  shBind(el);
}
async function shLoad(){
  const my = ++SH.seq; SH.loading = true;
  let r;
  const types = SH.kind === 'ALL' ? SH_KINDS.filter(k => k[0] !== 'ALL').map(k => k[0]).join(',') : SH.kind;
  try { r = await api('/api/search?' + new URLSearchParams({q: SH.q, types, limit: 240, sort: SH.q ? '' : 'uses'})); }
  catch (e){ r = {rows: [], total: 0}; }
  if (my !== SH.seq) return;
  SH.loading = false;
  SH.rows = (r.rows || []).filter(x => !x.deleted).map(x => ({id: x.id, name: x.name, type: x.type}));
  SH.total = r.total || SH.rows.length;
  shRender();
}
// the other sources: a style's pieces (the workbench's shelf), your prefabs, your Library
async function shPieces(){
  SH.loading = true;
  try {
    if (!SH.styles){
      const st = (await api('/api/build/modules')).styles || {};
      SH.styles = Object.keys(st).sort();
      SH.style = SH.style || (W.palette && W.palette.style && SH.styles.find(x => x.toLowerCase() === W.palette.style.toLowerCase())) || SH.styles[0];
    }
    if (SH.style && (!SH.pieces || SH.pieces.style !== SH.style)) SH.pieces = await api('/api/bench/shelf?style=' + encodeURIComponent(SH.style));
    SH.piecesMsg = '';
  } catch (e){
    SH.pieces = null; SH.styles = null; SH.piecesMsg = e.message;
    // (the game's buildings still being learnt, once after installing: looked at again in a while)
    if (/still learning/i.test(e.message || '')){ clearTimeout(SH.pt); SH.pt = setTimeout(() => { if (SH.open && SH.mode === 'pieces') shPieces(); }, 15000); }
  }
  SH.loading = false; shRender();
}
async function shLibrary(){
  SH.loading = true;
  try { SH.lib = (await api('/api/library')).items.filter(x => x.ok && (x.type === 'model' || x.type === 'sound')); } catch (e){ SH.lib = []; }
  SH.loading = false; shRender();
}
async function shPrefabs(){ if (!W.prefabs){ try { W.prefabs = await api('/api/prefabs'); } catch (e){ W.prefabs = []; } } shRender(); }
function shSource(){
  if (SH.mode === 'all' && !SH.rows.length) shLoad();
  else if (SH.mode === 'pieces' && !SH.pieces) shPieces();
  else if (SH.mode === 'library' && !SH.lib) shLibrary();
  else if (SH.mode === 'prefabs') shPrefabs();
}
// (the Place panel's search, Enter: its words on the shelf, every kind)
function shSearch(q){ SH.open = true; SH.mode = 'all'; SH.kind = 'ALL'; SH.q = q || ''; SH.rows = []; shKeep(); shLoad(); shRender(); }
function shBind(el){
  el.querySelectorAll('[data-shmode]').forEach(b => b.onclick = () => { SH.mode = b.dataset.shmode; shKeep(); shSource(); shRender(); });
  const sty = el.querySelector('#sh-style'); if (sty) sty.onchange = () => { SH.style = sty.value; SH.pieces = null; SH.pkind = null; shPieces(); };
  el.querySelectorAll('[data-shpk]').forEach(b => b.onclick = () => { SH.pkind = b.dataset.shpk; shRender(); });
  el.querySelectorAll('[data-shpf]').forEach(t => t.onclick = () => { const p = (W.prefabs || [])[+t.dataset.shpf]; if (p) startGroupPlace(p.items, p.name); });
  el.querySelectorAll('[data-shlib]').forEach(t => t.onclick = async () => {
    if (!await needProject()) return;
    const x = (SH.lib || []).find(i => i.id === t.dataset.shlib); if (!x) return;
    try { const r = await post('/api/library/record', {id: x.id, kind: x.kind}); setMode('place', {id: r.id, name: x.name, type: r.type}); }
    catch (e){ toast(e.message, true); }
  });
  el.querySelectorAll('[data-shkind]').forEach(b => b.onclick = () => { SH.kind = b.dataset.shkind; SH.rows = []; shKeep(); shLoad(); shRender(); });
  el.querySelectorAll('[data-shpal]').forEach(b => b.onclick = () => { W.palTab = b.dataset.shpal; W.palN = 0; if (typeof palDraw === 'function') palDraw(); shRender(); });
  const q = $('#sh-q'); if (q) q.oninput = () => { SH.q = q.value; clearTimeout(SH.t); SH.t = setTimeout(shLoad, 250); };
  const bb = el.querySelector('[data-shbig]'); if (bb) bb.onclick = () => { SH.big = !SH.big; shKeep(); shRender(); };
  const c = el.querySelector('[data-shclose]'); if (c) c.onclick = () => shToggle(false);
  const g = el.querySelector('.shgrip');
  if (g) g.onpointerdown = e => {
    e.preventDefault(); const y0 = e.clientY, h0 = SH.h;
    const mv = ev => { SH.h = Math.max(120, Math.min(Math.round(innerHeight * 0.6), h0 + (y0 - ev.clientY))); el.style.height = SH.h + 'px'; el.parentElement.style.setProperty('--shelfh', SH.h + 'px'); };
    const up = () => { document.removeEventListener('pointermove', mv); document.removeEventListener('pointerup', up); shKeep(); };
    document.addEventListener('pointermove', mv); document.addEventListener('pointerup', up);
  };
}
function shToggle(on){
  SH.open = on === undefined ? !SH.open : !!on; shKeep();
  if (SH.open) shSource();
  shRender();
  return true;
}
// (the palette changing, a new place opened: the shelf's For this place follows it)
const shPalDraw = typeof palDraw === 'function' ? palDraw : null;
if (shPalDraw){ palDraw = function(){ shPalDraw(); if (SH.open && SH.mode === 'place') shRender(); }; }
document.addEventListener('click', e => { if (e.target.closest && e.target.closest('[data-shelfopen]')) shToggle(true); });
if (SH.open) setTimeout(() => { shSource(); shRender(); }, 1500);
if (typeof CF_ACT !== 'undefined') CF_ACT.push({id: 'shelf', label: 'The shelf: things to place, along the bottom of the view', keys: [], world: true, run: () => shToggle()});
