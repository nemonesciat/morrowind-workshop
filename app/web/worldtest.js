// ---------- World tests on the Health check page (worldtest.py): the old editor's World Testing menu ----------
// Doors to nowhere, interiors with no way out, land seams, meshes that won't load, topics of two kinds, places people
// walk with no path grid, masters changed since a plugin was made, and IDs used twice. Your mod at once; the whole
// load order in the background.
const WT = {d: null, busy: false, scope: null, prog: null, t: null};

const WT_TESTS = [
  ['doors', 'Doors that lead nowhere', r => `<b>${esc(r.place)}</b>: ${esc(r.id)} leads to "${esc(r.to)}", which doesn't exist`, r => r.cell],
  ['no_way_out', 'Interiors with no door out', r => `<b>${esc(r.place)}</b> (${fmtN(r.things)} things): no door leads out, so the player can only leave by magic or a script`, r => r.cell],
  ['seams', 'Seams in the land', r => `${esc(r.cell.slice(1))} and ${esc(r.to.slice(1))}: the ${r.side === 'east' ? 'east' : 'north'} edge steps by up to ${fmtN(r.gap)} at ${r.points} point${r.points === 1 ? '' : 's'}`, r => r.cell],
  ['models', 'Meshes that won\'t load', r => `<span class="path">${esc(r.mesh)}</span>: ${esc(r.why)}`, null],
  ['topics', 'Topics given two kinds', r => `<b>${esc(r.topic)}</b>: ${Object.entries(r.kinds).map(([k, p]) => `${esc(k)} in ${esc(p.join(', '))}`).join('; ')}`, null],
  ['pathgrids', 'People walk, but no path grid', r => `<b>${esc(r.place)}</b>: ${esc(r.who.join(', '))}${r.n > r.who.length ? ` and ${r.n - r.who.length} more` : ''} wander${r.n === 1 ? 's' : ''} or travel${r.n === 1 ? 's' : ''} here`, r => r.cell],
  ['masters', 'Made against another version of a master', r => `<b>${esc(r.plugin)}</b> was made with a ${esc(r.master)} of ${fmtN(r.was)} bytes; yours is ${fmtN(r.now)}`, null],
  ['ids', 'IDs used twice in your mod', r => r.what === 'line ID' ? `Line ID ${esc(r.id)} in ${esc(r.where)}` : `<b>${esc(r.where)}</b>: ${r.n} reference number${r.n === 1 ? '' : 's'} used twice`, r => r.cell || null]];

function wtHtml(){
  const mod = S.summary && S.summary.project;
  let h = `<h3 style="margin-top:28px;color:var(--muted);font-weight:500">World tests</h3>
    <p class="lead" style="font-size:12.5px">Doors, ways out, land seams, meshes, topics, path grids, masters and IDs, tested over ${mod ? 'your mod or ' : ''}the whole load order. Click a place to go there. Nothing is changed.</p>
    <div class="acts" style="margin-bottom:8px">${mod ? '<button class="btn" id="wt-mine">Test my mod</button>' : ''}<button class="btn" id="wt-all" title="Every place and plugin: a minute or two">Test the whole load order</button></div>`;
  if (WT.busy) return h + `<div class="msg" id="wt-res"><span class="spin"></span> Testing${WT.prog && WT.prog.step ? `: ${esc(WT.prog.step)} ${WT.prog.total ? `${fmtN(WT.prog.done)} of ${fmtN(WT.prog.total)}` : ''}` : '…'}</div>`;
  if (!WT.d) return h;
  if (WT.d.state === 'error') return h + `<div class="msg err" id="wt-res">${esc(WT.d.error)}</div>`;
  const D = WT.d;
  h += `<div id="wt-res"><div class="msg" style="margin-bottom:6px">${D.scope === 'mine' ? 'Your mod' : 'The whole load order'}, in ${D.seconds} s.</div>`;
  for (const [k, title, line, go] of WT_TESTS){
    const rows = D[k] || [], n = D.counts[k] || 0;
    if (k === 'masters' && D.scope === 'mine') continue;
    h += `<details class="issue ${n ? 'warning' : 'info'}"><summary><span class="k sev-${n ? 'warning' : 'ok'}">${n ? fmtN(n) : '✓'}</span><span class="d">${esc(title)}</span></summary>`
      + (rows.length ? `<div class="body">${rows.map(r => `<div style="padding:2px 0">${line(r)}${go && go(r) ? ` <span class="lnk" data-wtgo="${esc(go(r))}">Go to</span>` : ''}</div>`).join('')}${n > rows.length ? `<div class="more">The first ${fmtN(rows.length)} of ${fmtN(n)}.</div>` : ''}</div>` : '<div class="body msg">None.</div>')
      + '</details>';
  }
  return h + '</div>';
}
function wtDraw(){ const w = $('#worldtestwrap'); if (w) w.innerHTML = wtHtml(); }
async function wtRun(scope, again){
  clearTimeout(WT.t); WT.busy = true; WT.scope = scope; wtDraw();
  let r;
  try { r = await api('/api/worldtest?' + new URLSearchParams({scope, again: again ? '1' : ''})); }
  catch (e){ WT.busy = false; WT.d = {state: 'error', error: e.message}; wtDraw(); return; }
  if (r.state === 'running'){ WT.prog = r; wtDraw(); WT.t = setTimeout(() => wtRun(scope, false), 800); return; }
  WT.busy = false; WT.prog = null; WT.d = r; wtDraw();
}
document.addEventListener('click', e => {
  const t = e.target;
  if (t.closest('#wt-mine')) return wtRun('mine', true);
  if (t.closest('#wt-all')) return wtRun('all', true);
  const g = t.closest('[data-wtgo]');
  if (g){ showView('world'); worldOpen(g.dataset.wtgo); }
});
