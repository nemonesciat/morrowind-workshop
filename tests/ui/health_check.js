// The Health check page: a finding opens onto its list, report text can be selected, Copy and Save as text are
// there and work.
(async () => {
  const out = {};
  showView('health');
  for (let i = 0; i < 40 && !(typeof H !== 'undefined' && H); i++) await new Promise(r => setTimeout(r, 250));
  hFilter = 'all'; renderHealth();
  const det = [...document.querySelectorAll('#healthwrap details.issue')];
  out.issues = det.length;
  const ic = det.find(d => d.querySelector('.k').textContent === 'Identical copies');
  ic.querySelector('summary').click();
  out.open = ic.open;
  out.rows = ic.querySelectorAll('tr').length;
  out.more = (ic.querySelector('.more') || {}).textContent;
  const td = ic.querySelector('td.path');
  out.select = getComputedStyle(td).userSelect;
  out.copyBtns = document.querySelectorAll('[data-hcopy]').length;
  out.topBtns = !!document.querySelector('#h-copy') && !!document.querySelector('#h-save');
  const t = healthText();
  out.textLen = t.length; out.textHead = t.slice(0, 300);
  out.issueText = healthIssueText(H.issues[H.issues.indexOf(H.issues.find(i => i.kind === 'Identical copies'))]).slice(0, 200);
  // the save button makes a download link without errors
  let err = null; try { document.querySelector('#h-save').click(); } catch (e){ err = e.message; }
  out.saveErr = err;
  const r = document.querySelector('#h-copy').getBoundingClientRect(); out.copyAt = [Math.round(r.x), Math.round(r.y), Math.round(r.width)];
  return out;
})()
