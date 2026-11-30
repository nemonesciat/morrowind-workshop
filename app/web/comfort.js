// Everyday comfort: a status bar under the World map, right-click menus for what's on the map,
// the command palette (Ctrl+K: every command and every place in one search box) and keyboard
// shortcuts you can change.
const CF = {user: (() => { try { return JSON.parse(localStorage.getItem('ws-keys') || '{}'); } catch (e){ return {}; } })(), status: ''};

function cfCss(){
  if ($('#cf-css')) return;
  const c = document.createElement('style'); c.id = 'cf-css';
  c.textContent = `
  #wstatus{flex:none;display:flex;align-items:center;gap:14px;padding:0 10px;height:24px;border-top:1px solid var(--line);background:var(--deep-d);font-size:11.5px;color:var(--faint);white-space:nowrap;overflow:hidden;min-width:0}
  #wstatus > span{overflow:hidden;text-overflow:ellipsis;min-width:0}
  #wstatus [data-copy]{cursor:copy}
  #wstatus [data-copy]:hover{color:var(--text)}
  #wstatus b{color:var(--muted);font-weight:600}
  #wstatus .grow{flex:1}
  #wstatus .lk{flex-shrink:12}#wstatus .hint{flex-shrink:40}
  #wstatus .on{color:#8fd18f}
  #wstatus .mode{color:var(--gold2)}
  .pmenu{max-height:calc(100vh - 16px);overflow:auto}
  .qslide{position:fixed;z-index:210;background:var(--panel);border:1px solid var(--line2);border-radius:8px;box-shadow:0 12px 40px #000c;padding:8px 10px;width:290px}
  .qslide .qs-t{font-size:12px;color:var(--faint);margin-bottom:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .qslide .qs-row{display:flex;gap:8px;align-items:center}.qslide .qs-r{flex:1;accent-color:var(--gold)}
  .qslide .qs-n{width:58px;text-align:right;padding:3px 6px}
  .qslide .qs-m{display:flex;gap:4px;margin-top:6px}.qslide .qs-m .btn{flex:1;padding:2px 0;min-width:0}
  .qslide .qs-w .btn.on{outline:1px solid var(--gold);background:color-mix(in srgb,var(--gold) 22%,transparent)}
  .qslide .qs-f{display:flex;gap:4px;align-items:center;margin-top:8px}.qslide .qs-f .msg{flex:1;font-size:11px}
  .pmenu button[disabled]{cursor:default}
  .pmenu button:hover:not([disabled]){background:#ffffff12}.pmenu button[disabled]:hover{background:none}
  .pmenu .phd{opacity:1!important;font-size:11px;color:var(--faint);padding:4px 10px 2px;letter-spacing:.04em;max-width:280px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  #cf-pal{align-items:flex-start}
  #cf-pal .modal{margin-top:12vh;padding:0;width:min(620px,94vw);overflow:hidden}
  #cf-pal input{width:100%;box-sizing:border-box;background:none;border:0;border-bottom:1px solid var(--line);color:var(--text);font:inherit;font-size:16px;padding:14px 16px;outline:none}
  #cf-pal .cf-l{max-height:min(420px,60vh);overflow:auto;padding:4px}
  #cf-pal .cf-i{display:flex;align-items:center;gap:10px;padding:7px 12px;border-radius:7px;cursor:pointer;font-size:13.5px}
  #cf-pal .cf-i.on{background:#ffffff12}
  #cf-pal .cf-i span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  #cf-pal .cf-i small{color:var(--faint);font-size:11px;flex:none}
  #cf-pal .cf-g{font-size:10.5px;letter-spacing:.12em;text-transform:uppercase;color:var(--faint);padding:8px 12px 3px}
  #cf-pal .cf-foot{border-top:1px solid var(--line);padding:6px 12px;font-size:11px;color:var(--faint)}
  kbd.cf{display:inline-block;background:#ffffff10;border:1px solid var(--line2);border-bottom-width:2px;border-radius:5px;padding:0 6px;font:inherit;font-size:11px;color:var(--muted);margin-left:3px}
  .cf-keys td{padding:5px 8px;border-bottom:1px solid var(--line);font-size:13px;vertical-align:middle}
  .cf-keys td:last-child{text-align:right;white-space:nowrap}
  .cf-keys kbd button{background:none;border:0;color:var(--faint);cursor:pointer;padding:0 0 0 4px;font-size:10px}
  .cf-keys kbd button:hover{color:#ff9c8a}
  .cf-wait{color:var(--gold2)!important;border-color:var(--gold)!important}
  /* a calmer, more even look everywhere (the scrollbars are in index.html's own style now: they were set here, and
     until the map had been opened once every list had the computer's white scrollbar, Your mods among them) */
  :focus-visible{outline:2px solid var(--gold);outline-offset:1px}
  .btn,.ptab,.pmenu button{transition:background-color .12s,border-color .12s,color .12s}`;
  document.head.appendChild(c);
}

// ---------------------------------------------------------------- shortcuts
const cfWorldOn = () => $('#world').classList.contains('on');
const cfSelRef = () => W.sel && findRef(W.sel.cell, W.sel.k);
function cfMode(m){ if (typeof V3 === 'undefined' || !V3.tc || W.mode === 'group') return false; V3.mode = m; v3ApplyMode(); v3Tools(); }

