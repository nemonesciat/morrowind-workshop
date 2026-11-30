// ---------- load order (OpenMW's content list in openmw.cfg), editable ----------
// Tick to switch plugins on or off, drag (or ↑ ↓) to change the order, then Save. Saving writes
// openmw.cfg (after a backup) and reads the game data again in the new order.
const LO = {info: null, order: [], off: [], dirty: false, problems: [], drag: null, checkT: null, tab: 'plugins'};

async function loadPlugins(){
  const box = $('#pluginwrap'); if (!box) return;
  if (!H){ try { H = await api('/api/health'); } catch (e){} }      // (for each plugin's record counts)
  try { LO.info = await api('/api/loadorder'); }
  catch (e){ box.innerHTML = `<h1>Load order</h1><div class="msg err">${esc(e.message)}</div>`; return; }
  LO.order = LO.info.enabled.map(r => r.name);
  LO.off = LO.info.available.map(r => r.name);
  LO.problems = LO.info.problems; LO.dirty = false;
  loRender();
}
function loRow(name){
  const all = LO.info.enabled.concat(LO.info.available);
  return all.find(r => r.name.toLowerCase() === name.toLowerCase()) || {name, found: false, masters: [], kind: ''};
}
function loStats(name){
  // records new / changed, from the loaded game data (only for plugins that are loaded)
  const P = (H && H.plugins) || [];
  return P.find(p => p.name.toLowerCase() === name.toLowerCase());
}
// Plugins | Data folders, above both lists, and the pasted-list check beside them
function loTabs(){
  return `<div class="lobar" style="margin-bottom:6px">
    <button class="btn sm ${LO.tab === 'plugins' ? 'primary' : ''}" data-lotab="plugins" title="The plugins (content= lines in openmw.cfg)">Plugins</button>
    <button class="btn sm ${LO.tab === 'folders' ? 'primary' : ''}" data-lotab="folders" title="The data folders (data= lines): where two have the same file, the lower one's wins">Data folders${DF.flags && DF.flags.length ? ' ⚠' : ''}</button>
    <button class="btn sm ${LO.tab === 'missing' ? 'primary' : ''}" data-lotab="missing" title="Files your plugins and their meshes name that no data folder or archive has: invisible things, ! markers, blank icons, purple surfaces">Missing files${MF.d && MF.d.counts && (MF.d.counts.records + MF.d.counts.textures) ? ' ⚠' : ''}</button>
    <span style="flex:1"></span>
    <button class="btn sm" id="lo-paste" title="Someone else's openmw.cfg lines, pasted: what's out of order and a list to send back. Nothing of yours changes">Check a pasted list…</button></div>`;
}
function loRender(){
  const box = $('#pluginwrap'); if (!box || !LO.info) return;
  if (LO.tab === 'folders') return dfRender();
  if (LO.tab === 'missing') return mfRender();
  const I = LO.info;
  const probs = {};
  for (const p of LO.problems) (probs[p.plugin.toLowerCase()] = probs[p.plugin.toLowerCase()] || []).push(p.text);
  const orderProblem = LO.problems.some(p => p.text.includes('loads after it'));
  let h = `<h1>Load order${typeof guideLink === 'function' ? guideLink('sharing-your-mod.md', 'Load order') : ''}</h1>
    <p class="lead">The mods OpenMW loads, top to bottom: when two change the same thing, the lower one wins.
      Tick to switch one on or off, drag to reorder, then <b>Save</b>.</p>
    ${loTabs()}
    ${!I.cfg_exists ? `<div class="card msg err" style="margin-bottom:12px">OpenMW's settings file wasn't found (${esc(I.cfg || '')}). Run the OpenMW Launcher once, so it sets up Morrowind, then press Reload.</div>` : ''}
    <div class="lobar">
      <button class="btn primary" id="lo-save" ${LO.dirty ? '' : 'disabled'}>Save load order</button>
      <button class="btn" id="lo-revert" ${LO.dirty ? '' : 'disabled'}>Undo my changes</button>
      ${orderProblem ? '<button class="btn" id="lo-fix" title="Move plugins only as far as needed so every master loads before what needs it">Fix master order</button>' : ''}
      <button class="btn" id="lo-sort" title="Sort by the rules: masters first, your own rules, the mlox rule files you added, the merged patch last. Moves as little as it can; Save to keep it">Sort</button>
      <button class="btn" id="lo-rules" title="Your own rules (this loads before that) and mlox rule files">Rules…</button>
      <span class="msg">${LO.dirty ? 'Not saved yet.' : `Saved in OpenMW's <span title="${esc(I.cfg || 'openmw.cfg')}" style="cursor:help;border-bottom:1px dotted var(--faint)">openmw.cfg</span>. Each save makes a backup first.`}</span>
    </div>
    <table class="t lot"><tr><th style="width:26px"></th><th style="width:30px">On</th><th>#</th><th>Plugin</th><th>Author / description</th><th style="text-align:right">New</th><th style="text-align:right">Changes</th><th style="width:70px"></th></tr>`;
  LO.order.forEach((name, n) => {
    const r = loRow(name), st = loStats(name), hd = (st && st.header) || {};
    const desc = [hd.author, hd.description].filter(Boolean).join(' — ');
    const pi = (H && H.plugins || []).findIndex(p => p.name.toLowerCase() === name.toLowerCase());
    const lua = r.kind === 'omwscripts';
    h += `<tr class="lorow" draggable="true" data-lo="${n}">
      <td class="lohandle" title="Drag to move">⠿</td>
      <td><input type="checkbox" checked data-lotoggle="${esc(name)}" title="Switch off"></td>
      <td class="num">${n + 1}</td>
      <td>${pi >= 0 && !lua && !LO.dirty ? `<span class="lnk" data-plug="${pi}">${esc(r.name)}</span>` : esc(r.name)}
        ${lua ? ' <span class="chip">Lua scripts</span>' : ''}${r.mine ? ' <span class="chip" style="color:var(--gold2)">your mod</span>' : ''}
        ${(probs[name.toLowerCase()] || []).map(x => `<div class="prob">⚠ ${esc(x)}</div>`).join('')}
        ${r.masters && r.masters.length ? `<div style="font-size:11.5px;color:var(--faint)">needs: ${r.masters.map(esc).join(', ')}</div>` : ''}
        ${r.modified ? `<div style="font-size:11px;color:var(--faint)" title="Made ${new Date(r.created * 1000).toLocaleString()}; file version ${r.version != null ? r.version : '?'}; ${fmtN(r.size)} bytes">changed ${new Date(r.modified * 1000).toLocaleDateString()}${r.version != null ? ` · v${r.version}` : ''}</div>` : ''}</td>
      <td style="color:var(--muted);font-size:12.5px;max-width:380px">${esc(desc).slice(0, 260)}</td>
      <td class="num">${st && !lua ? fmtN(st.new) : ''}</td><td class="num">${st && !lua ? fmtN(st.overrides) : ''}</td>
      <td style="white-space:nowrap"><button class="btn sm" data-lomove="${n},-1" ${n ? '' : 'disabled'} title="Load earlier">↑</button><button class="btn sm" data-lomove="${n},1" ${n < LO.order.length - 1 ? '' : 'disabled'} title="Load later">↓</button>${loMenuBtn(r, pi)}</td></tr>`;
  });
  h += `</table>`;
  if (LO.off.length){
    h += `<h3 style="margin-top:22px">Installed but switched off</h3><div class="msg" style="margin-bottom:6px">In your data folders, but not in the load order. Tick one to add it at the bottom.</div>
      <table class="t lot">${LO.off.map(name => {
        const r = loRow(name);
        return `<tr><td style="width:30px"><input type="checkbox" data-lotoggle="${esc(name)}" title="Switch on"></td><td>${esc(r.name)}${r.kind === 'omwscripts' ? ' <span class="chip">Lua scripts</span>' : ''}${r.mine ? ' <span class="chip" style="color:var(--gold2)">your mod</span>' : ''}
          ${r.masters && r.masters.length ? `<div style="font-size:11.5px;color:var(--faint)">needs: ${r.masters.map(esc).join(', ')}</div>` : ''}</td><td class="msg" style="font-size:12px">${esc(r.folder || '')}</td><td style="width:40px;text-align:right">${loMenuBtn(r, -1)}</td></tr>`;
      }).join('')}</table>`;
  }
  box.innerHTML = h;
  loTabsWire();
  const save = $('#lo-save'); if (save) save.onclick = loSave;
  const rev = $('#lo-revert'); if (rev) rev.onclick = loadPlugins;
  const so = $('#lo-sort'); if (so) so.onclick = async () => {
    let r;
    try { r = await post('/api/loadorder/sort', {order: LO.order}); }
    catch (e){ toast(e.loading ? 'Still loading the game files: try again in a moment.' : e.message, !e.loading); return; }
    if (!r.moved){ toast('Already in order by the rules' + (r.notes.length ? ': ' + r.notes.join('; ') : '.')); return; }
    LO.order = r.sorted; loChanged();
    const nl = (r.learnt || []).length;
    toast(`${r.moved} moved by ${[r.rules ? `${r.rules} rule${r.rules === 1 ? '' : 's'} of yours` : '', r.mlox_files ? `${r.mlox_files} rules file${r.mlox_files === 1 ? '' : 's'}` : '', nl ? `${nl} read from the files` : '', 'masters'].filter(Boolean).join(', ')}. Not saved yet${r.notes.length ? '. ' + r.notes.join('; ') : ''}.`);
  };
  const ru = $('#lo-rules'); if (ru) ru.onclick = loRulesModal;
  const fix = $('#lo-fix'); if (fix) fix.onclick = async () => {
    let r;
    try { r = await post('/api/loadorder/check', {order: LO.order}); }
    catch (e){ toast(e.loading ? 'Still loading the game files: try again in a moment.' : e.message, !e.loading); return; }
    LO.order = r.sorted; loChanged();
  };
}
// the sorting rules: your own (this loads before that) and mlox rule files (loadsort.py)
async function loRulesModal(){
  const bg = document.createElement('div'); bg.className = 'modal-bg';
  bg.innerHTML = `<div class="modal" style="width:min(620px,94vw)"><h2>Sorting rules</h2><div id="lr-body"><span class="spin"></span></div>
    <div class="msg err" id="lr-err"></div><div class="foot"><button class="btn primary" id="lr-x">Done</button></div></div>`;
  document.body.appendChild(bg);
  const q = s => bg.querySelector(s);
  q('#lr-x').onclick = () => bg.remove(); bg.onclick = e => { if (e.target === bg) bg.remove(); };
  const opts = LO.order.map(n => `<option>${esc(n)}</option>`).join('');
  const draw = R => {
    q('#lr-body').innerHTML = `<p class="msg">Sort keeps masters first and the merged patch last, then follows these. Where rules disagree, yours win over a file's.</p>
      <h3 style="margin:10px 0 4px">Yours</h3>
      ${R.rules.length ? R.rules.map(([a, b], n) => `<div class="arow" style="display:flex;gap:8px;align-items:center;padding:3px 0"><span style="flex:1"><b>${esc(a)}</b> loads before <b>${esc(b)}</b></span><button class="xbtn" data-lrdel="${n}" title="Take this rule away">✕</button></div>`).join('') : '<div class="msg">None yet.</div>'}
      <div style="display:flex;gap:6px;align-items:center;margin-top:6px;flex-wrap:wrap"><select class="inp" id="lr-a" style="width:auto;max-width:220px">${opts}</select><span class="msg">loads before</span><select class="inp" id="lr-b" style="width:auto;max-width:220px">${opts}</select><button class="btn sm" id="lr-add">Add</button></div>
      <h3 style="margin:14px 0 4px">Rules files</h3>
      <div class="msg" style="margin-bottom:4px">mlox's files (mlox_base.txt, mlox_user.txt), if you have them: their order lists are followed.</div>
      ${R.mlox.map((p, n) => `<div style="display:flex;gap:8px;align-items:center;padding:3px 0"><span class="path" style="flex:1;word-break:break-all">${esc(p)}</span><button class="xbtn" data-lrfile="${n}" title="Stop using this file">✕</button></div>`).join('')}
      <button class="btn sm" id="lr-pick" style="margin-top:4px">Add a rules file…</button>
      ${R.rules.length ? '<button class="btn sm" id="lr-export" style="margin-top:4px" title="Your rules as an mlox rules file, to give someone: they add it with Add a rules file">Save mine as a file…</button>' : ''}`;
    const save = async ch => { q('#lr-err').textContent = ''; try { draw(await post('/api/loadorder/rules', ch)); } catch (e){ q('#lr-err').textContent = e.message; } };
    q('#lr-add').onclick = () => { const a = q('#lr-a').value, b = q('#lr-b').value; if (a === b){ q('#lr-err').textContent = 'Choose two different plugins.'; return; } save({rules: [...R.rules, [a, b]]}); };
    bg.querySelectorAll('[data-lrdel]').forEach(x => x.onclick = () => save({rules: R.rules.filter((_, n) => n !== +x.dataset.lrdel)}));
    bg.querySelectorAll('[data-lrfile]').forEach(x => x.onclick = () => save({mlox: R.mlox.filter((_, n) => n !== +x.dataset.lrfile)}));
    q('#lr-pick').onclick = () => save({pick: true});
    const ex = q('#lr-export'); if (ex) ex.onclick = async () => {
      try { loDownload('my load order rules.txt', (await post('/api/loadorder/rules/export', {})).text); } catch (e){ q('#lr-err').textContent = e.message; }
    };
  };
  try { draw(await post('/api/loadorder/rules', {})); } catch (e){ q('#lr-err').textContent = e.message; }
}
// the ⋯ menu of a plugin row: open the file as your mod (a .esp or .omwaddon that isn't your mod already;
// adopt.py), browse what it adds
function loMenuBtn(r, pi){
  if (!r.found || !['esp', 'omwaddon'].includes(r.kind) || r.mine) return '';
  const path = (r.folder || '') + '\\' + r.name;
  return `<span style="position:relative;display:inline-block"><button class="btn sm" data-lomenu="${esc(r.name)}" title="More…">⋯</button>
    <div class="omwmenu lomenu" data-lomenu-for="${esc(r.name)}">
      <button data-loadopt="${esc(path)}"><b>Set as active file (open this ${esc(r.kind === 'esp' ? '.esp' : '.omwaddon')} as your mod)…</b><small>As in the Construction Set: the file itself becomes the mod you work on, and every change is saved back into it.</small></button>
      ${pi >= 0 ? `<button data-plug="${pi}"><b>Browse what it adds or changes</b></button>` : ''}
    </div></span>`;
}
document.addEventListener('click', e => {
  const b = e.target.closest('[data-lomenu]');
  document.querySelectorAll('.lomenu').forEach(m => { if (!b || m.dataset.lomenuFor !== b.dataset.lomenu) m.style.display = 'none'; });
  if (b){
    const m = document.querySelector(`.lomenu[data-lomenu-for="${CSS.escape(b.dataset.lomenu)}"]`);
    if (m) m.style.display = m.style.display === 'block' ? 'none' : 'block';
    e.stopPropagation();
  }
});
function loChanged(){
  LO.dirty = true;
  loRender();
  clearTimeout(LO.checkT);
  LO.checkT = setTimeout(async () => {
    try { LO.problems = (await post('/api/loadorder/check', {order: LO.order})).problems; loRender(); } catch (e){}
  }, 250);
}
async function loSave(){
  if (LO.problems.length && !confirm('Some plugins have problems in this order:\n\n' +
      LO.problems.slice(0, 6).map(p => '• ' + p.plugin + ': ' + p.text).join('\n') + '\n\nSave anyway?')) return;
  try {
    const r = await post('/api/loadorder/save', {order: LO.order});
    const game = r.game_running ? ' The game that is running now keeps the old order until it restarts.' : '';
    LO.dirty = false;
    if (r.mode === 'added'){
      // only switched on at the end: read just those and add them, no loading screen
      toast(`Load order saved (${r.count} plugins). Adding ${r.added.join(', ')}…` + game);
      loWaitAdd();
    } else {
      toast(`Load order saved (${r.count} plugins). A backup of the old one was made. Reading your game data again…` + game);
      setTimeout(poll, 300);
    }
  } catch (e){ toast(e.message, true); }
}
// Plugins are being added to what is loaded (the end of the load order changed): wait for it, say
// what was added, and refresh the counts, the Health check and this page.
async function loWaitAdd(){
  let s;
  try { s = await api('/api/status'); } catch (e){ setTimeout(loWaitAdd, 800); return; }
  if (s.state !== 'ready'){ poll(); return; }            // (it fell back to reading everything again)
  if (s.adding){
    const p = s.progress || {};
    $('#stat').textContent = p.step && p.step !== 'Done' ? p.step : 'Adding ' + s.adding.join(', ') + '…';
    setTimeout(loWaitAdd, 300); return;
  }
  S.summary = s;
  $('#stat').textContent = fmtN(s.records) + ' records';
  const a = s.last_add;
  if (a) toast(`Added ${a.names.join(', ')} (${fmtN(a.records)} record${a.records === 1 ? '' : 's'}, ${a.seconds} s).`);
  s.types.forEach(g => g.types.forEach(t => S.typeLabels[t.tag] = t.label));
  loadProblemsNote(s);
  H = null;
  buildSide(); runSearch(); loadHealth(); loadPlugins(); renderProjectPill();
}
function loDownload(name, text){
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text.replace(/\n/g, '\r\n')], {type: 'text/plain'}));
  a.download = name; document.body.appendChild(a); a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
}

