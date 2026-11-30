"""Missing files in the load order: what the loaded plugins name that no data folder or archive has.

Three kinds, each the cause of a report testers bring:
- a record's own file: a mesh (an invisible thing, or the red/yellow "!" marker), an icon (a blank square in the
  inventory), a sound, a land texture or a birthsign's picture;
- a texture named inside a mesh that is there: the purple (or black) surface;
and for each, where it turned up when it did: a folder beside the data folders that isn't in the list (an option
folder left out, or a mod unpacked one level too deep).

The game's own three plugins' files are listed apart: the original game names a few files it never shipped, harmlessly.
Read-only: nothing here changes a file. The textures meshes name are kept in cache/mesh_textures.json, by each
mesh file's size and time, so only a changed or new mesh is read twice."""
import json
import os
import re
import struct
import threading
import time

import datafolders
from esm import iter_subrecords, zstr

OFFICIAL = ('morrowind.esm', 'tribunal.esm', 'bloodmoon.esm')
OFFICIAL_BSA = ('morrowind.bsa', 'tribunal.bsa', 'bloodmoon.bsa')
CACHE_VERSION = 1
LIMIT = 400                      # rows of one kind sent to the page (the counts are whole)
NEARBY_MAX = 400                 # folders beside the data folders looked into for a missing file
TEX_EXTS = ('.dds', '.tga', '.bmp', '.png', '.jpg')
_TEX_STR = re.compile(rb'([\x05-\xff])\x00\x00\x00([\x20-\x7e]{1,255}?\.(?:dds|tga|bmp|png|jpg))', re.I)

JOB = {'state': 'idle', 'done': 0, 'total': 0, 'sig': None, 'result': None, 'error': None, 'step': ''}
_lock = threading.Lock()


# ---------- textures inside a mesh ----------
_NST = b'\x0f\x00\x00\x00NiSourceTexture'


def nif_textures(data):
    """The texture file names a .nif names (every NiSourceTexture that points at a file), as written. Found straight
    from each block's type name: its own name, two refs, then 1 and the file name when it's an outside file."""
    out = []
    if not data:
        return out
    n = len(data)
    p = data.find(_NST)
    while p >= 0:
        q = p + len(_NST)
        try:
            ln = struct.unpack_from('<I', data, q)[0]
            q += 4 + ln + 8
            if q < n and data[q] == 1:
                fl = struct.unpack_from('<I', data, q + 1)[0]
                if 0 < fl < 512:
                    fn = data[q + 5:q + 5 + fl].decode('cp1252', 'replace').strip().strip('\x00')
                    if fn:
                        out.append(fn)
        except struct.error:
            pass
        p = data.find(_NST, p + 1)
    if out or b'NiSourceTexture' in data:
        return out
    # (a mesh written another way: its length-prefixed strings that end like a picture's name)
    for m in _TEX_STR.finditer(data):
        if m.group(1)[0] == len(m.group(2)):
            out.append(m.group(2).decode('cp1252', 'replace'))
    return out


def texture_found(name, files):
    """Whether the game finds a texture a mesh names: under textures/, a .dds of the same name first."""
    n = name.lower().replace('\\', '/').lstrip('/')
    if n.startswith('data files/'):
        n = n[len('data files/'):]
    if not n.startswith('textures/'):
        n = 'textures/' + n
    base = n.rsplit('.', 1)[0] if '.' in n.rsplit('/', 1)[-1] else n
    return any(c in files for c in (base + '.dds', n) + tuple(base + e for e in TEX_EXTS))


def _texture_key(name):
    n = name.lower().replace('\\', '/').lstrip('/')
    if n.startswith('data files/'):
        n = n[len('data files/'):]
    if not n.startswith('textures/'):
        n = 'textures/' + n
    return n


# ---------- the cache of textures per mesh ----------
def _cache_path():
    import project
    return os.path.join(project.APP_DIR, 'cache', 'mesh_textures.json')


