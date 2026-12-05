"""v4.1 domain = the inner sanctuary of the shrine (本殿内陣), design doc combat_scene_v2.md section 4.2.

Replaces the v4 gold folding screens. Local finisher frames (0..719); everything is hidden before 108.

Layout (metres, world): she stands at H0 = (0, -5) facing south (the cameras); MUTE kneels at (0, 0).
  - pillar rows x = +-PX, pairs at PY (near -> far = south -> north); the halo (diameter 16 m) fits between the rows
  - black lacquer floor: rings spreading from the enso (108-120), then the wavy mirror (fx_mirror) takes over
  - misu (bamboo blinds) between the pillars of each row, two layers; the east row is left open in its far half
  - lattice doors (koshi-do) on the east side of the far half: the real sun (az -31 deg, el 12 deg) comes in
    through them as light shafts with frozen dust - the doors cannot sit on the north end wall, the sun is south-east
  - coffered ceiling (gotenjo) at CZ: the cells swing shut 192-228 from the rim to the cell over her head (last at 228)
  - sacred mirror on a cloud stand at the far (north) end
  - shimenawa + shide between the pillar pair in front of her (y = -8), pulled taut 150-192, shide frozen mid-flutter
  - entrance nageshi (y = NAGESHI_Y) with the votive ema; C10 = the ema comes down behind the collapsing enemy
  - 588: every piece peels off and drifts down with air drag, shrinking away (same dusk behind)
"""
import math
import random
import zlib
from mathutils import Matrix, Vector

V = Vector
HIDE = Matrix.Diagonal((0, 0, 0, 1))
H0 = V((0.0, -5.0, 0.0))

PX = 9.2
PR = 0.42                                   # pillar radius
PH = 12.0                                   # pillar height = ceiling height
PY = [-12.0, -8.0, -4.0, 0.0, 4.0, 8.0]
N_DRUM = 4
PILLAR_T0, PILLAR_DT, PILLAR_DUR = 120, 7, 13          # pair k rises over [120 + 7k, 120 + 7k + 13] -> last done at 168
CZ = PH
CELL = 1.8
CX0, CX1 = -10.8, 10.8
CY0, CY1 = -14.4, 10.8
CEIL_T0, CEIL_LAST, CEIL_DUR = 192, 222, 6              # farthest cell starts 192, the cell over her head closes at 228
MISU_TOP, MISU_H = 11.0, 7.0
N_MISU_BAND = 3
MISU_T0, MISU_DT, MISU_DUR = 150, 2.2, 9
DOOR_X = 10.8
DOOR_Y = [(0.0, 2.5), (2.5, 5.0), (5.0, 7.5), (7.5, 10.0)]
DOOR_Z = (0.9, 6.4)
DOOR_T0, DOOR_DUR = 120, 20
NORTH_Y = 10.8
MIRROR_C = V((0.0, 10.15, 1.75))
MIRROR_R = 0.6
MIRROR_T0, MIRROR_DUR = 126, 14
SHAFT_ON = 140
SUN_TO = V((0.8384, -0.5038, 0.2079))   # direction to the real sun (same as the plaza sun lamp)
ROPE_Y, ROPE_Z = -8.0, 10.2
N_ROPE = 14
ROPE_SAG0, ROPE_SAG1 = 3.0, 0.9
ROPE_T = (150, 192)
SHIDE_AT = [2, 4, 6, 8, 10, 12]
NAGESHI_Y, NAGESHI_Z = 2.0, 6.0
EMA_W, EMA_H = 2.6, 1.9
PASTE = (348, 384)                       # C10 (collapse window): the ema comes down behind the enemy
PEEL = 588
N_DUST = 140
N_FLOOR = 8
FLOOR_R = [0.0, 1.1, 2.0, 3.2, 5.0, 7.5, 11.0, 16.0, 30.0]
FLOOR_T0, FLOOR_DT = 108, 1.5
COLLAPSE_C = None


def init(collapse_c):
    global COLLAPSE_C
    COLLAPSE_C = collapse_c.copy()


def ease(t, kind="io"):
    t = min(max(t, 0.0), 1.0)
    if kind == "out":
        return 1 - (1 - t) * (1 - t)
    if kind == "in":
        return t * t
    return t * t * (3 - 2 * t)


