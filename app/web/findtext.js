// ---------- Find text (textfind.py): words anywhere in dialogue, results, scripts and books ----------
// (Edit › Find text…, Ctrl+Shift+F. Each hit opens where it is: the topic, the script at its line, the book's record)
const FT = {q: '', case: false, kinds: null};

async function ftOpen(){
  if (document.querySelector('#ft-modal')) return;
  const bg = document.createElement('div'); bg.className = 'modal-bg';
  bg.innerHTML = `<div class="modal" id="ft-modal" style="width:min(760px,94vw)"><h2>Find text</h2>
    <div class="two" style="margin-top:0;align-items:center"><input class="inp" id="ft-q" placeholder="Words in what people say, results, scripts, books…" value="${esc(FT.q)}" autocomplete="off">
      <label class="msg" style="white-space:nowrap"><input type="checkbox" id="ft-case" ${FT.case ? 'checked' : ''}> Match case</label><button class="btn primary" id="ft-go">Find</button></div>
    <div id="ft-res" style="max-height:60vh;overflow:auto;margin-top:10px"><div class="msg">Looks in every dialogue line and journal entry, their result scripts, every script and every book.</div></div>
    <div class="foot"><button class="btn" id="ft-x">Close</button></div></div>`;
  document.body.appendChild(bg);
  const q = $('#ft-q'); q.focus(); q.select();
  const close = () => bg.remove();
  $('#ft-x').onclick = close;
  q.onkeydown = e => { if (e.key === 'Enter') ftRun(); if (e.key === 'Escape') close(); };
  $('#ft-go').onclick = ftRun;
  if (FT.q) ftRun();
}

async function ftRun(){
  FT.q = $('#ft-q').value.trim(); FT.case = $('#ft-case').checked;
  const box = $('#ft-res');
  if (FT.q.length < 2){ box.innerHTML = '<div class="msg">Type at least two letters.</div>'; return; }
  box.innerHTML = '<div class="msg"><span class="spin"></span> Looking…</div>';
  let r;
  try { r = await api('/api/findtext?' + new URLSearchParams({q: FT.q, case: FT.case ? '1' : ''})); }
  catch (e){ box.innerHTML = `<div class="msg err">${esc(e.message)}</div>`; return; }
  const mark = t => { const re = new RegExp(FT.q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), FT.case ? 'g' : 'gi'); return esc(t).replace(re, m => `<b style="color:var(--gold)">${m}</b>`); };
  box.innerHTML = r.kinds.map(k => `<h3 style="margin:10px 0 4px">${esc(k.label)} <span class="msg">(${fmtN(k.n)})</span></h3>` + (k.hits.length
    ? k.hits.map((h, n) => `<div class="drow" data-ftk="${esc(k.kind)}" data-ftl="${esc(k.label)}" data-ftn="${n}" style="display:block;cursor:pointer">
        <div><b>${esc(k.kind === 'INFO' ? h.where : (h.name || h.id))}</b> <span class="msg">${esc(k.kind === 'INFO' ? '' : h.id)}${h.line > 1 ? ' · line ' + h.line : ''} · ${esc(h.plugin)}</span></div>
        <div class="msg" style="font-size:12px">${mark(h.text)}</div></div>`).join('') + (k.n > k.hits.length ? `<div class="msg">…and ${fmtN(k.n - k.hits.length)} more: add words to narrow it.</div>` : '')
    : '<div class="msg">None.</div>')).join('');
  box.querySelectorAll('[data-ftk]').forEach(el => el.onclick = () => {
    const k = r.kinds.find(x => x.label === el.dataset.ftl), h = k.hits[+el.dataset.ftn];
    $('#ft-modal').closest('.modal-bg').remove();
    if (k.kind === 'INFO'){ showView('dialog'); dOpen('topic', h.where.toLowerCase()).then(() => { D.tfilter = FT.q; dRenderTopic(); }).catch(() => {}); }
    else if (k.kind === 'SCPT'){ showView('scripts'); sOpen(h.id).then(() => { if (typeof sGoLine === 'function') sGoLine(h.line); }).catch(() => {}); }
    else { showView('browse'); openRecord(h.i, true); }
  });
}

if (typeof CF_ACT !== 'undefined') CF_ACT.push({id: 'findtext', label: 'Find text in dialogue, results, scripts and books…', keys: ['Ctrl+Shift+F'], run: () => { ftOpen(); return true; }});