// world: only on the World map; v3: only in its 3D view; typing: also while typing in a box; any: also over an open window
const CF_ACT = [
  {id: 'palette', label: 'Command palette', keys: ['Ctrl+K'], typing: true, any: true, run: () => cfPalette()},
  {id: 'keys', label: 'Keyboard shortcuts', keys: ['Ctrl+/'], any: true, run: () => cfKeysModal()},
  {id: 'search', label: 'Search box at the top', keys: ['/'], run: () => { $('#q').focus(); $('#q').select(); }},
  {id: 'undo', label: 'Undo', keys: ['Ctrl+Z'], run: () => doUndo()},
  {id: 'redo', label: 'Redo', keys: ['Ctrl+Y', 'Ctrl+Shift+Z'], run: () => doRedo()},
  {id: 'save', label: 'Save your mod', keys: ['Ctrl+S'], typing: true, any: true, run: () => { fileSave().catch(() => {}); }},
  {id: 'saveversion', label: 'Save a version of your mod', keys: [], typing: true, any: true, run: () => saveVersion()},
  {id: 'open', label: 'Open a mod or plugin file', keys: ['Ctrl+O'], typing: true, run: () => fileOpen()},
  // (not while a land shape is being drawn: there Backspace takes its last point back, landmap.js, and with a thing
  // selected under it that thing was deleted instead)
  {id: 'delete', label: 'Delete what\'s selected', keys: ['Delete', 'Backspace'], world: true,
   run: () => W.mode === 'landshape' ? false : W.multi.size > 1 ? groupDo('delete') : W.sel ? selAction('delete') : false},
  {id: 'copy', label: 'Copy what\'s selected', keys: ['Ctrl+C'], world: true, run: () => W.sel && !String(window.getSelection() || '') ? groupDo('copy') : false},
  {id: 'paste', label: 'Paste (then click where it goes)', keys: ['Ctrl+V'], world: true, run: () => W.clip ? startGroupPlace(W.clip.items, W.clip.label) : false},
  {id: 'cut', label: 'Cut what\'s selected (copy, then remove)', keys: ['Ctrl+X'], world: true, run: () => W.sel && !String(window.getSelection() || '') ? groupDo('cut') : false},
  {id: 'pasteinplace', label: 'Paste in place (where it was copied from)', keys: ['Ctrl+Shift+V'], world: true, run: () => W.clip && W.clip.at ? pasteInPlace() : false},
  {id: 'findnext', label: 'Find next: the next one like the selected thing', keys: ['F3'], world: true, run: () => findStep(1)},
  {id: 'findprev', label: 'Find previous', keys: ['Shift+F3'], world: true, run: () => findStep(-1)},
  {id: 'dup', label: 'Duplicate what\'s selected', keys: ['Ctrl+D'], world: true, run: () => W.sel ? groupDo('dup') : false},
  {id: 'selall', label: 'Select everything you can see', keys: ['Ctrl+A'], world: true, run: () => cfSelectAll()},
  {id: 'samekind', label: 'Select all like the selected one', keys: [], world: true, run: () => { const r = cfSelRef(); if (!r) return false; cfSelectLike(r); }},
  {id: 'clearsel', label: 'Clear the selection', keys: [], world: true, run: () => { W.sel = null; W.multi.clear(); renderWside(); drawMap(); if (V3.on) v3Refresh(); }},
  {id: 'focus', label: 'Look at what\'s selected', keys: ['F', 'T'], world: true, run: () => {
    const r = cfSelRef(); if (!r) return false;
    if (V3.on){ const o = V3.objs.get(W.sel.cell + '|' + W.sel.k); if (o) v3FocusObj(o.g); } else centerOn(r);
  }},
  {id: 'turn90', label: 'Turn what\'s selected 90°', keys: [], world: true, run: () => W.sel ? groupDo('turn') : false},
  {id: 'objwin', label: 'Open the card of what\'s selected (details, what it does, its looks)', keys: [], world: true, run: () => W.sel && typeof owOpen === 'function' ? owOpen(W.sel.cell, W.sel.k) : false},
  {id: 'move', label: '3D: move handles', keys: ['G', '1'], blender: ['1'], v3: true, run: () => cfMode('translate')},
  {id: 'rotate', label: '3D: turn handles', keys: ['R', '2'], blender: ['2'], v3: true, run: () => cfMode('rotate')},
  {id: 'grab', label: '3D: move what\'s selected with the mouse', keys: [], blender: ['G'], v3: true, run: () => v3GrabStart('grab')},
  {id: 'spin', label: '3D: turn what\'s selected with the mouse', keys: [], blender: ['R'], v3: true, run: () => v3GrabStart('spin')},
  {id: 'scalehandles', label: '3D: scale handles', keys: ['3'], v3: true, run: () => { if (W.multi.size > 1) return qolScale(); V3.tilt = false; cfMode('scale'); }},
  {id: 'drop', label: '3D: set it down on what\'s below', keys: ['End'], v3: true, run: () => v3DropToFloor()},
  {id: 'view3d', label: 'Switch between the flat map and 3D', keys: [], world: true, run: () => { const b = document.querySelector(`[data-view3d="${V3.on ? 0 : 1}"]`); if (b) b.click(); }},
  {id: 'panels', label: 'Panels and layouts menu', keys: [], world: true, run: () => PNL.windowsMenu('world', $('#w-panels'))},
  {id: 'nudgef', label: 'Nudge what\'s selected forward (along the grid the way you look; Shift: further)', keys: ['ArrowUp', 'Shift+ArrowUp'], world: true, run: () => ndMove(1, 0)},
  {id: 'nudgeb', label: 'Nudge what\'s selected back', keys: ['ArrowDown', 'Shift+ArrowDown'], world: true, run: () => ndMove(-1, 0)},
  {id: 'nudgel', label: 'Nudge what\'s selected left', keys: ['ArrowLeft', 'Shift+ArrowLeft'], world: true, run: () => ndMove(0, -1)},
  {id: 'nudger', label: 'Nudge what\'s selected right', keys: ['ArrowRight', 'Shift+ArrowRight'], world: true, run: () => ndMove(0, 1)},
  {id: 'nudgeup', label: 'Raise what\'s selected', keys: ['PageUp', 'Shift+PageUp'], world: true, run: () => ndRaise(1)},
  {id: 'nudgedn', label: 'Lower what\'s selected', keys: ['PageDown', 'Shift+PageDown'], world: true, run: () => ndRaise(-1)},
  {id: 'nudgetl', label: 'Turn what\'s selected left (by the snap angle; Shift: three times)', keys: [',', '<'], world: true, run: () => ndTurn(-1)},
  {id: 'nudgetr', label: 'Turn what\'s selected right', keys: ['.', '>'], world: true, run: () => ndTurn(1)},
  {id: 'fullview', label: 'Full view: only the map or 3D, its buttons and windows (again: back)', keys: [], world: true, run: () => PNL.full('world')},
  {id: 'fixit', label: 'Find gaps in this place', keys: [], world: true, run: () => W.info && W.info.interior ? fixitOpen(W.info.key) : toast('Open an interior first.')},
  {id: 'check', label: 'Check this place (what\'s wrong with the furnishing)', keys: [], world: true, run: () => W.info && W.info.interior ? placecheckOpen(W.info.key) : toast('Open an interior first.')},
  {id: 'play', label: 'Play here (pick a spot)', keys: [], world: true, run: () => W.key ? setMode('play') : toast('Open a place first.')},
  {id: 'favs', label: 'Your favourite actions (☆ in the right-click menu), for what\'s selected', keys: ['Shift+F'], world: true, run: () => cfFavMenu()},
];
// where the mouse is, for Shift+F's menu
const CF_PT = {x: innerWidth / 2, y: innerHeight / 2};
document.addEventListener('pointermove', e => { CF_PT.x = e.clientX; CF_PT.y = e.clientY; }, {capture: true, passive: true});
// Your favourites alone, at the mouse (Blender's Quick Favorites, a tester on Discord): for what's selected, or with
// nothing selected for the spot under the mouse; an entry the selection hasn't, isn't shown.
function cfFavMenu(){
  if (!cfWorldOn() || !W.key) return false;
  const ev = {clientX: CF_PT.x, clientY: CF_PT.y, shiftKey: false};
  let hit = null, at = null;
  if (W.sel){ const r = findRef(W.sel.cell, W.sel.k); if (r) hit = [W.sel.cell, r]; }
  try {
    if (V3.on && typeof v3Pick === 'function'){ const h = v3Pick(ev, true); if (h && h.point){ V3.lastPick = h; at = h.world; } }
    else { const b = cv.getBoundingClientRect(); if (ev.clientX >= b.left && ev.clientX <= b.right && ev.clientY >= b.top && ev.clientY <= b.bottom) at = toWorld(ev.clientX - b.left, ev.clientY - b.top); }
  } catch (err) {}
  cfMenuAt(ev, hit, at, null, {favs: true});
}
const CF_FIXED = [
  ['W A S D', '3D: fly (Q / E down and up, Shift faster)'], ['Esc', 'Stop: placing, flying, or clear the selection'],
  ['Right-drag', '3D: look around'], ['Middle-drag', '3D: slide the view'], ['Alt + drag', '3D: circle around what\'s selected'],
  ['Wheel', 'Zoom (3D: fly forward; turns what you place)'], ['Shift + click', 'Add to or take from the selection'],
  ['Drag on empty space', '3D: draw a box to select (Shift+drag on the flat map; Shift adds)'], ['Right-click', 'A menu for what\'s under the mouse'],
  ['Double-click', 'An object\'s window: its record and its placement, over the view'],
  ['X  Y  Z', '3D, moving or turning with the mouse: keep to that axis (Shift: the other two). Ctrl: onto what\'s under the mouse'],
];
// (with Blender's controls chosen, the keys an action has there unless you gave it your own: G and R move and turn
// with the mouse, and the handles keep 1 and 2)
// (a key the user gave another action is theirs: a default that is the same key steps aside, T for Look at, 2026-11-26)
const cfKeysOf = a => CF.user[a.id] || (a.blender && cfMouse() === 'blender' ? a.blender : a.keys)
  .filter(k => !Object.entries(CF.user).some(([id, ks]) => id !== a.id && Array.isArray(ks) && ks.includes(k)));
// The mouse in the 3D views: '' as the Workshop has it (the middle button slides the view), 'blender' as Blender has
// it (the middle button circles, with Shift it slides, with Ctrl it moves in and out). Chosen in the Keyboard
// shortcuts window; world3d.js and bench.js ask here.
function cfMouse(){
  if (CF.mouse == null){ let s = ''; try { s = localStorage.getItem('ws-mouse') || ''; } catch (e){} CF.mouse = s === 'blender' || s === 'classic' ? s : ''; }
  return CF.mouse;
}
// (the 3D view's own list of controls says what the middle button does now)
function cfMouseHelp(){ document.querySelectorAll('.v3help-mid').forEach(x => { x.textContent = cfMouse() === 'blender' ? 'circle (Shift: slide, Ctrl: in and out)' : 'slide'; }); }
setTimeout(cfMouseHelp, 0);
// (the mouse setting, picked from Home's Keys, Settings or the shortcuts window: the same three buttons everywhere)
const CF_MICE = [['', 'Workshop', 'Right-drag looks around, middle-drag slides, Alt + drag circles what' + "'" + 's selected'],
  ['blender', 'Blender', 'Middle-drag circles, Shift + middle-drag slides, Ctrl + middle-drag moves in and out; G and R move and turn with the mouse'],
  ['classic', 'Classic editor', 'Drag the selected thing to slide it, Z + drag to raise it, right-drag to turn it, Shift + move the mouse to circle it, T to look at it']];
function cfMouseSet(v){
  CF.mouse = ['blender', 'classic'].includes(v) ? v : '';
  try { localStorage.setItem('ws-mouse', CF.mouse); } catch (x){}
  cfMouseHelp();
  document.querySelectorAll('.cf-mice [data-mouse]').forEach(x => x.classList.toggle('on', x.dataset.mouse === CF.mouse));
  document.dispatchEvent(new Event('ws-mouse'));
}
function cfMousePicker(){
  return `<div class="home-ktabs cf-mice" title="How the mouse works in the 3D view">${CF_MICE.map(([v, t, tip]) =>
    `<button data-mouse="${v}" class="${cfMouse() === v ? 'on' : ''}" title="${esc(tip)}">${t}</button>`).join('')}</div>`;
}
document.addEventListener('click', e => { const b = e.target.closest && e.target.closest('[data-mouse]'); if (b) cfMouseSet(b.dataset.mouse); });
// (Classic editor: drag what's selected to slide it over the ground, Z + drag to raise or lower it, right-drag it to
// turn it, X or Y + right-drag to tilt it; a tester used to the old editor, 2026-11-26)
const CF_CLASSIC = [['Drag the selected', '3D: slide it over the ground'], ['Z + drag the selected', '3D: raise or lower it'],
                    ['Right-drag the selected', '3D: turn it'], ['X or Y + right-drag the selected', '3D: tilt it'],
                    ['Shift + move the mouse', '3D: circle around what\'s selected']];
const CF_BLENDER = [['Middle-drag', '3D: circle around what\'s selected, or what\'s under the mouse'], ['Shift + middle-drag', '3D: slide the view'],
                    ['Ctrl + middle-drag', '3D: move in and out (slower near things)']];