# ----------------------------------------------------------------------------- inventory (shared with build.py)
def pillars():
    """[(name, pillar index, pair k, x, y, drum s)]"""
    out = []
    for k, y in enumerate(PY):
        for side, x in ((0, -PX), (1, PX)):
            i = 2 * k + side
            for s in range(N_DRUM):
                out.append((f"nj_pillar{i:02d}_{s}", i, k, x, y, s))
    return out


def misu_panels():
    """[(j, x, y0, y1, layer)] in drop order (layer 1 first, near -> far)."""
    out = []
    for layer, dx in ((1, 0.0), (2, 1.25)):
        for g in range(len(PY) - 1):
            y0, y1 = PY[g], PY[g + 1]
            for side in (-1, 1):
                if side > 0 and y0 >= 0.0:
                    continue                            # east far half stays open: the sun comes in there
                out.append((side * (PX + dx), y0, y1, layer))
    return [(j, x, y0, y1, l) for j, (x, y0, y1, l) in enumerate(out)]


def misu_names():
    return [f"nj_misu{j:02d}_{b}" for j, *_ in misu_panels() for b in range(N_MISU_BAND)]


def ceil_cells():
    """[(name, cx, cy, start frame, hinge axis 'x'|'y', hinge sign)] sorted by start."""
    cells = []
    nx, ny = int(round((CX1 - CX0) / CELL)), int(round((CY1 - CY0) / CELL))
    for ix in range(nx):
        for iy in range(ny):
            cx, cy = CX0 + (ix + 0.5) * CELL, CY0 + (iy + 0.5) * CELL
            d = math.hypot(cx - H0.x, cy - H0.y)
            cells.append((d, ix, iy, cx, cy))
    cells.sort(key=lambda c: -c[0])                     # farthest first
    n = len(cells)
    out = []
    for r, (d, ix, iy, cx, cy) in enumerate(cells):
        st = CEIL_T0 + (CEIL_LAST - CEIL_T0) * r / float(n - 1)
        dx, dy = cx - H0.x, cy - H0.y
        if abs(dx) > abs(dy):
            axis, sgn = "y", (1 if dx > 0 else -1)        # hinge on the outer x edge
        else:
            axis, sgn = "x", (1 if dy > 0 else -1)
        out.append((f"nj_ceil{ix:02d}_{iy:02d}", cx, cy, st, axis, sgn))
    return out


def door_names():
    return [f"nj_door{d}_{h}" for d in range(len(DOOR_Y)) for h in range(2)]


def ewalls():
    """East wall above / below each lattice door: [(name, door, size y, size z)]."""
    out = []
    for d, (y0, y1) in enumerate(DOOR_Y):
        out.append((f"nj_ewall{d}_lo", d, y1 - y0, DOOR_Z[0]))
        out.append((f"nj_ewall{d}_hi", d, y1 - y0, PH - DOOR_Z[1]))
    return out


def _ewall(name, d, sz, f):
    y0, y1 = DOOR_Y[d]
    zc = sz / 2 if name.endswith("_lo") else DOOR_Z[1] + sz / 2
    return Matrix.Translation((0, 0, 0)) @ _door_lift(d, f) @ Matrix.Translation((DOOR_X + 0.08, 0.5 * (y0 + y1), zc))


def _door_lift(d, f):
    t0 = DOOR_T0 + 3 * d
    if f < t0:
        return HIDE
    rise = ease((f - t0) / float(DOOR_DUR - 3 * d), "out")
    return Matrix.Translation((0, 0, -PH * (1 - rise)))


def wall_tiles():
    """North end wall behind the mirror, split in tiles for the peel: [(name, cx, cz, w, h)]."""
    out = []
    nx, nz = 6, 3
    w, h = 2 * (PX + 1.4) / nx, PH / nz
    for ix in range(nx):
        for iz in range(nz):
            out.append((f"nj_wall{ix}_{iz}", -(PX + 1.4) + (ix + 0.5) * w, (iz + 0.5) * h, w, h))
    return out


def rope_names():
    return [f"nj_rope{r:02d}" for r in range(N_ROPE)]


def shide_names():
    return [f"nj_shide{s}" for s in range(len(SHIDE_AT))]


def nageshi_names():
    return [f"nj_nageshi{q}" for q in range(4)]


def floor_names():
    return [f"nj_floor{k}" for k in range(N_FLOOR)]


