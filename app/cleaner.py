"""Cleaning another plugin: taking out what it repeats word for word from the files loaded before it.

Two kinds of leftover, the ones the old editor leaves in a plugin whenever something was only looked at:
- identical copies ("dirty edits"): a record exactly as an earlier file has it. Loaded later, it silently undoes
  what any plugin between the two changed.
- empty place copies ("junk cells"): a place (CELL) with none of its objects, whose own settings (name, region,
  light, water, map colour) are the earlier file's exactly. Nothing in it; it only stops other mods' changes to
  the place's settings.

Records are taken out whole, in the file's own bytes: nothing inside a kept record is rewritten, so nothing this
reader doesn't understand (moved objects, counts) can be lost. Objects inside a place are never touched.

The file is changed where it is, as tools for this have always done, after a copy of the original is put in the
Workshop's backups (Restore puts it back). The game's own masters are refused: their copies are normal."""
import os
import shutil
import struct
import time

import esm

OFFICIAL = ('morrowind.esm', 'tribunal.esm', 'bloodmoon.esm')


def _backup_dir():
    from project import APP_DIR
    return os.path.join(APP_DIR, 'backups', 'cleaned')


def _pidx(db, name):
    for i, p in enumerate(db.plugins):
        if p['name'].lower() == (name or '').lower() and not p.get('lua_only') and i != db.proj_pidx:
            if db.files[i] is None:
                raise ValueError('%s is in your load order but its file is not in any data folder.' % p['name'])
            return i
    raise ValueError('%s is not in your load order.' % name)


def _earlier(db, ri):
    """The version of record ri loaded just before it, leaving out the mod being edited (it loads last)."""
    lst = db.versions(ri)
    if ri not in lst:
        return None
    for v in reversed(lst[:lst.index(ri)]):
        if db.recs[v][3] != db.proj_pidx:
            return v
    return None


def _raw(db, v):
    r = db.recs[v]
    tag, flags, data = db.files[r[3]].record_at(r[4])
    return flags, bytes(data)


def _cell_header(data):
    """A place's own settings: its subrecords before the first object (or moved-object marker)."""
    out = []
    for t, d in esm.iter_subrecords(data):
        if t in ('FRMR', 'MVRF'):
            return out, True
        if t != 'NAM0':                   # (the count of its objects, not a setting)
            out.append((t, bytes(d)))
    return out, False


def plan(db, name):
    """What cleaning `name` would take out: {'identical': [...], 'junk': [...], 'drop': set of offsets}."""
    pidx = _pidx(db, name)
    if db.plugins[pidx]['name'].lower() in OFFICIAL:
        raise ValueError("%s is one of the game's own files: its copies are normal, and it is never cleaned."
                         % db.plugins[pidx]['name'])
    identical, junk, drop = [], [], set()
    for ri, r in enumerate(db.recs):
        if r[3] != pidx or r[0] == 'TES3':
            continue
        prev = _earlier(db, ri)
        if prev is None:
            continue                       # (new in this file: nothing to repeat)
        flags, data = _raw(db, ri)
        pflags, pdata = _raw(db, prev)
        label = {'kind': r[0], 'rec': r[1] or r[2] or r[7], 'same_as': db.plugins[db.recs[prev][3]]['name']}
        if data == pdata and flags == pflags:
            identical.append(label)
            drop.add(r[4])
        elif r[0] == 'CELL' and not flags & 0x20:
            hdr, has_objects = _cell_header(data)
            phdr, _ = _cell_header(pdata)
            if not has_objects and hdr == phdr:
                junk.append(label)
                drop.add(r[4])
    return {'plugin': db.plugins[pidx]['name'], 'path': db.plugins[pidx].get('path'), 'identical': identical,
            'junk': junk, 'drop': drop}


def summary(db, name):
    p = plan(db, name)
    kinds = {}
    for x in p['identical']:
        kinds[x['kind']] = kinds.get(x['kind'], 0) + 1
    return {'plugin': p['plugin'], 'identical': len(p['identical']), 'junk': len(p['junk']),
            'kinds': sorted(kinds.items(), key=lambda kv: -kv[1]), 'examples': (p['identical'] + p['junk'])[:12],
            'backups': backups(p['plugin'])}


