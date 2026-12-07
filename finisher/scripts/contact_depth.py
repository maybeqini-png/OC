"""v4.2: penetration depth between one of her parts and one scene part, both ways (as scene_contacts.py measures it):
points of A (vertices + every <= 2 cm along the edges) inside B, and points of B inside A; inside = behind the
nearest face and an odd number of ray crossings. Meshes in local space; matrices map them to the world."""
from mathutils import Vector
from mathutils.bvhtree import BVHTree

_DIRS = [Vector((0.31, 0.53, 0.79)).normalized(), Vector((-0.67, 0.21, -0.71)).normalized(), Vector((0.12, -0.93, 0.35)).normalized()]
_CACHE = {}


def _prep(key, parts):
    if key not in _CACHE:
        vs, fs = [], []
        for pt in parts:
            off = len(vs)
            vs += [Vector(v) for v in pt[0]]
            fs += [tuple(i + off for i in f) for f in pt[1]]
        samp = list(vs)
        for f in fs:
            for a, b in zip(f, f[1:] + f[:1]):
                L = (vs[a] - vs[b]).length
                k = int(L / 0.02)
                samp += [vs[a].lerp(vs[b], i / (k + 1)) for i in range(1, k + 1)]
        _CACHE[key] = (BVHTree.FromPolygons(vs, fs), samp)
    return _CACHE[key]


def _inside(b, x):
    odd = 0
    for d in _DIRS:
        c, o = 0, x.copy()
        for _ in range(30):
            h = b.ray_cast(o, d, 50.0)
            if h[0] is None:
                break
            c += 1
            o = h[0] + d * 1e-5
        odd += c % 2
    return odd >= 2


def _one_way(samp_a, Ma, bvh_b, Mb_inv):
    best = 0.0
    T = Mb_inv @ Ma
    for p in samp_a:
        c = T @ p
        loc, n, i, d = bvh_b.find_nearest(c, 0.3)
        if loc is not None and d > best and (c - loc).dot(n) < 0 and _inside(bvh_b, c):
            best = d
    return best


def depth(key_a, parts_a, Ma, key_b, parts_b, Mb):
    """deepest penetration (m) between A (matrix Ma) and B (matrix Mb), both ways; 0 = apart."""
    ba, sa = _prep(key_a, parts_a)
    bb, sb = _prep(key_b, parts_b)
    return max(_one_way(sa, Ma, bb, Mb.inverted()), _one_way(sb, Mb, ba, Ma.inverted()))
