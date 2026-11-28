"""Play here, everything but starting the game (dry): the start commands are written, a save copy is made where
there is one, and the game would be started with them. In 3.1.0 it broke where no check reached it.
python -I play_here.py <port> <mod name>"""
import json, sys, urllib.request
P = int(sys.argv[1])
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
        return e.code, json.loads(e.read() or b'null')


def ok(name, cond, extra=''):
    RES.append(bool(cond)); print('%-55s %s %s' % (name, 'PASS' if cond else 'FAIL', '' if cond else str(extra)[:300]))


INSIDE = "balmora, caius cosades' house"
c, r = call('/api/play', {'cell': INSIDE, 'dry': True})
ok('indoors: ready to start', c == 200 and r.get('dry'), r)
ok('...its commands written to the file', c == 200 and r.get('script', '').strip() == '\n'.join(r.get('commands', [])).strip(), r)
ok('...the game told to run them', c == 200 and '--script-run' in r.get('args', []), r)
c, r = call('/api/play', {'cell': INSIDE, 'dry': True, 'x': 100, 'y': 200, 'z': 50, 'rz': 1.5, 'god': True, 'unseen': True})
ok('indoors at a spot, god mode, unseen', c == 200 and any(x.startswith('player->PositionCell 100 200 50') for x in r.get('commands', []))
   and 'tgm' in r.get('commands', []) and 'player->SetChameleon 100' in r.get('commands', []), r)
c, r = call('/api/play', {'cell': '#-2,-9', 'dry': True})
ok('outdoors: ready to start', c == 200 and r.get('dry') and any(x.startswith('player->Position ') for x in r.get('commands', [])), r)
c, r = call('/api/play', {'cell': '#-2,-9', 'dry': True, 'as_saved': False})
ok('outdoors as a new character', c == 200 and ('--skip-menu' in r.get('args', [])), r)
print('%d of %d passed' % (sum(RES), len(RES)))
