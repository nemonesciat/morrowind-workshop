"""Unsaved work a session left (a crash), offered on Home for any mod and never lost to the next session (workshop.
unsaved_left, project.earlier_copies, editing.rebuild_from_history): another mod's recovery copy listed and thrown
away; got back after this session's own changes and Save have come and gone; big changes never saved (no copy) found in
the history folder, set aside as the mod opens, and put back. Then the tests' own mod opened again.
python -I unsaved_left.py <port> <mod name>"""
import base64, json, os, struct, sys, time, urllib.request
P, MOD = int(sys.argv[1]), sys.argv[2]
B = 'http://127.0.0.1:%d' % P
OP = urllib.request.build_opener(urllib.request.ProxyHandler({}))
PROJ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.home', 'home', 'projects')
NAME, HIST = 'Rescue Test', 'Rescue History'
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


def ready(name):
    for _ in range(600):
        _c, s = call('/api/status')
        if s and s.get('state') == 'ready' and (s.get('project') or {}).get('name') == name:
            return s
        time.sleep(0.5)
    return None


def left(name):
    _c, r = call('/api/unsaved/left')
    return next((x for x in r.get('left', []) if x['name'] == name), None)


def files(stem):
    return sorted(f for f in os.listdir(PROJ) if f.startswith(stem + '.unsaved'))


def clean(stem):
    import shutil
    for f in os.listdir(PROJ):
        if f.startswith(stem + '.'):
            os.remove(os.path.join(PROJ, f))
    shutil.rmtree(os.path.join(PROJ, stem + ' history'), ignore_errors=True)


def base(name):
    return {'name': name, 'plugin': name + '.omwaddon', 'author': '', 'description': 'as saved', 'records': {}, 'cells': {}, 'next_ref': 1}


since = time.time() - 3600


def leave_copy():
    # (as a Workshop leaves it when it stops with work unsaved: the mod's text with when the work began, beside the mod)
    clean(NAME)
    with open(os.path.join(PROJ, NAME + '.json'), 'w', encoding='utf-8') as f:
        json.dump(base(NAME), f)
    with open(os.path.join(PROJ, NAME + '.unsaved'), 'w', encoding='utf-8') as f:
        json.dump(dict({'unsaved_since': since, 'recovery_of': NAME + '.json'}, **dict(base(NAME), description='the lost work')), f)


# another mod's copy: listed, thrown away
leave_copy()
x = left(NAME)
ok('another mod\'s unsaved work is listed', x and x['kind'] == 'copy' and x['time'] == time.strftime('%H:%M', time.localtime(since)), x)
c, r = call('/api/unsaved/drop', {'name': NAME})
ok('thrown away from Home', c == 200 and not files(NAME) and not left(NAME), (r, files(NAME)))
c, r = call('/api/unsaved/drop', {'name': '../../evil'})
ok('a name with a path in it touches nothing outside', c == 200)

# the copy kept while this session changes the mod and saves it, then got back
leave_copy()
call('/api/project/open', {'name': NAME})
s = ready(NAME)
ok('the mod opens, its unsaved work offered', s and (s.get('project') or {}).get('recovery'), s and s.get('project'))
c, r = call('/api/myrecords/save', {'kind': 'looks', 'record': {'object': 'a_siltstrider', 'text': 'This session\'s own change.'}})
ok('a change of this session', c == 200, r)
time.sleep(8)                       # (this session's own recovery copy written: RECOVERY_EVERY)
ok('...the earlier copy set aside, not written over', any(f.startswith(NAME + '.unsaved-') for f in files(NAME)) and NAME + '.unsaved' in files(NAME), files(NAME))
_c, s = call('/api/status')
ok('...and still offered', (s.get('project') or {}).get('recovery'), s.get('project'))
c, r = call('/api/save', {})
ok('this session saved: the earlier copy kept', c == 200 and any(f.startswith(NAME + '.unsaved-') for f in files(NAME)), files(NAME))
c, r = call('/api/unsaved/recover', {})
ok('got back', c == 200, r)
c, r = call('/api/save', {})
with open(os.path.join(PROJ, NAME + '.json'), encoding='utf-8') as f:
    saved = json.load(f)
ok('saved: the lost work in the mod, the copy gone', saved.get('description') == 'the lost work' and not files(NAME), (saved.get('description'), files(NAME)))

# big changes never saved, with no copy: found in the history folder and put back
clean(HIST)
with open(os.path.join(PROJ, HIST + '.json'), 'w', encoding='utf-8') as f:
    json.dump(base(HIST), f)
old = time.time() - 600
os.utime(os.path.join(PROJ, HIST + '.json'), (old, old))


def sub(tag, data):
    return tag.encode() + struct.pack('<I', len(data)) + data


rec = sub('NAME', b'ws_lost_thing\0') + sub('MODL', b'm\\Misc_Com_Bucket_01.NIF\0') + sub('FNAM', b'Lost Thing\0') + sub('MCDT', struct.pack('<fII', 1.0, 5, 0))
diff = {'r': {'MISC|ws_lost_thing': [None, {'tag': 'MISC', 'key': 'ws_lost_thing', 'flags': 0, 'data': base64.b64encode(rec).decode(), 'created': True}]}, 'c': {}}
hd = os.path.join(PROJ, HIST + ' history')
os.makedirs(hd, exist_ok=True)
with open(os.path.join(hd, '7-%d.json' % int(time.time())), 'w', encoding='utf-8') as f:
    json.dump(diff, f)
x = left(HIST)
ok('big changes never saved are listed', x and x['kind'] == 'history' and x['n'] == 1, x)
call('/api/project/open', {'name': HIST})
ok('the mod opens', ready(HIST) is not None)
ok('...its never-saved changes set aside, still listed', os.path.isdir(os.path.join(hd, 'never saved')) and (left(HIST) or {}).get('n') == 1, os.listdir(hd))
c, r = call('/api/unsaved/recover', {})
ok('put back', c == 200 and r.get('n') == 1, r)
_c, sr = call('/api/search?q=ws_lost_thing&types=MISC&limit=5')
ok('...the lost thing is in the mod again', any(y['id'].lower() == 'ws_lost_thing' for y in sr.get('rows', [])), sr)
call('/api/save', {})
ok('...saved, nothing left to offer', not left(HIST) and not os.path.isdir(os.path.join(hd, 'never saved')), left(HIST))

# the tests' own mod again, for the checks after this one
call('/api/project/open', {'name': MOD})
ok('the tests\' mod open again', ready(MOD) is not None)
clean(NAME)
clean(HIST)
print('%d of %d passed' % (sum(RES), len(RES)) if all(RES) else '%d of %d FAILED' % (len(RES) - sum(RES), len(RES)))
