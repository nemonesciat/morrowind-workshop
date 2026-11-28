// The bar's icons and names line up across all buttons, with names and without. Returns the spread in pixels.
(async () => {
  const wait = ms => new Promise(r => setTimeout(r, ms)), out = {};
  for (const words of [true, false]){
    TB.float = false; TB.words = words; tbApply(); v3Tools(); await wait(400);
    const btns = [...document.querySelectorAll('#vbar .v3grp > .btn.sm, #vbar .v3viewwrap > .btn.sm, #vbar-r button')].filter(b => b.offsetParent && b.querySelector('.wi'));
    const icon = {}, name = {}, box = {};
    for (const b of btns){ const k = b.dataset.v3 || b.id; const i = b.querySelector('.wi').getBoundingClientRect(); icon[k] = Math.round(i.top * 10) / 10;
      const t = b.querySelector('.tl'); if (t && t.offsetParent) name[k] = Math.round(t.getBoundingClientRect().top * 10) / 10; box[k] = Math.round(b.getBoundingClientRect().height); }
    const spread = o => { const v = Object.values(o); return v.length ? Math.round((Math.max(...v) - Math.min(...v)) * 10) / 10 : 0; };
    out[words ? 'names' : 'icons'] = {buttons: btns.length, iconTopsDiffer: spread(icon), nameTopsDiffer: spread(name), heightsDiffer: spread(box), icon, name};
  }
  TB.words = true; tbApply(); v3Tools();
  return JSON.stringify(out);
})()
