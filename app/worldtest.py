"""World tests, as the old editor's World Testing menu ran them: doors that lead nowhere, interiors with no way out,
seams in the land, meshes that won't load, topics two plugins give different kinds, places where people walk but no
path grid is, plugins made against a master that has changed since, and IDs that should be one of a kind but aren't.

Each test runs over your mod ('mine': its places, ground, records) or the whole load order ('all'). Over the whole
load order it runs in the background, the page asking until it's done. Read-only: nothing here changes anything."""
import os
import struct
import threading
import time

from esm import iter_subrecords, zstr

SEAM = 16                    # (game units: a step this big between two cells' shared edge shows as a crack)
LIMIT = 200                  # rows of one test sent back (the counts are whole)
OFFICIAL = ('morrowind.esm', 'tribunal.esm', 'bloodmoon.esm')


def _label(db, key):
    if key.startswith('#'):
        lst = db.by_key.get(('CELL', key), [])
        nm = db.recs[lst[-1]][2] if lst else ''
        return '%s (%s)' % (nm, key[1:]) if nm else key[1:]
    lst = db.by_key.get(('CELL', key), [])
    return db.recs[lst[-1]][1] if lst else key


def _cells(db, scope):
    if scope == 'mine':
        return sorted((db.project.cells or {}).keys()) if db.project else []
    return sorted({k for (t, k) in db.by_key if t == 'CELL'})


def _subs_dict(subs):
    d = {}
    for t, v in subs:
        d.setdefault(t, v)
    return d


def doors(db, scope, progress=None):
    """Doors whose other side doesn't exist, and interiors no door leads out of."""
    nowhere, no_out = [], []
    keys = _cells(db, scope)
    for n, key in enumerate(keys):
        if progress and n % 100 == 0:
            progress('Doors', n, len(keys))
        try:
            refs, _hdr = db.cell_refs(key)
        except Exception:
            continue
        out = 0
        live = 0
        for rk, ref in refs.items():
            d = _subs_dict(ref['subs'])
            if 'DELE' in d:
                continue
            live += 1
            if 'DODT' not in d:
                continue
            tgt = zstr(d['DNAM']) if 'DNAM' in d else ''
            out += 1
            if tgt and not db.by_key.get(('CELL', tgt.lower())):
                nowhere.append({'cell': key, 'place': _label(db, key), 'ref': rk, 'id': zstr(d.get('NAME', b'')), 'to': tgt})
        if not key.startswith('#') and live and not out:
            no_out.append({'cell': key, 'place': _label(db, key), 'things': live})
    return nowhere, no_out


def seams(db, scope, progress=None):
    """Two neighbouring cells whose shared edge isn't at one height: a crack in the ground."""
    import mapdata
    if scope == 'mine':
        keys = [k[1:] for k in ((db.project.cells or {}).keys() if db.project else ()) if k.startswith('#')]
        keys += [r['key'] for r in (db.project.records or {}).values() if r['tag'] == 'LAND'] if db.project else []
    else:
        keys = [k for (t, k) in db.by_key if t == 'LAND']
    cells = set()
    for k in keys:
        try:
            gx, gy = (int(v) for v in k.split(','))
            cells.add((gx, gy))
        except ValueError:
            continue
    memo = {}

    def h(gx, gy):
        if (gx, gy) not in memo:
            L = mapdata.land(db, gx, gy)
            memo[(gx, gy)] = L.get('h') if L.get('exists') else None
        return memo[(gx, gy)]
    out = []
    for n, (gx, gy) in enumerate(sorted(cells)):
        if progress and n % 100 == 0:
            progress('Land seams', n, len(cells))
        a = h(gx, gy)
        if not a:
            continue
        for dx, dy in ((1, 0), (0, 1)):
            b = h(gx + dx, gy + dy)
            if not b:
                continue
            if dx:
                diffs = [abs(a[y * 65 + 64] - b[y * 65]) for y in range(65)]
            else:
                diffs = [abs(a[64 * 65 + x] - b[x]) for x in range(65)]
            worst = max(diffs)
            if worst > SEAM:
                out.append({'cell': '#%d,%d' % (gx, gy), 'to': '#%d,%d' % (gx + dx, gy + dy), 'gap': worst,
                            'points': sum(1 for d in diffs if d > SEAM), 'side': 'east' if dx else 'north'})
        if scope == 'mine':
            for dx, dy in ((-1, 0), (0, -1)):
                if (gx + dx, gy + dy) in cells:
                    continue
                b = h(gx + dx, gy + dy)
                if not b:
                    continue
                if dx:
                    diffs = [abs(b[y * 65 + 64] - a[y * 65]) for y in range(65)]
                else:
                    diffs = [abs(b[64 * 65 + x] - a[x]) for x in range(65)]
                worst = max(diffs)
                if worst > SEAM:
                    out.append({'cell': '#%d,%d' % (gx + dx, gy + dy), 'to': '#%d,%d' % (gx, gy), 'gap': worst,
                                'points': sum(1 for d in diffs if d > SEAM), 'side': 'east' if dx else 'north'})
    out.sort(key=lambda r: -r['gap'])
    return out


