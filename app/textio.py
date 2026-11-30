"""Records as text and back, as the old editor's Text Export and Import did: one kind of record as a table of tab-separated
lines (an ID, then each plain field: names, models, numbers), for translators and for balancing many things at once in a
spreadsheet. Imported, only what changed is changed, into your mod, as one Undo.

The first line names the columns; the ID column says which record a line is. A column the Workshop can't set (a list,
a picture of bits) isn't written, and an unknown column is ignored on the way back."""
import editing
from editing import EditError, apply_changes, commit, _require_project

KINDS = ('WEAP', 'ARMO', 'CLOT', 'MISC', 'BOOK', 'ALCH', 'INGR', 'APPA', 'LOCK', 'PROB', 'REPA', 'LIGH', 'NPC_', 'CREA',
         'SPEL', 'ENCH', 'ACTI', 'CONT', 'DOOR', 'STAT', 'FACT', 'CLAS', 'RACE', 'SKIL', 'MGEF', 'GMST', 'GLOB', 'REGN',
         'SOUN', 'BSGN')


def _plain(rec):
    """The fields a line holds: [(label, field)], each label once (a repeated label, like a list's rows, is left out)."""
    seen, dup = {}, set()
    for f in rec['fields']:
        e = f.get('edit')
        if not e or e.get('k') not in ('num', 'str') or e.get('bits'):
            continue
        if f['label'] in seen:
            dup.add(f['label'])
        seen.setdefault(f['label'], f)
    return [(k, f) for k, f in seen.items() if k not in dup]


def _cell(v):
    return str(v if v is not None else '').replace('\t', ' ').replace('\r', ' ').replace('\n', '\\n')


def export(db, tag, only_mine=False):
    """{'text': the table, 'rows': how many records} for one kind."""
    if tag not in KINDS:
        raise EditError('That kind of record has no text form here.')
    cols, rows = [], []
    for (t, key), lst in sorted(db.by_key.items(), key=lambda kv: kv[0][1]):
        if t != tag:
            continue
        vs = [v for v in lst if v not in db.dead]
        if not vs:
            continue
        i = vs[-1]
        if only_mine and db.recs[i][3] != db.proj_pidx:
            continue
        try:
            rec = db.record(i)
        except Exception:
            continue
        vals = {}
        for label, f in _plain(rec):
            if label not in cols:
                cols.append(label)
            vals[label] = f.get('edit', {}).get('raw', f['value']) if f['edit'].get('k') == 'num' else f['value']
        rows.append((db.recs[i][1], vals))
    lines = ['\t'.join(['ID'] + cols)]
    for rid, vals in rows:
        lines.append('\t'.join([_cell(rid)] + [_cell(vals.get(c, '')) for c in cols]))
    return {'text': '\r\n'.join(lines) + '\r\n', 'rows': len(rows), 'columns': cols}


def import_text(db, tag, text, dry=False):
    """Lines read back: each record whose values differ is changed in your mod (one Undo for all). `dry`: only say
    what would change. {'changed': n, 'same': n, 'unknown': [IDs], 'bad': [why], 'changes': [(id, label, old, new)]}"""
    _require_project(db)
    if tag not in KINDS:
        raise EditError('That kind of record has no text form here.')
    lines = [ln for ln in (text or '').replace('\r\n', '\n').split('\n') if ln.strip()]
    if not lines:
        raise EditError('Nothing to read: paste or open a table made by Export.')
    head = lines[0].split('\t')
    if not head or head[0].strip().lower() != 'id':
        raise EditError('The first line should name the columns, starting with ID.')
    out = {'changed': 0, 'same': 0, 'unknown': [], 'bad': [], 'changes': []}
    todo = []
    for ln in lines[1:]:
        cells = ln.split('\t')
        rid = cells[0].strip()
        lst = [v for v in db.by_key.get((tag, rid.lower()), []) if v not in db.dead]
        if not lst:
            out['unknown'].append(rid)
            continue
        i = lst[-1]
        rec = db.record(i)
        fields = dict(_plain(rec))
        changes = []
        for c, val in zip(head[1:], cells[1:]):
            f = fields.get(c.strip())
            if f is None:
                continue
            e = f['edit']
            val = val.replace('\\n', '\n')
            if e['k'] == 'num':
                try:
                    nv = float(val)
                except ValueError:
                    out['bad'].append('%s, %s: "%s" is not a number' % (rid, c, val))
                    continue
                old = float(e.get('raw', f['value']) or 0)
                if abs(nv - old) < (1e-4 if e.get('c') in ('f', 'd') else 0.5):
                    continue
                changes.append(dict(e, value=nv))
                out['changes'].append((rid, c, old, nv))
            else:
                if val == str(f['value'] or ''):
                    continue
                changes.append(dict(e, value=val))
                out['changes'].append((rid, c, f['value'], val))
        if changes:
            todo.append((i, changes))
            out['changed'] += 1
        else:
            out['same'] += 1
    out['changes'] = out['changes'][:300]
    out['unknown'] = out['unknown'][:100]
    out['bad'] = out['bad'][:100]
    if dry or not todo:
        return out
    for i, changes in todo:
        r = db.recs[i]
        _t, _f, data = db.files[r[3]].record_at(r[4])
        new = apply_changes(data, changes)
        db.project.set_record(r[0], r[7], r[6] & ~0x20, new)
    db.sync_project()
    commit(db, 'Read %d %s record%s from text' % (out['changed'], tag, '' if out['changed'] == 1 else 's'))
    return out
