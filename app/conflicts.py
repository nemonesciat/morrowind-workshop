"""Conflicts between plugins, and a merged patch that settles the ones that can be settled.

A record that two or more plugins change: each version is compared with the original (the first file that has it)
piece by piece (subrecord by subrecord). Two kinds of trouble, as the game loads only the last version:
- a change undone ("lost"): a plugin changed something, and a later one, changing something else in the same record,
  carries the original back over it, often without meaning to (an identical copy does this to everything);
- a change overwritten: two plugins changed the same thing differently; the later one wins.

The merged patch is one plugin loaded last that keeps every plugin's change where they don't touch the same thing:
- records whose pieces each come once (an item's name, model, value…): the last version, with each piece another
  plugin changed and the last one left as it was taken from that plugin;
- levelled lists entry by entry: the original's entries, with what each plugin added and took away.
What can't be merged piece by piece is only reported: places (CELL), ground (LAND), path grids, dialogue, scripts,
and lists inside records (what a person carries, their spells). The mod being edited is left out: it loads last, and
its own overlaps are in Get ready to share."""
import os
import struct
import time

from esm import iter_subrecords, zstr

PATCH_NAME = 'Merged Patch.omwaddon'
NOT_MERGED = {'CELL', 'LAND', 'PGRD', 'DIAL', 'INFO', 'SCPT', 'TES3'}
# (land textures are numbered by each plugin for its own ground: their numbers are meant to differ, and merging
# them would repaint land. Not conflicts at all)
NOT_COMPARED = {'LTEX', 'TES3'}
# (pieces that differ between versions by nature: the ground's texture numbers are the plugin's own, and its DATA
# only says which of the other pieces it has)
SKIP_PIECES = {'LAND': {'VTEX', 'DATA'}, 'LEVI': {'INDX'}, 'LEVC': {'INDX'}}       # (a list's count follows its entries)
# (kinds where a later plugin replacing an earlier one is mostly meant: a landmass over a sea floor. Counted apart)
EXPECTED = {'LAND', 'CELL', 'PGRD'}
OFFICIAL = ('morrowind.esm', 'tribunal.esm', 'bloodmoon.esm')
LIMIT = 3000                         # (records listed; all are counted and patched)


def _subs(db, v):
    r = db.recs[v]
    tag, flags, data = db.files[r[3]].record_at(r[4])
    return flags, [(t, bytes(d)) for t, d in iter_subrecords(bytes(data))]


def _single(subs):
    """{tag: bytes} for the pieces that come once; and the set of tags that come more than once."""
    seen, many = {}, set()
    for t, d in subs:
        if t in seen:
            many.add(t)
        seen[t] = d
    return {t: d for t, d in seen.items() if t not in many}, many


def _versions(db, key):
    """The versions of one record in load order, the mod being edited and the merged patch left out."""
    patch = PATCH_NAME.lower()
    out = []
    for v in db.by_key.get(key, ()):
        if v in getattr(db, 'dead', ()):
            continue
        p = db.recs[v][3]
        if p == db.proj_pidx or db.plugins[p]['name'].lower() == patch or db.files[p] is None:
            continue
        out.append(v)
    return out


def _lev_entries(subs, tag):
    """A levelled list's entries as (id lowercased, level, the id as written)."""
    name_tag = 'INAM' if tag == 'LEVI' else 'CNAM'
    out, cur = [], None
    for t, d in subs:
        if t == name_tag:
            cur = zstr(d)
        elif t == 'INTV' and cur is not None:
            out.append((cur.lower(), struct.unpack_from('<h', d)[0], cur))
            cur = None
    return out


