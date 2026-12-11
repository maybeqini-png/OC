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
import contact_depth as CD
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


# ---- v4.2 (main window, acceptance clip_blade_scabbard): the club must not go through her own body either
SELF_BODY = ("chest", "pelvis", "head", "l_thigh", "r_thigh", "l_shin", "r_shin", "l_foot", "r_foot",
             "l_upperarm", "r_upperarm", "l_forearm", "r_forearm")
_HGEO = {}


def _hgeo(key):
    if key not in _HGEO:
        import models
        vs, fs = [], []
        for pt in models.hero_defs()[key]:
            off = len(vs)
            vs += [Vector(v) for v in pt[0]]
            fs += [tuple(i + off for i in f) for f in pt[1]]
        _HGEO[key] = (vs, fs)
    return _HGEO[key]


def _wbvh(key, M):
    vs, fs = _hgeo(key)
    return BVHTree.FromPolygons([M @ v for v in vs], fs)


def self_clip(segs):
    """The acceptance test (checks.py clip_blade_scabbard) on solved segments: blade vs her body + right hand, scabbard
    vs her body (left hand / thumb excluded - they grip the scabbard). Club mode: blade and scabbard share the sword
    matrix. -> the first part it goes through (truthy), or False."""
    sm = segs["sword"]
    bl, sc = _wbvh("sword_blade", sm), _wbvh("hero_scabbard", sm)
    for n in SELF_BODY:
        if n in segs and segs[n] is not None:
            b = _wbvh("hero_" + n, segs[n])
            if bl.overlap(b) or sc.overlap(b):
                return n
    if segs.get("r_hand") is not None and bl.overlap(_wbvh("hero_r_hand", segs["r_hand"])):
        return "r_hand"
    return False


_EGEO = {}


def tap_gap(smat, parts, emats):
    """The acceptance measure of a kojiri tap (contacts12.mesh_dist): 0 if the scabbard mesh overlaps one of MUTE's
    `parts`, else the smallest vertex -> surface distance both ways (every 2nd vertex)."""
    import models
    sc = _wbvh("hero_scabbard", smat)
    svs = [smat @ v for v in _hgeo("hero_scabbard")[0]]
    best = 9.0
    for q in parts:
        if q not in emats:
            continue
        if q not in _EGEO:
            vs, fs = [], []
            for pt in models.enemy_defs()["enemy_" + q]:
                off = len(vs)
                vs += [Vector(v) for v in pt[0]]
                fs += [tuple(i + off for i in f) for f in pt[1]]
            _EGEO[q] = (vs, fs)
        vs, fs = _EGEO[q]
        wv = [emats[q] @ v for v in vs]
        eb = BVHTree.FromPolygons(wv, fs)
        if sc.overlap(eb):
            return 0.0
        for p in svs[::2]:
            r = eb.find_nearest(p)
            if r[0] is not None:
                best = min(best, r[3])
        for p in wv[::2]:
            r = sc.find_nearest(p)
            if r[0] is not None:
                best = min(best, r[3])
    return best


def _egeo(q):
    import models
    if q not in _EGEO:
        vs, fs = [], []
        for pt in models.enemy_defs()["enemy_" + q]:
            off = len(vs)
            vs += [Vector(v) for v in pt[0]]
            fs += [tuple(i + off for i in f) for f in pt[1]]
        _EGEO[q] = (vs, fs)
    return _EGEO[q]