function cfKeyName(e){
  // (a key event with no key name, as a controller or an autofill sends: nothing to match; it threw on the My mod page)
  if (!e.key || ['Control', 'Shift', 'Alt', 'Meta', 'OS', 'AltGraph', 'CapsLock'].includes(e.key)) return null;
  let base;
  if (/^Key[A-Z]$/.test(e.code)) base = e.code.slice(3);
  else if (/^Digit\d$/.test(e.code)) base = e.code.slice(5);
  else if (e.key === ' ') base = 'Space';
  else base = e.key.length === 1 ? e.key.toUpperCase() : e.key;
  // (for a sign like / Shift is part of typing it on some keyboards, so it isn't counted)
  const sign = base.length === 1 && !/[A-Z0-9]/.test(base);
  return (e.ctrlKey || e.metaKey ? 'Ctrl+' : '') + (e.altKey ? 'Alt+' : '') + (e.shiftKey && !sign ? 'Shift+' : '') + base;
}
function cfTyping(e){
  const t = e.target; if (!t) return false;
  if (t.tagName === 'INPUT') return !['checkbox', 'radio', 'button', 'range', 'color', 'submit'].includes(t.type);
  return t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.isContentEditable;
}
window.addEventListener('keydown', e => {
  if (CF.capture){ CF.capture(e); return; }
  if (typeof v3GrabKey === 'function' && v3GrabKey(e)) return;     // a thing following the mouse: X Y Z, Enter (world3d.js)
  if (typeof peKey === 'function' && peKey(e)) return;       // editing walking paths: Delete, Ctrl+Z, Esc are its own
  if (typeof lsKey === 'function' && lsKey(e)) return;       // the land's shapes, when one was the last thing changed
  // (a tool with keys of its own, like the room planner: Ctrl+Z there undoes the plan, not your mod)
  if (e.target && e.target.closest && e.target.closest('[data-ownkeys]')) return;
  const name = cfKeyName(e); if (!name) return;
  const typing = cfTyping(e), world = cfWorldOn(), modal = document.querySelector('.modal-bg');
  for (const a of CF_ACT){
    if (!cfKeysOf(a).includes(name)) continue;
    if (typing && !a.typing) continue;
    if (modal && !a.any) continue;
    if ((a.world || a.v3) && !world) continue;
    if (a.v3 && !(typeof V3 !== 'undefined' && V3.on)) continue;
    if (a.run(e) === false) continue;
    e.preventDefault(); e.stopPropagation();
    return;
  }
}, true);

function cfSaveKeys(){ try { localStorage.setItem('ws-keys', JSON.stringify(CF.user)); } catch (e){} }

function cfKeysModal(){
  cfCss();
  document.querySelectorAll('#cf-keys').forEach(x => x.remove());
  const bg = document.createElement('div'); bg.className = 'modal-bg'; bg.id = 'cf-keys';
  const draw = () => {
    bg.innerHTML = `<div class="modal" style="width:min(640px,94vw);max-height:88vh;overflow:auto"><h2>Keyboard shortcuts</h2>
      <table class="cf-keys" style="width:100%;border-collapse:collapse;margin:6px 0 12px"><tr><td>3D controls</td>
        <td><select id="cf-mouse" style="width:auto" title="Blender: middle-drag circles, Shift + middle-drag slides, Ctrl + middle-drag moves in and out; G and R move and turn what's selected with the mouse"><option value="">Workshop</option><option value="blender" ${cfMouse() === 'blender' ? 'selected' : ''}>Blender</option><option value="classic" ${cfMouse() === 'classic' ? 'selected' : ''} title="Drag the selected thing to slide it, Z + drag to raise it, right-drag to turn it">Classic editor</option></select></td></tr></table>
      <div class="msg">Click <b>+</b> and press the keys you want. A key can only do one thing, so giving it to something else takes it from where it was.</div>
      <table class="cf-keys" style="width:100%;border-collapse:collapse;margin-top:10px">${CF_ACT.map(a => `<tr><td>${esc(a.label)}${a.world ? ' <span class="msg">(World map)</span>' : ''}</td>
        <td>${cfKeysOf(a).map(k => `<kbd class="cf">${esc(k)}<button data-kdel="${a.id}|${esc(k)}" title="Remove">✕</button></kbd>`).join('')}<button class="btn sm" data-kadd="${a.id}" style="margin-left:6px" title="Add a key">+</button></td></tr>`).join('')}</table>
      <h3 style="margin-top:18px">Always the same</h3>
      <table class="cf-keys" style="width:100%;border-collapse:collapse">${(cfMouse() === 'blender' ? CF_FIXED.flatMap(r => r[0] === 'Middle-drag' ? CF_BLENDER : [r]) : cfMouse() === 'classic' ? CF_CLASSIC.concat(CF_FIXED) : CF_FIXED).map(([k, t]) => `<tr><td>${esc(t)}</td><td><kbd class="cf">${esc(k)}</kbd></td></tr>`).join('')}</table>
      <div class="foot"><button class="btn" id="cf-kreset">Back to the usual keys</button><button class="btn primary" id="cf-kclose">Done</button></div></div>`;
    bg.querySelector('#cf-kclose').onclick = close;
    bg.querySelector('#cf-mouse').onchange = e => { cfMouseSet(e.target.value); draw(); };
    bg.querySelector('#cf-kreset').onclick = () => { CF.user = {}; cfSaveKeys(); draw(); toast('Shortcuts are back to the usual keys.'); };
    bg.querySelectorAll('[data-kdel]').forEach(b => b.onclick = () => {
      const [id, k] = b.dataset.kdel.split('|'), a = CF_ACT.find(x => x.id === id);
      CF.user[id] = cfKeysOf(a).filter(x => x !== k); cfSaveKeys(); draw();
    });
    bg.querySelectorAll('[data-kadd]').forEach(b => b.onclick = () => {
      b.textContent = 'Press keys…'; b.classList.add('cf-wait');
      CF.capture = e => {
        e.preventDefault(); e.stopPropagation();
        if (e.key === 'Escape'){ CF.capture = null; draw(); return; }
        const name = cfKeyName(e); if (!name) return;
        CF.capture = null;
        const a = CF_ACT.find(x => x.id === b.dataset.kadd);
        for (const o of CF_ACT) if (o !== a && cfKeysOf(o).includes(name)){ CF.user[o.id] = cfKeysOf(o).filter(x => x !== name); toast(`${name} no longer does "${o.label}".`); }
        if (!cfKeysOf(a).includes(name)) CF.user[a.id] = [...cfKeysOf(a), name];
        cfSaveKeys(); draw();
      };
    });
  };
  const close = () => { CF.capture = null; bg.remove(); };
  bg.onclick = e => { if (e.target === bg) close(); };
  document.body.appendChild(bg);
  draw();
}

// ---------------------------------------------------------------- selecting more
// add: what is selected stays selected and these join it (Shift held on the right-click that opened the menu)
function cfPickMany(list, add){
  if (!add) W.multi.clear();
  else if (W.sel && !W.multi.size) W.multi.set(mkey(W.sel.cell, W.sel.k), {cell: W.sel.cell, k: W.sel.k});
  for (const [ck, r] of list) W.multi.set(mkey(ck, r.k), {cell: ck, k: r.k});
  if (!list.length){ if (!add) W.sel = null; toast('Nothing to select.'); }
  else if (list.length === 1 && !add){ W.multi.clear(); selectRef(list[0][0], list[0][1].k); return; }
  else { const l = list[list.length - 1]; W.sel = {cell: l[0], k: l[1].k}; W.tab = 'sel'; toast(`Selected ${W.multi.size} objects.`); }
  renderWside(); drawMap(); if (V3.on) v3Refresh();
}
function cfSelectAll(){ cfPickMany(visibleRefs().filter(([ck, r]) => !refLocked(ck, r) && (W.ext || ck === W.key))); }
async function cfSelectWithContents(ck, r){
  let c;
  try { c = await api('/api/ref/contents?' + new URLSearchParams({cell: ck, ref: r.k})); } catch (e){ return toast(e.message, true); }
  const want = new Set([r.k, ...(c.on || [])]);
  const list = visibleRefs().filter(([k2, x]) => k2 === ck && want.has(x.k));
  if (list.length <= 1){ selectRef(ck, r.k); return toast(`Nothing is standing on ${r.name || r.id}.`); }
  cfPickMany(list);
  toast(`Selected ${r.name || r.id} and the ${list.length - 1} things on it.`);
}
// (every piece of the building it belongs to: a town's by the record Make it kept, any other by what touches it;
// the user, 2026-11-01: moving a town's building, "I seem to be unable to grab every single piece")
async function cfSelectBuilding(ck, r){
  let b;
  try { b = await post('/api/group/building', {cell: ck, ref: r.k}); } catch (e){ return toast(e.message, true); }
  cfPickMany(b.refs.map(x => [x.cell, {k: x.ref}]));
  if (b.refs.length > 1) toast(`Selected the building: ${b.refs.length} pieces${b.how === 'joined' ? ' (those joined to this one)' : ''}. Move it with the arrows; its doors take their interiors' ways out along.`);
}
function cfSelectLike(r, add){ cfPickMany(visibleRefs().filter(([ck, x]) => x.id.toLowerCase() === r.id.toLowerCase() && (W.ext || ck === W.key)), add); }

