// ---------- The right-click menu, sorted: search, a few quick actions, recent ones, then fixed groups ----------
// (the user: "bloated… hard to find… haphazardly arranged… the length is a problem".) Every entry the menu has
// stays; each goes into one group by what it does, always in the same order and with the same name, and a
// group opens its list beside the menu when the mouse is over it. A group of one entry shows that entry
// itself. Typing (the box has the keys as soon as the menu opens) lists every matching entry with its group's
// name, so nothing nested is ever out of reach; Enter runs the first. The quick actions are the two or three
// that thing is right-clicked for most (a door: go where it leads), the recent ones the last you used.
// The groups, in the order the menu shows them: the thing itself first (what only it has: a door's ways, a
// person's words, a piece of furniture's dressing), then what is done to any object (see it, edit it, move
// it, replace it, change its looks, make it a secret way), then the building, then outward (the room, the
// place, the view). Each group lists its entries in the order of its patterns, so the order is by meaning,
// not by which part of the Workshop added them: turn, tilt, scale, set down, settle; copy, paste, duplicate,
// undo, delete.
const CM_GROUPS = [
  ['This door', '🚪', [/^go where it leads/i, /^pick where you arrive…$/i, /^pick where you arrive, in the other view/i, /^make it lead somewhere/i,
    /lead elsewhere in this place/i, /^link (with|to a door)/i, /^open where it leads in a second view/i, /^open where it leads in a second window/i]],
  ['This person', '🧍', [/^say something/i, /^about /i, /^dialogue/i, /^gear and wares/i, /^trade and services/i, /^travel$/i, /^travel from .* to here$/i,
    /^edit (character|creature)/i, /^test setup/i]],
  ['Scene', '🎬', [/^new scene here/i, /^scene with /i, /^scene when the player comes through/i, /^add .* to the scene$/i, /^the scene starts here/i,
    / stands here$/i, /^camera here, looking at/i, / walks here$/i, /^an effect here$/i]],
  ['Quest', '🧩', [/^next: /i, /^put a quest item here/i, /^next step of/i, /^a job from/i, /^job: /i, /^quest given by/i, /^quest that begins/i]],
  ['Dress it', '🪄', [/^dress (this|again)/i, /^fill with books/i, /^add one thing/i]],
  ['Look and open', '👁', [/^contents$/i, /^look at/i, /^(open its window|its card)/i, /^open its record/i, /^edit it in /i, /^pin it/i, /^where it.s used/i]],
  ['Edit', '✎', [/^copy$/i, /^paste/i, /^duplicate/i, /^save as a prefab/i, /record of its own/i, /^undo my changes/i, /^bring back/i, /^delete/i]],
  ['Move and place', '⟳', [/^turn 90°$/i, /^turn 90° the other way/i, /^tilt/i, /^scale/i, /^align/i, /^set it down/i, /^settle (it|them|everything on it)\b/i,
    /^send a copy to the other view/i, /^move it to the other view/i]],
  ['Replace and select', '⇄', [/^swap for/i, /^replace every/i, /^replace them/i, /^select the whole building/i, /^select all the/i, /^select it with everything/i,
    /^select everything you can see/i, /^clear the selection/i]],
  ['Looks and sound', '🎨', [/^animations and text keys/i, /^model (&|and) textures/i, /^retexture/i, /^add a sound/i, /^forge a new piece/i, /^into the world/i]],
  ['What it does', '⚡', [/^make it a trap/i, /^glows until opened/i, /^when (opened|activated|used|read)…/i, /^make (the statics )?scriptable/i]],
  ['Secret entrance', '🔐', [/^make (it|this) a hidden door/i, /^make this a door to/i, /^rotating panel/i, /^sliding panel/i, /^make it an activator/i,
    /^make this an ordinary object/i]],
  ['Build', '🧱', [/^fix here/i, /^fix this edge/i, /^add a room through/i, /^extend (from here|by piece)|^leave extend mode/i, /^other pieces that fit/i,
    /^check this building/i, /^build an interior inside/i, /^an interior for this building/i, /^roll the interior/i, /^fit the ground/i, /^make a way up to it/i, /^plan a prefab/i, /^prefab workbench/i, /^give this place an outside/i, /^make this (place|dungeon) again/i]],
  ['This room', '🪑', [/^furnish the .* again|^furnish the [^.]*\(the game/i, /^furnish the .* as…/i, /^furnish like/i, /^dress everything in/i, /^remove the .*(its pieces|wall closes)/i]],
  ['This place', '🏠', [/^create here/i, /^populate this place/i, /^someone who.d live here/i, /^settle what.s loose/i, /^play here/i, /^find gaps/i,
    /^check this place/i, /^redraw the walking paths/i, /^copy the lighting/i, /^back to/i]],
  ['View', '▤', [/^hide (it|them)/i, /^hide everything else/i, /^show the .* hidden/i, /^put the grid here/i, /^open a second view here/i,
    /^open a second window here/i, /^open the game.s version/i, /^panels and layouts/i, /^all commands/i]],
];
const CM_MORE = ['More', '…'];
// (which group an entry belongs to is tried in this order, the narrow ones first: "Dress everything in the
// room" is the room's, not "Dress it"; "Copy the lighting" the place's, not Edit's Copy)
const CM_TRY = ['Quest', 'Scene', 'This room', 'This place', 'This door', 'This person', 'Dress it', 'What it does', 'Secret entrance', 'Build', 'Looks and sound',
  'Look and open', 'Move and place', 'Replace and select', 'Edit', 'View'];
// what a kind of thing is right-clicked for most, first match wins
const CM_QUICK = {
  DOOR: [/go where it leads/i, /(open its window|its card)/i, /^look at/i],
  NPC_: [/^about /i, /^say something/i, /^dialogue/i],
  CREA: [/^dialogue/i, /edit creature/i, /(open its window|its card)/i],
  furniture: [/^contents$/i, /dress (this|again)/i, /fill with books/i, /add one thing/i, /settle everything/i],
  item: [/^settle it/i, /^copy$/i, /(open its window|its card)/i],
  piece: [/^fix here/i, /^add a room through/i, /^other pieces that fit/i],
  group: [/^copy$/i, /settle them/i, /^turn 90°$/i],
  spot: [/^paste/i, /^create here/i, /^settle what/i],
  thing: [/^contents$/i, /^look at/i, /(open its window|its card)/i, /^copy$/i],
};
const CM_KEY = 'ws-menu-recent';

function cmBare(label){ return String(label || '').replace(/^[^\w(]+/u, '').trim(); }
// the same entry from one time to the next: "Furnish the Room 2 again (33 things now)" is one entry whatever the count
function cmNorm(label){ return cmBare(label).replace(/\([^)]*\)/g, '').replace(/\d+/g, '#').replace(/\s+/g, ' ').trim().toLowerCase(); }
// [group name, the entry's place in that group's order]
function cmPlace(it){
  const b = cmBare(it.label);
  for (const name of CM_TRY){
    const g = CM_GROUPS.find(x => x[0] === name);
    const i = g[2].findIndex(re => re.test(b));
    if (i >= 0) return [name, i];
  }
  return [CM_MORE[0], 99];
}
function cmGroupOf(it){ return cmPlace(it)[0]; }
// Favourites (a tester on Discord, 2026-11-16, after Blender's Quick Favorites): ☆ beside any entry keeps it at the
// top of the menu, and Shift+F opens only them where the mouse is. An entry is kept by what it does, not by what it
// was done to: "Select all the Pillow here" is "select all the * here", so it shows for any thing that has it, and
// only there (an entry the thing hasn't, isn't shown).
const CM_FAV = 'ws-menu-fav';
function cmFavKey(label, names){
  let b = cmBare(label);
  for (const n of (names || []).filter(n => n && String(n).length >= 3).map(String).sort((x, y) => y.length - x.length))
    b = b.replace(new RegExp(n.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi'), '*');
  return cmNorm(b);
}
function cmFavGet(){ try { const v = JSON.parse(localStorage.getItem(CM_FAV) || '[]'); return Array.isArray(v) ? v : []; } catch (e) { return []; } }
function cmFavToggle(k){
  if (!k) return;
  const f = cmFavGet(), on = f.includes(k);
  try { localStorage.setItem(CM_FAV, JSON.stringify(on ? f.filter(x => x !== k) : [...f, k].slice(-40))); } catch (e) {}
}
function cmRecentGet(){ try { return JSON.parse(localStorage.getItem(CM_KEY) || '[]'); } catch (e) { return []; } }
function cmRecentAdd(label){
  const k = cmNorm(label); if (!k) return;
  const r = [k, ...cmRecentGet().filter(x => x !== k)].slice(0, 8);
  try { localStorage.setItem(CM_KEY, JSON.stringify(r)); } catch (e) {}
}

// items: the flat list (as pnlMenu takes it: {label, act, head, disabled, on} or '-'); ctx: {kind} for the quick actions
let CM_OPEN = null;           // {pt, close, state(): {q, grp}} of the menu showing
function cmMenu(pt, items, ctx){
  // (drawn again at the same spot, when a late answer adds an entry: what was typed and the group open stay)
  const keep = CM_OPEN && CM_OPEN.pt.x === pt.x && CM_OPEN.pt.y === pt.y ? CM_OPEN.state() : null;
  if (CM_OPEN) CM_OPEN.close();
  document.querySelectorAll('.pmenu').forEach(m => m.remove());
  const real = items.filter(it => it && it !== '-' && !it.head && it.label);
  const heads = items.filter(it => it && it.head);
  const title = heads.length ? heads[0].label : '';
  // groups, in their fixed order, each keeping its entries' own order
  const by = new Map();
  real.forEach((it, n) => { const [g, i] = cmPlace(it); it._cmo = i * 1000 + n; if (!by.has(g)) by.set(g, []); by.get(g).push(it); });
  for (const list of by.values()) list.sort((a, b) => a._cmo - b._cmo);
  const order = [...CM_GROUPS.map(g => [g[0], g[1]]), CM_MORE].filter(([n]) => by.has(n));
  // your favourites (☆), then quick: the two or three this kind of thing is right-clicked for most, then recent
  const names = (ctx && ctx.names) || [title];
  const fkey = it => cmFavKey(it.label, names);
  let favs = [], quick = [], recent = [], onlyFav = !!(ctx && ctx.favs);
  const tops = () => {
    const fk = cmFavGet();
    favs = []; quick = []; recent = [];
    for (const k of fk){ const it = real.find(x => !x.disabled && !favs.includes(x) && fkey(x) === k); if (it) favs.push(it); }
    for (const re of CM_QUICK[(ctx && ctx.kind) || 'thing'] || CM_QUICK.thing){
      const it = real.find(x => !favs.includes(x) && !quick.includes(x) && !x.disabled && re.test(cmBare(x.label)));
      if (it) quick.push(it);
    }
    for (const k of cmRecentGet()){
      const it = real.find(x => cmNorm(x.label) === k && !favs.includes(x) && !quick.includes(x) && !recent.includes(x) && !x.disabled);
      if (it && recent.length < 3) recent.push(it);
    }
  };
  tops();
  if (keep && keep.whole) onlyFav = false;         // (drawn again after "The whole menu" was clicked)
  const m = document.createElement('div'); m.className = 'pmenu cmenu';
  const all = [];                                  // (every entry drawn, by index, for the clicks)
  const btn = (it, extra) => {
    all.push(it);
    const fav = !it.disabled && favs.includes(it);
    const star = it.disabled ? '' : `<span class="cmstar${fav ? ' fav' : ''}" data-star="${all.length - 1}" title="${fav ? 'Take it out of your favourites' : 'Keep it in your favourites, at the top of this menu (Shift+F: only them)'}">${fav ? '★' : '☆'}</span>`;
    return `<button data-cm="${all.length - 1}" class="${it.on ? 'on' : ''}" ${it.disabled ? 'disabled style="opacity:.45"' : ''} title="${esc(it.title || '')}">${star}${esc(it.label)}${extra || ''}</button>`;
  };
  const main = () => {
    let h = '';
    // (Shift+F: your favourites alone, for this thing; the search still finds any entry)
    if (onlyFav) return (favs.length ? favs.map(it => btn(it)).join('') : '<div class="cmlab">No favourites for this yet: ☆ an entry in the right-click menu.</div>')
      + '<hr><button data-cmall="1">☰ The whole menu</button>';
    if (favs.length) h += '<div class="cmlab">Favourites</div>' + favs.map(it => btn(it)).join('') + '<hr>';
    if (quick.length) h += quick.map(it => btn(it)).join('');
    if (recent.length) h += '<hr><div class="cmlab">Recent</div>' + recent.map(it => btn(it)).join('');
    if (quick.length || recent.length) h += '<hr>';
    for (const [name, icon] of order){
      const list = by.get(name);
      // (named for what it holds: on an empty spot there's nothing to replace, only to select)
      const shown = name === 'Replace and select' && !list.some(it => /^(swap|replace)/i.test(cmBare(it.label))) ? 'Select' : name;
      if (list.length === 1) h += btn(list[0]);
      else h += `<button class="cmgrp" data-grp="${esc(name)}" data-label="${esc(shown)}"><span class="cmico">${icon}</span>${esc(shown)}<span class="cmarr">›</span></button>`;
    }
    return h;
  };
  m.innerHTML = (title ? `<div class="phd">${esc(title)}</div>` : '') +
    `<input class="inp cmq" placeholder="Find an action (go, tilt, furnish…)" autocomplete="off" spellcheck="false"><div class="cmbody">${main()}</div>`;
  document.body.appendChild(m);
  const body = m.querySelector('.cmbody'), q = m.querySelector('.cmq');
  let sub = null, openGrp = null;
  const closeSub = () => { if (sub){ sub.remove(); sub = null; } openGrp = null; m.querySelectorAll('.cmgrp.cmon').forEach(b => b.classList.remove('cmon')); };
  // (a star clicked: the entry in or out of your favourites, and the menu drawn again as it was, the group open still)
  const star = e => {
    const s = e.target.closest('[data-star]'); if (!s) return false;
    e.preventDefault(); e.stopPropagation();
    cmFavToggle(fkey(all[+s.dataset.star]));
    const g = openGrp; tops();
    if (q.value){ q.oninput(); return true; }
    closeSub(); all.length = 0; body.innerHTML = main(); bind(); place();
    if (g){ const b = [...body.querySelectorAll('.cmgrp')].find(x => x.dataset.grp === g); if (b) openSub(b); }
    return true;
  };
  const close = () => { closeSub(); m.remove(); document.removeEventListener('pointerdown', off, true); document.removeEventListener('keydown', keys, true); if (CM_OPEN && CM_OPEN.m === m) CM_OPEN = null; };
  const run = it => { if (!it || it.disabled) return; cmRecentAdd(it.label); close(); if (it.act) it.act(); };
  const openSub = b => {
    closeSub();
    const list = by.get(b.dataset.grp) || [];
    b.classList.add('cmon'); openGrp = b.dataset.grp;
    sub = document.createElement('div'); sub.className = 'pmenu cmsub';
    sub.innerHTML = `<div class="phd">${esc(b.dataset.label || b.dataset.grp)}</div>` + list.map(it => btn(it)).join('');
    document.body.appendChild(sub);
    const r = b.getBoundingClientRect(), mr = m.getBoundingClientRect();
    const left = mr.right + sub.offsetWidth + 4 <= innerWidth ? mr.right + 2 : Math.max(8, mr.left - sub.offsetWidth - 2);
    const top = Math.max(8, Math.min(innerHeight - sub.offsetHeight - 8, r.top - 26));
    Object.assign(sub.style, {left: left + 'px', top: top + 'px'});
    sub.onclick = e => { if (star(e)) return; const x = e.target.closest('[data-cm]'); if (x) run(all[+x.dataset.cm]); };
  };
  const bind = () => {
    body.querySelectorAll('.cmgrp').forEach(b => {
      b.onmouseenter = () => openSub(b);
      b.onclick = e => { e.stopPropagation(); openSub(b); };
    });
    body.querySelectorAll('[data-cm]').forEach(b => b.onmouseenter = () => closeSub());
  };
  m.onclick = e => {
    if (star(e)) return;
    if (e.target.closest('[data-cmall]')){ e.stopPropagation(); onlyFav = false; all.length = 0; body.innerHTML = main(); bind(); place(); return; }
    const x = e.target.closest('[data-cm]'); if (x) run(all[+x.dataset.cm]);
  };
  // search: every entry that matches, with its group's name
  q.oninput = () => {
    closeSub();
    const s = q.value.trim().toLowerCase();
    if (!s){ all.length = 0; body.innerHTML = main(); bind(); place(); return; }
    all.length = 0;
    const hits = real.filter(it => (cmBare(it.label) + ' ' + cmGroupOf(it)).toLowerCase().includes(s));
    body.innerHTML = hits.map(it => btn(it, `<span class="cmtag">${esc(cmGroupOf(it))}</span>`)).join('') || '<div class="cmlab">No action by that name</div>';
    place();
  };
  const keys = e => {
    if (e.key === 'Escape'){ e.preventDefault(); e.stopPropagation(); if (q.value){ q.value = ''; q.oninput(); } else close(); return; }
    if (e.key === 'Enter' && document.activeElement === q){ e.preventDefault(); const b = body.querySelector('[data-cm]:not([disabled])'); if (b) run(all[+b.dataset.cm]); }
  };
  const off = e => { if (!m.contains(e.target) && !(sub && sub.contains(e.target))) close(); };
  setTimeout(() => document.addEventListener('pointerdown', off, true), 0);
  document.addEventListener('keydown', keys, true);
  const place = () => {
    const left = Math.min(innerWidth - m.offsetWidth - 8, pt.x), top = pt.y + m.offsetHeight + 4 > innerHeight ? Math.max(8, innerHeight - m.offsetHeight - 8) : pt.y + 4;
    Object.assign(m.style, {left: Math.max(8, left) + 'px', top: top + 'px'});
  };
  bind(); place();
  CM_OPEN = {m, pt, close, state: () => ({q: q.value, whole: !!(ctx && ctx.favs) && !onlyFav, grp: (m.querySelector('.cmgrp.cmon') || {}).dataset ? m.querySelector('.cmgrp.cmon').dataset.grp : null})};
  if (keep && keep.q){ q.value = keep.q; q.oninput(); }
  else if (keep && keep.grp){ const b = [...body.querySelectorAll('.cmgrp')].find(x => x.dataset.grp === keep.grp); if (b) openSub(b); }
  setTimeout(() => { try { q.focus({preventScroll: true}); } catch (e) {} }, 0);
  return m;
}

(function cmCss(){
  const s = document.createElement('style');
  s.textContent = `.cmenu{width:300px;max-height:none}
  .cmenu .cmq{display:block;width:calc(100% - 8px);margin:2px 4px 6px;height:28px;font-size:13px}
  .cmenu .cmgrp{display:flex;align-items:center;gap:8px}
  .cmenu .cmgrp.cmon{background:#ffffff18}
  .cmenu .cmico{width:18px;text-align:center;opacity:.85}
  .cmenu .cmarr{margin-left:auto;opacity:.6}
  .cmenu .cmlab{font-size:11px;color:var(--faint);padding:2px 10px}
  .cmenu .cmtag{float:right;font-size:11px;color:var(--faint);margin-left:10px}
  .cmstar{float:right;margin-left:8px;padding:0 3px;color:var(--gold2);opacity:0;cursor:pointer}
  .pmenu button:hover .cmstar{opacity:.55}.pmenu button .cmstar:hover,.pmenu button .cmstar.fav{opacity:1}
  .cmsub{min-width:240px;max-width:380px;max-height:calc(100vh - 16px);overflow:auto}`;
  document.head.appendChild(s);
})();
