"""Morrowind Workshop - a modern browser and editor for your OpenMW load order.

Runs a tiny web server on this computer only (127.0.0.1) and opens it in your browser."""
import json
import math
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ai  # noqa: E402
import builder  # noqa: E402
import create  # noqa: E402
import dialogue  # noqa: E402
import doors  # noqa: E402
import furnish  # noqa: E402
import groups  # noqa: E402
import items  # noqa: E402
import landscape  # noqa: E402
import pathgrid  # noqa: E402
import editing  # noqa: E402
import mapdata  # noqa: E402
import npc  # noqa: E402
import mwscript  # noqa: E402
import release  # noqa: E402
import places  # noqa: E402
import levlists  # noqa: E402
import groups_ed  # noqa: E402
import questtest  # noqa: E402
import loadorder  # noqa: E402
import backups  # noqa: E402
import helpinfo  # noqa: E402
import osplat  # noqa: E402
from esm import find_openmw  # noqa: E402
from link import CONTENT_NAME, SPARE_NAME, LiveLink  # noqa: E402
from database import Database  # noqa: E402
from project import APP_DIR, PROJECTS_DIR, Project, load_settings, save_settings  # noqa: E402

WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'web')
OS_WORDS = {'linux': not osplat.WINDOWS, 'exe': osplat.program_name(), 'bin': osplat.trash_name(),
            'files': 'Explorer' if osplat.WINDOWS else 'the file manager'}
db = Database()
edit_lock = threading.RLock()        # (re-entrant: a request that holds it may flush pending writes, which take it too)
import project as _projmod
_projmod.SAVE_LOCK = edit_lock        # (marks and shapes save a moment later, Project.save_soon, waiting for edits)
_waiting_lock = threading.Lock()


class _EditLock:
    """edit_lock, counting the requests that wait for it: long work lets them in between its steps (editing.breathe)."""
    def __enter__(self):
        import editing
        with _waiting_lock:
            editing.WAITING[0] += 1
        try:
            edit_lock.acquire()
        finally:
            with _waiting_lock:
                editing.WAITING[0] -= 1
        return self

    def __exit__(self, *_a):
        edit_lock.release()


# (what Undo, Redo or another mod would pull from under a town being made while it lets other clicks in)
WHOLE_MOD = ('/api/undo', '/api/redo', '/api/undo_group', '/api/undo_entry', '/api/revert', '/api/backups/restore',
             '/api/project/open', '/api/project/new', '/api/project/adopt', '/api/project/merge', '/api/project/saveas', '/api/project/close',
             '/api/project/enable', '/api/adopt/pick', '/api/group', '/api/unsaved/recover', '/api/unsaved/discard', '/api/unsaved/drop', '/api/unsaved/rebuild')


_stamp = [0.0, 0.0]


def code_stamp():
    # (looked up at most once a minute: the window asks twice a second, and some 400 file dates read while a town is
    # being made each waited their turn behind it, a status answer 3 s late, 2026-11-09)
    if time.time() - _stamp[0] < 60:
        return _stamp[1]
    d = os.path.dirname(os.path.abspath(__file__))
    files = [os.path.join(d, f) for f in os.listdir(d) if f.endswith('.py')]
    files += [os.path.join(d, 'link_scripts', f) for f in os.listdir(os.path.join(d, 'link_scripts'))]
    _stamp[1] = max(os.path.getmtime(f) for f in files)
    _stamp[0] = time.time()
    return _stamp[1]


STARTED_CODE = code_stamp()


def ai_writer():
    """The model on this PC that writes Lua and dialogue lines (Settings > AI; ai.LOCAL_URL by default)."""
    s = load_settings()
    return {'url': s.get('ai_local_url') or ai.LOCAL_URL, 'model': s.get('ai_local_model') or ''}


assistant = ai.Assistant(db, ai_writer)
link = LiveLink(db, edit_lock)
editing.WRITE_LOCK = edit_lock         # (the project file and the plugin are written a moment after each change, under this lock)
# Changes are held in memory until the user's Save (Ctrl+S), with a recovery copy kept beside the mod (project.HOLD)
_projmod.HOLD[0] = True
_projmod.ON_HELD[0] = lambda p: editing._write_soon(db) if p is db.project else None
db.on_project_change = link.write_state


def open_saved_project():
    s = load_settings()
    p = s.get('project')
    if p and os.path.isfile(os.path.join(APP_DIR, p)):
        try:
            db.project = Project(os.path.join(APP_DIR, p))
        except Exception as e:
            print('Could not open project %s: %s' % (p, e))


def list_projects():
    out = []
    if os.path.isdir(PROJECTS_DIR):
        for f in sorted(os.listdir(PROJECTS_DIR)):
            if f.endswith('.json'):
                out.append(f[:-5])
    return out


# Options for starting the game, ticked in the OpenMW menu (or asked for each time). Some are settings
# for the programs OpenMW is built on (environment variables), some are OpenMW's own options.
LAUNCH_PRESETS = [
    ('controller_bg', 'Controller works while the game is in the background',
     'Your gamepad keeps controlling the game when another window (like the Workshop) is in front.',
     {'env': {'SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS': '1'}}),
    ('no_grab', 'Don\'t lock the mouse to the game window',
     'Move the mouse out of the game to the Workshop without pressing Alt+Tab.', {'args': ['--no-grab']}),
    ('no_sound', 'No sound', 'Start the game silent.', {'args': ['--no-sound']}),
    ('script_verbose', 'Extra script messages in the log',
     'Helps find out why a script doesn\'t work (in openmw.log).', {'args': ['--script-verbose']}),
]
_ENV_NAME = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')


def _town_culture(db, body, outline):
    """The culture a town is planned as, and its opts: a style of your own ('★name', stylesurvey.own_styles) is
    planned like the game culture it names (else the nearest town's) and built of its prefabs."""
    import townplan
    opts = dict(body.get('opts') or {})
    cult = body.get('culture') or ''
    if cult.startswith('★'):
        import stylesurvey
        o = stylesurvey.own_styles().get(cult[1:])
        if not o or not o.get('prefabs'):
            raise editing.EditError('"%s" has no prefabs to build with: give it some in the Style palette.' % cult[1:])
        opts['own'] = cult
        cult = o.get('like') or ''
    return cult or townplan.nearest_culture(db, outline), opts


def launch_settings():
    s = load_settings().get('launch') or {}
    return {'on': [k for k in s.get('on', []) if any(k == p[0] for p in LAUNCH_PRESETS)], 'args': s.get('args', ''),
            'env': s.get('env', ''), 'ask': bool(s.get('ask')),
            'presets': [{'key': k, 'label': l, 'help': h} for k, l, h, _w in LAUNCH_PRESETS]}


def save_launch(body):
    env = str(body.get('env') or '')
    for line in env.splitlines():
        line = line.strip()
        if line and ('=' not in line or not _ENV_NAME.match(line.split('=', 1)[0].strip())):
            raise editing.EditError('Write each setting as NAME=value on its own line (e.g. SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS=1).')
    s = load_settings()
    s['launch'] = {'on': [k for k in body.get('on') or [] if any(k == p[0] for p in LAUNCH_PRESETS)],
                   'args': str(body.get('args') or '')[:2000], 'env': env[:4000], 'ask': bool(body.get('ask'))}
    save_settings(s)
    return launch_settings()


def _spawn(args, install, launch=None):
    """Start the game with the chosen start options (the saved ones, or those picked for this one start)."""
    opts = launch if isinstance(launch, dict) else launch_settings()
    env = dict(os.environ)
    extra = []
    for key, _l, _h, what in LAUNCH_PRESETS:
        if key in (opts.get('on') or []):
            env.update(what.get('env', {}))
            extra += what.get('args', [])
    for line in str(opts.get('env') or '').splitlines():
        if '=' in line:
            k, v = line.split('=', 1)
            if _ENV_NAME.match(k.strip()):
                env[k.strip()] = v.strip()
    # your own options, written as on a command line ("quotes" keep spaces together)
    extra += [a.strip('"') for a in re.findall(r'"[^"]*"|\S+', str(opts.get('args') or ''))]
    prog = osplat.game_argv(install)           # (openmw.exe, openmw, or the Flatpak's "flatpak run ...")
    cmd = prog + extra + args
    link.ALT_LOG = None
    if len(subprocess.list2cmdline(cmd)) > LAUNCH_CMD_MAX:
        cmd = _via_config(cmd, len(prog))
    # (in the Workshop's log, for when a start goes wrong: the whole line but the load order)
    shown = [a for i, a in enumerate(cmd) if not (a == '--content' or (i and cmd[i - 1] == '--content'))]
    print('Starting OpenMW:', subprocess.list2cmdline(shown), '(+ %d content files)' % sum(1 for a in cmd if a == '--content'))
    osplat.detached(cmd, cwd=install, env=env)
    return extra


# Windows refuses a command line over 32,767 characters ("The filename or extension is too long").
# A load order of a thousand-odd plugins, each given as --content, goes over that: then the load
# order goes into an extra openmw.cfg of the Workshop's own instead, handed to OpenMW with --config.
LAUNCH_CMD_MAX = int(os.environ.get('WORKSHOP_LAUNCH_CMD_MAX') or 30000)     # (lower it to try this route)
_CFG_KEYS = ('--data', '--replace', '--content', '--groundcover', '--fallback-archive')


def _via_config(cmd, n_prog=1):
    folder = os.path.join(APP_DIR, 'launch_config')
    os.makedirs(folder, exist_ok=True)
    lines, keep, i = [], cmd[:n_prog], n_prog
    while i < len(cmd):
        a = cmd[i]
        if a in _CFG_KEYS and i + 1 < len(cmd):
            v = cmd[i + 1]
            if a == '--data':
                v = '"%s"' % v.replace('&', '&&').replace('"', '&"')     # (openmw.cfg's own quoting)
            lines.append('%s=%s' % (a[2:], v))
            i += 2
        else:
            keep.append(a)
            i += 1
    with open(os.path.join(folder, 'openmw.cfg'), 'w', encoding='utf-8') as f:
        f.write('# Written by Morrowind Workshop for starting the game: your load order was too long for\n'
                '# a Windows command line. Rewritten each time; your own openmw.cfg is not changed.\n')
        f.write('\n'.join(lines) + '\n')
    # (the last config folder is where OpenMW keeps its settings and log for this run: start from yours)
    mine = os.path.join((db.config or {}).get('userdir') or '', 'settings.cfg')
    if os.path.isfile(mine):
        shutil.copyfile(mine, os.path.join(folder, 'settings.cfg'))
    link.ALT_LOG = os.path.join(folder, 'openmw.log')
    return keep + ['--config', folder]


def _clean_word(v, n=64):
    return re.sub(r'["\r\n;]', '', str(v or '')).strip()[:n]


def test_setups():
    """Play test setups: what the player gets when the game starts from the Workshop (items, spells,
    quest stages, global variables, other console commands), one of them switched on."""
    s = load_settings()
    ts = s.get('test_setups') or {}
    lst = [x for x in (ts.get('list') or []) if isinstance(x, dict) and x.get('name')]
    on = ts.get('on') if any(x['name'] == ts.get('on') for x in lst) else ''
    names = {}
    for x in lst:
        for i in [it[0] for it in x.get('items', [])] + list(x.get('spells', [])):
            ri = db.resolve_id(str(i))
            if ri is not None and db.recs[ri][2]:
                names[str(i).lower()] = db.recs[ri][2]
    return {'list': lst, 'on': on, 'names': names, 'play_as': s.get('play_as') or ''}


def _active_setup():
    s = load_settings().get('test_setups') or {}
    on = s.get('on')
    for x in [x for x in (s.get('list') or []) if isinstance(x, dict)]:
        if on and x.get('name') == on:
            return x
    return None


def play_as(body):
    """Who Play here starts as: a new character (''), or one of your saved characters (their save folder)."""
    import saves
    folder = str(body.get('folder') or '')
    if folder and not saves.latest_save(folder):
        raise editing.EditError('That character has no saves any more.')
    s = load_settings()
    s['play_as'] = folder
    save_settings(s)
    return {'play_as': folder}


def save_test_setups(body):
    out = []
    for x in (body.get('list') or [])[:40]:
        name = _clean_word(x.get('name'), 60)
        if not name:
            continue
        items = [[_clean_word(i[0]), max(1, min(100000, int(float(i[1] or 1))))] for i in (x.get('items') or [])[:80] if i and _clean_word(i[0])]
        for iid, _n in items:
            if db.resolve_id(iid) is None:
                raise editing.EditError('Test setup "%s": there is no item "%s".' % (name, iid))
        spells = [_clean_word(sp) for sp in (x.get('spells') or [])[:80] if _clean_word(sp)]
        for sp in spells:
            if not db.by_key.get(('SPEL', sp.lower())):
                raise editing.EditError('Test setup "%s": there is no spell "%s".' % (name, sp))
        journal = [[_clean_word(j[0]), int(float(j[1] or 0))] for j in (x.get('journal') or [])[:80] if j and _clean_word(j[0])]
        globs = [[_clean_word(g[0]), float(g[1] or 0)] for g in (x.get('globals') or [])[:80] if g and re.match(r'^[A-Za-z_][\w]*$', _clean_word(g[0]))]
        out.append({'name': name, 'items': items, 'spells': spells, 'journal': journal, 'globals': globs,
                    'god': bool(x.get('god')), 'level': max(0, min(100, int(float(x.get('level') or 0)))),
                    'commands': str(x.get('commands') or '')[:4000]})
    s = load_settings()
    on = body.get('on') or ''
    s['test_setups'] = {'list': out, 'on': on if any(x['name'] == on for x in out) else ''}
    save_settings(s)
    return test_setups()


def give_setup(body):
    """A test setup given to the game that's running now (through the live link): items, quest stages and
    variables. Spells, level and console commands only come with a fresh start."""
    if not link.connected():
        raise editing.EditError('Start the game from the Workshop first (Play here), then this gives it to you there.')
    setup = body.get('setup')
    if not isinstance(setup, dict):
        s = load_settings().get('test_setups') or {}
        setup = next((x for x in (s.get('list') or []) if x.get('name') == body.get('name')), None)
    if not setup:
        raise editing.EditError('No such test setup.')
    sent, skipped = 0, []
    items = [i for i in setup.get('items', []) if db.resolve_id(str(i[0])) is not None]
    if items:
        link.refresh_watch(extra_items=[i[0] for i in items])
    for iid, n in items:
        link.command('give', str(iid), str(int(n)))
        sent += 1
    journal = setup.get('journal', [])
    if len(journal) > 40:
        skipped.append('%d quest stages (that many only come with a fresh start)' % len(journal))
        journal = []
    for quest, stage in journal:
        link.command('journal', str(quest), str(int(stage)))
        sent += 1
    for name, value in setup.get('globals', []):
        link.refresh_watch(extra_globals=[name])
        link.command('global', str(name), str(value))
        sent += 1
    if setup.get('spells'):
        skipped.append('spells')
    if setup.get('level') or setup.get('god') or str(setup.get('commands') or '').strip():
        skipped.append('level, god mode and console commands')
    return {'sent': sent, 'skipped': skipped}


def _setup_commands(setup, god_already=False):
    cmds = []
    if setup.get('god') and not god_already:
        cmds.append('tgm')                       # (it switches god mode on and off: only once)
    if setup.get('level'):
        cmds.append('player->SetLevel %d' % int(setup['level']))
    for iid, n in setup.get('items', []):
        cmds.append('player->AddItem "%s" %d' % (iid, n))
    for sp in setup.get('spells', []):
        cmds.append('player->AddSpell "%s"' % sp)
    for quest, stage in setup.get('journal', []):
        cmds.append('Journal "%s" %d' % (quest, stage))
    for name, value in setup.get('globals', []):
        cmds.append('set %s to %s' % (name, ('%d' % value) if float(value).is_integer() else ('%g' % value)))
    cmds += [ln.strip() for ln in str(setup.get('commands') or '').splitlines() if ln.strip()]
    return cmds


PLAY_COPY = [None]       # (the folder of the test copy the game is started with, or None: editing.play_copy)


def _play_copy():
    """The mod's files for the game being started: its own, saved (written now if anything was pending); or, with
    changes unsaved, a test copy in the Workshop's own folder that the game loads in their place (the user,
    2026-11-23: Play here plays the unsaved changes and keeps the original aside). The mod's files stay as saved."""
    with edit_lock:
        PLAY_COPY[0] = editing.play_copy(db)
        if PLAY_COPY[0] is None:
            editing.build(db)
            if getattr(db.project, 'pending_write', None):
                raise editing.EditError('Your mod file is still in use (is the game closing?). Try again in a moment.')
    return PLAY_COPY[0]


def _play_copy_args(given=()):
    """OpenMW's arguments for the test copy: its folder as the data-local folder (the one that wins over every other),
    and the real data-local folder, if there is one, as an ordinary data folder so nothing in it is lost."""
    if not PLAY_COPY[0]:
        return []
    args = ['--data-local', PLAY_COPY[0]]
    real = (db.config or {}).get('data_local')
    have = {os.path.normcase(os.path.abspath(a)) for a in given if isinstance(a, str) and os.path.isabs(a)}
    if real and os.path.isdir(real) and os.path.normcase(os.path.abspath(real)) not in have:
        args += ['--data', real]
    return args


def play(body):
    """Launch OpenMW straight into a cell, with the project plugin loaded."""
    install = db.config.get('install')
    if not osplat.has_game(install):
        raise editing.EditError('Could not find %s.' % osplat.program_name())
    if link.game_running():
        raise editing.EditError('The game is still running. Quit it first (or use the map to teleport while linked).')
    # make sure the game loads your latest changes: finish a plugin write the game was blocking (with changes unsaved,
    # the test copy: _play_copy)
    if db.project:
        _play_copy()
    else:
        PLAY_COPY[0] = None
    # (or outdoors on land with no cell yet, a sea floor mod's shaped into an island: mapdata._land_only)
    info = mapdata.cell_info(db, body['cell']) or mapdata._land_only(db, body['cell'])
    if not info:
        raise editing.EditError('Unknown cell.')
    cmds = []
    target = None                        # (where the player goes: x, y, z, rx, ry, rz, for a moved save copy)
    if body.get('god'):
        cmds.append('tgm')
    if 'x' in body:
        x, y, z = float(body['x']), float(body['y']), float(body['z'])
        rz = round(math.degrees(float(body.get('rz', 0)))) % 360
        target = (x, y, z, 0.0, 0.0, float(body.get('rz', 0)))
        if info['interior']:
            cmds.append('player->PositionCell %.0f %.0f %.0f %d "%s"' % (x, y, z, rz, info['name']))
        else:
            cmds.append('player->Position %.0f %.0f %.0f %d' % (x, y, z, rz))
    elif not info['interior']:
        cx, cy = (info['gx'] + 0.5) * 8192, (info['gy'] + 0.5) * 8192
        ld = mapdata.land(db, info['gx'], info['gy'])
        cz = max(ld['h'][32 * 65 + 32], 0) + 100 if ld.get('exists') else 1000
        target = (cx, cy, cz, 0.0, 0.0, 0.0)
        cmds.append('player->Position %.0f %.0f %.0f 0' % (cx, cy, cz))
    # the test setup that's switched on (unless this start asks for none)
    setup = _active_setup() if body.get('setup', True) else None
    if setup:
        cmds += _setup_commands(setup, god_already=bool(body.get('god')))
    if body.get('unseen'):
        # (Unseen: Chameleon 100 on the test character, the game's own rule for not being seen; people keep to their
        # routines, where tai stops them all. Last, so nothing else waits on it)
        cmds.append('player->SetChameleon 100')
    script =os.path.join(APP_DIR, 'play_commands.txt')
    with open(script, 'w', encoding='mwtext', errors='replace') as f:
        f.write('\n'.join(cmds) + '\n')
    start = info['name'] if info['interior'] else (info['name'] or 'Seyda Neen')
    # as one of your characters: their latest save, then the commands above move them here
    import saves
    who = (load_settings().get('play_as') or '') if body.get('as_saved', True) else ''
    save = saves.latest_save(who) if who else None
    if save and 'x' not in body and info['interior']:
        # (no spot picked: with a save, the game stays wherever the character was saved unless the
        # script moves them, so: just inside the place's door, as the Workshop's doors arrive)
        import doors
        pos, _d = doors.arrival(db, body['cell'])
        target = (pos[0], pos[1], pos[2], 0.0, 0.0, pos[5])
        cmds.insert(1 if cmds[:1] == ['tgm'] else 0, 'player->PositionCell %.0f %.0f %.0f %d "%s"' % (
            pos[0], pos[1], pos[2], round(math.degrees(pos[5])) % 360, info['name']))
        with open(script, 'w', encoding='mwtext', errors='replace') as f:
            f.write('\n'.join(cmds) + '\n')
    if save and target:
        # (a copy of the save with the player put down near here, saves.moved_copy, and the move commands then
        # bring them in. Not straight onto the spot: OpenMW loads a save with no cell change, so a place's scripts
        # never see "CellChanged" there, and the ones that set the place up as you arrive never ran; Project
        # Cyrodiil's lock-down guards in Anvil (Fight 100, hidden by their script as you come in) attacked on
        # sight, the user 2026-10-28. Moved in by the commands it is a real arrival, as in play: outdoors from two
        # cells away (not loaded yet, so the game changes cell), indoors from the game's small ToddTest cell)
        try:
            if info['interior']:
                if not db.by_key.get(('CELL', 'toddtest')):
                    raise ValueError('no ToddTest cell to start from')
                copy = saves.moved_copy(save, (0.0, 0.0, 0.0, 0.0, 0.0, 0.0), name='ToddTest', cell_label=info['name'] or '')
            else:
                fx = target[0] - 2 * 8192
                copy = saves.moved_copy(save, (fx,) + tuple(target[1:]), grid=(math.floor(fx / 8192), math.floor(target[1] / 8192)),
                                        cell_label=info['name'] or '')
            if not any(c.startswith(('player->PositionCell ', 'player->Position ')) for c in cmds):
                raise ValueError('no move command')
            save = copy
        except Exception as e:           # (a save laid out otherwise, a locked file: the save as it is, moved by the commands)
            print('play here: the save is loaded as it is (%s)' % e)
    if save:
        args = ['--load-savegame', save, '--script-run', script] + _game_content_args()
    else:
        args = ['--skip-menu', '--start', start, '--script-run', script] + _game_content_args()
    # (dry: everything but starting the game, for the tests; tests/api/play_here.py. Play here broke in 3.1.0 where no
    # check reached it, because it starts the game)
    if body.get('dry'):
        return {'ok': True, 'dry': True, 'args': args, 'commands': cmds, 'script': open(script, encoding='mwtext').read()}
    link.from_save = bool(save)          # (a save remembers visited rooms' doors: the link re-tells them their links)
    _spawn(args, install, body.get('launch'))
    # (where you go, for the message: start is only the cell OpenMW opens in before the commands move you, and an
    # unnamed outdoor cell opened in Seyda Neen, which the message named, the user 2026-10-29)
    if info['interior'] or info['name']:
        label = info['name']
    else:
        label = '%s (%d, %d)' % (info.get('region') or 'the wilderness', info['gx'], info['gy'])
    return {'ok': True, 'start': start, 'label': label, 'commands': cmds, 'setup': setup['name'] if setup else None,
            'as': who if save else None}


def start_openmw(mode, launch=None):
    """The OpenMW button: the game to its main menu (with your mod and the live link), or OpenMW's Launcher."""
    install = (db.config or {}).get('install')
    if not install:
        raise editing.EditError('OpenMW wasn\'t found. Use "Choose OpenMW\'s folder" to show the Workshop where it is.')
    if mode == 'launcher':
        if not osplat.has_game(install, 'openmw-launcher'):
            raise editing.EditError('OpenMW\'s Launcher (%s) isn\'t in %s' % (osplat.program_name('openmw-launcher'), install))
        osplat.detached(osplat.game_argv(install, 'openmw-launcher'), cwd=install)
        return {'ok': True}
    if link.game_running():
        raise editing.EditError('The game is already running.')
    if db.project and db.state == 'ready':
        _play_copy()
    elif db.project:
        PLAY_COPY[0] = None
    link.from_save = False               # (the main menu: whichever save the player loads, the link re-tells doors on request below)
    args = _game_content_args() if db.state == 'ready' else []
    _spawn(args, install, launch)
    return {'ok': True}


def openmw_info():
    cfg = db.config or {}
    install = cfg.get('install') or find_openmw(load_settings().get('openmw_install'))
    return {'install': install, 'found': bool(install),
            'launcher': osplat.has_game(install, 'openmw-launcher'),
            'cfg': cfg.get('user_cfg'), 'cfg_exists': cfg.get('user_cfg_exists', False),
            'running': link.game_running(), 'chosen': load_settings().get('openmw_install')}


def pick_openmw():
    """Ask for OpenMW's folder with the computer's own folder picker; remember it and reload."""
    exe = osplat.program_name()
    try:
        path = osplat.pick_folder('Choose the folder OpenMW is installed in (the one with %s)' % exe)
    except osplat.PickerOpen as e:
        raise editing.EditError(str(e))
    if path is None:
        raise editing.EditError(osplat.NO_PICKER)
    if not path:
        return {'ok': False, 'cancelled': True}
    if not osplat.has_game(path):
        raise editing.EditError('There is no %s in %s. Choose the folder OpenMW is installed in.' % (exe, path))
    s = load_settings()
    s['openmw_install'] = path
    save_settings(s)
    if db.state != 'loading':
        db.state = 'loading'
        db.load_async()
    return {'ok': True, 'install': path}