// ---------------------------------------------------------------- right-click menus
// a small window over the 3D view moved by dragging its title (handle: a selector inside it), kept inside
// the view, and remembered under key for next time
function cfMovable(el, handle, key){
  if (!el || el.dataset.movable) return;
  el.dataset.movable = '1';
  try { const p = JSON.parse(localStorage.getItem('ws-pos-' + key) || 'null'); if (p){ el.style.left = p[0] + 'px'; el.style.top = p[1] + 'px'; el.style.right = 'auto'; el.style.bottom = 'auto'; } } catch (e) {}
  el.addEventListener('pointerdown', e => {
    if (e.button !== 0 || !e.target.closest(handle) || e.target.closest('button,input,select,a')) return;
    e.preventDefault();
    const box = el.offsetParent || document.body, r0 = el.getBoundingClientRect(), b = box.getBoundingClientRect();
    const dx = e.clientX - r0.left, dy = e.clientY - r0.top;
    const move = ev => {
      const x = Math.max(0, Math.min(b.width - 60, ev.clientX - b.left - dx)), y = Math.max(0, Math.min(b.height - 30, ev.clientY - b.top - dy));
      el.style.left = x + 'px'; el.style.top = y + 'px'; el.style.right = 'auto'; el.style.bottom = 'auto';
    };
    el.classList.add('moving');
    const up = () => {
      el.classList.remove('moving');
      removeEventListener('pointermove', move); removeEventListener('pointerup', up);
      try { localStorage.setItem('ws-pos-' + key, JSON.stringify([parseFloat(el.style.left) || 0, parseFloat(el.style.top) || 0])); } catch (e) {}
    };
    addEventListener('pointermove', move); addEventListener('pointerup', up);
  });
}

// what's copied, pasted: at the spot clicked, or (no spot under the mouse) placed with the next click
function cfPasteItem(at){
  if (!W.clip) return null;
  if (at) return {label: `📋 Paste ${W.clip.label} here`, act: () => { W.groupPlace = {items: W.clip.items, label: W.clip.label, yaw: 0}; placeGroupAt(at[0], at[1], V3.on ? at[2] : null); }};
  return {label: `📋 Paste ${W.clip.label}… (click where it goes)`, act: () => startGroupPlace(W.clip.items, W.clip.label)};
}
function cfPasteInPlaceItem(){
  return W.clip && W.clip.at ? {label: `📋 Paste ${W.clip.label} in place`, act: pasteInPlace} : null;
}

