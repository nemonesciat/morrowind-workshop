// ---------- Conflicts between plugins, in the Health check (conflicts.py) ----------
// A record more than one plugin changes, where a later plugin undoes an earlier one's change or both change the same
// thing: found on asking (a second or so), listed with what is lost to whom, each record's versions side by side, and
// a merged patch that keeps every change where they don't touch the same thing. Ground and places replaced by a later
// plugin are counted apart: that is mostly meant (a landmass over a sea floor).
const CFX = {res: null, busy: false};
const CFX_KINDS = {LAND: 'Ground', CELL: 'Places', PGRD: 'Path grids'};

function conflictsHtml(){
  const r = CFX.res;
  let h = `<h3 style="margin-top:28px;color:var(--muted);font-weight:500">Conflicts between plugins</h3>
    <p class="lead" style="font-size:12.5px">Where two plugins change the same record, the game uses only the last one. Here is what that loses: a change
    a later plugin undoes, or the same thing changed two ways. Your own mod is left out (Get ready to share covers it).</p>`;
  if (CFX.busy) return h + '<div class="msg"><span class="spin"></span>Comparing every record more than one plugin changes…</div>';
  if (!r) return h + '<button class="btn primary" id="cf-go">🔍 Find conflicts</button>';
  if (r.error) return h + `<div class="msg err">${esc(r.error)}</div><button class="btn" id="cf-go">↻ Try again</button>`;
  const settled = r.items.filter(i => i.patched).length;
  h += `<div class="actions" style="margin-bottom:8px;display:flex;gap:6px;flex-wrap:wrap;align-items:center">
      <button class="btn sm" id="cf-go">↻ Look again</button>
      ${r.mergeable ? `<button class="btn sm primary" id="cf-patch" title="One plugin, loaded last, that keeps each plugin's change where a later one would undo it">🧩 ${r.patch_on ? 'Make the merged patch again…' : 'Make a merged patch…'}</button>` : ''}
      ${r.items.length ? '<button class="btn sm" id="cf-copy" title="The list as plain text">⧉ Copy list</button>' : ''}
      <span class="msg">${r.records ? `${fmtN(r.records - r.expected.reduce((a, g) => a + g.n, 0))} record${r.records === 1 ? '' : 's'} lose something${r.mergeable ? `; ${fmtN(r.mergeable)} can be settled by a merged patch` : ''}${settled ? ` (${fmtN(settled)} settled by it now)` : ''}.` : 'Nothing is lost between your plugins.'}</span></div>`;
  for (const g of r.expected || []){
    const pairs = g.pairs.map(p => `${p.loser} under ${p.winner} (${fmtN(p.n)})`).join('; ');
    h += `<div class="msg" style="margin:4px 0" title="${esc(pairs)}">${esc(CFX_KINDS[g.type] || g.type)}: ${fmtN(g.n)} where a later plugin's replaces an earlier one's. Usually meant${g.type === 'LAND' ? ', a landmass laid over a sea floor' : ''}; point here for which.</div>`;
  }
  if (r.items.length){
    h += `<table class="t" style="margin-top:8px"><tr><th>Record</th><th>Used</th><th>What's lost</th><th></th></tr>` + r.items.map(it => {
      const lost = it.lost.map(([p, f]) => p.startsWith('(') ? 'entries added or taken away by more than one' : `${esc(p)}'s ${esc(f.join(', '))}, undone`);
      const over = it.over.map(([p, f]) => `${esc(p)}'s ${esc(f.join(', '))}, changed again`);
      const state = it.patched ? '<span class="sev-ok" title="The merged patch keeps both changes">✓ patched</span>'
        : it.merge ? '<span class="sev-info" title="A merged patch can keep both changes">can merge</span>'
        : '<span class="msg" title="Both change the same thing: the later one wins. Choose by load order, or change it in your own mod">choose</span>';
      return `<tr><td><span class="lnk" data-cfcmp="${it.i}" title="Every version side by side">${esc(S.typeLabels[it.type] || it.type)} ${esc(it.id)}</span></td>
        <td class="path">${esc(it.winner)}</td><td>${[...lost, ...over].join('<br>')}</td><td style="white-space:nowrap">${state}</td></tr>`;
    }).join('') + `</table>${r.listed > r.items.length ? `<div class="msg">The first ${fmtN(r.items.length)} of ${fmtN(r.listed)}.</div>` : ''}`;
  }
  return h;
}

function conflictsDraw(){ const w = $('#conflictwrap'); if (w) w.innerHTML = conflictsHtml(); }

async function conflictsFind(){
  CFX.busy = true; conflictsDraw();
  try { CFX.res = await post('/api/conflicts', {limit: 400}); }
  catch (e){ CFX.res = {error: e.message}; }
  CFX.busy = false; conflictsDraw();
}

function conflictsText(){
  const r = CFX.res; if (!r || !r.items) return '';
  return ['Conflicts between plugins', ...r.items.map(it => `  ${it.type}\t${it.id}\t${it.winner}\t` +
    [...it.lost.map(([p, f]) => `${p}: ${f.join(', ')} undone`), ...it.over.map(([p, f]) => `${p}: ${f.join(', ')} changed again`)].join('; ') +
    (it.patched ? '\tpatched' : it.merge ? '\tcan merge' : ''))].join('\n');
}

