"""Find text: words anywhere in what the game shows or runs, as the old editor's Find Text did. It looks in dialogue
lines and journal entries, their result scripts, whole scripts, and book and note text. It reads only the records the
game uses (the last version of each), and shows where each hit is with a little of the text around it."""
import re

from esm import ENC, iter_subrecords

KINDS = (('INFO', 'NAME', 'Dialogue'), ('INFO', 'BNAM', 'Results'), ('SCPT', 'SCTX', 'Scripts'), ('BOOK', 'TEXT', 'Books'))
LIMIT = 300                  # hits of each kind sent back (the counts are whole)
AROUND = 60                  # characters of text either side of a hit


def _snip(text, at, n):
    a, b = max(0, at - AROUND), min(len(text), at + n + AROUND)
    s = re.sub(r'<[^>]+>', ' ', text[a:b])                  # (books are HTML: the tags aren't what anyone looks for)
    return ('…' if a else '') + re.sub(r'\s+', ' ', s).strip() + ('…' if b < len(text) else '')


def find(db, q, kinds=None, case=False):
    """{'kinds': [{'kind', 'label', 'n', 'hits': [{i, id, where, line, text}]}]} for `q` in each kind."""
    q = (q or '').strip()
    if len(q) < 2:
        return {'q': q, 'kinds': []}
    pat = re.compile(re.escape(q), 0 if case else re.I)
    want = {k for k in (kinds or ())} or None
    out = []
    for tag, sub, label in KINDS:
        if want and label not in want:
            continue
        hits, n = [], 0
        for i, r in enumerate(db.recs):
            if r[0] != tag or not db.winner[i] or i in db.dead:
                continue
            f = db.files[r[3]] if r[3] < len(db.files) else None
            if f is None:
                continue
            try:
                data = f.record_at(r[4])[2]
            except Exception:
                continue
            raw = None
            for st, sd in iter_subrecords(data):
                if st == sub:
                    raw = bytes(sd)
                    break
            if not raw:
                continue
            text = raw.decode(ENC, 'replace').rstrip('\0')
            m = pat.search(text)
            if not m:
                continue
            n += 1
            if len(hits) < LIMIT:
                di = db.info_dial.get(i) if tag == 'INFO' else None          # (a line's topic)
                where = db.recs[di][1] if di is not None else ''
                hits.append({'i': i, 'id': r[1], 'name': r[2] if tag != 'INFO' else '', 'where': where,
                             'line': text.count('\n', 0, m.start()) + 1, 'text': _snip(text, m.start(), len(m.group(0))),
                             'plugin': db.plugins[r[3]]['name'] if r[3] < len(db.plugins) else ''})
        out.append({'kind': tag, 'label': label, 'n': n, 'hits': hits})
    return {'q': q, 'kinds': out}


def asset_files(db, prefix, q='', limit=300):
    """The game's own files under a folder ('meshes/', 'icons/'), matching words typed, for the model and icon pickers:
    [{'path': as a record names it (backslashes, without the folder), 'file': the full path}]."""
    prefix = prefix.lower().rstrip('/') + '/'
    words = [w for w in (q or '').lower().replace('\\', '/').split() if w]
    exts = {'meshes/': ('.nif',), 'icons/': ('.dds', '.tga', '.bmp')}.get(prefix, ())
    seen, out, n = set(), [], 0
    for p in sorted(db.assets):
        if not p.startswith(prefix) or (exts and not p.endswith(exts)):
            continue
        if words and not all(w in p for w in words):
            continue
        rel = p[len(prefix):]
        if prefix == 'icons/':
            base = rel.rsplit('.', 1)[0]
            if base in seen:
                continue
            seen.add(base)
        n += 1
        if len(out) < limit:
            out.append({'path': rel.replace('/', '\\'), 'file': p})
    return {'files': out, 'n': n}
