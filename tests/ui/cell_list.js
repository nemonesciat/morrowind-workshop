// The Cells list: opened from Panels, interiors by default, filtered, outdoor cells with their regions, a
// double-click opens the place, a column widened, and every row in the panel's width.
(async () => {
  const out = {}, wait = ms => new Promise(r => setTimeout(r, ms));
  const until = async (f, ms = 15000) => { const t = Date.now(); while (Date.now() - t < ms){ const v = f(); if (v) return v; await wait(150); } return null; };
  PNL.open('world', 'cells');
  const it = await until(() => PNL.all('world', 'cells')[0]);
  out.open = !!it;
  const el = it.el, st = it.state;
  st.kind = 'interior'; st.q = ''; st.mine = false; delete st.cols; clRender(it);
  await until(() => el.querySelectorAll('.ol-r').length);
  out.interiors = it.clTotal; out.firstRows = el.querySelectorAll('.ol-r').length;
  out.allInteriors = it.clRows.every(x => x.extra === 'interior');
  // filter
  const q = el.querySelector('[data-clq]'); q.value = 'caius'; q.dispatchEvent(new Event('input'));
  await until(() => it.clTotal != null && it.clTotal < 20 && it.clRows.length);
  out.filtered = it.clRows.map(x => x.id);
  // scrolled for more
  q.value = ''; q.dispatchEvent(new Event('input')); await until(() => it.clRows.length >= 300);
  const rows = el.querySelector('[data-clrows]'); rows.scrollTop = rows.scrollHeight; rows.dispatchEvent(new Event('scroll'));
  out.more = !!(await until(() => it.clRows.length > 300 || it.clRows.length === it.clTotal));
  // outdoor cells and their regions
  const sel = el.querySelector('[data-clk]'); sel.value = 'exterior'; sel.dispatchEvent(new Event('change'));
  await until(() => it.clRows.length && it.clRows[0].extra !== 'interior');
  out.exteriors = it.clTotal; out.allOutdoor = it.clRows.every(x => x.extra.startsWith('exterior'));
  out.heads = [...el.querySelectorAll('.ol-head [data-ols]')].map(s => s.textContent.trim());
  out.regionShown = [...el.querySelectorAll('.ol-r')].some(r => r.children.length === 3 && r.children[1].textContent.trim());
  // a column widened by its edge
  const g = el.querySelector('[data-olw="0"]'), b = g.getBoundingClientRect(), x0 = b.left + b.width / 2, y0 = b.top + b.height / 2;
  const ev = (t, x) => new PointerEvent(t, {bubbles: true, clientX: x, clientY: y0, pointerId: 1});
  g.dispatchEvent(ev('pointerdown', x0)); g.dispatchEvent(ev('pointermove', x0 + 40)); g.dispatchEvent(ev('pointerup', x0 + 40));
  out.cols = st.cols ? st.cols.length : 0;
  // rows fit the panel
  out.fits = rows.scrollWidth <= rows.clientWidth + 1;
  // back to interiors, filtered, opened by a double-click
  sel.value = 'interior'; sel.dispatchEvent(new Event('change'));
  const q2 = el.querySelector('[data-clq]'); q2.value = "caius cosades"; q2.dispatchEvent(new Event('input'));
  await until(() => it.clRows.length && it.clRows[0].id.toLowerCase().includes('caius'));
  el.querySelector('.ol-r').dispatchEvent(new MouseEvent('dblclick', {bubbles: true}));
  await until(() => W.key && W.key.includes('caius'));
  out.opened = W.key;
  return JSON.stringify(out);
})()
