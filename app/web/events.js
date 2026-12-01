// ---------- Scripts › Events (eventsheet.py): scripts made from rows, no code ----------
// Each row: a When (what starts it), any number of Only if (all, or any one), and Do steps in order, with waits.
// The rows are held here while you build them, checked as you go, and kept with Save (one Undo); the sheet writes its
// own OpenMW Lua, readable under See the script.
(function(){
  const st = document.createElement('style');
  st.textContent = `.evrow{margin:10px 0;padding:10px 12px}.evrow.off{opacity:.55}.evrow.happen{opacity:.85}
    .evhead{display:flex;gap:8px;align-items:center;margin-bottom:6px}.evname{flex:1;font-weight:600}
    .evsec{display:flex;gap:8px;align-items:flex-start;margin:4px 0;flex-wrap:wrap}
    .evlab{display:inline-block;min-width:64px;font-size:12px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;padding-top:6px}
    .evlab.when{color:var(--gold)}.evlab.if{color:var(--muted)}.evlab.do{color:var(--green, #6a6)}
    .evlist{display:flex;flex-direction:column;gap:4px;flex:1;min-width:0}.evline{display:flex;gap:6px;align-items:center;flex-wrap:wrap}
    .evnum{color:var(--faint);font-size:12px;min-width:14px}.evpick{width:auto;max-width:220px}
    .evrow .inp.evin{width:150px;display:inline-block;padding:3px 6px}.evrow .inp.evin.evnum{width:70px}.evrow .inp.evin.evtext{width:300px}
    .evrow select.inp.evin{width:auto}.evrow .inp.evpick{width:auto;max-width:230px;padding:3px 6px}.evrow .inp.evjoin{width:auto;padding:3px 6px}
    .evrow .inp.evname{width:auto}
    .evdd{position:relative;display:inline-block}.evw{color:var(--muted);font-size:13px;white-space:nowrap}
    .evsay{margin-top:6px;font-size:12.5px;border-top:1px solid var(--line);padding-top:6px}.evprob{margin-top:4px}`;
  document.head.appendChild(st);
})();
const EV = {open: false, rows: null, orig: '', cat: null, problems: {}, happens: [], counters: [], luaOk: true, checkT: 0, seq: 0};

async function evLoad(){
  const r = await api('/api/events');
  EV.rows = r.rows; EV.orig = JSON.stringify(r.rows); EV.cat = r.catalogue; EV.problems = r.problems;
  EV.happens = r.happens || []; EV.counters = r.counters || []; EV.luaOk = r.lua_ok;
}
async function evOpen(){
  if (typeof SC !== 'undefined' && SC.id && SC.text !== SC.orig && !confirm('Leave the changes to ' + SC.id + ' unsaved?')) return;
  if (typeof SC !== 'undefined') SC.id = null;
  if (typeof LU !== 'undefined'){ LU.name = null; LU.data = null; }
  EV.open = true;
  showView('scripts');
  $('#smain').innerHTML = '<div class="msg" style="padding:30px"><span class="spin"></span>Loading…</div>';
  try { await evLoad(); } catch (e){ $('#smain').innerHTML = `<div class="msg err" style="padding:30px">${esc(e.message)}</div>`; return; }
  evRender(); evMine();
}
function evMine(){
  const box = $('#s-events'); if (!box) return;
  let n = 0; try { n = (EV.rows || []).length; } catch (e){}
  box.innerHTML = `<div class="drow ${EV.open ? 'on' : ''}" data-evopen><span>📋 The event sheet</span><small>${EV.rows ? `${n} row${n === 1 ? '' : 's'}` : ''}</small></div>`;
  box.querySelector('[data-evopen]').onclick = evOpen;
}
const evDirty = () => !!EV.rows && JSON.stringify(EV.rows) !== EV.orig;
// (going to another script or scene: the sheet's edits not saved are asked about first; false: stay)
function evLeave(){
  if (EV.open && evDirty() && !confirm('Leave the event sheet with your edits not saved?')) return false;
  if (EV.open && evDirty()) EV.rows = JSON.parse(EV.orig);
  EV.open = false;
  return true;
}
let EV_N = 0;
function evNewId(){ let id; do { id = 'r' + Date.now().toString(36).slice(-4) + (EV_N++); } while (EV.rows.some(r => r.id === id)); return id; }
function evBlank(k){
  const b = EV.cat.blocks[k], a = {};
  for (const bl of b.blanks) a[bl.name] = bl.default;
  return {k, a};
}

