"""The event sheet (eventsheet.py), through the server: the blocks offered; rows kept as one Undo; a row with a problem
kept but left out of the game; the Lua the sheet writes clean by the Workshop's own checks (syntax, OpenMW's API); the
rows' Lua as asked; Undo taking the sheet back.
python -I event_sheet.py <port> <mod name>"""
import json, os, sys, time, urllib.request
P, NAME = int(sys.argv[1]), sys.argv[2]
B = 'http://127.0.0.1:%d' % P
OP = urllib.request.build_opener(urllib.request.ProxyHandler({}))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'app'))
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


call('/api/project/new', {'name': NAME, 'ext': '.omwaddon'})
for _ in range(120):
    c, st = call('/api/status')
    if st.get('project') and st.get('state') == 'ready':
        break
    time.sleep(1)

c, ev = call('/api/events')
cat = ev.get('catalogue', {})
ok('the blocks: whens, tests and steps', c == 200 and len(cat.get('order', {}).get('when', [])) >= 10 and len(cat['order']['if']) >= 9 and len(cat['order']['do']) >= 14, cat.get('order'))
ok('an empty sheet to start', ev.get('rows') == [] and ev.get('lua_ok') is True, ev.get('rows'))

good = {'id': 'vault', 'name': 'Open the vault', 'once': True, 'join': 'and',
        'when': {'k': 'activate', 'a': {'obj': 'barrel_01'}},
        'ifs': [{'k': 'hasitem', 'a': {'item': 'gold_001', 'op': '>=', 'n': 10}}, {'k': 'qstage', 'a': {'quest': 'A1_1_FindSpymaster', 'op': '>=', 'n': 1}}],
        'dos': [{'k': 'message', 'a': {'text': 'Something grinds open. "Ha!" 100%'}}, {'k': 'wait', 'a': {'s': 3}},
                {'k': 'journal', 'a': {'quest': 'A1_1_FindSpymaster', 'n': 10}}, {'k': 'gold', 'a': {'n': 50}}, {'k': 'sound', 'a': {'sound': 'Door Stone Open'}}]}
night = {'id': 'night', 'name': 'Midnight in Balmora', 'join': 'or', 'when': {'k': 'hour', 'a': {'h': 0}},
         'ifs': [{'k': 'inplace', 'a': {'cell': 'Balmora'}}, {'k': 'chance', 'a': {'n': 30}, 'not': True}],
         'dos': [{'k': 'addcounter', 'a': {'name': 'nights', 'n': 1}}, {'k': 'teleport', 'a': {'cell': '', 'x': -2000, 'y': -9000, 'z': 200}}]}
bad = {'id': 'broken', 'name': 'Half made', 'when': {'k': 'read', 'a': {'book': 'no_such_book_here'}}, 'ifs': [], 'dos': []}
c, chk = call('/api/events/check', {'rows': [good, night, bad]})
pr = chk.get('problems', {})
ok('checked as it is built: the good rows clean', c == 200 and pr.get('vault') == [] and pr.get('night') == [], pr)
ok('a half-made row: what is wrong, in words', any('no_such_book_here' in p for p in pr.get('broken', [])) and any('what it does' in p for p in pr.get('broken', [])), pr.get('broken'))

c, s0 = call('/api/status')
d0 = (s0.get('project') or {}).get('undo_depth', 0)
c, sv = call('/api/events/save', {'rows': [good, night, bad]})
ok('the sheet kept, three rows', c == 200 and [r['id'] for r in sv.get('rows', [])] == ['vault', 'night', 'broken'], sv)
c, s1 = call('/api/status')
ok('one Undo for the save', (s1.get('project') or {}).get('undo_depth', 0) == d0 + 1, ((s1.get('project') or {}).get('undo_depth'), d0))

c, sc = call('/api/events/scripts')
names = {s['name']: s for s in sc.get('scripts', [])}
ok('a world script and a player script', set(names) == {'ws_events_world', 'ws_events_player'} and names['ws_events_world']['kind'] == 'GLOBAL' and names['ws_events_player']['kind'] == 'PLAYER', list(names))
w = names.get('ws_events_world', {}).get('text', '')
ok('each ready row is a function under its heading', 'rows["vault"] = { once = true' in w and 'rows["night"] = { once = false' in w and '-- 1. Open the vault' in w, w[:200])
ok('the half-made row left out of the game', 'rows["broken"]' not in w)
ok('a wait splits the steps', '  3,  -- wait' in w and 'journal("A1_1_FindSpymaster", 10)' in w.split('  3,  -- wait')[1], '')
ok('or and not as asked', '(inPlace("Balmora")) or (not (chance(30)))' in w)
import lua_check, luaapi
inst = None
try:
    import esm
    inst = esm.read_openmw_config().get('install')
except Exception:
    pass
for nm in ('ws_events_world', 'ws_events_player'):
    t = names.get(nm, {}).get('text', '')
    kind = names.get(nm, {}).get('kind', 'GLOBAL')
    ok('%s: Lua syntax clean' % nm, lua_check.check(t, kind) == [], lua_check.check(t, kind)[:3])
    ok("%s: only OpenMW's own functions" % nm, luaapi.check(t, luaapi.aliases_of(t), inst, kind) == [], luaapi.check(t, luaapi.aliases_of(t), inst, kind)[:3])

c, ev2 = call('/api/events')
ok('read back: the rows and the counter', [r['id'] for r in ev2.get('rows', [])] == ['vault', 'night', 'broken'] and 'nights' in ev2.get('counters', []), ev2.get('counters'))
c, sv2 = call('/api/events/save', {'rows': [dict(good, on=False)]})
c, sc2 = call('/api/events/scripts')
w2 = next((s['text'] for s in sc2.get('scripts', []) if s['name'] == 'ws_events_world'), '')
ok('a row switched off: kept, not in the game', 'rows["vault"]' not in w2 and '"vault"' in w2, '')
call('/api/undo', {})
c, ev3 = call('/api/events')
ok('Undo: the sheet as it was', [r['id'] for r in ev3.get('rows', [])] == ['vault', 'night', 'broken'], [r['id'] for r in ev3.get('rows', [])])
c, sv3 = call('/api/events/save', {'rows': []})
c, sc3 = call('/api/events/scripts')
ok('an empty sheet writes no scripts', c == 200 and sc3.get('scripts') == [], sc3)
call('/api/save', {})
print('%d of %d passed' % (sum(RES), len(RES)) if all(RES) else '%d of %d FAILED' % (len(RES) - sum(RES), len(RES)))
