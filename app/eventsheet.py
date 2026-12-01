"""The event sheet (Scripts › Events): scripts made from rows, no code. Each row is a **when** (what starts it), any
number of **only if** (all of them, or any one), and **do** steps in order, with waits between them. The sheet is kept
as data in the mod; the Workshop writes it out as an OpenMW Lua script you can read (See the script).

How it runs in the game: one world (GLOBAL) script holds every row as a small Lua function. It hears what the rows wait
for (activations, items used, quest stages, places entered, deaths, the hour, globals, people coming near) and does
what they say. A tiny player script shows messages, plays sounds and says when a book is opened. Nothing runs on every
actor, and the world script looks about it twice a second at most (the effects round's lesson, myeffects.py).

The blocks are a catalogue (BLOCKS): each says how it reads, what goes in its blanks, and the Lua it writes. Adding a
block is adding an entry. Stage 1 of docs/event-sheet-plan.md: OpenMW Lua only (MWScript for .esp mods comes next)."""
import json
import re

from editing import EditError, commit, _require_project

WORLD = 'ws_events_world'
PLAYER = 'ws_events_player'
BEGIN = '--[[ WORKSHOP EVENT SHEET (kept by the Workshop: Scripts > Events writes this; change it there)'
END = 'WORKSHOP EVENT SHEET END ]]'
OPS = ('>=', '>', '==', '<=', '<', '!=')
LUA_OP = {'>=': '>=', '>': '>', '==': '==', '<=': '<=', '<': '<', '!=': '~='}
MAX_ROWS = 400
MAX_STEPS = 40

ATTRIBUTES = ('strength', 'intelligence', 'willpower', 'agility', 'speed', 'endurance', 'personality', 'luck')
SKILLS = ('block', 'armorer', 'mediumarmor', 'heavyarmor', 'bluntweapon', 'longblade', 'axe', 'spear', 'athletics', 'enchant',
          'destruction', 'alteration', 'illusion', 'conjuration', 'mysticism', 'restoration', 'alchemy', 'unarmored', 'security',
          'sneak', 'acrobatics', 'lightarmor', 'shortblade', 'marksman', 'mercantile', 'speechcraft', 'handtohand')
ITEM_TAGS = ('WEAP', 'ARMO', 'CLOT', 'MISC', 'BOOK', 'ALCH', 'INGR', 'APPA', 'LOCK', 'PROB', 'REPA', 'LIGH')
PLACEABLE = ITEM_TAGS + ('ACTI', 'DOOR', 'CONT', 'STAT', 'NPC_', 'CREA', 'LEVC', 'LEVI')

# blank kinds: how each is picked and checked (search: the record kinds a picker offers)
KINDS = {
    'object': {'search': ','.join(PLACEABLE), 'tags': PLACEABLE, 'what': 'a thing that can be placed'},
    'item': {'search': ','.join(ITEM_TAGS), 'tags': ITEM_TAGS, 'what': 'an item'},
    'actor': {'search': 'NPC_,CREA', 'tags': ('NPC_', 'CREA'), 'what': 'a person or creature'},
    'book': {'search': 'BOOK', 'tags': ('BOOK',), 'what': 'a book or scroll'},
    'quest': {'search': 'DIAL', 'tags': ('DIAL',), 'what': 'a quest'},
    'global': {'search': 'GLOB', 'tags': ('GLOB',), 'what': 'a global variable'},
    'spell': {'search': 'SPEL', 'tags': ('SPEL',), 'what': 'a spell'},
    'sound': {'search': 'SOUN', 'tags': ('SOUN',), 'what': 'a sound'},
    'cell': {'what': 'a place'},
    'stat': {'choices': ['level'] + list(ATTRIBUTES) + list(SKILLS)},
    'op': {'choices': list(OPS)},
    'num': {}, 'text': {}, 'counter': {}, 'hour': {},
}

