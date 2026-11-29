"""File > Close: the mod closed (no mod open, as on a first start, nothing deleted), and opened again from its name.
python -I close_mod.py <port> <mod name>"""
import json, sys, time, urllib.request
P, MOD = int(sys.argv[1]), sys.argv[2]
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


def ready(want):
    for _ in range(300):
        c, st = call('/api/status')
        if c == 200 and st.get('state') == 'ready' and bool(st.get('project')) == want:
            return st
        time.sleep(1)
    return None


c, st = call('/api/status')
ok('a mod open to start with', c == 200 and st.get('project'), st)
c, r = call('/api/project/close', {})
ok('closed', c == 200 and r.get('ok'), r)
st = ready(False)
ok('...the Workshop ready with no mod open', st is not None, st)
c, r = call('/api/mods/recent')
ok('...the mod kept, among your mods', c == 200 and any(m.get('name') == MOD for m in r.get('mods', [])), r)
c, r = call('/api/search?types=CELL&kind=interior&limit=5')
ok('...the game still read', c == 200 and r.get('total', 0) > 100, r)
c, r = call('/api/project/close', {})
ok('closing with nothing open does no harm', c == 200, r)
ready(False)
c, r = call('/api/project/open', {'name': MOD})
st = ready(True)
ok('opened again', c == 200 and st is not None, (c, r, st))
print('%d of %d passed' % (sum(RES), len(RES)))