// one record's versions side by side, what differs from the first marked
async function conflictsCompare(i){
  let r;
  try { r = await post('/api/conflicts/compare', {i}); } catch (e){ toast(e.message, true); return; }
  const bg = document.createElement('div'); bg.className = 'modal-bg';
  bg.innerHTML = `<div class="modal" style="width:min(${240 + r.columns.length * 220}px,96vw)"><h2>${esc(S.typeLabels[r.type] || r.type)} ${esc(r.id)}</h2>
    <p class="msg">Every file that has it, in load order: the last one is what the game uses. A changed field is marked.</p>
    <div style="overflow:auto;max-height:64vh"><table class="t cf-cmp"><tr><th></th>${r.columns.map((c, n) => `<th${n === r.columns.length - 1 ? ' style="color:var(--gold2)"' : ''}>${esc(c.plugin)}${c.mine ? ' (your mod)' : ''}</th>`).join('')}</tr>
    ${r.rows.map(row => `<tr><td class="ty">${esc(row.field)}</td>${row.values.map((v, n) => `<td${row.differs[n] ? ' class="cf-diff"' : ''}>${v == null ? '<span class="msg">—</span>' : esc(String(v))}</td>`).join('')}</tr>`).join('')}</table></div>
    <div class="foot"><button class="btn" id="cfc-open">Open in Browse</button><button class="btn primary" id="cfc-x">Close</button></div></div>`;
  document.body.appendChild(bg);
  bg.onclick = e => { if (e.target === bg) bg.remove(); };
  bg.querySelector('#cfc-x').onclick = () => bg.remove();
  bg.querySelector('#cfc-open').onclick = () => { bg.remove(); showView('browse'); openRecord(i, true); };
}

async function conflictsPatchModal(){
  const bg = document.createElement('div'); bg.className = 'modal-bg';
  bg.innerHTML = `<div class="modal" style="width:min(560px,94vw)"><h2>Merged patch</h2><div id="cfp-body"><span class="spin"></span> Looking…</div>
    <div class="msg err" id="cfp-err" style="margin-top:8px"></div>
    <div class="foot"><button class="btn" id="cfp-cancel">Cancel</button><button class="btn primary" id="cfp-ok" disabled>Make it</button></div></div>`;
  document.body.appendChild(bg);
  const q = s => bg.querySelector(s), close = () => bg.remove();
  q('#cfp-cancel').onclick = close; bg.onclick = e => { if (e.target === bg) close(); };
  let pv;
  try { pv = await post('/api/conflicts/patch', {preview: true}); } catch (e){ q('#cfp-body').innerHTML = ''; q('#cfp-err').textContent = e.message; return; }
  if (!pv.records){ q('#cfp-body').innerHTML = `<p class="msg">${esc(pv.note || 'Nothing to merge.')}</p>`; return; }
  q('#cfp-body').innerHTML = `<p class="msg">One plugin, <b>${esc(pv.file)}</b>, loaded after all the others, holding ${fmtN(pv.records)} record${pv.records === 1 ? '' : 's'}
      (${pv.kinds.map(([k, n]) => `${esc(S.typeLabels[k] || k)} ${fmtN(n)}`).join(', ')}): each the last plugin's, with the changes earlier plugins made to other fields kept,
      and levelled lists with every plugin's added and removed entries. Nothing of your plugins is changed.</p>
    <p class="msg">It needs ${pv.masters.map(esc).join(', ')}. Make it again after changing the load order.</p>
    <label style="display:flex;gap:6px;align-items:center;margin-top:8px"><input type="checkbox" id="cfp-on" checked> Put it last in the load order (openmw.cfg is backed up first)</label>
    <p class="msg" style="margin-top:6px">Into: ${esc(pv.folder)}</p>`;
  q('#cfp-ok').disabled = false;
  q('#cfp-ok').onclick = async () => {
    q('#cfp-ok').disabled = true; q('#cfp-err').textContent = '';
    try {
      const r = await post('/api/conflicts/patch', {enable: q('#cfp-on').checked});
      close(); toast(`${r.file}: ${fmtN(r.records)} records${r.enabled ? ', last in the load order' : ''}. Reading the game again…`);
      for (let k = 0; k < 120; k++){ await new Promise(res => setTimeout(res, 1000)); try { if ((await api('/api/status')).state === 'ready') break; } catch (e){} }
      CFX.res = null; loadHealth(); conflictsFind();
    } catch (e){ q('#cfp-err').textContent = e.message; q('#cfp-ok').disabled = false; }
  };
}

(function conflictsCss(){
  const c = document.createElement('style');
  c.textContent = `.cf-cmp td{vertical-align:top;max-width:260px;word-break:break-word}.cf-cmp td.cf-diff{background:color-mix(in srgb,var(--gold) 16%,transparent);color:var(--text)}`;
  document.head.appendChild(c);
})();

document.addEventListener('click', e => {
  if (!e.target.closest('#healthwrap, .cf-cmp')) return;
  if (e.target.closest('#cf-go')){ conflictsFind(); return; }
  if (e.target.closest('#cf-patch')){ conflictsPatchModal(); return; }
  if (e.target.closest('#cf-copy')){ healthCopy(conflictsText().replace(/\n/g, '\r\n'), 'the list'); return; }
  const c = e.target.closest('[data-cfcmp]'); if (c){ conflictsCompare(+c.dataset.cfcmp); return; }
});