// a block's words with its blanks as boxes
function evBlockHtml(blk, path){
  const b = EV.cat.blocks[blk.k];
  if (!b) return `<span class="prob">Unknown block ${esc(blk.k)}</span>`;
  const parts = b.says.split(/(\{\w+\})/);
  return parts.map(p => {
    const m = /^\{(\w+)\}$/.exec(p);
    if (!m) return p ? `<span class="evw">${esc(p)}</span>` : '';
    const bl = b.blanks.find(x => x.name === m[1]), v = blk.a[m[1]], id = `ev-${path}-${m[1]}`.replace(/[^\w-]/g, '_');
    const at = `data-evp="${path}" data-evb="${m[1]}" id="${id}"`;
    if (bl.choices) return `<select class="inp evin" ${at}>${bl.choices.map(c => `<option ${String(c) === String(v) ? 'selected' : ''}>${esc(c)}</option>`).join('')}</select>`;
    if (bl.kind === 'num' || bl.kind === 'hour') return `<input class="inp evin evnum" type="number" ${bl.kind === 'hour' ? 'min="0" max="23"' : 'step="any"'} value="${esc(v)}" ${at}>`;
    if (bl.kind === 'counter') return `<input class="inp evin" list="ev-counters" value="${esc(v)}" placeholder="counter" ${at}>`;
    if (bl.kind === 'text') return `<input class="inp evin evtext" value="${esc(v)}" placeholder="the message" ${at}>`;
    const search = bl.search || (bl.kind === 'cell' ? 'CELL' : '');
    return `<span class="dd evdd"><input class="inp evin" value="${esc(v)}" placeholder="${esc(bl.kind)}" autocomplete="off" data-evsearch="${esc(search)}" ${at}><span class="ddlist" id="${id}-l"></span></span>`;
  }).join('');
}
function evPick(cat, k, path){
  return `<select class="inp evpick" data-evpick="${path}" title="Pick a block">${EV.cat.order[cat].map(x => `<option value="${x}" ${x === k ? 'selected' : ''}>${esc(EV.cat.blocks[x].label)}</option>`).join('')}</select>`;
}
// a row as one sentence: what it does, read aloud
function evSentence(r){
  const words = blk => { const b = EV.cat.blocks[blk.k]; if (!b) return '?'; return (blk.not ? 'not ' : '') + b.says.replace(/\{(\w+)\}/g, (m, n) => `<b>${esc(String(blk.a[n] ?? ''))}</b>`); };
  const ifs = (r.ifs || []).map(words).join(r.join === 'or' ? ' <i>or</i> ' : ' <i>and</i> ');
  return `When ${words(r.when)}${ifs ? `, only if ${ifs}` : ''}: ${(r.dos || []).map(words).join(', then ') || '…'}${r.once ? ' <i>(once)</i>' : ''}.`;
}