def _cache_load():
    try:
        with open(_cache_path(), encoding='utf-8') as f:
            d = json.load(f)
        if d.get('v') == CACHE_VERSION:
            return d['meshes']
    except (OSError, ValueError, KeyError):
        pass
    return {}


def _cache_save(c):
    p = _cache_path()
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        tmp = '%s.%d.tmp' % (p, os.getpid())
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump({'v': CACHE_VERSION, 'meshes': c}, f)
        os.replace(tmp, p)
    except OSError:
        pass


def _stamp(meshes, rel):
    """Where a mesh is read from and a stamp that changes when it does; None for the game's own archives."""
    if rel in meshes.loose:
        fp = meshes.loose[rel]
        try:
            st = os.stat(fp)
        except OSError:
            return None, None
        return fp, '%s|%d|%d' % (fp, st.st_size, int(st.st_mtime))
    if rel in meshes.packed:
        bsa, off, size = meshes.packed[rel]
        if os.path.basename(bsa).lower() in OFFICIAL_BSA:
            return bsa, None
        try:
            mt = int(os.stat(bsa).st_mtime)
        except OSError:
            mt = 0
        return bsa, '%s|%d|%d|%d' % (bsa, off, size, mt)
    return None, None


# ---------- folders beside the data folders ----------
def _nearby(folders):
    """Folders that look like a mod's data (meshes/textures/icons/sound in them) but aren't in the list: a mod's other
    option folders beside one that is, and a folder one level inside a data folder ('Data Files' unpacked twice)."""
    have = {os.path.normcase(os.path.abspath(f)) for f in folders}
    seen, out = set(), []

    def look(d):
        k = os.path.normcase(os.path.abspath(d))
        if k in have or k in seen:
            return
        seen.add(k)
        try:
            subs = {s.lower() for s in os.listdir(d)}
        except OSError:
            return
        if subs & {'meshes', 'textures', 'icons', 'sound', 'bookart'}:
            out.append(d)
    for f in folders:
        for base in (os.path.dirname(f), f):
            try:
                kids = os.listdir(base)
            except OSError:
                continue
            for s in kids:
                p = os.path.join(base, s)
                if os.path.isdir(p):
                    look(p)
                    # (a mod folder with its options one level down: Mod/00 Core, Mod/01 Extra)
                    if base == os.path.dirname(f) and len(out) < NEARBY_MAX:
                        try:
                            for s2 in os.listdir(p):
                                p2 = os.path.join(p, s2)
                                if os.path.isdir(p2) and re.match(r'^\s*\d+|data files$', s2, re.I):
                                    look(p2)
                        except OSError:
                            pass
            if len(out) >= NEARBY_MAX:
                return out
    return out


class _Hints:
    """Where a missing file turned up outside the data folders."""

    def __init__(self, folders):
        self.near = _nearby(folders)
        self.sets = None

    def where(self, path, texture=False):
        if self.sets is None:
            self.sets = [(d, datafolders._files(d)) for d in self.near]
        if texture:
            k = _texture_key(path)
            base = k.rsplit('.', 1)[0]
            cands = {k, base + '.dds'} | {base + e for e in TEX_EXTS}
        else:
            cands = {path.lower()}
            if path.lower().startswith(('icons/', 'textures/')):
                base = path.lower().rsplit('.', 1)[0]
                cands.add(base + '.dds')
        for d, s in self.sets:
            if cands & s:
                return d
        return None


# ---------- the whole check ----------
def _sig(db):
    return (id(db.recs), len(db.recs), len(db.assets), tuple(db.config.get('data') or ()))


