"""Which game a mod is made for, and what in it the other one can't take.

A .esp (or .esm) is the original game's own format: players of the original Morrowind can load it, so what only OpenMW
reads is named. An .omwaddon is OpenMW's own: the original game can't load it at all, which is said once.

What the original Morrowind can't take (OpenMW reads it all):
- a master that is an .omwaddon or .omwgame;
- models that aren't .nif;
- pictures that aren't .dds, .tga or .bmp (icons, birthsign and magic effect pictures, land textures);
- sounds and voices that aren't .wav or .mp3;
- IDs longer than 31 characters, and names longer than 31 (the original game cuts them short).
Lua scripts are said elsewhere (release.py): an .esp never holds them."""
import os

from esm import iter_subrecords, zstr

PICTURE_TAGS = {'ITEX', 'PTEX', 'TNAM', 'ICON'}
OK_PICTURES = ('.dds', '.tga', '.bmp')
OK_SOUNDS = ('.wav', '.mp3')
NO_ID_LIMIT = {'CELL', 'INFO', 'LAND', 'PGRD', 'DIAL', 'TES3', 'SKIL', 'MGEF', 'GMST'}
NAMED = {'ACTI', 'ALCH', 'APPA', 'ARMO', 'BOOK', 'CLOT', 'CONT', 'CREA', 'DOOR', 'INGR', 'LIGH', 'LOCK', 'MISC',
         'NPC_', 'PROB', 'REPA', 'WEAP', 'SPEL', 'ENCH'}


def _ext(p):
    return os.path.splitext((p or '').lower().replace('\\', '/'))[1]


def check(db, masters):
    """The Get ready to share row for the mod's own format: {'id': 'target', ...}."""
    p = db.project
    ext = os.path.splitext(p.plugin)[1].lower()
    if ext not in ('.esp', '.esm'):
        return {'id': 'target', 'sev': 'ok', 'title': 'Made for OpenMW (%s)' % ext,
                'detail': 'OpenMW\'s own format: players of the original Morrowind can\'t load it. To make one for both, '
                          'File → Save as… a .esp; this check then names what only OpenMW can use.', 'items': []}
    items = []
    for m in masters:
        if _ext(m).startswith('.omw'):
            items.append({'label': 'Needs %s, an OpenMW file: the original game can\'t load it' % m})
    pidx = db.proj_pidx
    f = db.files[pidx]
    for r in db.recs:
        if r[3] != pidx or r[0] == 'TES3':
            continue
        try:
            _t, _fl, data = f.record_at(r[4])
        except Exception:
            continue
        what = '%s %s' % (r[0], r[1] or r[2])
        for st, sd in iter_subrecords(bytes(data)):
            if st == 'NAME' and r[0] not in NO_ID_LIMIT and len(zstr(sd)) > 31:
                items.append({'label': '%s: its ID is %d characters; the original game takes 31' % (what, len(zstr(sd)))})
            elif st == 'FNAM' and r[0] in NAMED and len(zstr(sd)) > 31:
                items.append({'label': '%s: its name "%s" is %d characters; the original game shows 31' % (what, zstr(sd), len(zstr(sd)))})
            elif st == 'MODL' and zstr(sd) and _ext(zstr(sd)) != '.nif':
                items.append({'label': '%s: model %s (the original game reads .nif only)' % (what, zstr(sd))})
            elif st in PICTURE_TAGS and zstr(sd) and _ext(zstr(sd)) not in OK_PICTURES and r[0] not in ('BOOK', 'CELL'):
                items.append({'label': '%s: picture %s (the original game reads .dds, .tga and .bmp)' % (what, zstr(sd))})
            elif ((r[0] == 'SOUN' and st == 'FNAM') or (r[0] == 'INFO' and st == 'SNAM')) and zstr(sd) and _ext(zstr(sd)) not in OK_SOUNDS:
                items.append({'label': '%s: sound %s (the original game plays .wav and .mp3)' % (what, zstr(sd))})
        if len(items) > 200:
            break
    if items:
        return {'id': 'target', 'sev': 'warning',
                'title': '%d thing%s the original Morrowind can\'t use' % (len(items), '' if len(items) == 1 else 's'),
                'detail': '%s is a .esp, the original game\'s format, so players of the original Morrowind may load it. '
                          'These work in OpenMW only. If the mod is for OpenMW alone, an .omwaddon says so (File → Save as…).' % p.plugin,
                'items': items[:200]}
    return {'id': 'target', 'sev': 'ok', 'title': 'Works in the original Morrowind too',
            'detail': 'A .esp with no OpenMW-only files, formats or lengths in it.', 'items': []}