// hit: [cell, ref] under the mouse (or null); at: the world spot [x, y, z] under it (or null)
// opt: {favs: true} for Shift+F, your favourites alone (ctxmenu.js)
function cfMenuAt(e, hit, at, locked, opt){
  if (!cfWorldOn() || !W.key) return;
  if (W.mode === 'paths'){ peMenu(e); return; }
  const items = [], pt = {x: e.clientX, y: e.clientY}, tok = {};
  let roomName = null;
  const sep = () => { if (items.length && items[items.length - 1] !== '-') items.push('-'); };
  const head = t => items.push({label: t, disabled: true, head: true});
  if (hit && W.multi.size > 1 && inMulti(hit[0], hit[1].k)){
    head(`${W.multi.size} objects`);
    items.push({label: '⧉ Copy', act: () => groupDo('copy')}, {label: '✂ Cut', act: () => groupDo('cut')}, {label: 'Duplicate', act: () => groupDo('dup')},
      {label: '⟳ Turn 90°', act: () => groupDo('turn')}, {label: '⟲ Turn 90° the other way', act: () => groupDo('turnback')},
      {label: '⤢ Scale them…', act: () => cfRun('scale')}, {label: '⤡ Tilt them…', act: () => cfRun('tilt')},
      {label: '🎲 Turn each its own way…', act: () => cfRun('turneach')},
      ...(typeof v3AlignItems === 'function' && V3.on ? [{label: '⇹ Align them…', act: () => { const r = W.sel && findRef(W.sel.cell, W.sel.k); pnlMenu(pt, v3AlignItems(W.multi.size, r ? r.id : 'the last picked', v3Align)); }}] : []),
      {label: '🫳 Settle them', act: () => cfSettle({refs: [...W.multi.values()].map(m => m.k), cell: hit[0]}, `${W.multi.size} objects`)},
      {label: '🫳 Settle them, tipping over what can\'t stand', act: () => cfSettle({refs: [...W.multi.values()].map(m => m.k), cell: hit[0], tip: true}, `${W.multi.size} objects`)},
      {label: '⇄ Replace them with…', act: () => cfRun('replace')},
      {label: '⚙ Make the statics scriptable…', act: () => msOpen({group: true, cell: hit[0]})},
      {label: '🧩 Save as a prefab…', act: () => { const f = $('#g-prefabname'); if (f) f.value = ''; groupDo('prefab'); }});
    if (W.clip) items.push(cfPasteItem(null));
    if (cfPasteInPlaceItem()) items.push(cfPasteInPlaceItem());
    if (typeof twObjectItems === 'function') items.push(...twObjectItems(null, null));
    sep(); items.push({label: '◌ Hide them (H)', act: () => cfRun('hide')}, {label: 'Hide everything else (Shift+H)', act: () => cfRun('isolate')},
      {label: 'Clear the selection', act: () => cfRun('clearsel')}, {label: 'Delete all of them', act: () => groupDo('delete')});
  } else if (hit){
    const [ck, r] = hit;
    const same = W.sel && W.sel.cell === ck && W.sel.k === r.k;
    // (Shift held: what was selected stays selected and this joins it, so "Select all the X here" adds to the selection
    // instead of replacing it; the user's recording, 2026-11-04)
    const add = !!(e.shiftKey && (W.sel || W.multi.size) && !same);
    if (add){
      if (W.sel && !W.multi.size) W.multi.set(mkey(W.sel.cell, W.sel.k), {cell: W.sel.cell, k: W.sel.k});
      W.multi.set(mkey(ck, r.k), {cell: ck, k: r.k});
      selectRef(ck, r.k, true); drawMap(); if (V3.on) v3Refresh();
    }
    else if (!same) selectRef(ck, r.k);
    head(r.name || r.id);
    items.push({label: '⌖ Look at it', act: () => cfRun('focus')});
    if (typeof owOpen === 'function') items.push({label: '🗂 Its card', title: 'Everything about it in one card: details, what it does, its looks; under the view or ⧉ in a window', act: () => owOpen(ck, r.k)});
    items.push({label: '📌 Pin it in its own panel', act: () => wpPin(ck, r)});
    if (r.type === 'ACTI' && /bed/i.test(r.id || '')) items.push({label: '🛏 Rent out beds…', title: "A person here rents the beds in this place through the Beds topic, as at the game's inns", act: () => cfRentModal(ck)});
    // (its own page to work on it in, when its kind has one: Browse's record is a finder, not a workbench)
    const tool_ = typeof otTool === 'function' && r.ri != null ? otTool(r.type) : null;
    if (tool_) items.push({label: '✎ Edit it in ' + tool_.label, act: () => openTool(r.ri, r.type, r.id)});
    if (r.ri != null) items.push({label: '📄 Open its record', act: () => { showView('browse'); openRecord(r.ri, true); }});
    items.push({label: '🔎 Where it\'s used (F1)', act: () => qolUses(r.id)});
    sep();
    items.push({label: '⧉ Copy', act: () => groupDo('copy')}, {label: '✂ Cut', act: () => groupDo('cut')});
    if (W.clip) items.push(cfPasteItem(at));
    if (cfPasteInPlaceItem()) items.push(cfPasteInPlaceItem());
    items.push({label: 'Duplicate', act: () => selAction('dup')}, {label: '⟳ Turn 90°', act: () => groupDo('turn')}, {label: '⤡ Tilt…', act: () => cfRun('tilt')}, {label: '⤢ Scale…', act: () => cfRun('scale')});
    // (another view open: link this door with one there, send or move this there; twowin.js)
    if (typeof twObjectItems === 'function') items.push(...twObjectItems(ck, r));
    if (V3.on) items.push({label: '⤓ Set it down on what\'s below', act: () => v3DropToFloor()});
    // (gravity for a moment: the thing itself, or a piece of furniture and everything lying on it; settle.py)
    if (['STAT', 'ACTI', 'CONT'].includes(r.type) && !r.arch && r.b && Math.max(r.b[3] - r.b[0], r.b[4] - r.b[1]) * (r.s || 1) > 140)
      items.push({label: '🫳 Settle everything on it', act: () => cfSettle({cell: ck, at: r.p.slice(0, 3), radius: Math.max(r.b[3] - r.b[0], r.b[4] - r.b[1]) * (r.s || 1) / 2 + 20}, 'what lies on ' + (r.name || r.id))},
        {label: '🫳 Settle everything on it, tipping over what can\'t stand', act: () => cfSettle({cell: ck, at: r.p.slice(0, 3), radius: Math.max(r.b[3] - r.b[0], r.b[4] - r.b[1]) * (r.s || 1) / 2 + 20, tip: true}, 'what lies on ' + (r.name || r.id))});
    else if (!r.arch) items.push({label: '🫳 Settle it', act: () => cfSettle({cell: ck, refs: [r.k]}, r.name || r.id)},
      {label: '🫳 Settle it, tipping it over if it can\'t stand', act: () => cfSettle({cell: ck, refs: [r.k], tip: true}, r.name || r.id)});
    items.push({label: '⇄ Swap for something else…', act: () => { PNL.show('world', 'sel'); setTimeout(() => { const s = $('#w-swap'); if (s) s.focus(); }, 50); }});
    items.push({label: `⇄ Replace every ${r.name || r.id} here…`, act: () => qolReplace(r.id)});
    items.push({label: `${add ? 'Add' : 'Select'} all the ${r.name || r.id} here${add ? ' to the selection' : ''}`, act: () => cfSelectLike(r, add)});
    if (r.tb || r.arch || r.type === 'DOOR') items.push({label: '▣ Select the whole building', act: () => cfSelectBuilding(ck, r)});
    // a shelf, a table, a counter, a crate: it and everything standing on it, in one go (the Workshop reads
    // the geometry, the same way it reads the game's dressed shelves)
    if (['STAT', 'ACTI', 'CONT'].includes(r.type)) items.push({label: '⊞ Select it with everything on it', act: () => cfSelectWithContents(ck, r)});
    items.push({label: '◌ Hide it (H)', act: () => cfRun('hide')}, {label: 'Hide everything else (Shift+H)', act: () => cfRun('isolate')});
    if (r.type === 'DOOR'){
      sep();
      if (r.to) items.push({label: '→ Go where it leads', act: () => selAction('gotodest')}, {label: '📍 Pick where you arrive…', act: () => selAction('arrive')});
      // (where it leads, in another view, both live: twowin.js)
      if (r.to && typeof twPanelOpen === 'function' && !TW.embed) items.push({label: '⧉ Open where it leads in a second view', act: () => twPanelOpen(r.to.key, r.to)});
      if (!r.to) items.push({label: 'Make it lead somewhere…', act: () => { PNL.show('world', 'sel'); setTimeout(() => { const s = $('#w-relink'); if (s) s.focus(); }, 50); }});
      if (W.info && W.info.interior) items.push({label: '🌀 Make it lead elsewhere in this place…', act: () => doorWithinPlace(ck, r)});
    }
    if (['STAT', 'ACTI', 'CONT', 'DOOR'].includes(r.type) && typeof dressProbe === 'function'){
      // (dress this piece the game's way: shown once the Workshop has answered whether the game dresses
      // this model; a menu opened before the answer is rebuilt with the entry when it comes)
      const d = W.dressable && W.dressable[dressKey(ck, r.k)];
      if (d && d.dressable){
        sep();
        items.push({label: d.dressed ? '🎲 Dress again (a fresh draw from the game\'s dressings)' : '🪄 Dress this (the game\'s way)', act: () => { if (!(W.sel && W.sel.k === r.k)) selectRef(ck, r.k, true); dressPiece(ck, r.k, r.name || r.id); }});
        items.push({label: '➕ Add one thing', act: () => { if (!(W.sel && W.sel.k === r.k)) selectRef(ck, r.k, true); addOne(ck, r.k, r.name || r.id); }});
        if (d.book_dressings) items.push({label: '📚 Fill with books', act: () => { if (!(W.sel && W.sel.k === r.k)) selectRef(ck, r.k, true); dressPiece(ck, r.k, r.name || r.id, true); }});
      }
      else { const p = dressProbe(ck, r); if (p) p.then(d2 => { if (d2 && d2.dressable && cfMenuOpen && cfMenuOpen.isConnected && cfMenuOpen._tok === tok){ cfMenuOpen.remove(); cfMenuAt(e, hit, at, locked, opt); } }); }
    }
    if (['STAT', 'ACTI', 'CONT', 'DOOR', 'LIGH', 'MISC'].includes(r.type)){
      // secret entrances (web/secretdoor.js); a light (a log pile) or a misc thing with a model can be one too
      // (the user tried a log pile and found no entry): a door to somewhere, an ordinary object again, a rotating or sliding panel
      sep(); head('Secret entrance');
      if (typeof sdMenuItems === 'function') items.push(...sdMenuItems(ck, r));
      else items.push({label: '🚪 Make it a hidden door', act: () => selAction('secretdoor')});
    }
    if (r.type === 'STAT'){
      // (statics hold no script in the game: as activators they can, one or every one: scriptable.js)
      sep(); items.push({label: '⚙ Make scriptable (an activator)…', act: () => msOpen({cell: ck, ref: r})});
    }
    // what it does in play (OpenMW 0.52, records.js): a chest that's a trap or glows until opened, and "when... then..." for
    // anything the player opens, uses or reads (the user 2026-11-02: "on right click menus, like ... shelves and tables")
    const ITEMS = ['MISC', 'WEAP', 'ARMO', 'CLOT', 'ALCH', 'INGR', 'APPA', 'LOCK', 'PROB', 'REPA', 'LIGH'];
    if (typeof rcOpenWith === 'function' && (['CONT', 'ACTI', 'DOOR', 'BOOK'].includes(r.type) || ITEMS.includes(r.type))){
      sep(); head('What it does');
      const nm = r.name || r.id, here = W.info && W.info.interior ? (W.info.name || '') : '';
      if (r.type === 'CONT'){
        items.push({label: '⚠ Make it a trap…', act: () => rcOpenWith('traps', {name: nm + ' trap', objects: [r.id], cell: here, spell: '', once: true, text: ''})});
        items.push({label: '✨ Glows until opened, with loot…', act: () => rcOpenWith('loot', {name: nm + ' treasure', what: ['potion', 'misc'], words: [], min: 0, max: 0, count: 2, chance: 100, perlevel: 0,
          containers: [r.id], npcs: [], glow: '#ffd678'})});
      }
      const when = r.type === 'BOOK' ? 'read' : ITEMS.includes(r.type) ? 'use' : 'activate';
      const verb = {read: 'read', use: 'used', activate: r.type === 'CONT' || r.type === 'DOOR' ? 'opened' : 'activated'}[when];
      items.push({label: `⚡ When ${verb}…`, act: () => vwRun('myrec', () => rcOpenWith('happens', {name: '', when, ids: [r.id], water: false, daily: false, once: false, chance: 100, by: null, miss: '', then: [{do: 'say', text: ''}]}))});
    }
    if (r.type === 'NPC_' || r.type === 'CREA'){ sep(); items.push({label: '💬 Dialogue', act: () => selAction('talk')}, {label: r.type === 'CREA' ? '🐾 Edit creature' : '👤 Edit character', act: () => selAction('char')}); }
    sep();
    // (a building piece: what the game stands at this joint, most often first, laid as one change; fixhere.js)
    if (r.arch && W.info && W.info.interior && typeof fixhereMenu === 'function') items.push({label: '🧱 Fix here: what the game stands at this joint…', act: () => fixhereMenu(ck, r.k, pt, null)});
    // (an outer wall of a place built from pieces: a room added through it, previewed as the kit's pieces; extend.js)
    if (r.arch && W.info && W.info.interior && typeof extendStart === 'function') items.push({label: '➕ Add a room through this wall…', act: () => extendStart(ck, r.k, at ? [at[0], at[1], V3.on && at[2] != null ? at[2] : null] : null)});
    // (Extend mode from this piece: its open faces lit, the game's candidates for each; extend.js)
    if (r.arch && W.info && W.info.interior && typeof extendMode === 'function') items.push({label: '⬚ Extend from here…', act: () => extendMode(true, ck, {ref: r.k})});
    // (outdoors, a building's piece or door: the interior built inside it; frombuilding.js)
    // (Fit the ground for the building piece itself, not for its door: a trapdoor was "not a building piece")
    // (outdoors, a gate or a door: a landing and an even ramp to it from the road or the open ground; gateway.js)
    if (typeof gwMenuItem === 'function'){ const gw = gwMenuItem(ck, r); if (gw) items.push(gw); }
    if (typeof fbMenuItem === 'function'){ const fb = fbMenuItem(ck, r); if (fb){ items.push(fbCheckItem(ck, r)); items.push(fb); if (typeof riMenuItem === 'function'){ const ri = riMenuItem(ck, r); if (ri) items.push(ri); } if (r.arch) items.push(gfMenuItem(ck, r)); } }
    if (r.arch && !(typeof FB_NOT_BUILDING !== 'undefined' && FB_NOT_BUILDING.test(r.id))) items.push({label: '↻ Other pieces that fit here', act: () => selAction('variants')});
    // (how a person or a creature moves, straight from here: it was three clicks down, the user: "should be easier to find")
    if (r.ri != null && ['NPC_', 'CREA'].includes(r.type) && typeof anShow === 'function') items.push({label: '🎞 Animations and text keys…', act: () => anShow(r.ri, (r.name || r.id) + ': animation & text keys')});
    if (r.ri != null && !['NPC_', 'LEVC', 'LEVI'].includes(r.type) && typeof asShow === 'function') items.push({label: '🧩 Model & textures…', act: () => asShow(r.ri, (r.name || r.id) + ': model & textures', {cell: ck, k: r.k})});
    if (['STAT', 'ACTI', 'CONT', 'MISC', 'DOOR', 'LIGH', 'WEAP', 'ARMO', 'CLOT'].includes(r.type)) items.push({label: '🎨 Retexture…', act: () => selAction('retex')});
    // (a new piece of this kind with the game's numbers for its material; forge.js)
    if ((r.type === 'WEAP' || r.type === 'ARMO') && typeof forgeShow === 'function'){
      items.push({label: '⚒ Forge a new piece like this…', act: () => forgeShow({kind: r.type === 'WEAP' ? 'weapon' : 'armor', like: r.ri})});
      items.push({label: '🌐 Into the world…', act: () => forgeShow({world: r.id})});
    }
    items.push({label: '🔊 Add a sound…', act: () => selAction('sound')});
    sep();
    if (r.mine) items.push({label: '↶ Undo my changes to it', act: () => selAction('restore')});
    items.push({label: 'Delete', act: () => selAction('delete')});
  } else {
    head(W.info ? (W.info.name || W.info.region || 'Here') : 'Here');
    // a red cross: something your mod took out, to bring back
    if (at && W.marks && typeof qolChanges === 'function'){
      const reach = V3.on ? 70 : 14 / W.cam.z;
      const near = qolChanges().filter(x => x.kind === 'gone').map(x => [Math.hypot(x.r.p[0] - at[0], x.r.p[1] - at[1]), x]).sort((a, b) => a[0] - b[0])[0];
      if (near && near[0] < reach) items.push({label: `↶ Bring back ${near[1].r.name || near[1].r.id}`, act: () => qolRestore([near[1]])}, '-');
    }
    if (typeof QOL !== 'undefined' && QOL.back.length) items.push({label: `← Back to ${QOL.back[QOL.back.length - 1].name} (Alt+←)`, act: () => qolBack()});
    if (W.hide.size) items.push({label: `Show the ${W.hide.size} hidden again (Alt+H)`, act: () => cfRun('unhide')});
    if (W.clip) items.push(cfPasteItem(at));
    if (at) items.push({label: '🫳 Settle what\'s loose here…', act: () => cfSettleAsk(at)});
    // (a building put together from the game's pieces on the prefab workbench, then set down here in one go; bench.js)
    if (W.ext && typeof benchOpen === 'function') items.push({label: '🔨 Prefab workbench…', act: () => benchOpen()});
    // (indoors: one of the game's buildings that fits these rooms, set down outside with the doors linked; frombuilding.js)
    if (typeof goMenuItem === 'function'){ const go = goMenuItem(); if (go) items.push(go); }
    if (at) items.push({label: '▶ Play here', act: () => playHere({cell: cellKeyAt(at[0], at[1]), x: at[0], y: at[1], z: V3.on && at[2] != null ? at[2] + 60 : groundZ(at[0], at[1]) + (W.ext ? 60 : 40), rz: 0})});
    // (a locked building piece under the mouse: Fix here on it without selecting it; else the edge nearest the spot)
    if (W.info && W.info.interior && locked && locked[1].arch && typeof fixhereMenu === 'function') items.push({label: `🧱 Fix here: what the game stands at ${locked[1].name || locked[1].id}…`, act: () => fixhereMenu(locked[0], locked[1].k, pt, null)});
    if (W.info && W.info.interior && locked && locked[1].arch && typeof extendStart === 'function') items.push({label: '➕ Add a room through this wall…', act: () => extendStart(locked[0], locked[1].k, at ? [at[0], at[1], V3.on && at[2] != null ? at[2] : null] : null)});
    // (outdoors, a locked building under the mouse: checked, or given an interior, without unlocking it; neither
    // moves it, and "Check this building" was out of reach with the lock on, 2026-10-27)
    if ((W.ext || (W.info && W.info.like_exterior)) && locked && locked[1].arch && typeof fbMenuItem === 'function'){
      const fb = fbMenuItem(locked[0], locked[1]);
      if (fb){ sep(); const ck_ = fbCheckItem(locked[0], locked[1]); if (ck_) items.push(ck_); items.push(fb); if (typeof riMenuItem === 'function'){ const ri = riMenuItem(locked[0], locked[1]); if (ri) items.push(ri); } }
    }
    if (W.info && W.info.interior && typeof extendMode === 'function') items.push({label: (typeof EXM !== 'undefined' && EXM.on) ? '⬚ Leave Extend mode' : '⬚ Extend by piece (open edges lit, the game\'s candidates)…', act: () => extendMode(!(typeof EXM !== 'undefined' && EXM.on), W.info.key, locked && locked[1].arch ? {ref: locked[1].k} : null)});
    // (a locked piece that takes a dressing, a Daedric platform, a built-in shelf: dressed without unlocking
    // it, the user: "even if lock walls and buildings is checked, it should still be possible to dress
    // surfaces that can take it")
    if (locked && locked[1].arch && ['STAT', 'ACTI', 'CONT'].includes(locked[1].type) && typeof dressProbe === 'function'){
      const [lck, lr] = locked, ld = W.dressable && W.dressable[dressKey(lck, lr.k)];
      if (ld && ld.dressable){
        sep();
        items.push({label: ld.dressed ? '🎲 Dress again (a fresh draw from the game\'s dressings)' : '🪄 Dress this (the game\'s way)', act: () => dressPiece(lck, lr.k, lr.name || lr.id)});
        if (ld.book_dressings) items.push({label: '📚 Fill with books', act: () => dressPiece(lck, lr.k, lr.name || lr.id, true)});
        items.push({label: '➕ Add one thing', act: () => addOne(lck, lr.k, lr.name || lr.id)});
      }
      else { const p = dressProbe(lck, lr); if (p) p.then(d2 => { if (d2 && d2.dressable && cfMenuOpen && cfMenuOpen.isConnected && cfMenuOpen._tok === tok){ cfMenuOpen.remove(); cfMenuAt(e, hit, at, locked, opt); } }); }
    }
    else if (W.info && W.info.interior && at && typeof fixhereMenu === 'function') items.push({label: '🧱 Fix this edge: what the game stands here…', act: () => fixhereMenu(W.info.key, null, pt, [at[0], at[1], V3.on && at[2] != null ? at[2] : null])});
    if (W.info && W.info.ruin && typeof ruinAgain === 'function') items.push({label: '🎲 Make this place again', act: () => ruinAgain(W.info.key)});
    if (W.info && W.info.interior) items.push({label: '🔧 Find gaps here', act: () => fixitOpen(W.info.key)}, {label: '🩺 Check this place', act: () => placecheckOpen(W.info.key)});
    if (W.info && W.info.interior && typeof redrawPaths === 'function') items.push({label: '🧭 Redraw the walking paths', act: () => redrawPaths()});
    // (another view on this place, or the game's version of it; with one open: follow it, its lighting; twowin.js)
    if (typeof twPlaceItems === 'function') items.push(...twPlaceItems());
    items.push({label: 'Select everything you can see', act: () => cfSelectAll()});
    if (W.sel || W.multi.size) items.push({label: 'Clear the selection', act: () => cfRun('clearsel')});
    sep(); items.push({label: '▤ Panels and layouts…', act: () => PNL.windowsMenu('world', pt)}, {label: '⌘ All commands… (Ctrl+K)', act: () => cfPalette()});
  }
  // the room under the click (a floor piece, a wall, a thing in it, or empty floor): furnish it the game's
  // way, again, or as another kind of room; shown once the Workshop has said which room is there
  const spot = at || (hit && hit[1] && hit[1].p) || null;
  const rck = hit ? hit[0] : (W.info && W.info.interior ? W.key : null);
  if (spot && rck && typeof roomProbe === 'function' && !(hit && W.multi.size > 1 && inMulti(hit[0], hit[1].k))){
    const ri = W.roomInfo && W.roomInfo[roomKey(rck, spot)];
    if (ri && ri.room != null){
      sep();
      const nm = ri.name || 'room'; roomName = nm;
      items.push({label: ri.furnished ? `🎲 Furnish the ${nm} again (${ri.furnished} things now)` : `🪑 Furnish the ${nm} (the game's way)`, act: () => furnishRoom(rck, ri.room, null, nm)});
      items.push({label: `🪑 Furnish the ${nm} as…`, act: () => { const ms = ri.purposes.map(p => ({label: (p === ri.purpose ? '● ' : '') + p, act: () => furnishRoom(rck, ri.room, p, nm)})); setTimeout(() => pnlMenu(pt, ms), 0); }});
      // between one piece and a whole house: every dressable piece in the room, one Undo
      if (ri.pieces && typeof dressRoom === 'function') items.push({label: `🪄 Dress everything in the ${nm} (${ri.pieces} pieces, the game's way)`, act: () => dressRoom(rck, ri.room, nm)});
      // (a room the plan knows comes out whole, its pieces and furniture, the wall closing again; extend.js)
      if (ri.tiles && !ri.traced && ri.planned && typeof extendRemoveRoom === 'function') items.push({label: `✂ Remove the ${nm} (its pieces and furniture; the wall closes again)`, act: () => extendRemoveRoom(rck, ri.room, nm)});
    } else {
      const p = roomProbe(rck, spot);
      // (the menu drawn again with everything it was given: the locked wall under the mouse too, or its
      // "Fix here" and "Add a room through this wall" went missing whenever the room's answer came late)
      if (p) p.then(r2 => { if (r2 && r2.room != null && cfMenuOpen && cfMenuOpen.isConnected && cfMenuOpen._tok === tok){ cfMenuOpen.remove(); cfMenuAt(e, hit, at, locked, opt); } });
    }
  }
  // (the grid, put where you clicked: level on a floor, upright along a wall; world3d.js)
  if (V3.on && V3.lastPick && V3.lastPick.point && typeof v3GridHere === 'function'){
    const pk = V3.lastPick, wall = pk.normal && Math.abs(pk.normal.z) <= 0.7;
    sep(); items.push({label: wall ? '▦ Put the grid here, on this wall' : '▦ Put the grid here, level at this height', act: () => v3GridHere(pk)});
  }
  // (this place in a second view, whatever was clicked; twowin.js)
  if (typeof twHereItems === 'function'){ const tw = twHereItems(); if (tw.length){ sep(); items.push(...tw); } }
  // (what other parts of the Workshop add: Create here, Populate; each sorted into its group like the rest)
  for (const f of CF_MENU_MORE){ try { items.push(...(f(e, hit, at, locked) || [])); } catch (err) {} }
  while (items[items.length - 1] === '-') items.pop();
  // the kind of thing right-clicked, for the menu's quick actions (ctxmenu.js)
  const r_ = hit && hit[1];
  const kind = !hit ? (locked && locked[1].arch ? 'piece' : 'spot') : (W.multi.size > 1 && inMulti(hit[0], r_.k)) ? 'group'
    : ['DOOR', 'NPC_', 'CREA'].includes(r_.type) ? r_.type : r_.arch ? 'piece'
    : (['STAT', 'ACTI', 'CONT'].includes(r_.type) && r_.b && Math.max(r_.b[3] - r_.b[0], r_.b[4] - r_.b[1]) * (r_.s || 1) > 140) ? 'furniture'
    : ['WEAP', 'ARMO', 'CLOT', 'MISC', 'BOOK', 'ALCH', 'INGR', 'APPA', 'LIGH'].includes(r_.type) ? 'item' : 'thing';
  // (the names in its entries, so a favourite is kept by what it does: "Select all the * here", "Furnish the * again")
  const names = [r_ && r_.name, r_ && r_.id, locked && locked[1].name, locked && locked[1].id, roomName, W.clip && W.clip.label,
    W.info && W.info.name, typeof QOL !== 'undefined' && QOL.back.length ? QOL.back[QOL.back.length - 1].name : null];
  const m = typeof cmMenu === 'function' ? cmMenu(pt, items, {kind, names, favs: !!(opt && opt.favs)}) : pnlMenu(pt, items);
  m._tok = tok;                    // (a late answer redraws only the menu it was asked for)
  cfMenuOpen = m;
  if (typeof cmMenu !== 'function') m.querySelectorAll('button').forEach((b, n) => { const it = items.filter(x => x !== '-')[n]; if (it && it.head){ b.className = 'phd'; } });
}
// (functions (e, hit, at, locked) → entries, added to the right-click menu by other parts of the Workshop)
const CF_MENU_MORE = [];
let cfMenuOpen = null;      // (the right-click menu showing now, to rebuild when a late answer adds an entry)

