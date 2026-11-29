"""Make scriptable (scriptable.py): your own static turned into an activator with the same ID, a master's static
copied as an activator with the placements swapped, a script given, one Undo each.
python -I make_scriptable.py <port> <mod name>"""
import json, sys, urllib.parse, urllib.request
P, MOD = int(sys.argv[1]), sys.argv[2]
B = 'http://127.0.0.1:%d' % P
OP = urllib.request.build_opener(urllib.request.ProxyHandler({}))
RES = []
CELL = '#-2,-9'


def call(path, body=None):
    h = {'Content-Type': 'application/json', 'X-Workshop-Window': 'w'}
    req = urllib.request.Request(B + path, data=None if body is None else json.dumps(body).encode(), headers=h, method='GET' if body is None else 'POST')
    try:
        with OP.open(req, timeout=600) as r:
            return r.status, json.loads(r.read() or b'null')
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b'null')


def ok(name, cond, extra=''):
    RES.append(bool(cond)); print('%-55s %s %s' % (name, 'PASS' if cond else 'FAIL', '' if cond else str(extra)[:300]))


def refs_of(rid):
    _c, m = call('/api/cellmap?key=' + urllib.parse.quote(CELL))
    return [r for r in m.get('refs', []) if r['id'].lower() == rid.lower()]


def kind(rid):
    """'ACTI', 'STAT', both joined ('ACTI+STAT': the old kind left behind) or None."""
    found = []
    for t in ('ACTI', 'STAT'):
        _c, r = call('/api/search?q=%s&types=%s&limit=20' % (urllib.parse.quote(rid), t))
        if any(x['id'].lower() == rid.lower() and not x['deleted'] for x in r.get('rows', [])):
            found.append(t)
    return '+'.join(found) or None


_c, r = call('/api/search?q=terrain_ashland_rock_07&types=STAT&limit=5')
rock = next((x for x in r.get('rows', []) if x['id'].lower() == 'terrain_ashland_rock_07'), None)
ok('a static from the game to start from', rock, r)
_c, r = call('/api/search?types=SCPT&limit=1')
script = (r.get('rows') or [{}])[0].get('id')
ok('a script to give', script, r)

# your own static: the same ID becomes an activator
own = 'ws_test_own_static'
c, r = call('/api/duplicate', {'i': rock['i'], 'id': own})
ok('own static made', c == 200, r)
for x in (-12000, -11800):
    call('/api/ref/place', {'cell': CELL, 'id': own, 'p': [x, -70000, 200, 0, 0, 0]})
c, pv = call('/api/scriptable?id=%s&cell=%s' % (own, urllib.parse.quote(CELL)))
ok('preview: your own, 2 here', c == 200 and pv.get('own') and pv.get('here') == 2, pv)
c, r = call('/api/scriptable', {'id': own, 'cell': CELL, 'script': script})
ok('made scriptable', c == 200 and r.get('own') and r.get('id') == own, r)
ok('...now an activator, same ID', kind(own) == 'ACTI', kind(own))
_c, rr = call('/api/search?q=%s&types=ACTI&limit=5' % own)
ai = next((x['i'] for x in rr.get('rows', []) if x['id'].lower() == own), None)
_c, rec = call('/api/record?i=%s' % ai)
ok('...holding the script', ai is not None and script.lower() in json.dumps(rec).lower(), rec)
ok('...both placements follow', [x['type'] for x in refs_of(own)] == ['ACTI', 'ACTI'], refs_of(own))
c, r = call('/api/undo', {})
ok('one Undo: a static again', c == 200 and kind(own) == 'STAT' and len(refs_of(own)) == 2, (r, kind(own)))

# a master's static: a copy, the placements here swapped
before = len(refs_of(rock['id']))
call('/api/ref/place', {'cell': CELL, 'id': rock['id'], 'p': [-11600, -70000, 200, 0, 0, 0]})
here = len(refs_of(rock['id']))
c, pv = call('/api/scriptable?id=%s&cell=%s' % (rock['id'], urllib.parse.quote(CELL)))
ok('preview: the game\'s, counted here', c == 200 and not pv.get('own') and pv.get('here') == here and pv.get('everywhere', 0) >= here, pv)
c, r = call('/api/scriptable', {'id': rock['id'], 'where': 'here', 'cell': CELL, 'script': script})
ok('made scriptable here', c == 200 and not r.get('own') and r.get('n') == here and r.get('id', '').endswith('_acti'), r)
acti = r.get('id', '')
ok('...the rocks here are the activator', len(refs_of(rock['id'])) == 0 and len(refs_of(acti)) == here, (refs_of(rock['id']), len(refs_of(acti))))
ok('...the game\'s static is untouched', kind(rock['id']) == 'STAT')
c, r = call('/api/scriptable', {'id': rock['id'], 'where': 'here', 'cell': CELL, 'script': script})
ok('nothing left here: says so', c != 200, r)
c, r = call('/api/undo', {})
ok('one Undo: the rocks are back', len(refs_of(rock['id'])) == here and not refs_of(acti), (len(refs_of(rock['id'])), here))
c, pv = call('/api/scriptable?id=%s' % rock['id'])
c, r = call('/api/scriptable', {'id': rock['id'], 'where': 'everywhere'})
ok('everywhere: every placement in the game', c == 200 and r.get('n') == pv.get('everywhere') and r['n'] > here, (pv, r))
c, r2 = call('/api/scriptable?id=%s' % rock['id'])
ok('...none left', r2.get('everywhere') == 0, r2)
call('/api/undo', {})
c, r2 = call('/api/scriptable?id=%s' % rock['id'])
ok('...one Undo brings them all back', r2.get('everywhere') == pv.get('everywhere'), (pv, r2))
# a group: your own static, the game's rocks and something that is not a static, one script, one Undo
_c, m = call('/api/ref/place', {'cell': CELL, 'id': rock['id'], 'p': [-11400, -70000, 200, 0, 0, 0]})
group = [{'cell': CELL, 'ref': x['k']} for x in refs_of(own) + refs_of(rock['id'])]
other = next((x for x in m.get('refs', []) if x['type'] not in ('STAT', '') and not x.get('gone')), None)
group.append({'cell': CELL, 'ref': other['k']})
c, pl = call('/api/scriptable/plan', {'refs': group})
ok('group plan: statics, kinds, your own, others', c == 200 and pl.get('statics') == len(group) - 1 and pl.get('kinds') == 2
   and pl.get('own_kinds') == 1 and pl.get('other') == 1, pl)