def shaft_names():
    return [f"fx_nj_shaft{d}" for d in range(len(DOOR_Y))]


def dust_names():
    return [f"fx_nj_dust{i:03d}" for i in range(N_DUST)]


def light_travel():
    return -SUN_TO.normalized()


_rnd = random.Random(41)
DUST_POS = []
for _i in range(N_DUST):
    d = _rnd.randrange(len(DOOR_Y))
    y0, y1 = DOOR_Y[d]
    p0 = V((DOOR_X, _rnd.uniform(y0 + 0.2, y1 - 0.2), _rnd.uniform(DOOR_Z[0] + 0.3, DOOR_Z[1] - 0.3)))
    s = _rnd.uniform(1.0, 14.0)
    p = p0 + light_travel() * s
    if p.z < 0.15 or p.x < -PX or p.y > NORTH_Y - 0.3:
        p = p0 + light_travel() * 1.5
    DUST_POS.append((p, _rnd.uniform(0.012, 0.024), _rnd.uniform(0, 6.28)))


# ----------------------------------------------------------------------------- rest placements
def pillar_rest(x, y, s):
    return Matrix.Translation((x, y, (s + 0.5) * PH / N_DRUM))


def misu_rest(x, y0, y1, b):
    """Band b of a blind: object origin at the band's TOP edge (unrolls downwards)."""
    return Matrix.Translation((x, 0.5 * (y0 + y1), MISU_TOP - b * MISU_H / N_MISU_BAND))


def door_rest(d, h):
    y0, y1 = DOOR_Y[d]
    zm = 0.5 * (DOOR_Z[0] + DOOR_Z[1])
    return Matrix.Translation((DOOR_X, 0.5 * (y0 + y1), (DOOR_Z[0] + zm) / 2 if h == 0 else (zm + DOOR_Z[1]) / 2))


def rope_points(sag):
    a = V((-PX + PR, ROPE_Y, ROPE_Z))
    b = V((PX - PR, ROPE_Y, ROPE_Z))
    pts = []
    for r in range(N_ROPE + 1):
        u = r / float(N_ROPE)
        p = a.lerp(b, u)
        p.z -= sag * 4 * u * (1 - u)
        pts.append(p)
    return pts


def rope_sag(f):
    return ROPE_SAG0 + (ROPE_SAG1 - ROPE_SAG0) * ease((f - ROPE_T[0]) / float(ROPE_T[1] - ROPE_T[0]))


def seg_matrix(p, q):
    """Unit segment along local +x (length 1) mapped onto p->q."""
    d = q - p
    L = d.length
    x = d.normalized()
    y = V((0, 0, 1)).cross(x).normalized()
    z = x.cross(y)
    R = Matrix((x, y, z)).transposed().to_4x4()
    return Matrix.Translation(p) @ R @ Matrix.Diagonal((L, 1, 1, 1))


SHIDE_FLUTTER = [(_rnd.uniform(18, 42), _rnd.uniform(-25, 25)) for _ in SHIDE_AT]


def ema_rest():
    return Matrix.Translation((0.0, NAGESHI_Y - 0.12, NAGESHI_Z - 0.18 - EMA_H / 2)) @ Matrix.Rotation(math.pi, 4, "Z")


def ema_paste():
    """C10: right behind the flattened enemy (its painted face towards the cameras in the south)."""
    return Matrix.Translation((COLLAPSE_C.x, COLLAPSE_C.y + 0.08, COLLAPSE_C.z)) @ Matrix.Rotation(math.pi, 4, "Z")


# ----------------------------------------------------------------------------- peel (588): flakes drift down with drag
def peel(name, M0, f):
    """M0 = matrix at 587. Small start speed, air drag (terminal velocity), sway, slow tumble, shrink away 30-60 frames in."""
    hv = zlib.crc32(name.encode())                      # deterministic across processes (str hash is salted)
    h = (hv & 0xFFFF) / 65535.0
    h2 = ((hv >> 16) & 0xFFFF) / 65535.0
    delay = 26.0 * h
    dt = f - PEEL - delay
    if dt <= 0:
        return M0
    tau, vt = 8.0, 0.045 + 0.03 * h2
    drop = vt * (dt - tau * (1 - math.exp(-dt / tau)))
    sway = math.sin(0.15 * dt + 6.28 * h) * 0.25 * (1 - math.exp(-dt / 12.0))
    ax = V((math.cos(6.28 * h2), math.sin(6.28 * h2), 0.4)).normalized()
    sc = 1.0 if dt < 30 else max(0.0, 1.0 - (dt - 30) / 30.0)
    if sc <= 0:
        return HIDE
    p0 = M0.to_translation()
    rot = M0.to_3x3().to_4x4()
    sx, sy, sz = M0.to_scale()
    sr = Matrix.Rotation((0.03 + 0.03 * h) * dt, 4, ax)
    return (Matrix.Translation(p0 + V((sway, 0.6 * sway, -drop))) @ sr @ rot.normalized() @ Matrix.Diagonal((sx * sc, sy * sc, sz * sc, 1)))


