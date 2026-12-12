"""v5.1 (main window): B12 - the axe bites the slab on 822. The cracks are geometry: a dark groove floor with light,
chipped lips of triangular section on both sides (they catch the light, a little emission keeps them readable in the
shade), a dark crater round the blade, and square chips that fly up on 822 and land before 831.

Local frame of the crack mesh: origin = the bite point on the slab surface (z = 0), z up. Deterministic (fixed seed).
Shown only in B12 (822-851): objects that are absent from a frame's state are hidden (build.py rule)."""
import math
import random

from mathutils import Matrix, Vector as V

LIFT = 0.0025           # groove floor above the slab surface (the slab is flat, z = 0)
N_CHIPS = 8
CHIP_NAMES = [f"fx_chip_{i}" for i in range(N_CHIPS)]
CRACK = "fx_slabcrack"
T0 = 822                # the blade bites the slab


def _polylines():
    rnd = random.Random(7)
    lines = []
    for i in range(9):
        a = 2.0 * math.pi * i / 9 + rnd.uniform(-0.25, 0.25)
        length = rnd.uniform(0.34, 0.62)
        pts = [V((0.06 * math.cos(a), 0.06 * math.sin(a), 0.0))]
        for _ in range(5):
            a += rnd.uniform(-0.35, 0.35)
            pts.append(pts[-1] + V((math.cos(a), math.sin(a), 0.0)) * (length / 5))
        lines.append((pts, 0.034, 0.006))
        if rnd.random() < 0.7:                                  # a fork off the 2nd or 3rd point
            j = rnd.choice((2, 3))
            b = a + rnd.choice((-1, 1)) * rnd.uniform(0.5, 0.9)
            fp = [pts[j]]
            for _ in range(3):
                b += rnd.uniform(-0.3, 0.3)
                fp.append(fp[-1] + V((math.cos(b), math.sin(b), 0.0)) * (length * 0.12))
            lines.append((fp, 0.016, 0.004))
    return lines


def _ribbon(pts, w0, w1):
    """Groove floor (dark) + two lips (light): per point the floor edges, the lip ridges and the lip outer edges."""
    n = len(pts)
    floor_v, floor_f, lip_v, lip_f = [], [], [], []
    for k, p in enumerate(pts):
        d = (pts[min(k + 1, n - 1)] - pts[max(k - 1, 0)]).normalized()
        nrm = V((-d.y, d.x, 0.0))
        u = k / (n - 1)
        w = w0 + (w1 - w0) * u
        lw = 0.008 + 0.5 * w                                    # lip width
        lh = 0.007 * max(0.0, 1.0 - u / 0.75)                   # lip height, gone by 3/4 of the length
        for s in (-1, 1):
            floor_v.append(tuple(p + nrm * (s * w / 2) + V((0, 0, LIFT))))
        for s in (-1, 1):
            lip_v.append(tuple(p + nrm * (s * w / 2) + V((0, 0, LIFT + 0.0004))))         # inner edge
            lip_v.append(tuple(p + nrm * (s * (w / 2 + 0.35 * lw)) + V((0, 0, LIFT + lh))))  # ridge
            lip_v.append(tuple(p + nrm * (s * (w / 2 + lw)) + V((0, 0, LIFT * 0.4))))       # outer edge
    for k in range(n - 1):
        a, b = 2 * k, 2 * (k + 1)
        floor_f.append((a, a + 1, b + 1, b))
        for side in (0, 1):
            i0, i1 = 6 * k + 3 * side, 6 * (k + 1) + 3 * side
            lip_f.append((i0, i0 + 1, i1 + 1, i1))                  # inner slope
            lip_f.append((i0 + 1, i0 + 2, i1 + 2, i1 + 1))          # outer slope
    return floor_v, floor_f, lip_v, lip_f


def _merge(chunks):
    vs, fs = [], []
    for v, f in chunks:
        off = len(vs)
        vs.extend(v)
        fs.extend(tuple(i + off for i in face) for face in f)
    return vs, fs


def _crater():
    ring = [V((0.075 * math.cos(2 * math.pi * k / 12), 0.075 * math.sin(2 * math.pi * k / 12), LIFT + 0.0003)) for k in range(12)]
    vs = [(0.0, 0.0, LIFT + 0.0003)] + [tuple(p) for p in ring]
    fs = [(0, 1 + k, 1 + (k + 1) % 12) for k in range(12)]
    return vs, fs


def _cube(s):
    h = s / 2
    vs = [(x, y, z) for z in (-h, h) for y in (-h, h) for x in (-h, h)]
    fs = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    return vs, fs


def _chip_params():
    rnd = random.Random(11)
    out = []
    for i in range(N_CHIPS):
        a = 2.0 * math.pi * i / N_CHIPS + rnd.uniform(-0.3, 0.3)
        out.append(dict(size=rnd.uniform(0.026, 0.05), a=a, vh=rnd.uniform(0.7, 1.3), vz=rnd.uniform(1.0, 1.6),
                        axis=V((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))).normalized(), w=rnd.uniform(14, 24)))
    return out


CHIPS = _chip_params()


def meshes():
    """[(object name, [(verts, faces, material)])] for build.py."""
    floors, lips = [], []
    for pts, w0, w1 in _polylines():
        fv, ff, lv, lf = _ribbon(pts, w0, w1)
        floors.append((fv, ff))
        lips.append((lv, lf))
    floors.append(_crater())
    fv, ff = _merge(floors)
    lv, lf = _merge(lips)
    out = [(CRACK, [(fv, ff, "slab_crack"), (lv, lf, "slab_lip")])]
    for name, c in zip(CHIP_NAMES, CHIPS):
        v, f = _cube(c["size"])
        out.append((name, [(v, f, "slab_chip")]))
    return out


def state(g, center):
    """World matrices at global frame g (only 822-851). center: the bite point on the slab (z = 0)."""
    if not (T0 <= g < 852):
        return {}
    grow = min(1.0, 0.35 + 0.65 * (g - T0) / 2.0)               # the cracks run out over 2 frames
    out = {CRACK: Matrix.Translation(center) @ Matrix.Diagonal((grow, grow, 1.0, 1.0))}
    t = (g - T0) / 24.0
    for name, c in zip(CHIP_NAMES, CHIPS):
        land = 2.0 * c["vz"] / 9.81
        tt = min(t, land)
        d = V((math.cos(c["a"]), math.sin(c["a"]), 0.0))
        p = center + d * (0.07 + c["vh"] * tt) + V((0, 0, c["size"] / 2 + c["vz"] * tt - 4.905 * tt * tt))
        rot = Matrix.Rotation(c["w"] * tt, 4, c["axis"])
        out[name] = Matrix.Translation(p) @ rot
    return out