def _examine(db, key, vs):
    """What happened to one record: {'lost': [(plugin, tags)], 'over': [(plugin, tags)], 'merge': [(tag, bytes)] or None}."""
    tag = key[0]
    base_flags, base = _subs(db, vs[0])
    b1, bmany = _single(base)
    later = [(db.plugins[db.recs[v][3]]['name'], *_subs(db, v)) for v in vs[1:]]
    win_name, win_flags, win = later[-1]
    w1, wmany = _single(win)
    lost, over, take = [], [], {}
    for name, flags, subs in later[:-1]:
        s1, smany = _single(subs)
        # (the ID written in another case is the same record: not a change)
        skip = SKIP_PIECES.get(tag, ())
        changed = [t for t in s1 if t in b1 and t not in skip and s1[t] != b1[t] and not (t == 'NAME' and s1[t].lower() == b1[t].lower())]
        gone, beat = [], []
        for t in changed:
            if t not in w1:
                continue
            if w1[t] == b1[t]:
                gone.append(t)
                take[t] = s1[t]              # (the last earlier plugin that changed it)
            elif w1[t] != s1[t]:
                beat.append(t)
        if gone:
            lost.append((name, gone))
        if beat:
            over.append((name, beat))
    lev = None
    if tag in ('LEVI', 'LEVC'):
        # (entry by entry: the original's, with what each plugin added and took away)
        from collections import Counter
        orig = Counter((e[0], e[1]) for e in _lev_entries(base, tag))
        result = Counter(orig)
        written = {}
        changed_lists = 0
        for name, flags, subs in later:
            mine = Counter((e[0], e[1]) for e in _lev_entries(subs, tag))
            for e in _lev_entries(subs, tag):
                written[(e[0], e[1])] = e[2]
            if mine != orig:
                changed_lists += 1
            for k, n in (mine - orig).items():
                result[k] += n
            for k, n in (orig - mine).items():
                result[k] -= n
        result = +result
        win_entries = Counter((e[0], e[1]) for e in _lev_entries(win, tag))
        if changed_lists >= 2 and result != win_entries:
            for e in _lev_entries(base, tag):
                written.setdefault((e[0], e[1]), e[2])
            lev = sorted(result.elements(), key=lambda k: (k[1], k[0]))
            lev = [(written.get(k, k[0]), k[1]) for k in lev]
            lost.append(('(levelled list entries)', ['entries']))
    merge = None
    if (take or lev is not None) and tag not in NOT_MERGED:
        name_tag = 'INAM' if tag == 'LEVI' else 'CNAM'
        out = []
        for t, d in win:
            if lev is not None and t in (name_tag, 'INTV', 'INDX'):
                continue
            out.append((t, take.get(t, d) if t not in wmany else d))
        if lev is not None:
            out.append(('INDX', struct.pack('<I', len(lev))))
            for rid, lvl in lev:
                out += [(name_tag, rid.encode('mwtext', 'replace') + b'\0'), ('INTV', struct.pack('<h', lvl))]
        merge = (win_flags, out)
    return {'lost': lost, 'over': over, 'merge': merge}


def _labels(db, v, tags):
    """The fields a record's pieces show as (the record's own decoding: NPDT is Level, Health…)."""
    try:
        from decode import decode_record
        d = decode_record(db, v)
    except Exception:
        return list(tags)
    by_tag = {}
    for f in d.get('fields', []):
        t = (f.get('edit') or {}).get('t')
        if t:
            by_tag.setdefault(t, []).append(f['label'])
    from database import LABELS
    if db.recs[v][0] == 'SCPT':
        return ['Script']                 # (its header, compiled code and text are one thing)
    out = []
    for t in tags:
        names = by_tag.get(t) or [LABELS.get(t, t)]
        out.append(', '.join(names[:4]) + ('…' if len(names) > 4 else ''))
    return out


def find(db):
    """Every record more than one plugin changes, examined. Kept until the game data is read again."""
    memo = db.__dict__.get('_conflicts_memo')
    if memo and memo[0] is db.recs and memo[1] == len(db.recs):
        return memo[2]
    t0 = time.time()
    items, pairs, total, mergeable, merges, expected = [], {}, 0, 0, {}, {}
    for key, lst in list(db.by_key.items()):
        if len(lst) < 3 or key[0] in NOT_COMPARED:
            continue
        vs = _versions(db, key)
        if len(vs) < 3:
            continue
        try:
            e = _examine(db, key, vs)
        except Exception:
            continue
        winner = db.plugins[db.recs[vs[-1]][3]]['name']
        # (the game's own files over each other, Bloodmoon over Tribunal: as made)
        if winner.lower() in OFFICIAL:
            e['lost'] = [x for x in e['lost'] if x[0].lower() not in OFFICIAL]
            e['over'] = [x for x in e['over'] if x[0].lower() not in OFFICIAL]
            e['merge'] = None                # (and the patch never sets the game's own files against each other)
            if not e['lost'] and not e['over']:
                continue
        if not e['lost'] and not e['over']:
            continue
        total += 1
        if key[0] in EXPECTED:
            g = expected.setdefault(key[0], {'n': 0, 'pairs': {}})
            g['n'] += 1
            for name, _t in e['lost'] + e['over']:
                g['pairs'][(name, winner)] = g['pairs'].get((name, winner), 0) + 1
            continue
        if e['merge']:
            mergeable += 1
            merges[key] = (vs, e['merge'])
        for name, _t in e['lost']:
            if name.startswith('('):
                continue
            k = (name, winner)
            pairs[k] = pairs.get(k, 0) + 1
        if len(items) < LIMIT:
            r = db.recs[vs[-1]]
            patched = any(db.plugins[db.recs[v][3]]['name'].lower() == PATCH_NAME.lower() for v in lst)
            items.append({'i': vs[-1], 'type': r[0], 'id': r[1] or r[2] or r[7], 'name': r[2], 'winner': winner,
                          'lost': [[n, t] for n, t in e['lost']], 'over': [[n, t] for n, t in e['over']],
                          'merge': bool(e['merge']), 'patched': patched})
    res = {'records': total, 'mergeable': mergeable, 'listed': len(items), 'items': items,
           'expected': [{'type': k, 'n': g['n'], 'pairs': [{'loser': a, 'winner': b, 'n': n} for (a, b), n in
                                                          sorted(g['pairs'].items(), key=lambda kv: -kv[1])[:6]]}
                        for k, g in sorted(expected.items())],
           'pairs': [{'loser': a, 'winner': b, 'n': n} for (a, b), n in sorted(pairs.items(), key=lambda kv: -kv[1])][:60],
           'seconds': round(time.time() - t0, 1), 'patch': PATCH_NAME, 'patch_on': any(p['name'].lower() == PATCH_NAME.lower() for p in db.plugins)}
    db._conflicts_memo = (db.recs, len(db.recs), res, merges)
    return res


