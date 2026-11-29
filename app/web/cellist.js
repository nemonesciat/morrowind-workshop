// The Cells list: every place in the load order, interiors or outdoor cells, in a panel of the World map, as the old
// editor's cell list had it. Double-click a row (or Enter) to open the place; right-click for more. Sorted by a
// click on a column, filtered by the box, loaded more as it is scrolled. The user, 2026-11-28: "is there a cell list".
// (it borrows the Object lists' look and column dragging: objlists.js)
const CL_KINDS = [['interior', 'Interiors'], ['exterior', 'Outdoor cells'], ['', 'All places']];

function clState(it){
  if (!it.state.loaded){
    try { Object.assign(it.state, JSON.parse(localStorage.getItem('ws-cellist') || '{}')); } catch (e){}
    it.state.loaded = true;
  }
  const st = it.state;
  if (st.kind == null) st.kind = 'interior';
  if (st.sort == null) st.sort = 'id';
  return st;
}
function clKeep(it){
  const {kind, sort, q, mine, cols} = it.state;
  try { localStorage.setItem('ws-cellist', JSON.stringify({kind, sort, q, mine, cols})); } catch (e){}
}

// the place's key, as the map opens it: an interior by its name, an outdoor cell by its grid ("Balmora (-3, -2)")
function clKey(x){
  if (x.extra === 'interior') return x.id.toLowerCase();
  const m = /\((-?\d+), (-?\d+)\)$/.exec(x.id);
  return m ? extKey(+m[1], +m[2]) : '';
}

function clRender(it){
  olCss();
  const st = clState(it), el = it.el;
  const cols = [['id', st.kind === 'interior' ? 'Name' : 'Place'], ...(st.kind === 'interior' ? [] : [['extra', 'Region']]), ['plugin', 'Mod']];
  const usual = st.kind === 'interior' ? 'minmax(0,1.6fr) minmax(0,1fr)' : 'minmax(0,1.4fr) minmax(0,1fr) minmax(0,.8fr)';
  el.innerHTML = `<div class="ol" style="--olc:${st.cols && st.cols.length === cols.length - 1 ? olColsCss(st) : usual}">
    <div class="ol-bar" style="padding-top:6px"><select class="inp" data-clk title="Which places">${CL_KINDS.map(([k, v]) => `<option value="${k}" ${st.kind === k ? 'selected' : ''}>${v}</option>`).join('')}</select>
      <input class="inp" data-clq placeholder="Filter…" value="${esc(st.q || '')}">
      <label title="Only places your mod adds or changes"><input type="checkbox" data-clmine ${st.mine ? 'checked' : ''}> Mine</label><span class="n" data-cln></span></div>
    <div class="ol-head">${cols.map(([k, v], j) => `<span data-ols="${k}" class="${st.sort.replace('-', '') === k ? 'on' : ''}" title="Sort by ${v.toLowerCase()}">${v}${st.sort === k ? ' ▴' : st.sort === '-' + k ? ' ▾' : ''}${j < cols.length - 1 ? `<i data-olw="${j}" title="Drag to widen or narrow; double-click for the usual widths"></i>` : ''}</span>`).join('')}</div>
    <div class="ol-rows" data-clrows tabindex="0"></div></div>`;
  el.querySelector('[data-clk]').onchange = e => { st.kind = e.target.value; delete st.cols; if (st.sort.replace('-', '') === 'extra') st.sort = 'id'; clKeep(it); clRender(it); };
  el.querySelectorAll('[data-ols]').forEach(b => b.onclick = () => {
    const k = b.dataset.ols; st.sort = st.sort === k ? '-' + k : k; clKeep(it); clRender(it);
  });
  olColsBind(it, el, clKeep);
  const q = el.querySelector('[data-clq]');
  q.oninput = () => { st.q = q.value; clKeep(it); clearTimeout(it.clT); it.clT = setTimeout(() => clLoad(it, true), 220); };
  q.onkeydown = e => { if (e.key === 'Enter' && it.clRows && it.clRows.length){ e.preventDefault(); clOpen(it.clRows[0]); } };
  el.querySelector('[data-clmine]').onchange = e => { st.mine = e.target.checked; clKeep(it); clLoad(it, true); };
  const rows = el.querySelector('[data-clrows]');
  rows.onscroll = () => { if (rows.scrollTop + rows.clientHeight > rows.scrollHeight - 300) clLoad(it, false); };
  // (up and down walk the list, Enter opens the one picked)
  rows.onkeydown = e => {
    const on = rows.querySelector('.ol-r.on'), all = [...rows.querySelectorAll('.ol-r')];
    if (e.key === 'Enter' && on){ e.preventDefault(); clOpen(it.clRows[+on.dataset.clr]); return; }
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    e.preventDefault();
    const n = Math.max(0, Math.min(all.length - 1, (on ? all.indexOf(on) : -1) + (e.key === 'ArrowDown' ? 1 : -1)));
    if (all[n]){ if (on) on.classList.remove('on'); all[n].classList.add('on'); all[n].scrollIntoView({block: 'nearest'}); }
  };
  clLoad(it, true);
}

