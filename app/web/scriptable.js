// Make scriptable (scriptable.py): statics can't hold a script in the game, so the ones a script must touch become
// activators with the same model. One static, or a group of them whatever their records (a whole town a quest
// destroys: a tester on Discord, 2026-11-29, moved 1,500 by hand). One script for all of them, one Undo.

// one: {cell, ref} of a placed static; or group: true for the selection (or every static in the open place)
async function msOpen(o){
  if (!await needProject()) return;
  const was = document.getElementById('ms-box'); if (was) was.remove();      // (one window at a time)
  const group = !!o.group, cell = o.cell || W.key;
  const sel = group ? selectionRefs().map(([c, r]) => ({cell: c, ref: r.k})) : [];
  let info, here;
  try {
    if (group){
      info = await post('/api/scriptable/plan', {refs: sel});
      here = await post('/api/scriptable/plan', {where: 'here', cell});
    } else {
      info = await api(`/api/scriptable?id=${encodeURIComponent(o.ref.id)}&cell=${encodeURIComponent(cell)}`);
    }
  } catch (e){ return toast(e.message, true); }
  const nm = group ? '' : (o.ref.name || o.ref.id);
  const plural = n => n === 1 ? '' : 's';
  let choices = '', note = '';
  if (group){
    const opt = (v, label, n, on) => `<label class="ms-opt"><input type="radio" name="ms-where" value="${v}" ${on ? 'checked' : ''} ${n ? '' : 'disabled'}> ${label}</label>`;
    choices = opt('sel', `The selected things: <b>${info.statics}</b> static${plural(info.statics)} of ${info.kinds} kind${plural(info.kinds)}`, info.statics, info.statics)
      + opt('here', `Every static in this place: <b>${here.statics}</b> of ${here.kinds} kind${plural(here.kinds)}`, here.statics, !info.statics);
    note = (info.own_kinds ? `${info.own_kinds} of those kinds are your own records: they change wherever they stand. ` : '')
      + (info.other ? `${info.other} other thing${plural(info.other)} (not statics) stay as they are.` : '');
  } else if (info.own){
    note = `Your own record: it becomes an activator with the same ID, and all <b>${info.everywhere}</b> placed follow.`;
  } else {
    const opt = (v, label, on) => `<label class="ms-opt"><input type="radio" name="ms-where" value="${v}" ${on ? 'checked' : ''}> ${label}</label>`;
    choices = opt('one', 'This one', true) + opt('here', `Every one in this place (<b>${info.here}</b>)`, false)
      + opt('everywhere', `Every one in the game (<b>${info.everywhere}</b>, in ${info.places} place${plural(info.places)})`, false);
    note = `From ${esc(o.ref.src || 'the game')}: an activator copy, <i>${esc(info.id)}_acti</i>, takes their place. The game's own record is untouched.`;
  }
  const bg = document.createElement('div'); bg.className = 'modal-bg'; bg.id = 'ms-box';
  bg.innerHTML = `<div class="modal" style="width:min(480px,94vw)"><h2>⚙ Make scriptable${nm ? ': ' + esc(nm) : ''}</h2>
    <p class="msg">Statics can't hold a script in the game. These become activators with the same model: they look and block the same, show no name, and the script runs on each one.</p>
    ${choices ? `<div class="ms-choices">${choices}</div>` : ''}${note ? `<p class="msg">${note}</p>` : ''}
    <label class="msg" for="ms-how">Script</label>
    <select class="inp" id="ms-how" style="width:100%;margin:0">
      <option value="">None for now (give one later in the record)</option>
      <option value="pick">A script of yours or the game's…</option>
      <option value="gone">Write one: gone once a quest reaches a stage</option>
      <option value="appears">Write one: there only once a quest reaches a stage</option></select>
    <div class="dd ms-pick" style="margin-top:6px;display:none"><input class="inp" id="ms-script" placeholder="Search scripts…" autocomplete="off" style="width:100%"><div class="ddlist" id="ms-script-l"></div></div>
    <div class="ms-write" style="margin-top:6px;display:none;gap:6px;align-items:center">
      <div class="dd" style="flex:1"><input class="inp" id="ms-quest" placeholder="Quest… (search)" autocomplete="off" style="width:100%"><div class="ddlist" id="ms-quest-l"></div></div>
      <span class="msg">stage</span><input class="inp num" id="ms-stage" type="number" min="0" step="10" value="10" style="width:76px"></div>
    <div class="foot"><button class="btn" id="ms-no">Cancel</button><button class="btn primary" id="ms-ok">Make scriptable</button></div></div>`;
  document.body.appendChild(bg);
  if (!document.getElementById('ms-css')){
    const st = document.createElement('style'); st.id = 'ms-css';
    st.textContent = '.ms-choices{display:flex;flex-direction:column;gap:4px;margin:6px 0 8px}.ms-opt{display:flex;gap:6px;align-items:center;cursor:pointer}.ms-opt input:disabled+*{opacity:.5}';
    document.head.appendChild(st);
  }
  const inp = bg.querySelector('#ms-script'), how = bg.querySelector('#ms-how'), quest = bg.querySelector('#ms-quest');
  ddSearch('ms-script', 'SCPT', x => { inp.value = x.id; });
  ddSearch('ms-quest', 'DIAL', x => { quest.value = x.id; });
  how.onchange = () => {
    const v = how.value;
    bg.querySelector('.ms-pick').style.display = v === 'pick' ? '' : 'none';
    bg.querySelector('.ms-write').style.display = v === 'gone' || v === 'appears' ? 'flex' : 'none';
    setTimeout(() => (v === 'pick' ? inp : quest).focus(), 0);
  };
  const close = () => bg.remove();
  bg.querySelector('#ms-no').onclick = close;
  bg.onclick = e => { if (e.target === bg) close(); };
  bg.onkeydown = e => { if (e.key === 'Escape'){ e.preventDefault(); e.stopPropagation(); close(); } };
  bg.querySelector('#ms-ok').onclick = async () => {
    const w = (bg.querySelector('[name=ms-where]:checked') || {}).value || '';
    const v = how.value, script = v === 'pick' ? inp.value.trim() : '';
    if (v === 'pick' && !script) return toast('Pick a script, or choose None for now.', true);
    const write = v === 'gone' || v === 'appears' ? {when: v, quest: quest.value.trim(), stage: bg.querySelector('#ms-stage').value} : null;
    if (write && !write.quest) return toast('Pick the quest they wait for.', true);
    const btn = bg.querySelector('#ms-ok'); btn.disabled = true;
    let r, cells;
    try {
      if (group){
        r = await post('/api/scriptable/group', w === 'here' ? {where: 'here', cell, script, write} : {refs: sel, script, write});
        cells = w === 'here' ? [cell] : [...new Set(sel.map(x => x.cell))];
      } else {
        r = await post('/api/scriptable', {id: o.ref.id, cell, script, write, where: w === 'one' ? '' : w, refs: w === 'one' ? [{cell, ref: o.ref.k}] : null});
        cells = info.own || w === 'everywhere' ? null : [cell];
      }
    } catch (e){ btn.disabled = false; return toast(e.message, true); }
    close();
    await msReload(cells);
    const what = group ? `${r.n} static${plural(r.n)} of ${r.kinds} kind${plural(r.kinds)}` : r.own ? `${r.id} (all ${r.n} placed)` : `${r.n} ${nm}`;
    const said = write ? ` that ${write.when === 'gone' ? 'go' : 'appear'} once ${write.quest} reaches ${write.stage}` : script ? ' with ' + script : '';
    toast(`Made ${what} into activators${said}. One Undo takes it back.`);
  };
  setTimeout(() => how.focus(), 0);
}
// the places it changed, drawn again (null: every place open, for a record that changed wherever it stands)
async function msReload(cells){
  const keys = cells || Object.keys(W.cells || {});
  try {
    for (const k of keys) if (W.cells[k] && W.cells[k].exists) await worldReloadCell(k);
    await afterChange();
    if (typeof V3 !== 'undefined' && V3.on) v3Refresh();
    // (the object's window, open on one of them: shown again as the activator it now is)
    if (typeof OW !== 'undefined' && OW.el && OW.el.style.display !== 'none' && OW.cell){
      OW.ref = findRef(OW.cell, OW.k) || OW.ref; OW.cellObj = W.cells[OW.cell]; await owLoad();
    }
  } catch (e){}
}
