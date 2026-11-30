"""What the old editor did that the Workshop lacked, filled in (2026-11-30), checked through the server: a line's result
checked as that editor did; Shared By; a whole topic's lines taken out and deleted; the script checker's new rules;
References Persist; ownership for the whole selection; Find text; the game's own meshes and icons for the pickers;
the world tests; records as text and back; a spell copied to an enchantment; an outdoor cell's settings; armour's
body parts; Corpses Persist; the path grid's spacing; each plugin's dates and version.
python -I old_editor_gaps.py <port> <mod name>"""
import json, sys, time, urllib.request, urllib.parse
P, NAME = int(sys.argv[1]), sys.argv[2]
B = 'http://127.0.0.1:%d' % P
OP = urllib.request.build_opener(urllib.request.ProxyHandler({}))
RES = []


def call(path, body=None):
    h = {'Content-Type': 'application/json', 'X-Workshop-Window': 'w'}
    req = urllib.request.Request(B + path, data=None if body is None else json.dumps(body).encode(), headers=h, method='GET' if body is None else 'POST')
    try:
        with OP.open(req, timeout=600) as r:
            return r.status, json.loads(r.read() or b'null')
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b'null')
        except ValueError:
            return e.code, {}


def ok(name, cond, extra=''):
    RES.append(bool(cond)); print('%-58s %s %s' % (name, 'PASS' if cond else 'FAIL', '' if cond else str(extra)[:300]))


q = urllib.parse.quote
call('/api/project/new', {'name': NAME, 'ext': '.omwaddon'})
for _ in range(120):
    c, st = call('/api/status')
    if st.get('project') and st.get('state') == 'ready':
        break
    time.sleep(1)

# ---------- a line's result, as the old editor checked it
c, r = call('/api/dlg/result/check', {'text': 'Journal "A1_1_FindSpymaster" 10\nPlayer->AddItem "gold_001" 50', 'actor': 'caius cosades'})
ok('a good result has no errors', c == 200 and r.get('errors') == 0, r)
c, r = call('/api/dlg/result/check', {'text': 'short x\nif ( Journal "A1_1_FindSpymaster" 10 )\nendif', 'actor': ''})
texts = ' '.join(m['text'] for m in r.get('messages', []))
ok('no declarations in a result', 'declare variables' in texts, texts)
ok('no Journal in an if', "Don't use Journal in an if" in texts, texts)
ok('the result\'s own line numbers', any(m['line'] == 2 for m in r.get('messages', [])), r)

# ---------- the script checker's new rules
deep = 'begin t\n' + ''.join('if ( 1 == 1 )\n' for _ in range(10)) + ''.join('endif\n' for _ in range(10)) + 'end\n'
c, r = call('/api/script/check', {'id': 't', 'text': deep})
ok('more than 9 ifs inside each other refused', any('inside each other' in m['text'] for m in r.get('messages', [])), r)
c, r = call('/api/script/check', {'id': 't', 'text': 'begin t\nMessageBox "a" "1" "2" "3" "4" "5" "6" "7" "8" "9"\nend\n'})
ok('too many texts after MessageBox', any('Too many texts' in m['text'] for m in r.get('messages', [])), r)
c, r = call('/api/script/check', {'id': 't', 'text': 'begin t\nModRegion "Bitter Coast Region" 10 10 10 10 10 10 10 10 10 0\nend\n'})
ok('weather chances must make 100', any('add up to 90' in m['text'] for m in r.get('messages', [])), r)
c, r = call('/api/script/check', {'id': 't', 'text': 'begin t\nPlaySound "No Such Sound Here"\nPlaySound "Door Stone Open"\nend\n'})
ms = r.get('messages', [])
ok('sounds checked by ID', any(m['line'] == 2 and 'no sound' in m['text'] for m in ms) and not any(m['line'] == 3 for m in ms), ms)
c, r = call('/api/script/check', {'id': 't', 'text': 'begin t\nset caius cosades.nosuchvar to 1\nend\n'})
c, r = call('/api/script/check', {'id': 't', 'text': 'begin t\nif ( "caius cosades".nosuchvar == 1 )\nendif\nend\n'})
ok('someone.variable: the variable must be theirs', any('no variable' in m['text'] or 'has no script' in m['text'] for m in r.get('messages', [])), r)