# the catalogue. says: how the row reads ({blank}); blanks: [(name, kind, default)]
BLOCKS = {
    # ---- when: what starts a row
    'activate': {'cat': 'when', 'label': 'The player uses something', 'says': 'the player activates {obj}', 'blanks': [('obj', 'object', '')],
                 'tip': 'Opening a door or container, pulling a lever, talking to someone, taking an item from the ground.'},
    'useitem': {'cat': 'when', 'label': 'An item is used', 'says': 'the player uses {item}', 'blanks': [('item', 'item', '')],
                'tip': 'Drinking a potion, eating an ingredient, equipping or reading from the inventory.'},
    'read': {'cat': 'when', 'label': 'A book is opened', 'says': 'the player opens {book}', 'blanks': [('book', 'book', '')]},
    'stage': {'cat': 'when', 'label': 'A quest reaches a stage', 'says': '{quest} reaches stage {n}', 'blanks': [('quest', 'quest', ''), ('n', 'num', 10)]},
    'enter': {'cat': 'when', 'label': 'The player enters a place', 'says': 'the player enters {cell}', 'blanks': [('cell', 'cell', '')],
              'tip': 'An interior, or an outdoor place by its name (a town, a region\'s name for its cells).'},
    'near': {'cat': 'when', 'label': 'The player comes near', 'says': 'the player comes within {d} of {obj}', 'blanks': [('d', 'num', 300), ('obj', 'object', '')],
             'tip': 'Game units: 128 is about a person\'s height, 512 a small room.'},
    'dies': {'cat': 'when', 'label': 'Someone dies', 'says': '{actor} dies', 'blanks': [('actor', 'actor', '')]},
    'hour': {'cat': 'when', 'label': 'A time of day comes', 'says': 'the clock reaches {h}:00', 'blanks': [('h', 'hour', 8)], 'tip': 'Every day at that hour.'},
    'globalis': {'cat': 'when', 'label': 'A global reaches a value', 'says': '{global} becomes {op} {n}', 'blanks': [('global', 'global', ''), ('op', 'op', '>='), ('n', 'num', 1)]},
    'start': {'cat': 'when', 'label': 'The mod starts', 'says': 'the mod first runs in a game', 'blanks': [],
              'tip': 'Once, the first time a game is played with the mod: a new game, or an old save loaded with it.'},
    # ---- only if: tests
    'hasitem': {'cat': 'if', 'label': 'The player has an item', 'says': 'the player has {item} × {op} {n}', 'blanks': [('item', 'item', ''), ('op', 'op', '>='), ('n', 'num', 1)]},
    'qstage': {'cat': 'if', 'label': 'A quest\'s stage', 'says': '{quest} is at stage {op} {n}', 'blanks': [('quest', 'quest', ''), ('op', 'op', '>='), ('n', 'num', 10)]},
    'inplace': {'cat': 'if', 'label': 'The player is in a place', 'says': 'the player is in {cell}', 'blanks': [('cell', 'cell', '')]},
    'stat': {'cat': 'if', 'label': 'A skill, attribute or level', 'says': 'the player\'s {stat} is {op} {n}', 'blanks': [('stat', 'stat', 'level'), ('op', 'op', '>='), ('n', 'num', 10)]},
    'hours': {'cat': 'if', 'label': 'The time of day', 'says': 'it is between {a}:00 and {b}:00', 'blanks': [('a', 'hour', 20), ('b', 'hour', 6)]},
    'globaltest': {'cat': 'if', 'label': 'A global\'s value', 'says': '{global} is {op} {n}', 'blanks': [('global', 'global', ''), ('op', 'op', '=='), ('n', 'num', 1)]},
    'counter': {'cat': 'if', 'label': 'A counter of yours', 'says': 'the counter {name} is {op} {n}', 'blanks': [('name', 'counter', ''), ('op', 'op', '>='), ('n', 'num', 1)]},
    'chance': {'cat': 'if', 'label': 'A chance', 'says': 'a {n}% chance comes up', 'blanks': [('n', 'num', 50)]},
    'isdead': {'cat': 'if', 'label': 'Someone is dead', 'says': '{actor} is dead', 'blanks': [('actor', 'actor', '')]},
    # ---- do: steps
    'message': {'cat': 'do', 'label': 'Show a message', 'says': 'show the message {text}', 'blanks': [('text', 'text', '')]},
    'journal': {'cat': 'do', 'label': 'Set a quest stage', 'says': 'set {quest} to stage {n}', 'blanks': [('quest', 'quest', ''), ('n', 'num', 10)],
                'tip': 'The journal entry of that stage is written, as the game does.'},
    'give': {'cat': 'do', 'label': 'Give the player an item', 'says': 'give the player {item} × {n}', 'blanks': [('item', 'item', ''), ('n', 'num', 1)]},
    'take': {'cat': 'do', 'label': 'Take an item from the player', 'says': 'take {item} × {n} from the player', 'blanks': [('item', 'item', ''), ('n', 'num', 1)]},
    'gold': {'cat': 'do', 'label': 'Give gold', 'says': 'give the player {n} gold', 'blanks': [('n', 'num', 50)]},
    'enable': {'cat': 'do', 'label': 'Make something appear', 'says': 'make {obj} appear', 'blanks': [('obj', 'object', '')],
               'tip': 'Every placed copy of it. Things you want to appear later: place them, then tick Starts hidden in their card (or disable them with a row at the start).'},
    'disable': {'cat': 'do', 'label': 'Make something disappear', 'says': 'make {obj} disappear', 'blanks': [('obj', 'object', '')]},
    'teleport': {'cat': 'do', 'label': 'Move the player', 'says': 'move the player to {cell} at {x}, {y}, {z}', 'blanks': [('cell', 'cell', ''), ('x', 'num', 0), ('y', 'num', 0), ('z', 'num', 0)],
                 'tip': 'An empty place means outdoors. 📍 takes the spot from the World map.'},
    'setglobal': {'cat': 'do', 'label': 'Set a global', 'says': 'set {global} to {n}', 'blanks': [('global', 'global', ''), ('n', 'num', 1)]},
    'setcounter': {'cat': 'do', 'label': 'Set a counter', 'says': 'set the counter {name} to {n}', 'blanks': [('name', 'counter', ''), ('n', 'num', 0)]},
    'addcounter': {'cat': 'do', 'label': 'Add to a counter', 'says': 'add {n} to the counter {name}', 'blanks': [('n', 'num', 1), ('name', 'counter', '')]},
    'cast': {'cat': 'do', 'label': 'Cast a spell on the player', 'says': 'cast {spell} on the player', 'blanks': [('spell', 'spell', '')]},
    'sound': {'cat': 'do', 'label': 'Play a sound', 'says': 'play the sound {sound}', 'blanks': [('sound', 'sound', '')]},
    'wait': {'cat': 'do', 'label': 'Wait', 'says': 'wait {s} seconds', 'blanks': [('s', 'num', 3)], 'tip': 'Real seconds while the game runs (not while paused).'},
}
ORDER = {c: [k for k, b in BLOCKS.items() if b['cat'] == c] for c in ('when', 'if', 'do')}