def _cleaned_bytes(pf, drop):
    """The plugin's bytes without the records at the offsets in `drop`; the header's record count put right."""
    mm = pf.mm
    hsize = struct.unpack_from('<I', mm, 4)[0]
    header = bytearray(mm[:16 + hsize])
    body, kept, pos, end = [], 0, 16 + hsize, len(mm)
    while pos + 16 <= end:
        size = struct.unpack_from('<I', mm, pos + 4)[0]
        if pos not in drop:
            body.append(mm[pos:pos + 16 + size])
            kept += 1
        pos += 16 + size
    # (HEDR: version, flags, author 32, description 256, then the number of records)
    p, hend = 16, 16 + hsize
    while p + 8 <= hend:
        t, n = bytes(header[p:p + 4]), struct.unpack_from('<I', header, p + 4)[0]
        if t == b'HEDR' and n >= 300:
            struct.pack_into('<I', header, p + 8 + 296, kept)
            break
        p += 8 + n
    return bytes(header) + b''.join(body), kept


def clean(db, name):
    """Cleans `name` where it is: a backup first, then the file without its identical copies and empty place copies.
    The caller reloads the game data afterwards (the file it read is closed here)."""
    p = plan(db, name)
    if not p['drop']:
        return {'plugin': p['plugin'], 'removed': 0}
    pidx = _pidx(db, name)
    path = p['path'] or db.files[pidx].path
    data, kept = _cleaned_bytes(db.files[pidx], p['drop'])
    os.makedirs(_backup_dir(), exist_ok=True)
    stamp = time.strftime('%Y%m%d-%H%M%S')
    backup = os.path.join(_backup_dir(), '%s.%s' % (p['plugin'], stamp))
    shutil.copy2(path, backup)
    tmp = path + '.workshop-cleaning'
    with open(tmp, 'wb') as f:
        f.write(data)
    _let_go(db, pidx)
    try:
        _retry(lambda: os.replace(tmp, path))
    except OSError as e:
        os.remove(tmp)
        os.remove(backup)                 # (nothing changed: no copy of it to restore)
        raise ValueError('%s could not be replaced (%s). Close OpenMW or anything else that has it open, then try '
                         'again; nothing was changed.' % (p['plugin'], e.strerror or e))
    return {'plugin': p['plugin'], 'removed': len(p['drop']), 'identical': len(p['identical']), 'junk': len(p['junk']),
            'kept': kept, 'backup': backup}


def _let_go(db, pidx):
    """Nothing of the Workshop's own holds the file open: its reader here, and the learning processes, which read every
    plugin (Windows won't replace a file that is open; they start again when the game is read again)."""
    db.files[pidx].close()
    db.cleaner_let_go = True              # (the caller reads the game again: workshop.py)
    import background
    background.stop_all()


def _retry(do, tries=10):
    for n in range(tries):
        try:
            return do()
        except PermissionError:
            if n == tries - 1:
                raise
            time.sleep(0.3)                # (a process just stopped lets go of its files a moment later)


def backups(name):
    d, low = _backup_dir(), (name or '').lower()
    if not os.path.isdir(d):
        return []
    out = [f for f in os.listdir(d) if f.lower().startswith(low + '.')]
    return [{'file': f, 'when': f[len(name) + 1:]} for f in sorted(out, reverse=True)]


def restore(db, name, file):
    """Puts a backup made before cleaning back in place of the plugin."""
    pidx = _pidx(db, name)
    src = os.path.join(_backup_dir(), os.path.basename(file))
    if not os.path.isfile(src) or not os.path.basename(file).lower().startswith(name.lower() + '.'):
        raise ValueError('That backup is not there any more.')
    path = db.plugins[pidx].get('path') or db.files[pidx].path
    _let_go(db, pidx)
    try:
        _retry(lambda: shutil.copy2(src, path))
    except OSError as e:
        raise ValueError('%s could not be put back (%s). Close OpenMW or anything else that has it open, then try '
                         'again.' % (db.plugins[pidx]['name'], e.strerror or e))
    return {'plugin': db.plugins[pidx]['name'], 'restored': file}