# ----------------------------------------------------------------------------- per-frame matrices
def _pillar(x, y, k, s, f):
    t0 = PILLAR_T0 + PILLAR_DT * k
    if f < t0:
        return HIDE
    rise = ease((f - t0) / float(PILLAR_DUR), "out")
    return Matrix.Translation((0, 0, -PH * (1 - rise))) @ pillar_rest(x, y, s)


def _misu(j, x, y0, y1, b, f):
    t0 = MISU_T0 + MISU_DT * j
    if f < t0:
        return HIDE
    t = (f - t0) / float(MISU_DUR)
    drop = 6.0 * (1 - ease(t / 0.35, "out"))                         # rolled blind comes down from the dark above
    u = min(1.0, max(0.0, (t - 0.3) / 0.7)) * N_MISU_BAND - b        # then unrolls band by band
    sz = max(0.02 if b == 0 else 0.0, min(1.0, u))
    if sz <= 0:
        return HIDE
    return Matrix.Translation((0, 0, drop)) @ misu_rest(x, y0, y1, b) @ Matrix.Diagonal((1, 1, sz, 1))


def _door(d, h, f):
    return _door_lift(d, f) @ door_rest(d, h)


def _wall(cx, cz, f):
    t0 = PILLAR_T0 + PILLAR_DT * (len(PY) - 1)
    if f < t0:
        return HIDE
    rise = ease((f - t0) / float(PILLAR_DUR), "out")
    return Matrix.Translation((cx, NORTH_Y, cz - PH * (1 - rise)))


def _ceil(cx, cy, st, axis, sgn, f):
    if f < st:
        return HIDE
    a = (math.pi / 2) * (1 - ease((f - st) / float(CEIL_DUR), "in"))   # swings shut like a lid, accelerating
    if axis == "y":
        hinge = V((cx + sgn * CELL / 2, cy, CZ))
        R = Matrix.Rotation(sgn * a, 4, "Y")
    else:
        hinge = V((cx, cy + sgn * CELL / 2, CZ))
        R = Matrix.Rotation(-sgn * a, 4, "X")
    return Matrix.Translation(hinge) @ R @ Matrix.Translation(V((cx, cy, CZ)) - hinge)


def _rope(r, f):
    t0 = PILLAR_T0 + PILLAR_DT * 1
    if f < t0:
        return HIDE
    rise = ease((f - t0) / float(PILLAR_DUR), "out")
    pts = rope_points(rope_sag(f))
    return Matrix.Translation((0, 0, -PH * (1 - rise))) @ seg_matrix(pts[r], pts[r + 1])


def _shide(s, f):
    t0 = PILLAR_T0 + PILLAR_DT * 1
    if f < t0:
        return HIDE
    rise = ease((f - t0) / float(PILLAR_DUR), "out")
    p = rope_points(rope_sag(f))[SHIDE_AT[s]]
    tilt, yaw = SHIDE_FLUTTER[s]
    k = ease((f - ROPE_T[0]) / float(ROPE_T[1] - ROPE_T[0]))           # lifts into its frozen flutter as the rope tightens
    return (Matrix.Translation(p + V((0, 0, -0.10 - PH * (1 - rise)))) @ Matrix.Rotation(math.radians(yaw * k), 4, "Z")
            @ Matrix.Rotation(math.radians(tilt * k), 4, "X"))


def _nageshi(q, f):
    t0 = PILLAR_T0 + PILLAR_DT * 3
    if f < t0:
        return HIDE
    rise = ease((f - t0) / float(PILLAR_DUR), "out")
    w = 2 * PX / 4
    return Matrix.Translation((-PX + (q + 0.5) * w, NAGESHI_Y, NAGESHI_Z - PH * (1 - rise)))


