"""Your mod project: every change you make is kept here, and compiled into a real
.omwaddon plugin in OpenMW's data folder. Original game files are never touched."""
import base64
import json
import os
import re
import struct
import sys
import threading
import time

from esm import ENC, iter_subrecords, zstr

APP_DIR = os.environ.get('WORKSHOP_HOME') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECTS_DIR = os.path.join(APP_DIR, 'projects')
SETTINGS_FILE = os.path.join(APP_DIR, 'workshop_settings.json')

REF_START = ('FRMR', 'MVRF')


def b64(b):
    return base64.b64encode(bytes(b)).decode('ascii')


def unb64(s):
    return base64.b64decode(s)


def sub(tag, data):
    return tag.encode('ascii') + struct.pack('<I', len(data)) + bytes(data)


def zs(s):
    return s.encode(ENC, 'replace') + b'\0'


def join_subs(subs):
    return b''.join(sub(t, d) for t, d in subs)


LAND_ORDER = ('INTV', 'DATA', 'VNML', 'VHGT', 'WNAM', 'VCLR', 'VTEX')


def land_in_order(data):
    """A land record's parts in the game's order. OpenMW reads them in that order and skips one out of place, so a
    land saved before 2026-10-28 with its heights after its textures showed flat sea floor in game (landscape.write)."""
    subs = [(t, bytes(d)) for t, d in iter_subrecords(data)]
    known = sorted((s for s in subs if s[0] in LAND_ORDER), key=lambda s: LAND_ORDER.index(s[0]))
    rest = [s for s in subs if s[0] not in LAND_ORDER]
    out = known + rest
    if [t for t, _d in out] == [t for t, _d in subs]:
        return data
    return join_subs(out)


_LINKS = {}         # (a line's data -> its INAM and PNAM: read on every write of the mod otherwise)


def _chain_order(infos):
    """Dialogue lines in the order of their "previous line" links (each after the one it follows)."""
    def link(r, tag):
        got = _LINKS.get(r['data'])
        if got is None:
            got = {}
            for t, d in iter_subrecords(unb64(r['data'])):
                if t in ('INAM', 'PNAM') and t not in got:
                    got[t] = zstr(d)
            if len(_LINKS) > 100000:
                _LINKS.clear()
            _LINKS[r['data']] = got
        return got.get(tag, '')
    by_id = {link(r, 'INAM'): r for r in infos}
    out, done = [], set()

    def place(r, depth=0):
        k = link(r, 'INAM')
        if k in done:
            return
        p = link(r, 'PNAM')
        if p in by_id and p not in done and depth < 500:
            place(by_id[p], depth + 1)
        if k not in done:
            done.add(k)
            out.append(r)
    for r in infos:
        place(r)
    return out


def split_cell(data):
    """Split CELL data into (header subrecords, list of refs). Each ref is
    {'frmr': int, 'subs': [(tag, bytes)...]} (subs exclude FRMR)."""
    header, refs, cur = [], [], None
    after_mvrf = False
    for t, d in iter_subrecords(data):
        if t == 'FRMR':
            cur = {'frmr': struct.unpack_from('<I', d)[0] if len(d) >= 4 else 0, 'subs': []}
            refs.append(cur)
            after_mvrf = False
        elif t == 'MVRF':
            cur, after_mvrf = None, True     # moved-reference marker, not part of a reference
        elif after_mvrf and t in ('CNAM', 'CNDT'):
            continue
        elif t == 'NAM0':
            continue
        elif cur is None:
            header.append((t, bytes(d)))
        else:
            cur['subs'].append((t, bytes(d)))
    return header, refs


def ref_info(subs):
    """id, position (x,y,z,rx,ry,rz), scale, deleted from a ref's subrecords."""
    rid, pos, scale, deleted = '', (0.0,) * 6, 1.0, False
    for t, d in subs:
        if t == 'NAME':
            rid = zstr(d)
        elif t == 'DATA' and len(d) >= 24:
            pos = struct.unpack_from('<6f', d)
        elif t == 'XSCL' and len(d) >= 4:
            scale = struct.unpack_from('<f', d)[0]
        elif t == 'DELE':
            deleted = True
    return rid, pos, scale, deleted


def set_ref_pos(subs, pos=None, scale=None):
    out, had_data = [], False
    for t, d in subs:
        if t == 'DATA' and pos is not None:
            d = struct.pack('<6f', *pos)
            had_data = True
        if t == 'XSCL' and scale is not None:
            continue
        out.append((t, d))
    if pos is not None and not had_data:
        out.append(('DATA', struct.pack('<6f', *pos)))
    if scale is not None and abs(scale - 1.0) > 1e-4:
        # XSCL goes right after NAME (and before DATA)
        idx = next((n + 1 for n, (t, _d) in enumerate(out) if t == 'NAME'), 0)
        out.insert(idx, ('XSCL', struct.pack('<f', scale)))
    return out


