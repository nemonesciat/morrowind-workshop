"""Make statics scriptable. The game's Static records have no place for a script, so scenery a script must touch
(a city destroyed by a quest, a wall that falls) has to be an Activator with the same model. A tester on Discord,
2026-11-29, moved 1,500 statics by hand for this.

- A static made in your mod becomes an activator with the same ID: every placement follows, nothing is swapped.
- A static from a master gets an activator copy (<id>_acti, no name, so the game shows no tooltip over scenery),
  and the placements asked for are swapped to it, keeping spot, turn and scale.
One change, one Undo."""
import re

import editing
from editing import EditError, _cell, _require_project, commit
from esm import iter_subrecords, zstr
from project import join_subs, ref_info, zs


def _static(db, sid):
    ri = db.resolve_id(sid or '')
    if ri is None:
        raise EditError('No object called "%s".' % sid)
    r = db.recs[ri]
    if r[0] != 'STAT':
        raise EditError('"%s" is not a static.' % r[1])
    return ri, r


def _own(db, r):
    """True when the static is your mod's own record (no master has this ID)."""
    rec = db.project.records.get('STAT|' + r[7]) if db.project else None
    return bool(rec and rec.get('created')) and all(db.recs[i][3] == db.proj_pidx for i in db.by_key.get(('STAT', r[7]), ()))


def _cells_using(db, low):
    out = set()
    for u in db.used_in.get(low, ()):
        ur = db.recs[u]
        if ur is not None and ur[0] == 'CELL':
            out.add(ur[7])
    out.update(db.project.cells.keys())          # (your mod's own places: read through cell_refs, which decodes them)
    return out


def _placed(db, low, keys):
    """[(cell key, ref key)] of every standing placement of the ID in those places."""
    out = []
    for key in sorted(keys):
        refs, _h = db.cell_refs(key)
        for rk, ref in refs.items():
            rid, _p, _s, gone = ref_info(ref['subs'])
            if not gone and rid.lower() == low:
                out.append((key, rk))
    return out


def preview(db, sid, cell=''):
    """What the window shows before anything changes: is it your own, how many here and everywhere."""
    _ri, r = _static(db, sid)
    low = r[1].lower()
    keys = _cells_using(db, low)
    every = _placed(db, low, keys)
    return {'id': r[1], 'own': _own(db, r), 'here': sum(1 for k, _ in every if k == cell),
            'everywhere': len(every), 'places': len(keys)}


def _script_id(db, script):
    script = (script or '').strip()
    if not script:
        return ''
    si = db.resolve_id(script)
    if si is None or db.recs[si][0] != 'SCPT':
        raise EditError('No script called "%s".' % script)
    return db.recs[si][1]


def _model(db, r):
    _t, flags, data = db.files[r[3]].record_at(r[4])
    model = next((zstr(d) for t, d in iter_subrecords(data) if t == 'MODL'), None)
    if not model:
        raise EditError('"%s" has no model.' % r[1])
    return flags, model


def _turn(db, r, todo, scr):
    """One static's part of the change, not yet committed: your own record turned into an activator (every placement
    follows), or a master's placements in todo [(cell, ref)] swapped to its activator copy. Returns (id, own, n, cells)."""
    flags, model = _model(db, r)
    low = r[1].lower()
    if _own(db, r):
        subs = [('NAME', zs(r[1])), ('MODL', zs(model))] + ([('SCRI', zs(scr))] if scr else [])
        db.project.remove_record('STAT', r[7])
        db.project.set_record('ACTI', r[7], flags, join_subs(subs), created=True)
        keys = _cells_using(db, low)
        return r[1], True, len(_placed(db, low, keys)), set()
    new_id = _copy_for(db, r[1], model, scr)
    cells, n = set(), 0
    for key, rk in todo:
        c, all_refs = _cell(db, key)
        ref = all_refs.get(rk)
        if not ref or ref_info(ref['subs'])[0].lower() != low:
            continue
        subs = [(t, zs(new_id) if t == 'NAME' else d) for t, d in ref['subs'] if t not in ('DODT', 'DNAM')]
        editing._store(c, rk, ref['origin'], ref['idx'], subs)
        cells.add(key)
        n += 1
    return new_id, False, n, cells


# a script written for them: gone, or there only, once a quest reaches a stage (the tester's cities a quest destroys,
# their estate that becomes a guild's branch). Each placement runs its own copy, so one serves a whole town.
WRITE = {
    'gone': """begin {sid}

; Made by the Workshop: gone once "{quest}" reaches stage {stage}
short done

if ( done == 1 )
	return
endif
if ( GetJournalIndex "{quest}" >= {stage} )
	Disable
	set done to 1
endif

end
""",
    'appears': """begin {sid}

; Made by the Workshop: there only once "{quest}" reaches stage {stage}
short done

if ( done == 1 )
	return
endif
if ( GetJournalIndex "{quest}" >= {stage} )
	if ( GetDisabled == 1 )
		Enable
	endif
	set done to 1
elseif ( GetDisabled == 0 )
	Disable
endif

end
""",
}