def _record_files(db, assets):
    """Sounds, land textures and birthsign pictures the winning records name, that aren't there: [(pidx, kind, path,
    id)]. (Meshes and icons are found as the plugins load: the Health check's 'Missing files'.)"""
    out = []
    want = {'SOUN': ('FNAM', 'Sound', 'sound/'), 'LTEX': ('DATA', 'Land texture', 'textures/'),
            'BSGN': ('TNAM', 'Picture', 'textures/')}
    win = db.winner
    for ri, r in enumerate(db.recs):
        w = want.get(r[0])
        if not w or (ri < len(win) and not win[ri]):
            continue
        f = db.files[r[3]] if r[3] < len(db.files) else None
        if f is None or not hasattr(f, 'mm'):
            continue
        try:
            _t, _fl, data = f.record_at(r[4])
        except Exception:
            continue
        for st, sd in iter_subrecords(data):
            if st != w[0]:
                continue
            p = zstr(sd).strip()
            if not p:
                break
            full = (w[2] + p.replace('\\', '/').lstrip('/')).lower()
            ok = (texture_found(p, assets) if w[2] == 'textures/' else full in assets)
            if not ok:
                out.append((r[3], w[1], full, r[1]))
            break
    return out


def run(db, progress=None):
    """Everything the page's Missing files tab shows."""
    t0 = time.time()
    plugins = db.plugins
    folders = list(db.config.get('data') or ())
    mine = db.config.get('data_local')
    if mine and os.path.normcase(os.path.abspath(mine)) not in {os.path.normcase(os.path.abspath(d)) for d in folders}:
        folders.append(mine)
    hints = _Hints(folders)
    assets = db.assets
    rows = []                          # {plugin, kind, path, used_by, uses, official, found_in}

    def official(pidx):
        return pidx < len(plugins) and plugins[pidx]['name'].lower() in OFFICIAL
    # 1. records' own files: the meshes and icons the load found, and sounds, land textures, pictures
    for iss in db.issues:
        if iss.get('kind') != 'Missing files':
            continue
        off = iss['plugin'].lower() in OFFICIAL
        for it in iss.get('items') or ():
            rows.append({'plugin': iss['plugin'], 'kind': it['kind'], 'path': it['path'], 'used_by': it['used_by'][:4],
                         'uses': it['uses'], 'official': off})
    seen = {}
    for pidx, kind, path, rid in _record_files(db, assets):
        k = (pidx, path)
        if k in seen:
            seen[k]['uses'] += 1
            continue
        seen[k] = r = {'plugin': plugins[pidx]['name'], 'kind': kind, 'path': path, 'used_by': [rid], 'uses': 1,
                       'official': official(pidx)}
        rows.append(r)
    # 2. textures the meshes name
    meshes = db.meshes
    cache = _cache_load()
    fresh = {}
    refs = getattr(db, 'mesh_refs', {}) or {}
    todo = sorted(refs)
    tex_missing = {}                   # texture key -> {'meshes': [...], 'plugins': {name}, 'from': folder/archive}
    stamps = {}
    need = []
    for rel in todo:
        src, stamp = _stamp(meshes, rel)
        if stamp is None:
            continue
        stamps[rel] = (src, stamp)
        hit = cache.get(rel)
        if hit and hit[0] == stamp:
            fresh[rel] = hit
        else:
            need.append(rel)

    def look(rel):
        try:
            return rel, nif_textures(meshes.read(rel))
        except Exception:
            return rel, []
    read = len(need)
    if need:
        # (reading is most of it the first time, from a cold disk: several at once)
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(8) as ex:
            for n, (rel, names) in enumerate(ex.map(look, need, chunksize=32)):
                fresh[rel] = [stamps[rel][1], names]
                if progress and n % 200 == 0:
                    progress(n, len(need))
    for rel, (src, _st) in stamps.items():
        for name in fresh[rel][1]:
            if texture_found(name, assets):
                continue
            k = _texture_key(name)
            e = tex_missing.setdefault(k, {'meshes': [], 'plugins': set(), 'from': set()})
            if len(e['meshes']) < 6:
                e['meshes'].append(rel)
            e['n'] = e.get('n', 0) + 1
            for pidx in refs[rel]:
                if pidx < len(plugins):
                    e['plugins'].add(plugins[pidx]['name'])
            e['from'].add(_source_label(src, folders))
    if read or len(fresh) != len(cache):
        _cache_save(fresh)
    if progress:
        progress(len(todo), len(todo))
    # where the missing ones turned up
    for r in rows:
        if not r['official']:
            d = hints.where(r['path'], texture=r['kind'] in ('Land texture', 'Picture'))
            r['found_in'] = datafolders.label(d) if d else None
            r['found_path'] = d
    tex = []
    for k, e in tex_missing.items():
        offi = bool(e['plugins']) and all(p.lower() in OFFICIAL for p in e['plugins'])
        d = None if offi else hints.where(k, texture=True)
        tex.append({'path': k, 'meshes': e['meshes'], 'mesh_count': e['n'], 'plugins': sorted(e['plugins'])[:6],
                    'from': sorted(e['from'])[:3], 'official': offi,
                    'found_in': datafolders.label(d) if d else None, 'found_path': d})
    tex.sort(key=lambda t: (t['official'], -t['mesh_count'], t['path']))
    rows.sort(key=lambda r: (r['official'], r['plugin'].lower(), -r['uses'], r['path']))
    by_plugin = {}
    for r in rows:
        if not r['official']:
            by_plugin[r['plugin']] = by_plugin.get(r['plugin'], 0) + 1
    return {'records': rows[:LIMIT * 4], 'textures': tex[:LIMIT],
            'counts': {'records': sum(1 for r in rows if not r['official']),
                       'textures': sum(1 for t in tex if not t['official']),
                       'official': sum(1 for r in rows if r['official']) + sum(1 for t in tex if t['official']),
                       'found_nearby': sum(1 for r in rows if r.get('found_in')) + sum(1 for t in tex if t['found_in']),
                       'meshes_looked': len(fresh), 'meshes_read': read},
            'by_plugin': by_plugin, 'nearby_folders': len(hints.near),
            'project': db.project.plugin if db.project else None,
            'seconds': round(time.time() - t0, 1)}


