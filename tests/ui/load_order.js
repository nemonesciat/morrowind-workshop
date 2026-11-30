// The Load order page's tools for any mod list: the Data folders list (the game's own locked first, the files two folders
// both have), Plugins and back, and Check a pasted list with a patch folder above its mod and masters out of order:
// the problems named and the lines to send back in order. Nothing of the tests' own setup is changed.
(async () => {
  const out = {}, wait = ms => new Promise(r => setTimeout(r, ms));
  const until = async (f, ms = 60000) => { const t = Date.now(); while (Date.now() - t < ms){ const v = f(); if (v) return v; await wait(200); } return null; };
  const errs = []; window.addEventListener('error', e => errs.push(String(e.message)));
  window.addEventListener('unhandledrejection', e => errs.push(String(e.reason && e.reason.message || e.reason)));
  showView('plugins');
  out.plugins = !!(await until(() => $('#lo-save') && $('#lo-paste')));
  document.querySelector('[data-lotab="folders"]').click();
  out.folders = !!(await until(() => $('#df-save')));
  const rows = [...document.querySelectorAll('#pluginwrap table.lot tr')].slice(1);
  out.rows = rows.length;
  // (the lock: the page draws its own icon in place of the emoji)
  out.lockedFirst = rows.length > 0 && !rows[0].hasAttribute('draggable') && !!rows[0].querySelector('.lohandle[title*="stays first"]');
  out.clashHead = [...document.querySelectorAll('#pluginwrap h3')].some(h => h.textContent.includes('Same files'));
  out.saveOff = $('#df-save').disabled;
  // the missing files: asked in the background, then both lists (or their 'None' lines) and Look again
  document.querySelector('[data-lotab="missing"]').click();
  const mf = await until(() => $('#mf-again'), 600000);
  out.missingTab = !!mf;
  const heads = [...document.querySelectorAll('#pluginwrap h3')].map(h => h.textContent);
  out.missingLists = heads.some(t => t.includes('Files records name')) && heads.some(t => t.includes('Textures inside meshes'));
  document.querySelector('[data-lotab="plugins"]').click();
  out.back = !!(await until(() => $('#lo-save')));
  $('#lo-paste').click();
  const box = await until(() => $('#lp-text'));
  out.modal = !!box;
  if (box){
    box.value = ['data="/home/a/Mods/Project Atlas/00 Core"', 'data="/home/a/Mods/Project Atlas/06 Glow in the Dahrk Patch"',
      'data="/home/a/Mods/Glow in the Dahrk/00 Core"', 'content=Tribunal.esm', 'content=Morrowind.esm'].join('\n');
    $('#lp-go').click();
    const res = await until(() => $('#lp-res'));
    const lines = res ? res.value.split('\n') : [];
    out.problems = document.querySelectorAll('#lp-out .prob').length;
    out.mastersFirst = lines.indexOf('content=Morrowind.esm') >= 0 && lines.indexOf('content=Morrowind.esm') < lines.indexOf('content=Tribunal.esm');
    out.patchUnder = lines.indexOf('data="/home/a/Mods/Glow in the Dahrk/00 Core"') >= 0
      && lines.indexOf('data="/home/a/Mods/Glow in the Dahrk/00 Core"') < lines.indexOf('data="/home/a/Mods/Project Atlas/06 Glow in the Dahrk Patch"');
    const m = document.querySelector('#lp-modal .modal').getBoundingClientRect();
    out.fits = m.right <= innerWidth + 1 && m.bottom <= innerHeight + 1 && m.left >= -1;
    $('#lp-x').click();
    out.closed = !!(await until(() => !$('#lp-modal'), 3000));
  }
  out.errors = errs;
  showView('browse');
  return JSON.stringify(out);
})()