c, r = call('/api/scriptable/group', {'refs': group, 'script': script})
ok('group made scriptable', c == 200 and r.get('kinds') == 2 and r.get('other') == 1, r)
ok('...your own record is an activator', kind(own) == 'ACTI', kind(own))
ok('...the rocks swapped, the other thing left', not refs_of(rock['id']) and [x['type'] for x in refs_of(rock['id'] + '_acti')] and
   any(x['k'] == other['k'] and x['type'] == other['type'] for x in refs_of(other['id'])), refs_of(rock['id']))
call('/api/undo', {})
ok('...one Undo takes the whole group back', kind(own) == 'STAT' and len(refs_of(rock['id'])) == len(group) - 1 - 2, (kind(own), len(refs_of(rock['id']))))
c, pl = call('/api/scriptable/plan', {'where': 'here', 'cell': CELL})
ok('every static in the place: counted', c == 200 and pl.get('statics', 0) > 20 and pl.get('other', 0) > 0, pl)
c, r = call('/api/scriptable/group', {'refs': [{'cell': CELL, 'ref': other['k']}]})
ok('a group with no statics is refused', c != 200, r)
# a script written for them: gone once a quest reaches a stage, the same script used again for a second group
_c, r = call('/api/search?q=A1_1_FindSpymaster&types=DIAL&limit=5')
quest = next((x['id'] for x in r.get('rows', []) if x['id'].lower() == 'a1_1_findspymaster'), None)
ok('a quest to wait for', quest, r)
c, r = call('/api/scriptable/group', {'refs': [{'cell': CELL, 'ref': x['k']} for x in refs_of(rock['id'])[:1]], 'write': {'when': 'gone', 'quest': quest, 'stage': 10}})
ok('written: gone at a stage', c == 200 and r.get('n') == 1, r)
acti_g = refs_of(rock['id'] + '_acti')
_c, sc = call('/api/script?id=%s_gone_10' % quest)
ok('...the script reads right and checks clean', 'GetJournalIndex "%s" >= 10' % quest in (sc or {}).get('text', '') and 'Disable' in sc.get('text', '')
   and not sc.get('check', {}).get('errors'), sc)
c, r = call('/api/scriptable/group', {'refs': [{'cell': CELL, 'ref': x['k']} for x in refs_of(rock['id'])[:1]], 'write': {'when': 'appears', 'quest': quest, 'stage': 10}})
_c, sc2 = call('/api/script?id=%s_appears_10' % quest)
ok('written: appears at a stage', c == 200 and 'Enable' in (sc2 or {}).get('text', '') and not sc2.get('check', {}).get('errors'), (r, sc2))
c, r = call('/api/scriptable/group', {'refs': [{'cell': CELL, 'ref': x['k']} for x in refs_of(own)[:1]], 'write': {'when': 'gone', 'quest': quest, 'stage': 10}})
_c, again = call('/api/search?q=%s_gone_10&types=SCPT&limit=5' % quest)
ok('...the same words: the same script again', c == 200 and len([x for x in again.get('rows', []) if x['id'].lower().startswith(('%s_gone_10' % quest).lower())]) == 1, again)
c, r = call('/api/scriptable/group', {'refs': [{'cell': CELL, 'ref': x['k']} for x in refs_of(rock['id'])[:1]], 'write': {'when': 'gone', 'quest': 'no_such_quest_x', 'stage': 10}})
ok('...an unknown quest is refused', c != 200, r)
for _ in range(3):
    call('/api/undo', {})
c, r = call('/api/scriptable', {'id': own, 'cell': CELL, 'script': 'no_such_script_x'})
ok('a script that does not exist is refused', c != 200 and kind(own) == 'STAT', r)
c, r = call('/api/scriptable', {'id': 'no_such_static_x', 'where': 'here', 'cell': CELL})
ok('no such static is refused', c != 200, r)
c, r = call('/api/save', {})          # (saved, as a person would: the tests after this one close the mod)
ok('saved', c == 200, r)
print('%d of %d passed' % (sum(RES), len(RES)))