# ---------------------------------------------------------------- reading and keeping the sheet
def _script(db, name):
    p = db.project
    return next((s for s in (p.lua if p else []) if s.get('name') == name), None)


def raw(db):
    """The sheet as kept: {'rows': [...]}, from between the markers of its world script."""
    s = _script(db, WORLD)
    text = (s or {}).get('text') or ''
    a, b = text.find(BEGIN), text.find(END)
    if a < 0 or b < 0:
        return {'rows': []}
    try:
        d = json.loads(text[a + len(BEGIN):b].replace(']\\u005d', ']]'))
    except ValueError:
        return {'rows': []}
    d.setdefault('rows', [])
    return d


def catalogue():
    """What the page needs to draw the blocks: their words, blanks and pickers, by kind."""
    out = {}
    for k, b in BLOCKS.items():
        out[k] = {'cat': b['cat'], 'label': b['label'], 'says': b['says'], 'tip': b.get('tip', ''),
                  'blanks': [{'name': n, 'kind': kind, 'default': d, 'search': KINDS[kind].get('search'), 'choices': KINDS[kind].get('choices')}
                             for n, kind, d in b['blanks']]}
    return {'blocks': out, 'order': ORDER, 'ops': list(OPS)}


def read(db):
    """The sheet, each row checked, the scripts it writes, and When… then…'s rules to show beside it."""
    d = raw(db)
    rows = d['rows']
    probs = {r.get('id'): check_row(db, r) for r in rows}
    happens = []
    try:
        import myrecords
        happens = [{'id': h['id'], 'name': h.get('name') or h['id'], 'when': h.get('when'), 'ids': h.get('ids') or [],
                    'quest': h.get('quest'), 'stage': h.get('stage'), 'then': [a.get('do') for a in h.get('then') or ()]}
                   for h in (myrecords.raw(db).get('happens') or [])]
    except Exception:
        pass
    return {'rows': rows, 'problems': probs, 'lua_ok': bool(db.project and db.project.lua_allowed()),
            'counters': sorted({(blk.get('a') or {}).get('name', '') for r in rows for blk in [r.get('when') or {}] + (r.get('ifs') or []) + (r.get('dos') or [])
                                if BLOCKS.get(blk.get('k'), {}).get('blanks') and any(k == 'counter' for _n, k, _d in BLOCKS[blk.get('k')]['blanks'])} - {''}),
            'happens': happens, 'catalogue': catalogue()}


# ---------------------------------------------------------------- checking a row
def _cell_ok(db, name):
    import mwscript
    low = (name or '').strip().lower()
    if not low:
        return False
    if db.by_key.get(('CELL', low)):
        return True
    return any(k[1].startswith(low) for k in mwscript._cell_names(db)) or mwscript._region_named(db, low)