def _game_content_args():
    """Your load order plus the mod being made (and the live link), last, for starting the game."""
    args = []
    # (the link's own files are added once, below, even if openmw.cfg lists them too: OpenMW
    # refuses to start when a content file is named twice)
    ours = (SPARE_NAME.lower(), CONTENT_NAME.lower())
    content = [c for c in db.cfg_content_all if c.lower() not in ours]
    if db.project and (PLAY_COPY[0] or os.path.isfile(editing.plugin_path(db))):
        # (last, even when openmw.cfg lists it earlier: there a plugin after it that changes the same cell won in
        # the game while the Workshop shows the mod on top; PIN2's ground in Roth Roryn "broken" in game, 2026-10-28)
        lc = editing.lua_content(db)
        mine = {db.project.plugin.lower()} | ({lc.lower()} if lc else set())
        content = [c for c in content if c.lower() not in mine] + [db.project.plugin] + ([lc] if lc else [])
    # live link: the game will load exactly what the plugin holds now
    link.start_session()
    content += [SPARE_NAME, CONTENT_NAME]
    args += ['--data', link.data_dir()]              # (the link's files live in the Workshop's own folder)
    args += _play_copy_args(args)                    # (changes unsaved: the test copy wins over the saved files)
    # the folder the mod (and the Library's files) is in, when OpenMW's settings don't list it
    mine = os.path.dirname(editing.plugin_path(db)) if db.project else None
    known = {os.path.normcase(os.path.abspath(d)) for d in db.config.get('data', [])}
    if mine and os.path.isdir(mine) and os.path.normcase(os.path.abspath(mine)) not in known:
        args += ['--data', mine]
    # Pass the whole load order so our plugin is guaranteed to load last
    args += ['--replace', 'content']
    for c in content:
        args += ['--content', c]
    gf = editing.grass_file(db)
    if gf and gf.lower() not in [g.lower() for g in db.config.get('groundcover', [])]:
        args += ['--groundcover', gf]                  # the mod's grass (drawn only with groundcover on)
    return args


def _learnt_rules(rows):
    """Rules read from the files for Sort (loadsort.py): plugins changing records another made, and plugins in a patch
    folder after the plugins of the mod it patches (datafolders.py)."""
    import datafolders
    import loadsort
    out = []
    try:
        out += loadsort.learn(db, rows)
    except Exception as e:
        print('learnt rules:', e)
    try:
        folders = list((db.config or {}).get('data', []))
        flags = datafolders.check(folders)['flags']
        norm = lambda p: os.path.normcase(os.path.abspath(p))
        by_folder = {}
        for r in rows.values():
            if r.get('folder') and r.get('enabled', True):
                by_folder.setdefault(norm(r['folder']), []).append(r['name'])
        for f in flags:
            for a in by_folder.get(norm(folders[f['mod']]), []):
                for b in by_folder.get(norm(folders[f['patch']]), []):
                    out.append((a, b, 'its folder patches %s' % datafolders.mod_name(folders[f['mod']])))
    except Exception as e:
        print('patch folder rules:', e)
    return out


def clean_test(body):
    """Start OpenMW with only the base game, the mod's masters and the mod (nothing else you have installed)."""
    install = db.config.get('install')
    if not osplat.has_game(install):
        raise editing.EditError('Could not find %s.' % osplat.program_name())
    if link.game_running():
        raise editing.EditError('The game is still running. Quit it first.')
    editing._require_project(db)
    _play_copy()
    start = (body.get('start') or '').strip()
    if not start:
        s = release.summary(db)
        start = s['new_places'][0] if s['new_places'] and '(' not in s['new_places'][0] else 'Seyda Neen'
    args, what = release.clean_launch_args(db, start)
    args += _play_copy_args(args)                    # (changes unsaved: the test copy wins over the saved files)
    _spawn(args, install, body.get('launch'))
    return dict(what, start=start)


def open_folder(path):
    os.makedirs(path, exist_ok=True)
    osplat.open_path(path)
    return {'ok': True, 'path': path}


def _light(name):
    """A mod by name, not read: enough for its recovery copies and history folder."""
    info = Project.__new__(Project)
    info.path = os.path.join(PROJECTS_DIR, os.path.basename(name) + '.json')
    info.name, info.log = os.path.basename(name), []
    return info


def _never_saved_count(info):
    """How many big changes a session left in a mod's history folder and never saved: set aside already (the mod
    opened since), or newer than the mod's file (not yet opened). 0 while a recovery copy holds them."""
    if info.earlier_copies():
        return 0
    n = len(info.never_saved())
    if n:
        return n
    hd = info._history_dir()
    try:
        t = os.path.getmtime(info.path)
        return sum(1 for f in os.listdir(hd) if f.endswith('.json') and os.path.getmtime(os.path.join(hd, f)) > t + 1)
    except OSError:
        return 0


def unsaved_left():
    """[{name, kind 'copy' | 'history', time, day, n}] of the mods with work a session left unsaved: a recovery copy
    (the newest), or else big changes found in its history folder that were never saved. Newest first."""
    out = []
    if not os.path.isdir(PROJECTS_DIR):
        return out
    p = db.project
    for f in sorted(os.listdir(PROJECTS_DIR)):
        if not f.endswith('.json'):
            continue
        name = f[:-5]
        info = p if p is not None and os.path.normcase(os.path.abspath(p.path)) == os.path.normcase(os.path.abspath(os.path.join(PROJECTS_DIR, f))) else _light(name)
        r = info.recovery_info()
        if r:
            when = r['since'] or r['time']
            kind, n = 'copy', 1 + r['more']
        else:
            # (the open mod: only what was set aside as it opened; its newer files are this session's own)
            n = len(info.never_saved()) if info is p else _never_saved_count(info)
            if not n:
                continue
            fs = info.never_saved() or []
            when = max((os.path.getmtime(x) for x in fs), default=os.path.getmtime(info._history_dir()))
            kind = 'history'
        t = time.localtime(when)
        out.append({'name': name, 'kind': kind, 'n': n, 'time': time.strftime('%H:%M', t), 'day': time.strftime('%Y-%m-%d', t), 't': when})
    out.sort(key=lambda x: -x['t'])                 # (the newest first)
    return out


def drop_unsaved(name):
    """Home's "Throw it away": a session's unsaved work left beside a mod, gone (its recovery copies, or the big changes
    never saved). The open mod's work of this session is never touched."""
    p = db.project
    info = p if p is not None and p.name == os.path.basename(name or '') else _light(name or '')
    info.drop_earlier(keep_session=info is p)
    info.drop_never_saved()
    if info is not p:
        # (a mod not opened since: its history files newer than its file, never saved)
        try:
            t = os.path.getmtime(info.path)
            hd = info._history_dir()
            for f in os.listdir(hd):
                if f.endswith('.json') and os.path.getmtime(os.path.join(hd, f)) > t + 1:
                    os.remove(os.path.join(hd, f))
        except OSError:
            pass
    return {'ok': True, 'reload': False}


def recover_unsaved():
    """"Get them back": the recovery copy a Workshop left when it closed with changes unsaved, put in as the mod is
    now; one Undo step goes back to the mod as it was saved. The changes are unsaved again, from when they were made."""
    p = db.project
    editing._require_project(db)
    if editing.unsaved(db):
        raise editing.EditError('Your mod already has unsaved changes here: save them or throw them away first.')
    try:
        d = p.read_recovery()
    except (OSError, ValueError):
        if p.never_saved():
            return editing.rebuild_from_history(db)
        raise editing.EditError('There are no unsaved changes to get back.')
    since = d.pop('unsaved_since', None) or time.time()
    src = d.pop('_from', None)
    d.pop('recovery_of', None)
    log = d.get('log') or []
    for e in log:
        if e.get('diff_file') and 'diff' not in e:
            try:
                with open(os.path.join(p._history_dir(), e['diff_file']), encoding='utf-8') as f:
                    e['diff'] = json.load(f)
            except (OSError, ValueError):
                pass
    p._take(d)
    p.unsaved_since = since
    db.sync_project()
    e = editing.commit(db, 'Got back unsaved changes from %s' % time.strftime('%H:%M', time.localtime(since)))
    if src:
        p.drop_earlier(src)                 # (the copy taken: in the mod now, unsaved, kept by this run's own copy)
    return {'ok': True, 'text': e['text'] if e else ''}


def throw_away_unsaved():
    """"Throw them away" / "Don't save": the mod read again from its file, as it was saved, and the recovery copy gone.
    True when the mod is read again (the page reloads), False when only a recovery copy was left to drop."""
    p = db.project
    was = bool(editing.unsaved(db))
    editing.throw_away(db)
    if was and p is not None:
        db.project = Project(p.path)
        db.state = 'loading'
        db.load_async()
    return was


def open_project_file(path):
    """Open a mod file as the mod being worked on (and reload), as choosing it from the list does."""
    s = load_settings()
    s['project'] = os.path.relpath(path, APP_DIR)
    save_settings(s)
    _projmod.save_pending()
    db.project = Project(path)
    import background
    background.project_path[0] = path
    db.state = 'loading'
    db.load_async()


def _end_together():
    """Switching to another mod ends building together (cleanly: the others are told)."""
    try:
        import together
        if together.active():
            together.stop(db)
    except Exception as e:
        print('building together:', e)


def enable_in_cfg():
    """Add the project plugin to openmw.cfg (after making a backup)."""
    cfg = os.path.join(db.config['userdir'], 'openmw.cfg')
    with open(cfg, encoding='utf-8', errors='replace') as f:
        text = f.read()
    have = {l.strip().lower() for l in text.splitlines()}
    # the plugin, and its Lua scripts' list when it has some; its grass goes in as groundcover
    names = [n for n in (db.project.plugin, editing.lua_content(db)) if n and ('content=' + n).lower() not in have]
    gf = editing.grass_file(db)
    grass_line = ('groundcover=' + gf) if gf and ('groundcover=' + gf).lower() not in have else None
    if not names and not grass_line:
        return {'ok': True, 'already': True}
    backup = cfg + '.workshop-backup-' + time.strftime('%Y%m%d-%H%M%S')
    shutil.copy2(cfg, backup)
    with open(cfg, 'a', encoding='utf-8') as f:
        if not text.endswith('\n'):
            f.write('\n')
        for name in names:
            f.write('content=%s\n' % name)
            db.cfg_content_all.append(name)
        if grass_line:
            f.write(grass_line + '\n')
            db.config.setdefault('groundcover', []).append(gf)
    return {'ok': True, 'backup': backup}


def _settings_cfg():
    return os.path.join(db.config['userdir'], 'settings.cfg')


def groundcover_status():
    """Is OpenMW's groundcover switched on (settings.cfg [Groundcover] enabled)?"""
    path, on, section = _settings_cfg(), False, None
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            for line in f:
                s = line.strip()
                if s.startswith('['):
                    section = s.strip('[]').strip().lower()
                elif section == 'groundcover' and '=' in s:
                    k, v = (x.strip() for x in s.split('=', 1))
                    if k.lower() == 'enabled':
                        on = v.lower() == 'true'
    except OSError:
        pass
    gf = editing.grass_file(db) if db.project else None
    return {'enabled': on, 'file': gf, 'in_cfg': bool(gf and gf.lower() in [g.lower() for g in db.config.get('groundcover', [])]),
            'others': [g for g in db.config.get('groundcover', []) if not gf or g.lower() != gf.lower()]}