def load_settings():
    try:
        with open(SETTINGS_FILE, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def write_json(path, obj, **kw):
    """A JSON file written whole or not at all (a copy beside it, then put in its place): a Workshop closed or killed
    mid-write left a half file, and the settings, a prefab or a plan in it were gone (2026-11-02 audit)."""
    # its own copy per write: two saves at once (the page sends settings in pairs) fought over one .tmp, and
    # Windows refused the move while the other held it (audit 2026-11-26); a scanner holding the file a moment too
    tmp = '%s.%d.%d.tmp' % (path, os.getpid(), threading.get_ident())
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(json.dumps(obj, **kw))
    for i in range(20):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if i == 19:
                try:
                    os.remove(tmp)
                except OSError:
                    pass
                raise
            time.sleep(0.05)


def save_settings(s):
    write_json(SETTINGS_FILE, s, indent=2)


def safe_name(name):
    keep = ''.join(c for c in name if c.isalnum() or c in ' _-').strip()
    return keep[:60] or 'MyMod'


SOON = set()            # projects with a save_soon not done yet
SAVE_LOCK = None        # the lock edits hold (workshop.edit_lock): a later save waits for the edit under way


def _nolock():
    import contextlib
    return contextlib.nullcontext()


# Saving as a program does (the user, 2026-11-23: "my changes are held in memory only... nothing changes my mod's files
# until I press Save"). With HOLD on (the server sets it; the lab leaves it off and writes at once, as before) a save
# that isn't the user's Save writes nothing to the mod: the project is marked unsaved and ON_HELD is told, which keeps
# a recovery copy (<project>.unsaved beside it, never the mod itself). Save is save(force=True).
# EXTERNAL.on is set for the request being answered when it comes from a coding agent or a script, not a Workshop
# window: such a change is written straight into the mod while nothing is unsaved, and refused while something is
# (editing.commit), so nobody's work is written over anybody's.
HOLD = [False]
WANT_REF = threading.local()      # (bridge.py: the number a linked program gave a new object, for new_ref_key)
ON_HELD = [None]
EXTERNAL = threading.local()


def external():
    return bool(getattr(EXTERNAL, 'on', False))


def save_pending():
    """The saves asked for with save_soon, now (the Workshop closing, another mod opening)."""
    for p in list(SOON):
        try:
            p.save()
        except Exception as e:
            print('save failed:', e)


# The places ledger (ledger.py): while a maker works, the record of what it is making, by thread. The ref keys handed
# out and the places and records put in new are written into the innermost open one, so a made town, castle, dungeon
# or interior knows its own pieces: {thread ident: [record, ...]}.
LEDGER = {}


def _ledger_new(what, k):
    st = LEDGER.get(threading.get_ident())
    if st and isinstance(k, str):
        if what == 'cells':
            if not k.startswith('#'):                       # (interiors only: the land's cells are never a place's own)
                st[-1].setdefault('cells', []).append(k)
        elif k[:4] in ('NPC_', 'CREA', 'CONT'):
            st[-1].setdefault('recs', []).append(k)


class Tracked(dict):
    """The mod's places (or its records) by key, remembering which were handed out or put in since the marks were last
    cleared. Only those can have changed, so only their JSON texts are made again (Project.part_texts): making every
    place's text at each step of a town was a quarter of the whole Make on a 30 MB mod, the town's own handful of
    places changing and 650 others read again 137 times (2026-11-09 profile).
    hot: the keys handed out. everything: all of them were (items(), values(), update()), by whom in `who`.
    Marks are cleared only where nothing can still hold a place it means to change (Project.settle). What only reads
    uses project.quiet() and quiet_values(), which mark nothing."""
    __slots__ = ('hot', 'everything', 'who', 'what')

    def __init__(self, *a, **k):
        dict.__init__(self, *a, **k)
        self.hot, self.everything, self.who, self.what = set(), True, {}, ''

    def _all(self):
        if not self.everything:
            self.everything = True
            try:
                f = sys._getframe(2)
                k = '%s:%d' % (os.path.basename(f.f_code.co_filename), f.f_lineno)
                self.who[k] = self.who.get(k, 0) + 1
            except Exception:
                pass

    def __getitem__(self, k):
        self.hot.add(k)
        return dict.__getitem__(self, k)

    def get(self, k, d=None):
        self.hot.add(k)
        return dict.get(self, k, d)

    def setdefault(self, k, d=None):
        self.hot.add(k)
        if LEDGER and k not in self:
            _ledger_new(self.what, k)
        return dict.setdefault(self, k, d)

    def __setitem__(self, k, v):
        self.hot.add(k)
        if LEDGER and k not in self:
            _ledger_new(self.what, k)
        dict.__setitem__(self, k, v)

    def __delitem__(self, k):
        self.hot.add(k)
        dict.__delitem__(self, k)

    def pop(self, k, *d):
        self.hot.add(k)
        return dict.pop(self, k, *d)

    def popitem(self):
        self._all()
        return dict.popitem(self)

    def update(self, *a, **k):
        self._all()
        dict.update(self, *a, **k)

    def clear(self):
        self._all()
        dict.clear(self)

    def items(self):
        self._all()
        return dict.items(self)

    def values(self):
        self._all()
        return dict.values(self)

    def copy(self):
        self._all()
        return dict(dict.items(self))

    def __iter__(self):                      # (its own, so dict(this) goes through __getitem__ and marks)
        return dict.__iter__(self)

    def __or__(self, o):
        self._all()
        return dict(dict.items(self)) | o

    def __ior__(self, o):
        self._all()
        dict.update(self, o)
        return self

    def __reduce__(self):                    # (a copy made of it is a plain dict)
        self._all()
        return (dict, (dict(dict.items(self)),))


def quiet(d):
    """A table's items for reading only (a Tracked one's, unmarked)."""
    return dict.items(d)


def quiet_values(d):
    return dict.values(d)


def peek(d, k, default=None):
    """One place or record looked at only (unmarked): never for one that is then changed."""
    return dict.get(d, k, default)


ACTIVE = [None]        # (the project open now, for editing.operation's settle)


RECOVERY_MINE = set()       # the recovery copies this run has written: any other beside a mod is an earlier session's


def _norm(path):
    return os.path.normcase(os.path.abspath(path))


class Project:
    # (the mod's places and records are Tracked whatever is put there: a state read back, another's state taken over)
    @property
    def cells(self):
        return self._cells

    @cells.setter
    def cells(self, v):
        self._cells = Tracked(dict.items(v))
        self._cells.what = 'cells'
        self.__dict__.pop('_texts_cells', None)

    @property
    def records(self):
        return self._records

    @records.setter
    def records(self, v):
        self._records = Tracked(dict.items(v))
        self._records.what = 'records'
        self.__dict__.pop('_texts_records', None)

    def part_texts(self, which='cells', full=False):
        """{key: JSON text} of the mod's places (or 'records'), made again only for those handed out since the marks
        were cleared; the rest as they were made, the same strings. full: every one made again, and those found
        changed without a mark returned too: (texts, [keys]) (a place kept and changed after Project.settle: the
        save's own check, so nothing of it is ever missed on disk)."""
        T = self._cells if which == 'cells' else self._records
        name = '_texts_' + which
        cache = self.__dict__.get(name) or {}
        hot, everything = T.hot, T.everything or not cache
        if os.environ.get('WORKSHOP_TRACKDBG') and cache:
            print('texts %s: %d hot of %d, all %s %s' % (which, len(hot), len(T), T.everything, dict(T.who)), flush=True)
            T.who.clear()
        new, stale = {}, []
        for k, v in list(dict.items(T)):
            o = cache.get(k)
            if o is None or full or everything or k in hot:
                s = json.dumps(v)
                if o is not None and o == s:
                    s = o
                elif o is not None and not everything and k not in hot:
                    stale.append(k)
            else:
                s = o
            new[k] = s
        self.__dict__[name] = new
        return (new, stale) if full else new

    def settle(self):
        """The marks cleared, the texts made up to now first: only where nothing still holds a place it means to
        change later without asking for it again (the mod just opened, a long operation about to start, the writer
        with every request done)."""
        for which in ('cells', 'records'):
            self.part_texts(which)
            T = self._cells if which == 'cells' else self._records
            T.hot.clear()
            T.everything = False

    def __init__(self, path):
        ACTIVE[0] = self
        self.path = path
        try:
            with open(path, encoding='utf-8') as f:
                d = json.load(f)
        except (OSError, ValueError) as e:
            # (the file unreadable, the Workshop or the computer stopped mid-save: the whole copy a save writes before
            # putting it in place, if there is one, is the newest the mod was)
            try:
                with open(path + '.tmp', encoding='utf-8') as f:
                    d = json.load(f)
            except (OSError, ValueError):
                raise e
            print('%s could not be read (%s): opened the copy its last save left' % (os.path.basename(path), e))
            if os.path.exists(path):
                os.replace(path, path + '.unreadable')
            os.replace(path + '.tmp', path)
        self.unsaved_since = None               # (when the first change not yet saved was made: HOLD)
        self._take(d)
        try:
            self._set_aside_history()
        except Exception as e:
            print('history not looked at:', e)
        self.undo_stack = []
        self.last_state = self.snapshot()
        self.settle()                           # (just opened: nothing holds a place yet)
        self.pending_write = None
        try:
            import backups
            backups.maybe_backup(self, force=True, why='opened')     # how it was before this session
        except Exception as e:
            print('backup failed:', e)

    def _take(self, d):
        """The mod's parts from its file's contents (or a recovery copy's)."""
        self.name = d['name']
        self.plugin = d['plugin']
        self.author = d.get('author', '')
        self.description = d.get('description', '')
        self.records = d.get('records', {})   # "TAG|key" -> {tag, key, flags, data, created}
        self.cells = d.get('cells', {})       # cell key -> {flags, header, refs: {refkey: {...}}}
        self.next_ref = d.get('next_ref', 1)
        self.log = d.get('log', [])
        # (big changes' undo data kept beside the project, see _log_to_keep: read back in, so Undo still reaches them)
        for e in self.log:
            if e.get('diff_file') and 'diff' not in e:
                try:
                    with open(os.path.join(self._history_dir(), e['diff_file']), encoding='utf-8') as f:
                        e['diff'] = json.load(f)
                except (OSError, ValueError):
                    pass
        self.release = d.get('release', {})     # version, changelog, readme bits (Release page)
        self.lua = d.get('lua', [])             # Lua scripts: [{name, kind, attach: [ids], text}]
        self.lua_files = d.get('lua_files', [])  # the Lua files last written, so old ones can be cleared
        self.grass = d.get('grass', {})         # groundcover: cell key -> [[id, x, y, z, rz, scale]] (own plugin)
        self.land = d.get('land', {})           # land shaping: {'marks': ['gx,gy', ...]} the cells marked on the land map
        self.scattered = set(d.get('scattered') or [])   # ref keys the Scatter brush placed (its Remove clears only these)
        self.town_parts = d.get('town_parts') or {}       # ref key -> its building's id, for the buildings a town built
        self.places = d.get('places') or {}               # the places ledger (ledger.py): id -> what was made and its pieces
        self.quests = d.get('quests', {})       # the quest Board's plans: quest key -> {'cast': [ids picked before any move uses them]}
        # plugins merged into this mod (merge.py): never its masters, though one may still be on in the load order
        self.merged_in = [str(x).lower() for x in d.get('merged_in') or []]
        self.scenes = d.get('scenes', {})       # cutscenes (bridge.py): scene id -> an openmw-scene/1 file, as sent
        self.rolls = d.get('rolls', {})         # interiors in limbo (rollinside.py): door 'cell|ref' -> {'old', 'name', 'rolls', ...}
        self.forged = d.get('forged', {})       # the Forge: piece id (lower) -> {'mat'} or {'between': [a, b, f]}, what it was
                                                # forged as ("Duskglass" isn't glass); outside Undo, read only while the record is there
        # a plugin opened as the mod itself (adopt.py): the file it is saved into, the masters its header
        # listed (names and sizes, kept in that order so its objects' indices stay what saved games know),
        # its header's format version, and the dated copy made of it beside it when it was opened
        self.source = d.get('source')
        self.order = d.get('order') or []        # the file's record keys in its own order (new records go after)
        self.masters = [list(m) for m in d.get('masters') or []]
        self.tes3_version = d.get('tes3_version') or 1.3
        self.hedr_raw = d.get('hedr')
        self.plugin_backup = d.get('plugin_backup')
        # (a mod saved as a copy of another (Save As): the extra files packed with it stay the original's, shared)
        self.files_of = d.get('files_of')

    # ----- unsaved changes and their recovery copy (HOLD) -----
    # A copy an earlier session left (the computer crashed, the Workshop was closed with no answer) is never written
    # over nor removed by this one: set aside as <mod>.unsaved-<time> when this run first keeps a copy of its own, and
    # gone only by "Get it back" or "Throw it away". A tester lost an hour's work, 2026-11-29: the new session's copy,
    # or its Save, took the place of the old one before it was got back.
    def recovery_path(self):
        """This run's recovery copy (an earlier session's may lie there too, until this run writes one)."""
        return os.path.splitext(self.path)[0] + '.unsaved'

    def mark_unsaved(self):
        if not self.unsaved_since:
            self.unsaved_since = time.time()

    def earlier_copies(self):
        """Recovery copies earlier sessions left, newest first: <mod>.unsaved when this run didn't write it, and those
        set aside as <mod>.unsaved-<time>."""
        base = os.path.splitext(self.path)[0]
        folder, stem = os.path.split(base)
        out = []
        cur = self.recovery_path()
        if os.path.exists(cur) and _norm(cur) not in RECOVERY_MINE:
            out.append(cur)
        try:
            out += [os.path.join(folder, f) for f in os.listdir(folder or '.')
                    if f.startswith(stem + '.unsaved-') and not f.endswith('.tmp')]
        except OSError:
            pass
        return sorted(out, key=lambda q: -os.path.getmtime(q))

    def recovery_info(self):
        """{'time': when the copy was last written, 'since': its first unsaved change, 'path', 'more': older copies} of
        the newest copy an earlier session left, or None."""
        copies = self.earlier_copies()
        for n, path in enumerate(copies):
            try:
                with open(path, encoding='utf-8') as f:
                    head = f.read(400)
                m = re.search(r'"unsaved_since": ([0-9.]+)', head)
                return {'time': os.path.getmtime(path), 'since': float(m.group(1)) if m else None, 'path': path,
                        'more': len(copies) - n - 1}
            except OSError:
                continue
        return None

    def write_recovery(self, texts=None, rtexts=None):
        """The mod as it is now, unsaved changes and all, into this run's recovery copy (not the mod)."""
        cur = self.recovery_path()
        if os.path.exists(cur) and _norm(cur) not in RECOVERY_MINE:
            # (an earlier session's copy: set aside, never written over)
            os.replace(cur, os.path.splitext(self.path)[0] + '.unsaved-%d' % int(os.path.getmtime(cur)))
        text = self._text(texts, rtexts, prune=False, extra={'unsaved_since': self.unsaved_since or time.time(),
                                                               'recovery_of': os.path.basename(self.path)})
        tmp = cur + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write(text)
        os.replace(tmp, cur)
        RECOVERY_MINE.add(_norm(cur))

    def read_recovery(self):
        """The newest earlier session's copy, with the path it came from ('_from')."""
        info = self.recovery_info()
        if not info:
            raise OSError('no recovery copy')
        with open(info['path'], encoding='utf-8') as f:
            d = json.load(f)
        d['_from'] = info['path']
        return d

    def drop_recovery(self):
        """This run's own copy, its changes now saved or thrown away; an earlier session's is left for its answer."""
        cur = self.recovery_path()
        for q in (cur, cur + '.tmp'):
            if q == cur and _norm(cur) not in RECOVERY_MINE:
                continue
            try:
                os.remove(q)
            except OSError:
                pass
        RECOVERY_MINE.discard(_norm(cur))

    def drop_earlier(self, path=None, keep_session=True):
        """An earlier session's copy thrown away (path), or all of them, with the big changes' files no log names any
        more (keep_session: those this session's own changes name are kept)."""
        for q in ([path] if path else self.earlier_copies()):
            for x in (q, q + '.tmp'):
                try:
                    os.remove(x)
                except OSError:
                    pass
        self.prune_history(keep_session)

    # big changes a session that never saved left in the history folder (no recovery copy to hold them): set aside
    # when the mod opens, out of a Save's tidy-up, and offered back (editing.rebuild_from_history)
    NEVER_SAVED = 'never saved'

    def _set_aside_history(self):
        if self.earlier_copies():
            return                               # (a recovery copy holds all of that session)
        hd = self._history_dir()
        try:
            names = os.listdir(hd)
            t = os.path.getmtime(self.path)
        except OSError:
            return
        named = {e.get('diff_file') for e in self.log}
        lost = [f for f in names if f.endswith('.json') and f not in named and os.path.getmtime(os.path.join(hd, f)) > t + 1]
        if not lost:
            return
        dst = os.path.join(hd, self.NEVER_SAVED)
        os.makedirs(dst, exist_ok=True)
        for f in lost:
            try:
                os.replace(os.path.join(hd, f), os.path.join(dst, f))
            except OSError:
                pass
        print('%s: %d big changes never saved, set aside to offer back' % (self.name, len(lost)))

    def never_saved(self):
        """The set-aside files, oldest first (by the time in their names, then the change's number)."""
        d = os.path.join(self._history_dir(), self.NEVER_SAVED)
        try:
            fs = [f for f in os.listdir(d) if f.endswith('.json')]
        except OSError:
            return []

        def order(f):
            m = re.match(r'(\d+)-(\d+)', f)
            return (int(m.group(2)), int(m.group(1))) if m else (0, 0)
        return [os.path.join(d, f) for f in sorted(fs, key=order)]

    def drop_never_saved(self):
        import shutil
        shutil.rmtree(os.path.join(self._history_dir(), self.NEVER_SAVED), ignore_errors=True)

    def prune_history(self, keep_session=True):
        """The history files no log names: the saved mod's (and, keep_session, this session's in memory)."""
        hd = self._history_dir()
        try:
            with open(self.path, encoding='utf-8') as f:
                saved = json.load(f).get('log') or []
            names = [f for f in os.listdir(hd) if f.endswith('.json')]
        except (OSError, ValueError):
            return
        named = {e.get('diff_file') for e in saved + (self.log if keep_session else [])}
        for f in names:
            if f not in named:
                try:
                    os.remove(os.path.join(hd, f))
                except OSError:
                    pass

    @classmethod
    def create(cls, name, author='', description=''):
        os.makedirs(PROJECTS_DIR, exist_ok=True)
        name = safe_name(name)
        path = os.path.join(PROJECTS_DIR, name + '.json')
        if os.path.exists(path):
            return cls(path)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump({'name': name, 'plugin': name + '.omwaddon', 'author': author[:31],
                       'description': description[:255], 'records': {}, 'cells': {}, 'next_ref': 1}, f)
        return cls(path)

    BIG_DIFF = 20_000              # (an entry's undo data this big goes to the history folder, not the project file)
    HISTORY_MAX = 400_000_000      # (and the folder keeps the newest of them within this much)

    def _history_dir(self):
        return os.path.splitext(self.path)[0] + ' history'

    def _log_to_keep(self, limit=2_000_000, count=500, prune=True):
        """The newest log entries, no more than `count` and about `limit` bytes of them in the project file: the diffs
        kept with each change made a 1 MB project a 7 MB file, written again after every move. A big change's diff (a
        town, a reshaped valley) is written once to the history folder beside the project and the entry keeps its file
        name: inline, the first save after any later edit dropped it, and its Undo with it (the user's town, 2026-10-31,
        on a project whose file kept 36 entries)."""
        out, total, hist, kept_files = [], 0, 0, set()
        hd = self._history_dir()
        for e in reversed(self.log):
            if len(out) >= count:
                break
            d = e.get('diff')
            # (each entry's size measured once: measured again on every save, 0.8 s a save on a big mod)
            sizes = self.__dict__.setdefault('_diff_sizes', {})
            got = sizes.get(id(e))
            if got and got[0] is d:
                n, raw = got[1], None
            else:
                raw = json.dumps(d) if d else ''
                n = len(raw)
                sizes[id(e)] = (d, n)
            if d and n > self.BIG_DIFF:
                name = e.get('diff_file') or '%d-%d.json' % (e.get('id', 0), int(time.time()))
                path = os.path.join(hd, name)
                if not os.path.exists(path):
                    try:
                        os.makedirs(hd, exist_ok=True)
                        with open(path + '.tmp', 'w', encoding='utf-8') as f:
                            f.write(raw if raw is not None else json.dumps(d))
                        os.replace(path + '.tmp', path)
                    except OSError:
                        name = None
                if name:
                    hist += n
                    if hist > self.HISTORY_MAX:
                        break
                    e['diff_file'] = name
                    kept_files.add(name)
                    lite = {k: v for k, v in e.items() if k != 'diff'}
                    out.append(lite)
                    total += len(json.dumps(lite))
                    continue
            size = n + 200
            if out and total + size > limit:
                break
            out.append(e)
            total += size
        out.reverse()
        if not prune:
            return out                  # (a recovery copy: the saved mod's entries may still name the others)
        # (history files no kept entry names any more: gone)
        try:
            for fn in os.listdir(hd):
                if fn.endswith('.json') and fn not in kept_files:
                    os.remove(os.path.join(hd, fn))
        except OSError:
            pass
        return out

    def save_soon(self, delay=1.5):
        """Save in a moment, once: for what is kept in the mod but isn't an edit (cells marked, the shapes drawn). Each
        mark saved the whole mod there and then, a second or more on a big one, and marks clicked one after another
        queued behind each other ("knuckle draggingly slow", 2026-11-02). A save meanwhile covers it."""
        import threading
        n = self._soon_n = getattr(self, '_soon_n', 0) + 1
        SOON.add(self)
        ext = external()
        if HOLD[0] and not (ext and not self.unsaved_since):
            self.mark_unsaved()                         # (unsaved from now, not from when the timer runs)

        def run():
            if getattr(self, '_soon_n', 0) != n or self not in SOON:
                return                                  # (a newer one comes, or a save took it)
            EXTERNAL.on = ext
            with SAVE_LOCK or _nolock():
                if self in SOON:
                    self.save()
        t = threading.Timer(delay, run)
        t.daemon = True
        t.start()

    def save(self, texts=None, rtexts=None, force=False):
        """texts: {place key: its JSON text} already made for this write (editing._write_now), put in as they are;
        rtexts: the same for the records (made for this write too: never the texts kept from an earlier one).
        With HOLD on, only the user's Save (force) writes the mod; any other save marks it unsaved (see HOLD).
        force='through': written with nothing unsaved (an agent's change, the lab), the recovery copy left alone."""
        SOON.discard(self)
        if HOLD[0] and not force and os.path.exists(self.path) and not (external() and not self.unsaved_since):
            self.mark_unsaved()
            cb = ON_HELD[0]
            if cb:
                try:
                    cb(self)
                except Exception as e:
                    print('recovery copy:', e)
            return
        text = self._text(texts, rtexts)
        tmp = self.path + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write(text)
        os.replace(tmp, self.path)
        if force is True:
            self.unsaved_since = None           # (everything is in the mod now)
            self.drop_recovery()
        try:
            import backups
            backups.maybe_backup(self)            # (every few minutes; see backups.py)
        except Exception as e:
            print('backup failed:', e)

    def _text(self, texts=None, rtexts=None, prune=True, extra=None):
        """The project file's text. extra: keys put first (a recovery copy's)."""
        d = dict(extra or {})
        d.update({'name': self.name, 'plugin': self.plugin, 'author': self.author,
             'description': self.description, 'records': self.records, 'cells': self.cells,
             'next_ref': self.next_ref, 'log': self._log_to_keep(prune=prune), 'release': self.release,
             'lua': self.lua, 'lua_files': self.lua_files, 'grass': self.grass})
        if self.land:
            d['land'] = self.land
        if self.forged:
            d['forged'] = self.forged
        if getattr(self, 'files_of', None):
            d['files_of'] = self.files_of
        if self.quests:
            d['quests'] = self.quests
        if getattr(self, 'merged_in', None):
            d['merged_in'] = self.merged_in
        if getattr(self, 'rolls', None):
            d['rolls'] = self.rolls
        if getattr(self, 'scenes', None):
            d['scenes'] = self.scenes
        if self.scattered:
            d['scattered'] = sorted(self.scattered)
        if self.town_parts:
            d['town_parts'] = self.town_parts
        if getattr(self, 'places', None):
            d['places'] = self.places
        if self.source:
            d.update({'source': self.source, 'masters': self.masters, 'tes3_version': self.tes3_version,
                      'plugin_backup': self.plugin_backup, 'order': self.order, 'hedr': self.hedr_raw})
        # (dumps, then one write: json.dump to a file runs the pure-Python encoder, ten times slower. A 32 MB mod
        # took 2-20 s a save, and every mark, shape and brush stroke saves: "knuckle draggingly slow", 2026-11-02)
        texts = texts or {}
        rtexts = rtexts or {}

        # (the same text json.dumps(d) makes, the places and records put in from texts; read without marking any)
        def val(k, v):
            if k == 'cells':
                return '{' + ', '.join('%s: %s' % (json.dumps(ck), texts.get(ck) or json.dumps(c)) for ck, c in list(quiet(v))) + '}'
            if k == 'records':
                return '{' + ', '.join('%s: %s' % (json.dumps(rk), rtexts.get(rk) or json.dumps(r)) for rk, r in list(quiet(v))) + '}'
            return json.dumps(v)
        return '{' + ', '.join('%s: %s' % (json.dumps(k), val(k, v)) for k, v in d.items()) + '}'

    def state(self):
        return json.dumps({'records': dict(quiet(self.records)), 'cells': dict(quiet(self.cells)), 'next_ref': self.next_ref, 'lua': self.lua,
                           'grass': self.grass, 'scattered': sorted(self.scattered), 'town_parts': self.town_parts,
                           'rolls': getattr(self, 'rolls', None) or {}, 'places': getattr(self, 'places', None) or {},
                'scenes': getattr(self, 'scenes', None) or {}})

    def meta(self):
        """What a state holds beside its records, places and grass."""
        return {'next_ref': self.next_ref, 'lua': self.lua, 'scattered': sorted(self.scattered), 'town_parts': self.town_parts,
                'rolls': getattr(self, 'rolls', None) or {}, 'places': getattr(self, 'places', None) or {},
                'scenes': getattr(self, 'scenes', None) or {}}

    def snapshot(self, prev=None):
        """The state in parts (Snap), sharing the parts that didn't change with prev (the last one by default)."""
        prev = prev if prev is not None else self.__dict__.get('last_state')
        prev = prev if isinstance(prev, Snap) else None
        return Snap.of(None, None, self.grass or {}, self.meta(), prev, self.part_texts('records'), self.part_texts('cells'))

    def restore(self, state, cur=None):
        """Put the project back as a state was (a Snap, or a state() text). cur: a Snap of the project as it is now, so
        the parts the same in both are kept as they are, not read again."""
        if not isinstance(state, Snap):
            d = json.loads(state)
            self.records, self.cells, self.next_ref = d['records'], d['cells'], d['next_ref']
            self.lua = d.get('lua', [])
            self.grass = d.get('grass', {})
            self.scattered = set(d.get('scattered') or [])
            self.town_parts = d.get('town_parts') or {}
            self.rolls = d.get('rolls') or {}
            self.places = d.get('places') or {}
            self.scenes = d.get('scenes') or {}
            return
        cur = cur if isinstance(cur, Snap) else None

        def back(parts, now, live):
            if now is None:
                return {k: json.loads(s) for k, s in parts.items()}
            return {k: live[k] if k in live and (now.get(k) is s or now.get(k) == s) else json.loads(s) for k, s in parts.items()}
        self.records = back(state.r, cur and cur.r, self.records)
        self.cells = back(state.c, cur and cur.c, self.cells)
        self.grass = back(state.g, cur and cur.g, self.grass or {})
        m = json.loads(state.m)
        self.next_ref, self.lua = m['next_ref'], m.get('lua', [])
        self.scattered = set(m.get('scattered') or [])
        self.town_parts = m.get('town_parts') or {}
        self.rolls = m.get('rolls') or {}
        self.places = m.get('places') or {}
        self.scenes = m.get('scenes') or {}

    def cell_bytes_of(self, key, c, masters, text=None):
        """cell_bytes, kept for each place by its JSON text: a place that didn't change isn't encoded again. Every change
        encoded every place twice (to sync, then to write), 2 s and more a change on a 32 MB mod (2026-11-02 audit)."""
        text = text if text is not None else json.dumps(c)
        memo = self.__dict__.setdefault('_cellbin', {})
        sig = (tuple(masters), self.plugin.lower(), bool(self.source))
        got = memo.get(key)
        if got is not None and got[1] == sig and (got[0] is text or got[0] == text):
            return got[2]
        b = self.cell_bytes(c, masters)
        if len(memo) > 2 * len(self.cells) + 100:
            for k in [k for k in memo if k not in self.cells]:
                del memo[k]
        memo[key] = (text, sig, b)
        return b

    # ----- Lua scripts (OpenMW): files next to the plugin, listed in a .omwscripts file -----
    def lua_allowed(self):
        """Lua scripts (and their .omwscripts list) belong to OpenMW's own plugin format. A mod that is a plain
        .esp (one opened from an existing file, say) keeps its scripts in the project, but they are not
        written out: the Scripts page and Get ready to share say so."""
        return os.path.splitext(self.plugin)[1].lower() not in ('.esp', '.esm')

    def lua_slug(self):
        return re.sub(r'[^a-z0-9_]+', '_', os.path.splitext(self.plugin)[0].lower()).strip('_') or 'mymod'

    def lua_omwscripts(self):
        return os.path.splitext(self.plugin)[0] + '.omwscripts'

    def lua_path(self, s):
        return 'scripts/%s/%s.lua' % (self.lua_slug(), s['name'])

    def lua_outputs(self):
        """{relative path: text} of every file the Lua scripts need, including the .omwscripts list."""
        if not (self.lua or getattr(self, 'scenes', None)) or not self.lua_allowed():
            return {}
        out, lines, attach = {}, [], {}
        import myeffects
        for s in self.lua:
            path = self.lua_path(s)
            if s.get('name') == myeffects.ACTOR:
                # (a mod made by an older Workshop: its effects' actor script as this one writes it, kept the same)
                now = myeffects.actor_now(self.lua)
                if now and now != s.get('text'):
                    s['text'] = now
                # (written as the one actor script every Workshop mod shares, with this mod's table beside it)
                shared = myeffects.shared_outputs(self.lua, self.lua_slug())
                if shared:
                    out.update(shared)
                    lines += myeffects.shared_lines()
                    continue
            out[path] = myeffects.own_events((s.get('text') or '').lstrip('\ufeff'), self.lua_slug())
            ids = [i.strip().lower() for i in s.get('attach') or [] if i.strip()]
            if ids:
                lines.append('CUSTOM: ' + path)
                for i in ids:
                    attach.setdefault(i, []).append(path)
            else:
                lines.append('%s: %s' % (s.get('kind') or 'GLOBAL', path))
        if attach:
            # a small global script that gives the chosen objects their scripts when they come into play
            helper = 'scripts/%s/_attach.lua' % self.lua_slug()
            table = ',\n'.join('  [%s] = {%s}' % (json.dumps(k), ', '.join(json.dumps(p) for p in v)) for k, v in sorted(attach.items()))
            out[helper] = ('-- Made by Morrowind Workshop: puts your scripts on the objects you chose.\n'
                           'local scripts = {\n%s\n}\n\nlocal function give(obj)\n  local list = scripts[obj.recordId]\n'
                           '  if not list then return end\n  for _, path in ipairs(list) do\n'
                           '    if not obj:hasScript(path) then obj:addScript(path) end\n  end\nend\n\n'
                           'return {\n  engineHandlers = {\n    onObjectActive = give,\n    onActorActive = give,\n'
                           '    onItemActive = give,\n  },\n}\n' % table)
            lines.insert(0, 'GLOBAL: ' + helper)
        if getattr(self, 'scenes', None):
            # the scene player and the mod's scenes (scenes.py; sent by other programs: bridge.py)
            import scenes
            files, more = scenes.outputs(self.lua_slug(), self.scenes)
            out.update(files)
            lines += more
        out[self.lua_omwscripts()] = '# Made by Morrowind Workshop for %s\n' % self.plugin + '\n'.join(lines) + '\n'
        return out

    def write_lua(self, data_dir):
        """Write the Lua files into the data folder (only what changed), and clear ones no longer used."""
        import myeffects
        outs = self.lua_outputs()
        for rel, text in outs.items():
            full = os.path.join(data_dir, *rel.split('/'))
            try:
                with open(full, encoding='utf-8', newline='') as f:
                    if f.read() == text:
                        continue
            except OSError:
                pass
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, 'w', encoding='utf-8', newline='\n') as f:
                f.write(text)
        for rel in self.lua_files:
            # (the shared effects script stays: other mods in the folder may list it)
            if rel not in outs and not rel.startswith((myeffects.SHARED_DIR + '/effects_actor_', myeffects.SHARED_DIR + '/effects_watch_',
                                                           myeffects.SHARED_DIR + '/effects_listen_')):
                try:
                    os.remove(os.path.join(data_dir, *rel.split('/')))
                except OSError:
                    pass
        if sorted(outs) != sorted(self.lua_files):
            self.lua_files = sorted(outs)
            if not getattr(self, '_test_build', False):
                self.save(force=None if self.unsaved_since else 'through')     # (part of a Save: written, as the plugin is)

    def note(self, text, diff=None):
        nid = max([e.get('id', 0) for e in self.log] + [0]) + 1
        e = {'id': nid, 't': time.strftime('%Y-%m-%d %H:%M'), 'text': text}
        if diff:
            e['diff'] = diff
        self.log.append(e)
        return e

    # ----- records -----
    def set_record(self, tag, key, flags, data, created=False):
        k = tag + '|' + key
        prev = self.records.get(k)
        self.records[k] = {'tag': tag, 'key': key, 'flags': flags, 'data': b64(data),
                           'created': created or bool(prev and prev.get('created'))}

    def remove_record(self, tag, key):
        return self.records.pop(tag + '|' + key, None)

    def change_count(self):
        n = len(self.records)
        for c in quiet_values(self.cells):         # (asked twice a second by the window: marks nothing)
            n += len(c['refs'])
        # each script, and each cell with groundcover, counts as one change
        n += len(getattr(self, 'lua', None) or [])
        n += sum(1 for v in (getattr(self, 'grass', None) or {}).values() if v)
        return n

    # ----- cells -----
    def cell(self, key, header, flags):
        c = self.cells.get(key)
        if c is None:
            c = self.cells[key] = {'flags': flags, 'header': [[t, b64(d)] for t, d in header], 'refs': {}}
        return c

    def new_ref_key(self):
        want = getattr(WANT_REF, 'n', None)
        if want is not None:
            # (a linked program's own number, from its block: bridge.py; used once, next_ref left as it is)
            WANT_REF.n = None
            return '%s|%d' % (self.plugin.lower(), want)
        k = '%s|%d' % (self.plugin.lower(), self.next_ref)
        if LEDGER:
            st = LEDGER.get(threading.get_ident())
            if st:
                # (into the place being made, as runs of numbers: [[first, last], ...])
                rs = st[-1].setdefault('refs', [])
                if rs and rs[-1][1] == self.next_ref - 1:
                    rs[-1][1] = self.next_ref
                else:
                    rs.append([self.next_ref, self.next_ref])
        self.next_ref += 1
        return k

    # ----- compiling -----
    def cell_bytes(self, c, masters):
        """Build CELL record data. masters: list of lowercase master names. Each object's bytes are kept by what it
        holds, so an unchanged one isn't encoded again: every change and every write of the mod encoded all of it,
        seconds on a big mod, hundreds of times in a town (2026-11-02)."""
        memo = self.__dict__.setdefault('_chunks', {})
        if len(memo) > 600000:
            memo.clear()
        out = [join_subs([(t, unb64(d)) for t, d in c['header']])]

        def chunk(r):
            origin = r['origin']
            if origin == self.plugin.lower():
                upper = 0
            elif origin in masters:
                upper = masters.index(origin) + 1
            else:
                # a change to an object of a file that is not in the load order any more (a mod merged into
                # this one and switched off, say): nothing to write it against; Health check lists these
                return None
            frmr = (upper << 24) | (r['idx'] & 0xFFFFFF)
            key = (frmr, bool(r.get('deleted')), tuple(d for _t, d in r['subs']), tuple(t for t, _d in r['subs']),
                   tuple(d for _t, d in r['mvrf']) if r.get('mvrf') else None)
            b = memo.get(key)
            if b is None:
                b = memo[key] = encode(r, frmr)
            return b

        def encode(r, frmr):
            subs = [(t, unb64(d)) for t, d in r['subs']]
            if r.get('deleted') and not any(t == 'DELE' for t, _d in subs):
                subs = [(t, d) for t, d in subs if t == 'NAME'] + [('DELE', b'\0\0\0\0')]
            b = sub('FRMR', struct.pack('<I', frmr)) + join_subs(subs)
            if r.get('mvrf'):
                # an object moved to this cell from another (outdoors): the marker the file had stays with it
                b = join_subs([(t, unb64(d)) for t, d in r['mvrf']]) + b
            return b

        refs = sorted(c['refs'].values(), key=lambda r: (r['origin'] == self.plugin.lower(), r['idx']))
        if self.source:
            # a plugin opened as the mod, written the Construction Set's way: the objects it keeps track of
            # (doors, people: "persistent", read before NAM0) first, then NAM0 with the count of the rest and
            # the rest; no NAM0 when there is no rest. Anything placed here counts among the rest.
            pers = [b for b in (chunk(r) for r in refs if r.get('pers')) if b is not None]
            rest = [b for b in (chunk(r) for r in refs if not r.get('pers')) if b is not None]
            out += pers
            if rest:
                out.append(sub('NAM0', struct.pack('<I', len(rest))))
                out += rest
            return b''.join(out)
        new_refs = sum(1 for k in c['refs'] if k.startswith(self.plugin.lower() + '|'))
        out.append(sub('NAM0', struct.pack('<I', new_refs)))
        out += [b for b in (chunk(r) for r in refs) if b is not None]
        return b''.join(out)

    def _emit_order(self, recs):
        """The records as they go into the file. A mod made here: game settings first, then by type and id,
        dialogue topics (each with its lines) last. A plugin opened as the mod: in the order the file had
        them (new records at the end), each topic's lines right after it."""
        if not self.source:
            out = [r for r in sorted(recs, key=lambda r: (r['tag'] != 'GMST', r['tag'], r['key'])) if r['tag'] not in ('DIAL', 'INFO')]
            for d in sorted((r for r in recs if r['tag'] == 'DIAL'), key=lambda r: r['key']):
                out.append(d)
                out += _chain_order([r for r in recs if r['tag'] == 'INFO' and r['key'].split('|', 1)[0] == d['key']])
            return out
        # (the order is kept apart from the records: Undo and Redo put records back in another order)
        by_key = {r['tag'] + '|' + r['key']: r for r in recs}
        first = [by_key[k] for k in self.order if k in by_key]
        seen = set(self.order)
        recs = first + [r for k, r in by_key.items() if k not in seen]
        infos = {}
        for r in recs:
            if r['tag'] == 'INFO':
                infos.setdefault(r['key'].split('|', 1)[0], []).append(r)
        out = []
        for r in recs:
            if r['tag'] == 'INFO':
                continue
            out.append(r)
            if r['tag'] == 'DIAL':
                out += _chain_order(infos.pop(r['key'], []))
        return out

    def build(self, masters_with_sizes, out_path, texts=None):
        """Write the .omwaddon. masters_with_sizes: [(name, size)] in load order. texts: the places' JSON texts, if made."""
        masters = [m.lower() for m, _s in masters_with_sizes]
        body = []
        count = 0
        def emit(r):
            data = unb64(r['data'])
            if r['tag'] == 'LAND':
                data = land_in_order(data)
            body.append(r['tag'].encode('ascii') + struct.pack('<III', len(data), 0, r['flags']) + data)

        cells = [(key, c) for key, c in list(quiet(self.cells)) if c['refs'] or c.get('props')]
        if self.source and not self.records and not cells:
            # a plugin opened as the mod, with nothing in it (its opening was undone): the file is left as it
            # is rather than written over with an empty plugin; Redo puts everything back
            return 0

        def emit_cell(key, c):
            data = self.cell_bytes_of(key, c, masters, texts.get(key) if texts else None)
            body.append(b'CELL' + struct.pack('<III', len(data), 0, c.get('flags', 0)) + data)

        recs = self._emit_order(list(quiet_values(self.records)))
        if self.source:
            # a plugin opened as the mod: records and places in the order the file had them (places sit
            # among the records there), whatever is new at the end
            at = {k: n for n, k in enumerate(self.order)}
            items = [(at.get(r['tag'] + '|' + r['key'], len(at) + n), 0, n, r) for n, r in enumerate(recs)]
            items += [(at.get('CELL|' + k, len(at) + len(recs) + n), 1, n, (k, c)) for n, (k, c) in enumerate(cells)]
            # (a topic's lines stay right after it: they take the topic's position)
            last = None
            fixed = []
            for pos, kind, n, x in items:
                if kind == 0 and x['tag'] == 'INFO' and last is not None:
                    pos = last
                elif kind == 0 and x['tag'] == 'DIAL':
                    last = pos
                fixed.append((pos, kind, n, x))
            for _pos, kind, _n, x in sorted(fixed, key=lambda it: (it[0], it[1], it[2])):
                if kind == 0:
                    emit(x)
                else:
                    emit_cell(*x)
                count += 1
        else:
            for r in recs:
                emit(r)
                count += 1
            for key, c in cells:
                emit_cell(key, c)
                count += 1
        hedr = struct.pack('<fI', self.tes3_version or 1.3, 0) + self.author.encode(ENC, 'replace')[:31].ljust(32, b'\0') + \
            self.description.encode(ENC, 'replace')[:255].ljust(256, b'\0') + struct.pack('<I', count)
        if self.source and self.hedr_raw:
            # the file's own header bytes (the Construction Set leaves old text after the terminators),
            # the author and description put in only where they were changed here
            raw = bytearray(unb64(self.hedr_raw))
            if len(raw) >= 300:
                if zstr(raw[8:40]) != self.author:
                    raw[8:40] = hedr[8:40]
                if zstr(raw[40:296]) != self.description:
                    raw[40:296] = hedr[40:296]
                struct.pack_into('<I', raw, 296, count)
                hedr = bytes(raw)
        head = [sub('HEDR', hedr)]
        for name, size in masters_with_sizes:
            head.append(sub('MAST', zs(name)))
            head.append(sub('DATA', struct.pack('<Q', size)))
        head = b''.join(head)
        blob = b'TES3' + struct.pack('<III', len(head), 0, 0) + head + b''.join(body)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        try:
            self.write_lua(os.path.dirname(out_path))
        except OSError:
            pass                                  # (a script file in use: written next time)
        if self.source and not getattr(self, '_test_build', False):
            try:
                with open(out_path, 'rb') as f:
                    same = f.read() == blob
            except OSError:
                same = False
            if same:
                self.pending_write = None
                return count                      # (nothing changed in the file: no write, no backup)
            try:
                import backups
                backups.backup_plugin(self, out_path)     # (a copy of the file as it was, every few minutes)
            except Exception as e:
                print('plugin backup failed:', e)
        tmp = out_path + '.tmp'
        with open(tmp, 'wb') as f:
            f.write(blob)
        try:
            os.replace(tmp, out_path)
            self.pending_write = None
        except OSError:
            # OpenMW keeps the plugin open while the game runs ("access is denied" / "in use").
            # Finish the write when it lets go.
            self.pending_write = (tmp, out_path)
            _start_retry(self)
        return count


