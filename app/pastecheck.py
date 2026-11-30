"""Checking someone else's load order from text they pasted (openmw.cfg's content= and data= lines, or a list of plugin
names): what is out of order and an order to send back. Nothing of yours is read for writing or changed.

What can be known from the text alone: the game files' order, names given twice, patch folders listed before the mod
they patch (datafolders.patch_flags, by name), and the rules you have (yours and your mlox files). Where a plugin of the
same name is installed here, its masters are read from your copy; for the others they can't be known."""
import re

import datafolders
import loadorder
import loadsort

GAME = ['morrowind.esm', 'tribunal.esm', 'bloodmoon.esm']


def parse(text):
    """{'content': [...], 'data': [...]} from pasted text: content=/data= lines (quoted or not, any case), bare plugin
    names, and bare folder paths. Lines from a chat (bullets, numbers, ``` fences) are tidied first."""
    content, data = [], []
    for raw in (text or '').splitlines():
        line = raw.strip().strip('`').strip()
        line = re.sub(r'^(?:[-*•>]+|\d+[.)])\s+', '', line)
        if not line or line.startswith(('#', ';', '=')):
            continue
        key, _, val = line.partition('=')
        k = key.strip().lower()
        if _ and k in ('content', 'data', 'groundcover'):
            v = val.strip()
            if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
                v = v[1:-1].replace('&&', '&').replace('&"', '"')
            (content if k == 'content' else data if k == 'data' else []).append(v)
        elif line.lower().endswith(loadorder.EXTS) and '/' not in line and '\\' not in line:
            content.append(line)
        elif ('/' in line or '\\' in line) and not line.lower().endswith(loadorder.EXTS):
            data.append(line.strip('"'))
    return {'content': content, 'data': data}


def check(db, text):
    got = parse(text)
    content, data = got['content'], got['data']
    notes = []
    # (plugins installed here: their masters read from this PC's copy)
    here = {}
    try:
        info = loadorder.read(db)
        here = {r['name'].lower(): r for r in info['enabled'] + info['available'] if r.get('found')}
    except Exception:
        pass
    seen, plugins = set(), []
    for n in content:
        if n.lower() in seen:
            notes.append({'kind': 'twice', 'text': '%s is listed twice: the game uses the first.' % n})
            continue
        seen.add(n.lower())
        plugins.append(n)
    rows = {}
    for n in plugins:
        r = here.get(n.lower())
        rows[n.lower()] = {'name': n, 'found': True, 'masters': r['masters'] if r else [], 'known': bool(r)}
    # (the game's own files, whether installed here or not: each needs the one before)
    for g in GAME[1:]:
        if g in rows and not rows[g]['masters']:
            rows[g]['masters'] = [GAME[0]]
    problems = []
    for p in loadorder.problems(plugins, rows):
        if 'not installed' in p['text'] or 'switched off' in p['text']:
            p = dict(p, text=p['text'].replace('which is not installed', 'which isn\'t in the list')
                     .replace('which is switched off', 'which isn\'t in the list'))
        problems.append(p)
    sorted_ = loadsort.sort(plugins, rows) if plugins else {'sorted': [], 'moved': 0, 'notes': [], 'mlox_files': 0, 'rules': 0}
    flags = datafolders.patch_flags(data)
    data_sorted = datafolders.sort_folders(data, flags)
    return {
        'plugins': [{'name': n, 'known': rows[n.lower()]['known'], 'masters': rows[n.lower()]['masters']} for n in plugins],
        'unknown': sum(1 for n in plugins if not rows[n.lower()]['known']),
        'problems': problems, 'notes': notes + [{'kind': 'rule', 'text': t} for t in sorted_['notes']],
        'sorted': sorted_['sorted'], 'moved': sorted_['moved'], 'rules': sorted_['rules'], 'mlox_files': sorted_['mlox_files'],
        'data': [{'path': d, 'label': datafolders.label(d)} for d in data],
        'flags': [{'patch': data[f['patch']], 'mod': datafolders.mod_name(data[f['mod']]),
                   'text': '%s is a patch for %s but loads before it, so %s\'s files win and the patch does nothing.'
                           % (datafolders.label(data[f['patch']]), datafolders.mod_name(data[f['mod']]),
                              datafolders.mod_name(data[f['mod']]))} for f in flags],
        'data_sorted': data_sorted,
        'text': ('\n'.join('data="%s"' % d for d in data_sorted) + ('\n\n' if data_sorted and sorted_['sorted'] else '')
                 + '\n'.join('content=' + n for n in sorted_['sorted'])),
    }
