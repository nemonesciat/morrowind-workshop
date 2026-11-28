// Opens each menu in the row at the top (File, Edit, View, OpenMW, Help) over the 3D view and checks every entry can
// be seen and clicked: nothing (the docked tool bar, a side panel) draws over it. Returns {bad, menus}.
(async () => {
  const wait = ms => new Promise(r => setTimeout(r, ms)), bad = [], menus = {};
  const hit = el => { const r = el.getBoundingClientRect(); if (r.width < 2 || r.height < 2) return false;
    const t = document.elementFromPoint(r.left + r.width / 2, r.top + Math.min(r.height / 2, 10)); return !!t && (t === el || el.contains(t)); };
  TB.float = false; TB.words = true; tbApply(); v3Tools(); await wait(300);
  for (const [btn, menu] of [['#filebtn', '#filemenu'], ['#editbtn', '#editmenu'], ['#viewbtn', '#viewmenu'], ['#omwbtn', '#omwmenu'], ['#helpbtn', '#helpmenu']]){
    const b = document.querySelector(btn); if (!b){ bad.push('no ' + btn); continue; }
    b.click(); await wait(250);
    const m = document.querySelector(menu);
    if (!m || getComputedStyle(m).display === 'none'){ bad.push(menu + ' did not open'); continue; }
    const items = [...m.querySelectorAll('button, a, [data-tm], .mi')].filter(e => e.offsetParent && !e.closest('[disabled]'));
    const covered = items.filter(e => !hit(e)).map(e => e.textContent.trim().slice(0, 30));
    menus[menu] = items.length;
    if (!items.length) bad.push(menu + ' has nothing in it');
    for (const c of covered) bad.push(menu + ': covered: ' + c);
    document.body.click(); await wait(150);
  }
  return {bad, menus};
})()
