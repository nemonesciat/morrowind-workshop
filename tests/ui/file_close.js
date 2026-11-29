// File > Close in the page: the menu offers it with a mod open, the page comes back with no mod open and Close
// greyed, and the mod opens again. Unsaved changes are asked about first.
(async () => {
  const out = {}, wait = ms => new Promise(r => setTimeout(r, ms));
  const until = async (f, ms = 120000) => { const t = Date.now(); while (Date.now() - t < ms){ const v = f(); if (v) return v; await wait(250); } return null; };
  const errs = []; window.addEventListener('error', e => errs.push(String(e.message)));
  window.addEventListener('unhandledrejection', e => errs.push(String(e.reason && e.reason.message || e.reason)));
  const name = S.summary && S.summary.project && S.summary.project.name;
  out.before = name || null;
  $('#filebtn').click(); await wait(200);
  const btn = $('#filemenu button[data-op="close"]');
  out.offered = !!btn && !btn.disabled;
  out.unsaved = !!(S.summary.project && S.summary.project.unsaved);
  btn.click();
  // (changes left by the tests before: Save / Don't save / Cancel is asked, as on switching; Don't save)
  const ask = await until(() => document.querySelector('button[data-a="discard"]'), 4000);
  out.asked = !!ask; if (ask) ask.click();
  out.closed = !!(await until(() => S.summary && S.summary.state === 'ready' && !S.summary.project));
  await wait(1500);
  $('#filebtn').click(); await wait(200);
  const b2 = $('#filemenu button[data-op="close"]'); out.greyedAfter = !!b2 && b2.disabled;
  $('#filebtn').click();
  out.errors = errs;
  if (name){ await post('/api/project/open', {name}); out.reopened = !!(await until(() => S.summary && S.summary.state === 'ready' && S.summary.project && S.summary.project.name === name)); }
  return JSON.stringify(out);
})()