def _ema(f):
    t0 = PILLAR_T0 + PILLAR_DT * 3
    if f < t0:
        return HIDE
    rise = ease((f - t0) / float(PILLAR_DUR), "out")
    m = Matrix.Translation((0, 0, -PH * (1 - rise))) @ ema_rest()
    if f >= PASTE[0] and COLLAPSE_C is not None:
        k = ease((f - PASTE[0]) / float(PASTE[1] - PASTE[0]))
        a, b = ema_rest(), ema_paste()
        m = Matrix.Translation(a.to_translation().lerp(b.to_translation(), k)) @ a.to_3x3().to_4x4()
    return m


def _mirror(part, f):
    if f < MIRROR_T0:
        return HIDE
    rise = ease((f - MIRROR_T0) / float(MIRROR_DUR), "out")
    base = Matrix.Translation((0, 0, -3.0 * (1 - rise)))
    if part == "mirror":
        return base @ Matrix.Translation(MIRROR_C) @ Matrix.Rotation(math.pi / 2, 4, "X")
    return base @ Matrix.Translation((MIRROR_C.x, MIRROR_C.y, 0.0))


FLOOR_HANDOVER = 176          # the flat lacquer rings stay until the plaza bands under them have flown off, then the
                              # rippling lacquer (fx_mirror, under the old ground level) is the floor


def _floor(k, f):
    t0 = FLOOR_T0 + FLOOR_DT * k
    if f < t0 or f >= FLOOR_HANDOVER:
        return HIDE
    return Matrix.Translation((H0.x, H0.y, 0.0015))


def build_state(f):
    """All naijin objects at local frame f (before the peel)."""
    out = {}
    for name, i, k, x, y, s in pillars():
        out[name] = _pillar(x, y, k, s, f)
    for j, x, y0, y1, layer in misu_panels():
        for b in range(N_MISU_BAND):
            out[f"nj_misu{j:02d}_{b}"] = _misu(j, x, y0, y1, b, f)
    for d in range(len(DOOR_Y)):
        for h in range(2):
            out[f"nj_door{d}_{h}"] = _door(d, h, f)
    for name, d, sy, sz in ewalls():
        out[name] = _ewall(name, d, sz, f)
    for name, cx, cz, w, h in wall_tiles():
        out[name] = _wall(cx, cz, f)
    for name, cx, cy, st, axis, sgn in ceil_cells():
        out[name] = _ceil(cx, cy, st, axis, sgn, f)
    for r in range(N_ROPE):
        out[f"nj_rope{r:02d}"] = _rope(r, f)
    for s in range(len(SHIDE_AT)):
        out[f"nj_shide{s}"] = _shide(s, f)
    for q in range(4):
        out[f"nj_nageshi{q}"] = _nageshi(q, f)
    out["nj_ema"] = _ema(f)
    out["nj_mirror"] = _mirror("mirror", f)
    out["nj_stand"] = _mirror("stand", f)
    for k in range(N_FLOOR):
        out[f"nj_floor{k}"] = _floor(k, f)
    on = f >= SHAFT_ON
    for d in range(len(DOOR_Y)):
        out[f"fx_nj_shaft{d}"] = Matrix.Identity(4) if on else HIDE
    for i, (p, s, a) in enumerate(DUST_POS):
        out[f"fx_nj_dust{i:03d}"] = (Matrix.Translation(p) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Diagonal((s, s, s, 1))) if on else HIDE
    return out


_REST = None


def state(f):
    """Local frame f -> {name: Matrix}. Hidden before 108 and after the peel has finished; frozen 228..587."""
    global _REST
    if f < 108:
        return {n: HIDE for n in build_state(0)}
    if f < PEEL:
        return build_state(min(f, PEEL - 1))
    if _REST is None:
        _REST = build_state(PEEL - 1)
    out = {}
    for n, M0 in _REST.items():
        if n.startswith("nj_floor"):
            out[n] = HIDE
        elif n.startswith("fx_nj_shaft"):
            out[n] = M0 if f < PEEL + 2 else HIDE                     # the light shafts go out with the walls
        else:
            out[n] = peel(n, M0, f) if abs(M0.determinant()) > 1e-12 else HIDE
    return out


def all_names():
    return list(build_state(0).keys())