def _written(db, how):
    """The script for {when: 'gone'|'appears', quest, stage}: one written before with the same words is used again."""
    import mwscript
    when = (how or {}).get('when')
    if when not in WRITE:
        raise EditError('Pick whether they go or appear.')
    qs = [v for v in db.by_key.get(('DIAL', (how.get('quest') or '').strip().lower()), []) if v not in db.dead]
    if not qs:
        raise EditError('No quest called "%s".' % (how.get('quest') or ''))
    quest = db.recs[qs[-1]][1]
    try:
        stage = int(how.get('stage'))
    except (TypeError, ValueError):
        raise EditError('Give the stage as a number, as in the journal (10, 20, 100).')
    tail = '_%s_%d' % (when, stage)
    head = re.sub(r'[^A-Za-z0-9_]', '', quest)
    head = head if head[:1].isalpha() or head[:1] == '_' else 'q' + head
    stem = head[:31 - len(tail) - 2] + tail          # (room for a _2 after it)
    text = lambda sid: WRITE[when].format(sid=sid, quest=quest, stage=stage)
    cand, n = stem, 2
    while db.resolve_id(cand) is not None:
        ci = db.resolve_id(cand)
        if db.recs[ci][0] == 'SCPT' and mwscript.read(db, cand)['text'].replace('\r\n', '\n').strip() == text(db.recs[ci][1]).strip():
            return db.recs[ci][1]
        cand = '%s_%d' % (stem[:31 - 1 - len(str(n))], n)
        n += 1
    return mwscript.save(db, cand, text(cand), create=True, save=False)


def _with(scr):
    return ' with "%s"' % scr if scr else ''


def make(db, sid, refs=None, where='', cell='', script='', write=None):
    """One static. sid: its ID. where: 'everywhere', 'here' (the cell), or '' for the refs given ([{cell, ref}]).
    script: an optional script ID for the activator. Returns {id, own, n}."""
    _require_project(db)
    _ri, r = _static(db, sid)
    scr = _written(db, write) if write else _script_id(db, script)
    low = r[1].lower()
    if _own(db, r):
        todo = []
    elif where == 'everywhere':
        todo = _placed(db, low, _cells_using(db, low))
    elif where == 'here':
        todo = _placed(db, low, {cell})
    else:
        todo = [(x['cell'], x['ref']) for x in (refs or [])]
    if not _own(db, r) and not todo:
        raise EditError('No placed "%s" to change.' % r[1])
    new_id, own, n, cells = _turn(db, r, todo, scr)
    if own:
        commit(db, 'Made your static "%s" an activator%s (%d placed)' % (r[1], _with(scr), n))
    else:
        commit(db, 'Made %d "%s" into the activator "%s"%s in %s' % (n, r[1], new_id, _with(scr),
                                                                     ', '.join(sorted(editing.cell_label(db, k) for k in cells))[:120]))
    return {'id': new_id, 'own': own, 'n': n}


def _group(db, refs, where, cell):
    """The statics of a group: {static's record index: [(cell, ref)]}, and how many other things were left out."""
    if where == 'here':
        refs_, _h = db.cell_refs(cell)
        pairs = [(cell, rk) for rk in refs_]
    else:
        pairs = [(x['cell'], x['ref']) for x in (refs or [])]
    by, other, seen = {}, 0, {}
    for key, rk in pairs:
        if key not in seen:
            seen[key] = db.cell_refs(key)[0]
        ref = seen[key].get(rk)
        if not ref:
            continue
        rid, _p, _s, gone = ref_info(ref['subs'])
        if gone:
            continue
        ri = db.resolve_id(rid)
        if ri is None or db.recs[ri][0] != 'STAT':
            other += 1
            continue
        by.setdefault(ri, []).append((key, rk))
    return by, other


def plan(db, refs=None, where='', cell=''):
    """What a group holds before anything changes: its statics, of how many kinds, how many of those are your own
    records (and so change wherever they stand), and the things that are not statics (left as they are)."""
    by, other = _group(db, refs, where, cell)
    own = [ri for ri in by if _own(db, db.recs[ri])]
    return {'statics': sum(len(v) for v in by.values()), 'kinds': len(by), 'own_kinds': len(own), 'other': other,
            'ids': sorted(db.recs[ri][1] for ri in by)[:12]}


def make_group(db, refs=None, where='', cell='', script='', write=None):
    """Every static of a group (the refs given, or where='here': every one in the cell), whatever their records,
    made activators with the same script: one change, one Undo. Returns {n, kinds, own_kinds, other}."""
    _require_project(db)
    by, other = _group(db, refs, where, cell)
    if not by:
        raise EditError('There are no statics among them.')
    scr = _written(db, write) if write else _script_id(db, script)
    n = own_n = 0
    cells = set()
    for ri, todo in by.items():
        _id, own, k, cs = _turn(db, db.recs[ri], todo, scr)
        n += k
        own_n += own
        cells |= cs | {c for c, _ in todo}
    commit(db, 'Made %d statics (%d kinds) into activators%s in %s' % (n, len(by), _with(scr),
                                                                       ', '.join(sorted(editing.cell_label(db, k) for k in cells))[:120]))
    return {'n': n, 'kinds': len(by), 'own_kinds': own_n, 'other': other}


def _copy_for(db, sid, model, scr):
    """The activator copy: one made before for this static (same model, no name, the same script) is used again."""
    stem = sid[:31 - 5] + '_acti'
    cand, n = stem, 2
    while True:
        ci = db.resolve_id(cand)
        if ci is None:
            break
        cr = db.recs[ci]
        if cr[0] == 'ACTI':
            _t, _f, d = db.files[cr[3]].record_at(cr[4])
            s = {t: zstr(v) for t, v in iter_subrecords(d)}
            if (s.get('MODL') or '').lower() == model.lower() and not s.get('FNAM') and (s.get('SCRI') or '').lower() == scr.lower():
                return cr[1]
        cand = '%s_%d' % (stem[:31 - 1 - len(str(n))], n)
        n += 1
    subs = [('NAME', zs(cand)), ('MODL', zs(model))] + ([('SCRI', zs(scr))] if scr else [])
    db.project.set_record('ACTI', cand.lower(), 0, join_subs(subs), created=True)
    db.sync_project()
    return cand
