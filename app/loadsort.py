"""Sorting the load order by rules, moving plugins as little as possible.

The rules, strongest first:
1. masters: every plugin after the files it needs (always);
2. your own rules: "A loads before B", made on the Load order page;
3. mlox rule files you point to (mlox_base.txt, mlox_user.txt: the community's, or one shared with you): their [Order]
   lists (each plugin before the next one named), [NearStart] and [NearEnd]. The Workshop ships no rule list of anyone's;
4. rules learnt from the files themselves (learn()): a plugin that changes things another plugin made, without naming
   it as a master, after it; a plugin in a patch folder after the plugins of the mod it patches (datafolders.py);
5. the merged patch (conflicts.py) last.
Your own rules can be saved as an mlox rules file (as_mlox) for someone else to add.
Where rules go round in a circle, the weakest one in it is set aside and named.

Kept in loadrules.json beside the Workshop's settings: {"rules": [[before, after], ...], "mlox": [path, ...]}."""
import fnmatch
import json
import os

PATCH = 'merged patch.omwaddon'


def _file():
    from project import APP_DIR
    return os.path.join(APP_DIR, 'loadrules.json')


def load():
    try:
        with open(_file(), encoding='utf-8') as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    return {'rules': [r for r in d.get('rules', []) if isinstance(r, list) and len(r) == 2],
            'mlox': [p for p in d.get('mlox', []) if isinstance(p, str)]}


def save(d):
    clean = {'rules': [[str(a), str(b)] for a, b in d.get('rules', []) if a and b and str(a).lower() != str(b).lower()],
             'mlox': [str(p) for p in d.get('mlox', []) if p]}
    with open(_file(), 'w', encoding='utf-8') as f:
        json.dump(clean, f, indent=1)
    return clean


def _mlox(path):
    """[Order] chains, [NearStart] and [NearEnd] names from one mlox rules file: (chains, start, end). Lines may be
    patterns (* and ?); ';' starts a comment; anything else in the file is left alone."""
    chains, start, end = [], [], []
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            lines = f.read().splitlines()
    except OSError:
        return chains, start, end
    sec, cur = None, None
    for raw in lines:
        line = raw.split(';', 1)[0].strip()
        if not line:
            continue
        if line.startswith('['):
            head = line[1:line.index(']')].strip().lower() if ']' in line else ''
            sec = head
            cur = [] if head == 'order' else None
            if cur is not None:
                chains.append(cur)
            rest = line[line.index(']') + 1:].strip() if ']' in line else ''
            line = rest
            if not line:
                continue
        name = line.split('<', 1)[0].strip()          # (a version condition after the name: left out)
        if not name or not name.lower().endswith(('.esp', '.esm', '.omwaddon', '.omwgame', '*', '?')):
            continue
        if sec == 'order' and cur is not None:
            cur.append(name.lower())
        elif sec == 'nearstart':
            start.append(name.lower())
        elif sec == 'nearend':
            end.append(name.lower())
    return chains, start, end


def _matches(pat, names):
    return [n for n in names if fnmatch.fnmatchcase(n, pat)] if ('*' in pat or '?' in pat) else ([pat] if pat in names else [])


def _circle(names, edges):
    """One circle of rules (a before b before … before a) as a list, or None."""
    nxt = {}
    for (a, b) in edges:
        nxt.setdefault(a, []).append(b)
    state = {}
    for root in names:
        if state.get(root):
            continue
        stack, path = [(root, iter(nxt.get(root, ())))], [root]
        state[root] = 1
        while stack:
            n, it = stack[-1]
            m = next(it, None)
            if m is None:
                state[n] = 2
                stack.pop()
                path.pop()
            elif state.get(m) == 1:
                return path[path.index(m):]
            elif not state.get(m):
                state[m] = 1
                stack.append((m, iter(nxt.get(m, ()))))
                path.append(m)
    return None


def as_mlox(rules, title='Load order rules'):
    """Your rules as an mlox rules file: one [Order] block per rule, read back by _mlox (and by mlox itself)."""
    out = ['; %s, saved by Morrowind Workshop. Add it on the Load order page: Rules… › Add a rules file.' % title, '']
    for a, b in rules:
        out += ['[Order]', a, b, '']
    return '\n'.join(out)


OFFICIAL = ('morrowind.esm', 'tribunal.esm', 'bloodmoon.esm')
_learn_memo = {}


def _closure(rows):
    """name lowercased -> every master it needs, through their masters too."""
    out = {}

    def walk(n, seen):
        for m in (rows.get(n) or {}).get('masters') or []:
            m = m.lower()
            if m not in seen:
                seen.add(m)
                walk(m, seen)
        return seen
    for n in rows:
        out[n] = walk(n, set())
    return out