// Settle (settle.py): loose things fall onto what's under them, rise out of what they're sunk into, are
// nudged back over what holds them and apart from each other, by their real shapes. One Undo.
async function cfSettle(q, what){
  if (!await needProject()) return;
  toast('Settling ' + what + '…');
  try {
    const r = await post('/api/settle', Object.assign({cell: W.key}, q));
    const R_ = r.report || {};
    if (!r.moves.length) return toast(R_.note || `Everything there rests as it is (${R_.n || 0} looked at).`);
    const bits = [R_.dropped && `${R_.dropped} dropped`, R_.raised && `${R_.raised} lifted out of what they were sunk in`, R_.nudged && `${R_.nudged} nudged back over what holds them`, R_.apart && `${R_.apart} moved apart`,
      R_.tipped && `${R_.tipped} tipped over`].filter(Boolean);
    await groupAction('/api/group/move', {moves: r.moves}, `Settled ${r.moves.length} of ${R_.n} things (${bits.join(', ')})`);
  } catch (e){ toast(e.message, true); }
}
// how far round the spot to settle; and the same, tipping over what can't stand where it is (a bottle on its
// side, a broom stood up on nothing): settle.py's tip, which leaves what the game leans or lays on purpose
function cfSettleAsk(at){
  const sizes = [['A small spot (a table top)', 90], ['This corner (2 m)', 200], ['The room around (5 m)', 500], ['The whole place', 99999]];
  const spot = [at[0], at[1], V3.on && at[2] != null ? at[2] : null];
  pnlMenu(QOL_PT || {x: innerWidth / 2, y: innerHeight / 2}, [
    ...sizes.map(([l, rad]) => ({label: l, act: () => cfSettle({at: spot, radius: rad}, l.toLowerCase())})),
    {label: 'Tipping over what can\'t stand:', disabled: true, head: true},
    ...sizes.map(([l, rad]) => ({label: '↘ ' + l, act: () => cfSettle({at: spot, radius: rad, tip: true}, l.toLowerCase())}))]);
}
function cfRun(id){ const a = CF_ACT.find(x => x.id === id); if (a) a.run(); }

