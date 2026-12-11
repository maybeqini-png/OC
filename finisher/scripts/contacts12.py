"""v4 acceptance measurements for acts 1-2 (global frames 0..1079) + the cross-act continuity items.

Everything is read back from the saved .blend (frame_set + matrix_world + mesh vertices), not from the authoring code.
Used by checks.py (measure(...)); standalone: python contacts12.py  -> prints JSON.
"""
import os
import sys
import json
import math

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: F401  (mathutils comes with bpy)
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import timeline as T

PILLAR_XY, PILLAR_R = (-2.5, 6.5), 0.16
HERO_SKIP = ("hero_tail", "hero_lock", "hero_hair", "hero_cord", "hero_bead", "hero_sleeve", "hero_cuff", "hero_lid",
             "hero_mouth", "hero_jaw")


class Sampler:
    """Reads object matrices from the open .blend on demand (cached per frame)."""

    def __init__(self, bpy):
        self.bpy = bpy
        self.sc = bpy.context.scene
        self.objs = bpy.data.objects
        self.LV = {ob.name: np.array([list(v.co) + [1.0] for v in ob.data.vertices]) for ob in self.objs if ob.type == "MESH"}
        self.POLY = {ob.name: [tuple(p.vertices) for p in ob.data.polygons] for ob in self.objs if ob.type == "MESH"}
        self.cache = {}

    def mats(self, g):
        if g not in self.cache:
            self.sc.frame_set(g)
            self.cache[g] = {n: np.array(self.objs[n].matrix_world) for n in self.LV}
        return self.cache[g]

    def M(self, n, g):
        return self.mats(g)[n]

    def wv(self, n, g):
        return (self.LV[n] @ self.M(n, g).T)[:, :3]

    def visible(self, n, g):
        return abs(np.linalg.det(self.M(n, g)[:3, :3])) > 1e-9

    def bvh(self, n, g):
        return BVHTree.FromPolygons([Vector(x) for x in self.wv(n, g)], self.POLY[n])

    def names(self, prefix, g, skip=()):
        return [n for n in self.LV if n.startswith(prefix) and not n.startswith(skip) and self.visible(n, g)]


def mesh_dist(S, a, b, g):
    """(overlap?, min distance) between two lists of objects at frame g (vertex -> surface, both ways)."""
    best, hit = 9.0, False
    for na in a:
        ta = S.bvh(na, g)
        for nb in b:
            tb = S.bvh(nb, g)
            if ta.overlap(tb):
                hit = True
            for p in S.wv(na, g)[::2]:
                r = tb.find_nearest(Vector(p))
                if r[0] is not None:
                    best = min(best, r[3])
            for p in S.wv(nb, g)[::2]:
                r = ta.find_nearest(Vector(p))
                if r[0] is not None:
                    best = min(best, r[3])
    return hit, (0.0 if hit else best)


def nose_point(S, g):
    lv = S.LV["hero_head"][:, :3]
    mid = lv[np.abs(lv[:, 0]) < 0.012]
    i = np.argmax(mid[:, 1])
    p = np.append(mid[i], 1.0) @ S.M("hero_head", g).T
    return Vector(p[:3])


def scab_tip(S, g):
    """kojiri: the scabbard end farthest from the mouth (local +z; the mouth sits at z = 0 by the tsuba)."""
    lv = S.LV["hero_scabbard"]
    i = np.argmax(lv[:, 2])
    return Vector((lv[i] @ S.M("hero_scabbard", g).T)[:3])