def describe(db, items):
    """The listed records with their pieces named (only for those shown: decoding is the slow part)."""
    for it in items:
        for part in ('lost', 'over'):
            it[part] = [[n, _labels(db, it['i'], t) if not n.startswith('(') else t] for n, t in it[part]]
    return items


def compare(db, i):
    """Every version of record i, its fields side by side, the ones that differ from the original marked."""
    from decode import decode_record
    key = db.key_of(i)
    vs = [v for v in db.by_key.get(key, ()) if v not in getattr(db, 'dead', ())]
    cols, rows, order = [], {}, []
    for c, v in enumerate(vs):
        d = decode_record(db, v)
        cols.append({'plugin': db.plugins[db.recs[v][3]]['name'], 'mine': db.recs[v][3] == db.proj_pidx})
        seen = {}
        for f in d.get('fields', []):
            lab = f['label']
            n = seen.get(lab, 0)
            seen[lab] = n + 1
            k = lab if not n else '%s %d' % (lab, n + 1)
            if k not in rows:
                rows[k] = [None] * len(vs)
                order.append(k)
            val = f['value']
            rows[k][c] = val if isinstance(val, (str, int, float)) or val is None else str(val)
    out = []
    for k in order:
        vals = rows[k]
        out.append({'field': k, 'values': vals, 'differs': [c > 0 and vals[c] != vals[0] for c in range(len(vals))]})
    return {'type': db.recs[i][0], 'id': db.recs[i][1], 'columns': cols, 'rows': out}


def _folder(db):
    return os.environ.get('WORKSHOP_PLUGIN_DIR') or (db.config or {}).get('data_local') or ''


def make_patch(db, preview=False):
    """Writes the merged patch into the data-local folder (or says what it would hold)."""
    find(db)
    merges = db._conflicts_memo[3]
    if not merges:
        return {'records': 0, 'note': 'Nothing to merge: no plugin undoes another one\'s changes in a way a patch can settle.'}
    used = set()
    for vs, _m in merges.values():
        used.update(db.recs[v][3] for v in vs)
    # (its masters: every plugin it takes from, and theirs, in load order)
    need = set(used)
    for p in list(used):
        for m in db.plugins[p].get('header', {}).get('masters', []):
            j = db.plugin_index(m[0].lower() if isinstance(m, (list, tuple)) else str(m).lower())
            if j is not None:
                need.add(j)
    masters = [p for p in range(len(db.plugins)) if p in need and db.files[p] is not None and p != db.proj_pidx]
    kinds = {}
    for key in merges:
        kinds[key[0]] = kinds.get(key[0], 0) + 1
    folder = _folder(db)
    if preview:
        return {'records': len(merges), 'kinds': sorted(kinds.items(), key=lambda kv: -kv[1]),
                'masters': [db.plugins[p]['name'] for p in masters], 'file': PATCH_NAME, 'folder': folder}
    if not folder or not os.path.isdir(folder):
        raise ValueError('There is no data-local folder to put the patch in: set one in the OpenMW Launcher first.')
    body = []
    for key, (vs, (flags, subs)) in merges.items():
        data = b''.join(t.encode('ascii') + struct.pack('<I', len(d)) + d for t, d in subs)
        body.append(key[0].encode('ascii') + struct.pack('<III', len(data), 0, flags) + data)
    hedr = struct.pack('<fI', 1.3, 0) + b'Morrowind Workshop'.ljust(32, b'\0') + \
        ('Merged patch: keeps each plugin\'s changes where a later plugin would undo them. Made %s; make it again '
         'after changing the load order.' % time.strftime('%Y-%m-%d')).encode('mwtext', 'replace')[:255].ljust(256, b'\0') + \
        struct.pack('<I', len(body))
    head = b'HEDR' + struct.pack('<I', len(hedr)) + hedr
    for p in masters:
        nm = db.plugins[p]['name'].encode('mwtext', 'replace') + b'\0'
        size = os.path.getsize(db.plugins[p]['path']) if db.plugins[p].get('path') else 0
        head += b'MAST' + struct.pack('<I', len(nm)) + nm + b'DATA' + struct.pack('<IQ', 8, size)
    out = b'TES3' + struct.pack('<III', len(head), 0, 0) + head + b''.join(body)
    path = os.path.join(folder, PATCH_NAME)
    if os.path.exists(path):
        backup = path + '.before-' + time.strftime('%Y%m%d-%H%M%S')
        os.replace(path, backup)
    tmp = path + '.workshop-new'
    with open(tmp, 'wb') as f:
        f.write(out)
    os.replace(tmp, path)
    return {'records': len(merges), 'kinds': sorted(kinds.items(), key=lambda kv: -kv[1]), 'file': PATCH_NAME, 'path': path,
            'masters': [db.plugins[p]['name'] for p in masters]}