class Snap:
    """A project's state in parts: each record, place and cell of grass as its own JSON text, the rest in one. Undo keeps
    one a step, and a part that didn't change is the same string as in the step before, so a step costs what it changed.
    The whole mod's text a step (30 MB on a big mod: the 300 MB cap was reached in ten steps) and a whole read of it to
    find what a change did made every move, Undo and brush stroke take 2-5 s there (2026-11-02 audit)."""
    __slots__ = ('r', 'c', 'g', 'm', 'size')

    def __init__(self, r, c, g, m, size):
        self.r, self.c, self.g, self.m, self.size = r, c, g, m, size     # (size: the bytes of the parts new in it)

    @staticmethod
    def of(records, cells, grass, meta, prev=None, rtexts=None, ctexts=None):
        """rtexts, ctexts: the records' and places' texts already made (Project.part_texts), used as they are."""
        size = [0]

        def made(texts, old):
            out = {}
            for k, s in texts.items():
                o = old.get(k) if old else None
                if o is not None and (o is s or o == s):
                    s = o
                else:
                    size[0] += len(s)
                out[k] = s
            return out

        def parts(d, old):
            out = {}
            for k, v in d.items():
                s = json.dumps(v)
                o = old.get(k) if old else None
                if o is not None and o == s:
                    s = o
                else:
                    size[0] += len(s)
                out[k] = s
            return out
        m = json.dumps(meta)
        if prev is not None and prev.m == m:
            m = prev.m
        else:
            size[0] += len(m)
        return Snap(made(rtexts, prev and prev.r) if rtexts is not None else parts(records, prev and prev.r),
                    made(ctexts, prev and prev.c) if ctexts is not None else parts(cells, prev and prev.c),
                    parts(grass, prev and prev.g), m, size[0])

    @staticmethod
    def from_text(s):
        d = json.loads(s)
        return Snap.of(d['records'], d['cells'], d.get('grass') or {}, {'next_ref': d['next_ref'], 'lua': d.get('lua', []),
                       'scattered': d.get('scattered') or [], 'town_parts': d.get('town_parts') or {},
                       'rolls': d.get('rolls') or {}, 'places': d.get('places') or {},
                       'scenes': d.get('scenes') or {}})

    def text(self):
        """The whole state as Project.state() writes it."""
        def obj(parts):
            return '{' + ', '.join('%s: %s' % (json.dumps(k), v) for k, v in parts.items()) + '}'
        m = json.loads(self.m)
        return '{"records": %s, "cells": %s, "next_ref": %s, "lua": %s, "grass": %s, "scattered": %s, "town_parts": %s, "rolls": %s, "places": %s, "scenes": %s}' % (
            obj(self.r), obj(self.c), json.dumps(m['next_ref']), json.dumps(m.get('lua', [])), obj(self.g),
            json.dumps(m.get('scattered') or []), json.dumps(m.get('town_parts') or {}), json.dumps(m.get('rolls') or {}),
            json.dumps(m.get('places') or {}), json.dumps(m.get('scenes') or {}))


