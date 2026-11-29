"""Buildings set alight (Create > When... then... > "Set buildings alight"; a tester on Discord, 2026-11-29): where the
fire goes on each building and when each flame catches, for the mod's When... then... script to light in play.

The roofs are found by casting down onto each building's own model; the fire comes in patches of flames near the
ridge (seen from both sides), each with smoke over it, and on the walls at the last. Each flame has the game minute it
catches after the fire starts: by its distance from where it starts, so it spreads over the roof and on to the next
building, until the building is engulfed. In play the When... then... script makes the game's own fires and smoke as
their minutes come, and takes them away (and the buildings, when they burn down) at the end: no records, no
placed things, no script of its own (myrecords.py, HAPPEN_LUA).

Seen in the game, 2026-11-29: a placed thing is drawn at twice its size at most, so a big fire is a patch of flames,
some lifted over the others; lone flames spread out looked like lamps along the eaves. Tamriel Data's very large fire
and Bloodmoon's fire lake are a flat red slab even at half size, the least the game draws."""
import math
import random

import seethrough
from editing import EditError
from project import ref_info

FIRE, SMOKE = 'light_fire', 'active_chimney_smoke02'
FIERCE = {1: 1.2, 2: 2.4, 3: 3.8}          # flames to each 300 x 300 of roof: few, some, many
MAX_FIRES = 40                             # (on one building's roof)
PATCH = (4, 7)                             # (flames in one patch of fire)
APART, REACH = 150.0, 70.0                 # (patches kept this far apart; a patch's flames this near its middle)
ROOF_SHARE = 0.75                          # (the roofs burn in the first three quarters of the time; the walls catch after)


def _buildings(db, refs):
    """[(cell, ref key, id, pos, scale, model, box)] of the things among refs big enough to be buildings."""
    import mapdata
    out, other, seen = [], 0, {}
    for x in refs or []:
        key, rk = x.get('cell'), x.get('ref')
        if not key or not rk:
            continue
        if key not in seen:
            seen[key] = db.cell_refs(key)[0]
        ref = seen[key].get(rk)
        if not ref:
            continue
        rid, p, s, gone = ref_info(ref['subs'])
        ri = db.resolve_id(rid)
        if gone or ri is None:
            continue
        b = mapdata.object_bounds(db, ri) if db.recs[ri][0] in ('STAT', 'ACTI', 'DOOR') else None
        s = s or 1.0
        if not b or (b[3] - b[0]) * s < 250 or (b[4] - b[1]) * s < 250 or (b[5] - b[2]) * s < 150:
            other += 1
            continue
        out.append((key, rk, rid, p, s, db.recs[ri][5], b))
    return out, other


def _scene(db, bld):
    _key, _rk, _rid, p, s, model, _b = bld
    sc = seethrough.Scene()
    sc.add_model(seethrough.model_tris(db, model), p, s)
    return sc


def _to_world(p, lx, ly):
    c, si = math.cos(-p[5]), math.sin(-p[5])
    return p[0] + lx * c - ly * si, p[1] + lx * si + ly * c


def _patches(db, bld, sc, fierce, rng):
    """One building's roof fire: patches of a few flames close together [[(x, y, z)]]."""
    _key, _rk, _rid, p, s, _model, b = bld
    w, d = (b[3] - b[0]) * s, (b[4] - b[1]) * s
    n = max(PATCH[0], min(MAX_FIRES, int(round(w * d / (300.0 * 300.0) * FIERCE.get(fierce, 2.4)))))
    top = p[2] + b[5] * s + 400
    floor = p[2] + (b[2] + 0.35 * (b[5] - b[2])) * s       # (a hit lower than this is the ground inside, not the roof)
    cand, step = [], 32.0
    for i in range(int(w / step)):
        for j in range(int(d / step)):
            lx, ly = b[0] * s + (i + 0.5) * step, b[1] * s + (j + 0.5) * step
            # (kept in from the eaves: a fire on the edge hangs in the air beside the roof)
            if not (b[0] * s + 0.2 * w < lx < b[3] * s - 0.2 * w and b[1] * s + 0.2 * d < ly < b[4] * s - 0.2 * d):
                continue
            x, y = _to_world(p, lx, ly)
            hit = sc.nearest((x, y, top), (0.0, 0.0, -1.0), top - floor)
            if hit:
                cand.append((x, y, top - hit[0]))
    if not cand:
        return []
    # the patches' middles at random among the higher spots (by the ridge: a fire on the far slope hid behind the
    # roof), kept apart; then the flames of each among the spots nearest it
    want = max(1, int(round(n / float(sum(PATCH) / 2.0))))
    zs_ = sorted(q[2] for q in cand)
    order = [q for q in cand if q[2] >= zs_[int(len(zs_) * 0.5)]]
    rng.shuffle(order)
    mids = []
    for q in order:
        if len(mids) >= want:
            break
        if all((q[0] - m[0]) ** 2 + (q[1] - m[1]) ** 2 >= APART ** 2 for m in mids):
            mids.append(q)
    out = []
    for m in mids:
        near = [q for q in cand if (q[0] - m[0]) ** 2 + (q[1] - m[1]) ** 2 <= REACH ** 2]
        rng.shuffle(near)
        out.append([m] + [q for q in near if q is not m][:rng.randint(*PATCH) - 1])
    return out