function evRender(){
  const box = $('#smain'); if (!box || !EV.open || !EV.rows) return;
  const dirty = evDirty();
  let h = `<div class="wrap" style="max-width:1100px"><div class="dhead"><div><h1 style="margin:0">Events${typeof guideLink === 'function' ? guideLink('scripts-and-game-rules.md', 'Events') : ''}</h1>
      <div class="msg">Scripts made from rows: <b>when</b> something happens, <b>only if</b> its tests are true, <b>do</b> its steps in order. No code: the sheet writes it.</div></div>
    <div class="actions" style="margin:0"><button class="btn" id="ev-script" title="The Lua the sheet writes, to read">See the script</button>
      <button class="btn" id="ev-revert" ${dirty ? '' : 'disabled'}>Undo my edits</button><button class="btn primary" id="ev-save" ${dirty ? '' : 'disabled'}>${dirty ? 'Save' : 'Saved'}</button></div></div>`;
  if (!EV.luaOk) h += `<div class="card msg" style="color:var(--amber)">This mod is a plain .esp: the event sheet writes OpenMW Lua, which needs an .omwaddon. My mod › Save as… makes one. (MWScript for .esp mods comes later.)</div>`;
  h += `<datalist id="ev-counters">${EV.counters.map(c => `<option value="${esc(c)}">`).join('')}</datalist>`;
  EV.rows.forEach((r, n) => {
    const pr = EV.problems[r.id] || [];
    h += `<div class="card evrow ${r.on === false ? 'off' : ''}" data-evrow="${n}">
      <div class="evhead"><label title="Off: kept, but not in the game"><input type="checkbox" data-evf="on" ${r.on !== false ? 'checked' : ''}></label>
        <input class="inp evname" data-evf="name" value="${esc(r.name || '')}" placeholder="Name this row (e.g. Open the vault)">
        <label class="msg" title="Only the first time it comes up"><input type="checkbox" data-evf="once" ${r.once ? 'checked' : ''}> Once</label>
        <button class="btn sm" data-evact="up" title="Move up" ${n ? '' : 'disabled'}>↑</button><button class="btn sm" data-evact="down" title="Move down" ${n < EV.rows.length - 1 ? '' : 'disabled'}>↓</button>
        <button class="btn sm" data-evact="dup" title="A copy of this row">⧉</button><button class="btn sm danger" data-evact="del" title="Remove the row">✕</button></div>
      <div class="evsec"><span class="evlab when">When</span>${evPick('when', r.when.k, n + '.w')} ${evBlockHtml(r.when, n + '.w')}</div>
      <div class="evsec"><span class="evlab if">Only if</span>${(r.ifs || []).length > 1 ? `<select class="inp evjoin" data-evf="join" title="All of the tests, or any one"><option value="and" ${r.join !== 'or' ? 'selected' : ''}>all of these</option><option value="or" ${r.join === 'or' ? 'selected' : ''}>any of these</option></select>` : ''}
        <div class="evlist">${(r.ifs || []).map((c, i) => `<div class="evline"><label class="msg" title="The test the other way round"><input type="checkbox" data-evnot="${n}.i.${i}" ${c.not ? 'checked' : ''}> not</label>${evPick('if', c.k, `${n}.i.${i}`)} ${evBlockHtml(c, `${n}.i.${i}`)}<button class="btn sm danger" data-evdel="${n}.i.${i}" title="Remove this test">✕</button></div>`).join('')
          || '<div class="msg">Always (no tests).</div>'}<button class="btn sm" data-evadd="${n}.i">+ Only if</button></div></div>
      <div class="evsec"><span class="evlab do">Do</span><div class="evlist">${(r.dos || []).map((s, i) => `<div class="evline"><span class="evnum">${i + 1}</span>${evPick('do', s.k, `${n}.d.${i}`)} ${evBlockHtml(s, `${n}.d.${i}`)}${s.k === 'teleport' ? `<button class="btn sm" data-evspot="${n}.d.${i}" title="Take the spot from the World map: what's selected there, or the middle of the view">📍</button>` : ''}
          <button class="btn sm" data-evmv="${n}.d.${i}.-1" title="Earlier" ${i ? '' : 'disabled'}>↑</button><button class="btn sm" data-evmv="${n}.d.${i}.1" title="Later" ${i < r.dos.length - 1 ? '' : 'disabled'}>↓</button><button class="btn sm danger" data-evdel="${n}.d.${i}" title="Remove this step">✕</button></div>`).join('')
          || '<div class="msg">Nothing yet.</div>'}<button class="btn sm" data-evadd="${n}.d">+ Step</button></div></div>
      <div class="evsay msg">${evSentence(r)}</div>
      ${pr.length ? `<div class="evprob">${pr.map(p => `<div class="prob">⚠ ${esc(p)}</div>`).join('')}<div class="msg" style="font-size:11.5px">A row with a problem is kept, but left out of the game until it's put right.</div></div>` : ''}</div>`;
  });
  h += `<div class="actions"><button class="btn primary" id="ev-add">+ New row</button>
    <select class="inp" id="ev-example" style="width:auto"><option value="">Start from an example…</option>${EV_EXAMPLES.map((x, i) => `<option value="${i}">${esc(x.name)}</option>`).join('')}</select></div>`;
  if (EV.happens.length) h += `<h3 style="margin-top:22px">From When… then…</h3><div class="msg" style="margin-bottom:6px">Rules made with Create › When… then… run as they are; open one there to change it.</div>`
    + EV.happens.map(x => `<div class="card evrow happen"><b>${esc(x.name)}</b> <span class="msg">when ${esc(x.when)} ${esc((x.ids || []).join(', ') || (x.quest ? x.quest + ' ' + x.stage : ''))} → ${esc((x.then || []).join(', '))}</span>
        <button class="btn sm" data-evhappen="${esc(x.id)}" style="float:right">Open in When… then…</button></div>`).join('');
  h += '</div>';
  box.innerHTML = h;
  evBind(box);
}