_AS_SNAP = {}       # (a state text made into a Snap: the last one, by its text)


def as_snap(s):
    if isinstance(s, Snap):
        return s
    got = _AS_SNAP.get(s)
    if got is None:
        got = Snap.from_text(s)
        _AS_SNAP.clear()
        _AS_SNAP[s] = got
    return got


def state_text(s):
    """A state (Snap or text) as text, for what reads it whole (building together, the live link)."""
    return s.text() if isinstance(s, Snap) else s


def state_diff(before, after):
    """What changed between two project states (Snaps, or state() texts), per record and per placed object,
    as [before, after] pairs, so one change can be taken back on its own later."""
    b, a = as_snap(before), as_snap(after)
    recs = {}
    for k in set(b.r) | set(a.r):
        x, y = b.r.get(k), a.r.get(k)
        if x is y or x == y:
            continue
        x, y = json.loads(x) if x is not None else None, json.loads(y) if y is not None else None
        if x != y:
            recs[k] = [x, y]
    cells = {}
    for ck in set(b.c) | set(a.c):
        x, y = b.c.get(ck), a.c.get(ck)
        if x is y or x == y:
            continue
        bc, ac = json.loads(x) if x is not None else {}, json.loads(y) if y is not None else {}
        br, ar = bc.get('refs', {}), ac.get('refs', {})
        refs = {rk: [br.get(rk), ar.get(rk)] for rk in set(br) | set(ar) if br.get(rk) != ar.get(rk)}
        if refs:
            meta = {'flags': (ac or bc).get('flags', 0), 'header': (ac or bc).get('header', [])}
            if ck not in b.c:
                meta['new'] = True                  # this change made the place (or first touched it)
            if (ac or bc).get('plan'):
                meta['plan'] = (ac or bc)['plan']
            if (ac or bc).get('props'):             # (the place's own settings were changed: kept without objects)
                meta['props'] = (ac or bc)['props']
            cells[ck] = {'meta': meta, 'refs': refs}
    if not recs and not cells:
        return None
    return {'r': recs, 'c': cells}


def _start_retry(project):
    if getattr(project, '_retrying', False):
        return
    project._retrying = True

    def loop():
        while project.pending_write:
            time.sleep(2)
            pw = project.pending_write
            if not pw:
                break
            try:
                os.replace(*pw)
                if project.pending_write == pw:
                    project.pending_write = None
            except FileNotFoundError:
                project.pending_write = None
            except OSError:
                pass
        project._retrying = False

    import threading
    threading.Thread(target=loop, daemon=True).start()