def _walls(db, bld, sc, n, rng):
    """Flames on a building's walls, for the end of the fire: found by casting in from outside, a step out from them."""
    _key, _rk, _rid, p, s, _model, b = bld
    x0, y0, x1, y1 = b[0] * s, b[1] * s, b[3] * s, b[4] * s
    lo, hi = p[2] + (b[2] + 0.45 * (b[5] - b[2])) * s, p[2] + (b[2] + 0.8 * (b[5] - b[2])) * s
    cand = []
    for _k in range(n * 6):
        side = rng.randrange(4)
        t = rng.uniform(0.15, 0.85)
        if side < 2:
            lx, ly, dx, dy = x0 + t * (x1 - x0), (y0 - 200, y1 + 200)[side], 0.0, (1.0, -1.0)[side]
        else:
            lx, ly, dx, dy = (x0 - 200, x1 + 200)[side - 2], y0 + t * (y1 - y0), (1.0, -1.0)[side - 2], 0.0
        x, y = _to_world(p, lx, ly)
        ex, ey = _to_world(p, lx + dx, ly + dy)
        ux, uy = ex - x, ey - y
        z = rng.uniform(lo, hi)
        hit = sc.nearest((x, y, z), (ux, uy, 0.0), (x1 - x0) + (y1 - y0) + 400)
        if hit:
            cand.append((x + ux * (hit[0] - 14), y + uy * (hit[0] - 14), z - 30))
    out = []
    for q in cand:
        if len(out) >= n:
            break
        if all((q[0] - o[0]) ** 2 + (q[1] - o[1]) ** 2 >= 120 ** 2 for o in out):
            out.append(q)
    return out


def plan(db, refs, fierce=2, minutes=10.0, seed=1):
    """Where the fire goes on the buildings among refs and when each flame catches:
    {buildings: [{cell, id, x, y, z}], spots: [[kind 'f' (a flame) or 's' (smoke), x, y, z, scale, minute]], other}.
    minutes: how long until they are engulfed."""
    blds, other = _buildings(db, refs)
    if not blds:
        raise EditError('None of these is big enough to be a building.')
    fierce = int(fierce) if str(fierce).isdigit() and int(fierce) in FIERCE else 2
    minutes = max(0.5, float(minutes or 10))
    rng = random.Random(seed)
    roofs, walls = [], []
    for n, bld in enumerate(blds):
        sc = _scene(db, bld)
        for patch in _patches(db, bld, sc, fierce, rng):
            roofs.append((n, patch))
        walls += [(n, q) for q in _walls(db, bld, sc, max(2, fierce * 2), rng)]
    if not roofs:
        raise EditError('No roof was found to set alight on these.')
    # it starts at one patch and spreads from there, roof by roof, the walls catching last
    x0, y0, _z = roofs[0][1][0]
    far = max(math.hypot(q[0] - x0, q[1] - y0) for _n, pt in roofs for q in pt) or 1.0
    spots = []
    for _n, patch in roofs:
        at = minutes * ROOF_SHARE * math.hypot(patch[0][0] - x0, patch[0][1] - y0) / far
        for k, (x, y, z) in enumerate(patch):
            # (the first flames at the roof, the rest lifted over them: tongues of fire taller than one flame)
            lift = 10 if k < 2 else rng.uniform(30, 70)
            spots.append(['f', round(x, 1), round(y, 1), round(z + lift, 1), round(rng.uniform(1.6, 2.0), 2), round(at + k * 0.15, 2)])
        # smoke over the patch, two plumes side by side, as it takes hold
        x, y, z = max(patch, key=lambda q: q[2])
        for dx, dy in ((0, 0), (rng.uniform(-40, 40), rng.uniform(-40, 40))):
            spots.append(['s', round(x + dx, 1), round(y + dy, 1), round(z + 40, 1), 2.0, round(at + 0.5, 2)])
    for _n, (x, y, z) in walls:
        spots.append(['f', round(x, 1), round(y, 1), round(z, 1), round(rng.uniform(1.6, 2.0), 2),
                      round(minutes * rng.uniform(ROOF_SHARE, 1.0), 2)])
    spots.sort(key=lambda s: s[5])
    out = [{'cell': '' if key.startswith('#') else key, 'id': rid, 'x': round(p[0], 1), 'y': round(p[1], 1), 'z': round(p[2], 1)}
           for key, _rk, rid, p, _s, _m, _b in blds]
    return {'buildings': out, 'spots': spots, 'other': other}
