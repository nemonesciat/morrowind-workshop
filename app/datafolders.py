"""Your data folders (the data= lines in openmw.cfg): their order, which folder's files win where two have the same
file, and patches that load before the mod they patch.

Where two data folders hold a file of the same name (meshes/x.nif), the game uses the one in the folder listed later.
That is meant within a mod (an option folder over its core) and usually between mods (a replacer over the original);
it goes wrong where a patch made for another mod is listed before it: the mod's own files win, and the patch does
nothing (a player's list, 2026-11-29: Project Atlas's Glow in the Dahrk patch above Glow in the Dahrk itself).

Only the data= lines of your own openmw.cfg are moved; the game's own folders (from the game's openmw.cfg) stay
first and the folder your mods are saved in (data-local) last, as OpenMW reads them. Each save backs the file up."""
import os
import re
import shutil
import time

# (the folders inside a data folder the game reads files from; anything else, a readme or docs, is not the game's)
ASSET_DIRS = {'meshes', 'textures', 'icons', 'bookart', 'sound', 'music', 'fonts', 'splash', 'video', 'scripts', 'l10n',
              'shaders', 'mygui', 'distantland', 'grass', 'animations', 'lua'}
PATCH_WORDS = ('patch', 'compat', 'compatibility')
SAMPLE = 5


class DataOrderError(Exception):
    pass


# ---------- what a folder is called ----------
def _words(s):
    return re.findall(r'[a-z0-9]+', (s or '').lower())


def _option(seg):
    """'06 Glow in the Dahrk Patch' -> 'Glow in the Dahrk Patch'; '' when the segment is only a number."""
    return re.sub(r'^\s*\d+[a-z]?\s*[-_.)]?\s*', '', seg or '', flags=re.I).strip()


def _segs(path):
    return [s for s in re.split(r'[\\/]+', path or '') if s]


def mod_name(path):
    """The mod a data folder belongs to: its own name, or its parent's for an option folder of a mod ('00 Core',
    '01 Textures - Vanilla': a numbered folder inside the mod's)."""
    segs = _segs(path)
    if not segs:
        return ''
    last = segs[-1]
    if (re.match(r'^\s*\d+', last) or last.lower() in ('data files', 'data', 'core')) and len(segs) > 1:
        return segs[-2]
    return last


def label(path):
    """A short name to show: 'Project Atlas › 06 Glow in the Dahrk Patch'."""
    segs = _segs(path)
    m = mod_name(path)
    return m if not segs or segs[-1] == m else '%s › %s' % (m, segs[-1])


def _is_patch(path):
    w = _words(_segs(path)[-1] if _segs(path) else '')
    return any(p in w for p in PATCH_WORDS)


def _names_in(small, big):
    """Every word of `small` (a mod's name) in `big`, in order, as a run of words."""
    a, b = _words(small), _words(big)
    if not a or len(a) > len(b):
        return False
    return any(b[i:i + len(a)] == a for i in range(len(b) - len(a) + 1))


def patch_flags(folders, overlap=None):
    """Patches listed before the mod they patch. folders: paths in load order (as written); overlap: optional
    {(earlier i, later j): files they share} from the disk. A folder is a patch for a later one when its name says
    patch and either names the later mod ('Glow in the Dahrk Patch' and 'Glow in the Dahrk') or the later one takes
    at least half of its files. Returns [{'patch': i, 'mod': j, 'why'}] (j the last folder of that mod)."""
    out = []
    mods = [mod_name(f) for f in folders]
    for i, f in enumerate(folders):
        if not _is_patch(f):
            continue
        own = _option(_segs(f)[-1])
        # (a whole mod whose name says patch, Morrowind Optimization Patch, is a mod like any other: replacers after it
        # are meant. Only a patch folder inside a mod, '06 Glow in the Dahrk Patch', or one naming a mod of two words
        # or more, is taken for a patch made for another mod)
        option = _segs(f)[-1] != mods[i]
        why = {}                                    # later mod (lower case) -> 'named' or 'files'
        mine = (overlap or {}).get(('n', i), 0)
        for j in range(i + 1, len(folders)):
            m = mods[j].lower()
            if m == mods[i].lower():
                continue
            if _names_in(mods[j], own) and (option or len(_words(mods[j])) >= 2):
                why[m] = 'named'
            elif option and mine and (overlap or {}).get((i, j), 0) * 2 >= mine:
                why.setdefault(m, 'files')
        for m, w in why.items():
            # (after the last folder of that mod in the list: the patch goes after all of it)
            j = max(k for k in range(len(folders)) if mods[k].lower() == m)
            out.append({'patch': i, 'mod': j, 'why': w})
    return out


def sort_folders(folders, flags, fixed=()):
    """The same list, each flagged patch moved down to just after the mod it patches; nothing else moves.
    fixed: indexes that never move (the game's own folders)."""
    order = list(range(len(folders)))
    for fl in sorted(flags, key=lambda x: -x['patch']):
        i, j = fl['patch'], fl['mod']
        if i in fixed:
            continue
        pi, pj = order.index(i), order.index(j)
        if pi < pj:
            order.pop(pi)
            order.insert(order.index(j) + 1, i)
    return [folders[k] for k in order]


