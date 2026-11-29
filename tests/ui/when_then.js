// Create's examples, each kind its own (records.js rcExamples), and When... then...'s "A house that burns": the form filled
// in (a quest's stage, the fire), the buildings taken from the map's selection, the form opened as a window.
(async () => {
  const out = {}, wait = ms => new Promise(r => setTimeout(r, ms));
  if (W.key !== '#-2,-9'){ await worldOpen('#-2,-9'); await wait(1500); }
  const ck = W.key;
  const big = r => r.b && r.b[3] - r.b[0] >= 500 && r.b[4] - r.b[1] >= 400 && r.b[5] - r.b[2] >= 300;
  const house = W.cells[ck].refs.find(r => !r.gone && ['STAT', 'ACTI'].includes(r.type) && big(r));
  out.found = !!house;
  if (!house) return JSON.stringify(out);
  const shown = () => [...document.querySelectorAll('[data-rcex]')].map(b => b.dataset.rcex);
  const settle = async () => { for (let i = 0; i < 40 && !document.querySelector('#rc-save'); i++) await wait(250); await wait(200); };
  // each kind its own examples
  vwRun('myrec', () => rcOpenKind('skills')); await settle();
  out.skills = shown();
  document.querySelector('[data-rctab="happens"]').click(); await settle();
  out.happens = shown();
  document.querySelector('[data-rctab="looks"]').click(); await settle();
  out.looks = shown();
  document.querySelector('[data-rctab="happens"]').click(); await settle();
  // "A house that burns": the form filled in, nothing made
  document.querySelector('[data-rcex="burning"]').click(); await wait(400);
  out.when = ($('#rc-when') || {}).value;
  out.quest = !!$('#rc-hq') && !!$('#rc-hst');
  out.noOnlyIf = !$('#rc-water');
  out.pickBtn = !!document.querySelector('[data-hpick]');
  // the house selected on the map, then taken
  W.multi.clear(); selectRef(ck, house.k, true); await wait(300);
  document.querySelector('[data-hpick]').click(); await wait(300);
  out.taken = (RC.form.then[0].refs || []).length === 1 && (RC.form.then[0].refs[0].ref === house.k);
  out.row = (document.querySelector('[data-hpick]') || {}).parentElement ? document.querySelector('[data-hpick]').parentElement.textContent.replace(/\s+/g, ' ').slice(0, 160) : '';
  out.inWindow = typeof vwHosting === 'function' && vwHosting('myrec');
  if (out.inWindow) vwClose('myrec');
  W.multi.clear(); W.sel = null; renderWside(); drawMap();          // (left as found: the tests after this one)
  return JSON.stringify(out);
})()
