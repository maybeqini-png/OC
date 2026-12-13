"""v6 (brief v6 T3 / R16): C09 - the frozen giant cannot react, so each hit breaks armour chips off it. They sit at the
cut on the contact frame and through the hit-stop, burst out over the two follow-through frames and then hang in the
air (time is stopped). Local act 3 frames 300-347; C10's dimension collapse takes them over in the full act 3 pass.
Absent from a frame's state = hidden (build.py rule)."""
import random

from mathutils import Matrix, Vector as V

HITS = (300, 312, 324, 336)
N = 5
NAMES = [f"fx_chip3_{k}_{i}" for k in range(len(HITS)) for i in range(N)]
_P = {}


def _params():
    if _P:
        return _P
    import anim
    rnd = random.Random(23)
    cc = anim.chest_center(anim.esegs_at(anim.C.TIME_STOP[0]))
    for k, h in enumerate(HITS):
        sw = anim.solve(anim.HERO, anim.hero_pose(h)[0], ("hand",))[0]["sword"]
        d = (sw.to_3x3() @ V((0, 0, 1))).normalized()
        p = sw @ V((0, 0, anim.GRIP_R)) + d * 0.55                 # on the blade, where it meets the armour
        out = V((p.x - cc.x, p.y - cc.y, 0.0)).normalized()
        for i in range(N):
            v = (out * rnd.uniform(0.5, 1.0) + V((rnd.uniform(-0.5, 0.5), rnd.uniform(-0.5, 0.5), rnd.uniform(-0.1, 0.8)))).normalized()
            _P[(k, i)] = dict(p=p.copy(), v=v * rnd.uniform(0.12, 0.26), s=rnd.uniform(0.03, 0.06),
                              ax=V((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))).normalized(), w=rnd.uniform(0.4, 1.2))
    return _P


def _cube(s):
    h = s / 2
    vs = [(x, y, z) for z in (-h, h) for y in (-h, h) for x in (-h * 1.6, h * 1.6)]     # a flat plate chip
    fs = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    return vs, fs


def meshes():
    rnd = random.Random(23)
    out = []
    for nm in NAMES:
        v, f = _cube(rnd.uniform(0.03, 0.06))
        out.append((nm, [(v, f, "enemy_armor")]))
    return out


def state(f):
    """World matrices at local act 3 frame f."""
    if not (HITS[0] <= f < 348):
        return {}
    P = _params()
    out = {}
    for k, h in enumerate(HITS):
        if f < h:
            continue
        e = 0.0 if f < h + 4 else (0.4 if f == h + 4 else 1.0)    # burst over the follow-through frames, then hang
        for i in range(N):
            q = P[(k, i)]
            out[f"fx_chip3_{k}_{i}"] = Matrix.Translation(q["p"] + q["v"] * e) @ Matrix.Rotation(q["w"] * e, 4, q["ax"])
    return out
