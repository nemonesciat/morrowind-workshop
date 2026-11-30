// ---------- File › Records as text… (textio.py) and File › Merge several plugins… ----------
const TIO_KINDS = [['WEAP', 'Weapons'], ['ARMO', 'Armour'], ['CLOT', 'Clothing'], ['MISC', 'Miscellaneous items'], ['BOOK', 'Books'],
  ['ALCH', 'Potions'], ['INGR', 'Ingredients'], ['APPA', 'Apparatus'], ['LOCK', 'Lockpicks'], ['PROB', 'Probes'], ['REPA', 'Repair items'],
  ['LIGH', 'Lights'], ['NPC_', 'People'], ['CREA', 'Creatures'], ['SPEL', 'Spells'], ['ENCH', 'Enchantments'], ['ACTI', 'Activators'],
  ['CONT', 'Containers'], ['DOOR', 'Doors'], ['STAT', 'Statics'], ['FACT', 'Factions'], ['CLAS', 'Classes'], ['RACE', 'Races'],
  ['SKIL', 'Skills'], ['MGEF', 'Magic effects'], ['GMST', 'Game settings'], ['GLOB', 'Global variables'], ['REGN', 'Regions'],
  ['SOUN', 'Sounds'], ['BSGN', 'Birthsigns']];

function tioModal(){
  if (document.querySelector('#tio-modal')) return;
  const bg = document.createElement('div'); bg.className = 'modal-bg';
  bg.innerHTML = `<div class="modal" id="tio-modal" style="width:min(720px,94vw)"><h2>Records as text</h2>
    <div class="msg">One kind of record as a table: an ID, then names, models and numbers, a tab between each. Open it in a spreadsheet, change it, and read it back: only what changed is changed, as one Undo.</div>
    <div class="two" style="align-items:center"><select class="inp" id="tio-kind">${TIO_KINDS.map(([k, l]) => `<option value="${k}">${esc(l)}</option>`).join('')}</select>
      <label class="msg" style="white-space:nowrap"><input type="checkbox" id="tio-mine"> Only my mod's</label>
      <button class="btn" id="tio-export">Export…</button></div>
    <h3 style="margin:12px 0 4px">Read back</h3>
    <textarea class="inp code" id="tio-text" style="min-height:140px" placeholder="Paste the table here, or open the file below"></textarea>
    <div class="actions" style="align-items:center"><input type="file" id="tio-file" accept=".txt,.tsv,.csv,text/plain"><span style="flex:1"></span>
      <button class="btn" id="tio-dry">Check what would change</button><button class="btn primary" id="tio-go">Read it into my mod</button></div>
    <div id="tio-res" class="msg" style="max-height:30vh;overflow:auto"></div>
    <div class="foot"><button class="btn" id="tio-x">Close</button></div></div>`;
  document.body.appendChild(bg);
  $('#tio-x').onclick = () => bg.remove();
  $('#tio-export').onclick = async () => {
    const tag = $('#tio-kind').value;
    try {
      const r = await post('/api/textio/export', {tag, mine: $('#tio-mine').checked});
      if (!r.rows) return toast('None of those to export.', true);
      const name = (TIO_KINDS.find(k => k[0] === tag) || [tag, tag])[1].toLowerCase().replace(/\s+/g, '_');
      if (typeof loDownload === 'function') loDownload(`${name}.txt`, r.text);
      toast(`${fmtN(r.rows)} records, ${r.columns.length} columns each.`);
    } catch (e){ toast(e.message, true); }
  };
  $('#tio-file').onchange = e => { const f = e.target.files[0]; if (!f) return; f.text().then(t => { $('#tio-text').value = t; }); };
  const run = async dry => {
    if (!await needProject()) return;
    let r;
    try { r = await post('/api/textio/import', {tag: $('#tio-kind').value, text: $('#tio-text').value, dry}); }
    catch (e){ $('#tio-res').innerHTML = `<div class="err">${esc(e.message)}</div>`; return; }
    $('#tio-res').innerHTML = `<div><b>${fmtN(r.changed)}</b> record${r.changed === 1 ? '' : 's'} ${dry ? 'would change' : 'changed'}, ${fmtN(r.same)} the same.</div>`
      + (r.unknown.length ? `<div class="prob">No record called: ${esc(r.unknown.slice(0, 20).join(', '))}${r.unknown.length > 20 ? '…' : ''}</div>` : '')
      + r.bad.map(b => `<div class="prob">${esc(b)}</div>`).join('')
      + r.changes.slice(0, 60).map(([id, c, a, b]) => `<div>${esc(id)}: ${esc(c)} ${esc(String(a))} → <b>${esc(String(b))}</b></div>`).join('')
      + (r.changes.length > 60 ? `<div>…and ${fmtN(r.changes.length - 60)} more.</div>` : '');
    if (!dry && r.changed){ toast(`Read ${r.changed} records into your mod. One Undo puts them back.`); afterChange(); }
  };
  $('#tio-dry').onclick = () => run(true);
  $('#tio-go').onclick = () => run(false);
}

// several plugins of the load order merged into the open mod, one after another (the old editor's Combine)
async function mergeManyModal(){
  if (document.querySelector('#mm-modal')) return;
  let lo; try { lo = await api('/api/loadorder'); } catch (e){ return toast(e.message, true); }
  const mine = S.summary && S.summary.project && (S.summary.project.plugin || '').toLowerCase();
  const rows = (lo.enabled || []).filter(r => r.found && r.folder && ['esp', 'omwaddon'].includes(r.kind) && r.name.toLowerCase() !== mine);
  const bg = document.createElement('div'); bg.className = 'modal-bg';
  bg.innerHTML = `<div class="modal" id="mm-modal" style="width:min(560px,94vw)"><h2>Merge several plugins</h2>
    <div class="msg">Tick the plugins to add to this mod, in load order: each is merged as Merge a plugin file does (where two change the same thing, the later wins). The files themselves are only read. A backup of the mod is kept first.</div>
    <div style="max-height:46vh;overflow:auto;margin-top:8px">${rows.map((r, n) => `<label class="msg" style="display:flex;gap:6px;padding:2px 0"><input type="checkbox" data-mmn="${n}"> ${esc(r.name)}</label>`).join('') || '<div class="msg">No plugins to merge.</div>'}</div>
    <div id="mm-res" class="msg"></div>
    <div class="foot"><button class="btn" id="mm-x">Cancel</button><button class="btn primary" id="mm-go">Merge the ticked</button></div></div>`;
  document.body.appendChild(bg);
  $('#mm-x').onclick = () => bg.remove();
  $('#mm-go').onclick = async () => {
    const pick = [...bg.querySelectorAll('[data-mmn]:checked')].map(c => rows[+c.dataset.mmn]);
    if (!pick.length) return toast('Tick at least one.', true);
    if (!await needProject()) return;
    $('#mm-go').disabled = true;
    const done = [];
    for (const r of pick){
      $('#mm-res').innerHTML = `<span class="spin"></span> Merging ${esc(r.name)}…`;
      try { await post('/api/project/merge', {path: r.folder + '/' + r.name}); done.push(r.name); }
      catch (e){ $('#mm-res').innerHTML = `<div class="prob">${esc(r.name)}: ${esc(e.message)}</div>${done.length ? `<div>Merged before it: ${esc(done.join(', '))}</div>` : ''}`; $('#mm-go').disabled = false; afterChange(); return; }
    }
    bg.remove(); toast(`Merged ${done.length} plugin${done.length === 1 ? '' : 's'} into your mod.`); afterChange();
  };
}