async function clLoad(it, fresh){
  const st = it.state, el = it.el, rows = el.querySelector('[data-clrows]');
  if (!rows) return;
  if (fresh){ it.clRows = []; it.clTotal = null; it.clSeq = (it.clSeq || 0) + 1; rows.innerHTML = '<div class="msg" style="padding:8px"><span class="spin"></span></div>'; }
  else if (it.clBusy || (it.clTotal != null && it.clRows.length >= it.clTotal)) return;
  const seq = it.clSeq;
  let plugin = '';
  if (st.mine){
    const pr = S.summary && S.summary.project;
    if (!pr || pr.pidx == null){ rows.innerHTML = '<div class="msg" style="padding:8px">Open or start a mod first.</div>'; return; }
    plugin = String(pr.pidx);
  }
  it.clBusy = true;
  let r;
  try {
    r = await api('/api/search?' + new URLSearchParams({q: st.q || '', types: 'CELL', kind: st.kind, plugin, offset: it.clRows.length, limit: 300, sort: st.sort}));
  } catch (e){ it.clBusy = false; rows.innerHTML = `<div class="msg" style="padding:8px">${esc(e.message)}</div>`; return; }
  it.clBusy = false;
  if (seq !== it.clSeq) return;
  const first = !it.clRows.length, outdoors = st.kind !== 'interior';
  it.clRows = it.clRows.concat(r.rows); it.clTotal = r.total;
  const n = el.querySelector('[data-cln]'); if (n) n.textContent = fmtN(r.total);
  const html = r.rows.map((x, j) => {
    const k = it.clRows.length - r.rows.length + j, region = x.extra === 'interior' ? '' : x.extra.replace(/^exterior ?/, '');
    return `<div class="ol-r ${x.mine ? 'mine' : ''}${W.key && clKey(x) === W.key ? ' on' : ''}" style="cursor:default" data-clr="${k}" title="${esc(x.id)}${region ? ' · ' + esc(region) : ''}\nDouble-click to open">
      <span>${esc(x.id)}</span>${outdoors ? `<span class="m">${esc(region)}</span>` : ''}<span class="m">${esc(x.plugin)}</span></div>`;
  }).join('');
  if (first) rows.innerHTML = html || '<div class="msg" style="padding:8px">Nothing here.</div>';
  else rows.insertAdjacentHTML('beforeend', html);
  clBind(it, rows);
}

function clBind(it, rows){
  rows.querySelectorAll('[data-clr]:not([data-b])').forEach(row => {
    row.dataset.b = '1';
    const x = it.clRows[+row.dataset.clr];
    const pick = () => { rows.querySelectorAll('.ol-r.on').forEach(r => r.classList.remove('on')); row.classList.add('on'); };
    row.onclick = pick;
    row.ondblclick = () => clOpen(x);
    row.oncontextmenu = e => {
      e.preventDefault(); pick();
      pnlMenu(row, [
        {label: '🗺 Open it', act: () => clOpen(x)},
        {label: '📄 Open its record', act: () => openRecord(x.i)},
      ]);
    };
  });
}

function clOpen(x){ showView('world'); worldOpenIndex(x.i); }

// the panel, on the World map (worldpanels.js calls this once its space is made)
function clPanels(){
  PNL.define('world', 'cells', {title: 'Cells', icon: '🏠', home: 'left', w: 360, h: 520,
    render: it => clRender(it), onShow: it => { if (!it.el.querySelector('.ol')) clRender(it); }});
}