// the flat map, and the object lists in the panels
cv.addEventListener('contextmenu', e => {
  e.preventDefault();
  if (W.noCtx && Date.now() - W.noCtx < 600) return;      // (a right-drag that moved the map: no menu, the mode stays)
  if (W.mode === 'paths'){ peMenu(e); return; }
  if (W.mode){ setMode(null); return; }
  const hit = hitTest(e.offsetX, e.offsetY);
  cfMenuAt(e, hit, toWorld(e.offsetX, e.offsetY));
});
$('#world').addEventListener('contextmenu', e => {
  const ok = e.target.closest('[data-ok]'); if (!ok) return;
  const r = findRef(W.key, ok.dataset.ok); if (!r) return;
  e.preventDefault();
  cfMenuAt(e, [W.key, r], null);
});
// no browser menu (Back, Reload, Print…) anywhere in the Workshop. The 3D view opens its menu as the button comes up,
// so the browser's right-click lands on that new menu, not the view. Text boxes and selected text keep it, for Copy and Paste.
document.addEventListener('contextmenu', e => {
  const t = e.target;
  if (t.closest && t.closest('input, textarea, select, [contenteditable=""], [contenteditable="true"]')) return;
  const s = getSelection();
  if (s && !s.isCollapsed && String(s).trim()) return;
  e.preventDefault();
});

// the menus at the top (Help, OpenMW…) stay inside the window, however narrow it is
function cfKeepInside(m){
  if (getComputedStyle(m).display === 'none') return;
  // (where it would be without the shift; only a changed shift is written, so this doesn't set itself off again)
  const now = parseFloat((m.style.transform.match(/-?[\d.]+/) || [0])[0]) || 0, r = m.getBoundingClientRect();
  const left = r.left - now, right = r.right - now;
  const dx = left < 8 ? Math.round(8 - left) : right > innerWidth - 8 ? Math.round(innerWidth - 8 - right) : 0;
  const want = dx ? `translateX(${dx}px)` : '';
  if (m.style.transform !== want) m.style.transform = want;
}
document.querySelectorAll('.omwmenu').forEach(m => new MutationObserver(() => cfKeepInside(m)).observe(m, {attributes: true, attributeFilter: ['style', 'class']}));

// ---------------------------------------------------------------- the status bar
function cfStatus(){
  if (!cfWorldOn() || typeof PNL === 'undefined' || !PNL.spaces.world) return;
  cfCss();
  let bar = $('#wstatus');
  if (!bar){
    bar = document.createElement('div'); bar.id = 'wstatus';
    PNL.spaces.world.els.center.appendChild(bar);
    bar.onclick = e => { const c = e.target.closest('[data-copy]'); if (!c) return; navigator.clipboard.writeText(c.dataset.copy).then(() => toast('Copied ' + c.dataset.copy)).catch(() => {}); };
  }
  const n1 = v => Math.round(v), deg = v => Math.round(((v * 180 / Math.PI) % 360 + 360) % 360);
  const parts = [];
  if (W.info){
    const i = W.info;
    parts.push(`<span><b>${esc(i.name || i.region || (i.interior ? i.key : 'Wilderness'))}</b>${i.interior ? '' : ` <span title="The cell">(${i.gx}, ${i.gy})</span>`}</span>`);
  } else parts.push('<span>No place open</span>');
  if (W.mode){
    const what = {place: 'Placing ' + (W.placeName || ''), group: 'Placing ' + ((W.groupPlace || {}).label || 'a group'), play: 'Pick where to play', arrive: 'Pick the arrival spot', region: 'Painting regions', landmap: 'Marking cells for shaping', landshape: 'Drawing a land shape'}[W.mode] || W.mode;
    parts.push(`<span class="mode">${esc(what)} · Esc stops</span>`);
  }
  if (V3.on && V3.pos){
    const [x, y, z] = v3CamWorld(), dirs = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'];
    const f = dirs[((Math.round(V3.yaw / (Math.PI / 4)) % 8) + 8) % 8];
    parts.push(`<span data-copy="${n1(x)}, ${n1(y)}, ${n1(z)}" title="Where the camera is (click to copy)">👁 ${n1(x)}, ${n1(y)}, ${n1(z)} · facing ${f}</span>`);
  } else if (W.mouse && W.key && typeof toWorld === 'function'){
    const [x, y] = toWorld(W.mouse[0], W.mouse[1]);
    parts.push(`<span data-copy="${n1(x)}, ${n1(y)}" title="Under the mouse (click to copy)">✛ ${n1(x)}, ${n1(y)}</span>`);
  }
  const r = cfSelRef();
  if (W.multi.size > 1) parts.push(`<span><b>${W.multi.size} selected</b></span>`);
  else if (r) parts.push(`<span data-copy="${n1(r.p[0])}, ${n1(r.p[1])}, ${n1(r.p[2])}" title="What's selected (click to copy where it is)"><b>${esc(r.name || r.id)}</b> · ${n1(r.p[0])}, ${n1(r.p[1])}, ${n1(r.p[2])} · ${deg(r.p[5])}°${r.s && r.s !== 1 ? ' · ×' + r.s : ''}${r.mine ? ' · <span class="on">changed</span>' : ''}</span>`);
  if (W.onlyMine) parts.push('<span class="mode" title="Only what your mod changed is shown (☑ Show)">Only my changes</span>');
  if (W.hide.size) parts.push(`<span title="Hidden for now: Alt+H shows them again">◌ ${W.hide.size} hidden</span>`);
  if (W.locks && W.locks.size) parts.push(`<span title="Locked in the Objects list (🔒): they can't be picked or moved">🔒 ${W.locks.size} locked</span>`);
  if (V3.on) parts.push(`<span title="Move and turn in steps of (the bar over the view)">Snap ${V3.grid || 'off'} · ${V3.angle ? V3.angle + '°' : 'off'}</span>`);
  parts.push('<span class="grow"></span>');
  parts.push(typeof LINK !== 'undefined' && LINK.connected ? '<span class="on lk" title="The game is running and linked: changes show up in it">● In game</span>' : '<span class="lk" title="Start the game from the Workshop to see changes in it live">○ Game not linked</span>');
  parts.push('<span class="hint" title="Every command, place and record in one search box">Ctrl+K commands</span>');
  const h = parts.join('');
  if (h !== CF.status){ CF.status = h; bar.innerHTML = h; }
}
setInterval(cfStatus, 250);

