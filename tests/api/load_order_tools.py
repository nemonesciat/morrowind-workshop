"""The Load order page's tools for any mod list (datafolders.py, pastecheck.py, loadsort.learn/as_mlox): the data folders
read with the game's own first; a patch folder above the mod it patches found by name and by the files it shares,
moved under it by Sort; the files two folders both have; the data= lines saved in the same order (a backup made) and
a changed set refused; a pasted list with masters out of order, a plugin twice and a patch folder above its mod, and the
order to send back; your rules saved as an mlox file; Sort's rules read from the files.
python -I load_order_tools.py <port> <mod name>"""
import json, os, shutil, sys, urllib.request
P = int(sys.argv[1])
B = 'http://127.0.0.1:%d' % P
OP = urllib.request.build_opener(urllib.request.ProxyHandler({}))
HOME = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.home')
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


def put(path, text='x'):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'w').write(text)


# ---------- the data folders ----------
c, d = call('/api/datafolders')
ok('data folders read', c == 200 and d.get('folders'), d)
F = d.get('folders') or []
fixed = [r['fixed'] for r in F]
ok('the game\'s own folders first', fixed == sorted(fixed, reverse=True) or not any(fixed), fixed)
ok('flags, clashes and file counts come with them', isinstance(d.get('flags'), list) and isinstance(d.get('clashes'), list)
   and len(d.get('files', [])) == len(F))

# ---------- a patch above its mod, in folders made for the test ----------
T = os.path.join(HOME, 'datafolder test')
shutil.rmtree(T, ignore_errors=True)
mod = os.path.join(T, 'Glow Mod', '00 Core')
patch = os.path.join(T, 'Atlas Thing', '06 Glow Mod Patch')
quiet = os.path.join(T, 'Atlas Thing', '07 Sharing Patch')
other = os.path.join(T, 'Lamp Pack')
for f in ('meshes/a.nif', 'meshes/b.nif', 'textures/t.dds', 'readme.txt'):
    put(os.path.join(mod, *f.split('/')))
put(os.path.join(patch, 'meshes', 'a.nif'))
put(os.path.join(quiet, 'meshes', 'b.nif'))           # (a patch by its files only: its one file is the lamp pack's too)
put(os.path.join(other, 'meshes', 'b.nif'))
order = [patch, quiet, mod, other]
c, r = call('/api/datafolders/check', {'order': order})
ok('check answers', c == 200, r)
fl = r.get('flags', [])
ok('patch named for a later mod found', any(x['patch'] == 0 and x['mod'] == 2 and x['why'] == 'named' for x in fl), fl)
ok('patch by its files found', any(x['patch'] == 1 and x['why'] == 'files' for x in fl), fl)
ok('Sort moves the patch just under its mod', r.get('sorted', [])[:3] == [mod, patch, quiet] or r.get('sorted', []).index(patch) == r.get('sorted', []).index(mod) + 1, r.get('sorted'))
cl = r.get('clashes', [])
ok('the mod wins the patch\'s file while above', any(x['winner'] == 2 and x['loser'] == 0 and x['n'] == 1 and x['sample'] == ['meshes/a.nif'] for x in cl), cl)
ok('only the game\'s folders counted (no readme)', r.get('files', [None, None, None])[2] == 3, r.get('files'))
c, r2 = call('/api/datafolders/check', {'order': r.get('sorted', [])})
ok('sorted: no patch above its mod', c == 200 and not [x for x in r2.get('flags', []) if x['why'] == 'named'], r2.get('flags'))
whole = os.path.join(T, 'Morrowind Optimization Patch')
put(os.path.join(whole, 'meshes', 'a.nif'))
c, r3 = call('/api/datafolders/check', {'order': [whole, mod]})
ok('a whole mod named Patch is not taken for one', c == 200 and not r3.get('flags'), r3.get('flags'))