# ---------- Shared By, Copy line, a whole topic
c, r = call('/api/dlg/sharedby', {'line': {'actor': '', 'race': 'Dark Elf', 'cls': '', 'faction': '', 'cell': 'Balmora', 'sex': 1, 'conds': []}})
ok('Shared By: Dunmer women in Balmora', c == 200 and r.get('total', 0) > 3 and all(p['kind'] == 'person' for p in r['people']), r.get('total'))
c, t = call('/api/dlg/topic?key=' + q('little secret'))
key = t.get('key') if c == 200 else None
if key:
    first = t['lines'][0]
    c, s = call('/api/dlg/line/save', {'topic': key, 'line': dict(first, inam=None, text='A copy of the first line.', rank=2, pcfaction='', pcrank=-1, sound='', mine=True), 'where': {'before': first['inam']}})
    ok('a copy of a line, above it', c == 200 and s['topic']['lines'][0]['text'] == 'A copy of the first line.', s)
    ok('its speaker rank kept', c == 200 and s['topic']['lines'][0]['rank'] == 2, s.get('topic', {}).get('lines', [{}])[0].get('rank'))
    c, b = call('/api/dlg/topic/bulk', {'topic': key, 'action': 'remove'})
    ok('my lines taken out of a topic', c == 200 and b['n'] == 1 and not any(l['mine'] for l in b['topic']['lines']), b)
    c, b = call('/api/dlg/topic/bulk', {'topic': key, 'action': 'delete'})
    ok('every line of a topic deleted in my mod', c == 200 and b['n'] >= 1, b)
    call('/api/undo', {})
else:
    ok('the topic "little secret"', False, t)

# ---------- References Persist, ownership for a selection
c, s = call('/api/search?q=barrel_01&types=CONT&limit=5')
ri = next((x['i'] for x in (s if isinstance(s, list) else s.get('rows', s.get('results', []))) if x['id'].lower() == 'barrel_01'), None)
if ri is not None:
    c, f = call('/api/record/flags', {'i': ri, 'persistent': True})
    c2, rec = call('/api/record?i=%d' % f.get('i', ri))
    ok('References Persist set on a record', c == 200 and rec.get('persistent') is True, rec.get('persistent'))
    call('/api/undo', {})
else:
    ok('a barrel to flag', False, s)
c, m = call('/api/cellmap?key=' + q('#-2,-9'))
conts = [x for x in m.get('refs', []) if x['type'] == 'CONT'][:3]
if len(conts) >= 2:
    c, r = call('/api/ref/props/many', {'refs': [{'cell': '#-2,-9', 'ref': x['k']} for x in conts], 'parts': ['own', 'lock'],
                                        'data': {'owner': 'arrille', 'faction': '', 'rank': 0, 'global': '', 'lock': 20, 'key': '', 'trap': ''}})
    ok('ownership and lock given to the whole selection', c == 200 and r.get('done') == len(conts), r)
    c, p = call('/api/ref/props?' + urllib.parse.urlencode({'cell': '#-2,-9', 'ref': conts[1]['k']}))
    ok('the second one belongs to Arrille, locked at 20', p.get('owner', '').lower() == 'arrille' and p.get('lock') == 20, p)
    call('/api/undo', {})
else:
    ok('containers in Seyda Neen', False, len(conts))

# ---------- Find text, the pickers
c, r = call('/api/findtext?q=' + q('Caius Cosades'))
kinds = {k['label']: k['n'] for k in r.get('kinds', [])}
ok('Find text in dialogue, results, scripts and books', set(kinds) == {'Dialogue', 'Results', 'Scripts', 'Books'} and kinds['Dialogue'] > 0, kinds)
c, r = call('/api/assets/files?prefix=meshes/&q=barrel')
ok("the game's meshes for the model picker", c == 200 and r['n'] > 0 and all(f['path'].endswith('.nif') and '\\' in f['path'] for f in r['files']), r.get('files', [])[:2])
c, r = call('/api/assets/files?prefix=icons/&q=ring')
ok("the game's icons for the icon picker", c == 200 and r['n'] > 0, r.get('n'))

