"""v4.2 (main window, contact scan): her club - the sheathed sword - must not go into MUTE. Designed taps touch the
target part (<= 5 mm in, <= 1 cm off) and nothing else; every other frame keeps >= 1 cm off MUTE.

For a window of frames the club is turned about her right hand (the pose's rh_dir, her body frame) by the smallest
angle that does this; the turn per frame comes from one dynamic-programming pass over the whole window (turn 0 at both
ends, <= 12 deg change a frame), so the club moves continuously. The hand, the body and the timing are not changed.
Depth: spheres along the club axis (scabbard r 0.028 m, hilt r 0.017 m, every 2 cm) against each MUTE part's closed
mesh (nearest point; inside when behind its face).
"""
import math
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

import models
from rig import HERO, solve

SAMPLES = [(z / 100.0, 0.017 if z < 0 else 0.028) for z in range(-26, 79, 2)]
_GEO = {}


def _bvh(part):
    if part not in _GEO:
        vs, fs = [], []
        for pt in models.enemy_defs()["enemy_" + part]:
            off = len(vs)
            vs += [Vector(v) for v in pt[0]]
            fs += [tuple(i + off for i in f) for f in pt[1]]
        _GEO[part] = BVHTree.FromPolygons(vs, fs)
    return _GEO[part]


_DIRS = [Vector((0.31, 0.53, 0.79)).normalized(), Vector((-0.67, 0.21, -0.71)).normalized(), Vector((0.12, -0.93, 0.35)).normalized()]
_RAD = {}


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


def club_depths(smat, emats):
    """{MUTE part: deepest penetration (m, < 0 = clearance)} for the club matrix smat (parts within reach only).
    Inside = behind the nearest face and an odd number of crossings (both: MUTE's parts are unions of boxes)."""
    pts = [(smat @ Vector((0.0, 0.0, z)), r) for z, r in SAMPLES]
    mid = smat @ Vector((0.0, 0.0, 0.26))
    out = {}
    for part, M in emats.items():
        if M is None or abs(M.to_3x3().determinant()) < 1e-9 or ("enemy_" + part) not in models.enemy_defs():
            continue
        b = _bvh(part)
        if part not in _RAD:
            vs = [Vector(v) for pt in models.enemy_defs()["enemy_" + part] for v in pt[0]]
            c = sum(vs, Vector()) / len(vs)
            _RAD[part] = (c, max((v - c).length for v in vs))
        c, r0 = _RAD[part]
        if ((M @ c) - mid).length > r0 + 0.6:
            continue
        Mi = M.inverted()
        best = -9.0
        for p, r in pts:
            cl = Mi @ p
            loc, n, i, d = b.find_nearest(cl, 0.5)
            if loc is None:
                continue
            if (cl - loc).dot(n) < 0 and _inside(b, cl):
                pen = r + d
            else:
                pen = r - d
            best = max(best, pen)
        out[part] = best
    return out


def _turned(p, az, ang):
    d = Vector(p["rh_dir"]).normalized()
    if ang == 0:
        return p
    a = d.orthogonal().normalized()
    a = Matrix.Rotation(math.radians(az), 3, d) @ a
    q = dict(p)
    q["rh_dir"] = tuple(Matrix.Rotation(math.radians(ang), 3, a) @ d)
    return q


def solve_window(frames, pose_fn, emats_fn, taps=None, clear=0.01, step=3, max_ang=60, max_delta=12, end_free=False):
    """frames: list of frames; pose_fn(g) -> hero pose dict (club in the right hand); emats_fn(g) -> {part: Matrix};
    taps: {g: set(parts allowed to touch)}. -> {g: (az, ang)} and a per-frame report."""
    taps = taps or {}
    states = [(0, 0)] + [(az, ang) for ang in range(step, max_ang + 1, step) for az in range(0, 360, 45)]
    ev = {}
    for g in frames:
        p0 = pose_fn(g)
        em = emats_fn(g)
        for sv in states:
            q = _turned(p0, *sv)
            smat = solve(HERO, q, ("hand",))[0]["sword"]
            dep = club_depths(smat, em)
            allow = taps.get(g, set())
            other = max([v for k, v in dep.items() if k not in allow] or [-9.0])
            tap = max([v for k, v in dep.items() if k in allow] or [-9.0])
            bad = max(0.0, other + clear)
            if allow:
                bad += max(0.0, tap - 0.005) + max(0.0, -tap - 0.01)
            ev[(g, sv)] = (bad, other, tap)

    def node(g, sv):
        return sv[1] * 0.02 + (1000.0 + 1000.0 * ev[(g, sv)][0] if ev[(g, sv)][0] > 0 else 0.0)

    def dirv(sv):
        return Vector((math.cos(math.radians(sv[0])) * math.sin(math.radians(sv[1])),
                       math.sin(math.radians(sv[0])) * math.sin(math.radians(sv[1])), math.cos(math.radians(sv[1]))))

    def edge(u, v):
        a = math.degrees(dirv(u).angle(dirv(v), 0.0))
        return 1e6 if a > max_delta else 0.05 * a
    cost = {sv: (node(frames[0], sv) + edge((0, 0), sv), None) for sv in states}
    back = [cost]
    for g in frames[1:]:
        prev = back[-1]
        cur = {}
        for sv in states:
            bu, bc = None, 1e18
            for u, (cu, _) in prev.items():
                c = cu + edge(u, sv)
                if c < bc:
                    bc, bu = c, u
            cur[sv] = (bc + node(g, sv), bu)
        back.append(cur)
    last = min(back[-1], key=lambda sv: back[-1][sv][0] + (0.0 if end_free else edge(sv, (0, 0))))
    path = [last]
    for k in range(len(frames) - 1, 0, -1):
        path.append(back[k][path[-1]][1])
    path.reverse()
    choice = dict(zip(frames, path))
    report = {g: {"turn": choice[g], "other_mm": round(1000 * ev[(g, choice[g])][1], 1),
                  "tap_mm": round(1000 * ev[(g, choice[g])][2], 1) if taps.get(g) else None,
                  "ok": ev[(g, choice[g])][0] == 0} for g in frames}
    return choice, report


def apply(p, sv):
    return _turned(p, *sv)