// ---------- data folders (datafolders.py): their order, the files two of them both have, patches above their mod ----------
const DF = {d: null, order: [], dirty: false, drag: null, flags: [], clashes: [], files: [], busy: false};
async function dfLoad(){
  DF.busy = true; dfRender();
  try {
    DF.d = await api('/api/datafolders');
    DF.order = DF.d.folders.map(r => r.path); DF.dirty = false;
    DF.flags = DF.d.flags; DF.clashes = DF.d.clashes; DF.files = DF.d.files;
  } catch (e){ toast(e.message, true); }
  DF.busy = false; dfRender();
}
function dfRow(path){ return (DF.d && DF.d.folders.find(r => r.path === path)) || {path, label: path, fixed: true}; }
async function dfCheck(){
  try { const c = await post('/api/datafolders/check', {order: DF.order}); DF.flags = c.flags; DF.clashes = c.clashes; DF.files = c.files; } catch (e){}
  dfRender();
}
function dfRender(){
  const box = $('#pluginwrap'); if (!box) return;
  if (!DF.d && !DF.busy){ dfLoad(); return; }
  let h = `<h1>Load order</h1>
    <p class="lead">The folders the game reads files from, top to bottom: where two have the same file, the lower one's wins.
      Drag to reorder, then <b>Save</b>.</p>${loTabs()}`;
  if (!DF.d){ box.innerHTML = h + '<div class="msg"><span class="spin"></span> Reading the folders…</div>'; loTabsWire(); return; }
  const flagOf = {}; DF.flags.forEach(f => { flagOf[f.patch] = f; });
  h += `<div class="lobar">
      <button class="btn primary" id="df-save" ${DF.dirty ? '' : 'disabled'}>Save folder order</button>
      <button class="btn" id="df-revert" ${DF.dirty ? '' : 'disabled'}>Undo my changes</button>
      <button class="btn" id="df-sort" ${DF.flags.length ? '' : 'disabled'} title="Move each patch to just under the mod it patches; nothing else moves. Save to keep it">Sort</button>
      <button class="btn" id="df-again" title="Read the folders' files again (after installing or removing a mod)">Look again</button>
      <span class="msg">${DF.dirty ? 'Not saved yet.' : 'The game\'s own folders stay first. Each save makes a backup first.'}</span></div>
    <table class="t lot"><tr><th style="width:26px"></th><th>#</th><th>Folder</th><th style="text-align:right">Files</th></tr>`;
  DF.order.forEach((p, n) => {
    const r = dfRow(p), f = flagOf[n];
    h += `<tr class="${r.fixed ? '' : 'lorow'}" ${r.fixed ? '' : `draggable="true" data-df="${n}"`}>
      <td class="lohandle" title="${r.fixed ? 'The game\'s own: stays first' : 'Drag to move'}">${r.fixed ? '🔒' : '⠿'}</td><td class="num">${n + 1}</td>
      <td><b>${esc(r.label)}</b>${r.local ? ' <span class="chip">your mods</span>' : ''}${r.exists === false ? ' <span class="prob">⚠ not found</span>' : ''}
        <div class="path" style="font-size:11.5px;color:var(--faint);word-break:break-all">${esc(p)}</div>
        ${f ? `<div class="prob">⚠ A patch for ${esc(dfRow(DF.order[f.mod]).label.split(' › ')[0])}, but above it: its files lose, so the patch does nothing.</div>` : ''}</td>
      <td class="num">${DF.files[n] != null ? fmtN(DF.files[n]) : ''}</td></tr>`;
  });
  h += `</table>`;
  const across = DF.clashes.filter(c => !c.same_mod), within = DF.clashes.filter(c => c.same_mod);
  h += `<h3 style="margin-top:18px">Same files in two folders</h3>`;
  const line = c => `<div style="padding:3px 0;border-bottom:1px solid var(--line)" title="${esc(c.sample.join('\n'))}${c.n > c.sample.length ? '\n…' : ''}">
      <b>${esc(dfRow(DF.order[c.winner]).label)}</b> wins ${fmtN(c.n)} file${c.n === 1 ? '' : 's'} over <b>${esc(dfRow(DF.order[c.loser]).label)}</b>
      <span class="msg" style="font-size:11.5px">${esc(c.sample.slice(0, 2).join(', '))}${c.n > 2 ? '…' : ''}</span></div>`;
  h += across.length ? across.slice(0, 200).map(line).join('') : '<div class="msg">None between different mods.</div>';
  if (within.length) h += `<details style="margin-top:6px"><summary class="msg">Within one mod (meant): ${within.length}</summary>${within.slice(0, 200).map(line).join('')}</details>`;
  box.innerHTML = h;
  loTabsWire();
  $('#df-save').onclick = dfSave;
  $('#df-revert').onclick = dfLoad;
  $('#df-again').onclick = dfLoad;
  $('#df-sort').onclick = async () => {
    let c;
    try { c = await post('/api/datafolders/check', {order: DF.order}); } catch (e){ toast(e.message, true); return; }
    const moved = c.sorted.filter((p, i) => p !== DF.order[i]).length;
    if (!moved){ toast('Already in order.'); return; }
    DF.order = c.sorted; DF.dirty = true; dfCheck();
    toast(`${c.flags.length} patch${c.flags.length === 1 ? '' : 'es'} moved under ${c.flags.length === 1 ? 'its mod' : 'their mods'}. Not saved yet.`);
  };
}
async function dfSave(){
  const raws = DF.order.map(p => dfRow(p)).filter(r => !r.fixed).map(r => r.raw);
  try {
    const r = await post('/api/datafolders/save', {raws});
    DF.dirty = false; DF.d = null;
    toast(`Folder order saved (${r.count}). A backup of the old one was made.` + (r.game_running ? ' The game that is running now keeps the old order until it restarts.' : ''));
    dfLoad();
  } catch (e){ toast(e.message, true); }
}
// ---------- missing files (missingfiles.py): what plugins and meshes name that no folder or archive has ----------
const MF = {d: null, busy: false, t: null};
async function mfLoad(again){
  clearTimeout(MF.t); MF.busy = true;
  let r;
  try { r = await api('/api/loadorder/missing' + (again ? '?again=1' : '')); }
  catch (e){ MF.busy = false; MF.d = {state: 'error', error: e.message}; mfRender(); return; }
  if (r.state === 'running'){
    MF.prog = r;
    if (LO.tab === 'missing') mfRender();
    MF.t = setTimeout(() => mfLoad(false), 700);
    return;
  }
  MF.busy = false; MF.d = r; MF.prog = null;
  if (LO.tab === 'missing') mfRender();
}
function mfWhere(r){
  return r.found_in ? `<div class="msg" style="font-size:11.5px;color:var(--green, #5a5)" title="${esc(r.found_path || '')}">It's in <b>${esc(r.found_in)}</b>, which isn't in your data folders.</div>` : '';
}
function mfRender(){
  const box = $('#pluginwrap'); if (!box) return;
  let h = `<h1>Load order</h1>
    <p class="lead">Files your plugins and their meshes name that the game can't find in any data folder or archive.</p>${loTabs()}`;
  if (!MF.d || MF.busy){
    if (!MF.busy) mfLoad(false);
    const p = MF.prog;
    box.innerHTML = h + `<div class="msg"><span class="spin"></span> Looking through the meshes…${p && p.total ? ` ${fmtN(p.done)} of ${fmtN(p.total)}` : ''}</div>`;
    loTabsWire(); return;
  }
  const D = MF.d;
  if (D.state === 'error'){ box.innerHTML = h + `<div class="msg err">${esc(D.error || 'It did not work.')}</div>`; loTabsWire(); return; }
  const recs = D.records.filter(r => !r.official), tex = D.textures.filter(t => !t.official);
  const offRecs = D.records.filter(r => r.official), offTex = D.textures.filter(t => t.official);
  h += `<div class="lobar">
      <button class="btn" id="mf-again" title="Look through the folders and meshes again (after installing or removing a mod)">Look again</button>
      <span class="msg">${fmtN(D.counts.meshes_looked)} meshes looked through. Your own mod's files are checked in Get ready to share.</span></div>`;
  h += `<h3 style="margin-top:14px">Files records name <span class="msg">(${fmtN(D.counts.records)})</span></h3>`;
  if (!recs.length) h += '<div class="msg">None: every mesh, icon, sound and land texture is there.</div>';
  else {
    h += `<table class="t lot" id="mf-recs"><tr><th style="width:22%">Plugin</th><th style="width:13%">What</th><th>File</th></tr>`;
    for (const r of recs) h += `<tr><td>${esc(r.plugin)}</td><td>${esc(r.kind)}</td>
      <td style="overflow-wrap:anywhere">${esc(r.path)}
        <div class="msg" style="font-size:11.5px;overflow-wrap:anywhere">Used by ${esc(r.used_by.join(', '))}${r.uses > r.used_by.length ? ` and ${fmtN(r.uses - r.used_by.length)} more` : ''}</div>${mfWhere(r)}</td></tr>`;
    h += `</table><div class="msg" style="font-size:11.5px">A missing mesh is invisible or a red "!" in the game; a missing icon is a blank square.</div>`;
  }
  h += `<h3 style="margin-top:18px">Textures inside meshes <span class="msg">(${fmtN(D.counts.textures)})</span></h3>`;
  if (!tex.length) h += '<div class="msg">None: every texture the meshes name is there.</div>';
  else {
    h += `<table class="t lot" id="mf-tex"><tr><th>Texture</th><th style="width:10%;text-align:right">Meshes</th></tr>`;
    for (const t of tex) h += `<tr><td style="overflow-wrap:anywhere">${esc(t.path)}
        <div class="msg" style="font-size:11.5px;overflow-wrap:anywhere">In a mesh from ${esc(t.from.join(', '))}${t.plugins.length ? `, used by ${esc(t.plugins.join(', '))}` : ''}</div>${mfWhere(t)}</td>
      <td class="num" title="${esc(t.meshes.join(String.fromCharCode(10)))}">${fmtN(t.mesh_count)}</td></tr>`;
    h += `</table><div class="msg" style="font-size:11.5px">These show purple (or black) in the game. Hover a count for the meshes.</div>`;
  }
  if (offRecs.length || offTex.length) h += `<details style="margin-top:10px"><summary class="msg">The game's own, harmless: ${offRecs.length + offTex.length}</summary>
    ${offRecs.map(r => `<div class="msg" style="font-size:11.5px">${esc(r.plugin)}: ${esc(r.path)}</div>`).join('')}
    ${offTex.map(t => `<div class="msg" style="font-size:11.5px">${esc(t.path)}</div>`).join('')}</details>`;
  box.innerHTML = h;
  loTabsWire();
  $('#mf-again').onclick = () => { MF.d = null; mfLoad(true); mfRender(); };
}
function loTabsWire(){
  document.querySelectorAll('[data-lotab]').forEach(b => b.onclick = () => { LO.tab = b.dataset.lotab; loRender(); });
  const p = $('#lo-paste'); if (p) p.onclick = loPasteModal;
}
// someone else's lines, pasted (pastecheck.py): problems and an order to send back
function loPasteModal(){
  const bg = document.createElement('div'); bg.className = 'modal-bg'; bg.id = 'lp-modal';
  bg.innerHTML = `<div class="modal" style="width:min(760px,96vw);max-height:90vh;display:flex;flex-direction:column;overflow:hidden"><h2>Check a pasted list</h2>
    <div class="msg">Their <b>content=</b> and <b>data=</b> lines from openmw.cfg, or plugin names one a line. Nothing of yours changes.</div>
    <textarea class="inp" id="lp-text" rows="8" style="flex:none;margin-top:6px;font-family:monospace;font-size:12px" placeholder="content=Morrowind.esm&#10;data=&quot;…/Glow in the Dahrk/00 Core&quot;"></textarea>
    <div class="actions" style="margin:6px 0"><button class="btn primary" id="lp-go">Check</button><span class="msg" id="lp-msg"></span></div>
    <div id="lp-out" style="flex:1;overflow:auto;min-height:0"></div>
    <div class="foot"><button class="btn" id="lp-x">Close</button></div></div>`;
  document.body.appendChild(bg);
  const q = s => bg.querySelector(s);
  q('#lp-x').onclick = () => bg.remove();
  q('#lp-go').onclick = async () => {
    q('#lp-msg').textContent = '';
    let r;
    try { r = await post('/api/loadorder/paste', {text: q('#lp-text').value}); }
    catch (e){ q('#lp-msg').textContent = e.message; return; }
    if (!r.plugins.length && !r.data.length){ q('#lp-out').innerHTML = '<div class="msg">No content= or data= lines, or plugin names, found in that.</div>'; return; }
    const items = r.flags.map(f => f.text).concat(r.problems.map(p => p.plugin + ': ' + p.text), r.notes.map(n => n.text));
    const s_ = (n, one, many) => n === 1 ? one : many;
    q('#lp-out').innerHTML = `<h3 style="margin:6px 0 4px">${items.length ? `${items.length} ${s_(items.length, 'thing', 'things')} to fix` : 'Nothing out of order found'}</h3>
      ${items.map(t => `<div class="prob">⚠ ${esc(t)}</div>`).join('')}
      <div class="msg" style="margin-top:6px">${r.plugins.length} ${s_(r.plugins.length, 'plugin', 'plugins')}, ${r.data.length} ${s_(r.data.length, 'folder', 'folders')}.
        ${r.unknown ? `${r.unknown} ${s_(r.unknown, 'plugin isn\'t', 'plugins aren\'t')} installed here, so ${s_(r.unknown, 'its', 'their')} masters couldn't be read.` : ''}
        ${r.moved ? ` ${r.moved} ${s_(r.moved, 'plugin', 'plugins')} moved by masters${r.rules ? ', your rules' : ''}${r.mlox_files ? ', your rules files' : ''}.` : ''}</div>
      <h3 style="margin:10px 0 4px">To send back</h3>
      <textarea class="inp" id="lp-res" rows="10" readonly style="font-family:monospace;font-size:12px">${esc(r.text)}</textarea>
      <button class="btn sm" id="lp-copy" style="margin-top:4px">Copy</button>`;
    q('#lp-copy').onclick = async () => {
      try { await navigator.clipboard.writeText(r.text); } catch (e){ q('#lp-res').select(); document.execCommand('copy'); }
      toast('Copied.');
    };
  };
  setTimeout(() => q('#lp-text').focus(), 50);
}

// clicks: browse a plugin, switch on/off, move
$('#pluginwrap').addEventListener('click', e => {
  const ad = e.target.closest('[data-loadopt]');
  if (ad){ document.querySelectorAll('.lomenu').forEach(m => m.style.display = 'none'); openFileConfirm({path: ad.dataset.loadopt, name: ad.dataset.loadopt.split(/[\\/]/).pop()}); return; }
  const p = e.target.closest('[data-plug]');
  if (p){ S.plugin = p.dataset.plug; S.types = []; buildSide(); showView('browse'); runSearch(); return; }
  const m = e.target.closest('[data-lomove]');
  if (m){
    const [n, d] = m.dataset.lomove.split(',').map(Number), to = n + d;
    if (to < 0 || to >= LO.order.length) return;
    LO.order.splice(to, 0, LO.order.splice(n, 1)[0]); loChanged();
  }
});
$('#pluginwrap').addEventListener('change', e => {
  const t = e.target.closest('[data-lotoggle]'); if (!t) return;
  const name = t.dataset.lotoggle;
  if (t.checked){ LO.off = LO.off.filter(x => x !== name); LO.order.push(name); }
  else { LO.order = LO.order.filter(x => x !== name); LO.off.push(name); LO.off.sort((a, b) => a.toLowerCase().localeCompare(b.toLowerCase())); }
  loChanged();
});
// dragging rows
$('#pluginwrap').addEventListener('dragstart', e => {
  const f = e.target.closest('[data-df]');
  if (f){ DF.drag = +f.dataset.df; e.dataTransfer.effectAllowed = 'move'; f.classList.add('dragging'); return; }
  const r = e.target.closest('[data-lo]'); if (!r) return;
  LO.drag = +r.dataset.lo; e.dataTransfer.effectAllowed = 'move'; r.classList.add('dragging');
});
$('#pluginwrap').addEventListener('dragover', e => {
  const f = e.target.closest('[data-df]');
  if (f && DF.drag !== null){ e.preventDefault(); document.querySelectorAll('.lorow.over').forEach(x => x.classList.remove('over')); f.classList.add('over'); return; }
  const r = e.target.closest('[data-lo]'); if (!r || LO.drag === null) return;
  e.preventDefault();
  document.querySelectorAll('.lorow.over').forEach(x => x.classList.remove('over'));
  r.classList.add('over');
});
$('#pluginwrap').addEventListener('drop', e => {
  const f = e.target.closest('[data-df]');
  if (f && DF.drag !== null){
    e.preventDefault();
    const to = +f.dataset.df, from = DF.drag; DF.drag = null;
    if (to !== from){ DF.order.splice(to, 0, DF.order.splice(from, 1)[0]); DF.dirty = true; dfCheck(); } else dfRender();
    return;
  }
  const r = e.target.closest('[data-lo]'); if (!r || LO.drag === null) return;
  e.preventDefault();
  const to = +r.dataset.lo, from = LO.drag; LO.drag = null;
  if (to !== from){ LO.order.splice(to, 0, LO.order.splice(from, 1)[0]); loChanged(); } else loRender();
});
$('#pluginwrap').addEventListener('dragend', () => { LO.drag = null; DF.drag = null; document.querySelectorAll('.lorow').forEach(x => x.classList.remove('over', 'dragging')); });

// ---------- the OpenMW button at the top ----------
let OMW = null;
async function omwRefresh(){ try { OMW = await api('/api/openmw'); } catch (e){ OMW = null; } omwRender(); }
function omwRender(){
  const m = $('#omwmenu'); if (!m) return;
  const found = OMW && OMW.found;
  m.innerHTML = found
    ? `<button data-omw="menu"><b>▶ Start the game</b><small>To the main menu, with your load order${S.summary && S.summary.project ? ' and your mod' : ''}. The live link connects too.</small></button>
       <button data-omw="here"><b>Start in a place…</b><small>Pick a spot on the World map ("Play here").</small></button>
       ${OMW.launcher ? '<button data-omw="launcher"><b>OpenMW Launcher</b><small>OpenMW\'s own settings, mods and data files.</small></button>' : ''}
       <button data-omw="order"><b>Load order…</b><small>Switch plugins on or off and change their order.</small></button>
       <button data-omw="opts"><b>Game start options…</b><small>Extra options for ${osw('exe')} each time the Workshop starts the game.</small></button>
       <button data-omw="settings"><b>OpenMW settings…</b><small>Graphics, shadows, the game's options: every setting, with what it does.</small></button>
       <button data-omw="settingscfg"><b>Open settings.cfg</b><small>OpenMW's settings file, in your text editor.</small></button>
       <div class="omwfoot">OpenMW: ${esc(OMW.install)} · <span class="lnk" data-omw="pick">change</span></div>`
    : `<div class="omwfoot" style="border:0">OpenMW wasn't found on this computer.</div>
       <button data-omw="pick"><b>Choose OpenMW's folder…</b><small>The folder with ${osw('exe')} in it.</small></button>
       <button data-omw="get"><b>Get OpenMW</b><small>openmw.org (free). Install it, run its Launcher once, then come back.</small></button>`;
  const b = $('#omwbtn'); if (b) b.classList.toggle('warn', !found);
}
$('#omwbtn').onclick = e => { e.stopPropagation(); if (typeof topMenusClose === 'function') topMenusClose('omwmenu'); const m = $('#omwmenu'); const show = m.style.display !== 'block'; m.style.display = show ? 'block' : 'none'; if (show) omwRefresh(); };
document.addEventListener('click', e => { if (!e.target.closest('#omwmenu')) $('#omwmenu').style.display = 'none'; });
$('#omwmenu').addEventListener('click', async e => {
  const b = e.target.closest('[data-omw]'); if (!b) return;
  const a = b.dataset.omw; $('#omwmenu').style.display = 'none';
  try {
    if (a === 'menu'){ if (await gameStart('/api/openmw/start', {mode: 'menu'})) toast('Starting OpenMW…'); }
    else if (a === 'opts') launchModal();
    else if (a === 'settings') omsShow();
    else if (a === 'settingscfg'){ const r = await post('/api/openmw/settings/open', {}); toast('Opening ' + r.path + '…'); }
    else if (a === 'launcher'){ await post('/api/openmw/start', {mode: 'launcher'}); toast('Opening OpenMW\'s Launcher…'); }
    // (straight into the Place panel's "Pick a spot": it only opened the map with a hint, and on the map already it seemed
    // to do nothing, the user 2026-11-02)
    else if (a === 'here'){ showView('world'); setTimeout(() => { if (typeof setMode === 'function') setMode('play'); }, 250); }
    else if (a === 'order') showView('plugins');
    else if (a === 'get') window.open('https://openmw.org/downloads/', '_blank');
    else if (a === 'pick'){
      toast('Choose OpenMW\'s folder in the window that opens…');
      const r = await post('/api/openmw/pick', {});
      if (r.ok){ toast('Using OpenMW in ' + r.install + '. Reading your game data…'); setTimeout(poll, 300); }
    }
  } catch (err){ toast(err.message, true); }
});
omwRefresh();

// ---------- OpenMW's own settings (settings.cfg): the popular ones first, every one searchable ----------
const OMS = {d: null, tab: 'popular', q: '', edits: {}};
async function omsShow(){
  let d;
  try { d = await api('/api/openmw/settings'); } catch (e){ return toast(e.message, true); }
  OMS.d = d; OMS.edits = {};
  const bg = document.createElement('div'); bg.className = 'modal-bg'; OMS.bg = bg;
  bg.innerHTML = `<style>.oms-sec>summary{cursor:pointer;padding:7px 2px;border-bottom:1px solid var(--line);font-size:13px}.oms-sec>summary .msg{font-size:11.5px;margin-left:4px}.oms-sec[open]>summary{margin-bottom:2px}</style>
    <div class="modal" style="width:min(820px,96vw);max-height:90vh;display:flex;flex-direction:column"><h2>OpenMW settings</h2>
    <div class="msg">In ${esc(d.path)}${d.exists ? '' : ' (not made yet: OpenMW makes it the first time you change a setting)'}. Only what you change from OpenMW's own defaults is written there.</div>
    ${d.running ? '<div class="msg err" style="margin-top:4px">The game is running: close it first, as OpenMW writes this file again when it quits.</div>' : ''}
    ${d.defaults_found ? '' : '<div class="msg err" style="margin-top:4px">OpenMW\'s list of settings (defaults.bin) wasn\'t found in its folder. Open settings.cfg to change it by hand.</div>'}
    <div style="display:flex;gap:6px;align-items:center;margin:8px 0">
      <button class="btn sm" data-omst="popular">Popular</button><button class="btn sm" data-omst="all">All settings</button><button class="btn sm" data-omst="changed">Changed</button>
      <input class="inp" id="oms-q" placeholder="Search settings and what they do…" style="flex:1" autocomplete="off"></div>
    <div id="oms-list" style="flex:1;overflow:auto;min-height:200px;border:1px solid var(--line);border-radius:8px;padding:4px 8px"></div>
    <div class="foot"><button class="btn" id="oms-file" title="settings.cfg in your text editor">Open settings.cfg</button><span class="msg" id="oms-msg" style="flex:1"></span>
      <button class="btn" id="oms-close">Close</button><button class="btn primary" id="oms-save" disabled>Save changes</button></div></div>`;
  document.body.appendChild(bg);
  const q = s => bg.querySelector(s);
  bg.querySelectorAll('[data-omst]').forEach(b => b.onclick = () => { OMS.tab = b.dataset.omst; omsDraw(); });
  q('#oms-q').oninput = e => { OMS.q = e.target.value; if (OMS.q && OMS.tab === 'popular') OMS.tab = 'all'; omsDraw(); };
  q('#oms-close').onclick = () => { if (Object.keys(OMS.edits).length && !confirm('Close without saving your changes?')) return; bg.remove(); };
  q('#oms-file').onclick = async () => { try { const r = await post('/api/openmw/settings/open', {}); toast('Opening ' + r.path + '…'); } catch (e){ toast(e.message, true); } };
  q('#oms-save').onclick = omsSave;
  omsDraw();
}
function omsKey(r){ return r.section + '|' + r.key; }
function omsDraw(){
  const d = OMS.d, box = OMS.bg && OMS.bg.querySelector('#oms-list'); if (!box) return;
  OMS.bg.querySelectorAll('[data-omst]').forEach(b => b.classList.toggle('primary', b.dataset.omst === OMS.tab));
  const by = {}; d.settings.forEach(r => { by[omsKey(r).toLowerCase()] = r; });
  let rows;
  if (OMS.tab === 'popular') rows = d.popular.map(([s, k]) => by[(s + '|' + k).toLowerCase()]).filter(Boolean);
  else if (OMS.tab === 'changed') rows = d.settings.filter(r => r.changed || OMS.edits[omsKey(r)] != null);
  else rows = d.settings;
  const ql = OMS.q.trim().toLowerCase();
  if (ql) rows = rows.filter(r => (r.section + ' ' + r.key + ' ' + r.help).toLowerCase().includes(ql));
  const val = r => OMS.edits[omsKey(r)] != null ? OMS.edits[omsKey(r)] : r.value;
  const cap = s => s.charAt(0).toUpperCase() + s.slice(1);
  const ctl = (r, n) => {
    const v = val(r);
    if (r.kind === 'bool') return `<input type="checkbox" data-oms="${n}" ${v === 'true' ? 'checked' : ''}>`;
    if (r.choices) return `<select class="inp" data-oms="${n}" style="width:auto">${r.choices.map(([c, l]) => `<option value="${esc(c)}" ${c === v ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select>`;
    const num = r.kind === 'int' || r.kind === 'float';
    return `<input class="inp ${num ? 'num' : ''}" data-oms="${n}" value="${esc(v)}" style="width:${num ? '110px' : '220px'}">`;
  };
  const mineOf = r => r.changed || OMS.edits[omsKey(r)] != null;
  const rowHtml = (r, n) => `<div style="display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 12px;align-items:center;padding:5px 0;border-bottom:1px solid var(--line)">
      <div><b>${esc(cap(r.key))}</b>${OMS.tab === 'popular' ? ` <span class="msg">${esc(r.section)}</span>` : ''}${mineOf(r) ? ' <span class="mine">changed</span>' : ''}${r.new_in ? ` <span class="mine" style="background:var(--gold);color:#111" title="A setting OpenMW ${esc(r.new_in)} added">new in ${esc(r.new_in)}</span>` : ''}
        ${r.help ? `<div class="msg" style="font-size:11.5px;white-space:pre-line">${esc(r.help)}</div>` : ''}</div>
      <div style="display:flex;gap:6px;align-items:center">${ctl(r, n)}${val(r) !== r.default ? `<button class="btn sm" data-omsd="${n}" title="Back to OpenMW's default (${esc(r.default)})">↺</button>` : ''}</div></div>`;
  let h = '';
  if (OMS.tab === 'popular'){
    OMS.rows = rows;
    h = rows.map(rowHtml).join('');
  } else {
    // (each of settings.cfg's sections under its own heading, by name, folded unless opened or searched;
    // the user 2026-10-30: one long list was hard to find your way round)
    const secs = {};
    rows.forEach(r => (secs[r.section] = secs[r.section] || []).push(r));
    const names = Object.keys(secs).sort((a, b) => a.localeCompare(b));
    OMS.rows = []; OMS.open = OMS.open || new Set();
    const openAll = !!ql || OMS.tab === 'changed' || names.length === 1;
    h = names.map(s => {
      const list = secs[s], nm = list.filter(mineOf).length;
      const body = list.map(r => { OMS.rows.push(r); return rowHtml(r, OMS.rows.length - 1); }).join('');
      return `<details class="oms-sec" data-omss="${esc(s)}" ${openAll || OMS.open.has(s) ? 'open' : ''}>
        <summary><b>${esc(s)}</b> <span class="msg">${list.length}${nm ? ` · <span class="mine">${nm} changed</span>` : ''}</span></summary>${body}</details>`;
    }).join('');
  }
  box.innerHTML = h || '<div class="msg" style="padding:10px">No settings match.</div>';
  box.querySelectorAll('details[data-omss]').forEach(dt => dt.ontoggle = () => {
    if (OMS.q.trim() || OMS.tab === 'changed') return;
    dt.open ? OMS.open.add(dt.dataset.omss) : OMS.open.delete(dt.dataset.omss);
  });
  const set = (n, v) => { const r = OMS.rows[n]; if (v === r.value) delete OMS.edits[omsKey(r)]; else OMS.edits[omsKey(r)] = v; omsCount(); };
  box.querySelectorAll('[data-oms]').forEach(el => {
    const n = +el.dataset.oms;
    el.onchange = () => { set(n, el.type === 'checkbox' ? (el.checked ? 'true' : 'false') : el.value.trim()); if (el.type !== 'text') omsDraw(); };
  });
  box.querySelectorAll('[data-omsd]').forEach(b => b.onclick = () => { const r = OMS.rows[+b.dataset.omsd]; set(+b.dataset.omsd, r.default); omsDraw(); });
  omsCount();
}
function omsCount(){
  const n = Object.keys(OMS.edits).length, b = OMS.bg && OMS.bg.querySelector('#oms-save');
  if (b){ b.disabled = !n; b.textContent = n ? `Save ${n} change${n === 1 ? '' : 's'}` : 'Save changes'; }
}
async function omsSave(){
  const changes = Object.entries(OMS.edits).map(([k, value]) => { const [section, key] = k.split('|'); return {section, key, value}; });
  try {
    const r = await post('/api/openmw/settings', {changes});
    OMS.d = await api('/api/openmw/settings'); OMS.edits = {}; omsDraw();
    const m = OMS.bg.querySelector('#oms-msg'); if (m) m.textContent = `Saved ${r.changed} setting${r.changed === 1 ? '' : 's'}${r.backup ? '; the old file is kept beside it' : ''}. They take effect the next time the game starts.`;
  } catch (e){ toast(e.message, true); }
}

// ---------- how the game is started: options, saved or picked for one start ----------
function launchForm(L){
  return `${L.presets.map(p => `<label style="display:flex;gap:8px;align-items:flex-start;margin:6px 0"><input type="checkbox" data-lp="${esc(p.key)}" ${L.on.includes(p.key) ? 'checked' : ''} style="margin-top:3px">
      <span><b>${esc(p.label)}</b><br><span class="msg">${esc(p.help)}</span></span></label>`).join('')}
    <details ${L.args || L.env ? 'open' : ''} style="margin-top:8px"><summary>Your own options</summary>
      <label>Extra OpenMW options</label><input class="inp" id="lp-args" value="${esc(L.args)}" placeholder="e.g. --script-console">
      <div class="msg">Added to the command that starts ${osw('exe')}, as you'd type them after it.</div>
      <label>Settings (environment variables), one per line</label><textarea class="inp" id="lp-env" rows="3" placeholder="NAME=value">${esc(L.env)}</textarea>
      <div class="msg">${osw('linux') ? 'Like the NAME=value before a command in a terminal.' : 'Like the "set NAME=value" in a shortcut that starts OpenMW through cmd.'}</div></details>`;
}
function launchRead(bg){
  return {on: [...bg.querySelectorAll('[data-lp]')].filter(c => c.checked).map(c => c.dataset.lp),
    args: bg.querySelector('#lp-args').value, env: bg.querySelector('#lp-env').value};
}
async function launchModal(){
  const L = await api('/api/launch');
  const bg = document.createElement('div'); bg.className = 'modal-bg';
  bg.innerHTML = `<div class="modal" style="width:min(560px,94vw)"><h2>Game start options</h2>
    <div class="msg">Used whenever the Workshop starts OpenMW (Start the game, Play here, the clean test).</div>
    ${launchForm(L)}
    <label style="display:flex;gap:8px;margin-top:10px"><input type="checkbox" id="lp-ask" ${L.ask ? 'checked' : ''}> Ask me each time I start the game</label>
    <div class="actions"><button class="btn primary" id="lp-save">Save</button><button class="btn" id="lp-no">Cancel</button><span class="msg" id="lp-msg"></span></div></div>`;
  document.body.appendChild(bg);
  bg.querySelector('#lp-no').onclick = () => bg.remove();
  bg.querySelector('#lp-save').onclick = async () => {
    try { await post('/api/launch', Object.assign(launchRead(bg), {ask: bg.querySelector('#lp-ask').checked})); bg.remove(); toast('Saved. The next start of the game uses these options.'); }
    catch (e){ const m = bg.querySelector('#lp-msg'); m.className = 'msg err'; m.textContent = e.message; }
  };
}
// Start the game through the Workshop: when "ask me each time" is on, the options come up first.
// Returns the server's answer, or null when cancelled. With changes unsaved the game plays them from a test copy
// (the mod's own file stays as saved): said once it starts.
async function gameStart(url, body){
  const r = await gameStart1(url, body);
  if (r && r.test_copy) setTimeout(() => toast('Playing your unsaved changes. Your mod\'s file stays as saved until you Save.'), 4000);
  return r;
}
async function gameStart1(url, body){
  let L = null;
  try { L = await api('/api/launch'); } catch (e){}
  if (!L || !L.ask) return await post(url, body);
  return await new Promise((resolve, reject) => {
    const bg = document.createElement('div'); bg.className = 'modal-bg';
    bg.innerHTML = `<div class="modal" style="width:min(560px,94vw)"><h2>▶ Start the game</h2>${launchForm(L)}
      <label style="display:flex;gap:8px;margin-top:10px"><input type="checkbox" id="lp-keep"> Use these next time too</label>
      <div class="actions"><button class="btn primary" id="lp-go">Start</button><button class="btn" id="lp-no">Cancel</button></div></div>`;
    document.body.appendChild(bg);
    bg.querySelector('#lp-no').onclick = () => { bg.remove(); resolve(null); };
    bg.querySelector('#lp-go').onclick = async () => {
      const launch = launchRead(bg);
      try {
        if (bg.querySelector('#lp-keep').checked) await post('/api/launch', Object.assign({}, launch, {ask: true}));
        bg.remove();
        resolve(await post(url, Object.assign({}, body, {launch})));
      } catch (e){ bg.remove(); reject(e); }
    };
  });
}
