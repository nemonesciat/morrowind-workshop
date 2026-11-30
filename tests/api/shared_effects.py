"""Your own magic effects written as the one actor script every Workshop mod shares (myeffects.shared_outputs):
the shared script and this mod's table beside it, no script of the mod's own; a mod with Lua of its own keeps its
own; a mod that drops its effects leaves the shared script for the others.
python -I shared_effects.py <port> <mod name>"""
import glob, json, os, re, sys, urllib.request
P, MOD = int(sys.argv[1]), sys.argv[2]
B = 'http://127.0.0.1:%d' % P
OP = urllib.request.build_opener(urllib.request.ProxyHandler({}))
DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.home', 'home', 'data')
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


def rd(rel):
    try:
        return open(os.path.join(DATA, *rel.split('/')), encoding='utf-8').read()
    except OSError:
        return None


slug = re.sub(r'[^a-z0-9_]+', '_', MOD.lower()).strip('_')
c, r = call('/api/myeffects')
tpl = next((t['index'] for t in r.get('templates', []) if 'fire' in t['name'].lower()), None) if c == 200 else None
ok('effects maker open, a template', tpl is not None, r)
eff = {'id': 'WS_TestShared', 'name': 'Test Shared', 'template': tpl, 'cost': 5,
       'does': [{'kind': 'message', 'when': 'land', 'text': 'shared'}]}
c, r = call('/api/myeffects/save', {'effect': eff})
ok('effect made', c == 200, r)
c, r = call('/api/save', {})
ok('saved', c == 200, r)
oms = rd('%s.omwscripts' % MOD) or ''
line = re.search(r'PLAYER, CUSTOM: (scripts/morrowind_workshop/effects_actor_([0-9a-f]{8})\.lua)', oms)
ok('omwscripts: the shared actor script on the player, put on others', line and ('NPC, CREATURE: ' + line.group(1)) not in oms, oms)
ok('...and the watcher that puts it on them', line and ('GLOBAL: scripts/morrowind_workshop/effects_watch_%s.lua' % line.group(2)) in oms, oms)
ok('...and the listener on everyone that tells it', line and ('NPC, CREATURE: scripts/morrowind_workshop/effects_listen_%s.lua' % line.group(2)) in oms, oms)
if line:
    ver = line.group(2)
    shared = rd(line.group(1)) or ''
    table = rd('scripts/morrowind_workshop/effects_%s/%s.lua' % (ver, slug)) or ''
    ok('the shared script is written', 'pathsWithPrefix' in shared and 'effects_%s/' % ver in shared, shared[:200])
    watch = rd('scripts/morrowind_workshop/effects_watch_%s.lua' % ver) or ''
    ok('the watcher is written, naming the actor script', 'addScript' in watch and 'removeScript' in watch and line.group(1) in watch, watch[:200])
    listen = rd('scripts/morrowind_workshop/effects_listen_%s.lua' % ver) or ''
    ok('the listener is written: the apply hook, nothing each frame', 'addApplyMagicEffectsHandler' in listen and 'onUpdate' not in listen, listen[:200])
    ok('the watcher: one for all mods, told by the listener', 'globalSection' in watch and 'WS_WorkshopEffectsLanded' in watch, watch[:200])
    ok('...with no mod\'s name in it', slug not in shared)
    ok('this mod\'s table beside it', 'slug = "%s"' % slug in table and 'ws_testshared' in table, table[:300])
ok('no actor script of the mod\'s own', rd('scripts/%s/my_effects_actor.lua' % slug) is None)
ok('its global script answers its own events', 'WS_MyEffectWorld_%s' % slug in (rd('scripts/%s/my_effects_global.lua' % slug) or ''))

# Lua of its own: the mod keeps a script of its own, its functions with it
eff2 = dict(eff, does=[{'kind': 'lua', 'when': 'land', 'code': 'ctx.message("own")'}])
c, r = call('/api/myeffects/save', {'effect': eff2, 'old_id': 'WS_TestShared'})
ok('changed to Lua of its own', c == 200, r)
call('/api/save', {})
oms = rd('%s.omwscripts' % MOD) or ''
own = rd('scripts/%s/my_effects_actor.lua' % slug) or ''
ok('...its own actor script listed', 'scripts/%s/my_effects_actor.lua' % slug in oms and 'morrowind_workshop' not in oms, oms)
ok('...its events its own', 'WS_MyEffectWorld_%s' % slug in own and 'ctx.message("own")' in own, own[:200])
if line:
    ok('...its table gone, the shared script kept', rd('scripts/morrowind_workshop/effects_%s/%s.lua' % (ver, slug)) is None
       and rd(line.group(1)) is not None)

# no effects left: the mod's files gone, the shared one kept
c, r = call('/api/myeffects/delete', {'id': 'WS_TestShared'})
ok('effect deleted', c == 200, r)
call('/api/save', {})
ok('...no actor script of its own left', rd('scripts/%s/my_effects_actor.lua' % slug) is None)
if line:
    ok('...the shared script kept for other mods', rd(line.group(1)) is not None)
print('%d of %d passed' % (sum(RES), len(RES)) if all(RES) else '%d of %d FAILED' % (len(RES) - sum(RES), len(RES)))
