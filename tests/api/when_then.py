"""Create's examples, each kind its own (examples.py), and When... then... with a quest's stage setting buildings alight
(myrecords.py, burning.py): the fire planned over the roofs and walls, spreading by game minutes, the script that lights it.
python -I when_then.py <port> <mod name>"""
import json, sys, urllib.parse, urllib.request
P, MOD = int(sys.argv[1]), sys.argv[2]
B = 'http://127.0.0.1:%d' % P
OP = urllib.request.build_opener(urllib.request.ProxyHandler({}))
RES = []
CELL = '#-2,-9'
QUEST = 'A1_1_FindSpymaster'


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


# each kind its own examples, two at least
c, d = call('/api/myrecords')
ex = d.get('examples') or []
kinds = ('skills', 'attributes', 'weathers', 'lists', 'loot', 'ingredients', 'looks', 'traps', 'happens')
per = {k: [x['key'] for x in ex if k in (x.get('kinds') or [])] for k in kinds}
ok('every kind has two examples or more', all(len(v) >= 2 for v in per.values()), per)
ok('a house that burns is a When... then... start', any(x['key'] == 'burning' and x.get('form') for x in ex), [x['key'] for x in ex])
for key in ('sanity', 'beasts', 'potions', 'urns', 'moonsugar', 'truffle', 'striders', 'tombs', 'warded'):
    c, r = call('/api/myrecords/example', {'key': key})
    ok('example %s made' % key, c == 200 and (r.get('example') or {}).get('open'), r)

# When a quest reaches a stage, then buildings set alight
_c, m = call('/api/cellmap?key=' + urllib.parse.quote(CELL))
houses = [r for r in m.get('refs', []) if r['type'] == 'STAT' and r.get('b') and r['id'].lower().startswith('ex_')
          and (r['b'][3] - r['b'][0]) > 500 and (r['b'][4] - r['b'][1]) > 400 and (r['b'][5] - r['b'][2]) > 300]
ok('two houses in Seyda Neen', len(houses) >= 2, len(houses))
form = {'name': 'Seyda Neen burns', 'when': 'stage', 'quest': QUEST, 'stage': 10, 'chance': 100,
        'then': [{'do': 'burn', 'refs': [{'cell': CELL, 'ref': h['k']} for h in houses[:2]], 'fierce': 2, 'minutes': 12,
                  'after': 'gone', 'wait': 20}, {'do': 'say', 'text': 'Smoke rises over the rooftops.'}]}
c, r = call('/api/myrecords/save', {'kind': 'happens', 'record': form})
ok('saved: when a quest reaches a stage', c == 200 and (r.get('saved') or {}).get('when') == 'stage', r)
saved = r.get('saved') or {}
burn = next((a for a in saved.get('then') or [] if a.get('do') == 'burn'), {})
spots = burn.get('spots') or []
ok('...the quest and stage kept, once', saved.get('quest', '').lower() == QUEST.lower() and saved.get('stage') == 10 and saved.get('once'), saved)
ok('...two buildings', len(burn.get('buildings') or []) == 2, burn.get('buildings'))
fl = [s for s in spots if s[0] == 'f']
ok('...flames and smoke planned', len(fl) >= 8 and any(s[0] == 's' for s in spots), len(spots))
times = [s[5] for s in spots]
ok('...spreading over the minutes, in order', times == sorted(times) and times[0] < 1 and 6 < times[-1] <= 12, times[:3] + times[-3:])
hi = {h['id']: h for h in houses}
ok('...up on the buildings', all(s[3] > min(h['p'][2] for h in houses[:2]) for s in fl), [s[3] for s in fl][:5])
c, sc = call('/api/lua/script?name=my_records_happen')
t = (sc or {}).get('text', '')
ok('the world script lights the fires', 'createObject' in t and 'light_fire' in t and 'burnOn' in t and 'enabled = false' in t, t[:200])
c, chk = call('/api/lua/check', {'text': t, 'kind': 'GLOBAL'})
ok('...and passes the Lua check', c == 200 and not [p for p in (chk.get('problems') or []) if p.get('level') == 'error'], chk)
c, sp = call('/api/lua/script?name=my_records_happen_player')
ok('the player script watches the quest', 'Player.quests' in (sp or {}).get('text', ''), (sp or {}).get('text', '')[:120])

# what is refused
c, r = call('/api/myrecords/save', {'kind': 'happens', 'record': dict(form, name='No buildings', then=[{'do': 'burn', 'refs': []}])})
ok('a fire with no buildings is refused', c != 200, r)
c, r = call('/api/myrecords/save', {'kind': 'happens', 'record': dict(form, name='No quest', quest='no_such_quest_x')})
ok('a quest that is not there is refused', c != 200, r)
c, _s = call('/api/save', {})
ok('saved', c == 200)
print('%d of %d passed' % (sum(RES), len(RES)) if all(RES) else '%d of %d FAILED' % (len(RES) - sum(RES), len(RES)))