// ---------------------------------------------------------------- the command palette
function cfCommands(){
  const out = [], world = fn => () => { if (!cfWorldOn()) showView('world'); setTimeout(fn, 30); };
  for (const a of CF_ACT){
    if (a.id === 'palette') continue;
    out.push({g: a.world || a.v3 ? 'World map' : 'Commands', label: a.label, keys: cfKeysOf(a)[0], run: a.world || a.v3 ? world(a.run) : a.run});
  }
  document.querySelectorAll('nav button[data-view]').forEach(b => out.push({g: 'Pages', label: 'Go to ' + b.textContent.replace(/\d+$/, '').trim(), run: () => showView(b.dataset.view)}));
  if (typeof PNL !== 'undefined' && PNL.spaces.world){
    const sp = PNL.spaces.world;
    for (const [k, t] of Object.entries(sp.types)) if (!t.hidden) out.push({g: 'Panels', label: (PNL.isOpen('world', k) ? 'Show the ' : 'Open the ') + t.title + ' panel', run: world(() => PNL.show('world', k))});
    for (const n of Object.keys(sp.opts.presets)) out.push({g: 'Panels', label: 'Layout: ' + n, run: world(() => PNL.useLayout('world', sp.opts.presets[n]))});
    for (const [n, L] of Object.entries(PNL.layouts('world'))) out.push({g: 'Panels', label: 'My layout: ' + n, run: world(() => PNL.useLayout('world', L))});
  }
  const fn = (name, label) => { if (typeof window[name] === 'function') out.push({g: 'Commands', label, run: () => window[name]()}); };
  fn('projectModal', 'Start or open a mod…'); fn('togOpen', '👥 Build together…'); fn('packBrowse', '🗂 Browse packs…');
  fn('launchModal', 'Game start options…'); fn('reportModal', 'Report a problem…'); fn('aboutModal', 'About the Workshop');
  return out;
}

function cfPalette(){
  cfCss();
  const old = $('#cf-pal'); if (old){ old.remove(); return; }
  const bg = document.createElement('div'); bg.className = 'modal-bg'; bg.id = 'cf-pal';
  bg.innerHTML = `<div class="modal"><input id="cf-q" placeholder="Type a command, a place or a record…" autocomplete="off" spellcheck="false"><div class="cf-l"></div>
    <div class="cf-foot">↑ ↓ to choose · Enter to do it · Esc to close · places and records show up as you type</div></div>`;
  document.body.appendChild(bg);
  const inp = bg.querySelector('#cf-q'), list = bg.querySelector('.cf-l'), cmds = cfCommands();
  let shown = [], on = 0, seq = 0, found = [];
  const close = () => bg.remove();
  const draw = () => {
    const q = inp.value.trim().toLowerCase(), words = q.split(/\s+/).filter(Boolean);
    const hit = c => words.every(w => (c.g + ' ' + c.label).toLowerCase().includes(w));
    shown = (q ? cmds.filter(hit) : cmds.filter(c => c.g !== 'Pages')).slice(0, 40).concat(found);
    on = Math.min(on, Math.max(0, shown.length - 1));
    let g = null;
    list.innerHTML = shown.map((c, n) => (c.g !== g ? `<div class="cf-g">${esc(g = c.g)}</div>` : '') + `<div class="cf-i ${n === on ? 'on' : ''}" data-n="${n}"><span>${esc(c.label)}</span>${c.sub ? `<small>${esc(c.sub)}</small>` : ''}${c.keys ? `<kbd class="cf">${esc(c.keys)}</kbd>` : ''}</div>`).join('')
      || '<div class="msg" style="padding:12px">Nothing matches.</div>';
    const cur = list.querySelector('.cf-i.on'); if (cur) cur.scrollIntoView({block: 'nearest'});
  };
  const pick = n => { const c = shown[n]; if (!c) return; close(); try { const r = c.run(); if (r && r.catch) r.catch(e => toast(e.message, true)); } catch (e){ toast(e.message, true); } };
  let t;
  inp.oninput = () => {
    on = 0; found = []; draw();
    clearTimeout(t);
    const q = inp.value.trim(); if (q.length < 2) return;
    const my = ++seq;
    t = setTimeout(async () => {
      try {
        const [cells, recs] = await Promise.all([api('/api/search?' + new URLSearchParams({q, types: 'CELL', limit: 8})), api('/api/search?' + new URLSearchParams({q, limit: 8}))]);
        if (my !== seq || !bg.isConnected) return;
        found = cells.rows.map(x => ({g: 'Places', label: x.name || x.id, run: () => { showView('world'); worldOpenIndex(x.i); }}))
          .concat(recs.rows.filter(x => !['CELL', 'PGRD', 'LAND', 'LTEX'].includes(x.type)).map(x => ({g: 'Records', label: x.name || x.id, sub: (S.typeLabels[x.type] || x.type) + (x.name ? ' · ' + x.id : ''), run: () => openTool(x.i, x.type, x.id)})));
        draw();
      } catch (e){}
    }, 160);
  };
  inp.onkeydown = e => {
    if (e.key === 'ArrowDown'){ e.preventDefault(); on = Math.min(shown.length - 1, on + 1); draw(); }
    else if (e.key === 'ArrowUp'){ e.preventDefault(); on = Math.max(0, on - 1); draw(); }
    else if (e.key === 'Enter'){ e.preventDefault(); pick(on); }
    else if (e.key === 'Escape'){ e.preventDefault(); e.stopPropagation(); close(); }
  };
  list.onclick = e => { const i = e.target.closest('[data-n]'); if (i) pick(+i.dataset.n); };
  list.onmousemove = e => { const i = e.target.closest('[data-n]'); if (i && +i.dataset.n !== on){ on = +i.dataset.n; list.querySelectorAll('.cf-i').forEach(x => x.classList.toggle('on', +x.dataset.n === on)); } };
  bg.onclick = e => { if (e.target === bg) close(); };
  draw(); inp.focus();
}

// ---- no browser autofill. Edge (2026) offers to save what you type into a field as a "Known Traveler Number" or the like when
// the field is rebuilt right after a request (its rule for a form submitted without a form tag), and the Workshop's panels
// rebuild their fields after every change. A field marked as a one-time code is one the browser never fills or offers to
// save (the user, 2026-11-04: "it never did before and now it's always popping up"); the fields that say otherwise keep it.
function cfNoFill(root){
  const els = [];
  if (root.matches && root.matches('input,textarea')) els.push(root);
  if (root.querySelectorAll) els.push(...root.querySelectorAll('input:not([autocomplete]),textarea:not([autocomplete])'));
  for (const el of els){
    if (el.getAttribute('autocomplete')) continue;
    const t = (el.type || 'text').toLowerCase();
    if (['checkbox', 'radio', 'range', 'file', 'button', 'submit', 'reset', 'hidden', 'color', 'image', 'password'].includes(t)) continue;
    el.setAttribute('autocomplete', el.tagName === 'TEXTAREA' ? 'off' : 'one-time-code');
  }
}
cfNoFill(document.documentElement);
new MutationObserver(ms => { for (const m of ms) for (const n of m.addedNodes) if (n.nodeType === 1) cfNoFill(n); })
  .observe(document.documentElement, {childList: true, subtree: true});


// ---- 🛏 a person here rents out this place's beds (person.rent_beds: the Beds topic, a day's ownership)
function cfRentModal(ck){
  const c = W.cells[ck], ppl = c ? c.refs.filter(x => x.type === 'NPC_') : [];
  if (!ppl.length) return toast('Put the person who rents them in this place first.', true);
  document.querySelectorAll('#rent-bg').forEach(x => x.remove());
  const bg = document.createElement('div'); bg.className = 'modal-bg'; bg.id = 'rent-bg';
  const seen = new Set(), who = ppl.filter(x => !seen.has(x.id.toLowerCase()) && seen.add(x.id.toLowerCase()));
  bg.innerHTML = `<div class="modal" style="width:min(420px,94vw)"><h2>🛏 Rent out beds</h2>
    <div class="frow"><label>Who</label><select class="inp" id="rent-who">${who.map(x => `<option value="${esc(x.id)}">${esc(x.name || x.id)}</option>`).join('')}</select>
      <label>Price</label><div><input class="inp" id="rent-gold" type="number" min="1" value="10" style="width:80px"> gold a day</div></div>
    <p class="msg">Every bed in this place becomes theirs to rent. Asking again changes the price.</p>
    <div class="foot"><button class="btn" id="rent-no">Cancel</button><button class="btn primary" id="rent-go">Rent them out</button></div></div>`;
  document.body.appendChild(bg);
  const close = () => bg.remove();
  $('#rent-no').onclick = close;
  $('#rent-go').onclick = async () => {
    const nm = optTextOf('#rent-who');
    try {
      const r = await post('/api/person/rent', {who: $('#rent-who').value, price: +$('#rent-gold').value || 10, cell: ck});
      close(); toast(r.beds ? `${r.beds} bed${r.beds > 1 ? 's' : ''} for rent from ${nm}.` : 'No beds here the game can sleep in.');
      if (typeof refreshAfterEdits === 'function') refreshAfterEdits();
    } catch (e){ toast(e.message, true); }
  };
}
function optTextOf(sel){ const s = $(sel); return s && s.selectedOptions[0] ? s.selectedOptions[0].textContent : ''; }