def learn(db, rows):
    """Rules read from the loaded plugins: [(before, after, why)]. Two plugins with records in common, neither naming the
    other as a master and the records not from a file they share (the game's, a master of either): the one whose
    records are mostly the other's (half or more, and twice the other's share) is a patch for it, and goes after it.
    Two mods that only touch a few of the same things say nothing. Memoised per loaded game."""
    key = (id(db), len(db.recs), tuple(p['name'].lower() for p in db.plugins))
    if _learn_memo.get('key') == key:
        return _learn_memo['out']
    names = [p['name'].lower() for p in db.plugins]
    needs = _closure(rows)
    size, common = {}, {}
    for lst in db.by_key.values():
        have = []
        for v in lst:
            n = names[db.recs[v][3]]
            if n not in have:
                have.append(n)
        for n in have:
            size[n] = size.get(n, 0) + 1
        if len(have) < 2 or any(n in OFFICIAL for n in have):
            continue
        hs = set(have)
        for i, a in enumerate(have):
            for b in have[i + 1:]:
                if a in needs.get(b, ()) or b in needs.get(a, ()):
                    continue
                if (needs.get(a, set()) | needs.get(b, set())) & hs:       # (from a master: its record, not either's)
                    continue
                k = (a, b) if a < b else (b, a)
                common[k] = common.get(k, 0) + 1
    spelt = {p['name'].lower(): p['name'] for p in db.plugins}
    out = []
    for (a, b), n in sorted(common.items()):
        sa, sb = n / max(size.get(a, 1), 1), n / max(size.get(b, 1), 1)
        for x, y, sx, sy in ((a, b, sa, sb), (b, a, sb, sa)):
            if sy >= 0.5 and sy >= 2 * sx:
                out.append((spelt[x], spelt[y], '%d of its %d records are %s\'s' % (n, size.get(y, 0), spelt[x])))
    _learn_memo.update(key=key, out=out)
    return out


def sort(order, rows, rules=None, learnt=None):
    """`order`: the enabled plugins top to bottom; rows: name lowercased -> {'masters': [...]}; learnt: [(before, after,
    why)] from learn() and the patch folders. The sorted order, how many moved, and notes (rules that went round in a
    circle and were set aside)."""
    rules = rules or load()
    names = [n.lower() for n in order]
    spelt = {n.lower(): n for n in order}
    have = set(names)
    edges = {}                                # (a, b) -> strength: a before b

    def edge(a, b, k):
        if a != b and a in have and b in have and edges.get((a, b), -1) < k:
            edges[(a, b)] = k

    for n in names:
        for m in (rows.get(n) or {}).get('masters') or []:
            edge(m.lower(), n, 3)
    for a, b in rules['rules']:
        edge(a.lower(), b.lower(), 2)
    group = {n: 1 for n in names}
    used = 0
    for path in rules['mlox']:
        chains, start, end = _mlox(path)
        if chains or start or end:
            used += 1
        for ch in chains:
            present = [_matches(p, names) for p in ch]
            for i, ms in enumerate(present):
                for later in present[i + 1:]:
                    if later:
                        for a in ms:
                            for b in later:
                                edge(a, b, 1)
                        break
        for p in start:
            for n in _matches(p, names):
                group[n] = 0
        for p in end:
            for n in _matches(p, names):
                group[n] = 2
    for a, b, _ in learnt or ():
        edge(a.lower(), b.lower(), 0.5)
    if PATCH in have:
        group[PATCH] = 3
        for n in names:
            edge(n, PATCH, 1)
    # (game files first, as OpenMW's own Launcher keeps them)
    for n in names:
        if n.endswith(('.esm', '.omwgame')) and group[n] == 1:
            group[n] = 0.5
    notes, pos = [], {n: i for i, n in enumerate(names)}
    # circles settled first, the weakest rule in each set aside, so nothing is placed around one half-way
    while True:
        loop = _circle(names, edges)
        if not loop:
            break
        ring = [(edges[(loop[i], loop[(i + 1) % len(loop)])], loop[i], loop[(i + 1) % len(loop)]) for i in range(len(loop))]
        k, a, b = min(ring, key=lambda x: x[0])
        del edges[(a, b)]
        notes.append('%s before %s set aside: rules go round in a circle there' % (spelt[a], spelt[b]))
    after = {}
    for (a, b) in edges:
        after.setdefault(b, set()).add(a)
    left, out = set(names), []
    while left:
        ready = [n for n in left if not (after.get(n, set()) & left)]
        n = min(ready, key=lambda x: (group[x], pos[x]))
        out.append(n)
        left.discard(n)
    moved = sum(1 for i, n in enumerate(out) if names[i] != n)
    return {'sorted': [spelt[n] for n in out], 'moved': moved, 'notes': notes, 'mlox_files': used,
            'rules': len(rules['rules']), 'learnt': [list(x) for x in (learnt or ()) if x[0].lower() in have and x[1].lower() in have]}