# ---------- world tests of my mod
c, r = call('/api/worldtest?scope=mine')
ok('world tests of my mod', c == 200 and r.get('state') == 'done' and all(k in r.get('counts', {}) for k in ('doors', 'no_way_out', 'seams', 'models', 'topics', 'pathgrids', 'ids')), r)

# ---------- records as text and back
c, x = call('/api/textio/export', {'tag': 'MISC', 'mine': False})
lines = x.get('text', '').split('\r\n')
ok('records as text: a header, then one line each', c == 200 and lines[0].startswith('ID\t') and x['rows'] > 100, lines[:1])
head = lines[0].split('\t')
row = next((l for l in lines if l.lower().startswith('misc_com_bucket_01\t')), None)
if row and 'Value' in head:
    cells = row.split('\t')
    cells[head.index('Value')] = '777'
    text = '\r\n'.join([lines[0], '\t'.join(cells), 'no_such_thing_here\t1']) + '\r\n'
    c, d = call('/api/textio/import', {'tag': 'MISC', 'text': text, 'dry': True})
    ok('a dry read: one would change, one unknown', c == 200 and d['changed'] == 1 and d['unknown'] == ['no_such_thing_here'], d)
    c, d = call('/api/textio/import', {'tag': 'MISC', 'text': text})
    c2, it = call('/api/item?id=misc_com_bucket_01')
    val = next((f['value'] for f in it.get('fields', []) if f['label'] == 'Value'), None)
    ok('read back: the bucket is worth 777', c == 200 and float(val) == 777, val)
    call('/api/undo', {})
else:
    ok('the bucket in the table', False, head)

# ---------- a spell to an enchantment, armour's body parts, Corpses Persist
c, r = call('/api/item/toench', {'id': 'fireball', 'type': 2})
c2, e = call('/api/item?id=' + q(r.get('id', '')))
ok('a spell copied to an enchantment', c == 200 and e.get('tag') == 'ENCH' and e.get('effects'), r)
call('/api/undo', {})
c, a = call('/api/item?id=iron_cuirass')
if a.get('parts'):
    parts = a['parts'] + [{'part': 13, 'male': a['parts'][0]['male'], 'female': ''}]
    c, s = call('/api/item/save', {'id': 'iron_cuirass', 'data': dict(a, parts=parts)})
    ok("armour's body parts edited", c == 200 and len(s.get('parts', [])) == len(parts) and s['parts'][-1]['part'] == 13, s.get('parts'))
    call('/api/undo', {})
else:
    ok('the iron cuirass has parts', False, a)
c, n = call('/api/npc?id=arrille')
c, s = call('/api/npc/save', {'id': 'arrille', 'data': dict(n, persistent=True)})
c, n2 = call('/api/npc?id=arrille')
ok('Corpses Persist kept', n2.get('persistent') is True, n2.get('persistent'))
call('/api/undo', {})

# ---------- an outdoor cell's settings, the path grid's spacing
c, m = call('/api/place/settings', {'key': '#-2,-9', 'settings': {'no_sleep': True, 'map_colour': [200, 40, 30]}})
c, s = call('/api/place/settings?key=' + q('#-2,-9'))
ok('an outdoor cell: no sleeping, its own map colour', s.get('settings', {}).get('no_sleep') is True and s['settings'].get('map_colour') == [200, 40, 30], s.get('settings'))
call('/api/undo', {})
c, a = call('/api/paths', {'cell': '#-2,-9', 'spacing': 'wide'})
c, b = call('/api/paths', {'cell': '#-2,-9', 'spacing': 'close'})
ok('the path grid spaced wide or close', c == 200 and a['made']['points'] < b['made']['points'], (a.get('made'), b.get('made')))
call('/api/undo', {}); call('/api/undo', {})

# ---------- each plugin's dates and version
c, lo = call('/api/loadorder')
mw = next((r for r in lo.get('enabled', []) if r['name'].lower() == 'morrowind.esm'), {})
ok('a plugin\'s dates and file version', mw.get('modified') and mw.get('version') is not None, {k: mw.get(k) for k in ('modified', 'version')})

# (the changes undone, the mod saved: the next check closes it and expects nothing unsaved)
call('/api/save', {})
print('%d of %d passed' % (sum(RES), len(RES)) if all(RES) else '%d of %d FAILED' % (len(RES) - sum(RES), len(RES)))