def measure(S, v3_axe_rest=None):
    R = {}
    hero = lambda g: S.names("hero_", g, HERO_SKIP)
    # ---- B01: axe edge 5-15 cm from her nose at the closest pass, no touch
    rows = []
    for g in range(T.EV["b01_closest"] - 6, T.EV["b01_closest"] + 7):
        n = nose_point(S, g)
        t = S.bvh("enemy_axe", g)
        d = t.find_nearest(n)[3]
        rows.append((d, g))
    dmin, gmin = min(rows)
    touch, _ = mesh_dist(S, ["enemy_axe"], hero(gmin), gmin)
    R["B01_axe_nose"] = {"min_dist_m": round(dmin, 4), "frame": gmin, "touches_her": touch,
                         "pass": 0.05 <= dmin <= 0.15 and not touch}
    # ---- B03: the sheathed sword touches MUTE's wrist / forearm (456) and knee / shin (470)
    for key, f, parts in (("B03_wrist", T.EV["b03_wrist"], ["enemy_r_forearm", "enemy_r_hand"]),
                          ("B03_knee", T.EV["b03_knee"], ["enemy_r_thigh", "enemy_r_shin"])):
        hit, d = mesh_dist(S, ["hero_scabbard"], [p for p in parts if p in S.LV], f)
        # v4.2 (main window, contact scan): a designed tap touches (<= 5 mm in - measured in scene_contacts.json) instead
        # of passing through; touching = intersecting or within 1 cm, as the B04 helmet / B07 checks
        R[key] = {"frame": f, "intersects": hit, "min_dist_m": round(d, 4), "pass": hit or d <= 0.01}
    # ---- B04: right foot planted on the haft 501..509 without sliding (<= 1 cm), on the haft surface
    f0, f1 = T.EV["b04_foot_on"], T.EV["b04_foot_off"]
    t0 = S.bvh("enemy_axe", f0)
    fv = S.wv("hero_r_foot", f0)
    ds = [t0.find_nearest(Vector(p))[3] for p in fv]
    idx = int(np.argmin(ds))
    p0 = fv[idx]
    drift, gap = 0.0, 0.0
    for g in range(f0, f1 + 1):
        p = S.wv("hero_r_foot", g)[idx]
        drift = max(drift, float(np.linalg.norm(p - p0)))
        gap = max(gap, S.bvh("enemy_axe", g).find_nearest(Vector(p))[3])
    # v4.2 (main window): the distance to the haft is signed - in the haft negative (deepest penetration, both ways), off it
    # positive (closest mesh-to-mesh distance, every vertex both ways); every frame within -5 .. +10 mm. The old unsigned
    # number (one vertex's distance to the surface) read 9 mm for a vertex beside a toe that was 6 mm in.
    import contact_depth as CD
    import models
    from mathutils import Matrix
    hd, ed = models.hero_defs(), models.enemy_defs()
    signed = []
    for g in range(f0, f1 + 1):
        tf, ta = S.bvh("hero_r_foot", g), S.bvh("enemy_axe", g)
        if tf.overlap(ta):
            d = -CD.depth("hero_r_foot", hd["hero_r_foot"], Matrix(S.M("hero_r_foot", g).tolist()),
                          "enemy_axe", ed["enemy_axe"], Matrix(S.M("enemy_axe", g).tolist()))
        else:
            d = min(min(ta.find_nearest(Vector(p))[3] for p in S.wv("hero_r_foot", g)),
                    min(tf.find_nearest(Vector(p))[3] for p in S.wv("enemy_axe", g)))
        signed.append(round(1000 * d, 1))
    R["B04_foot_on_haft"] = {"frames": [f0, f1], "max_slide_m": round(drift, 4), "signed_gap_mm_per_frame": signed,
                             "unsigned_vertex_gap_m_old_measure": round(gap, 4),
                             "pass": drift <= 0.01 and all(-5.0 <= s <= 10.0 for s in signed)}
    f = T.EV["b04_helmet"]
    hit, d = mesh_dist(S, ["hero_scabbard"], [n for n in ("enemy_head", "enemy_kuwagata") if n in S.LV], f)
    R["B04_kojiri_helmet"] = {"frame": f, "intersects": hit, "min_dist_m": round(d, 4), "pass": hit or d <= 0.01}
    # ---- B07: the backhand hits her (606)
    f = T.EV["b07_hit"]
    hit, d = mesh_dist(S, [n for n in ("enemy_axe", "enemy_r_hand", "enemy_r_forearm") if n in S.LV], hero(f), f)
    R["B07_backhand_hit"] = {"frame": f, "intersects": hit, "min_dist_m": round(d, 4), "pass": hit or d <= 0.01}
    # ---- B08: she reaches the haiden pillar (632)
    f = T.EV["b08_pillar"]
    gaps = []
    for n in hero(f):
        v = S.wv(n, f)
        gaps.append(float(np.min(np.hypot(v[:, 0] - PILLAR_XY[0], v[:, 1] - PILLAR_XY[1]) - PILLAR_R)))
    R["B08_pillar"] = {"frame": f, "min_gap_m": round(min(gaps), 4), "pass": -0.03 <= min(gaps) <= 0.01}
    # ---- B12: she is >= 0.5 m from the axe all through the strike (816..851)
    dmin = 9.0
    for g in range(816, 852, 3):
        ax = S.wv("enemy_axe", g)
        for n in hero(g):
            v = S.wv(n, g)
            d = np.min(np.linalg.norm(v[:, None, :] - ax[None, ::3, :], axis=2))
            dmin = min(dmin, float(d))
    R["B12_axe_clearance"] = {"frames": [816, 851], "min_dist_m": round(dmin, 3), "pass": dmin >= 0.5}
    # ---- B16: kojiri on the haft (1038)
    f = T.AXE_KNOCK
    tip = scab_tip(S, f)
    d = S.bvh("enemy_axe", f).find_nearest(tip)[3]
    hit, dd = mesh_dist(S, ["hero_scabbard"], ["enemy_axe"], f)
    R["B16_kojiri_haft"] = {"frame": f, "kojiri_to_axe_m": round(d, 4), "scabbard_intersects_axe": hit,
                            "pass": d <= 0.02 and (hit or dd <= 0.01)}
    # ---- beads: 9 before 672, 8 from 672; on her back after the tasuki is tied (936)
    beads = sorted(n for n in S.LV if n.startswith("hero_bead"))
    bad = []
    for g in list(range(0, 1800, 24)) + [671, 672, 673]:
        nv = sum(1 for n in beads if S.visible(n, g))
        want = 9 if g < T.BEAD_BREAK else 8
        if nv != want:
            bad.append((g, nv))
    back_bad = []
    for g in list(range(936, 1080, 12)) + list(range(1080, 1800, 48)):
        ch = S.M("hero_chest", g)
        fwd = ch[:3, 1] / np.linalg.norm(ch[:3, 1])
        for n in beads:
            if S.visible(n, g):
                if float(np.dot(S.M(n, g)[:3, 3] - ch[:3, 3], fwd)) > 0.0:
                    back_bad.append((g, n))
                    break
    R["beads"] = {"count_errors": bad[:10], "not_on_back_after_936": back_bad[:10], "pass": not bad and not back_bad}
    # ---- the blade never leaves the scabbard before the first draw (1320)
    lv = S.LV["hero_scabbard"][:, :3]
    lo, hi = lv.min(axis=0) - 0.004, lv.max(axis=0) + 0.004
    worst = (0.0, None)
    for g in range(0, T.FIRST_DRAW, 4):
        inv = np.linalg.inv(S.M("hero_scabbard", g))
        bl = np.c_[S.wv("sword_blade", g), np.ones(len(S.LV["sword_blade"]))] @ inv.T
        out = np.maximum(lo - bl[:, :3], 0) + np.maximum(bl[:, :3] - hi, 0)
        o = float(np.max(np.linalg.norm(out, axis=1)))
        if o > worst[0]:
            worst = (o, g)
    R["blade_sheathed_before_1320"] = {"max_blade_outside_scabbard_m": round(worst[0], 4), "worst_frame": worst[1],
                                       "pass": worst[0] <= 0.005}
    # ---- axe lands at 1110 where the v3 axe rested at C01 f30 (<= 5 cm), and stays there
    a = S.M("enemy_axe", T.AXE_LAND)[:3, 3]
    still = max(float(np.linalg.norm(S.M("enemy_axe", g)[:3, 3] - a)) for g in range(T.AXE_LAND, T.AXE_LAND + 60, 6))
    R["axe_landing"] = {"frame": T.AXE_LAND, "pos": [round(x, 3) for x in a], "moves_after_landing_m": round(still, 4)}
    if v3_axe_rest is not None:
        e = float(np.linalg.norm(a - np.array(v3_axe_rest)))
        R["axe_landing"].update({"v3_rest": [round(x, 3) for x in v3_axe_rest], "error_m": round(e, 4), "pass": e <= 0.05 and still <= 0.005})
    else:
        R["axe_landing"]["pass"] = still <= 0.005
    R["pass"] = all(v.get("pass", True) for v in R.values() if isinstance(v, dict))
    return R


def v3_axe_rest(blend):
    """Axe position at C01 frame 30 in the archived v3 / wrap-up .blend (run in a subprocess-free way: caller reopens)."""
    import bpy
    bpy.ops.wm.open_mainfile(filepath=blend)
    bpy.context.scene.frame_set(30)
    return list(bpy.data.objects["enemy_axe"].matrix_world.translation)


if __name__ == "__main__":
    import bpy
    ref = None
    v3 = "/home/user/oc/finisher/finisher_previs.blend"
    if os.path.exists(v3):
        ref = v3_axe_rest(v3)
    bpy.ops.wm.open_mainfile(filepath=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "finisher_previs.blend"))
    print(json.dumps(measure(Sampler(bpy), ref), indent=1, ensure_ascii=False))
