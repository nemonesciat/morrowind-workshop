// Points at every button at the top and on the bar and checks each shows a tip. Returns {missing}.
(async () => {
  const wait = ms => new Promise(r => setTimeout(r, ms)), out = {missing: [], tips: {}};
  const els = [...document.querySelectorAll('#vbar button, #vbar .v3q, .mbar button, header nav button')].filter(e => e.offsetParent && !e.closest('.omwmenu, .v3viewmenu'));
  for (const el of els){
    el.dispatchEvent(new MouseEvent('mouseover', {bubbles: true}));
    await wait(330);
    const t = document.querySelector('.wstip');
    const txt = t.classList.contains('on') ? t.textContent.trim() : '';
    const k = tbTipKey(el) || el.textContent.trim().slice(0, 14);
    if (!txt) out.missing.push(k); else out.tips[k] = txt.slice(0, 70);
    document.body.dispatchEvent(new MouseEvent('mouseover', {bubbles: true})); await wait(40);
  }
  out.count = els.length;
  tbSet('words', true); await wait(300);
  out.wordsShown = [...document.querySelectorAll('#vbar .tl')].filter(e => e.offsetParent).length;
  out.overWithWords = [...document.querySelectorAll('#v3tools .tb-over')].length;
  tbSet('words', false); tbSet('float', true); await wait(300);
  out.floating = !$('#world').classList.contains('tb-dock');
  tbSet('float', false); await wait(200);
  out.docked = $('#world').classList.contains('tb-dock');
  return JSON.stringify(out);
})()