# ---------- your openmw.cfg ----------
def _resolve(val, cfg, base):
    from esm import _unquote
    import osplat
    install = cfg.get('install')
    val = _unquote(val)
    val = val.replace('?userdata?', (cfg.get('userdata') or '') + os.sep).replace('?userconfig?', (cfg.get('userdir') or '') + os.sep)
    val = val.replace('?local?', (install or '') + os.sep).replace('?global?', osplat.global_data_dir(install) + os.sep)
    if not os.path.isabs(val):
        val = os.path.join(base, val)
    return os.path.normpath(val)


def _user_lines(cfg):
    """The data= lines of your own openmw.cfg: [(raw value as written, full path)]."""
    path = cfg.get('user_cfg')
    if not path or not os.path.isfile(path):
        return []
    out = []
    with open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            s = line.strip()
            if s.lower().startswith('data=') or (s.lower().startswith('data ') and '=' in s and s.split('=', 1)[0].strip().lower() == 'data'):
                raw = s.split('=', 1)[1].strip()
                out.append((raw, _resolve(raw, cfg, os.path.dirname(path))))
    return out


def read(db):
    """The data folders in the game's order: the game's own first (fixed), then yours (movable), data-local last."""
    cfg = db.config or {}
    mine = _user_lines(cfg)
    norm = lambda p: os.path.normcase(os.path.abspath(p))
    movable = {norm(full): raw for raw, full in mine}
    rows = []
    for d in cfg.get('data', []):
        raw = movable.get(norm(d))
        rows.append({'path': d, 'raw': raw, 'fixed': raw is None, 'exists': os.path.isdir(d), 'label': label(d),
                     'mod': mod_name(d), 'local': bool(cfg.get('data_local')) and norm(d) == norm(cfg['data_local'])})
    return {'cfg': cfg.get('user_cfg'), 'folders': rows}


def save(db, raws):
    """Write your data= lines in this order (the raw values as read: only their order changes)."""
    cfg = db.config or {}
    path = cfg.get('user_cfg')
    if not path or not os.path.isfile(path):
        raise DataOrderError('OpenMW\'s settings file (openmw.cfg) wasn\'t found. Run the OpenMW Launcher once first.')
    have = [raw for raw, _ in _user_lines(cfg)]
    if sorted(have) != sorted(raws or []):
        raise DataOrderError('openmw.cfg changed since the page read it: press Reload and try again.')
    with open(path, 'rb') as f:
        text = f.read().decode('utf-8', errors='replace')
    nl = '\r\n' if '\r\n' in text else '\n'
    lines, it, out = text.splitlines(), iter(raws), []
    for line in lines:
        s = line.strip()
        if '=' in s and s.split('=', 1)[0].strip().lower() == 'data':
            out.append('data=' + next(it))          # (each data= line's place keeps its place; only what it names moves)
        else:
            out.append(line)
    backup = path + '.workshop-backup-' + time.strftime('%Y%m%d-%H%M%S')
    shutil.copy2(path, backup)
    tmp = path + '.workshop-new'
    with open(tmp, 'w', encoding='utf-8', newline='') as f:
        f.write(nl.join(out) + nl)
    os.replace(tmp, path)
    return {'ok': True, 'backup': backup, 'count': len(raws)}


# ---------- files two folders both have ----------
_files_memo = {}


def _files(folder):
    """Lower-case paths (with /) of the game's files in one data folder, memoised by the folder's own time."""
    try:
        st = os.stat(folder).st_mtime
    except OSError:
        return frozenset()
    hit = _files_memo.get(folder)
    if hit and hit[0] == st:
        return hit[1]
    out = set()
    try:
        tops = os.listdir(folder)
    except OSError:
        tops = []
    for top in tops:
        if top.lower() not in ASSET_DIRS:
            continue
        root = os.path.join(folder, top)
        if not os.path.isdir(root):
            continue
        cut = len(folder) + 1
        for dp, _, fs in os.walk(root):
            rel = dp[cut:].replace('\\', '/').lower()
            for f in fs:
                out.add(rel + '/' + f.lower())
    out = frozenset(out)
    _files_memo[folder] = (st, out)
    return out


def clashes(folders):
    """Where a later folder's files take the place of an earlier one's: [{'winner', 'loser' (indexes), 'n', 'sample',
    'same_mod'}], and the overlap counts patch_flags reads."""
    sets = [_files(f) for f in folders]
    owner = {}
    pairs = {}
    for j, s in enumerate(sets):
        for p in s:
            i = owner.get(p)
            if i is not None:
                pairs.setdefault((i, j), []).append(p)
            owner[p] = j
    overlap = {('n', i): len(s) for i, s in enumerate(sets)}
    rows = []
    for (i, j), ps in pairs.items():
        overlap[(i, j)] = len(ps)
        rows.append({'loser': i, 'winner': j, 'n': len(ps), 'sample': sorted(ps)[:SAMPLE],
                     'same_mod': mod_name(folders[i]).lower() == mod_name(folders[j]).lower()})
    rows.sort(key=lambda r: (r['same_mod'], -r['n']))
    return rows, overlap


def check(folders, fixed=()):
    """Everything the page shows for this order: clashes, patches above their mods, and the order with them moved."""
    rows, overlap = clashes(folders)
    flags = patch_flags(folders, overlap)
    return {'clashes': rows, 'flags': flags, 'sorted': sort_folders(folders, flags, fixed),
            'files': [overlap[('n', i)] for i in range(len(folders))]}