def groundcover_enable():
    """Switch OpenMW's groundcover on in settings.cfg (after making a backup)."""
    path = _settings_cfg()
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            lines = f.read().splitlines()
    except OSError:
        lines = []
    if os.path.isfile(path):
        shutil.copy2(path, path + '.workshop-backup-' + time.strftime('%Y%m%d-%H%M%S'))
    out, section, done, has_section = [], None, False, False
    for line in lines:
        s = line.strip()
        if s.startswith('['):
            if section == 'groundcover' and not done:
                out.append('enabled = true')
                done = True
            section = s.strip('[]').strip().lower()
            has_section = has_section or section == 'groundcover'
        elif section == 'groundcover' and '=' in s and s.split('=', 1)[0].strip().lower() == 'enabled':
            out.append('enabled = true')
            done = True
            continue
        out.append(line)
    if section == 'groundcover' and not done:
        out.append('enabled = true')
        done = True
    if not has_section:
        out += ['', '[Groundcover]', 'enabled = true']
    with open(path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(out) + '\n')
    return groundcover_status()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_DELETE(self):
        # (an MCP agent ending its session: mcpserver.py)
        if urlparse(self.path).path == '/mcp':
            import mcpserver
            return mcpserver.http(self, db, edit_lock, 'DELETE')
        self.send_response(405)
        self.send_header('Content-Length', '0')
        self.end_headers()

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path == '/mcp':
            import mcpserver
            return mcpserver.http(self, db, edit_lock, 'GET')
        if u.path.startswith('/bridge/'):
            # another modding program connected to the open mod (bridge.py): its own key, never a web page
            import bridge
            return bridge.http(self, db, edit_lock, 'GET')
        try:
            if u.path in ('/', '/index.html'):
                with open(os.path.join(WEB, 'index.html'), 'rb') as f:
                    body = f.read()
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(len(body)))
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                self.wfile.write(body)
            elif u.path.startswith('/web/vendor/') and '..' not in u.path:
                # libraries and fonts shipped with the Workshop (so it works offline). Asked again on each load and sent
                # only when changed: kept a day unasked, a fixed loader (24-bit .dds icons) never reached the window
                # after an update, 2026-11-02
                fp = os.path.join(WEB, 'vendor', os.path.basename(u.path))
                kind = {'.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8',
                        '.woff2': 'font/woff2', '.ico': 'image/x-icon',
                        # (the window's icon at its biggest, and its drawing)
                        '.png': 'image/png', '.svg': 'image/svg+xml'}.get(os.path.splitext(fp)[1])
                if not kind or not os.path.isfile(fp):
                    return self._json({'error': 'not found'}, 404)
                st = os.stat(fp)
                tag = '"%x-%x"' % (st.st_size, int(st.st_mtime))
                if self.headers.get('If-None-Match') == tag:
                    self.send_response(304)
                    self.send_header('ETag', tag)
                    self.end_headers()
                    return
                with open(fp, 'rb') as f:
                    body = f.read()
                self.send_response(200)
                self.send_header('Content-Type', kind)
                self.send_header('Content-Length', str(len(body)))
                self.send_header('Cache-Control', 'no-cache')
                self.send_header('ETag', tag)
                self.end_headers()
                self.wfile.write(body)
            elif u.path.startswith('/web/docs/') and u.path.endswith('.md') and '..' not in u.path:
                # (the Workshop's own papers, read in a Help window: How the Workshop learns)
                fp = os.path.join(WEB, 'docs', os.path.basename(u.path))
                if not os.path.isfile(fp):
                    return self._json({'error': 'not found'}, 404)
                with open(fp, 'rb') as f:
                    body = f.read()
                self.send_response(200)
                self.send_header('Content-Type', 'text/markdown; charset=utf-8')
                self.send_header('Content-Length', str(len(body)))
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                self.wfile.write(body)
            elif u.path.startswith('/web/') and u.path.endswith('.js') and '..' not in u.path:
                fp = os.path.join(WEB, os.path.basename(u.path))
                if not os.path.isfile(fp):
                    return self._json({'error': 'not found'}, 404)
                with open(fp, 'rb') as f:
                    body = f.read()
                self.send_response(200)
                self.send_header('Content-Type', 'text/javascript; charset=utf-8')
                self.send_header('Content-Length', str(len(body)))
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                self.wfile.write(body)
            elif u.path == '/api/status':
                s = db.summary()
                s['projects'] = list_projects()
                s['outdated'] = code_stamp() > STARTED_CODE + 1
                import background
                background.project_path[0] = db.project.path if db.project else None
                if db.state == 'ready' and db.recs:
                    import learning
                    learning.prewarm(db)                 # (the learning starts now, not at the first furnish)
                s['surveys'] = background.status()      # (what is being learnt from the game's places right now)
                s['os'] = OS_WORDS                       # (the page's words for the game's program, the bin, the file manager)
                s['version'] = __import__('helpinfo').version()    # (for other programs: bridge.py)
                # (the Ayleid dungeon kind is offered where its pieces are in the load order, ruins.js)
                s['ayleid'] = bool(db.state == 'ready' and db.recs and db.resolve_id('t_ayl_dngruin_i_hall_01') is not None)
                self._json(s)
            elif u.path == '/api/surveys':
                import background
                self._json(background.status())
            elif u.path == '/api/mods/recent':
                # your other mods, newest first (File > Open recent)
                import modfiles
                self._json({'mods': modfiles.recent(db)})
            elif u.path == '/api/mods':
                # your mods and where their files are (My mod > Your mods)
                import modfiles
                self._json({'mods': modfiles.mods(db)})
            elif u.path == '/api/busy':
                # what is holding things up (the dialogs ask when an answer is slow in coming)
                self._json({'busy': busy(), 'making': editing.busy_with()})
            elif u.path == '/api/launch':
                self._json(launch_settings())
            elif u.path == '/api/openmw':
                self._json(openmw_info())
            elif u.path == '/api/openmw/settings':
                import omwsettings, esm
                cfg = db.config or {}
                out = omwsettings.read(cfg.get('userdir') or esm.openmw_userdir(), openmw_info()['install'])
                out['running'] = link.game_running()
                self._json(out)
            elif u.path == '/api/about':
                self._json(helpinfo.about(db))
            elif u.path == '/api/openmw/version':
                # (which OpenMW the Workshop starts, for the notes on features that need a newer one)
                self._json({'openmw': helpinfo.openmw_version(db), 'new': helpinfo.openmw_new(db), 'new_in': '%d.%d' % helpinfo.NEW_IN})
            elif u.path == '/api/settings':
                self._json(helpinfo.get_settings(db))
            elif u.path == '/api/backups':
                self._json(backups.listing(db.project) if db.project else {'folder': backups.BACKUP_DIR, 'backups': []})
            elif u.path == '/api/together/status':
                import together                      # (answers while loading too: joining reloads the mod)
                self._json(together.status())
            elif db.state != 'ready':
                self._json({'error': 'still loading'}, 503)
            elif u.path == '/api/search':
                types = [t for t in q.get('types', '').split(',') if t]
                # (FX: Browse's Particle effects, everything drawn with a model that has them)
                only = fx_records() if 'FX' in types else None
                types = [t for t in types if t != 'FX']
                self._json(db.search(q.get('q', ''), types, q.get('plugin'), int(q.get('offset', 0)),
                                     min(int(q.get('limit', 200)), 1000), sort=q.get('sort', ''), only=only,
                                     kind=q.get('kind', '')))
            elif u.path == '/api/search/fxdone':
                self._json({'done': _fx_recs['done'], 'of': _fx_recs['of']})
            elif u.path == '/api/record':
                self._json(db.record(int(q['i'])))
            elif u.path == '/api/uses':
                import uses
                self._json(uses.report(db, q.get('id', '')))
            elif u.path == '/api/scriptable':
                # a static made scriptable: your own or a master's, how many here and everywhere (scriptable.py)
                import scriptable
                self._json(scriptable.preview(db, q.get('id', ''), q.get('cell', '')))
            elif u.path == '/api/testsetups':
                self._json(test_setups())
            elif u.path == '/api/saves':
                import saves
                self._json({'characters': saves.characters(db), 'play_as': load_settings().get('play_as') or '',
                            'folder': saves.saves_dir()})
            elif u.path == '/api/saves/picture':
                import saves
                pic = saves.picture(q.get('folder', ''))
                if not pic:
                    return self._json({'error': 'no picture'}, 404)
                self.send_response(200)
                self.send_header('Content-Type', 'image/jpeg')
                self.send_header('Content-Length', str(len(pic)))
                self.send_header('Cache-Control', 'max-age=60')
                self.end_headers()
                self.wfile.write(pic)
            elif u.path == '/api/health':
                self._json({'issues': db.issues, 'sources': db.asset_sources, 'config': db.config,
                            'plugins': [{k: v for k, v in p.items() if k != 'counts'} for p in db.plugins]})
            elif u.path == '/api/cellmap':
                if 'key' not in q and not 0 <= int(q['i']) < len(db.recs):
                    # (a record number from before records were added or taken away)
                    self._json({'exists': False}); return
                key = q['key'] if 'key' in q else db.recs[int(q['i'])][7]
                # (original=1: the place as the game and your other mods have it, without this mod: a
                # "before" window, web/twowin.js)
                m = mapdata.cellmap(db, key, original=q.get('original') == '1')
                if isinstance(m, dict) and m.get('exists') and q.get('original') != '1':
                    m['land_after'] = mapdata.land_after(db, key)
                self._json(m)
            elif u.path == '/api/lands':
                # many cells' ground for the 2D map; coarser when zoomed out, so it stays quick
                x0, y0, x1, y1, step = (int(q[k]) for k in ('x0', 'y0', 'x1', 'y1', 'step'))
                limit = 400 if step < 4 else 3000
                if (x1 - x0 + 1) * (y1 - y0 + 1) > limit:
                    return self._json({'error': 'Too many cells at once.'}, 400)
                self._json(mapdata.lands_overview(db, x0, y0, x1, y1, step))
            elif u.path == '/api/town/cultures':
                # the cultures a town can be planned in, the most towns first (townsurvey.py)
                import townplan
                import townwalls
                import learning
                if learning.town_pending(db):
                    self._json({'cultures': [], 'walls': [], 'learning': True})
                else:
                    import stylesurvey
                    own = [{'id': '\u2605' + n, 'towns': 0, 'own': True, 'like': o.get('like') or '', 'prefabs': len(o.get('prefabs') or {})}
                           for n, o in sorted(stylesurvey.own_styles().items()) if o.get('prefabs')]
                    import townbuild
                    cs = townplan.cultures(db, few=True)
                    for c_ in cs:
                        try:
                            c_['looks'] = townbuild.looks(db, c_['id'])       # (Balmora / Narsis: the style review, 2026-11-07)
                        except Exception:
                            c_['looks'] = []
                    self._json({'cultures': cs + own, 'walls': townwalls.choices(db)})
            elif u.path == '/api/land/autotex':
                # the Ground brush's Auto paint: one cell's texture for every patch, as the region's land has it at
                # that slope, height and shore (landshapes.texture_only), as {ids, paths} the brush paints with
                import landshapes
                gx, gy = int(q['gx']), int(q['gy'])
                r = landshapes.texture_only(db, ['%d,%d' % (gx, gy)], {'dress': {'region': (q.get('region') or '').lower()}}, preview=True)
                c = r['cells'].get('%d,%d' % (gx, gy)) or {}
                self._json({'ids': c.get('i') or [], 'paths': [db.meshes.texture_path(f) if f else '' for f in c.get('t') or []]})
            elif u.path == '/api/land':
                L = mapdata.land(db, int(q['gx']), int(q['gy']), with_textures=q.get('tex') == '1')
                if L.get('exists') and q.get('tex') == '1':
                    L['tid'] = landscape.read(db, int(q['gx']), int(q['gy']))['t']   # texture names, for painting
                self._json(L)
            elif u.path == '/api/org':
                self._json(groups_ed.read(db, q.get('kind', ''), q.get('id', '')))
            elif u.path == '/api/org/options':
                self._json(groups_ed.options(db))
            elif u.path == '/api/global':
                self._json(groups_ed.read_global(db, q.get('id', '')))
            elif u.path == '/api/gmst':
                self._json(groups_ed.gmst_list(db, q.get('q', ''), int(q.get('limit', 200)), int(q.get('offset', 0))))
            elif u.path == '/api/regions':
                import regions
                self._json({'regions': regions.all_regions(db), 'map': regions.region_map(db), 'weather': regions.WEATHER})
            elif u.path == '/api/region':
                import regions
                self._json(regions.read(db, q.get('id', '')))
            elif u.path == '/api/daylight':
                import daylight
                self._json(daylight.table())
            elif u.path == '/api/sky':
                # the game's sky pictures and meshes, for the 3D view's sky
                import daylight
                self._json(daylight.sky(db))
            elif u.path == '/api/assets/record':
                import assets
                self._json(assets.for_record(db, int(q['i'])))
            elif u.path == '/api/assets/thumb':
                import assets
                t = assets.thumb(db, q.get('path', ''), int(q.get('w') or 96))
                if not t:
                    return self._json({'error': 'no picture'}, 404)
                self.send_response(200)
                self.send_header('Content-Type', t[1])
                self.send_header('Content-Length', str(len(t[0])))
                self.send_header('Cache-Control', 'no-cache')
                self.end_headers()
                self.wfile.write(t[0])
            elif u.path == '/api/assets/editors':
                import assets
                self._json(assets.editors())
            elif u.path == '/api/assets/stamp':
                # (when the copies being edited last changed: only files in the mod's own folder)
                import assets
                import library
                bases = [os.path.normcase(os.path.abspath(library.data_dir(db))), os.path.normcase(os.path.abspath(assets.EXPORTS))]
                out = {}
                for f in (q.get('files') or '').split('|'):
                    if f and any(os.path.normcase(os.path.abspath(f)).startswith(b + os.sep) for b in bases):
                        out[f] = assets.stamp(f)
                self._json(out)
            elif u.path in ('/api/anim/source', '/api/anim/people'):
                # (one of a person's animation files; the own animations people in the game move with)
                import nifanim
                try:
                    self._json(nifanim.source(db, q.get('file')) if u.path == '/api/anim/source' else {'rows': nifanim.person_animations(db)})
                except ValueError as e:
                    self._json({'error': str(e)}, 400)
            elif u.path in ('/api/anim/record', '/api/anim/tracks'):
                import nifanim
                try:
                    # (modl: another own animation model to try on a person; '' for the shared one only)
                    d = nifanim.for_record(db, int(q['i']), q['modl'].lower().replace('\\', '/') if 'modl' in q else None)
                    if u.path == '/api/anim/tracks':
                        # (another's animation, to try on this skeleton: no shapes)
                        d = {k: d[k] for k in ('id', 'type', 'name', 'tracks', 'keys', 'groups', 'length', 'files')}
                    self._json(d)
                except ValueError as e:
                    self._json({'error': str(e)}, 400)
            elif u.path == '/api/assets/findtex':
                import assets
                self._json({'found': assets.find_texture(db, q.get('name', ''))})
            elif u.path == '/api/assets/blenderhere':
                import assets
                self._json({'blender': assets.blender()})
            elif u.path == '/api/lev':
                self._json(levlists.read(db, q.get('id', '')))
            elif u.path == '/api/myeffects':
                # your own magic effects (Create > New magic effect), the game's effects to start from
                import myeffects
                self._json(myeffects.read(db))
            elif u.path == '/api/myrecords/scripts':
                # the scripts the 0.52 forms wrote, each with what it does (Create > See the script)
                import myrecords
                self._json({'scripts': myrecords.scripts(db) if db.project else []})
            elif u.path == '/api/unsaved/left':
                # unsaved work left by a Workshop that closed before it was saved (a crash), for every mod: Home offers
                # it at once, whichever mod opens first (a tester lost an afternoon's work, 2026-11-29)
                self._json({'left': unsaved_left()})
            elif u.path == '/api/myrecords':
                # your own skills, attributes and weathers (OpenMW 0.52's custom records: myrecords.py)
                import myrecords
                self._json(myrecords.read(db))
            elif u.path == '/api/ref/props':
                # who owns a placed object, its lock, key, trap, uses left, soul
                import refprops
                self._json(refprops.read(db, q.get('cell', ''), q.get('ref', '')))
            elif u.path == '/api/sounds':
                import sounds_ed
                self._json({'sounds': sounds_ed.all_sounds(db), 'creatures': sounds_ed.creatures_with_sounds(db),
                            'moments': sounds_ed.MOMENTS})
            elif u.path == '/api/sounds/one':
                import sounds_ed
                self._json(sounds_ed.read(db, q.get('id', '')))
            elif u.path == '/api/sounds/files':
                import sounds_ed
                self._json(sounds_ed.files(db, q.get('q', '')))
            elif u.path == '/api/sounds/creature':
                import sounds_ed
                self._json(sounds_ed.creature_sounds(db, q.get('id', '')))
            elif u.path == '/api/verify':
                # the CS's "verify": record-by-record checks of the mod, in plain words
                import verify
                editing._require_project(db)
                self._json(verify.summary(db))
            elif u.path == '/api/place/settings':
                self._json({'settings': places.read(db, q.get('key', '')), 'presets': places.presets()})
            elif u.path == '/api/release/check':
                self._json(release.checks(db))
            elif u.path == '/api/release/info':
                editing._require_project(db)
                self._json(release.info(db))
            elif u.path == '/api/release/pictures':
                # (the pictures a zip would hold that the page is to make DDS: web/ddsmake.js)
                self._json(release.dds_wanted(db))
            elif u.path == '/api/release/readme':
                editing._require_project(db)
                self._json({'text': release.readme(db), 'bbcode': release.readme(db, bbcode=True)})
            elif u.path == '/api/script':
                self._json(mwscript.read(db, q.get('id', '')))
            elif u.path == '/api/script/info':
                self._json({'reference': mwscript.reference(), 'templates': mwscript.templates(), 'mine': mwscript.my_scripts(db)})
            elif u.path == '/api/npc':
                self._json(npc.read(db, q.get('id', '')))
            elif u.path == '/api/person/contents':
                import person
                try:
                    self._json(person.contents(db, q.get('id', '')))
                except editing.EditError as e:
                    self._json({'error': str(e)}, 400)
            elif u.path in ('/api/person', '/api/person/icon'):
                # the person card (person.py): everything about one person; an item's icon as a PNG
                import person
                if u.path == '/api/person':
                    try:
                        self._json(person.card(db, q.get('id', '')))
                    except editing.EditError as e:
                        self._json({'error': str(e)}, 400)
                else:
                    png = person.icon_png(db, q.get('id', ''))
                    if not png:
                        return self._json({'error': 'no icon'}, 404)
                    self.send_response(200)
                    self.send_header('Content-Type', 'image/png')
                    self.send_header('Content-Length', str(len(png)))
                    self.send_header('Cache-Control', 'max-age=3600')
                    self.end_headers()
                    self.wfile.write(png)
            elif u.path == '/api/npc/options':
                self._json(npc.options(db))
            elif u.path == '/api/npc/calc':
                self._json(npc.autocalc(db, q.get('race', ''), q.get('cls', ''), int(q.get('level') or 1), q.get('female') == '1'))
            elif u.path == '/api/land/textures':
                self._json(landscape.textures(db))
            elif u.path == '/api/land/pictures':
                self._json(landscape.pictures(db, q.get('q', '')))
            elif u.path == '/api/style/regions':
                # the regions' own palettes, for the Style palette's tabs (regionpal.py)
                import regionpal
                self._json(regionpal.regions_list(db, q.get('key') or None))
            elif u.path == '/api/style/region':
                import regionpal
                self._json(regionpal.palette(db, q.get('region') or ''))
            elif u.path == '/api/land/progress':
                # how far Shape them has got (asked while it works: not under the edit lock)
                import landshapes
                self._json(landshapes.progress())
            elif u.path == '/api/castle/styles':
                # the keep and castle styles there are game forts of (castle.py), once the walls are learnt
                import learning
                lp = learning.castle_plan_pending(db)
                if lp:
                    return self._json({'learning': lp})
                import castle
                return self._json({'styles': castle.choices(db)})
            elif u.path == '/api/castle/progress':
                import castle
                return self._json(castle.progress())
            elif u.path == '/api/town/progress':
                # how far a town's Make it has got (the same: asked while it works)
                import townbuild
                self._json(townbuild.progress())
            elif u.path == '/api/land/handmade':
                # the regions whose land was made by hand, the ones the region pass takes after (landregion.py)
                import landregion
                self._json({'regions': sorted(landregion.handmade(db)), 'clads': landregion.clad_regions(db), 'rocks': landregion.own_regions(db)})
            elif u.path == '/api/land/looks':
                # the regions whose rocks can dress land (cliffrocks.py)
                import cliffrocks
                self._json({'looks': cliffrocks.looks(db)})
            elif u.path == '/api/landmap':
                # every outdoor cell by how freely it may be shaped, and the cells marked (landsurvey.py)
                import landsurvey
                try:
                    # (the game's sea floors, read in the background the first time the land map is opened: a
                    # Make land that reaches the sea before that is done reads them itself, about a minute)
                    import seafloor
                    seafloor.warm(db)
                    import details
                    details.warm(db)
                except Exception as e:
                    print('sea floor:', e)
                self._json(landsurvey.landmap(db))
            elif u.path == '/api/schedule':
                # a person's week: blocks of hours on chosen days at spots (schedule.py)
                import schedule
                self._json(schedule.get(db, q.get('id', '')))
            elif u.path == '/api/land/tints':
                # the ground colours kept with this mod for the Tint brush (a tester, 2026-11-26)
                self._json({'tints': ((db.project.land or {}).get('tints') or []) if db.project else []})
            elif u.path == '/api/land/shadeinfo':
                # what the game's shading near this cell is like (landshade.py)
                import landshade
                self._json(landshade.summary(db, int(q['gx']), int(q['gy'])))
            elif u.path == '/api/model':
                self._json(model_for(q))
            elif u.path == '/api/file':
                # textures for the 3D preview (only from the game's texture folders)
                path = (q.get('path') or '').lower().replace('\\', '/')
                data = db.meshes.read(path) if path.startswith(('textures/', 'icons/', 'sound/')) and '..' not in path else None
                if data is None:
                    return self._json({'error': 'not found'}, 404)
                if q.get('max') and path.endswith('.dds'):
                    # (the 3D view's textures no larger than it asks: ddsshrink.py)
                    import ddsshrink
                    data = ddsshrink.shrink(data, int(q['max']))
                self.send_response(200)
                self.send_header('Content-Type', {'.wav': 'audio/wav', '.mp3': 'audio/mpeg', '.ogg': 'audio/ogg', '.flac': 'audio/flac'}.get(
                    os.path.splitext(path)[1], 'application/octet-stream'))
                self.send_header('Content-Length', str(len(data)))
                self.send_header('Cache-Control', 'max-age=3600')
                self.end_headers()
                self.wfile.write(data)
            elif u.path == '/api/sound':
                # a sound record's file, to hear it in the browser
                from esm import iter_subrecords, zstr
                ri = db.resolve_id(q.get('id', ''))
                path = None
                if ri is not None and db.recs[ri][0] == 'SOUN':
                    r = db.recs[ri]
                    for st, sd in iter_subrecords(db.files[r[3]].record_at(r[4])[2]):
                        if st == 'FNAM':
                            path = 'sound/' + zstr(sd).lower().replace('\\', '/')
                data = db.meshes.read(path) if path and '..' not in path else None
                if data is None:
                    return self._json({'error': 'That sound\'s file is missing.'}, 404)
                self.send_response(200)
                self.send_header('Content-Type', 'audio/mpeg' if path.endswith('.mp3') else 'audio/wav')
                self.send_header('Content-Length', str(len(data)))
                self.send_header('Cache-Control', 'max-age=3600')
                self.end_headers()
                self.wfile.write(data)
            elif u.path == '/api/create/options':
                self._json(create.options(db))
            elif u.path == '/api/create/interiors':
                style = q.get('style', '')
                lst = [t for t in create.interior_templates(db) if not style or t['style'] == style]
                self._json(lst if q.get('all') else lst[:400])        # (all=1: the secret-door dialog lists every style)
            elif u.path == '/api/create/doors':
                self._json(create.outside_doors(db, q.get('template'), q.get('style')))
            elif u.path == '/api/create/suggest_id':
                self._json({'id': create.suggest_id(db, create._prefix(db) if db.project else 'mod', q.get('name', ''))})
            elif u.path == '/api/create/name':
                # a name in the manner of the game's own people of that race and sex (the 🎲 button)
                self._json({'name': create.suggest_name(db, q.get('race', ''), q.get('sex') == 'female')})
            elif u.path == '/api/create/popular':
                # the items of these types the game uses most: the usual bases for a new item
                self._json(create.popular(db, [t for t in q.get('types', '').split(',') if t], min(int(q.get('limit', 8)), 40)))
            elif u.path == '/api/link':
                self._json(link.status())
            elif u.path == '/api/loadorder':
                self._json(loadorder.read(db))
            elif u.path == '/api/events':
                # the event sheet: its rows, each checked, and the blocks to build them from (eventsheet.py)
                import eventsheet
                self._json(eventsheet.read(db))
            elif u.path == '/api/events/scripts':
                import eventsheet
                self._json({'scripts': eventsheet.scripts(db)})
            elif u.path == '/api/worldtest':
                # the old editor's World Testing (worldtest.py): your mod at once, the whole load order in the background
                import worldtest
                self._json(worldtest.status(db, q.get('scope', 'all'), again=bool(q.get('again'))))
            elif u.path == '/api/findtext':
                # words anywhere in dialogue, results, scripts and books (textfind.py)
                import textfind
                self._json(textfind.find(db, q.get('q', ''), case=bool(q.get('case'))))
            elif u.path == '/api/assets/files':
                # the game's own meshes or icons, for the model and icon pickers
                import textfind
                self._json(textfind.asset_files(db, q.get('prefix', 'meshes/'), q.get('q', ''), min(int(q.get('limit', 300)), 1000)))
            elif u.path == '/api/loadorder/missing':
                # files the loaded plugins and their meshes name that no data folder or archive has (missingfiles.py):
                # worked out in the background, the page asks again until it's done
                import missingfiles
                self._json(missingfiles.status(db, again=bool(q.get('again'))))
            elif u.path == '/api/datafolders':
                # the data= folders in order, which folder's files win, and patches above their mod (datafolders.py)
                import datafolders
                d = datafolders.read(db)
                c = datafolders.check([r['path'] for r in d['folders']], {i for i, r in enumerate(d['folders']) if r['fixed']})
                d.update(c)
                self._json(d)
            elif u.path == '/api/adopt/candidates':
                # plugins that could be opened as the mod itself (adopt.py)
                import adopt
                self._json(adopt.candidates(db))
            elif u.path == '/api/test':
                # quest testing: the mod's quests, watched globals and items, and what the game says about them
                sig = (id(db.project), hash(getattr(db.project, 'last_state', None) or ''))   # (changes on every edit)
                if getattr(link, '_watch_sig', None) != sig:
                    link._watch_sig = sig
                    if link.refresh_watch():
                        link.write_state(bump=False)
                names =sorted(link.watch[0], key=str.lower)
                ginfo = questtest.globals_info(db, names)
                out = {'connected': link.connected(), 'quests': questtest.quest_ids(db) if db.project else [],
                       'globals': [dict(ginfo.get(n, {'type': '?', 'start': None, 'missing': True}), name=n,
                                        game=link.game['globals'].get(n.lower())) for n in names],
                       'items': [{'id': i, 'game': link.game['items'].get(i.lower())} for i in sorted(link.watch[1], key=str.lower)],
                       'game_quests': link.game['quests']}
                if q.get('quest'):
                    out['quest_in_game'] = link.in_game('DIAL', q['quest'])
                self._json(out)
            elif u.path == '/api/palette':
                self._json(mapdata.palette(db, q['key'], limit=100000))   # (every piece of each kind)
            elif u.path == '/api/style/themes':
                # the Style palette's tabs (stylesurvey.py); {'ready': False, 'waiting'} while it's learnt
                import stylesurvey
                out = stylesurvey.themes(db)
                if q.get('key'):
                    try:
                        out['here'] = stylesurvey.theme_here(db, q['key'])
                    except Exception:
                        out['here'] = None
                self._json(out)
            elif u.path == '/api/style/all':
                # every style's palette searched at once (stylesurvey.everything)
                import stylesurvey
                t = stylesurvey.everything(db, q.get('q', ''))
                if t is None:
                    return self._json({'error': 'The styles are still being learnt.'}, 404)
                self._json(t)
            elif u.path == '/api/style/theme':
                # one theme's building pieces, furniture, decor and sets ('*': used everywhere)
                import stylesurvey
                t = stylesurvey.theme(db, q.get('name', ''))
                if t is None:
                    return self._json({'error': 'No such style, or the styles are still being learnt.'}, 404)
                self._json(t)
            elif u.path == '/api/dlg/index':
                kind = q.get('kind')
                self._json(dialogue.index(db, q.get('q', ''), int(kind) if kind not in (None, '') else None,
                                          q.get('mine') == '1', min(int(q.get('limit', 400)), 20000)))
            elif u.path == '/api/dlg/topic':
                self._json(dialogue.topic(db, q['key']))
            elif u.path == '/api/dlg/character':
                self._json(dialogue.character(db, q['id']))
            elif u.path == '/api/convo/map':
                import convo
                self._json(convo.conversation_map(db, q['id'], q.get('scope', 'own'), q.get('cell')))
            elif u.path == '/api/convo/problems':
                import convo
                self._json(convo.problems(db, q['id'], q.get('cell')))
            elif u.path == '/api/convo/build/list':
                import convbuild
                self._json(convbuild.conversations(db, q['id']))
            elif u.path == '/api/convo/build':
                import convbuild
                self._json(convbuild.read(db, q['id'], q['topic']))
            elif u.path == '/api/convo/quest':
                import convo
                self._json(convo.quest_map(db, q['key']))
            elif u.path == '/api/quest/board':
                import questboard
                self._json(questboard.board(db, q['key']))
            elif u.path == '/api/quest/every':
                # the quest maker's picker: every quest in the load order, the pinned ones marked
                import questmap
                self._json({'quests': questmap.every(db), 'pinned': questmap.pinned(db)})
            elif u.path in ('/api/quest/map', '/api/quest/mine'):
                # the quest maker under the 3D view (questmap.py): a quest's stages and steps with where they happen
                import questmap
                try:
                    self._json(questmap.overview(db, q['key'], q.get('near') or None) if u.path == '/api/quest/map' else {'quests': questmap.mine(db)})
                except editing.EditError as e:
                    self._json({'error': str(e)}, 400)
            elif u.path == '/api/quest/list':
                import questboard
                self._json({'quests': questboard.quests(db, q.get('mine') == '1')})
            elif u.path == '/api/roll/view':
                # an interior in limbo for a building (rollinside.py): the old one, the rolls, which the door leads to
                import rollinside
                self._json(rollinside.view(db, q.get('cell', ''), q.get('ref', '')))
            elif u.path == '/api/roll/faulty':
                import rollinside
                self._json(rollinside.faulty(db, q.get('cell', '')))
            elif u.path == '/api/quest/flags':
                import questboard
                self._json({'flags': questboard.flags(db, [k for k in q.get('keys', '').split('|') if k])})
            elif u.path == '/api/dlg/quest':
                out = dialogue.quest(db, q['key'])
                out['used'] = dialogue.quests_using(db, q['key'])
                self._json(out)
            elif u.path == '/api/furnish/rooms':
                import taste
                info = furnish.rooms(db, q['key'])
                self._json({'rooms': [{k: v for k, v in r.items() if not k.startswith('_')} for r in info['rooms']],
                            'purposes': list(furnish.RECIPES), 'furnished': len(furnish.placed_before(db, q['key'])),
                            'examples': [p for p in taste.listing(db) if p.get('exists') and p.get('game_made')]})
            elif u.path == '/api/taste':
                # the taste set: the game's places marked as exemplary (taste.py); ?key= says whether that
                # place is one, and whether it could be (only the game's own places can teach Auto-furnish)
                import taste
                import kits
                out = {'places': taste.listing(db), 'weight': taste.WEIGHT}
                if q.get('key'):
                    k = q['key'].lower()
                    out['this'] = {'key': k, 'marked': taste.is_marked(k), 'game_made': kits.game_made(db, k)}
                self._json(out)
            elif u.path == '/api/furnish/piece':
                # can this placed piece be dressed the game's way, and does it carry a dressing already
                return self._json(furnish.piece_info(db, q['cell'], q['ref']))
            elif u.path == '/api/furnish/room':
                # which room is at this spot (?at=x,y,z) or this id (?room=), and what Auto-furnish laid in it
                if q.get('room'):
                    return self._json(furnish.room_info(db, q['cell'], room=int(q['room'])))
                at = [float(v) for v in (q.get('at') or '0,0').split(',')]
                return self._json(furnish.room_info(db, q['cell'], at=at))
            elif u.path == '/api/ref/contents':
                # the things standing on a placed piece (its books, dishes, wares), for selecting them with it
                import contents
                return self._json(contents.on_piece(db, q['cell'], q['ref']))
            elif u.path == '/api/furnish/placesurvey':
                # where the game stands each kind of furniture (placesurvey.py)
                import placesurvey
                s = placesurvey.ready(db)
                if not s:
                    return self._json({'ready': False, 'note': 'The placement survey is running in the background (a few minutes).'})
                self._json({'ready': True, 'cells': s['cells'], 'report': placesurvey.report(db), 'fams': s['fams']})
            elif u.path == '/api/furnish/catalogue':
                # the catalogue rules, per style, with their rates (catalogue.py)
                import catalogue
                s = catalogue.ready(db)
                if not s:
                    return self._json({'ready': False, 'note': 'The catalogue survey is running in the background (a few minutes).'})
                self._json({'ready': True, 'cells': s['cells'], 'report': catalogue.report(db), 'styles': s['styles']})
            elif u.path == '/api/furnish/scenes':
                # the game's scenes per room kind, and how often a piece of each kind stands alone (arrangesurvey.py)
                import arrangesurvey
                s = arrangesurvey.ready(db)
                if not s or 'alone' not in s:
                    return self._json({'ready': False, 'note': 'The arrangement survey is running in the background (a few minutes).'})
                self._json({'ready': True, 'cells': s['cells'], 'report': arrangesurvey.scenes_report(db)})
            elif u.path == '/api/prefabs':
                self._json(groups.prefabs())
            elif u.path == '/api/items/options':
                self._json(items.options(db))
            elif u.path == '/api/forge/setoptions':
                # the Forge's Set tab: the materials a set can look like, with their slots and weapons (gearsets.py)
                import gearsets
                return self._json(gearsets.options(db))
            elif u.path == '/api/forge/places':
                # where the game would put this piece: lists, people who carry one like it, merchants (gearplaces.py)
                import gearplaces
                try:
                    bw = q.get('between')
                    return self._json(gearplaces.places(db, q.get('id') or '', q.get('mat') or None,
                                                        (lambda p: (p[0], p[1], float(p[2])))(bw.split(',')) if bw else None))
                except ValueError as e:
                    return self._json({'error': str(e)}, 400)
            elif u.path == '/api/forge/wornfitview':
                # your own model laid over the game's worn piece for a part (weaponfit.onto)
                import weaponfit
                try:
                    return self._json(weaponfit.worn_view(db, q.get('lib') or '', q.get('model') or '', int(float(q.get('turn') or 0)),
                                                          str(q.get('flip')).lower() in ('1', 'true'), float(q.get('size') or 1)))
                except ValueError as e:
                    return self._json({'error': str(e)}, 400)
            elif u.path == '/api/forge/fitview':
                # your own weapon model set in the hand the game's way, beside a game weapon of the type (weaponfit.py)
                import weaponfit
                try:
                    return self._json(weaponfit.view(db, q.get('lib') or '', _weapon_type(q.get('type')), *_fit_args(q)))
                except ValueError as e:
                    return self._json({'error': str(e)}, 400)
            elif u.path in ('/api/forge/looks', '/api/forge/worn'):
                # the Forge's "Looks like": any piece of the slot in the load order, and an armour's worn parts (forgelooks.py)
                import forgelooks
                if u.path.endswith('worn'):
                    return self._json({'parts': forgelooks.worn(db, int(q.get('i', -1)))})
                return self._json(forgelooks.looks(db, q.get('kind') or '', q.get('type') or '', q.get('q') or '', int(q.get('limit', 60))))
            elif u.path in ('/api/forge/options', '/api/forge/propose', '/api/forge/like'):
                # the Forge: a new weapon or armour piece with the numbers the game gives its type and material
                import gearsurvey
                if u.path.endswith('options'):
                    return self._json(gearsurvey.options(db))
                if u.path.endswith('like'):
                    it = gearsurvey._read(db, int(q.get('i', -1))) if q.get('i', '').lstrip('-').isdigit() else None
                    return self._json({'type': it['type'], 'mat': it['mat'], 'i': it['i'], 'kind': it['kind']} if it else {'error': 'Not a weapon or armour piece.'}, 200 if it else 400)
                bw = q.get('between')
                between = (lambda p: (p[0], p[1], float(p[2])))(bw.split(',')) if bw else None
                try:
                    return self._json(gearsurvey.propose(db, q.get('kind'), q.get('type'), q.get('mat') or None, between))
                except ValueError as e:
                    return self._json({'error': str(e)}, 400)
            elif u.path == '/api/spellgive/options':
                # Give spells to people: who there is to pick from (spellgive.py)
                import spellgive
                self._json(spellgive.options(db))
            elif u.path == '/api/grass':
                import grass
                gx, gy = int(q.get('gx', 0)), int(q.get('gy', 0))
                self._json({'cells': grass.cells_near(db, gx, gy, int(q.get('r', 1))), 'status': groundcover_status(),
                            'total': grass.count(db.project) if db.project else 0})
            elif u.path == '/api/lua':
                import luascripts
                self._json(luascripts.listing(db))
            elif u.path == '/api/lua/script':
                import luascripts
                self._json(luascripts.read(db, q.get('name', '')))
            elif u.path == '/api/lua/gameerrors':
                # this script's Lua errors in the game's own log (read only), for the Lua editor's Fix with AI
                import luascripts
                self._json(luascripts.game_errors(db, q.get('name', '')))
            elif u.path == '/api/fixit/scan':
                # (?all=1: every see-through spot, not only what's worse than the game's own places)
                import fixit
                self._json(fixit.scan(db, q.get('cell', ''), everything=q.get('all') in ('1', 'true')))
            elif u.path == '/api/build/gapsurvey':
                # how gappy the game's own places are, style by style (?style=in_hlaalu for one)
                import gapsurvey
                self._json(gapsurvey.summary(db, [q['style']] if q.get('style') else None))
            elif u.path == '/api/fixit/variants':
                import fixit
                self._json(fixit.variants(db, q.get('cell', ''), q.get('ref', '')))
            elif u.path == '/api/scatter/sets':
                import scatter
                self._json(scatter.sets(db, q.get('cell', ''), region=q.get('region', '')))
            elif u.path == '/api/library':
                import library
                self._json(library.listing(db))
            elif u.path == '/api/library/textures':
                import library
                self._json(library.model_textures(db, int(q['i'])))
            elif u.path == '/api/packs/browse':
                import packshelf
                self._json(packshelf.browse())
            elif u.path == '/api/packs/picture':
                import packshelf
                try:
                    got = packshelf.picture(q.get('source', '0'), q.get('ref', ''))
                except editing.EditError:
                    got = None
                if not got:
                    self.send_response(404)
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header('Content-Type', got[1])
                self.send_header('Content-Length', str(len(got[0])))
                self.send_header('Cache-Control', 'max-age=600')
                self.end_headers()
                self.wfile.write(got[0])
            elif u.path == '/api/brushes':
                import scatter
                self._json({'brushes': [scatter._clean(db, b) for b in scatter.load_brushes()]})
            elif u.path == '/api/brushes/item':
                import scatter
                self._json(dict(scatter.item_defaults(db, q.get('id', '')), id=q.get('id', '')))
            elif u.path == '/api/item':
                import items_ed
                self._json(items_ed.read(db, q.get('id', '')))
            elif u.path == '/api/items/template':
                self._json(items.template_info(db, int(q['i'])))
            elif u.path == '/api/build/styles':
                import styletrust
                # (wait=False: within the first minute the stairs are still being learnt in the survey process;
                # the list comes at once with stairs_pending on those, and the page asks again until none are)
                self._json([dict(s, trust=styletrust.rate(s['id'], s.get('uses')), kind=styletrust.kind(s['id'], s.get('uses'))) for s in builder.styles(db, wait=False)])
            elif u.path == '/api/build/plans':
                # saved floor plans, and the places in your mod built from pieces (to start from one)
                import plans
                self._json({'plans': plans.list_plans(), 'built': plans.built_places(db)})
            elif u.path == '/api/build/plans/get':
                import plans
                self._json(plans.load_plan(q.get('name', '')))
            elif u.path == '/api/build/plans/cell':
                import plans
                self._json(plans.plan_of_cell(db, q.get('key', '')))
            elif u.path == '/api/build/plan_from_cell':
                # one of the game's own places read back as a plan for the room planner (nothing is changed)
                import planfrom
                self._json(planfrom.plan_from_cell(db, q.get('cell', '')))
            elif u.path == '/api/build/from_building':
                # a building outdoors (the piece or door right-clicked): is it closed and sound, and the
                # interior that would be built in it (nothing is changed; frombuilding.py)
                import frombuilding
                self._json(frombuilding.preview(db, q.get('cell', ''), q.get('ref', ''), q.get('door') or None, q.get('tolerance') or 'usual',
                                                q.get('cellar') or None, int(q['floors']) if q.get('floors') else None,
                                                int(q.get('seed') or 0), q.get('route') or None))
            elif u.path == '/api/build/snaps':
                # where the game joins a model to the made pieces near a spot outdoors: the 3D view's snapping (housemodules.snaps)
                import housemodules
                # (skip: a ref key, or several on lines of their own: a group's members, as plugin names can hold commas)
                sk = [s for s in (q.get('skip') or '').split('\n') if s]
                self._json(housemodules.snaps(db, q.get('id', ''), float(q.get('x') or 0), float(q.get('y') or 0), float(q.get('z') or 0),
                                              sk if len(sk) > 1 else (sk[0] if sk else None)))
            elif u.path == '/api/build/check':
                # a building outdoors checked by the game's rules for its style: standing on nothing, walls, roof
                # (frombuilding.outdoor_check; nothing is changed)
                import frombuilding
                self._json(frombuilding.outdoor_check(db, q.get('cell', ''), q.get('ref', '')))
            elif u.path == '/api/build/outsides':
                # the game's buildings that fit an interior, to give it an outside (frombuilding.outsides_for)
                import frombuilding
                self._json(frombuilding.outsides_for(db, q.get('key', '')))
            elif u.path == '/api/build/outside_items':
                import frombuilding
                items_, di_, label_ = frombuilding._outside_items(db, q.get('key', ''))
                self._json({'items': items_, 'door': di_, 'label': label_})
            elif u.path == '/api/build/game_interiors':
                # the game's interiors behind buildings of the same shell: each a valid interior for this one
                import frombuilding
                self._json(frombuilding.game_interiors(db, q.get('cell', ''), q.get('ref', ''), q.get('door') or None))
            elif u.path == '/api/bench':
                # the prefab workbench, as it was left (bench.py, web/bench.js)
                import bench
                self._json(bench.load(q.get('name') or 'bench'))
            elif u.path == '/api/bench/styles':
                import bench
                self._json(bench.styles(db))
            elif u.path == '/api/bench/shelf':
                # every building piece of a style, by kind, for the bench's shelf
                import bench
                self._json(bench.shelf(db, q.get('style') or 'Hlaalu'))
            elif u.path == '/api/bench/buildings':
                # the game's buildings of a style to start the bench from
                import bench
                self._json(bench.buildings(db, q.get('style') or 'Hlaalu'))
            elif u.path == '/api/bench/building':
                import bench
                self._json(bench.building(db, q.get('key', '')))
            elif u.path == '/api/bench/uses':
                # the game's buildings that use a piece, to see it in use beside the bench's work
                import bench
                self._json(bench.uses(db, q.get('id', ''), q.get('style') or None))
            elif u.path == '/api/build/modules':
                # whole buildings of the game's to put down outdoors, sized in interior tiles (housemodules.py)
                import housemodules
                self._json({'styles': housemodules.styles(db),
                            'modules': housemodules.catalogue(db, q.get('style') or None, not q.get('all'), 120)})
            elif u.path == '/api/build/modules/ready':
                # the game's one-piece homes (a shack, a hut, a tent, a Nordic house): their building to place, and the
                # ready-made interior the game puts behind it (podtwins.py)
                import podtwins
                s = podtwins.ready(db)
                rows = []
                for ext, mod in ((s or {}).get('modules') or {}).items():
                    t = podtwins.twin_for(db, ext)
                    if t:
                        rows.append({'key': ext, 'twin': t, 'uses': sum(((s.get('twins') or {}).get(ext) or {}).values()),
                                     'style': mapdata.style_of(ext), 'items': mod['items'], 'example': mod['example']})
                rows.sort(key=lambda r: -r['uses'])
                self._json({'ready': s is not None, 'homes': rows})
            elif u.path == '/api/build/modules/joins':
                import housemodules
                self._json(housemodules.candidates(db, q.get('cell', ''), q.get('ref', ''), True, bool(q.get('walls'))))
            elif u.path == '/api/build/plan_from_cell/places':
                # the game's interiors the Workshop can build a plan from (scored in a background pass the
                # first time: ?all=1 lists every kit-built interior unscored), for "Plan from a place in the game"
                import planfrom
                self._json(planfrom.places(db) if q.get('all') else planfrom.gated(db))
            elif u.path == '/api/furnish/wallsurvey':
                # how the game hangs banners, tapestries and hangers (what with what, and where)
                import wallsurvey
                import kits
                ids = [x for x in (q.get('ids') or '').split(',') if x]
                if not ids:
                    ids = sorted({k for (t, k) in db.by_key if t in ('STAT', 'ACTI', 'LIGH') and wallsurvey.HANGY.search(k)
                                  and kits.game_uses(db, k) >= 3})[:400]
                self._json(wallsurvey.summary(db, ids))
            elif u.path == '/api/furnish/shelfsurvey':
                # how the game dresses bookshelves, shelves, tables, desks and counters: ?id=one model (with
                # its dressings), or ?style=furn_de_r / t_de_furnm (a part of the ID) for a summary of each
                import shelfsurvey
                if q.get('id'):
                    s = shelfsurvey.survey(db, q['id'])
                    return self._json(dict(shelfsurvey.summary_of(db, q['id']),
                                           dressings=[{'cell': d['cell'], 'purpose': d['purpose'],
                                                       'objects': [{k: v for k, v in o.items() if k != 'fp'} for o in d['objects']]}
                                                      for d in s['dressings'][:int(q.get('raw') or 20)]]))
                self._json(shelfsurvey.summary(db, shelfsurvey.models(db, q.get('style'))[:int(q.get('limit') or 40)]))
            elif u.path == '/api/furnish/containersurvey':
                # what the game's containers hold, by family, room kind and theme: ?family=barrel&kind=kitchen&theme=house
                import containersurvey
                self._json(containersurvey.summary(db, q.get('family'), q.get('kind'), q.get('theme')))
            elif u.path == '/api/furnish/arrangesurvey':
                # the game's set pieces: how it groups furniture in a room (arrangesurvey.py)
                import arrangesurvey
                s = arrangesurvey.ready(db)
                if not s:
                    return self._json({'busy': True, 'text': 'Surveying the game\'s rooms (a few minutes the first time)…'})
                self._json({'report': arrangesurvey.report(db), 'groups': s['groups'], 'cells': s['cells']})
            elif u.path == '/api/furnish/wealthsurvey':
                # how well off the game's homes are, by band (wealthsurvey.py): sets, density, hangings, values
                import wealthsurvey
                B = wealthsurvey.bands(db)
                if B is None:
                    return self._json({'ready': False, 'note': 'The wealth survey is running in the background (several minutes).'})
                self._json({'ready': True, 'bands': B, 'rules': {b: wealthsurvey.rule(db, b) for b in wealthsurvey.BANDS},
                            'report': wealthsurvey.report(db)})
            elif u.path == '/api/furnish/trades':
                # the classes and factions for "Furnish as: by trade or faction" (the band each lives in)
                import wealthsurvey
                self._json({'ready': wealthsurvey.trades(db) is not None, 'trades': wealthsurvey.trade_options(db),
                            'read_as': wealthsurvey.trade(db, q.get('text')) if q.get('text') else None})
            elif u.path == '/api/furnish/roomsurvey':
                # the room survey's numbers: themes (what a tavern, a shop, a temple, a guild, a manor
                # contain), clutter groups, and the room kinds
                import roomsurvey
                s = roomsurvey.ready(db)
                if not s:
                    return self._json({'ready': False, 'note': 'The room survey is running in the background (a few minutes).'})
                self._json({'ready': True, 'cells': s['cells'], 'themes': s['layout'].get('themes'), 'themes_text': roomsurvey.themes_report(db),
                            'clusters': s.get('clusters'), 'kinds': s['kinds']})
            elif u.path == '/api/populate/castsurvey':
                # who the game's people are, place by place (castsurvey.py): the whole survey once learnt
                import castsurvey
                import learning
                s = castsurvey.ready(db)
                self._json({'ready': s is not None, 'learning': learning.populate_pending(db) if s is None else [],
                            'survey': s if q.get('full') else ({k: s[k] for k in ('places', 'people', 'wealth_cuts')} if s else None)})
            elif u.path == '/api/populate/peoplesurvey':
                # where the game's people stand, by role and furniture (for Populate)
                import peoplesurvey
                self._json(peoplesurvey.summary(db))
            elif u.path == '/api/build/jointsurvey':
                # where the game's own places stand posts and columns, corner by corner
                import jointsurvey
                self._json(jointsurvey.summary(db, [q['style']] if q.get('style') else None))
            elif u.path == '/api/build/closuresurvey':
                # how the game closes the spaces round its stairs, style by style (closuresurvey.py)
                import closuresurvey
                if q.get('style'):
                    s = closuresurvey.survey(db, q['style'])
                    return self._json({'report': closuresurvey.report(db, [q['style']]),
                                       'columns': {sid: {'%d,%d,%d' % k: v for k, v in closuresurvey.column(db, q['style'], sid).items()}
                                                   for sid in (s or {}).get('stairs', {})}})
                self._json({'report': closuresurvey.report(db)})
            elif u.path == '/api/build/layoutsurvey':
                # how the game lays out and builds its interiors: room sizes, doorways, windows, columns,
                # whole-house layouts, per style family (or per kit with by=style); layoutsurvey.py
                import layoutsurvey
                by = 'style' if q.get('by') == 'style' else 'family'
                self._json({'report': layoutsurvey.report(db, by=by), 'summary': layoutsurvey.summary(db, by=by)})
            elif u.path == '/api/build/stairsurvey':
                # what the game's own places do round their stairs (style by style, and over all)
                import stairsurvey
                if q.get('raw') and q.get('style'):
                    return self._json(stairsurvey.survey(db, q['style'])[:int(q.get('raw') or 20)])
                self._json(stairsurvey.summary(db, [q['style']] if q.get('style') else None))
            elif u.path == '/api/dlg/options':
                self._json(dialogue.options(db))
            elif u.path == '/api/dlg/mine':
                self._json({'characters': dialogue.my_characters(db) if db.project else [],
                            'topics': dialogue.index(db, mine=True) if db.project else []})
            elif u.path == '/api/mcp/status':
                # coding agents (mcpserver.py): on or off, the address to give them, who has been using it
                import mcpserver
                port = self.server.server_address[1]
                r = mcpserver.status()
                r.update(address=mcpserver.address(port), port=port, python=sys.executable,
                         bridge=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mcp_stdio.py'))
                r['claude_code'] = mcpserver.claude_code(r['address'])      # (Connect Claude Code: there, and given the address?)
                self._json(r)
            elif u.path == '/api/ai/status':
                w = ai_writer()
                self._json({'local_model': w['model'], 'local_url': w['url']})
            elif u.path == '/api/changes':
                # (asked every second or so by each window: what the other windows changed since, and what a coding
                # agent is doing: mcpserver.activity_head)
                import mcpserver
                self._json(dict(editing.changes_since(int(q.get('since', 0))),
                                project=db.project.plugin if db.project else None, agent=mcpserver.activity_head(),
                                unsaved=bool(editing.unsaved(db)),          # (the title's *, in every window)
                                recovery=db._recovery(db.project) if db.project and db.state == 'ready' else None))
            elif u.path == '/api/scenes':
                # the mod's cutscenes (sent by programs such as the OpenMW Suite: bridge.py; played by scenes.py)
                import bridge
                self._json({'scenes': bridge.scenes(db) if db.project else [], 'lua_ok': bool(db.project and db.project.lua_allowed()),
                            'triggers': bridge.TRIGGERS})
            elif u.path == '/api/scenes/voicelen':
                # (a voice file's length, so a scene's line lasts as long as it is spoken: scenes.js)
                import scenes as _scn
                self._json({'secs': _scn.sound_length(db, q.get('path'))})
            elif u.path in ('/api/scenes/get', '/api/scenes/actors', '/api/scenes/anims', '/api/scenes/objects', '/api/scenes/effects'):
                # the scene maker (web/scenes.js): one scene whole; the people and creatures of a place; what an actor can play
                import bridge
                import scenes as _scn
                try:
                    if u.path == '/api/scenes/get':
                        self._json(bridge.get_scene(db, q.get('scene')))
                    elif u.path == '/api/scenes/objects':
                        self._json({'objects': _scn.place_objects(db, bridge.cell_key(json.loads(q['cell']) if q.get('cell', '').startswith('[') else q.get('cell')))})
                    elif u.path == '/api/scenes/effects':
                        self._json({'effects': _scn.effect_models(db), 'weathers': _scn.WEATHERS})
                    elif u.path == '/api/scenes/actors':
                        self._json({'actors': _scn.place_actors(db, bridge.cell_key(json.loads(q['cell']) if q.get('cell', '').startswith('[') else q.get('cell')))})
                    else:
                        ri = db.resolve_id(q.get('id') or '')
                        self._json({'groups': _scn.anim_groups(db, ri) if ri is not None else []})
                except editing.EditError as e:
                    self._json({'error': str(e)}, 400)
            elif u.path == '/api/bridge/asks':
                # (programs asking to connect, for the window's Allow: bridge.py; and those connected)
                import bridge
                self._json({'asks': bridge.asks(), 'programs': bridge.listing()})
            elif u.path == '/api/mcp/activity':
                # what coding agents did since a note, for the window to show and follow
                import mcpserver
                self._json(mcpserver.activity(int(q.get('since', 0))))
            elif u.path == '/api/project':
                p = db.project
                parent, sizes = {}, {}
                if p:
                    parent, _kids, _f = editing.activity(db)
                    sizes = editing.branch_sizes(db)
                log = [{'id': e.get('id'), 't': e.get('t'), 'text': editing.note_label(p, e.get('text'), e.get('id')), 'undone': e.get('undone', False),
                        'can_undo': bool(e.get('diff')) and not e.get('undone'),
                        'parent': parent.get(e.get('id')), 'inside': sizes.get(e.get('id'), 0), 'op': e.get('op')}
                       for e in (p.log[-500:] if p else [])]
                path = editing.plugin_path(db) if p else None
                saved = None
                try:
                    # (the mod's own file, written by Save only; the plugin is written again as the Workshop opens it)
                    saved = os.path.getmtime(p.path) if p and os.path.isfile(p.path) else None
                except OSError:
                    pass
                self._json({'project': db.project_summary(), 'log': log,
                            'changes': changes_list() if p else [], 'path': path, 'saved': saved})
            else:
                self._json({'error': 'not found'}, 404)
        except editing.Unsaved as e:
            self._json({'error': str(e), 'unsaved': e.kind}, 409)
        except editing.EditError as e:
            self._json({'error': str(e)}, 400)
        except Exception as e:
            if db.state != 'ready' or 'mmap closed' in str(e):
                # (a request still running when a reload began reads files the reload closed: the crawl test's
                # "ValueError: mmap closed or invalid" from Grow grass during Undo my changes. Say "still loading")
                return self._json({'error': 'Still loading, try again in a moment.'}, 503)
            # (a record index the page kept from before an Undo or a reload: "IndexError: list index out of range" said
            # nothing a modder could act on, the usability round 2026-11-04)
            if isinstance(e, IndexError) and 'index out of range' in str(e):
                return self._json({'error': "That record isn't there any more (undone, or the data was read again): find it again."}, 404)
            import traceback
            traceback.print_exc()
            self._json({'error': '%s: %s' % (type(e).__name__, e)}, 500)

    def do_POST(self):
        u = urlparse(self.path)
        if u.path == '/mcp':
            # a coding agent's request (the Model Context Protocol, mcpserver.py): its own key, never a web page
            import mcpserver
            return mcpserver.http(self, db, edit_lock, 'POST')
        if u.path.startswith('/bridge/'):
            import bridge
            return bridge.http(self, db, edit_lock, 'POST')
        n = int(self.headers.get('Content-Length') or 0)
        editing.ORIGIN.window = self.headers.get('X-Workshop-Window')       # (whose change this is: editing.CHANGES)
        # (a coding agent's action, or a script's request with no window of its own: refused while the mod has
        # unsaved changes, editing.commit; written straight in while it has none)
        _projmod.EXTERNAL.on = editing.ORIGIN.window in (None, '', 'agent')
        editing.request_started()
        if u.path == '/api/library/upload':
            # a file dropped into the Library, as it is (not JSON): kept with the others of the same drop
            import library
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            if n > 400 * 1024 * 1024:
                return self._json({'error': 'That file is too big (over 400 MB).'}, 400)
            try:
                return self._json(library.receive(q.get('batch', ''), q.get('name', ''), self.rfile.read(n)))
            except editing.EditError as e:
                return self._json({'error': str(e)}, 400)
        if u.path == '/api/library/icon':
            import library
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            try:
                with edit_lock:
                    return self._json(library.save_icon(db, q.get('id', ''), self.rfile.read(n)))
            except editing.EditError as e:
                return self._json({'error': str(e)}, 400)
        if u.path == '/api/release/dds':
            # (a DDS the page made of one of the mod's pictures, for the zip: web/ddsmake.js, release.dds_take)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            if n > 200 * 1024 * 1024:
                return self._json({'error': 'That picture is too big.'}, 400)
            try:
                return self._json(release.dds_take(db, q.get('file', ''), self.rfile.read(n)))
            except editing.EditError as e:
                return self._json({'error': str(e)}, 400)
        if u.path == '/api/pack/open':
            # a shared pack (a zip), as it is
            import pack
            if n > 400 * 1024 * 1024:
                return self._json({'error': 'That pack is too big (over 400 MB).'}, 400)
            try:
                with edit_lock:
                    return self._json(pack.open_pack(db, self.rfile.read(n)))
            except editing.EditError as e:
                return self._json({'error': str(e)}, 400)
        body = json.loads(self.rfile.read(n) or b'{}') if n else {}
        if u.path in ('/api/together/host', '/api/together/join', '/api/together/stop'):
            import together
            try:
                if u.path == '/api/together/host':
                    if together.active() and body.get('restart'):
                        together.stop(db, keep_auto=True)        # (again with a new address or a new code)
                    return self._json(together.host(db, edit_lock, body.get('name', ''), body.get('port'), body.get('public'),
                                                     bool(body.get('new_code'))))
                if u.path == '/api/together/stop':
                    return self._json(together.stop(db))
                if editing.unsaved(db):         # (joining opens their mod in place of this one)
                    if not body.get('discard'):
                        raise editing.Unsaved('Joining: your mod has unsaved changes.', 'leave')
                    with edit_lock:
                        editing.throw_away(db)          # ("Don't save")
                saved = load_settings().get('together_joined') or {}
                code = body.get('code') or saved.get('code', '')
                name = body.get('name') or saved.get('name', '')
                return self._json(dict(together.join(db, edit_lock, code, name, open_project_file), reload=True))
            except editing.Unsaved as e:
                return self._json({'error': str(e), 'unsaved': e.kind}, 409)
            except editing.EditError as e:
                return self._json({'error': str(e)}, 400)
        if u.path in ('/api/packs/sources', '/api/packs/look', '/api/packs/add'):
            import packshelf
            try:
                if u.path == '/api/packs/sources':
                    return self._json({'sources': packshelf.save_sources(body.get('sources'))})
                if u.path == '/api/packs/look':
                    return self._json(packshelf.look(body.get('source', 0), body.get('ref', '')))
                with edit_lock:
                    return self._json(packshelf.add(db, body.get('source', 0), body.get('ref', '')))
            except editing.EditError as e:
                return self._json({'error': str(e)}, 400)
        if u.path == '/api/pack/make':
            import pack
            pic = None
            if body.get('picture'):
                import base64
                try:
                    pic = base64.b64decode(str(body['picture']).split(',', 1)[-1])[:8 * 1024 * 1024]
                except ValueError:
                    pic = None
            try:
                data = pack.export(db, body.get('name'), body.get('prefabs') or [], body.get('brushes') or [], body.get('library') or [],
                                   body.get('description', ''), body.get('author', ''), pic)
                if body.get('share'):
                    # straight into a folder of the pack shelf (a synced one: everyone who has it sees it)
                    import packshelf
                    return self._json({'shared': packshelf.share(data, body.get('name') or 'My pack', body.get('share_to'))})
            except editing.EditError as e:
                return self._json({'error': str(e)}, 400)
            self.send_response(200)
            self.send_header('Content-Type', 'application/zip')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        try:
            # conflicts between plugins and a merged patch (conflicts.py): finding them (kept until the game is read
            # again), one record's versions side by side, the patch made (and, if asked, put last in the load order)
            if u.path in ('/api/conflicts', '/api/conflicts/compare', '/api/conflicts/patch'):
                import conflicts
                if db.state != 'ready':
                    return self._json({'error': 'The game data is still loading.'}, 400)
                try:
                    if u.path == '/api/conflicts':
                        r = dict(conflicts.find(db))
                        r['items'] = conflicts.describe(db, [dict(x) for x in r['items'][:int(body.get('limit') or 400)]])
                        return self._json(r)
                    if u.path.endswith('/compare'):
                        return self._json(conflicts.compare(db, int(body.get('i'))))
                    if body.get('preview'):
                        return self._json(conflicts.make_patch(db, preview=True))
                    with edit_lock:
                        r = conflicts.make_patch(db)
                        if r.get('records') and body.get('enable'):
                            import loadorder as lo_      # (not "loadorder": a local of that name would hide the module everywhere here)
                            order = [n for n in ((db.config or {}).get('content') or []) if n.lower() != conflicts.PATCH_NAME.lower()]
                            lo_.save(db, order + [conflicts.PATCH_NAME])
                            r['enabled'] = True
                        db.state = 'loading'
                        db.load_async()
                        return self._json(r)
                except (ValueError, OSError) as e:
                    return self._json({'error': str(e)}, 400)
                except Exception as e:
                    if type(e).__name__ == 'LoadOrderError':
                        return self._json({'error': str(e)}, 400)
                    raise
            # cleaning another plugin of its identical copies and empty place copies (cleaner.py): what it would
            # take out, doing it (a backup first, then the game data read again), and putting a backup back
            if u.path in ('/api/clean/plan', '/api/clean/apply', '/api/clean/restore'):
                import cleaner
                if db.state != 'ready':
                    return self._json({'error': 'The game data is still loading.'}, 400)
                try:
                    with edit_lock:
                        if u.path.endswith('/plan'):
                            return self._json(cleaner.summary(db, body.get('plugin')))
                        try:
                            r = cleaner.clean(db, body.get('plugin')) if u.path.endswith('/apply') else                                 cleaner.restore(db, body.get('plugin'), body.get('file'))
                        finally:
                            # (read again whenever the plugin's file was let go of for replacing, done or not; a
                            # request refused before that changes nothing and needs no reading again)
                            if getattr(db, 'cleaner_let_go', False):
                                db.cleaner_let_go = False
                                db.state = 'loading'
                                db.load_async()
                        return self._json(r)
                except ValueError as e:
                    return self._json({'error': str(e)}, 400)
            if u.path == '/api/reload':
                if db.state != 'loading':
                    db.state = 'loading'
                    db.load_async()
                return self._json({'ok': True})
            # the OpenMW button works even while (or because) the game data couldn't load
            if u.path in ('/api/openmw/settings', '/api/openmw/settings/open'):
                import omwsettings, esm
                userdir = (db.config or {}).get('userdir') or esm.openmw_userdir()
                if u.path.endswith('/open'):
                    # (settings.cfg in whatever Windows opens text files with; made empty first if there's none yet)
                    p = omwsettings.path_of(userdir)
                    if not os.path.isfile(p) and os.path.isdir(userdir):
                        open(p, 'w', encoding='utf-8').close()
                    if not os.path.isfile(p):
                        return self._json({'error': "OpenMW's settings folder wasn't found. Run the OpenMW Launcher once."}, 400)
                    if body.get('open', True):
                        osplat.open_path(p)
                    return self._json({'ok': True, 'path': p})
                try:
                    return self._json(omwsettings.write(userdir, openmw_info()['install'], body.get('changes') or []))
                except omwsettings.SettingsError as e:
                    return self._json({'error': str(e)}, 400)
            if u.path == '/api/openmw/start':
                editing.flush(db)           # (the plugin on disk before the game reads it)
                PLAY_COPY[0] = None
                r = start_openmw(body.get('mode', 'menu'), body.get('launch'))
                return self._json(dict(r, test_copy=bool(PLAY_COPY[0])))
            if u.path == '/api/launch':
                return self._json(save_launch(body))
            if u.path == '/api/openmw/pick':
                return self._json(pick_openmw())
            if u.path == '/api/adopt/pick':
                import adopt
                return self._json(adopt.pick_file(db, body.get('purpose') or 'open'))
            # help menu and settings (these work while the game data loads, too)
            if u.path == '/api/settings':
                r = helpinfo.set_settings(body)
                if body.get('openmw_reset') and db.state != 'loading':
                    db.state = 'loading'
                    db.load_async()
                return self._json(r)
            if u.path == '/api/report':
                return self._json(helpinfo.report(db, link, body.get('what', ''), body.get('page')))
            if u.path == '/api/open_place':
                where = {'projects': PROJECTS_DIR, 'backups': backups.BACKUP_DIR,
                         'reports': os.path.join(APP_DIR, 'reports'), 'app': APP_DIR,
                         'openmw': (db.config or {}).get('userdir')}.get(body.get('what'))
                if not where:
                    return self._json({'error': 'Unknown folder.'}, 400)
                return self._json(open_folder(where))
            if u.path == '/api/backups/clear':
                # (all but the newest few of this mod's backups deleted: the user's 30 copies of a 28 MB mod, 2026-11-06)
                if not db.project:
                    return self._json({'error': 'No mod is open.'}, 400)
                return self._json({'gone': backups.clear_old(db.project, int(body.get('keep') or 3))})
            if u.path == '/api/backups/now':
                # (the top bar's Save: the mod as it is now kept as a version, until the user removes it; what is
                # still waiting to be written goes out first)
                if not db.project:
                    return self._json({'error': 'No mod is open.'}, 400)
                editing.need_saved(db, 'Saving a version')     # (a version is the mod as saved)
                with _EditLock():
                    editing.flush(db)
                    f = backups.save_now(db.project, body.get('name') or '', bool(body.get('auto')))
                if not f:
                    return self._json({'error': 'This mod has nothing on disk yet: change something first.'}, 400)
                return self._json({'ok': True, 'file': os.path.basename(f)})
            if u.path == '/api/backups/remove':
                if not db.project:
                    return self._json({'error': 'No mod is open.'}, 400)
                try:
                    backups.remove(db.project, body.get('file', ''))
                except ValueError as e:
                    return self._json({'error': str(e)}, 400)
                return self._json({'ok': True})
            if u.path == '/api/backups/restore':
                if not db.project:
                    return self._json({'error': 'No mod is open.'}, 400)
                with _EditLock():
                    if editing.busy_with():
                        return self._json({'error': '%s: putting a backup back waits until it is done.' % editing.busy_with()}, 409)
                    if editing.unsaved(db):
                        if not body.get('discard'):
                            raise editing.Unsaved('Putting back an earlier version: your mod has unsaved changes.', 'leave')
                        editing.throw_away(db)
                    try:
                        _projmod.SOON.discard(db.project)      # (a mark saved later must not undo the restore)
                        backups.restore(db.project, body.get('file', ''))
                    except ValueError as e:
                        return self._json({'error': str(e)}, 400)
                    db.project = Project(db.project.path)     # (fresh, without the undo history of the old one)
                    db.state = 'loading'
                    db.load_async()
                return self._json({'ok': True})
            if db.state != 'ready':
                return self._json({'error': 'Still loading, try again in a moment.'}, 503)
            if u.path == '/api/models':
                # many models at once for the 3D world view: id -> shapes (or None)
                out, fx = {}, {}
                for rid in body.get('ids', [])[:200]:
                    m = model_for({'id': rid})
                    out[rid] = m.get('shapes')
                    # (its flames, smoke and sparks, for the view to run: partnif; people and creatures not yet)
                    if m.get('model') and m['model'] != 'body':
                        ri = db.resolve_id(rid)
                        if ri is not None and db.recs[ri][0] not in ('NPC_', 'CREA'):
                            e = fx_for(m['model'])
                            if e:
                                fx[rid] = e
                if fx:
                    out['$fx'] = fx
                return self._json(out)
            if u.path == '/api/clienterror':
                # a fault in the page, written to the log so "nothing happens" can be traced
                print('page error (%s, %s): %s' % (str(body.get('view') or '')[:40], str(body.get('where') or '')[:200],
                                                    str(body.get('msg') or '')[:2000].replace('\n', ' | ')))
                return self._json({'ok': True})
            if u.path == '/api/loadorder/check':
                info = loadorder.read(db)
                rows = {r['name'].lower(): r for r in info['enabled'] + info['available']}
                order = body.get('order') or []
                return self._json({'problems': loadorder.problems(order, rows),
                                   'sorted': loadorder.sort_masters(order, rows)})
            # sorting by rules (loadsort.py): the order sorted (not saved: the page shows it, Save writes it), and the
            # rules themselves, yours and the mlox files you pointed to
            if u.path == '/api/loadorder/sort':
                import loadsort
                info = loadorder.read(db)
                rows = {r['name'].lower(): r for r in info['enabled'] + info['available']}
                return self._json(loadsort.sort(body.get('order') or [], rows, learnt=_learnt_rules(rows)))
            if u.path == '/api/loadorder/paste':
                import pastecheck
                return self._json(pastecheck.check(db, str(body.get('text') or '')[:400000]))
            if u.path == '/api/loadorder/rules/export':
                import loadsort
                return self._json({'text': loadsort.as_mlox(loadsort.load()['rules'])})
            if u.path == '/api/datafolders/check':
                import datafolders
                d = datafolders.read(db)
                paths = [str(x) for x in body.get('order') or []]
                fixed = {i for i, x in enumerate(paths) for r in d['folders'] if r['fixed'] and r['path'] == x}
                return self._json(datafolders.check(paths, fixed))
            if u.path == '/api/datafolders/save':
                import datafolders
                try:
                    r = datafolders.save(db, [str(x) for x in body.get('raws') or []])
                except datafolders.DataOrderError as e:
                    return self._json({'error': str(e)}, 400)
                r['game_running'] = link.game_running()
                return self._json(r)
            if u.path == '/api/loadorder/rules':
                import loadsort
                if body.get('pick'):
                    try:
                        path = osplat.pick_file('A rules file (mlox_base.txt, mlox_user.txt)', None, ('Rules files', ['*.txt']))
                    except osplat.PickerOpen as e:
                        return self._json({'error': str(e)}, 400)
                    if path:
                        d = loadsort.load()
                        if path not in d['mlox']:
                            d['mlox'].append(path)
                        loadsort.save(d)
                elif 'rules' in body or 'mlox' in body:
                    d = loadsort.load()
                    d.update({k: body[k] for k in ('rules', 'mlox') if k in body})
                    loadsort.save(d)
                return self._json(loadsort.load())
            if u.path == '/api/loadorder/save':
                try:
                    r = loadorder.save(db, body.get('order') or [])
                except loadorder.LoadOrderError as e:
                    return self._json({'error': str(e)}, 400)
                r['game_running'] = link.game_running()
                # plugins ticked on at the end are just added to what is loaded; any other change
                # reads everything again in the new order (from the record cache)
                r.update(db.apply_order(r.pop('order')))
                return self._json(r)
            if u.path == '/api/link/arm':
                if body.get('id'):
                    link.arm_from_workshop(body['id'], body.get('name') or body['id'])
                else:
                    link.disarm_from_workshop()
                return self._json(link.status())
            if u.path == '/api/link/teleport':
                if not link.connected():
                    return self._json({'error': 'The game is not running from the Workshop. Use Play here first.'}, 400)
                link.teleport(body['cell'], float(body['x']), float(body['y']), float(body['z']),
                              float(body.get('yaw') or 0))
                return self._json({'ok': True})
            if u.path == '/api/test/watch':
                if link.refresh_watch(body.get('globals') or [], body.get('items') or []):
                    link.write_state(bump=False)
                return self._json({'ok': True})
            if u.path in ('/api/test/cmd', '/api/test/goto'):
                if not link.connected():
                    return self._json({'error': 'The game is not running from the Workshop. Use Play here first.'}, 400)
                if u.path == '/api/test/goto':
                    found = questtest.find_person(db, body.get('npc') or '')
                    if not found:
                        return self._json({'error': '%s isn\'t placed anywhere in the world.' % body.get('npc')}, 400)
                    key, name, p = found
                    x, y, z, yaw = questtest.spot_in_front(p)
                    link.teleport(key, x, y, z, yaw)
                    return self._json({'ok': True, 'place': name})
                verb, args = body.get('verb'), [a for a in (body.get('args') or []) if a is not None]
                need = {'journal': 2, 'stage': 2, 'finish': 2, 'reset': 1, 'global': 2, 'give': 2, 'take': 2, 'topic': 1, 'scene': 2}
                if verb not in need or len(args) < need[verb] or not str(args[0]).strip():
                    return self._json({'error': 'Unknown or incomplete test command.'}, 400)
                if verb in ('give', 'take') and db.resolve_id(str(args[0]).strip()) is None:
                    return self._json({'error': 'There is no item "%s".' % args[0]}, 400)
                if verb in ('give', 'take', 'global'):
                    link.refresh_watch(extra_globals=[args[0]] if verb == 'global' else [],
                                       extra_items=[args[0]] if verb != 'global' else [])
                return self._json({'seq': link.command(verb, *[str(a).strip() for a in args[:need[verb]]])})
            if u.path in ('/api/bridge/answer', '/api/bridge/remove'):
                # (the user's Allow / Not now for a program asking to connect, or removing one: bridge.py)
                import bridge
                if self.headers.get('X-Workshop-Window') in (None, '', 'agent') or str(self.headers.get('X-Workshop-Window')).startswith('bridge:'):
                    return self._json({'error': 'Only the Workshop window can answer this.'}, 403)
                if u.path == '/api/bridge/answer':
                    return self._json(bridge.answer(body.get('id'), bool(body.get('allow'))))
                return self._json({'programs': bridge.remove(str(body.get('name') or ''))})
            if u.path == '/api/quit':
                # from the launcher's Quit (the custom header keeps web pages from doing this)
                if self.headers.get('X-Workshop-Quit') != '1':
                    return self._json({'error': 'Not allowed.'}, 403)
                quit_soon(discard=self.headers.get('X-Workshop-Discard') == '1')
                return self._json({'ok': True})
            if u.path.startswith('/api/lua/'):
                import luascripts
                if u.path == '/api/lua/check':
                    return self._json({'problems': luascripts.check_text(body.get('text'), body.get('kind'))})
                if u.path == '/api/lua/new':
                    return self._json(luascripts.create(db, body.get('name'), body.get('template') or 'blank'))
                if u.path == '/api/lua/save':
                    return self._json(luascripts.save(db, body.get('name'), body.get('data') or {}))
                if u.path == '/api/lua/delete':
                    return self._json(luascripts.delete(db, body.get('name')))
            if u.path.startswith('/api/grass/'):
                import grass
                if u.path == '/api/grass/add':
                    return self._json(grass.add(db, body.get('items') or []))
                if u.path == '/api/grass/remove':
                    return self._json(grass.remove(db, [[float(v) for v in c[:3]] for c in body.get('circles') or []]))
                if u.path == '/api/grass/fill':
                    return self._json(grass.fill(db, body.get('cells') or [], int(body.get('thickness') or 5), body.get('ids')))
                if u.path == '/api/grass/clear':
                    return self._json(grass.clear(db, body.get('cells') or []))
                if u.path == '/api/grass/enable':
                    return self._json(groundcover_enable())
            if u.path == '/api/item/toench':
                # a spell copied to a new enchantment (cast when used, on strike, once, or constant), as the old editor did
                import items_ed
                return self._json(items_ed.spell_to_ench(db, body.get('id') or '', int(body.get('type', 2))))
            if u.path in ('/api/textio/export', '/api/textio/import'):
                # records as tab-separated text and back (textio.py); the import is one Undo, or a dry run first
                import textio
                if u.path == '/api/textio/export':
                    return self._json(textio.export(db, body.get('tag') or '', bool(body.get('mine'))))
                return self._json(textio.import_text(db, body.get('tag') or '', body.get('text') or '', bool(body.get('dry'))))
            if u.path == '/api/item/save':
                import items_ed
                return self._json(items_ed.save(db, body.get('id'), body.get('data') or {}))
            if u.path == '/api/spells/cost':
                return self._json({'cost': items.spell_cost(db, body.get('effects') or [], bool(body.get('constant')))})
            if u.path == '/api/ai/draft':
                try:
                    return self._json(assistant.draft(body))
                except ai.ToolError as e:
                    return self._json({'error': str(e)}, 400)
            if u.path == '/api/library/makeicon':
                # icons the game's way from a picture (library.py): the page made the PNGs of the right sizes
                import library
                return self._json(library.make_icon(db, body.get('name') or '', body.get('kind') or 'item', body.get('pictures') or [],
                                                    body.get('source') or ''))
            if u.path == '/api/populate/cast':
                # Populate: a proposed cast for a place (populate.py; nothing changes)
                import populate
                return self._json(populate.cast(db, body['cell'], body.get('params') or {}, body.get('keep') or [], body.get('seed')))
            if u.path == '/api/convo/say':
                # the tester: what a character says in a given state of the game (convo.py; nothing saved)
                import convo
                return self._json(convo.say(db, body['id'], body.get('state') or {}, body.get('topic'), body.get('cell')))
            if u.path == '/api/mcp/claudecode':
                # Settings › AI › Connect Claude Code: the Workshop's address into Claude Code's settings, for every folder
                import mcpserver
                return self._json(mcpserver.connect_claude_code(mcpserver.address(self.server.server_address[1])))
            if u.path in ('/api/mcp/turn', '/api/mcp/newkey'):
                import mcpserver
                return self._json(mcpserver.turn(body.get('on')) if u.path == '/api/mcp/turn' else mcpserver.new_key())
            if u.path == '/api/ai/lua':
                # a whole Lua script from a description, for the Lua editor (nothing saved)
                try:
                    return self._json(assistant.lua_script(body))
                except ai.ToolError as e:
                    return self._json({'error': str(e)}, 400)
            if u.path == '/api/ai/names':
                # the names a Write with AI request puts in quotes, found in this game or not (nothing saved)
                return self._json(assistant.names(body.get('brief') or ''))
            if u.path == '/api/ai/local/models':
                # the models a model app on this PC offers (Settings > AI)
                try:
                    return self._json({'models': ai.Assistant.local_models(body.get('url') or ai.LOCAL_URL)})
                except ai.ToolError as e:
                    return self._json({'error': str(e)}, 400)
            if u.path == '/api/ai/effectlua':
                # the Lua for a step of one of your own magic effects, from a description (nothing saved)
                try:
                    return self._json(assistant.effect_lua(body))
                except ai.ToolError as e:
                    return self._json({'error': str(e)}, 400)
            if u.path == '/api/extend/options':
                # add a room through a wall: the proposed room and its ghost pieces (extend.py; nothing is laid)
                import extend
                return self._json(extend.options(db, body['cell'], body.get('ref'), body.get('at'), body.get('w', 3), body.get('h', 3),
                                                 body.get('shift', 0), body.get('name')))
            if u.path == '/api/extend/sketch':
                # the furniture the furnish would lay in the ghost room, big pieces only (a scratch place, thrown away)
                import extend
                return self._json(extend.sketch(db, body['cell'], body.get('ref'), body.get('at'), body.get('w', 3), body.get('h', 3),
                                                body.get('shift', 0), body.get('name'), body.get('kind'), body.get('level')))
            if u.path == '/api/extend/removable':
                import extend
                return self._json(extend.removable(db, body['cell'], body.get('room')))
            if u.path == '/api/extend/edges':
                # Extend mode: every open face of every building piece of the place (adjacency.py; nothing is laid)
                import extend
                return self._json(extend.edges(db, body['cell']))
            if u.path == '/api/extend/candidates':
                # Extend mode: what the game joins to this face of this piece, with ghosts and patterns
                import extend
                return self._json(extend.candidates(db, body['cell'], body['ref'], body['side']))
            if u.path == '/api/extend/run':
                import extend
                return self._json(extend.run_ghost(db, body['cell'], body['ref'], body['rel'], body.get('n', 3)))
            if u.path == '/api/extend/close' and body.get('preview', True):
                import extend
                return self._json(extend.close(db, body['cell'], body.get('refs') or [], preview=True))
            if u.path == '/api/fixhere/options':
                # what the game stands at the joint pointed at (a piece, or a spot on the floor): read-only
                import fixhere
                return self._json(fixhere.options(db, body['cell'], body.get('ref'), body.get('at')))
            if u.path == '/api/place/check':
                # the health check of a place: the furnishing faults and the gap finder's findings in one
                # list, with markers and fixes (placecheck.py). It changes nothing, so it runs OUTSIDE the
                # editing lock: on a big house it takes a while, and while it ran under the lock every
                # Dress this, Add one thing and furnish waited behind it (the user: "Dress doesn't seem to
                # work anymore", with "Checking this place…" in the panel the whole time)
                import placecheck
                return self._json(placecheck.check(db, body['cell'], gaps=body.get('gaps', True)))
            if u.path == '/api/room/score':
                # how much each room of a place looks like one the game made: a number from 0 to 100 and the
                # terms behind it (roomscore.py). Read-only, so outside the editing lock like the health check;
                # fast (no mesh rays) unless asked otherwise; gaps only with fast off
                import roomscore
                return self._json(roomscore.score_place(db, body['cell'], fast=body.get('fast', True), gaps=body.get('gaps', False)))
            # (the land's preview and a town's or castle's plan change nothing: outside the editing lock. Under it, PIN2's
            # coast preview (40 s to 2 minutes on his computer) held up every mark, Clear marks, plan and mod switch behind
            # it, 2026-11-02)
            if u.path == '/api/land/plan/preview/stop':
                # (the busy chip's Stop: every land preview working now gives up at its next step)
                import landshapes
                return self._json(landshapes.stop_previews())
            import contextlib
            with contextlib.nullcontext() if u.path in ('/api/land/plan/preview', '/api/town/plan', '/api/castle/plan', '/api/wayup/look') else _EditLock():
                if u.path in WHOLE_MOD and editing.busy_with():
                    return self._json({'error': '%s: %s waits until it is done. Everything else works meanwhile.' % (
                        editing.busy_with(), 'Undo' if 'undo' in u.path or 'revert' in u.path else 'Redo' if 'redo' in u.path else 'switching mods')}, 409)
                if u.path == '/api/save':
                    # File > Save (Ctrl+S): the changes held in memory into the mod and its plugin (editing.save)
                    # (quest scripts an older Workshop wrote wrong are put right first: the fix reaches mods already made)
                    try:
                        import questmake
                        questmake.heal(db)
                    except Exception as e:
                        print('quest scripts not checked:', e)
                    try:
                        import myrecords
                        myrecords.heal(db)          # (a skill with no school written as "None": myrecords.heal)
                    except Exception as e:
                        print('records script not checked:', e)
                    return self._json(editing.save(db))
                if u.path == '/api/unsaved/drop':
                    # (Home's "Throw it away" for a mod that is not open: its recovery copy goes, the mod as last saved)
                    return self._json(drop_unsaved(body.get('name') or ''))
                if u.path == '/api/unsaved/rebuild':
                    # (big changes a session made and never saved, with no recovery copy: back from the history folder)
                    return self._json(editing.rebuild_from_history(db))
                if u.path == '/api/unsaved/recover':
                    return self._json(recover_unsaved())
                if u.path == '/api/unsaved/discard':
                    # (from the recovery prompt, with changes made since it came up: those are kept, and only the old
                    # copy is let go; "Throw them away" threw the newer work out with it, an audit 2026-11-26)
                    if body.get('old_only'):
                        # (the earlier session's copy on offer, and only it: this session's work stays)
                        info = db.project.recovery_info() if db.project else None
                        if info:
                            db.project.drop_earlier(info['path'])
                        return self._json({'ok': True, 'reload': False, 'kept': bool(editing.unsaved(db))})
                    return self._json({'ok': True, 'reload': throw_away_unsaved()})
                if u.path == '/api/doors/face':
                    # (Health check's "Set them at their doors": every made door's arrival at its partner's face)
                    return self._json({'set': doors.face_arrivals(db), 'summary': db.summary()})
                if u.path == '/api/doors/pair':
                    # (two doors picked in two windows lead to each other: web/twowin.js)
                    return self._json(doors.link_pair(db, body['cell_a'], body['ref_a'], body['cell_b'], body['ref_b']))
                if u.path == '/api/ref/relink':
                    r = doors.relink(db, body['cell'], body['ref'], body.get('target'), body.get('at'), bool(body.get('both')))
                    m = mapdata.cellmap(db, body['cell'])
                    m['relink'] = r
                    return self._json(m)
                if u.path == '/api/org/save':
                    return self._json(groups_ed.save(db, body.get('kind'), body.get('id'), body.get('data') or {}, bool(body.get('create'))))
                if u.path == '/api/global/save':
                    return self._json(groups_ed.save_global(db, body.get('id'), body.get('data') or {}, bool(body.get('create'))))
                if u.path == '/api/gmst/save':
                    return self._json(groups_ed.save_gmst(db, body.get('id'), body.get('value')))
                if u.path == '/api/assets/edit':
                    import assets
                    return self._json(assets.edit_texture(db, body.get('path'), body.get('how') or 'everywhere', body.get('i'),
                                                          open_it=body.get('open', True) is not False))
                if u.path == '/api/assets/open':
                    # (open again, in the picture editor: only a copy in the mod's own folder)
                    import assets
                    import library
                    f = body.get('file') or ''
                    base = os.path.normcase(os.path.abspath(library.data_dir(db)))
                    if not (os.path.isfile(f) and os.path.normcase(os.path.abspath(f)).startswith(base + os.sep)):
                        return self._json({'error': 'That file is not one of your mod\'s copies.'}, 400)
                    return self._json({'editor': assets._open(f)})
                if u.path == '/api/assets/giveback':
                    import assets
                    r = assets.give_back(db, body.get('path'))
                    _model_cache.pop((body.get('path') or '').lower().replace('\\', '/'), None)
                    _fx_cache.pop((body.get('path') or '').lower().replace('\\', '/'), None)
                    return self._json(r)
                if u.path == '/api/assets/export':
                    # a model out to Blender as a .glb (with blender: true, opened there too)
                    import assets
                    ri = int(body['i'])
                    r = assets.export_glb(db, db.recs[ri][5])
                    if body.get('blender'):
                        r['blender'] = assets.open_in_blender(r['file'])
                    return self._json(r)
                if u.path in ('/api/assets/blender', '/api/assets/showfile'):
                    # (only the Workshop's own exports)
                    import assets
                    f = body.get('file') or ''
                    if not (os.path.isfile(f) and os.path.normcase(os.path.abspath(f)).startswith(os.path.normcase(os.path.abspath(assets.EXPORTS)) + os.sep)):
                        return self._json({'error': 'That is not one of the Workshop\'s exports.'}, 400)
                    if u.path == '/api/assets/blender':
                        return self._json({'blender': assets.open_in_blender(f)})
                    osplat.show_in_folder(f)
                    return self._json({'ok': True})
                if u.path == '/api/assets/fx':
                    # the particle sliders in Model & textures (fxedit)
                    import assets
                    r = assets.fx_edit(db, body.get('i'), body.get('edits') or [], body.get('how') or 'everywhere', body.get('into'))
                    _model_cache.pop(r['path'], None)
                    _fx_cache.pop(r['path'], None)
                    return self._json(r)
                if u.path == '/api/assets/import':
                    import assets
                    r = assets.import_back(db, body.get('file'), body.get('how') or 'everywhere', body.get('i'), into=body.get('into'))
                    _model_cache.pop(r['path'], None)
                    _fx_cache.pop(r['path'], None)
                    return self._json(r)
                if u.path in ('/api/anim/retime', '/api/anim/adopt', '/api/anim/personadopt', '/api/anim/bringkf'):
                    import nifanim
                    try:
                        if u.path == '/api/anim/retime':
                            return self._json(nifanim.retime(db, body.get('i'), body.get('group'), body.get('factor', 1), body.get('how') or 'everywhere'))
                        if u.path == '/api/anim/personadopt':
                            return self._json(nifanim.person_adopt(db, body.get('i'), body.get('model') or ''))
                        if u.path == '/api/anim/bringkf':
                            import base64
                            data = base64.b64decode(body.get('data') or '')
                            if len(data) > 64 << 20:
                                return self._json({'error': 'That file is too big to be an animation.'}, 400)
                            return self._json(nifanim.bring_kf(db, body.get('i'), data, body.get('how') or 'everywhere'))
                        return self._json(nifanim.adopt(db, body.get('i'), body.get('from'), body.get('how') or 'everywhere'))
                    except ValueError as e:
                        return self._json({'error': str(e)}, 400)
                if u.path in ('/api/anim/blender', '/api/anim/motion'):
                    # one group's motion out to Blender (open: there too), and back from the file Blender saves
                    import animglb
                    import assets
                    try:
                        if u.path == '/api/anim/blender':
                            r = animglb.export_group(db, body.get('i'), body.get('group'))
                            if body.get('open'):
                                r['blender'] = animglb.open_in_blender(r['file'])
                            return self._json(r)
                        f = body.get('file') or ''
                        if not (os.path.isfile(f) and os.path.normcase(os.path.abspath(f)).startswith(os.path.normcase(os.path.abspath(assets.EXPORTS)) + os.sep)):
                            return self._json({'error': 'That is not one of the Workshop\'s exports.'}, 400)
                        return self._json(animglb.import_motion(db, body.get('i'), f, body.get('how') or 'everywhere'))
                    except ValueError as e:
                        return self._json({'error': str(e)}, 400)
                if u.path == '/api/anim/textkeys':
                    import nifanim
                    try:
                        return self._json(nifanim.save_keys(db, body.get('i'), body.get('keys') or [], body.get('how') or 'everywhere',
                                                            body.get('file'), body.get('group')))
                    except ValueError as e:
                        return self._json({'error': str(e)}, 400)
                if u.path == '/api/assets/fixtex':
                    import assets
                    r = assets.fix_texture(db, body.get('i'), body.get('name') or '', body.get('to') or '', body.get('how') or 'everywhere')
                    _model_cache.pop(r.get('path') or '', None)
                    _fx_cache.pop(r.get('path') or '', None)
                    return self._json(r)
                if u.path == '/api/region/save':
                    import regions
                    return self._json(regions.save(db, body.get('id'), body.get('data') or {}, bool(body.get('create'))))
                if u.path == '/api/cell/name':
                    return self._json(editing.name_cell(db, body.get('cell') or '', body.get('name') or ''))
                if u.path == '/api/region/assign':
                    import regions
                    return self._json(regions.assign(db, body.get('id') or '', body.get('cells') or []))
                if u.path == '/api/lev/save':
                    return self._json(levlists.save(db, body.get('id'), body.get('data') or {}, bool(body.get('create'))))
                if u.path == '/api/myeffects/save':
                    import myeffects
                    return self._json(myeffects.save(db, body.get('effect') or {}, body.get('old_id')))
                if u.path == '/api/myeffects/delete':
                    import myeffects
                    return self._json(myeffects.delete(db, body.get('id') or ''))
                if u.path == '/api/myrecords/save':
                    import myrecords
                    return self._json(myrecords.save(db, body.get('kind') or '', body.get('record') or {}, body.get('old_id')))
                if u.path == '/api/myrecords/example':
                    # one of the examples (Fishing, Piety, an aurora, a cursed chest...) made whole (examples.py)
                    import examples
                    return self._json(examples.make(db, body.get('key') or ''))
                if u.path == '/api/myrecords/try':
                    # ▶ Try it: the example's own test setup (what it needs, a chest put beside you...) saved and
                    # switched on, with where to start; the page then asks where (Play here)
                    import examples
                    t = examples.try_setup(db, body.get('key') or '')
                    cur = [x for x in test_setups()['list'] if x['name'] != t['name']]
                    save_test_setups({'list': [{k: v for k, v in t.items() if k not in ('where', 'how')}] + cur, 'on': t['name']})
                    return self._json({'setup': t['name'], 'where': t['where'], 'how': t['how'], 'items': t['items']})
                if u.path == '/api/myrecords/option':
                    import myrecords
                    return self._json(myrecords.set_option(db, body.get('name') or '', bool(body.get('value'))))
                if u.path == '/api/myrecords/delete':
                    import myrecords
                    return self._json(myrecords.delete(db, body.get('kind') or '', body.get('id') or ''))
                if u.path == '/api/record/flags':
                    # References Persist and Blocked, as ticks
                    return self._json({'i': editing.set_flags(db, int(body['i']), body.get('persistent'), body.get('blocked'))})
                if u.path == '/api/ref/props/many':
                    # ownership and/or lock given to every selected object (Apply to Selection), one Undo
                    import refprops
                    return self._json(refprops.save_many(db, body.get('refs') or [], body.get('data') or {}, body.get('parts') or []))
                if u.path == '/api/ref/props':
                    import refprops
                    r = refprops.save(db, body['cell'], body['ref'], body.get('data') or {})
                    m = mapdata.cellmap(db, body['cell'])
                    m['props'] = r
                    return self._json(m)
                if u.path == '/api/sounds/save':
                    import sounds_ed
                    return self._json(sounds_ed.save(db, body.get('id'), body.get('data') or {}, bool(body.get('create'))))
                if u.path == '/api/sounds/creature/save':
                    import sounds_ed
                    return self._json(sounds_ed.save_creature_sounds(db, body.get('id') or '', body.get('rows') or []))
                if u.path == '/api/place/settings':
                    places.save(db, body['key'], body.get('settings') or {})
                    return self._json(mapdata.cellmap(db, body['key']))
                if u.path == '/api/release/info':
                    return self._json(release.save_info(db, body))
                if u.path == '/api/release/fix':
                    return self._json(release.fix(db, body.get('action')))
                if u.path == '/api/release/package':
                    editing.need_saved(db, 'Packing the mod')       # (the zip takes the plugin from disk)
                    editing.flush(db)
                    return self._json(release.package(db, bool(body.get('dds'))))
                if u.path == '/api/release/clean_test':
                    r = clean_test(body)
                    return self._json(dict(r, test_copy=bool(PLAY_COPY[0])))
                if u.path == '/api/release/open':
                    editing._require_project(db)
                    return self._json(open_folder(release.releases_dir() if body.get('what') == 'releases' else release.extra_dir(db)))
                if u.path == '/api/script/attach':
                    return self._json(mwscript.attach(db, body.get('id'), body.get('target') or '', bool(body.get('detach'))))
                if u.path == '/api/script/check':
                    return self._json(mwscript.check(db, body.get('text') or '', body.get('id') or ''))
                if u.path == '/api/script/save':
                    return self._json(mwscript.save(db, body.get('id'), body.get('text') or '', bool(body.get('create'))))
                if u.path in ('/api/person/save', '/api/person/say', '/api/person/unsay', '/api/person/job', '/api/person/contents/save', '/api/person/rent'):
                    # the person card: wares, services, travel; a line in plain terms; a whole job; a container's
                    # contents (each one Undo)
                    import person
                    if u.path == '/api/person/contents/save':
                        return self._json(person.save_contents(db, body['id'], body.get('items') or []))
                    if u.path == '/api/person/save':
                        return self._json(person.save(db, body['id'], body.get('change') or {}))
                    if u.path == '/api/person/say':
                        return self._json(person.say_line(db, body))
                    if u.path == '/api/person/rent':
                        return self._json(person.rent_beds(db, body))
                    if u.path == '/api/person/unsay':
                        return self._json(person.remove_line(db, body['topic'], body['inam']))
                    return self._json(person.job(db, body))
                if u.path == '/api/npc/save':
                    return self._json(npc.save(db, body['id'], body['data']))
                if u.path == '/api/settle':
                    # what lies loose in a spot falls into place, as if with gravity (settle.py); the moves come
                    # back to be made as one Undo (/api/group/move)
                    import settle
                    return self._json(settle.settle(db, body.get('cell') or '', body.get('at'), float(body.get('radius') or 200),
                                                    body.get('refs') or None, float(body.get('max_drop') or 48), bool(body.get('tip'))))
                if u.path in ('/api/wayup', '/api/wayup/look'):
                    # a way up to a gate or a door: a level landing, then one even ramp to a road or to open ground, or
                    # from the spot given (gateway.py). look: only what it would be, changing nothing; else one Undo
                    import gateway
                    if u.path == '/api/wayup/look':
                        return self._json(gateway.make(db, str(body.get('cell') or ''), body.get('key'), body.get('to'), look=True))
                    with editing.operation('wayup'):
                        r = gateway.make(db, str(body.get('cell') or ''), body.get('key'), body.get('to'))
                        if not r.get('none'):
                            editing.commit(db, 'Made a way up to a %s' % ('gate' if r.get('half', 0) > 200 else 'door'))
                    return self._json(r)
                if u.path == '/api/setdown':
                    # the mod's loose things in the cells set on the ground (settle.set_down); the moves come back to
                    # be made as one Undo (/api/group/move)
                    import settle
                    return self._json(settle.set_down(db, [str(c) for c in (body.get('cells') or [])][:400], body.get('furniture') is not False))
                if u.path == '/api/land/marks':
                    import landsurvey
                    return self._json(landsurvey.set_marks(db, body.get('add') or [], body.get('remove') or [], bool(body.get('clear'))))
                if u.path == '/api/style/own':
                    # a style of your own made, changed, renamed or deleted (stylesurvey.own_edit)
                    import stylesurvey
                    return self._json(stylesurvey.own_edit(db, body.get('name') or '', body.get('new'), body.get('line'), body.get('like'),
                                                           body.get('prefabs'), bool(body.get('delete'))))
                if u.path in ('/api/style/add', '/api/style/remove'):
                    # your own additions to a style's palette (stylesurvey.added): not the mod, the Workshop's own file
                    import stylesurvey
                    f = stylesurvey.add_to if u.path == '/api/style/add' else stylesurvey.take_out
                    return self._json(f(db, body.get('theme') or '', body.get('id') or ''))
                if u.path == '/api/land/dress':
                    # the marked cells' land dressed as the game dresses the region's: rocks and cliffs, trees and plants,
                    # as one step (landdecor.py, cliffrocks.py)
                    import landdecor
                    amt = float(body.get('amount') or 1.0)
                    parts = body.get('parts') or {'rocks': amt, 'growth': amt}
                    return self._json(landdecor.dress_all(db, body.get('cells') or [], body.get('like') or '', parts,
                                                          body.get('seed'), body.get('outline'), body.get('brush') or ''))
                if u.path == '/api/land/cliff':
                    # a cliff along a drawn line: the region's cliff rocks chained along it, facing the drop (cliffline.py)
                    import cliffline
                    with editing.operation('cliff'):
                        return self._json(cliffline.lay(db, body.get('pts') or [], int(body.get('side') or 0), float(body.get('height') or 600),
                                                        body.get('like') or '', body.get('seed'), body.get('pieces') or None,
                                                        bool(body.get('raise')), float(body.get('amount') or 1.0),
                                                        clad=body.get('clad', True) is not False))
                if u.path == '/api/land/field':
                    # a farm or an orchard on a drawn outline (storydress.lay_field): fields of the region's crop in
                    # the culture's farm fence, or a loose grid of its fruit tree; one Undo. A blank culture is the
                    # nearest game town's; {look: true} only says which that is
                    import storydress
                    import learning
                    pts = body.get('pts') or []
                    culture = str(body.get('culture') or '')[:64]
                    if not culture and len(pts) >= 3:
                        # (the mod's own town beside it first, then the nearest of the game's)
                        culture = storydress.field_culture(db, pts)
                    if not culture and len(pts) >= 3 and not learning.town_pending(db):
                        import townplan
                        culture = townplan.nearest_culture(db, pts)
                    if body.get('look'):
                        return self._json({'culture': culture})
                    with editing.operation('field'):
                        r = storydress.lay_field(db, pts, culture or 'Hlaalu', 'orchard' if body.get('what') == 'orchard' else 'farm', body.get('seed'))
                    r['culture'] = culture or 'Hlaalu'
                    return self._json(r)
                if u.path == '/api/land/revert':
                    # everything the mod changed in the marked cells taken back, as one step
                    return self._json(editing.revert_cells(db, body.get('cells') or []))
                if u.path == '/api/land/raise':
                    # the marked cells raised into land as one piece (landrange.py)
                    import landrange
                    return self._json(landrange.raise_land(db, body.get('cells') or [], body.get('height', 512), body.get('coast', 6144),
                                                           body.get('rough', 1.0), body.get('paint', True) is not False,
                                                           body.get('region') or '', body.get('seed')))
                if u.path == '/api/land/plan':
                    # the shapes drawn on the land map, kept in the project (landshapes.py)
                    import landshapes
                    return self._json(landshapes.save_plan(db, body.get('plan') or {}))
                if u.path == '/api/land/plan/preview':
                    import landshapes
                    return self._json(landshapes.preview(db, body.get('cells') or [], body.get('plan') or {}))
                if u.path == '/api/land/fit':
                    # a town's or castle's outline fitted to the land round a marker (placeplan.fit_outline)
                    import placeplan
                    return self._json({'outline': placeplan.fit_outline(db, float(body['x']), float(body['y']), float(body.get('r') or 3600))})
                if u.path == '/api/land/clearable':
                    # how many objects "Clear what's there first" would take from the cells being made (standins.py)
                    import standins
                    return self._json(standins.count(db, body.get('cells') or []))
                if u.path == '/api/land/plan/apply':
                    import landshapes
                    import ledger
                    with editing.operation('land'), ledger.open(db, 'land', 'Land', opts={'cells': len(body.get('cells') or [])}):
                        return self._json(landshapes.apply(db, body.get('cells') or [], body.get('plan') or {}))
                if u.path == '/api/land/flow':
                    # the land map's flow overlay: where the rain runs on the marked cells (landshapes.flow_lines)
                    import landshapes
                    return self._json(landshapes.flow_lines(db, body.get('cells') or [], body.get('plan') or {}, bool(body.get('shaped'))))
                if u.path == '/api/land/texture':
                    # the marked cells textured by their slopes, the heights kept (landshapes.texture_only); preview
                    # draws them on the land map, else one Undo step
                    import landshapes
                    return self._json(landshapes.texture_only(db, body.get('cells') or [], body.get('plan') or {}, bool(body.get('preview'))))
                if u.path == '/api/land/heightmap/export':
                    # cells as a 16-bit greyscale PNG (heightmap.py); the page saves it
                    import heightmap
                    return self._json(heightmap.export_png(db, int(body['x0']), int(body['y0']), int(body['x1']), int(body['y1'])))
                if u.path == '/api/land/heightmap/info':
                    import heightmap
                    return self._json(heightmap.info(body.get('png') or ''))
                if u.path == '/api/land/heightmap/import':
                    import heightmap
                    return self._json(heightmap.import_png(db, body.get('png') or '', int(body['gx']), int(body['gy']), body.get('across'),
                                                           float(body.get('black', -2048)), float(body.get('white', 4096)),
                                                           float(body.get('blend', 2048)), bool(body.get('allow_settled')),
                                                           bool(body.get('paint'))))
                if u.path == '/api/land/shade':
                    import landshade
                    return self._json(landshade.shade(db, body.get('cells') or [], body.get('mode') or 'seams', body.get('strength', 1.0)))
                if u.path == '/api/land/edit':
                    return self._json(landscape.edit(db, body.get('cells') or [], body.get('keep_objects', True)))
                if u.path == '/api/group/move':
                    return self._json(groups.move(db, body.get('moves') or []))
                if u.path == '/api/group/building':
                    # every piece of the building this one belongs to (groups.building)
                    return self._json(groups.building(db, body.get('cell') or '', body.get('ref') or ''))
                if u.path == '/api/group/delete':
                    return self._json(groups.delete(db, body.get('refs') or []))
                if u.path == '/api/group/swap':
                    return self._json(groups.swap(db, body.get('refs') or [], body.get('id')))
                if u.path == '/api/group/restore':
                    return self._json(groups.restore(db, body.get('refs') or []))
                if u.path == '/api/testsetups':
                    return self._json(save_test_setups(body))
                if u.path == '/api/testsetups/give':
                    return self._json(give_setup(body))
                if u.path == '/api/saves/use':
                    return self._json(play_as(body))
                if u.path == '/api/group/place':
                    return self._json(groups.place(db, body.get('cell'), body.get('items') or [], body['x'], body['y'],
                                                   body.get('z'), float(body.get('yaw') or 0), body.get('label'),
                                                   bool(body.get('scattered'))))
                if u.path == '/api/group/copy':
                    return self._json({'items': groups.from_refs(db, body.get('refs') or [])})
                if u.path == '/api/prefabs/save':
                    items_ = body.get('items') or groups.from_refs(db, body.get('refs') or [])
                    return self._json(groups.save_prefab(db, body.get('name'), items_, body.get('source', '')))
                if u.path == '/api/prefabs/delete':
                    return self._json(groups.delete_prefab(body.get('name', '')))
                if u.path == '/api/build/give_outside':
                    # one of the game's buildings set down outdoors as an interior's outside, doors linked (one Undo)
                    import frombuilding
                    return self._json(frombuilding.give_outside(db, body.get('interior', ''), body.get('key', ''), body.get('cell'),
                                                                float(body['x']), float(body['y']), float(body['z']), float(body.get('yaw') or 0)))
                if u.path == '/api/build/copy_interior':
                    # one of the game's interiors for this building's shell, copied and linked to its door (one Undo)
                    import frombuilding
                    # (the source's architecture and doors only; furnished anew by the Workshop or left empty: never its decor)
                    import towninside
                    rooms_ = 'shells' if body.get('contents') in ('shells', 'empty', 'lights') else 'furnished'
                    o_ = frombuilding.copy_game_interior(db, body.get('cell', ''), body.get('ref', ''), body.get('template', ''),
                                                         body.get('name', ''), 'furnished', body.get('door'))
                    towninside.make_own(db, o_['key'], body.get('template', ''), rooms_)
                    editing.fold(db, 2, 'Copied %s for the building, %s' % (o_.get('name') or '', 'furnished anew' if rooms_ == 'furnished' else 'empty'))
                    return self._json(o_)
                if u.path.startswith('/api/bench/'):
                    # the prefab workbench (bench.py): kept, snapped, filled and checked; the world is not touched
                    import bench
                    pcs = body.get('pieces') or []
                    if u.path == '/api/bench/save':
                        return self._json(bench.save(body.get('name') or 'bench', body))
                    if u.path == '/api/bench/snaps':
                        return self._json(bench.snaps(db, pcs, body.get('id', ''), float(body.get('x') or 0), float(body.get('y') or 0),
                                                      float(body.get('z') or 0), body.get('skip')))
                    if u.path == '/api/bench/fill':
                        return self._json(bench.fill(db, pcs))
                    if u.path == '/api/bench/twins':
                        return self._json(bench.twins(db, body.get('ids') or []))
                    if u.path == '/api/bench/check':
                        return self._json(bench.check(db, pcs))
                if u.path == '/api/build/plans/save':
                    import plans
                    return self._json(plans.save_plan(body.get('name'), body.get('plan'), body.get('style'), body.get('options')))
                if u.path == '/api/build/plans/delete':
                    import plans
                    return self._json(plans.delete_plan(body.get('name', '')))
                if u.path == '/api/items/create':
                    return self._json(items.create_item(db, body))
                if u.path in ('/api/forge/setpreview', '/api/forge/set'):
                    # a whole set: what it would be, or made as one Undo (gearsets.py)
                    import gearsets
                    bw = body.get('between')
                    args = (body.get('look') or '', body.get('mat') or None, tuple(bw) if bw else None, body.get('stem') or '',
                            body.get('armor') or [], body.get('weapons') or [])
                    try:
                        if u.path.endswith('setpreview'):
                            return self._json({'pieces': gearsets.preview(db, *args, looks=body.get('looks') or {})})
                        return self._json(gearsets.make(db, *args, names=body.get('names') or {}, looks=body.get('looks') or {},
                                                        style=body.get('style') or {}))
                    except ValueError as e:
                        return self._json({'error': str(e)}, 400)
                if u.path == '/api/forge/make':
                    # one Forge piece with its look's enchantment left out, and its own model or skin, one Undo
                    import gearsets
                    try:
                        return self._json(gearsets.make_one(db, body))
                    except ValueError as e:
                        return self._json({'error': str(e)}, 400)
                if u.path == '/api/forge/wornfit':
                    import weaponfit
                    try:
                        return self._json(weaponfit.worn_save(db, body.get('lib') or '', body.get('model') or '', int(body.get('turn') or 0),
                                                              bool(body.get('flip')), float(body.get('size') or 1)))
                    except ValueError as e:
                        return self._json({'error': str(e)}, 400)
                if u.path == '/api/forge/fit':
                    # the fitted copy of your weapon model, into the Library (weaponfit.py)
                    import weaponfit
                    try:
                        return self._json(weaponfit.save(db, body.get('lib') or '', _weapon_type(body.get('type')), *_fit_args(body)))
                    except ValueError as e:
                        return self._json({'error': str(e)}, 400)
                if u.path == '/api/forge/textures':
                    # the pictures the pieces' models and worn parts use, for a skin (forgelooks.py)
                    import forgelooks
                    return self._json({'textures': forgelooks.textures(db, body.get('recs') or [])})
                if u.path in ('/api/forge/setplaces', '/api/forge/placeset'):
                    # a whole set into the world: where each piece would go, or all of it placed, one Undo (gearplaces.py)
                    import gearplaces
                    bw = body.get('between')
                    between = tuple(bw) if bw else None
                    try:
                        if u.path.endswith('setplaces'):
                            return self._json(gearplaces.set_places(db, body.get('ids') or [], body.get('mat') or None, between))
                        return self._json(gearplaces.place_set(db, body.get('ids') or [], body.get('lists') or {}, body.get('classes') or [],
                                                               body.get('sells') or [], body.get('mat') or None, between, body.get('name') or '',
                                                               body.get('people') or [], body.get('gives') or [], body.get('own_list') or None))
                    except ValueError as e:
                        return self._json({'error': str(e)}, 400)
                if u.path == '/api/forge/place':
                    # the piece into the world as chosen: lists, swaps, merchants' stock, one Undo (gearplaces.py)
                    import gearplaces
                    try:
                        return self._json(gearplaces.place(db, body.get('id') or '', body.get('lists') or [], body.get('swaps') or [], body.get('sells') or [],
                                                           body.get('gives') or [], body.get('own_list') or None))
                    except (ValueError, editing.EditError) as e:
                        return self._json({'error': str(e)}, 400)
                if u.path == '/api/forge/check':
                    import gearsurvey
                    bw = body.get('between')
                    try:
                        return self._json(gearsurvey.check(db, body.get('kind'), body.get('type'), body.get('mat') or None,
                                                           body.get('stats') or {}, tuple(bw) if bw else None))
                    except ValueError as e:
                        return self._json({'error': str(e)}, 400)
                if u.path.startswith('/api/spellgive/'):
                    # Give spells to people: everyone who fits, in their records or by a script (spellgive.py)
                    import spellgive
                    act = u.path.rsplit('/', 1)[1]
                    if act == 'preview':
                        return self._json(spellgive.preview(db, body.get('spells') or [], body.get('filters') or {}))
                    if act == 'give':
                        return self._json(spellgive.give(db, body.get('spells') or [], body.get('filters') or {},
                                                         body.get('mode') or 'records', body.get('label') or ''))
                    if act == 'remove':
                        return self._json(spellgive.remove_rule(db, int(body.get('n', -1))))
                    if act == 'refresh':
                        return self._json(spellgive.refresh(db))
                if u.path == '/api/spells/create':
                    return self._json(items.create_spell(db, body))
                if u.path == '/api/paths':
                    # (redrawn by Project Tamriel's rules: room pieces by their tiles, anything else from its floors)
                    r = pathgrid.redraw(db, body['cell'], spacing=body.get('spacing') or 'usual')
                    m = mapdata.cellmap(db, body['cell'])
                    m['made'] = r
                    return self._json(m)
                if u.path == '/api/paths/save':
                    r = pathgrid.save(db, body['cell'], body.get('pts') or [], body.get('edges') or [])
                    m = mapdata.cellmap(db, body['cell'])
                    m['saved'] = r
                    return self._json(m)
                if u.path.startswith('/api/library/'):
                    import library
                    act = u.path.rsplit('/', 1)[1]
                    if act == 'inspect':
                        return self._json(library.inspect_batch(body.get('batch', '')))
                    if act == 'import':
                        added = library.import_batch(db, body.get('batch', ''), body.get('name'),
                                                     body.get('up') or 'y', body.get('size'), body.get('kind') or 'static',
                                                     body.get('collision') or 'shape', body.get('object'),
                                                     {'light': body.get('light'), 'door_sound': body.get('door_sound'),
                                                      'reach': body.get('reach'), 'particles': body.get('particles')})
                        # (sorted as it comes in: "Armour › Helmet", or a group of your own)
                        if body.get('cat') or body.get('sub'):
                            library.set_group([a['id'] for a in added], body.get('cat'), body.get('sub'))
                            for a in added:
                                a['cat'], a['sub'] = (body.get('cat') or '').strip()[:40], (body.get('sub') or '').strip()[:40]
                        return self._json({'added': added})
                    if act == 'group':
                        return self._json({'changed': library.set_group(body.get('ids') or [], body.get('cat'), body.get('sub'))})
                    if act == 'record':
                        return self._json(library.make_record(db, body.get('id', ''), body.get('kind'), body.get('name')))
                    if act == 'remove':
                        library.remove(db, body.get('id', ''))
                        return self._json({'ok': True})
                    if act == 'sound':
                        # a Library sound: how loud / how far it carries, and its record for scripts
                        e = library.set_sound(db, body.get('id', ''), body.get('volume'), body.get('reach'))
                        if body.get('record'):
                            e = dict(e, made=library.make_sound(db, e['id']))
                        return self._json(e)
                    if act == 'attach':
                        # a sound playing where a selected object stands
                        r = library.make_sound_source(db, body.get('id', ''), commit=False)   # (one undo step with the placing)
                        p = [float(v) for v in body['p']]
                        rk = editing.place_ref(db, body['cell'], r['id'], [p[0], p[1], p[2], 0, 0, 0], 1.0,
                                               note='Added the sound "%s" here' % ((library.entry(body.get('id', '')) or {}).get('name') or r['id']))
                        return self._json({'id': r['id'], 'ref': rk})
                    if act == 'retexture':
                        return self._json(library.retexture_record(db, int(body['i']), body.get('mapping') or {}, body.get('name')))
                if u.path == '/api/brushes/save':
                    import scatter
                    return self._json(scatter.save_brush(db, body.get('brush') or {}))
                if u.path == '/api/brushes/delete':
                    import scatter
                    scatter.delete_brush(str(body.get('id') or ''))
                    return self._json({'ok': True})
                if u.path == '/api/brushes/import':
                    import scatter
                    added, skipped = scatter.import_brushes(db, body.get('data') or {})
                    return self._json({'added': added, 'skipped': skipped})
                if u.path == '/api/furnish':
                    import learning
                    import background
                    waiting = learning.pending(db)
                    if waiting:
                        # (not learnt yet: the page shows the progress and asks again when it is)
                        return self._json({'waiting': waiting, 'surveys': background.status()})
                    return self._json(furnish.furnish(db, body['cell'], body.get('plan'), walls=body.get('walls', True) is not False,
                                                      walls_only=bool(body.get('walls_only')), replace=bool(body.get('replace')),
                                                      level=body.get('level'), like=body.get('like') or None))
                if u.path == '/api/furnish/room':
                    # one room furnished the game's way (as its own kind, or as the kind asked for): one
                    # undoable change; a second call takes the room's earlier things out first
                    import random as _random
                    room_id = body.get('room')
                    if room_id is None and body.get('at'):
                        room_id = furnish.room_info(db, body['cell'], at=body['at'])['room']
                    if room_id is None:
                        return self._json({'error': 'That spot is in no room Auto-furnish can read.'}, 400)
                    if body.get('dress'):
                        # every dressable piece in the room dressed the game's way, as one undoable change
                        return self._json(furnish.furnish(db, body['cell'], room=int(room_id), dress_room=True, seed=_random.randrange(1 << 30)))
                    return self._json(furnish.furnish(db, body['cell'], room=int(room_id), purpose=body.get('purpose') or None,
                                                      replace=body.get('replace', True) is not False, seed=_random.randrange(1 << 30)))
                if u.path == '/api/furnish/piece':
                    # one placed piece dressed the game's way (a bookshelf's books, a table's dishes, a
                    # counter's wares, a planter's plant, a hearth's pots): one undoable change; a second
                    # call takes the earlier dressing off first and lays a fresh draw
                    import random as _random
                    if body.get('add'):
                        # one more thing on the piece, everything on it kept
                        return self._json(furnish.furnish(db, body['cell'], piece=body['ref'], add=True, replace=False, seed=_random.randrange(1 << 30)))
                    return self._json(furnish.furnish(db, body['cell'], piece=body['ref'], replace=True, seed=_random.randrange(1 << 30),
                                                      books=bool(body.get('books'))))
                if u.path == '/api/taste':
                    # mark one of the game's places as an example (or unmark it): the surveys that
                    # Auto-furnish goes by weigh it several times over, and run again in the background
                    import taste
                    import kits
                    key = (body.get('key') or '').lower()
                    if not key or not mapdata.cell_info(db, key):
                        return self._json({'error': 'No such place.'}, 400)
                    if body.get('on', True) and not kits.game_made(db, key):
                        return self._json({'error': 'Only the game\'s own places (or another mod\'s) can be examples: your mod\'s builds must not teach Auto-furnish its own habits.'}, 400)
                    lst = taste.mark(key, bool(body.get('on', True)))
                    return self._json({'ok': True, 'places': taste.listing(db), 'count': len(lst), 'weight': taste.WEIGHT})
                if u.path == '/api/build/interior':
                    return self._json(builder.build_house(
                        db, body.get('name'), body.get('style'), body.get('rooms') or [], body.get('doors'),
                        body.get('exit'), body.get('entrance'), body.get('lighting') or 'normal',
                        body.get('lights', True), body.get('door'), body.get('stairs'), body.get('floors_as') or 'auto',
                        planner=body.get('plan')))
                if u.path == '/api/build/from_building':
                    import frombuilding
                    return self._json(frombuilding.build(db, body.get('cell') or '', body.get('ref') or '', body.get('name'),
                                                         body.get('door') or None, body.get('style') or None,
                                                         int(body['floors']) if body.get('floors') else None,
                                                         body.get('tiles') or None, body.get('tolerance') or 'usual',
                                                         body.get('cellar') or None, int(body.get('seed') or 0),
                                                         body.get('lighting') or 'normal', body.get('lights', True) is not False,
                                                         body.get('route') or None, body.get('layout') or None))
                if u.path == '/api/build/groundfit':
                    # the ground fitted to a building outdoors, the way the game's meet theirs (groundfit.py)
                    import groundfit
                    return self._json(groundfit.fit(db, body.get('cell') or '', body.get('ref') or ''))
                if u.path == '/api/build/modules/fit':
                    # the game's buildings of a style laid over a volume of tiles (Plan a prefab, prefabplan.js)
                    import housemodules
                    return self._json(housemodules.fit_volume(db, body.get('style') or None, {'tiles': body.get('tiles') or []},
                                                              body.get('front') or 'S', kind=body.get('kind') or 'homes',
                                                              tolerance=body.get('tolerance') or 'usual', seed=body.get('seed')))
                if u.path == '/api/build/modules/join':
                    import housemodules
                    return self._json(housemodules.join(db, body.get('cell') or '', body.get('ref') or '', body.get('id') or '',
                                                        body.get('pose') or []))
                if u.path == '/api/build/outside':
                    import outside
                    return self._json(outside.for_rooms(db, body.get('style'), float(body.get('w') or 768), float(body.get('d') or 768)))
                if u.path == '/api/build/plan':
                    return self._json(builder.plan(db, body.get('style'), body.get('rooms') or [], body.get('stairs'), body.get('floors_as') or 'auto',
                                                   body.get('doors')))
                if u.path == '/api/build/stairspots':
                    # where the stairs could stand (the planner shades them while you move the stairs)
                    return self._json(builder.stair_spots(db, body.get('style'), body.get('rooms') or [], body.get('stairs'), body.get('doors')))
                if u.path == '/api/build/stairseed':
                    # a plan to grow from: the style's stairwell with a room at its foot and one at its head
                    return self._json(builder.stair_seed(db, body.get('style')))
                if u.path == '/api/build/fit':
                    # Fit together: the plan shuffled a little so the stairs sit better (nothing is built for keeps)
                    return self._json(builder.fit_together(db, body.get('style'), body.get('rooms') or [], body.get('stairs'),
                                                           body.get('doors'), body.get('floors_as') or 'auto'))
                if u.path == '/api/dlg/topic/new':
                    return self._json({'key': dialogue.create_topic(db, body.get('name'), int(body.get('kind') or 0))})
                if u.path == '/api/ruin/build':
                    # a dungeon (Dwemer ruin, cave, tomb, Daedric ruin) laid out, dressed, guarded and lived in as the
                    # game's own are (dwemer.py), one change
                    import dwemer
                    # (loot, creatures, lived in and water may be slider numbers, 0 among them: not "or" defaults)
                    got = lambda k, d: body.get(k) if body.get(k) not in (None, '') else d
                    return self._json(dwemer.build(db, body.get('name'), body.get('size') or 'medium', body.get('levels') or 'some',
                                                   body.get('twist') or 'branching', got('loot', 'usual'), got('creatures', 'usual'),
                                                   entrance=body.get('entrance'), outside_door=body.get('door') or None,
                                                   seed=body.get('seed') if body.get('seed') not in (None, '') else None,
                                                   occupants=got('occupants', 'auto'), kind=body.get('kind') or 'dwemer',
                                                   water=got('water', 'none'), entry_piece=got('entry', None), final_hall=got('final', None),
                                                   way=body.get('way') or 'down'))
                if u.path == '/api/land/places':
                    # places proposed for the marked cells at the game's rates and on its ground (placeplan.py)
                    import placeplan
                    return self._json(placeplan.propose(db, body.get('cells') or [], body.get('amounts') or {}, int(body.get('seed') or 1),
                                                        culture=body.get('culture') or ''))
                if u.path == '/api/land/roads':
                    # roads proposed between the plan's towns and the game's near the marked cells (landroads.py)
                    import landroads
                    return self._json(landroads.route(db, body.get('cells') or [], body.get('layers') or []))
                if u.path == '/api/land/rumours':
                    # the mod's dungeons in the marked cells talked of in its towns near, and quests where a band holds
                    # one (rumours.py); one change
                    import rumours
                    return self._json(rumours.build(db, body.get('cells') or [], int(body.get('seed') or 1)))
                if u.path == '/api/land/yardstick':
                    # the marked cells against the hand-made region they take after, layer by layer (yardstick.py)
                    import yardstick
                    return self._json(yardstick.report(db, body.get('cells') or [], body.get('like') or '', body.get('towns') or []))
                if u.path == '/api/land/folk':
                    # people by the roads and at the camps, the creatures of the land and the water, for the marked
                    # cells, as many as the game has (outfolk.py); one change
                    import outfolk
                    return self._json(outfolk.build(db, body.get('cells') or [], body.get('roads') or [], body.get('towns') or [],
                                                    [tuple(c[:2]) for c in body.get('camps') or [] if len(c) >= 2], int(body.get('seed') or 1),
                                                    max(0.0, min(3.0, float(body.get('amount') or 1.0))), body.get('culture') or ''))
                if u.path == '/api/land/places/build':
                    # the proposed dungeons built with the dungeon generator, one change
                    import placeplan
                    return self._json(placeplan.build_places(db, body.get('dungeons') or [], body.get('farms') or [], body.get('harbours') or [],
                                                             small=body.get('small') or [], labels=body.get('labels') or []))
                if u.path == '/api/ruin/preview':
                    # the layout those choices make, for the Dungeon tool's plan (nothing is written)
                    import dwemer
                    return self._json(dwemer.preview(db, body.get('kind') or 'dwemer', body.get('size') or 'medium', body.get('levels') or 'some',
                                                     body.get('twist') or 'branching', body.get('seed'), entry=body.get('entry'), final=body.get('final'),
                                                     way=body.get('way') or 'down'))
                if u.path == '/api/ruin/again':
                    import dwemer
                    return self._json(dwemer.again(db, body['cell'], body.get('seed') if body.get('seed') not in (None, '') else None))
                if u.path == '/api/populate/place':
                    # Populate: the cast made real, as new people placed (populate.py), one change
                    import populate
                    return self._json(populate.place(db, body['cell'], body.get('people') or [], body.get('own', True) is not False,
                                                     body.get('creatures') or [], body.get('loot') or [], bool(body.get('routines')),
                                                     bool(body.get('lived')), body.get('band') or ''))
                if u.path in ('/api/town/plan', '/api/town/make'):
                    # (towns wait for their surveys, learnt in the survey process: the page shows what and asks again)
                    import learning
                    lp = learning.town_pending(db, u.path == '/api/town/make' and bool(body.get('people', True)))
                    if lp:
                        return self._json({'learning': lp})
                if u.path == '/api/town/plan':
                    # a town planned in a culture's way inside an outline: streets and plots, nothing placed (townplan.py)
                    import townplan
                    out = body.get('outline') or []
                    if len(out) < 3:
                        return self._json({'error': "Draw the town's outline first."}, 400)
                    cult, opts_ = _town_culture(db, body, out)
                    import townbuild
                    pl = townbuild.planned(db, out, cult, int(body.get('seed') or 1), body.get('walls') or '', opts_)
                    pl['paint'] = sorted([list(p_) for p_ in townbuild._paint_set(pl)])   # (the road squares Make it paints)
                    if body.get('walls'):
                        # (its wall as it would be laid, for the map: townwalls.py)
                        import townwalls
                        pl['open_sea'] = bool((opts_ or {}).get('open_sea'))
                        pl['walls'] = townwalls.preview(db, pl, None if body['walls'] == 'auto' else body['walls'])
                    import towninside
                    pl['name'] = towninside.town_name(db, cult, int(body.get('seed') or 1))      # (the one Make it gives it, unless named)
                    return self._json(pl)
                if u.path == '/api/town/insides':
                    # the interiors and people of towns built with theirs left for later (the Land panel's third stage);
                    # look: only which towns wait, and how many doors each
                    import townbuild
                    if body.get('look'):
                        return self._json({'towns': townbuild.later_towns(db)})
                    import learning
                    lp = learning.town_pending(db, body.get('people') is not False)
                    if lp:
                        return self._json({'learning': lp})
                    rooms = 'shells' if body.get('rooms') == 'shells' else 'furnished'
                    with editing.operation('town'):
                        return self._json(townbuild.insides(db, body.get('names') or None, body.get('interiors') is not False,
                                                            body.get('people') is not False, rooms, int(body.get('reseed') or 0)))
                if u.path == '/api/town/make':
                    # the planned town built: the culture's own buildings on its plots, one change (townbuild.py)
                    import townplan
                    import townbuild
                    out = body.get('outline') or []
                    if len(out) < 3:
                        return self._json({'error': "Draw the town's outline first."}, 400)
                    cult, opts_ = _town_culture(db, body, out)
                    # (interiors: 'none', 'shells' (the building's architecture only) or 'furnished'; true = furnished)
                    iv = body.get('interiors')
                    inside = False if iv in (False, 'none') else 'shells' if iv == 'shells' else 'later' if iv == 'later' else True
                    with editing.operation('town'):
                        return self._json(townbuild.make(db, out, cult, int(body.get('seed') or 1), body.get('walls') or '',
                                                         body.get('dress') is not False, inside, body.get('people') is not False,
                                                         (body.get('name') or '').strip()[:40], opts_))
                if u.path in ('/api/castle/plan', '/api/castle/make'):
                    # a keep or castle in a culture's way (castle.py): planned for the map, or built as one change
                    import learning
                    # (the plan waits for the walls' and keeps' surveys alone; Make it for the quarters' too)
                    lp = learning.town_pending(db, body.get('people') is not False) if u.path == '/api/castle/make' else learning.castle_plan_pending(db)
                    if lp:
                        return self._json({'learning': lp})
                    import castle
                    out = body.get('outline') or []
                    if len(out) < 3:
                        return self._json({'error': "Draw the castle's outline first."}, 400)
                    args = (db, out, body.get('style') or 'Imperial', body.get('size') or 'medium', int(body.get('seed') or 1),
                            (body.get('name') or '').strip()[:40])
                    gate = body.get('gate')
                    gate = float(gate) if isinstance(gate, (int, float)) else None
                    # (toward: the middle of the town drawn beside it, for its gate, castle.plan)
                    tw_ = body.get('toward')
                    tw_ = [float(tw_[0]), float(tw_[1])] if isinstance(tw_, list) and len(tw_) >= 2 and all(isinstance(v, (int, float)) for v in tw_[:2]) else None
                    if u.path == '/api/castle/plan':
                        pl = castle.plan(*args, gate=gate, toward=tw_)
                        return self._json({k: pl.get(k) for k in ('style', 'size', 'seed', 'name', 'preview', 'rooms', 'fig', 'game', 'faults', 'gate', 'fort')})
                    with editing.operation('castle'):
                        return self._json(castle.make(*args, people=body.get('people') is not False, rooms=body.get('rooms') or 'furnished', gate=gate, toward=tw_))
                if u.path == '/api/castle/snap':
                    # a castle's outline with its near side on the town wall beside it (castle.snap_to_walls)
                    import castle
                    return self._json(castle.snap_to_walls(db, body.get('outline') or []))
                if u.path == '/api/place/built':
                    # how many building pieces a Make laid stand inside an outline: a town or castle stands there
                    # (first by the places ledger: the town or castle made at this outline, as many of its things as
                    # still stand; a place from before the ledger by where the pieces stand, as it was)
                    import townbuild
                    import ledger
                    pid = ledger.at(db, body.get('outline') or [], body.get('kind') or None) if body.get('kind') else None
                    if pid:
                        return self._json({'inside_n': len(ledger.pieces(db, pid)), 'id': pid})
                    away = [tuple(float(v) for v in a[:3]) for a in body.get('away') or () if len(a) >= 3]
                    return self._json({'inside_n': townbuild.made_inside(db, body.get('outline') or [], away)})
                if u.path == '/api/places':
                    # the made places the mod keeps a record of (ledger.py), newest first
                    import ledger
                    return self._json({'places': ledger.summary(db)})
                if u.path == '/api/places/drop':
                    # one made place taken away, whatever was built after it (look: only count)
                    import ledger
                    return self._json(ledger.drop(db, str(body.get('id') or ''), bool(body.get('look')), bool(body.get('ground'))))
                if u.path == '/api/places/again':
                    # one made town or castle taken away and made anew where it stood, with another seed: one Undo step
                    import ledger
                    import learning
                    lp = learning.town_pending(db, True)
                    if lp:
                        return self._json({'learning': lp})
                    with editing.operation('town'):
                        return self._json(ledger.again(db, str(body.get('id') or ''), body.get('seed')))
                if u.path == '/api/castle/remove':
                    # what a castle's Make it built, taken away, rooms and all (castle.remove)
                    import castle
                    import ledger
                    pid = ledger.at(db, body.get('outline') or [], 'castle')
                    if pid:
                        r_ = ledger.drop(db, pid, bool(body.get('look')))
                        return self._json(dict(r_, inside=1.0) if body.get('look') else r_)
                    return self._json(castle.remove(db, body.get('outline') or [], bool(body.get('look'))))
                if u.path == '/api/town/remove':
                    # what a town's Make it built, taken away (townbuild.remove; look: only count it)
                    import townbuild
                    import ledger
                    pid = ledger.at(db, body.get('outline') or [], 'town')
                    if pid:
                        r_ = ledger.drop(db, pid, bool(body.get('look')))
                        return self._json(dict(r_, inside=1.0) if body.get('look') else r_)
                    return self._json(townbuild.remove(db, body.get('outline') or [], bool(body.get('look'))))
                if u.path == '/api/lived/apply':
                    # make a place lived in: what people leave round its beds, fires, tables and work spots, as the
                    # game leaves it (livedin.py), one change
                    import livedin
                    return self._json(livedin.apply(db, body['cell'], body.get('band') or '', float(body.get('amount') or 1.0),
                                                    body.get('seed'), None, set(body['refs']) if body.get('refs') else None))
                if u.path == '/api/convo/build/save':
                    # the conversation builder: a tree of lines and answers, written back as the topic's lines
                    import convbuild
                    return self._json(convbuild.save(db, body['id'], body['topic'], body.get('tree') or {}))
                if u.path == '/api/dlg/line/save':
                    inam = dialogue.save_line(db, body['topic'], body['line'], body.get('where'))
                    return self._json({'inam': inam, 'topic': dialogue.topic(db, body['topic'])})
                if u.path == '/api/events/save':
                    # the whole sheet kept, one Undo, and its scripts written again
                    import eventsheet
                    return self._json(eventsheet.save(db, body.get('rows') or []))
                if u.path == '/api/events/check':
                    # rows checked as they're built, nothing kept
                    import eventsheet
                    return self._json({'problems': {str(r.get('id')): eventsheet.check_row(db, r) for r in (body.get('rows') or [])}})
                if u.path == '/api/dlg/result/check':
                    # a line's result script checked as the old editor did before saving it (mwscript.check_result)
                    return self._json(mwscript.check_result(db, body.get('text') or '', body.get('actor') or ''))
                if u.path == '/api/dlg/sharedby':
                    # who can say a line at all, by its speaker tests
                    return self._json(dialogue.shared_by(db, body.get('line') or {}))
                if u.path == '/api/dlg/topic/bulk':
                    # all of a topic's lines at once: my lines taken out, or every line deleted in my mod (one Undo)
                    n = dialogue.topic_bulk(db, body['topic'], body.get('action') or '')
                    return self._json({'n': n, 'topic': dialogue.topic(db, body['topic'])})
                if u.path == '/api/dlg/line/delete':
                    dialogue.delete_line(db, body['topic'], body['inam'])
                    return self._json({'topic': dialogue.topic(db, body['topic'])})
                if u.path == '/api/dlg/line/move':
                    dialogue.move_line(db, body['topic'], body['inam'], int(body['step']))
                    return self._json({'topic': dialogue.topic(db, body['topic'])})
                if u.path == '/api/quest/move':
                    # the quest Board: one move (what the player does to reach a stage), written as the game writes it
                    import questmake
                    return self._json(questmake.add_move(db, body['key'], body.get('move') or {}))
                if u.path == '/api/quest/pinmap':
                    # ☆ a quest pinned in this mod, to work on from the map
                    import questmap
                    return self._json(questmap.pin(db, body.get('key'), bool(body.get('on'))))
                if u.path in ('/api/quest/unstep', '/api/quest/unstage', '/api/quest/ring'):
                    # the quest maker: a step or a stage taken out, a spot to reach moved or resized (each one Undo)
                    import questmap
                    if u.path == '/api/quest/unstep':
                        return self._json(questmap.remove_step(db, body.get('key'), body.get('step') or {}))
                    if u.path == '/api/quest/unstage':
                        return self._json(questmap.remove_stage(db, body.get('key'), int(body.get('index'))))
                    return self._json(questmap.move_ring(db, body.get('key'), int(body.get('to')), body.get('center'), body.get('radius')))
                if u.path == '/api/quest/step':
                    # the quest maker on the map: a quest begun, or its next stage with the step that reaches it, one Undo
                    import questmap
                    return self._json(questmap.step(db, body))
                if u.path == '/api/quest/stage':
                    import questmake
                    return self._json(questmake.add_stage(db, body['key'], int(body['index']), body.get('text') or '', bool(body.get('finished'))))
                if u.path == '/api/quest/new':
                    import questmake
                    return self._json(questmake.new_quest(db, body.get('id') or '', body.get('title') or '', body.get('first') or ''))
                if u.path == '/api/roll':
                    import rollinside
                    return self._json(rollinside.roll(db, body.get('cell', ''), body.get('ref', ''), body.get('kind'), body.get('level'), body.get('until') or None,
                                                      body.get('cellar')))
                if u.path == '/api/roll/pick':
                    import rollinside
                    return self._json(rollinside.pick(db, body.get('cell', ''), body.get('ref', ''), body.get('key', '')))
                if u.path == '/api/roll/keep':
                    import rollinside
                    return self._json(rollinside.keep(db, body.get('cell', ''), body.get('ref', ''), body.get('key', ''), body.get('people') or 'move'))
                if u.path == '/api/roll/cancel':
                    import rollinside
                    return self._json(rollinside.cancel(db, body.get('cell', ''), body.get('ref', '')))
                if u.path == '/api/schedule/save':
                    import schedule
                    return self._json(schedule.save(db, body.get('id', ''), body.get('blocks') or [], body.get('home', '')))
                if u.path == '/api/land/newtex':
                    return self._json(landscape.new_texture(db, body.get('file', ''), body.get('name', '')))
                if u.path == '/api/land/tints':
                    editing._require_project(db)
                    import re as _re
                    # (six slots; an empty one keeps its place)
                    keep = []
                    for t in (body.get('tints') or [])[:6]:
                        c = str((t or {}).get('c') or '').lower()
                        ok = bool(_re.match(r'^#[0-9a-f]{6}$', c))
                        keep.append({'c': c if ok else '', 'n': str((t or {}).get('n') or '').strip()[:24] if ok else ''})
                    while keep and not keep[-1]['c']:
                        keep.pop()
                    db.project.land['tints'] = keep
                    db.project.save()
                    return self._json({'tints': keep})
                if u.path == '/api/quest/pin':
                    import questmake
                    return self._json(questmake.pin(db, body['key'], body.get('ids') or []))
                if u.path == '/api/dlg/quest/save':
                    key = dialogue.save_quest(db, body.get('id'), body.get('title'), body.get('stages') or [])
                    return self._json(dialogue.quest(db, key))
                if u.path == '/api/create/interior':
                    key = create.create_interior(db, body['template'], body.get('name'), body.get('contents', 'furnished'),
                                                 body.get('entrance'), body.get('door'))
                    return self._json({'ok': True, 'key': key})
                if u.path == '/api/create/npc':
                    return self._json(create.create_npc(db, body))
                if u.path == '/api/create/book':
                    return self._json(create.create_book(db, body))
                if u.path == '/api/create/container':
                    return self._json(create.create_container(db, body))
                if u.path == '/api/project/merge':
                    # another mod of yours folded into this one, as one change (merge.py)
                    import merge
                    # (or a plugin file, by its path: File > Merge a plugin file, read only, no mod made of it)
                    if body.get('preview'):
                        return self._json(merge.preview(db, body.get('name') or '', body.get('path')))
                    r = merge.merge(db, body.get('name') or '', body.get('resolve') or {}, body.get('path'))
                    r['disabled'] = None
                    if body.get('disable_other') and r.get('in_load_order'):
                        # the merged-in mod comes off the game's load order, or the game shows its places twice;
                        # then everything is read again in the new order, as Load order > Save does
                        info = loadorder.read(db)
                        order = [x['name'] for x in info['enabled'] if x['name'].lower() != r['plugin'].lower()]
                        editing.flush(db)
                        try:
                            loadorder.save(db, order)
                            r['disabled'] = r['plugin']
                            r['game_running'] = link.game_running()
                            db.state = 'loading'
                            db.load_async()
                        except loadorder.LoadOrderError as e:
                            r['disable_error'] = str(e)
                    return self._json(r)
                if u.path == '/api/undo_group':
                    # one operation's changes (a town's Make) and everything built on them, as one step
                    e = editing.undo_group(db, [int(i) for i in body.get('ids') or []], (body.get('label') or '')[:200])
                    return self._json({'ok': True, 'text': e['text'] if e else ''})
                if u.path == '/api/undo_entry':
                    # with everything built on it, unless asked to take back just this one
                    e = (editing.undo_entry if body.get('only') else editing.undo_branch)(db, int(body['id']))
                    return self._json({'ok': True, 'text': e['text'] if e else ''})
                if u.path == '/api/group':
                    # the toolbar's Group: open, or close into one Undo step (editing.group_open/close)
                    if body.get('on'):
                        return self._json({'ok': True, 'group': editing.group_open(db, body.get('name') or '')})
                    e = editing.group_close(db, body.get('name'))
                    return self._json({'ok': True, 'group': None, 'note': e['text'] if e else None})
                if u.path == '/api/fold':
                    # the last n changes become one named Undo step (the object window's Save: the record,
                    # the spot and the ownership go through their own routes, then fold into one)
                    e = editing.fold(db, int(body.get('n', 0)), body.get('note') or 'Edited an object')
                    return self._json({'ok': True, 'depth': editing.undo_depth(db), 'redo_depth': editing.redo_depth(db),
                                       'note': e['text'] if e else None})
                if u.path == '/api/undo':
                    undone = editing.undo(db, body.get('to'))
                    return self._json({'ok': True, 'undone': [editing.note_label(db.project, n) for n in undone],
                                       'depth': editing.undo_depth(db), 'redo_depth': editing.redo_depth(db),
                                       'touched': editing.touched(db)})
                if u.path == '/api/redo':
                    redone = editing.redo(db)
                    return self._json({'ok': True, 'redone': editing.note_label(db.project, redone),
                                       'depth': editing.undo_depth(db), 'redo_depth': editing.redo_depth(db),
                                       'touched': editing.touched(db)})
                if u.path in ('/api/project/new', '/api/project/open', '/api/project/adopt', '/api/project/close'):
                    if editing.unsaved(db):
                        if not body.get('discard'):
                            raise editing.Unsaved(('Closing your mod' if u.path == '/api/project/close' else 'Opening another mod')
                                              + ': your mod has unsaved changes.', 'leave')
                        editing.throw_away(db)          # ("Don't save": the mod's files stay as they were saved)
                    _end_together()
                    editing.flush(db)       # (the mod being left is written out first)
                if u.path == '/api/project/saveas':
                    # the Construction Set's Save As: the changes go into a new .esp or .omwaddon, the active file from now on
                    import adopt
                    r = adopt.save_as(db, body.get('name') or '', body.get('ext') or '.esp', bool(body.get('overwrite')))
                    s = load_settings()
                    s['project'] = os.path.relpath(db.project.path, APP_DIR)        # (work carries on in the copy)
                    save_settings(s)
                    import background
                    background.project_path[0] = db.project.path
                    db.state = 'loading'
                    db.load_async()         # (the new file is shown from the project; the old name is gone from the content list)
                    return self._json(r)
                if u.path == '/api/project/adopt':
                    # an existing .esp or .omwaddon becomes the mod itself, saved into from now on (adopt.py)
                    import adopt
                    r = adopt.adopt(db, body.get('path') or '')
                    p = r.pop('project')
                    s = load_settings()
                    s['project'] = os.path.relpath(p.path, APP_DIR)
                    save_settings(s)
                    db.project = p
                    import background
                    background.project_path[0] = p.path
                    db.state = 'loading'
                    db.load_async()         # (the file comes off the load order and is shown from the project instead)
                    r['reload'] = True
                    return self._json(r)
                if u.path == '/api/project/new':
                    p = Project.create(body.get('name', 'MyMod'), body.get('author', ''), body.get('description', ''))
                    s = load_settings()
                    s['project'] = os.path.relpath(p.path, APP_DIR)
                    save_settings(s)
                    db.project = p
                    db.state = 'loading'
                    db.load_async()     # reload so the new plugin is excluded and overlaid
                    return self._json({'ok': True, 'reload': True})
                if u.path == '/api/project/open':
                    path = os.path.join(PROJECTS_DIR, os.path.basename(body['name']) + '.json')
                    s = load_settings()
                    s['project'] = os.path.relpath(path, APP_DIR)
                    save_settings(s)
                    _projmod.save_pending()
                    db.project = Project(path)
                    db.state = 'loading'
                    db.load_async()
                    return self._json({'ok': True, 'reload': True})
                if u.path == '/api/project/close':
                    # File > Close: no mod open, as on a first start; nothing is deleted (a tester, 2026-11-28: "you have
                    # create but no close")
                    s = load_settings()
                    s.pop('project', None)
                    save_settings(s)
                    _projmod.save_pending()
                    import background
                    background.project_path[0] = None
                    db.project = None
                    db.state = 'loading'
                    db.load_async()     # (the mod's plugin goes back to being read as the load order has it)
                    return self._json({'ok': True, 'reload': True})
                if u.path == '/api/project/enable':
                    editing.need_saved(db, 'Adding it to the load order')      # (the game loads the file as saved)
                    return self._json(enable_in_cfg())
                if u.path == '/api/mods/show':
                    # Explorer at a mod's plugin file (My mod > Show folder, and each row of Your mods)
                    import modfiles
                    return self._json(modfiles.show(db, body.get('name')))
                if u.path == '/api/mods/delete':
                    # a mod you no longer want: to the Recycle Bin, and out of the load order
                    import modfiles
                    return self._json(modfiles.delete(db, body.get('name') or '', bool(body.get('plugin_too', True))))
                if u.path == '/api/play':
                    editing.flush(db)
                    r = play(body)
                    return self._json(dict(r, test_copy=bool(PLAY_COPY[0])) if isinstance(r, dict) else r)
                if u.path == '/api/edit':
                    return self._json({'i': editing.edit_record(db, int(body['i']), body['changes'])})
                if u.path == '/api/duplicate':
                    return self._json({'i': editing.duplicate_record(db, int(body['i']), body['id'])})
                if u.path == '/api/contents':
                    # a container's contents, edited in its window over the 3D view (objwin.js)
                    return self._json({'i': editing.set_contents(db, int(body['i']), body.get('items') or [])})
                if u.path == '/api/revert':
                    return self._json({'i': editing.revert_record(db, int(body['i']))})
                if u.path == '/api/scenes/trigger':
                    import bridge
                    return self._json(bridge.set_trigger(db, body.get('scene'), body.get('trigger')))
                if u.path in ('/api/scenes/save', '/api/scenes/check'):
                    # (the scene maker's Save and Check: as a connected program's scene, checked, with Undo)
                    import bridge
                    if u.path == '/api/scenes/check':
                        return self._json({'problems': bridge.check_scene(db, body.get('scene'))})
                    return self._json(bridge.put_scene(db, body.get('scene')))
                if u.path == '/api/scenes/delete':
                    import bridge
                    return self._json(bridge.drop_scene(db, body.get('scene')))
                if u.path == '/api/ref/move':
                    editing.move_ref(db, body['cell'], body['ref'], [float(v) for v in body['p']], body.get('s'))
                    return self._json(mapdata.cellmap(db, body['cell']))
                if u.path == '/api/ref/delete':
                    editing.delete_ref(db, body['cell'], body['ref'])
                    return self._json(mapdata.cellmap(db, body['cell']))
                if u.path == '/api/ref/place':
                    p = [None if v is None else float(v) for v in body['p']]
                    if body.get('surface') and p[2] is not None:
                        # dropped in the 3D view: rest the object's bottom on the spot that was pointed at
                        b = mapdata.object_bounds(db, db.resolve_id(body['id']))
                        p[2] -= (b[2] if b else 0.0) * float(body.get('s') or 1.0)
                    rk = editing.place_ref(db, body['cell'], body['id'], p, float(body.get('s') or 1.0),
                                           body.get('cut'))
                    m = mapdata.cellmap(db, body['cell'])
                    m['placed'] = rk
                    return self._json(m)
                if u.path == '/api/fixit/apply':
                    import fixit
                    r = fixit.apply(db, body['cell'], body.get('ops') or [], body.get('label'))
                    m = mapdata.cellmap(db, body['cell'])
                    m['changed'] = r['changed']
                    return self._json(m)
                if u.path == '/api/extend/apply':
                    # the plan grows by the room and its doorway; only they are laid; the room is furnished
                    import extend
                    return self._json(extend.apply(db, body['cell'], body.get('ref'), body.get('at'), body.get('w', 3), body.get('h', 3),
                                                   body.get('shift', 0), body.get('name'), body.get('furnish', True) is not False,
                                                   body.get('level'), body.get('purpose')))
                if u.path == '/api/extend/remove':
                    # a room of the plan taken out: its pieces and things go, the wall closes again, one change
                    import extend
                    return self._json(extend.remove(db, body['cell'], body.get('room')))
                if u.path == '/api/extend/lay':
                    # Extend mode: pieces laid as one undo step (each click one step; Esc folds them)
                    import extend
                    return self._json(extend.lay(db, body['cell'], body.get('items') or [], body.get('label')))
                if u.path == '/api/extend/fold':
                    import extend
                    return self._json(extend.fold(db, body.get('n', 0), body.get('note') or 'Extended the place'))
                if u.path == '/api/extend/close':
                    import extend
                    return self._json(extend.close(db, body['cell'], body.get('refs') or [], preview=False))
                if u.path == '/api/fixhere/apply':
                    # Fix here: the game's answer at one joint laid as one change, or at every joint of the
                    # place in the same situation (fixhere.py)
                    import fixhere
                    import fixit
                    if body.get('everywhere'):
                        r = fixhere.everywhere(db, body['cell'], body['key'], body['ans'], body.get('label'))
                    else:
                        r = fixit.apply(db, body['cell'], body.get('ops') or [], body.get('label'))
                    m = mapdata.cellmap(db, body['cell'])
                    m['changed'] = r['changed']
                    m['spots'] = r.get('spots')
                    return self._json(m)
                if u.path == '/api/fixit/doorframes':
                    # bare doorways in a place built before the Workshop knew the style's door frame: the
                    # frame in each, then the columns that were only covering the wall ends out again
                    import fixit
                    ops_ = fixit.frameless_doorways(db, body['cell'])
                    n_, k_ = len(ops_), 0
                    if ops_:
                        fixit.apply(db, body['cell'], ops_, commit=False)
                        db.sync_project()
                        c_, _refs = editing._cell(db, body['cell'])
                        k_ = builder._trim_columns(db, body['cell'], c_, None, slow=40)
                        editing.commit(db, 'Put door frames in %d doorway%s in %s%s' % (
                            n_, '' if n_ == 1 else 's', editing.cell_label(db, body['cell']),
                            ' and took out %d column%s' % (k_, '' if k_ == 1 else 's') if k_ else ''))
                    m = mapdata.cellmap(db, body['cell'])
                    m['frames'], m['removed'] = n_, k_
                    return self._json(m)
                if u.path == '/api/fixit/spare':
                    # posts and columns your mod put in that close nothing: out, as one change
                    editing._require_project(db)
                    c_, _refs = editing._cell(db, body['cell'])
                    n_ = builder._trim_columns(db, body['cell'], c_, None, slow=40)
                    if n_:
                        editing.commit(db, 'Took out %d spare column%s in %s' % (n_, '' if n_ == 1 else 's', editing.cell_label(db, body['cell'])))
                    m = mapdata.cellmap(db, body['cell'])
                    m['removed'] = n_
                    return self._json(m)
                if u.path == '/api/fixit/all':
                    import fixit
                    r = fixit.fix_all(db, body['cell'])
                    m = mapdata.cellmap(db, body['cell'])
                    m['changed'], m['left'] = r['changed'], r['left']
                    return self._json(m)
                if u.path in ('/api/scriptable/plan', '/api/scriptable/group'):
                    # a group of statics, whatever their records: what it holds, and all of them made activators
                    import scriptable
                    if u.path.endswith('/plan'):
                        return self._json(scriptable.plan(db, body.get('refs'), body.get('where') or '', body.get('cell') or ''))
                    return self._json(scriptable.make_group(db, body.get('refs'), body.get('where') or '', body.get('cell') or '',
                                                            body.get('script') or '', body.get('write')))
                if u.path == '/api/scriptable':
                    import scriptable
                    return self._json(scriptable.make(db, body.get('id') or '', body.get('refs'), body.get('where') or '',
                                                      body.get('cell') or '', body.get('script') or '', body.get('write')))
                if u.path == '/api/ref/swap':
                    editing.swap_ref(db, body['cell'], body['ref'], body['id'])
                    return self._json(mapdata.cellmap(db, body['cell']))
                if u.path == '/api/ref/secret':
                    made = editing.secret_ref(db, body['cell'], body['ref'], body.get('kind') or 'door')
                    return self._json(dict(mapdata.cellmap(db, body['cell']), made=made))
                if u.path == '/api/ref/restore':
                    editing.restore_ref(db, body['cell'], body['ref'])
                    return self._json(mapdata.cellmap(db, body['cell']))
                if u.path.startswith('/api/secret/'):
                    # secret entrances: a door to somewhere, an ordinary object again, a rotating or sliding panel
                    import mechanism
                    return self._json(mechanism.api(db, u.path, body))
            self._json({'error': 'not found'}, 404)
        except editing.Unsaved as e:
            self._json({'error': str(e), 'unsaved': e.kind}, 409)
        except editing.EditError as e:
            self._json({'error': str(e)}, 400)
        except Exception as e:
            if db.state != 'ready' or 'mmap closed' in str(e):
                # (a request still running when a reload began reads files the reload closed: the crawl test's
                # "ValueError: mmap closed or invalid" from Grow grass during Undo my changes. Say "still loading")
                return self._json({'error': 'Still loading, try again in a moment.'}, 503)
            # (a record index the page kept from before an Undo or a reload: "IndexError: list index out of range" said
            # nothing a modder could act on, the usability round 2026-11-04)
            if isinstance(e, IndexError) and 'index out of range' in str(e):
                return self._json({'error': "That record isn't there any more (undone, or the data was read again): find it again."}, 404)
            import traceback
            traceback.print_exc()
            self._json({'error': '%s: %s' % (type(e).__name__, e)}, 500)


_model_cache = {}


def _weapon_type(t):
    """A Forge weapon type (gearsurvey's id, 'LongBlade1H') or the game's number, as the game's number."""
    import gearsurvey
    ids = [w[0] for w in gearsurvey.WEAPON_TYPES]
    if t in ids:
        return ids.index(t)
    try:
        return int(t)
    except (TypeError, ValueError):
        raise ValueError('Not a weapon type: %s' % t)


def _fit_args(q):
    """(flip, turn, grip, size) from a query or a body; a missing one is the Workshop's guess."""
    f = q.get('flip')
    num = lambda k: float(q[k]) if q.get(k) not in (None, '') else None
    return (None if f in (None, '') else str(f).lower() in ('1', 'true', 'yes'), int(float(q.get('turn') or 0)), num('grip'), num('size'))


def model_for(q):
    """3D model of a record (by index i or id) for the preview, with resolved texture paths."""
    from esm import iter_subrecords, zstr
    from nif import mesh_from_nif
    if q.get('model') and not q.get('i') and not q.get('id'):
        # a model file itself (one in the Library, before anything uses it)
        model = q['model']
        if '..' in model:
            return {'error': 'Unknown model'}
        path = 'meshes/' + model.lower().replace('\\', '/')
        raw = db.meshes.read(path)
        shapes = mesh_from_nif(raw) if raw else None
        for s in shapes or []:
            s['tex'] = db.meshes.texture_path(s['tex'])
        fx = fx_for(model) if raw else None
        # (an effect alone, made from Blender's particles, has no shapes: its particles are what is drawn)
        return {'model': model, 'shapes': shapes or [], 'fx': fx} if shapes or fx else {'error': 'This model could not be read.', 'model': model}
    ri = int(q['i']) if q.get('i') else db.resolve_id(q.get('id', ''))
    if ri is None:
        return {'error': 'Unknown object'}
    r = db.recs[ri]
    _t, _f, data = db.files[r[3]].record_at(r[4])
    if r[0] == 'NPC_':
        # a person: their race's body, head and hair, with what they wear
        key = 'npc|' + r[1].lower() + '|%d' % ri
        if key not in _model_cache:
            import npcbody
            try:
                _model_cache[key] = npcbody.npc_body(db, ri)
            except Exception as e:
                # (said in the log: a person drawn as the stand-in figure gave no clue why, StingDR 2026-11-03)
                print('npc body: %s: %s: %s' % (r[1], type(e).__name__, e))
                _model_cache[key] = None
            if not _model_cache[key]:
                print('npc body: %s: no body could be put together' % r[1])
        if not _model_cache[key]:
            return {'error': 'Could not put this character\'s body together.'}
        return {'model': 'body', 'shapes': _model_cache[key]}
    model = next((zstr(d) for t, d in iter_subrecords(data) if t == 'MODL'), '')
    if not model:
        return {'error': 'No 3D model to preview for this kind of record.'}
    path = 'meshes/' + model.lower().replace('\\', '/')
    if r[0] == 'CREA':
        # a creature stands in the first frame of its Idle, as the game shows it: its file's own pose hung a
        # centurion spider's legs apart from its body, and skinned parts came unbent (nifanim.posed)
        key = 'crea|' + path
        if key not in _model_cache:
            try:
                import nifanim
                _model_cache[key] = nifanim.posed(db, ri)
            except Exception as e:
                print('posed creature %s: %s' % (r[1], e))
                _model_cache[key] = None
        if _model_cache[key]:
            return {'model': model, 'shapes': _model_cache[key]}
    if path not in _model_cache:
        raw = db.meshes.read(path)
        shapes = mesh_from_nif(raw) if raw else None
        if shapes:
            for s in shapes:
                s['tex'] = db.meshes.texture_path(s['tex'])
        _model_cache[path] = shapes
        if len(_model_cache) > 3000:
            _model_cache.pop(next(iter(_model_cache)))
    shapes = _model_cache[path]
    fx = fx_for(model)
    if not shapes and not fx:
        return {'error': 'This model could not be read.', 'model': model}
    return {'model': model, 'shapes': shapes or [], 'fx': fx}


_fx_cache = {}


def _fx_round(v):
    if isinstance(v, float):
        return round(v, 4)
    if isinstance(v, (list, tuple)):
        return [_fx_round(x) for x in v]
    if isinstance(v, dict):
        return {k: _fx_round(x) for k, x in v.items()}
    return v


def fx_for(model):
    """A model's particle emitters for the 3D view (partnif.effects), their textures found; [] for none."""
    path = 'meshes/' + model.lower().replace('\\', '/')
    if path not in _fx_cache:
        import struct
        import partnif
        raw = db.meshes.read(path)
        got = []
        if raw and any(struct.pack('<I', len(k)) + k in raw for k in partnif.EMITTERS):
            try:
                got = partnif.effects(raw)
            except partnif.PartError as e:
                print('particles: %s: %s' % (model, e))
                got = []
            for e in got:
                e['tex'] = db.meshes.texture_path(e['tex']) if e['tex'] else ''
                e['words'] = partnif.say(e)
            got = _fx_round(got)
        _fx_cache[path] = got
        if len(_fx_cache) > 3000:
            _fx_cache.pop(next(iter(_fx_cache)))
    return _fx_cache[path]


_fx_has = {}                     # model path -> [its file's size and time, whether it holds particle emitters]
_fx_recs = {'key': None, 'set': frozenset(), 'done': 0, 'of': 0}
_fx_lock = threading.Lock()
_fx_seen = set()                 # (models looked at since the Workshop started: not looked at again)
FX_HAS_FILE = 'particle_models_v1.json'     # (in the cache folder updates keep: read once per model and install)


def _fx_sig(rel):
    """What a model file is, to know it unchanged: its size and time (in an archive: the archive's, and its place)."""
    m = db.meshes
    try:
        if rel in m.loose:
            st = os.stat(m.loose[rel])
            return 'l%d|%d' % (st.st_size, st.st_mtime_ns)
        if rel in m.packed:
            path, off, size = m.packed[rel]
            return 'p%s|%d|%d|%d' % (os.path.basename(path).lower(), off, size, os.stat(path).st_mtime_ns)
    except OSError:
        pass
    return ''


def fx_records():
    """The records drawn with a model that holds particle effects (Browse's Particle effects). Each model is read
    once (on a few threads: the first time is the disk's), kept in the cache folder by its size and time; the list
    is worked out again only when the records change."""
    import struct
    from concurrent.futures import ThreadPoolExecutor
    import partnif
    with _fx_lock:
        recs = db.recs
        key = (id(recs), len(recs), len(db.winner), editing.CHANGES['n'])
        if _fx_recs['key'] == key:
            return _fx_recs['set']
        cache = os.path.join(APP_DIR, 'cache', FX_HAS_FILE)
        if not _fx_has:
            try:
                with open(cache, encoding='utf-8') as f:
                    _fx_has.update(json.load(f))
            except (OSError, ValueError):
                pass
        of = {}
        for i in range(len(recs)):
            r = recs[i]
            m = r[5] if r else None
            if isinstance(m, str) and m.lower().endswith('.nif'):
                of.setdefault('meshes/' + m.lower().replace('\\', '/'), []).append(i)
        marks = [struct.pack('<I', len(k)) + k for k in partnif.EMITTERS]
        paths = list(of)
        _fx_recs['done'], _fx_recs['of'] = 0, len(paths)

        def look(rel):
            if rel in _fx_seen and rel in _fx_has:
                return rel, _fx_has[rel]
            sig = _fx_sig(rel)
            had = _fx_has.get(rel)
            if not had or had[0] != sig:
                try:
                    raw = db.meshes.read(rel) if sig else None
                except Exception:
                    raw = None
                had = [sig, bool(raw) and any(k in raw for k in marks)]
            _fx_recs['done'] += 1
            return rel, had
        before = dict(_fx_has)
        with ThreadPoolExecutor(8) as pool:
            for rel, had in pool.map(look, paths):
                _fx_has[rel] = had
                _fx_seen.add(rel)
        if _fx_has != before:
            try:
                os.makedirs(os.path.dirname(cache), exist_ok=True)
                with open(cache + '.tmp', 'w', encoding='utf-8') as f:
                    json.dump(_fx_has, f, separators=(',', ':'))
                os.replace(cache + '.tmp', cache)
            except OSError:
                pass
        got = frozenset(i for rel in paths if _fx_has[rel][1] for i in of[rel])
        _fx_recs['key'], _fx_recs['set'] = key, got
        return got


def changes_list():
    out = []
    p = db.project
    for k, ri in list(db.overlay.items()):
        tag, key = k
        r = db.recs[ri]
        if tag == 'CELL':
            c = p.cells.get(key, {'refs': {}})
            mine = p.plugin.lower()
            n_new = sum(1 for rr in c['refs'].values() if rr['origin'] == mine)
            n_del = sum(1 for rr in c['refs'].values() if rr.get('deleted'))
            desc = '%d placed, %d moved, %d removed' % (n_new, len(c['refs']) - n_new - n_del, n_del)
            created = False
        else:
            rec = p.records.get(tag + '|' + key, {})
            created = rec.get('created', False)
            desc = 'new' if created else 'changed'
        if tag == 'LAND':
            # (your mod's own ground carries no ID of its own: named by its cell, "Roth Roryn (-9, -14)", so it can be
            # found and opened; the list showed blank rows, PIN2 2026-10-28)
            gx, gy = key.split(',')
            info = mapdata.cell_info(db, '#' + key) or {}
            out.append({'i': ri, 'type': tag, 'id': '%s, %s' % (gx, gy), 'name': '%s (%s, %s)' % (info.get('name') or 'Wilderness', gx, gy),
                        'desc': 'ground ' + desc, 'created': created})
            continue
        out.append({'i': ri, 'type': tag, 'id': r[1], 'name': r[2], 'desc': desc, 'created': created})
    out.sort(key=lambda x: (x['type'], x['id'].lower()))
    return out


def free_port(preferred=8763):
    # (WORKSHOP_PORT: a different one, e.g. for a test copy running beside the real Workshop; 0 = any)
    if os.environ.get('WORKSHOP_PORT', '').isdigit():
        preferred = int(os.environ['WORKSHOP_PORT'])
    for port in (preferred, 0):
        s = socket.socket()
        try:
            s.bind(('127.0.0.1', port))
            p = s.getsockname()[1]
            s.close()
            return p
        except OSError:
            s.close()
    return 0


RUNNING_FILE = os.path.join(APP_DIR, 'workshop_running.json')
SERVER = None

# ---- requests that take long: what the Workshop was doing, written down (2026-10-23: the user's Workshop
# stopped answering for two minutes, the clicks made meanwhile all ran at once when it caught up, and the log
# said nothing). Every request is timed; one still running after STALL_S seconds gets every thread's stack
# written to stalls.log beside the Workshop, once, and the pages ask /api/busy what is holding things up.
STALL_S = 20
INFLIGHT = {}                       # thread id -> (what, when it started)
STALLS_FILE = os.path.join(APP_DIR, 'stalls.log')


def _timed(fn):
    def run(self):
        k = threading.get_ident()
        INFLIGHT[k] = ('%s %s' % (self.command, self.path.split('?')[0]), time.time())
        try:
            return fn(self)
        finally:
            INFLIGHT.pop(k, None)
    return run


Handler.do_GET = _timed(Handler.do_GET)
Handler.do_POST = _timed(Handler.do_POST)


def busy():
    """What the Workshop is in the middle of: [{what, seconds}] of requests running over 2 s, longest first."""
    now = time.time()
    return sorted(({'what': w, 'seconds': round(now - t)} for w, t in list(INFLIGHT.values())
                   if now - t > 2 and not w.endswith('/api/busy')), key=lambda x: -x['seconds'])


def _stall_watch():
    import faulthandler
    told = set()
    while True:
        time.sleep(5)
        now = time.time()
        for k, (what, t0) in list(INFLIGHT.items()):
            if now - t0 < STALL_S or (k, t0) in told:
                continue
            told.add((k, t0))
            try:
                if os.path.isfile(STALLS_FILE) and os.path.getsize(STALLS_FILE) > 2_000_000:
                    os.replace(STALLS_FILE, STALLS_FILE + '.old')
                with open(STALLS_FILE, 'a', encoding='utf-8') as f:
                    f.write('\n==== %s: %s still running after %d s (%d requests in flight: %s)\n' % (
                        time.strftime('%Y-%m-%d %H:%M:%S'), what, now - t0, len(INFLIGHT),
                        '; '.join('%s %ds' % (w, now - s) for w, s in list(INFLIGHT.values()))))
                    f.flush()
                    faulthandler.dump_traceback(file=f, all_threads=True)
                print('A request is taking long (%s, %d s): what the Workshop was doing is in stalls.log' % (what, now - t0))
            except Exception as e:
                print('stall watch:', e)
        told = {x for x in told if x[0] in INFLIGHT}


def _forget_running():
    try:
        with open(RUNNING_FILE, encoding='utf-8') as f:
            if json.load(f).get('pid') != os.getpid():
                return
        os.remove(RUNNING_FILE)
    except (OSError, ValueError):
        pass


def quit_soon(discard=False):
    """Stop the server cleanly (the launcher's Quit): wait for any edit in progress to finish. discard: the launcher's
    "Don't save" (unsaved changes thrown away, no recovery copy left); otherwise they stay in the recovery copy."""
    def stop():
        with edit_lock:
            if discard:
                editing.throw_away(db)
            _forget_running()
            import background
            background.stop_all()             # (no learning process goes on after the Workshop)
            SERVER.shutdown()
    threading.Thread(target=stop, daemon=True).start()


def main():
    global SERVER
    import osplat
    lim = osplat.raise_open_files()
    if lim and lim[0] != lim[1]:
        print('Open files allowed: %s (was %s), for a big load order' % (lim[1], lim[0]))
    port = free_port()
    # (a page loads some sixty files at once; the standard queue of five waiting connections refused the rest while the
    # Workshop was busy, and the page came up without its panels: "REG is not defined", 2026-11-02)
    ThreadingHTTPServer.request_queue_size = 256
    server = SERVER = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    threading.Thread(target=_stall_watch, name='stall-watch', daemon=True).start()
    url = 'http://127.0.0.1:%d/' % port
    # so the launcher can find a Workshop that is already running instead of starting another
    try:
        with open(RUNNING_FILE, 'w', encoding='utf-8') as f:
            json.dump({'pid': os.getpid(), 'port': port, 'url': url}, f)
        import bridge
        bridge.announce(port)                           # (for other modding programs: bridge.py)
        import atexit
        atexit.register(_forget_running)
        atexit.register(lambda: editing.flush(db))      # (nothing left unwritten when the Workshop closes)
        atexit.register(_projmod.save_pending)
    except OSError:
        pass
    print('=' * 60)
    print('  Morrowind Workshop is running at %s' % url)
    if sys.stdout and sys.stdout.isatty():       # (not when started by the launcher, which has no window)
        print('  Keep this window open while you use it.')
        print('  Close this window to quit.')
    print('=' * 60)
    open_saved_project()
    db.load_async()
    try:
        import together
        together.autostart(db, edit_lock, open_project_file)     # (back to building together, if that's where it was)
    except Exception as e:
        print('building together:', e)
    if '--no-browser' not in sys.argv and not os.environ.get('WORKSHOP_NO_BROWSER'):
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