def tap_view(hmats, smat, parts, emats, cam, lens, W=960, H=540, win=7):
    """v4.2 (main window): is the kojiri contact seen in the shot? hmats: her objects {"hero_...": Matrix} (body, sleeves,
    hair ...), smat: the club, parts: the tapped MUTE parts, emats: MUTE {part: Matrix}, cam: camera world Matrix, lens mm
    (36 mm sensor, horizontal fit). Like an ID pass: a ray per pixel of the (2 win + 1)^2 window round the projected
    contact point, first hit counted. -> (ray to the contact point unblocked, scabbard px, tapped-part px, (x, y))"""
    import models
    hd = models.hero_defs()
    obs = []                                            # (name, BVH)
    for n, M in hmats.items():
        if M is not None and n in hd and n not in ("hero_scabbard",) and abs(M.to_3x3().determinant()) > 1e-12:
            obs.append((n, _wbvh(n, M)))
    obs.append(("hero_scabbard", _wbvh("hero_scabbard", smat)))
    obs.append(("sword_blade", _wbvh("sword_blade", smat)))
    for q, M in emats.items():
        try:
            vs, fs = _egeo(q)
        except KeyError:
            continue
        obs.append(("enemy_" + q, BVHTree.FromPolygons([M @ v for v in vs], fs)))
    # contact point: midpoint of the closest scabbard vertex / part surface point
    best = (9.0, None)
    svs = [smat @ v for v in _hgeo("hero_scabbard")[0]]
    for n, b in obs:
        if n[6:] in parts:
            for p in svs:
                r = b.find_nearest(p)
                if r[0] is not None and r[3] < best[0]:
                    best = (r[3], (p + r[0]) * 0.5)
    if best[1] is None:
        return False, 0, 0, None
    c = best[1]
    inv = cam.inverted()
    pc = inv @ c
    if pc.z >= -1e-3:
        return False, 0, 0, None
    k = 18.0 / lens                                     # half sensor width / focal length
    x = int((pc.x / -pc.z / k + 1) * 0.5 * W)
    y = int((1 - pc.y / -pc.z / (k * H / W)) * 0.5 * H)
    eye = cam.translation
    R = cam.to_3x3()

    def first(o, d, dmax=1e9):
        hit = (dmax, None)
        for n, b in obs:
            r = b.ray_cast(o, d, hit[0])
            if r[0] is not None and r[3] < hit[0]:
                hit = (r[3], n)
        return hit[1]
    to_c = c - eye
    f = first(eye, to_c.normalized(), to_c.length + 0.01)
    ray_ok = f is None or f == "hero_scabbard" or f[6:] in parts
    sp = pp = 0
    for py in range(y - win, y + win + 1):
        for px in range(x - win, x + win + 1):
            if not (0 <= px < W and 0 <= py < H):
                continue
            nx = ((px + 0.5) / W * 2 - 1) * k
            ny = (1 - (py + 0.5) / H * 2) * k * H / W
            hn = first(eye, (R @ Vector((nx, ny, -1.0))).normalized())
            if hn in ("hero_scabbard", "sword_blade"):
                sp += 1
            elif hn is not None and hn[6:] in parts:
                pp += 1
    return ray_ok, sp, pp, (x, y)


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
            segs = solve(HERO, q, ("hand",))[0]
            smat = segs["sword"]
            dep = club_depths(smat, em)
            allow = taps.get(g, set())
            other = max([v for k, v in dep.items() if k not in allow] or [-9.0])
            tap = max([v for k, v in dep.items() if k in allow] or [-9.0])
            bad = max(0.0, other + clear)
            if allow:                                   # v4.2: touching / depth by the meshes, as the acceptance measures
                chk = set(allow) | ({"r_hand"} if "r_forearm" in allow else set())
                tg = tap_gap(smat, sorted(chk), em)
                md = max(CD.depth("hero_scabbard", models.hero_defs()["hero_scabbard"], smat, "enemy_" + q,
                                  models.enemy_defs()["enemy_" + q], em[q]) for q in chk if q in em)
                tap = md
                bad += max(0.0, tg - 0.010) + max(0.0, md - 0.003)     # 2 mm under the 5 mm limit
                if tg <= 0.0:                           # meshes overlap: the sampled depth can miss it - near touch only
                    bad += 0.002
            if bad == 0.0 or sv == (0, 0):
                if self_clip(segs):                     # through her own body: never a valid club angle
                    bad += 0.05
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