# ---------- saving the data= lines ----------
raws = [x['raw'] for x in F if not x['fixed']]
if raws:
    cfg = os.path.join(HOME, 'openmw', 'openmw.cfg')
    before = open(cfg, 'rb').read()
    c, s = call('/api/datafolders/save', {'raws': raws})
    ok('saved in the same order', c == 200 and s.get('ok') and os.path.isfile(s.get('backup', '')), s)
    ok('openmw.cfg unchanged by the same order', open(cfg, 'rb').read() == before)
    if s.get('backup'):
        os.remove(s['backup'])
    c, s = call('/api/datafolders/save', {'raws': raws + ['C:/nowhere']})
    ok('a changed set of folders refused', c == 400 and 'Reload' in s.get('error', ''), s)
    ok('openmw.cfg still unchanged', open(cfg, 'rb').read() == before)
else:
    ok('(no data= lines of your own in the test cfg: save not tried)', True)

# ---------- a pasted list ----------
text = '''Here's mine:
```
data="/home/someone/Mods/005 Mesh Replacers/Project Atlas/00 Core"
data="/home/someone/Mods/005 Mesh Replacers/Project Atlas/06 Glow in the Dahrk Patch"
data="/home/someone/Mods/006 Lighting/Glow in the Dahrk/00 Core"
content=Tribunal.esm
content=Morrowind.esm
content=Some Mod.esp
content=Some Mod.esp
```'''
c, p = call('/api/loadorder/paste', {'text': text})
ok('pasted list read', c == 200 and len(p.get('plugins', [])) == 3 and len(p.get('data', [])) == 3, p)
ok('patch folder above its mod named', len(p.get('flags', [])) == 1 and 'Glow in the Dahrk' in p['flags'][0]['text'], p.get('flags'))
ok('master after what needs it named', any(x['plugin'] == 'Tribunal.esm' and 'Morrowind.esm' in x['text'] for x in p.get('problems', [])), p.get('problems'))
ok('a plugin twice named', any('twice' in n['text'] for n in p.get('notes', [])), p.get('notes'))
lines = p.get('text', '').splitlines()
ok('to send back: masters first', lines.index('content=Morrowind.esm') < lines.index('content=Tribunal.esm') if 'content=Tribunal.esm' in lines else False, lines)
ok('to send back: the patch under its mod', lines.index('data="/home/someone/Mods/006 Lighting/Glow in the Dahrk/00 Core"')
   < lines.index('data="/home/someone/Mods/005 Mesh Replacers/Project Atlas/06 Glow in the Dahrk Patch"'), lines)
ok('an unknown plugin counted', p.get('unknown', 0) >= 1, p.get('unknown'))
c, e = call('/api/loadorder/paste', {'text': 'hello there'})
ok('nothing to read: empty answer', c == 200 and not e.get('plugins') and not e.get('data'), e)

# ---------- rules: saved as a file, read from the files ----------
c, R = call('/api/loadorder/rules', {})
kept = R.get('rules', [])
call('/api/loadorder/rules', {'rules': kept + [['Alpha Test.esp', 'Beta Test.esp']]})
c, x = call('/api/loadorder/rules/export', {})
t = x.get('text', '')
ok('rules saved as an mlox file', c == 200 and '[Order]\nAlpha Test.esp\nBeta Test.esp' in t, t)
call('/api/loadorder/rules', {'rules': kept})
c, lo = call('/api/loadorder')
order = [r['name'] for r in lo.get('enabled', [])]
c, so = call('/api/loadorder/sort', {'order': order})
ok('Sort reports rules read from the files', c == 200 and isinstance(so.get('learnt'), list), so)
ok('Sort keeps every plugin', sorted(so.get('sorted', [])) == sorted(order))

shutil.rmtree(T, ignore_errors=True)
print('%d of %d passed' % (sum(RES), len(RES)) if all(RES) else '%d of %d FAILED' % (len(RES) - sum(RES), len(RES)))