function evAt(path){
  const [n, part, i] = path.split('.'), r = EV.rows[+n];
  if (part === 'w') return r.when;
  return (part === 'i' ? r.ifs : r.dos)[+i];
}
function evChanged(redraw){
  if (redraw) evRender();
  else { const s = $('#ev-save'); if (s){ s.disabled = !evDirty(); s.textContent = evDirty() ? 'Save' : 'Saved'; } const rv = $('#ev-revert'); if (rv) rv.disabled = !evDirty();
    document.querySelectorAll('[data-evrow]').forEach(c => { const r = EV.rows[+c.dataset.evrow]; const s2 = c.querySelector('.evsay'); if (r && s2) s2.innerHTML = evSentence(r); }); }
  clearTimeout(EV.checkT);
  EV.checkT = setTimeout(async () => {
    const my = ++EV.seq;
    try { const r = await post('/api/events/check', {rows: EV.rows}); if (my === EV.seq){ EV.problems = r.problems; evProblems(); } } catch (e){}
  }, 400);
}
function evProblems(){
  document.querySelectorAll('[data-evrow]').forEach(c => {
    const r = EV.rows[+c.dataset.evrow]; if (!r) return;
    const pr = EV.problems[r.id] || [];
    let box = c.querySelector('.evprob');
    if (!pr.length){ if (box) box.remove(); return; }
    if (!box){ box = document.createElement('div'); box.className = 'evprob'; c.appendChild(box); }
    box.innerHTML = pr.map(p => `<div class="prob">⚠ ${esc(p)}</div>`).join('') + '<div class="msg" style="font-size:11.5px">A row with a problem is kept, but left out of the game until it\'s put right.</div>';
  });
}
function evBind(box){
  box.querySelectorAll('[data-evf]').forEach(el => el.addEventListener(el.type === 'checkbox' || el.tagName === 'SELECT' ? 'change' : 'input', () => {
    const r = EV.rows[+el.closest('[data-evrow]').dataset.evrow], f = el.dataset.evf;
    r[f] = el.type === 'checkbox' ? el.checked : el.value;
    if (f === 'on') el.closest('.evrow').classList.toggle('off', !el.checked);
    evChanged(false);
  }));
  box.querySelectorAll('[data-evb]').forEach(el => {
    const set = () => { const blk = evAt(el.dataset.evp); blk.a[el.dataset.evb] = el.type === 'number' ? (el.value === '' ? 0 : +el.value) : el.value; evChanged(false); };
    el.addEventListener(el.tagName === 'SELECT' ? 'change' : 'input', set);
    if (el.dataset.evsearch) ddSearch(el.id, el.dataset.evsearch, x => { el.value = el.dataset.evsearch === 'CELL' ? (x.name || x.id) : x.id; set(); });
  });
  box.querySelectorAll('[data-evpick]').forEach(el => el.onchange = () => {
    const p = el.dataset.evpick, [n, part, i] = p.split('.'), r = EV.rows[+n], nb = evBlank(el.value);
    if (part === 'w') r.when = nb; else (part === 'i' ? r.ifs : r.dos)[+i] = nb;
    evChanged(true);
  });
  box.querySelectorAll('[data-evnot]').forEach(el => el.onchange = () => { const b = evAt(el.dataset.evnot); if (el.checked) b.not = true; else delete b.not; evChanged(false); });
  box.querySelectorAll('[data-evadd]').forEach(b => b.onclick = () => {
    const [n, part] = b.dataset.evadd.split('.'), r = EV.rows[+n];
    if (part === 'i') (r.ifs = r.ifs || []).push(evBlank('hasitem')); else (r.dos = r.dos || []).push(evBlank('message'));
    evChanged(true);
  });
  box.querySelectorAll('[data-evdel]').forEach(b => b.onclick = () => { const [n, part, i] = b.dataset.evdel.split('.'), r = EV.rows[+n]; (part === 'i' ? r.ifs : r.dos).splice(+i, 1); evChanged(true); });
  box.querySelectorAll('[data-evmv]').forEach(b => b.onclick = () => {
    const [n, , i, d] = b.dataset.evmv.split('.'), L = EV.rows[+n].dos, a = +i, c = a + +d;
    [L[a], L[c]] = [L[c], L[a]]; evChanged(true);
  });
  box.querySelectorAll('[data-evspot]').forEach(b => b.onclick = () => {
    const s = evAt(b.dataset.evspot), sel = W.sel && findRef(W.sel.cell, W.sel.k);
    let p = null, cell = '';
    if (sel){ p = sel.p.slice(0, 3); cell = W.sel.cell.startsWith('#') ? '' : ((W.info && W.info.name) || W.sel.cell); }
    else if (W.key){ p = [W.cam.x, W.cam.y, groundZ(W.cam.x, W.cam.y)]; cell = W.ext ? '' : ((W.info && W.info.name) || W.key); }
    if (!p) return toast('Open the place on the World map and select where the player goes (or put it in the middle of the view).', true);
    Object.assign(s.a, {cell, x: Math.round(p[0]), y: Math.round(p[1]), z: Math.round(p[2])}); evChanged(true);
    toast(`Spot set: ${s.a.x}, ${s.a.y}, ${s.a.z}${cell ? ' in ' + cell : ' outdoors'}.`);
  });
  box.querySelectorAll('[data-evact]').forEach(b => b.onclick = () => {
    const n = +b.closest('[data-evrow]').dataset.evrow, a = b.dataset.evact, L = EV.rows;
    if (a === 'del'){ if (!confirm('Remove this row?')) return; L.splice(n, 1); }
    else if (a === 'dup'){ const c = JSON.parse(JSON.stringify(L[n])); c.id = evNewId(); c.name = (c.name || 'A row') + ' (copy)'; L.splice(n + 1, 0, c); }
    else { const m = n + (a === 'up' ? -1 : 1); [L[n], L[m]] = [L[m], L[n]]; }
    evChanged(true);
  });
  box.querySelectorAll('[data-evhappen]').forEach(b => b.onclick = () => { if (typeof rcOpenOne === 'function') rcOpenOne('happens', b.dataset.evhappen); });
  $('#ev-add').onclick = () => { EV.rows.push({id: evNewId(), name: '', on: true, once: false, join: 'and', when: evBlank('activate'), ifs: [], dos: [evBlank('message')]}); evChanged(true); };
  $('#ev-example').onchange = e => {
    const x = EV_EXAMPLES[+e.target.value]; if (!x) return;
    EV.rows.push(Object.assign(JSON.parse(JSON.stringify(x.row)), {id: evNewId(), name: x.name})); evChanged(true);
    toast('Added: fill in the blanks marked ⚠, then Save.');
  };
  $('#ev-revert').onclick = () => { EV.rows = JSON.parse(EV.orig); evChanged(true); };
  $('#ev-save').onclick = evSave;
  $('#ev-script').onclick = evScript;
}
async function evSave(){
  if (!await needProject()) return;
  const btn = $('#ev-save'); btn.disabled = true; btn.innerHTML = '<span class="spin"></span>Saving…';
  try {
    const r = await post('/api/events/save', {rows: EV.rows});
    EV.rows = r.rows; EV.orig = JSON.stringify(r.rows); EV.problems = r.problems; EV.counters = r.counters || [];
    const bad = Object.values(r.problems).filter(p => p.length).length;
    toast(bad ? `Saved. ${bad} row${bad === 1 ? '' : 's'} with a problem stay${bad === 1 ? 's' : ''} out of the game until put right.` : 'Saved: the rows are in your mod. One Undo takes it back.');
    afterChange(); evRender(); evMine(); if (typeof luMine === 'function') luMine();
  } catch (e){ toast(e.message, true); btn.disabled = false; btn.textContent = 'Save'; }
}
async function evScript(){
  if (evDirty() && confirm('The script shows what was last saved. Save your edits first?')) await evSave();
  let r; try { r = await api('/api/events/scripts'); } catch (e){ return toast(e.message, true); }
  const bg = document.createElement('div'); bg.className = 'modal-bg';
  bg.innerHTML = `<div class="modal" id="ev-scriptmodal" style="width:min(900px,95vw)"><h2>The script the sheet writes</h2>
    <div class="msg">OpenMW Lua, written again from the sheet each time it's saved: change the rows, not this. Each row is one small function under its own heading.</div>
    ${r.scripts.length ? r.scripts.map(s => `<h3 style="margin:10px 0 4px">${esc(s.name)} <span class="msg">${esc(s.kind)}</span></h3><pre class="code" style="max-height:42vh;overflow:auto;font-size:12px;white-space:pre">${esc(s.text)}</pre>`).join('')
      : '<div class="msg">Nothing yet: add a row and Save.</div>'}
    <div class="foot"><button class="btn" id="ev-sx">Close</button></div></div>`;
  document.body.appendChild(bg);
  $('#ev-sx').onclick = () => bg.remove();
}