def models(db, scope, progress=None):
    """Meshes that are there but the Workshop can't read: likely to show nothing, or crash the game."""
    if scope == 'mine':
        rels = set()
        for r in (db.project.records or {}).values() if db.project else ():
            if r['tag'] in ('CELL', 'LAND', 'PGRD', 'INFO', 'DIAL', 'SCPT'):
                continue
            from project import unb64
            for t, d in iter_subrecords(unb64(r['data'])):
                if t == 'MODL':
                    m = zstr(d)
                    if m:
                        rels.add(('meshes/' + m.replace('\\', '/')).lower())
    else:
        rels = set(getattr(db, 'mesh_refs', {}) or {})
    out = []
    M = db.meshes
    rels = sorted(rels)
    for n, rel in enumerate(rels):
        if progress and n % 500 == 0:
            progress('Meshes', n, len(rels))
        if rel not in M.loose and rel not in M.packed:
            continue
        try:
            data = M.read(rel)
        except Exception:
            data = None
        if not data:
            out.append({'mesh': rel, 'why': 'could not be read'})
            continue
        if not data.startswith(b'NetImmerse File Format'):
            out.append({'mesh': rel, 'why': 'not a Morrowind mesh (%s)' % data[:20].decode('latin-1', 'replace').strip()})
            continue
        if b'Version 4.0.0.2' not in data[:60]:
            out.append({'mesh': rel, 'why': 'a mesh version the game may not read (%s)' % data[:50].decode('latin-1', 'replace').strip()})
    return out


def topics(db, scope):
    """A topic two plugins give different kinds (a quest in one, a topic in another): their lines get mixed up."""
    out = []
    names = {0: 'topic', 1: 'voice', 2: 'greeting', 3: 'persuasion', 4: 'quest'}
    for (t, key), lst in db.by_key.items():
        if t != 'DIAL' or len(lst) < 2:
            continue
        kinds = {}
        for v in lst:
            if v in db.dead:
                continue
            r = db.recs[v]
            try:
                data = db.files[r[3]].record_at(r[4])[2]
            except Exception:
                continue
            k = None
            for st, sd in iter_subrecords(data):
                if st == 'DATA' and len(sd) >= 1:
                    k = sd[0]
            if k is not None:
                kinds.setdefault(k, []).append(db.plugins[r[3]]['name'])
        if len(kinds) > 1:
            if scope == 'mine' and not any(db.recs[v][3] == db.proj_pidx for v in lst):
                continue
            out.append({'topic': db.recs[lst[-1]][1], 'kinds': {names.get(k, str(k)): p for k, p in kinds.items()}})
    return out


def _walkers(db, rid, memo):
    """Whether a person wanders or travels (so needs a path grid where they stand)."""
    low = rid.lower()
    if low in memo:
        return memo[low]
    ri = db.resolve_id(rid)
    w = False
    if ri is not None and db.recs[ri][0] in ('NPC_', 'CREA'):
        r = db.recs[ri]
        try:
            for t, d in iter_subrecords(db.files[r[3]].record_at(r[4])[2]):
                if t == 'AI_W' and len(d) >= 2 and struct.unpack_from('<h', d)[0] > 0:
                    w = True
                elif t == 'AI_T':
                    w = True
        except Exception:
            pass
    memo[low] = w
    return w


def pathgrids(db, scope, progress=None):
    """Places where someone wanders or travels but there's no path grid: they walk into walls or stand still."""
    out, memo = [], {}
    keys = _cells(db, scope)
    for n, key in enumerate(keys):
        if progress and n % 100 == 0:
            progress('Path grids', n, len(keys))
        if db.by_key.get(('PGRD', key)):
            continue
        try:
            refs, _hdr = db.cell_refs(key)
        except Exception:
            continue
        who = []
        for ref in refs.values():
            d = _subs_dict(ref['subs'])
            if 'DELE' in d or 'NAME' not in d:
                continue
            rid = zstr(d['NAME'])
            if _walkers(db, rid, memo):
                who.append(rid)
        if who:
            out.append({'cell': key, 'place': _label(db, key), 'who': sorted(set(who))[:5], 'n': len(who)})
    return out