def _source_label(src, folders):
    """The data folder (or archive) a mesh came from, short."""
    if not src:
        return ''
    if src.lower().endswith('.bsa'):
        return os.path.basename(src)
    s = os.path.normcase(os.path.abspath(src))
    best = None
    for f in folders:
        k = os.path.normcase(os.path.abspath(f))
        if s.startswith(k + os.sep) and (best is None or len(k) > len(best[0])):
            best = (k, f)
    return datafolders.label(best[1]) if best else os.path.dirname(src)


# ---------- run in the background: the page asks, then asks again until it's done ----------
def status(db, again=False):
    """{'state': 'running', done, total} while it works, then the result. `again` looks once more (after installing)."""
    with _lock:
        sig = _sig(db)
        if JOB['state'] == 'running':
            return {'state': 'running', 'done': JOB['done'], 'total': JOB['total']}
        if JOB['state'] == 'done' and JOB['sig'] == sig and not again:
            return dict(JOB['result'], state='done')
        if JOB['state'] == 'error' and JOB['sig'] == sig and not again:
            return {'state': 'error', 'error': JOB['error']}
        if getattr(db, 'state', 'ready') != 'ready':
            return {'state': 'running', 'done': 0, 'total': 0}
        if again:
            datafolders._files_memo.clear()
        JOB.update(state='running', done=0, total=0, sig=sig, result=None, error=None)

    def prog(d, t):
        JOB['done'], JOB['total'] = d, t

    def work():
        try:
            res = run(db, prog)
            with _lock:
                JOB.update(state='done', result=res)
        except Exception as e:
            import traceback
            traceback.print_exc()
            with _lock:
                JOB.update(state='error', error='%s: %s' % (type(e).__name__, e))
    threading.Thread(target=work, daemon=True).start()
    return {'state': 'running', 'done': 0, 'total': JOB['total']}