def _blank_problem(db, kind, v, block_k):
    if kind in ('object', 'item', 'actor', 'book', 'quest', 'global', 'spell', 'sound'):
        v = (str(v) if v is not None else '').strip()
        if not v:
            return 'Pick %s.' % KINDS[kind]['what']
        tags = KINDS[kind]['tags']
        if not any(db.by_key.get((t, v.lower())) for t in tags):
            ri = db.resolve_id(v)
            if ri is not None:
                return '"%s" is not %s.' % (v, KINDS[kind]['what'])
            return 'Nothing in your load order is called "%s".' % v
        return None
    if kind == 'cell':
        v = (v or '').strip()
        if not v:
            return None if block_k == 'teleport' else 'Name the place.'
        return None if _cell_ok(db, v) else 'No place is called "%s".' % v
    if kind in ('num', 'hour'):
        try:
            f = float(v)
        except (TypeError, ValueError):
            return '"%s" is not a number.' % v
        if kind == 'hour' and not 0 <= f < 24:
            return 'An hour is 0 to 23.'
        return None
    if kind == 'op':
        return None if v in OPS else 'Pick how to compare.'
    if kind == 'stat':
        return None if v in KINDS['stat']['choices'] else 'Pick a skill, attribute or level.'
    if kind == 'counter':
        return None if re.match(r'^[A-Za-z][A-Za-z0-9_ ]{0,30}$', str(v or '')) else 'Name the counter (letters and numbers).'
    if kind == 'text':
        return None if str(v or '').strip() else 'Write the message.'
    return None


def _block_problems(db, blk, where):
    out = []
    k = (blk or {}).get('k')
    b = BLOCKS.get(k)
    if not b:
        return ['%s: unknown block "%s".' % (where, k)]
    a = blk.get('a') or {}
    for name, kind, _d in b['blanks']:
        p = _blank_problem(db, kind, a.get(name), k)
        if p:
            out.append('%s: %s' % (where, p))
    return out


def check_row(db, r):
    """What's wrong with a row, in words, or []."""
    out = []
    w = r.get('when') or {}
    if BLOCKS.get(w.get('k'), {}).get('cat') != 'when':
        out.append('Pick what starts it.')
    else:
        out += _block_problems(db, w, 'When')
    for n, c in enumerate(r.get('ifs') or ()):
        if BLOCKS.get(c.get('k'), {}).get('cat') != 'if':
            out.append('Only if %d: not a test.' % (n + 1))
        else:
            out += _block_problems(db, c, 'Only if %d' % (n + 1))
    dos = r.get('dos') or []
    if not dos:
        out.append('Add what it does.')
    for n, s in enumerate(dos):
        if BLOCKS.get(s.get('k'), {}).get('cat') != 'do':
            out.append('Step %d: not a step.' % (n + 1))
        else:
            out += _block_problems(db, s, 'Step %d' % (n + 1))
    return out


def _clean_block(blk, cat):
    k = blk.get('k')
    b = BLOCKS.get(k)
    if not b or b['cat'] != cat:
        raise EditError('Unknown %s block "%s".' % (cat, k))
    a = blk.get('a') or {}
    out = {}
    for name, kind, d in b['blanks']:
        v = a.get(name, d)
        if kind in ('num', 'hour'):
            try:
                v = float(v)
                v = int(v) if v == int(v) else v
            except (TypeError, ValueError):
                v = d
        else:
            v = str(v if v is not None else '').strip()[:400]
        out[name] = v
    c = {'k': k, 'a': out}
    if cat == 'if' and blk.get('not'):
        c['not'] = True
    return c


def _clean_row(r, n):
    rid = re.sub(r'[^A-Za-z0-9_]', '', str(r.get('id') or '')) or 'r%d' % n
    return {'id': rid[:24], 'name': str(r.get('name') or '').strip()[:80], 'on': r.get('on') is not False,
            'once': bool(r.get('once')), 'join': 'or' if r.get('join') == 'or' else 'and',
            'when': _clean_block(r.get('when') or {}, 'when'),
            'ifs': [_clean_block(c, 'if') for c in (r.get('ifs') or [])][:12],
            'dos': [_clean_block(s, 'do') for s in (r.get('dos') or [])][:MAX_STEPS]}


