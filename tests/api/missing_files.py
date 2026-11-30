"""Missing files in the load order (missingfiles.py): the textures a mesh names read from its NiSourceTexture blocks; a
texture found the way the game looks (textures/, a .dds first); a missing file found in a folder beside the data
folders that isn't in the list; then through the server, worked out in the background and asked again until done,
with the game's own files apart, and Look again.
python -I missing_files.py <port> <mod name>"""
import json, os, shutil, struct, sys, time, urllib.request
P = int(sys.argv[1])
B = 'http://127.0.0.1:%d' % P
OP = urllib.request.build_opener(urllib.request.ProxyHandler({}))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'app'))
import missingfiles, datafolders
RES = []


def call(path):
    req = urllib.request.Request(B + path, headers={'X-Workshop-Window': 'w'})
    try:
        with OP.open(req, timeout=600) as r:
            return r.status, json.loads(r.read() or b'null')
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b'null')


def ok(name, cond, extra=''):
    RES.append(bool(cond)); print('%-55s %s %s' % (name, 'PASS' if cond else 'FAIL', '' if cond else str(extra)[:300]))


def s(t):
    b = t.encode('cp1252')
    return struct.pack('<I', len(b)) + b


def source_texture(fn, external=True):
    return s('NiSourceTexture') + s('') + struct.pack('<ii', -1, -1) + (b'\x01' + s(fn) if external else b'\x00') + b'\x00' * 12


# ---------- textures read out of a mesh ----------
data = b'NetImmerse File Format, Version 4.0.0.2\n' + b'\x00' * 8 + s('NiNode') + b'\x00' * 30 + source_texture('tx_wood_01.tga') \
    + source_texture('Textures\\oaab\\glow.dds') + source_texture('', external=False)
ok('textures read from NiSourceTexture blocks', missingfiles.nif_textures(data) == ['tx_wood_01.tga', 'Textures\\oaab\\glow.dds'],
   missingfiles.nif_textures(data))
ok('a mesh with no textures names none', missingfiles.nif_textures(b'NetImmerse File Format, Version 4.0.0.2\n' + s('NiNode')) == [])

# ---------- found the way the game looks ----------
files = {'textures/tx_wood_01.dds', 'textures/oaab/glow.dds', 'textures/a/b.tga'}
ok('a .tga named, its .dds found', missingfiles.texture_found('tx_wood_01.tga', files))
ok('a path with textures\\ in it', missingfiles.texture_found('Textures\\oaab\\glow.dds', files))
ok('the name as written', missingfiles.texture_found('a\\b.tga', files))
ok('one that isn\'t there', not missingfiles.texture_found('tx_none.tga', files))

# ---------- where a missing file turned up ----------
T = os.path.join(ROOT, '.home', 'mftest')
shutil.rmtree(T, ignore_errors=True)
mod = os.path.join(T, 'Some Mod')
for d, f in (('00 Core', 'meshes/x/thing.nif'), ('01 Textures', 'textures/x/thing.dds')):
    p = os.path.join(mod, d, *f.split('/'))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, 'wb').write(b'x')
deep = os.path.join(T, 'Twice', 'Data Files', 'icons', 'm')
os.makedirs(deep); open(os.path.join(deep, 'ring.dds'), 'wb').write(b'x')
os.makedirs(os.path.join(T, 'Twice', 'meshes'), exist_ok=True)
datafolders._files_memo.clear()
H = missingfiles._Hints([os.path.join(mod, '00 Core'), os.path.join(T, 'Twice')])
w = H.where('textures/x/thing.tga', texture=True)
ok('found in the mod\'s option folder left out', w and w.endswith('01 Textures'), w)
w = H.where('icons/m/ring.tga')
ok('found in a mod unpacked one folder too deep', w and w.endswith('Data Files'), w)
ok('nothing said for a file nowhere', H.where('meshes/none.nif') is None)
shutil.rmtree(T, ignore_errors=True)

# ---------- through the server ----------
t0 = time.time()
c, r = call('/api/loadorder/missing')
ok('asked, it answers at once', c == 200 and r.get('state') in ('running', 'done'), r)
while r.get('state') == 'running' and time.time() - t0 < 900:
    time.sleep(1)
    c, r = call('/api/loadorder/missing')
ok('done in the background', r.get('state') == 'done', r)
ok('records, textures and counts', isinstance(r.get('records'), list) and isinstance(r.get('textures'), list)
   and all(k in r.get('counts', {}) for k in ('records', 'textures', 'official', 'meshes_looked')), list(r))
ok('each row says its plugin, kind and file', all(x.get('plugin') and x.get('kind') and x.get('path') for x in r.get('records', [])))
offi = [x for x in r.get('records', []) if x['official']]
ok('the game\'s own kept apart', all(x['plugin'].lower() in missingfiles.OFFICIAL for x in offi)
   and r['counts']['records'] == sum(1 for x in r['records'] if not x['official']) or len(r['records']) >= missingfiles.LIMIT * 4)
ok('the meshes were looked through', r['counts']['meshes_looked'] > 0, r.get('counts'))
c, r2 = call('/api/loadorder/missing')
ok('asked again, the same answer straight back', r2.get('state') == 'done' and r2.get('counts') == r.get('counts'), r2.get('state'))
c, r3 = call('/api/loadorder/missing?again=1')
while r3.get('state') == 'running' and time.time() - t0 < 1500:
    time.sleep(1)
    c, r3 = call('/api/loadorder/missing')
ok('Look again: the same, from the cache', r3.get('state') == 'done' and r3['counts']['records'] == r['counts']['records']
   and r3['counts']['textures'] == r['counts']['textures'] and r3['counts']['meshes_read'] == 0, r3.get('counts'))

print('%d of %d passed' % (sum(RES), len(RES)) if all(RES) else '%d of %d FAILED' % (len(RES) - sum(RES), len(RES)))