// examples to start from: each a row with its blanks to fill
const EV_EXAMPLES = [
  {name: 'A lever opens a hidden door, once you have the key', row: {on: true, once: true, join: 'and', when: {k: 'activate', a: {obj: ''}},
    ifs: [{k: 'hasitem', a: {item: '', op: '>=', n: 1}}], dos: [{k: 'message', a: {text: 'Something grinds open.'}}, {k: 'sound', a: {sound: 'Door Stone Open'}}, {k: 'enable', a: {obj: ''}}]}},
  {name: 'A note starts a quest when read', row: {on: true, once: true, join: 'and', when: {k: 'read', a: {book: ''}}, ifs: [], dos: [{k: 'journal', a: {quest: '', n: 10}}]}},
  {name: 'A reward when a quest is done', row: {on: true, once: true, join: 'and', when: {k: 'stage', a: {quest: '', n: 100}}, ifs: [],
    dos: [{k: 'message', a: {text: 'Your reward has arrived.'}}, {k: 'gold', a: {n: 200}}]}},
  {name: 'An ambush when the player comes near', row: {on: true, once: true, join: 'and', when: {k: 'near', a: {d: 400, obj: ''}}, ifs: [],
    dos: [{k: 'message', a: {text: 'You hear something behind you…'}}, {k: 'wait', a: {s: 2}}, {k: 'enable', a: {obj: ''}}]}},
  {name: 'Something at midnight in a place', row: {on: true, once: false, join: 'and', when: {k: 'hour', a: {h: 0}}, ifs: [{k: 'inplace', a: {cell: ''}}],
    dos: [{k: 'message', a: {text: 'The bells toll midnight.'}}]}},
  {name: 'Count the times something is used', row: {on: true, once: false, join: 'and', when: {k: 'activate', a: {obj: ''}}, ifs: [],
    dos: [{k: 'addcounter', a: {n: 1, name: 'uses'}}]}},
];

if (typeof CF_ACT !== 'undefined') CF_ACT.push({id: 'events', label: 'Events: scripts from rows, no code (Scripts › Events)', keys: [], run: () => { evOpen(); return true; }});