def save(db, rows):
    """The whole sheet kept (one Undo) and its scripts written again. Rows with problems are kept but left out of the
    scripts until they're put right, so a half-made row never breaks the game."""
    _require_project(db)
    if not db.project.lua_allowed():
        raise EditError('The event sheet writes OpenMW Lua, which a plain .esp can\'t carry: use Save as… on My mod to make '
                        'the mod an .omwaddon first. (MWScript for .esp mods comes in a later version.)')
    if len(rows) > MAX_ROWS:
        raise EditError('At most %d rows.' % MAX_ROWS)
    clean, seen = [], set()
    for n, r in enumerate(rows, 1):
        c = _clean_row(r, n)
        while c['id'].lower() in seen:
            c['id'] = c['id'][:20] + str(n)
        seen.add(c['id'].lower())
        clean.append(c)
    _write(db, {'rows': clean})
    commit(db, 'Event sheet: %d row%s' % (len(clean), '' if len(clean) == 1 else 's'))
    return read(db)


# ---------------------------------------------------------------- writing the Lua
def _s(v):
    import myeffects
    return myeffects.lua_str(str(v))


def _n(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        f = 0.0
    return ('%d' % f) if f == int(f) else ('%g' % f)


def _cond(c):
    k, a = c['k'], c['a']
    op = LUA_OP.get(a.get('op'), '>=')
    if k == 'hasitem':
        e = 'has(%s) %s %s' % (_s(a['item']), op, _n(a['n']))
    elif k == 'qstage':
        e = 'stage(%s) %s %s' % (_s(a['quest']), op, _n(a['n']))
    elif k == 'inplace':
        e = 'inPlace(%s)' % _s(a['cell'])
    elif k == 'stat':
        e = 'stat(%s) %s %s' % (_s(a['stat']), op, _n(a['n']))
    elif k == 'hours':
        e = 'between(%s, %s)' % (_n(a['a']), _n(a['b']))
    elif k == 'globaltest':
        e = 'global(%s) %s %s' % (_s(a['global']), op, _n(a['n']))
    elif k == 'counter':
        e = 'counter(%s) %s %s' % (_s(a['name']), op, _n(a['n']))
    elif k == 'chance':
        e = 'chance(%s)' % _n(a['n'])
    elif k == 'isdead':
        e = 'isDead(%s)' % _s(a['actor'])
    else:
        e = 'true'
    return ('not (%s)' % e) if c.get('not') else e


def _step(s):
    k, a = s['k'], s['a']
    return {
        'message': lambda: 'message(%s)' % _s(a['text']),
        'journal': lambda: 'journal(%s, %s)' % (_s(a['quest']), _n(a['n'])),
        'give': lambda: 'give(%s, %s)' % (_s(a['item']), _n(a['n'])),
        'take': lambda: 'take(%s, %s)' % (_s(a['item']), _n(a['n'])),
        'gold': lambda: 'give("gold_001", %s)' % _n(a['n']),
        'enable': lambda: 'appear(%s, true)' % _s(a['obj']),
        'disable': lambda: 'appear(%s, false)' % _s(a['obj']),
        'teleport': lambda: 'moveTo(%s, %s, %s, %s)' % (_s(a['cell']), _n(a['x']), _n(a['y']), _n(a['z'])),
        'setglobal': lambda: 'setGlobal(%s, %s)' % (_s(a['global']), _n(a['n'])),
        'setcounter': lambda: 'setCounter(%s, %s)' % (_s(a['name']), _n(a['n'])),
        'addcounter': lambda: 'setCounter(%s, counter(%s) + %s)' % (_s(a['name']), _s(a['name']), _n(a['n'])),
        'cast': lambda: 'cast(%s)' % _s(a['spell']),
        'sound': lambda: 'sound(%s)' % _s(a['sound']),
    }[k]()


def says(blk):
    """A block in words, its blanks filled in: for the row's title and the script's comments."""
    b = BLOCKS.get(blk.get('k'))
    if not b:
        return '?'
    a = blk.get('a') or {}
    t = re.sub(r'\{(\w+)\}', lambda m: str(a.get(m.group(1), '')), b['says'])
    return ('not: ' + t) if blk.get('not') else t


def row_lua(r, n):
    """One row as Lua: its test and its steps (a wait splits the steps)."""
    ifs = r.get('ifs') or []
    join = ' or ' if r.get('join') == 'or' else ' and '
    test = join.join('(%s)' % _cond(c) for c in ifs) if ifs else 'true'
    parts, cur = [], []
    for s in r.get('dos') or ():
        if s['k'] == 'wait':
            parts.append(cur)
            parts.append(_n(s['a']['s']))
            cur = []
        else:
            cur.append('    %s  -- %s' % (_step(s), says(s).replace('\n', ' ')))
    parts.append(cur)
    steps = []
    for p in parts:
        if isinstance(p, str):
            steps.append('  %s,  -- wait' % p)
        else:
            steps.append('  function()\n%s\n  end,' % ('\n'.join(p) or '    -- (nothing)'))
    head = '-- %d. %s\n--    when %s%s' % (n, (r.get('name') or 'A row').replace('\n', ' '), says(r['when']).replace('\n', ' '),
                                         ''.join('\n--    %s %s' % ('only if' if i == 0 else r.get('join', 'and'), says(c)) for i, c in enumerate(ifs)))
    return '%s\nrows[%s] = { once = %s, test = function() return %s end, steps = {\n%s\n} }' % (
        head, _s(r['id']), 'true' if r.get('once') else 'false', test, '\n'.join(steps))


def _write(db, data):
    rows = [r for r in data['rows'] if r.get('on') and not check_row(db, r)]
    slug = db.project.lua_slug()
    body = json.dumps(data, indent=1, ensure_ascii=False).replace(']]', ']\\u005d')
    if not data['rows']:
        for nm in (WORLD, PLAYER):
            s = _script(db, nm)
            if s is not None:
                db.project.lua.remove(s)
        return
    ev = {'msg': 'WS_EventsMessage_%s' % slug, 'sound': 'WS_EventsSound_%s' % slug, 'read': 'WS_EventsRead_%s' % slug}
    when = {}
    for r in rows:
        w = r['when']
        a = w['a']
        key = {'activate': 'obj', 'useitem': 'item', 'read': 'book', 'dies': 'actor', 'near': 'obj'}.get(w['k'])
        entry = {'row': r['id']}
        if key:
            entry['id'] = str(a[key]).lower()
        if w['k'] == 'stage':
            entry.update(quest=str(a['quest']).lower(), n=a['n'])
        elif w['k'] == 'enter':
            entry['cell'] = str(a['cell']).lower()
        elif w['k'] == 'near':
            entry['d'] = a['d']
        elif w['k'] == 'hour':
            entry['h'] = a['h']
        elif w['k'] == 'globalis':
            entry.update(g=str(a['global']), op=a['op'], n=a['n'])
        when.setdefault(w['k'], []).append(entry)
    import myrecords
    lua = WORLD_LUA % dict(ev, begin=BEGIN, json=body, end=END, when=myrecords._lua(when),
                           rows='\n\n'.join(row_lua(r, n) for n, r in enumerate(rows, 1)) or '-- (no rows ready yet)')
    _put(db, WORLD, 'GLOBAL', lua)
    _put(db, PLAYER, 'PLAYER', PLAYER_LUA % dict(ev, books=myrecords._lua(sorted({e['id'] for e in when.get('read', [])}))))


def _put(db, name, kind, text):
    p = db.project
    s = _script(db, name)
    if s is None:
        s = {'name': name, 'kind': kind, 'attach': []}
        p.lua.append(s)
    s['kind'], s['text'] = kind, text


def scripts(db):
    """The two scripts the sheet writes, to read (See the script)."""
    return [{'name': nm, 'kind': (_script(db, nm) or {}).get('kind'), 'text': (_script(db, nm) or {}).get('text') or ''}
            for nm in (WORLD, PLAYER) if _script(db, nm)]


WORLD_LUA = '''-- Made by Morrowind Workshop: your event sheet (Scripts > Events). Each row below is one rule: when something
-- happens, and only if its tests are true, its steps run in order. Change them on the event sheet, not here: the sheet
-- writes this file again each time.
%(begin)s
%(json)s
%(end)s
local core = require('openmw.core')
local world = require('openmw.world')
local types = require('openmw.types')
local util = require('openmw.util')
local I = require('openmw.interfaces')

local done, counters, waiting = {}, {}, {}
local function player() return world.players[1] end

-- ---------------------------------------------------------------- tests
local function has(id) local ok, n = pcall(function() return types.Actor.inventory(player()):countOf(id) end); return ok and n or 0 end
local function stage(q) local ok, n = pcall(function() local x = types.Player.quests(player())[q:lower()]; return x and x.stage or 0 end); return ok and n or 0 end
local function inPlace(name)
  local c = player().cell
  local nm = (c and c.name or ''):lower()
  return nm ~= '' and nm:sub(1, #name) == name:lower()
end
local ATTR = { strength = 1, intelligence = 1, willpower = 1, agility = 1, speed = 1, endurance = 1, personality = 1, luck = 1 }
local function stat(id)
  local ok, n = pcall(function()
    local p = player()
    if id == 'level' then return types.Actor.stats.level(p).current end
    if ATTR[id] then return types.Actor.stats.attributes[id](p).modified end
    return types.NPC.stats.skills[id](p).modified
  end)
  return ok and n or 0
end
local function hour() return (core.getGameTime() / 3600) %% 24 end
local function between(a, b) local h = hour(); if a <= b then return h >= a and h < b end; return h >= a or h < b end
local function global(g) local ok, n = pcall(function() return world.mwscript.getGlobalVariables(player())[g] end); return (ok and n) or 0 end
local function counter(name) return counters[name] or 0 end
local function chance(n) return math.random() * 100 < n end
local function isDead(id)
  -- (only places the game has loaded: someone dies where the player has been)
  for _, o in ipairs(world.getObjectsByRecordId(id:lower(), nil, true)) do
    local ok, d = pcall(types.Actor.isDead, o)
    if ok and d then return true end
  end
  return false
end

-- ---------------------------------------------------------------- steps
local function message(text) player():sendEvent('%(msg)s', { text = text }) end
local function journal(q, n) pcall(function() types.Player.quests(player())[q:lower()]:addJournalEntry(n) end) end
local function give(id, n) pcall(function() world.createObject(id:lower(), n):moveInto(types.Actor.inventory(player())) end) end
local function take(id, n)
  local left = n
  for _, it in ipairs(types.Actor.inventory(player()):findAll(id:lower())) do
    if left <= 0 then break end
    local k = math.min(left, it.count)
    pcall(function() it:remove(k) end)
    left = left - k
  end
end
local function appear(id, on) for _, o in ipairs(world.getObjectsByRecordId(id:lower())) do pcall(function() o.enabled = on end) end end
local function moveTo(cell, x, y, z) pcall(function() player():teleport(cell, util.vector3(x, y, z), { onGround = true }) end) end
local function setGlobal(g, n) pcall(function() world.mwscript.getGlobalVariables(player())[g] = n end) end
local function setCounter(name, n) counters[name] = n end
local function cast(id)
  local rec = core.magic.spells.records[id:lower()]
  if not rec then return end
  if I.SpellCasting and I.SpellCasting.inflict then
    local seen = {}
    for _, e in ipairs(rec.effects) do
      if not seen[e.range] then seen[e.range] = true; pcall(I.SpellCasting.inflict, { id = id:lower() }, player(), e.range) end
    end
  end
end
local function sound(id) player():sendEvent('%(sound)s', { id = id }) end

-- ---------------------------------------------------------------- the rows
local rows = {}

%(rows)s

-- ---------------------------------------------------------------- running a row: its test, then its steps, waits between
local function go(id, from)
  local r = rows[id]
  if not r then return end
  for i = from, #r.steps do
    local s = r.steps[i]
    if type(s) == 'number' then
      table.insert(waiting, { row = id, step = i + 1, left = s })
      return
    end
    pcall(s)
  end
end
-- (a row is tested just after the moment that starts it, on the next frame: what another row has just given or set
-- is there by then, as the game adds given items to the inventory a frame later)
local queue = {}
local function fire(id) table.insert(queue, id) end
local function run(id)
  local r = rows[id]
  if not r or (r.once and done[id]) then return end
  local ok, yes = pcall(r.test)
  if not (ok and yes) then return end
  done[id] = true
  go(id, 1)
end

-- ---------------------------------------------------------------- what the rows wait for
local when = %(when)s
local function byId(list) local t = {}; for _, e in ipairs(list or {}) do t[e.id] = t[e.id] or {}; table.insert(t[e.id], e.row) end; return t end
local byActivate, byUse, byRead, byDeath = byId(when.activate), byId(when.useitem), byId(when.read), when.dies or {}

if I.Activation and next(byActivate) then
  for _, T in ipairs({ types.Activator, types.Container, types.Door, types.NPC, types.Creature, types.Miscellaneous, types.Book,
                       types.Light, types.Weapon, types.Armor, types.Clothing, types.Potion, types.Ingredient, types.Apparatus,
                       types.Lockpick, types.Probe, types.Repair }) do
    pcall(function() I.Activation.addHandlerForType(T, function(o, actor)
      if actor and types.Player.objectIsInstance(actor) then
        for _, id in ipairs(byActivate[tostring(o.recordId):lower()] or {}) do fire(id) end
      end
    end) end)
  end
end
if I.ItemUsage and next(byUse) then
  for _, T in ipairs({ types.Miscellaneous, types.Potion, types.Ingredient, types.Book, types.Weapon, types.Armor, types.Clothing,
                       types.Apparatus, types.Lockpick, types.Probe, types.Repair, types.Light }) do
    pcall(function() I.ItemUsage.addHandlerForType(T, function(o, actor)
      if actor and types.Player.objectIsInstance(actor) then
        for _, id in ipairs(byUse[tostring(o.recordId):lower()] or {}) do fire(id) end
      end
    end) end)
  end
end

-- the things looked at over time, twice a second: stages, places, nearness, deaths, the hour, globals
local seen, started = {}, false
local tick = 0
local function look()
  local p = player()
  if not p then return end
  if not started then
    started = true
    for _, e in ipairs(when.start or {}) do if not seen['start:' .. e.row] then seen['start:' .. e.row] = true; fire(e.row) end end
  end
  for _, e in ipairs(when.stage or {}) do
    local now = stage(e.quest) >= e.n
    local k = 'stage:' .. e.row
    if now and not seen[k] then fire(e.row) end
    seen[k] = now
  end
  for _, e in ipairs(when.enter or {}) do
    local now = inPlace(e.cell)
    local k = 'enter:' .. e.row
    if now and not seen[k] then fire(e.row) end
    seen[k] = now
  end
  for _, e in ipairs(when.near or {}) do
    local now = false
    for _, o in ipairs(world.getObjectsByRecordId(e.id, p.cell and p.cell.worldSpaceId or nil, true)) do
      if o.cell == p.cell or (o.cell and p.cell and o.cell.isExterior and p.cell.isExterior) then
        if (o.position - p.position):length() <= e.d then now = true; break end
      end
    end
    local k = 'near:' .. e.row
    if now and not seen[k] then fire(e.row) end
    seen[k] = now
  end
  for _, e in ipairs(byDeath) do
    local now = isDead(e.id)
    local k = 'dies:' .. e.row
    if now and not seen[k] then fire(e.row) end
    seen[k] = now
  end
  local h = math.floor(hour())
  for _, e in ipairs(when.hour or {}) do
    local k = 'hour:' .. e.row
    if h == e.h and seen[k] ~= h then fire(e.row) end
    seen[k] = h
  end
  for _, e in ipairs(when.globalis or {}) do
    local v, op, n = global(e.g), e.op, e.n
    local now = (op == '>=' and v >= n) or (op == '>' and v > n) or (op == '==' and v == n) or (op == '<=' and v <= n) or (op == '<' and v < n) or (op == '!=' and v ~= n)
    local k = 'global:' .. e.row
    if now and not seen[k] then fire(e.row) end
    seen[k] = now
  end
end

local function onUpdate(dt)
  if #queue > 0 then
    local q = queue
    queue = {}
    for _, id in ipairs(q) do run(id) end
  end
  if #waiting > 0 then
    local keep, due = {}, {}
    for _, w in ipairs(waiting) do
      w.left = w.left - dt
      if w.left <= 0 then table.insert(due, w) else table.insert(keep, w) end
    end
    waiting = keep
    for _, w in ipairs(due) do go(w.row, w.step) end
  end
  tick = tick + dt
  if tick < 0.5 then return end
  tick = 0
  look()
end

return {
  engineHandlers = {
    onUpdate = onUpdate,
    onSave = function() return { done = done, counters = counters, waiting = waiting, seen = seen, started = started, queue = queue } end,
    onLoad = function(d)
      if d then done = d.done or {}; counters = d.counters or {}; waiting = d.waiting or {}; seen = d.seen or {}; started = d.started or false; queue = d.queue or {} end
    end,
  },
  eventHandlers = {
    ['%(read)s'] = function(e) for _, id in ipairs(byRead[(e and e.id or ''):lower()] or {}) do fire(id) end end,
  },
}
'''

PLAYER_LUA = '''-- Made by Morrowind Workshop: the player's part of your event sheet (Scripts > Events): shows its messages, plays its
-- sounds, and tells the world's part when a book it waits for is opened.
local core = require('openmw.core')
local okUi, ui = pcall(require, 'openmw.ui')
local okAm, ambient = pcall(require, 'openmw.ambient')

local books = {}
for _, id in ipairs(%(books)s) do books[id] = true end

return {
  eventHandlers = {
    ['%(msg)s'] = function(e) if okUi and e and e.text then ui.showMessage(e.text) end end,
    ['%(sound)s'] = function(e) if okAm and e and e.id then pcall(ambient.playSound, e.id) end end,
    UiModeChanged = function(e)
      if e and (e.newMode == 'Book' or e.newMode == 'Scroll') and e.arg then
        local id = tostring(e.arg.recordId):lower()
        if books[id] then core.sendGlobalEvent('%(read)s', { id = id }) end
      end
    end,
  },
}
'''