def masters_changed(db):
    """Plugins whose header records a master's size that isn't the size of that master now: made against another
    version of it (the game may show its changes in the wrong places)."""
    out = []
    for pl in db.plugins:
        path = pl.get('path')
        if not path or pl.get('lua_only') or pl.get('project'):
            continue
        try:
            with open(path, 'rb') as f:
                head = f.read(16)
                if head[:4] != b'TES3':
                    continue
                size = struct.unpack_from('<I', head, 4)[0]
                data = f.read(size)
        except OSError:
            continue
        mast = None
        for st, sd in iter_subrecords(data):
            if st == 'MAST':
                mast = zstr(sd)
            elif st == 'DATA' and mast and len(sd) >= 8:
                want = struct.unpack_from('<Q', sd)[0]
                mp = db._find_file(mast)
                if mp and want:
                    have = os.path.getsize(mp)
                    if have != want:
                        out.append({'plugin': pl['name'], 'master': mast, 'was': want, 'now': have})
                mast = None
    return out


def unique_ids(db):
    """In your mod: two objects in one place with the same reference number, or one line ID in two topics."""
    out = []
    if not db.project or db.proj_pidx is None:
        return out
    for (t, key), lst in db.by_key.items():
        if t != 'CELL':
            continue
        mine = [v for v in lst if db.recs[v][3] == db.proj_pidx and v not in db.dead]
        if not mine:
            continue
        try:
            _hdr, refs = db.cell_split(mine[-1])
        except Exception:
            continue
        seen = {}
        for ref in refs:
            seen[ref['frmr']] = seen.get(ref['frmr'], 0) + 1
        twice = [f for f, c in seen.items() if c > 1]
        if twice:
            out.append({'what': 'reference numbers', 'where': _label(db, key), 'cell': key, 'n': len(twice)})
    inams = {}
    for k, rec in (db.project.records or {}).items():
        if rec['tag'] == 'INFO':
            dkey, _, inam = rec['key'].rpartition('|')
            inams.setdefault(inam, set()).add(dkey)
    for inam, topics_ in inams.items():
        if len(topics_) > 1:
            out.append({'what': 'line ID', 'where': ', '.join(sorted(topics_)[:3]), 'id': inam, 'n': len(topics_)})
    return out


def run(db, scope='mine', progress=None):
    t0 = time.time()
    nowhere, no_out = doors(db, scope, progress)
    res = {'scope': scope, 'doors': nowhere[:LIMIT], 'no_way_out': no_out[:LIMIT], 'seams': seams(db, scope, progress)[:LIMIT],
           'models': models(db, scope, progress)[:LIMIT], 'topics': topics(db, scope)[:LIMIT],
           'pathgrids': pathgrids(db, scope, progress)[:LIMIT],
           'masters': masters_changed(db) if scope == 'all' else [], 'ids': unique_ids(db)[:LIMIT]}
    res['counts'] = {'doors': len(nowhere), 'no_way_out': len(no_out)}
    for k in ('seams', 'models', 'topics', 'pathgrids', 'masters', 'ids'):
        res['counts'][k] = len(res[k])
    res['seconds'] = round(time.time() - t0, 1)
    return res


JOB = {'state': 'idle', 'sig': None, 'result': None, 'error': None, 'step': '', 'done': 0, 'total': 0}
_lock = threading.Lock()


def status(db, scope='all', again=False):
    """The whole load order's tests, in the background: running (with its step) until done, then the result."""
    if scope == 'mine':
        return dict(run(db, 'mine'), state='done')
    with _lock:
        sig = (id(db.recs), len(db.recs))
        if JOB['state'] == 'running':
            return {'state': 'running', 'step': JOB['step'], 'done': JOB['done'], 'total': JOB['total']}
        if JOB['state'] in ('done', 'error') and JOB['sig'] == sig and not again:
            return dict(JOB['result'], state='done') if JOB['state'] == 'done' else {'state': 'error', 'error': JOB['error']}
        JOB.update(state='running', sig=sig, result=None, error=None, step='', done=0, total=0)

    def prog(step, d, t):
        JOB.update(step=step, done=d, total=t)

    def work():
        try:
            r = run(db, 'all', prog)
            with _lock:
                JOB.update(state='done', result=r)
        except Exception as e:
            import traceback
            traceback.print_exc()
            with _lock:
                JOB.update(state='error', error='%s: %s' % (type(e).__name__, e))
    threading.Thread(target=work, daemon=True).start()
    return {'state': 'running', 'step': '', 'done': 0, 'total': 0}
