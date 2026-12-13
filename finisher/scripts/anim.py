"""Per-frame choreography (revision v2): domain, time stop, space peel, dimension collapse, cut, resume.

char_state(sf)   -> world matrices of hero / enemy / particles / slash planes at sample frame sf (stepped)
env_state(f)     -> halo, plaza layers, mirror, stars, cut sheet at real frame f (continuous)
camera_state(f)  -> camera at real frame f
"""
import math
import random
import numpy as np
from mathutils import Matrix, Vector
from rig import (HERO, ENEMY, P, mix, ease, track, solve, base_matrix, scab_matrix, sheathed_sword_matrix,
                 GRIP_R, D2R, frame_down, frame_from)
from rig import sole_lift as rig_sole_lift
import common as C
import xiyin
import naijin
import domain_geo as DG

E0 = Vector((0.0, 0.0, 0.0))
H0 = Vector((0.0, -5.0, 0.0))
ZAN = Vector((0.55, -2.75, 0.0))          # zanshin / noto position (back to the enemy)
HALO_C = Vector((0.0, -4.2, 2.8))         # halo centre (rings in the XZ plane, axis = world Y)
HALO_R = [1.5, 2.6, 3.9, 5.6, 8.0]
# v4.1: (5) 1.5 leaves, (4) 2.6 linked arcs, (3) 3.9 comb teeth, (2) 5.6 double line, (1) 8.0 rim + nails.
# Directions as seen by the audience (cameras south of the halo, looking north): (1)(3)(5) clockwise, (2)(4) counter-clockwise.
# A positive angle turns counter-clockwise seen from the south (ring axis = world -Y), so the v4 signs are flipped.
HALO_W = [-0.035, 0.025, -0.018, 0.013, -0.009]  # rad / frame before the stop
HALO_T0 = 140

_LOCAL_VERTS = {}


def set_local_verts(d):
    _LOCAL_VERTS.update(d)


def lerpv(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def dir_to_base(pose, d):
    return tuple(base_matrix(pose).to_3x3().inverted() @ Vector(d))


def hero_base(p, base, yaw):
    p = dict(p)
    p["base"] = tuple(base)
    p["yaw"] = yaw
    return p


def enemy_base(p, base=E0, yaw=180.0):
    p = dict(p)
    p["base"] = tuple(base)
    p["yaw"] = yaw
    return p


def yaw_to(src, dst):
    return math.degrees(math.atan2(-(dst.x - src.x), (dst.y - src.y)))


# =============================================================================== hero pose library
def hp(**kw):
    kw.setdefault("lh_on_scab", 1)
    kw.setdefault("rh_on_hilt", 0)
    return P(HERO, **kw)


def hand_pose(**kw):
    kw.setdefault("lh_on_scab", 0)
    kw.setdefault("lh_on_hilt", 1)
    kw.setdefault("rh_on_hilt", 0)
    return P(HERO, **kw)


IDLE = hp(pel=(0, 0, 0.83), spine=(-3, 0, 0), head=(-5, 0, 0), lf=(-0.12, 0.03, 0, 9), rf=(0.12, -0.03, 0, -9),
          rh=(0.25, 0.07, 0.79), rh_dir=(0.15, 0.6, -0.8), rh_up=(1, 0, 0), l_pole=(-0.7, -0.2, -0.5))
SEAL = hp(pel=(0, 0, 0.82), spine=(-2, 0, 0), head=(8, 0, 0), lf=(-0.13, 0.0, 0, 10), rf=(0.13, 0.0, 0, -10),
          lh_on_scab=0, rh=(0.031, 0.26, 1.21), rh_dir=(0, 0.2, 1), rh_up=(0, 1, 0),
          lh=(-0.031, 0.26, 1.21), lh_dir=(0, 0.2, 1), lh_up=(0, 1, 0), r_pole=(1, -0.3, -0.6), l_pole=(-1, -0.3, -0.6))
DIVINE = hp(pel=(0, 0, 0.82), spine=(4, 0, 0), head=(-6, 0, 0), lf=(-0.13, 0.0, 0, 10), rf=(0.13, 0.0, 0, -10),
            lh_on_scab=0, rh=(0.36, 0.12, 0.88), rh_dir=(0.45, 0.35, -0.8), rh_up=(0, 1, 0),
            lh=(-0.36, 0.12, 0.88), lh_dir=(-0.45, 0.35, -0.8), lh_up=(0, 1, 0), r_pole=(0.6, -0.6, -0.3), l_pole=(-0.6, -0.6, -0.3))
IAI_FRONT = hp(pel=(0.02, 0.07, 0.60), pel_rot=(0, 0, 14), spine=(-30, 0, 18), head=(22, 0, -24),
               lf=(-0.17, -0.33, 0, 38), rf=(0.10, 0.38, 0, -4), rh_on_hilt=1, r_pole=(0.8, 0.0, -0.6),
               l_pole=(-0.7, -0.4, -0.3))
COMPRESS = dict(IAI_FRONT)
COMPRESS.update(pel=(0.03, 0.12, 0.52), spine=(-40, 0, 20), head=(32, 0, -24))
DASH_A = hand_pose(pel=(0.0, 0.1, 0.62), spine=(-42, 0, 22), head=(34, 0, -20), lf=(-0.15, -0.42, 0.10, 20),
                   rf=(0.12, 0.40, 0, -5), lf_pitch=-30, rh=(-0.10, 0.40, 0.80), rh_dir=(-0.2, 0.9, -0.3), rh_up=(1, 0, 0),
                   lh_on_hilt=0, lh_on_scab=1)
DASH_B = hand_pose(pel=(0.0, 0.1, 0.62), spine=(-35, 0, -25), head=(30, 0, 15), lf=(-0.16, -0.45, 0.12, 20),
                   rf=(0.14, 0.40, 0, -5), lf_pitch=-35, rh=(0.62, 0.30, 1.02), rh_dir=(1.0, -0.1, 0.12), rh_up=(0.1, -1, 0),
                   lh_on_hilt=0, lh_on_scab=0, lh=(-0.45, -0.2, 0.95), lh_dir=(-0.5, -0.5, -0.5), l_pole=(-0.6, -0.5, -0.3))
SL = dict(pel=(0.0, 0.08, 0.70), lf=(-0.17, -0.22, 0, 28), rf=(0.14, 0.40, 0, -4))
READY = hand_pose(spine=(-14, 0, -8), head=(10, 0, 6), rh=(0.40, 0.42, 1.02), rh_dir=(0.3, 0.8, 0.3), rh_up=(0, 0, 1), **SL)
BLINK = hand_pose(pel=(0.0, 0.12, 0.58), spine=(-44, 0, 0), head=(36, 0, 0), lf=(-0.16, -0.50, 0.10, 15), rf=(0.14, 0.40, 0.0, -5),
                  lf_pitch=-30, rh=(0.40, -0.05, 0.75), rh_dir=(0.4, -0.8, -0.3), rh_up=(0, 0, 1))
TUCK = hand_pose(pel=(0, 0, 0.80), pel_rot=(-25, 0, 0), spine=(-30, 0, 0), head=(20, 0, 0), lf=(-0.14, 0.15, 0.42, 0),
                 rf=(0.14, 0.25, 0.30, 0), lf_pitch=-20, rf_pitch=-20, rh=(0.25, 0.30, 1.10), rh_dir=(0.4, -0.8, 0.3),
                 rh_up=(0, 0, 1))
OVERHEAD = hand_pose(pel=(0, 0, 0.84), pel_rot=(8, 0, 0), spine=(18, 0, 0), head=(-20, 0, 0), lf=(-0.14, -0.15, 0.10, 0),
                     rf=(0.14, 0.18, 0.40, 0), lf_pitch=-40, rf_pitch=0, rh=(0.06, -0.02, 1.68), rh_dir=(0.0, -0.75, 0.66),
                     rh_up=(0, -1, -1), r_pole=(0.6, 0.2, -0.6), l_pole=(-0.6, 0.2, -0.6))
LAND = hand_pose(pel=(0, -0.05, 0.42), spine=(-38, 0, -10), head=(30, 0, 8), lf=(-0.22, -0.30, 0, 25), rf=(0.18, 0.36, 0, -6),
                 rh=(0.60, 0.14, 0.62), rh_dir=(0.85, -0.45, -0.1), rh_up=(0, 0, 1), lh_on_hilt=0,
                 lh=(-0.38, 0.30, 0.35), lh_dir=(0, 0.3, -1), l_pole=(-0.6, -0.4, -0.2))
ZANSHIN = hand_pose(pel=(0.0, 0.0, 0.62), spine=(-14, 0, -12), head=(18, 0, 10), lf=(-0.26, -0.30, 0, 30),
                    rf=(0.20, 0.34, 0, -10), rh=(0.66, 0.16, 0.86), rh_dir=(0.88, -0.38, -0.22), rh_up=(0, 0, 1),
                    lh_on_hilt=0, lh_on_scab=1, l_pole=(-0.7, -0.3, -0.4))
RISE = hand_pose(pel=(0, 0, 0.84), spine=(8, 0, -10), head=(-18, 0, 6), lf=(-0.14, -0.10, 0.06, 0), rf=(0.14, 0.28, 0.38, 0),
                 lf_pitch=-50, rf_pitch=-10, rh=(0.42, -0.20, 0.78), rh_dir=(0.35, -0.55, -0.75), rh_up=(0, 0, 1),
                 lh_on_hilt=0, lh=(-0.50, 0.12, 1.38), lh_dir=(-0.6, 0.3, 0.7), l_pole=(-0.6, -0.3, -0.2))
CROUCH2 = hand_pose(pel=(0, -0.02, 0.50), spine=(-34, 0, 0), head=(28, 0, 0), lf=(-0.18, -0.25, 0, 20), rf=(0.16, 0.30, 0, -6),
                    rh=(0.16, 0.32, 0.66), rh_dir=(0.1, 0.55, 0.83), rh_up=(0, 1, 0))
STAND_SHEATH = hp(pel=(0, 0, 0.70), spine=(-6, 0, 10), head=(4, 0, -6), lf=(-0.26, -0.30, 0, 30), rf=(0.20, 0.34, 0, -10),
                  rh_on_hilt=1, lh_on_scab=1, r_pole=(0.8, -0.2, -0.5), l_pole=(-0.7, -0.3, -0.4))


IDLE_SWORD = hand_pose(pel=(0, 0, 0.83), spine=(-3, 0, 0), head=(-5, 0, 0), lf=(-0.12, 0.03, 0, 9), rf=(0.12, -0.03, 0, -9),
                       rh=(0.27, 0.10, 0.84), rh_dir=(0.30, 0.55, -0.78), rh_up=(0, 1, 0), lh_on_hilt=0, lh_on_scab=1,
                       l_pole=(-0.7, -0.2, -0.5), r_pole=(0.6, -0.5, -0.4))
SWORD_DOWN = hand_pose(pel=(0, 0, 0.82), spine=(-4, 0, 0), head=(14, 0, 0), lf=(-0.13, 0.0, 0, 10), rf=(0.13, 0.0, 0, -10),
                       rh=(0.12, 0.22, 0.95), rh_dir=(0.0, 0.35, -0.94), rh_up=(1, 0, 0), lh_on_hilt=0, lh_on_scab=1,
                       r_pole=(0.8, -0.4, -0.4), l_pole=(-0.7, -0.2, -0.5))
SEAL_SWORD = dict(SWORD_DOWN)
SEAL_SWORD.update(head=(4, 0, 0), lh_on_scab=0, lh=(-0.06, 0.27, 1.24), lh_dir=(0, 0.1, 1), lh_up=(0, 1, 0), l_pole=(-1, -0.3, -0.6))


# =============================================================================== enemy pose library
def ep(**kw):
    kw.setdefault("autoground", 1)
    return P(ENEMY, **kw)


E_STAGGER = ep(pel=(0, -0.10, 1.18), spine=(14, 0, 8), head=(18, 0, 5), lf=(-0.24, 0.18, 0, 8), rf=(0.24, -0.25, 0, -12),
               rh=(0.62, -0.18, 1.85), rh_dir=(0.2, -0.4, 0.9), rh_up=(0, 1, 0), lh=(-0.62, 0.1, 1.55), lh_dir=(-0.5, 0.3, 0.6),
               r_pole=(0.8, -0.3, -0.2), l_pole=(-0.8, -0.3, -0.3), autoground=0)
E_BUCKLE = ep(pel=(0, -0.05, 0.98), spine=(-10, 0, 5), head=(-5, 0, 0), lf=(-0.26, 0.40, 0, 8), rf=(0.24, -0.45, 0.10, -6),
              rf_pitch=-40, rh=(0.62, 0.10, 1.20), rh_dir=(0.4, 0.2, 0.8), rh_up=(0, 1, 0), lh=(-0.55, 0.3, 1.10),
              lh_dir=(-0.2, 0.6, -0.6), r_pole=(0.8, -0.3, -0.3), l_pole=(-0.8, -0.3, -0.3))
E_KNEEL = ep(pel=(0, 0.0, 0.78), spine=(-26, 0, 6), head=(-22, 0, 0), lf=(-0.26, 0.62, 0, 6), rf=(0.23, -0.62, 0.15, -4),
             rf_pitch=-60, rh=(0.52, 0.42, 0.62), rh_dir=(0.2, 0.5, -0.8), rh_up=(1, 0, 0), lh=(-0.30, 0.66, 0.98),
             lh_dir=(0, 0.6, -0.7), lh_up=(-1, 0, 0), r_pole=(0.8, -0.3, -0.4), l_pole=(-0.8, -0.2, -0.3))
E_KNEEL2 = dict(E_KNEEL)
E_KNEEL2.update(spine=(-22, 0, 2), head=(-6, 0, -4))
E_KNEEL_UP = ep(pel=(0, 0.0, 0.88), spine=(6, 0, 4), head=(18, 0, 8), lf=(-0.28, -0.50, 0.12, 0),
                rf=(0.28, -0.50, 0.12, 0), lf_pitch=-50, rf_pitch=-50, rh=(0.60, 0.05, 0.85), rh_dir=(0.2, 0.2, -0.9),
                rh_up=(1, 0, 0), lh=(-0.60, 0.05, 0.88), lh_dir=(-0.2, 0.2, -0.9), lh_up=(-1, 0, 0),
                r_pole=(0.8, -0.3, -0.3), l_pole=(-0.8, -0.3, -0.3))
E_SAG = ep(pel=(0, 0.05, 0.70), spine=(-8, 0, 10), head=(35, 0, 15), lf=(-0.30, -0.50, 0.12, 0),
           rf=(0.26, -0.50, 0.12, 0), lf_pitch=-50, rf_pitch=-50, rh=(0.62, 0.15, 0.55), rh_dir=(0.2, 0.2, -0.9),
           rh_up=(1, 0, 0), lh=(-0.66, 0.10, 0.60), lh_dir=(-0.2, 0.2, -0.9), lh_up=(-1, 0, 0),
           r_pole=(0.8, -0.3, -0.3), l_pole=(-0.8, -0.3, -0.3))
E_LYING = ep(pel=(0, 0.0, 1.20), spine=(4, 0, 0), head=(20, 0, 12), lf=(-0.34, 0.15, 0.0, 10), rf=(0.30, 0.05, 0.05, -10),
             rh=(0.95, 0.10, 1.55), rh_dir=(0.6, 0.2, 0.4), rh_up=(0, 1, 0), lh=(-0.90, 0.25, 1.70), lh_dir=(-0.6, 0.3, 0.4),
             r_pole=(0.8, -0.4, 0.0), l_pole=(-0.8, -0.4, 0.0), pitch=86)


# =============================================================================== solving helpers
def autoground(cd, pose, segs):
    lo = 1e9
    for name, m in segs.items():
        if m is None:
            continue
        lv = _LOCAL_VERTS.get(cd.name + "_" + name)
        if lv is None:
            continue
        z = (lv @ np.array(m).T)[:, 2]
        lo = min(lo, float(z.min()))
    if lo > 1e8:
        return pose, segs
    pose = dict(pose)
    b = list(pose["base"])
    b[2] -= lo
    pose["base"] = tuple(b)
    sh = Matrix.Translation((0, 0, -lo))
    return pose, {k: (sh @ v if v is not None else None) for k, v in segs.items()}


def solve_enemy(pose):
    segs, info = solve(ENEMY, pose)
    if pose.get("autoground", 0) >= 0.5:
        pose, segs = autoground(ENEMY, pose, segs)
    return pose, segs, info


_ESEG = {}


def esegs_at(sf):
    if sf not in _ESEG:
        _ESEG[sf] = solve_enemy(enemy_pose(sf))
    return _ESEG[sf][1]


def chest_center(segs):
    return segs["chest"] @ Vector((0, 0, 0.24 * ENEMY.s))


# =============================================================================== enemy timeline
def enemy_pose_raw(t):
    if t < 36:
        p = track([(0, E_STAGGER, "io"), (8, E_BUCKLE, "io"), (14, E_KNEEL, "in"), (36, E_KNEEL2, "out")], t)
        return enemy_base(p)
    p = dict(E_KNEEL2)
    sx, sy, sz = p["spine"]
    p["spine"] = (sx + 1.5 * math.sin((t - 36) * 0.13), sy, sz)   # heavy breathing until time stops
    return enemy_base(p)


def enemy_pose(sf):
    if sf < C.TIME_STOP[1]:
        return enemy_pose_raw(min(sf, C.TIME_STOP[0]))
    frozen = enemy_pose_raw(C.TIME_STOP[0])
    if sf < 590:
        return frozen
    if sf < 600:   # stage 1 (590): all delayed slashes land, armor splits, thrown back
        t = (sf - 590) / 10.0
        p = dict(mix(frozen, enemy_base(E_KNEEL_UP), ease(t, "out")))
        p["pitch"] = 15 * ease(t, "out")
        p["autoground"] = 1
        return p
    if sf < 620:   # stage 2 (600-620): the kneel loses its support, sags
        t = (sf - 598) / 22.0
        p = dict(mix(E_KNEEL_UP, E_SAG, ease(t, "io")))
        p["pitch"] = 15 + 17 * ease(t, "in")
        return enemy_base(p)
    if sf < 630:   # falls; stage 3 contact at 630
        t = (sf - 620) / 10.0
        p = dict(mix(E_SAG, E_LYING, ease(t, "in")))
        p["pitch"] = 32 + (86 - 32) * ease(t, "in")
        return enemy_base(p, base=Vector((0, 0.25 * ease(t, "in"), 0)))
    p = dict(E_LYING)
    t = min(1.0, (sf - 630) / 12.0)
    p["pitch"] = 86 + 4 * math.sin(t * math.pi) * (1 - t)
    return enemy_base(p, base=Vector((0, 0.25, 0)))


# =============================================================================== hero timeline
THUMB_Y = 0.050      # thumb centre above the scabbard axis (mune side): hooks over the tsuba rim so it stands proud of fist + tsuba in silhouette
THUMB_LEN = 0.052


def thumb_matrix(hpose, sw, hsegs):
    """Left thumb.  Hand on the scabbard: the thumb lies on top of the scabbard and its tip sits on the
    blade-side face of the tsuba (pushes it out in C07; receives it at the noto click).  Otherwise it is
    folded along the fist."""
    on_scab = hpose.get("lh_on_scab", 0) >= 0.5 and not (sw[0] == "hand" and hpose.get("lh_on_hilt", 0) >= 0.5)
    if on_scab:
        smx = scab_matrix(HERO, hpose)
        k = min(sw[1], 0.025) if sw[0] == "sheath" else 0.0
        tip = Vector((0.0, THUMB_Y, -k + 0.0005))
        root = Vector((0.0, THUMB_Y - 0.006, hpose.get("lh_scab_z", 0.05) - 0.0425 * HERO.s + 0.015))   # 1.5 cm inside the fist
        r = frame_down(tip - root, (0, 1, 0))
        ln = (tip - root).length
        return smx @ Matrix.Translation(root) @ r.to_4x4() @ Matrix.Diagonal((1.0, 1.0, ln / (THUMB_LEN * HERO.s), 1.0))
    return hsegs["l_hand"] @ Matrix.Translation(Vector((-0.027, -0.026, -0.015)) * HERO.s) @ Matrix.Rotation(math.pi, 4, "X")


def sheath_hand(pose, k):
    sm = sheathed_sword_matrix(HERO, pose, k)
    inv = base_matrix(pose).inverted()
    grip = (inv @ (sm @ Vector((0, 0, GRIP_R)))) / HERO.k       # back to pose units
    r = inv.to_3x3() @ sm.to_3x3()
    return tuple(grip), tuple(r.col[2]), tuple(r.col[1])


def walk_pose(sf, start_f, start_pos, yaw, steps, step_len, half_period):
    fwd = Vector((-math.sin(yaw * D2R), math.cos(yaw * D2R), 0))
    right = Vector((math.cos(yaw * D2R), math.sin(yaw * D2R), 0))
    t = min(max(0.0, sf - start_f) / half_period, steps)
    n = int(math.floor(t))
    ph = t - n
    if n >= steps:
        n, ph = steps, 0.0

    def target(i, side):
        along = (i + 1) * step_len if i < steps - 1 else i * step_len
        return start_pos + right * (-0.11 if side == "l" else 0.11) + fwd * along

    lpos = start_pos + right * -0.11
    rpos = start_pos + right * 0.11
    lz = rz = 0.0
    for i in range(steps):
        side = "l" if i % 2 == 0 else "r"
        if i < n:
            if side == "l":
                lpos = target(i, side)
            else:
                rpos = target(i, side)
        elif i == n and ph > 0:
            cur = lpos if side == "l" else rpos
            pos = cur.lerp(target(i, side), ease(ph, "io"))
            lift = 0.09 * math.sin(math.pi * ph)
            if side == "l":
                lpos, lz = pos, lift
            else:
                rpos, rz = pos, lift
    mid = (lpos + rpos) * 0.5
    bob = 0.015 * math.cos(2 * math.pi * ph) if n < steps else 0.0
    p = hp(pel=(0, 0.02, 0.775 + bob), spine=(-4, 0, 6 * math.sin(math.pi * (n + ph))), head=(-6, 0, 0),
           rh=(0.24, 0.10 * math.sin(math.pi * (n + ph)), 0.79), rh_dir=(0.15, 0.6, -0.8), rh_up=(1, 0, 0),
           l_pole=(-0.7, -0.2, -0.5))
    p = hero_base(p, Vector((mid.x, mid.y, 0.0)), yaw)
    inv = base_matrix(p).inverted()
    lb, rb = (inv @ lpos) / HERO.k, (inv @ rpos) / HERO.k       # world feet -> pose units
    p["lf"] = (lb.x, lb.y, lz / HERO.k, 6.0)
    p["rf"] = (rb.x, rb.y, rz / HERO.k, -6.0)
    return p


# ---- slash choreography (C09) around the frozen enemy
STYLES = {
    "A": dict(w=((0.26, 0.08, 1.58), (0.25, -0.45, 0.85), (0, 1, 0), (4, 0, -26)),
              s=((0.24, 0.38, 1.48), (0.1, 0.6, 0.8), (0, 1, 0), (-6, 0, -14)),
              h=((0.05, 0.50, 1.15), None, (-0.6, 0.2, -0.8), (-18, 0, 8)),
              f=((-0.38, 0.28, 0.52), (-0.6, 0.4, -0.7), (-0.7, 0, -0.6), (-34, 0, 28)) if C.V6 else ((-0.30, 0.34, 0.66), (-0.6, 0.4, -0.7), (-0.7, 0, -0.6), (-24, 0, 20)), dz=0.25),   # v6: lower, more twisted follow-through (R10)
    "B": dict(w=((-0.40, 0.18, 1.16), (-0.8, -0.45, 0.25), (0, 1, 0), (-6, 0, 30)),
              s=((-0.22, 0.48, 1.16), (-0.3, 0.95, 0.05), (1, 0, 0), (-10, 0, 14)),
              h=((0.02, 0.55, 1.12), None, (1, 0, 0), (-14, 0, -4)),
              f=((0.48, 0.34, 1.14), (0.85, -0.3, 0.1), (0, -1, 0), (-10, 0, -30)), dz=0.05),
    "C": dict(w=((0.36, 0.12, 0.66), (0.5, -0.5, -0.6), (0, 0, 1), (-22, 0, -22)),
              s=((0.22, 0.44, 0.80), (0.1, 0.9, -0.1), (0, 0, 1), (-18, 0, -10)),
              h=((0.06, 0.54, 0.98), None, (-0.3, 0, 1), (-10, 0, 6)),
              f=((-0.24, 0.30, 1.58), (-0.4, 0.2, 0.9), (-0.5, 0, 0.2), (2, 0, 18)), dz=-0.05),
    "D": dict(w=((-0.26, 0.08, 1.58), (-0.25, -0.45, 0.85), (0, 1, 0), (4, 0, 26)),
              s=((-0.24, 0.38, 1.48), (-0.1, 0.6, 0.8), (0, 1, 0), (-6, 0, 14)),
              h=((-0.05, 0.50, 1.15), None, (0.6, 0.2, -0.8), (-18, 0, -8)),
              f=((0.38, 0.28, 0.52), (0.6, 0.4, -0.7), (0.7, 0, -0.6), (-34, 0, -28)) if C.V6 else ((0.30, 0.34, 0.66), (0.6, 0.4, -0.7), (0.7, 0, -0.6), (-24, 0, -20)), dz=0.20),   # v6: lower, more twisted follow-through (R10)
}
SLASH_SLOTS = [(300, -118.0, "A"), (312, -22.0, "B"), (324, 78.0, "C"), (336, 172.0, "D")]
SLOT_R = 1.12


def slot_frame(angle_deg):
    c = chest_center(esegs_at(C.TIME_STOP[0]))
    d = Vector((math.cos(angle_deg * D2R), math.sin(angle_deg * D2R), 0))
    b = Vector((c.x, c.y, 0)) + d * SLOT_R
    return b, yaw_to(b, c), c


def slash_poses(ang, style):
    b, yaw, c = slot_frame(ang)
    st = STYLES[style]
    base = hero_base(hand_pose(**SL), b, yaw)

    def mk(key):
        hand, d, up, spine = st[key]
        q = dict(base)
        q.update(rh=hand, rh_up=up, spine=spine, head=(10, 0, -spine[2] * 0.7))
        if d is None:
            q["pel"] = (0, 0.12, 0.68)
            tgt = c + (Vector((b.x, b.y, c.z)) - c).normalized() * 0.10 + Vector((0, 0, st["dz"]))
            hw = base_matrix(q) @ (Vector(hand) * HERO.k)
            q["rh_dir"] = dir_to_base(q, (tgt - hw).normalized())
        else:
            q["rh_dir"] = d
        return q

    return {k: mk(k) for k in ("w", "s", "h", "f")}, b, yaw


def unwrap(prev, y):
    while y - prev > 180:
        y -= 360
    while y - prev < -180:
        y += 360
    return y


def c09_keys():
    keys = []
    prev_yaw = None
    for i, (h, ang, style) in enumerate(SLASH_SLOTS):
        ps, b, yaw = slash_poses(ang, style)
        if prev_yaw is not None:
            y2 = unwrap(prev_yaw, yaw)
            for k in ps:
                ps[k]["yaw"] = y2
        prev_yaw = ps["w"]["yaw"]
        ready = hero_base(READY, b, prev_yaw)
        ready["pel_rot"] = (0, 0, (1.0 if STYLES[style]["w"][3][2] > 0 else -1.0) * 26)
        w2 = dict(ps["w"])
        x, y, z = w2["pel"]
        w2["pel"] = (x, y, z - 0.03)
        if i == 0:
            keys.append((288, ready, "io"))
        else:
            pb = Vector(keys[-1][1]["base"])
            mid = hero_base(BLINK, pb.lerp(b, 0.6), prev_yaw)
            keys.append((h - 6, mid, "in"))
            keys.append((h - 5, ready, "out"))
        sg = 1.0 if STYLES[style]["w"][3][2] > 0 else -1.0
        wnd = dict(ps["w"]); wnd["pel_rot"] = (0, 0, sg * 26)
        w2["pel_rot"] = (0, 0, sg * 23)
        sw0 = dict(mix(ps["w"], ps["s"], 0.5))                                     # blade still loaded at h-1
        mid = dict(mix(w2, sw0, 0.2)); mid["pel_rot"] = (0, 0, -sg * 6)           # hips snap first (peak at h-2)
        sw_ = dict(sw0); sw_["pel_rot"] = (0, 0, -sg * 9)
        hit = dict(ps["h"]); hit["pel_rot"] = (0, 0, -sg * 11)                   # blade arrives 2 frames later (peak at h)
        fol = dict(ps["f"]); fol["pel_rot"] = (0, 0, -sg * 14)
        keys += [(h - 4, wnd, "io"), (h - 3, w2, "lin"), (h - 2, mid, "lin"), (h - 1, sw_, "lin"),
                 (h, hit, "lin"), (h + 5, fol, "out")]
    last = dict(keys[-1][1])
    keys.append((347, mix(last, hero_base(CROUCH2, F_LAUNCH, unwrap(last["yaw"], 0.0)), 0.25), "io"))
    return keys


_C09 = []


def c09():
    if not _C09:
        _C09.extend(c09_keys())
    return _C09


def hero_c09(sf):
    p = track(c09(), sf)
    p["hair"] = sf * 0.35
    p["hair_wind"] = 1.0
    return p


F_LAUNCH = Vector((0.0, -1.75, 0.0))
APEX = Vector((0.0, -1.7, 1.6))


def hit420_pose():
    c = chest_center(esegs_at(C.TIME_STOP[0]))
    q = hand_pose(pel=(0, 0.08, 0.78), pel_rot=(-15, 0, 0), spine=(-30, 0, 0), head=(18, 0, 0),
                  lf=(-0.14, -0.30, 0.25, 0), rf=(0.14, 0.30, 0.30, 0), lf_pitch=-40, rf_pitch=-10,
                  rh=(0.0, 0.48, 1.05), rh_up=(0, 1, -1), r_pole=(0.6, -0.3, -0.6), l_pole=(-0.6, -0.3, -0.6))
    hand_w = c + Vector((0.0, -0.30, 0.50))
    b = hand_w - Vector((0.0, 0.48, 1.05))
    q = hero_base(q, b, 0.0)
    q["rh_dir"] = dir_to_base(q, (c + Vector((0, 0, -0.1)) - hand_w).normalized())
    return q


def hero_pose(sf):
    """Return (pose, sword_state) with the v4.1 expression ladder on the eyelids (design doc v2 3.2):
    C01-C02 E6 (eyes open), C04 E6 -> E7 while drawing the enso, C05-C14 E7 (lower than E0, no blinks), C15 E0
    with one blink before the head settles into the walk (612-620), C16 lids close to the closed line (E8).
    Lid levels are fractions of the eye covered from the top (xiyin.LID_*)."""
    p, sw = _hero_pose_raw(sf)
    p = dict(p)
    if sf < 72:
        p["blink"] = xiyin.LID_OPEN
    elif sf < 108:
        p["blink"] = xiyin.LID_OPEN + (xiyin.LID_E7 - xiyin.LID_OPEN) * ease((sf - 96) / 12.0, "io")
    elif sf < 600:
        p["blink"] = xiyin.LID_E7
    elif sf < 672:
        p["blink"] = xiyin.blink_level(xiyin.LID_E0, xiyin.blink_at(sf, BLINKS3))
    else:
        p["blink"] = xiyin.LID_E0 + (xiyin.LID_CLOSED - xiyin.LID_E0) * ease((min(sf, 696) - 681) / 12.0, "io")
    return p, sw


BLINKS3 = [(612, 3, "norm")]     # C15: blink first, then the head settles into the walk (621-630)


def _hero_pose_raw(sf):
    """Return (pose, sword_state)."""
    run = C.time_running(sf)
    if sf < 60:
        p = hero_base(IDLE_SWORD, Vector((0.55, -6.6, 0)), -8)
        if sf >= 36:
            t = (sf - 36) / 24.0
            p["head"] = (-8, 17, -6)
            p["mouth"] = ease((sf - 36) / 15.0, "io")        # lips part: inhale 'a'
        p["hair"] = sf * 0.09
        p["hair_wind"] = 1.0
        return p, ("hand",)
    if sf < 240:
        if sf < 120:
            # v4.1 C04: the mote drips from the kojiri (75) onto the slab (84) where the kojiri then rests; 96-108 one
            # stroke: she spins once on her left foot and the kojiri drags the B12 stone dust round her (enso, r 1.1 m)
            if sf < 84:                 # already in the enso stance at the cut (no foot slide when the mote drips at 75)
                p = enso_pose(0.30)
            else:
                p = dict(enso_pose(0.0))
                p["yaw"] = 180.0 + arc_len(sf)
            sw = ("hand",)
        else:
            p, sw = hero_c05_noto(sf)
        p["hair"] = min(sf, 108) * 0.09
        p["hair_wind"] = 0.8 if run else 0.0
        return p, sw
    if sf < 264:
        p = hero_base(IAI_FRONT, H0, 0)
        p["thumb"] = 0.85 + 0.15 * ease((sf - 240) / 6.0, "io")            # v4.1: thumb already on the tsuba at 240 (tak)
        p["scab_off"] = tuple(Vector(SAYA_BIKI) * (0.55 + 0.45 * ease((sf - 240) / 8.0, "io")))   # v4.1: saya-biki already under way at the cut (thumb clears the belly)
        p["lh_scab_z"] = C07_GRIP_Z           # fist further back on the scabbard: the thumb spans the gap to the tsuba
        k = 0.02 * (0.4 + 0.6 * ease((sf - 240) / 9.0, "io"))                 # koiguchi breaks at 240
        # the left thumb breaks the koiguchi first; the right hand arrives on the hilt at 258 (clean silhouette before that)
        g, d, u = sheath_hand(p, k)
        e = ease((sf - 248) / 10.0, "io")
        if e < 1.0:
            hover = Vector(g) + Vector(C07_RH_HOVER)
            p["rh_on_hilt"] = 0
            p["rh"], p["rh_dir"], p["rh_up"] = tuple(hover.lerp(Vector(g), e)), d, u
        return p, ("sheath", k)
    if sf < 288:
        return hero_c08(sf)
    if sf < 348:
        return hero_c09(sf), ("hand",)
    if sf < 408:
        return hero_c10(sf), ("hand",)
    if sf < 480:
        return hero_c11(sf)
    if sf < 552:
        return hero_base(ZANSHIN, ZAN, 192), ("hand",)
    if sf < 600:
        return hero_c14(sf)
    return hero_c15_16(sf)


ENSO_STANCE = hand_pose(pel=(0.04, 0.05, 0.66), spine=(-24, 0, -22), head=(20, 0, -18), lf=(-0.04, 0.0, 0, 10),
                        rf=(0.30, -0.16, 0.07, -25), rf_pitch=-25, lh_on_hilt=0, lh_on_scab=0, lh=(-0.32, 0.02, 0.78),
                        lh_dir=(-0.1, 0.3, -0.95), l_pole=(-0.7, -0.2, -0.5), r_pole=(0.8, -0.3, -0.4))
_ENSO = {}


def enso_pose(lift):
    """C04 stance with the kojiri at the stroke start (ENSO_R from her centre, lift m above the slab); IK-corrected."""
    if lift not in _ENSO:
        import act12
        goal = H0 + Vector((math.cos(ENSO_THETA0) * ENSO_R, math.sin(ENSO_THETA0) * ENSO_R, lift + 0.003))
        for _ in range(3 if lift == 0.0 else 1):     # (only the kojiri resting on the slab needs the rim correction;
            tgt = goal.copy()                          #  the drip pose at 0.30 m keeps its kojiri - the mote falls from it)
            for _ in range(5):
                p = act12.club_strike(tgt, H0, 180.0, ENSO_STANCE, reach=0.78)
                sm = solve(HERO, p, ("hand",))[0]["sword"]
                tip = sm @ Vector((0, 0, 0.78))
                tgt = tgt + (goal - tip)
            # v4.2 (contact scan): the kojiri's rim, not its axis, rests on the slab (it went 11-24 mm in)
            rim = min((sm @ Vector((0.028 * math.cos(a), 0.028 * math.sin(a), 0.78))).z for a in [k * math.pi / 8 for k in range(16)])
            if lift == 0.0:
                goal.z += (lift + 0.002) - rim
        _ENSO[lift] = p
    return dict(_ENSO[lift])


def ear_open_dir(m):
    """World direction the ear opening faces (ear local +y), horizontal."""
    d = m.to_3x3() @ Vector((0, 1, 0))
    d.z = 0
    return d.normalized()


ZAN_EAR_SIDE = None


def zanshin_ear(out, head, hpose, esegs, sf):
    """C15: she walks away without looking back; the ear on MUTE's side turns to it (yaw solved per drawing, error
    <= 15 deg); at 672 (MUTE settled, 1752) it swings back to the front over one drawing."""
    global ZAN_EAR_SIDE
    tgt = esegs["chest"].translation
    if ZAN_EAR_SIDE is None:            # the ear on MUTE's side when she turns away (600) - the same ear all through C15
        hp_, sw_ = hero_pose(600)
        hs_ = solve(HERO, dict(hp_, **FINISHER_FORM), ("sheath", 0.0))[0]
        p_ = {s_: hs_["head"] @ Vector((sx_ * 0.068, -0.008, 0.238)) for s_, sx_ in (("l", -1), ("r", 1))}
        mt = esegs_at(600)["chest"].translation
        ZAN_EAR_SIDE = min(p_, key=lambda s_: (p_[s_] - mt).length)
    best = None
    for side in (ZAN_EAR_SIDE,):
        base = out[f"hero_ear_{side}"].translation
        want = Vector((tgt.x - base.x, tgt.y - base.y, 0)).normalized()
        for yaw in range(-40, 181, 2):
            q = dict(hpose)
            q[f"ear_{side}"] = float(yaw)
            m = xiyin.ears_ahoge(head, q)[f"hero_ear_{side}"]
            err = math.degrees(ear_open_dir(m).angle(want))
            if best is None or err < best[0]:
                best = (err, side, yaw, m)
    err, side, yaw, m = best
    if sf >= 672:
        k = ease((sf - 672) / 3.0, "io")
        q = dict(hpose)
        q[f"ear_{side}"] = yaw * (1 - k)
        m = xiyin.ears_ahoge(head, q)[f"hero_ear_{side}"]
    out[f"hero_ear_{side}"] = m


def kojiri_dust(sf, scab):
    """B12 stone dust on the kojiri, kept through C04; used up by the enso stroke (gone at 108)."""
    if scab is None or sf >= ENSO_F[1]:
        return Matrix.Diagonal((0, 0, 0, 1))
    return scab @ Matrix.Translation((0, 0, 0.78 - 0.03))


# noto (C05 and C14): the scabbard is swung forward to take the blade; v4.1 fix: angles / offset re-fitted to the
# 1.40 m body so the scabbard and the sheathed blade stay clear of her chest, belly and right forearm
NOTO_YAW = -65.0                   # v3: -75
NOTO_SPINE = (6, 0, 18)            # v3: (6, 0, 24)
NOTO_POLE = (0.9, 0.0, 0.7)        # v3: (0.8, 0.2, 0.6)
NOTO_OFF = (-0.07, 0.06, 0.0)      # left hand eases the koiguchi out and forward (saya-biki) for the noto
NOTO_TIPK = 0.74                   # blade out of the scabbard (m) when its tip enters the koiguchi (v3 sword: 0.78)


def hero_c05_noto(sf):
    """C05: keeps the seal, then sheathes on 3s while the plaza peels away; C06: DIVINE (sheathed)."""
    seal = hero_base(SEAL_SWORD, H0, 180)
    st = hero_base(DIVINE, H0, 180)
    st.update(scab_yaw=NOTO_YAW, rh_on_hilt=1, lh_on_scab=1, spine=NOTO_SPINE, r_pole=NOTO_POLE, scab_off=NOTO_OFF)
    pre = dict(st)
    pre["rh_on_hilt"] = 0
    pre["rh"], pre["rh_dir"], pre["rh_up"] = sheath_hand(st, 0.75)
    if sf < 159:
        up = dict(pre)
        up.update(rh=(0.30, 0.45, 1.10), rh_dir=(-0.35, 0.35, 0.87), rh_up=(0, 1, 0))
        tipdown = dict(pre)
        tipdown["rh"], tipdown["rh_dir"], tipdown["rh_up"] = sheath_hand(st, NOTO_TIPK)
        p = track([(120, seal, "io"), (147, seal, "io"), (153, up, "io"), (156, tipdown, "io"), (159, pre, "io")], sf)
        p["rh_on_hilt"] = 0
        return p, ("hand",)
    if sf < 177:
        return dict(st), ("sheath", 0.75 * (1 - ease((sf - 159) / 18.0, "in")))
    rest = dict(st)
    rest["rh_on_hilt"] = 0
    rest["rh"], rest["rh_dir"], rest["rh_up"] = sheath_hand(st, 0.0)
    fin = hero_base(DIVINE, H0, 180)
    p = mix(rest, fin, ease((sf - 177) / 12.0, "io"))
    p["rh_on_hilt"] = 0
    return p, ("sheath", 0.0)


def dash_path():
    b1, _, _ = slot_frame(SLASH_SLOTS[0][1])
    return H0 + Vector((0, 0.15, 0)), b1 - (b1 - H0).normalized() * 0.55


C07_GRIP_Z = 0.09
C07_RH_HOVER = (0.10, 0.06, 0.16)   # right hand waiting above/right of the hilt before it takes the grip (base frame)
SAYA_BIKI = (-0.02, 0.07, 0.0)     # C07: scabbard mouth eased 7 cm forward so the thumb on the tsuba clears the belly line


def hero_c08(sf):
    p, sw = _hero_c08(sf)
    p = dict(p)
    w = 1.0 - ease((sf - 264) / 10.0, "io")
    p["scab_off"] = tuple(Vector(SAYA_BIKI) * w)     # scabbard settles back during the dash
    p["lh_scab_z"] = 0.05 + (C07_GRIP_Z - 0.05) * w
    if 265 <= sf < 272:          # v4.1 fix: the left fist slides down the saya and the saya swings out a little in the dash
        k = min(1.0, max(0.0, (sf - 266) / 2.0))     # (keeps the 1.40 m body's left forearm clear of the scabbard)
        p["lh_scab_z"] += 0.06 - 0.03 * k
        p["scab_yaw"] = p.get("scab_yaw", 0.0) + (-12.0 - 6.0 * k) * math.sin(math.pi * (sf - 265) / 7.0)
    return p, sw


def _hero_c08(sf):
    b1, yaw1, _ = slot_frame(SLASH_SLOTS[0][1])
    yaw = yaw_to(H0, b1)
    path0, path1 = dash_path()
    if sf < 266:
        t = (sf - 264) / 2.0
        p = mix(IAI_FRONT, COMPRESS, 0.5 + 0.5 * t)
        return hero_base(p, H0, yaw * 0.3 * t), ("sheath", 0.02)
    if sf < 272:
        t = (sf - 265) / 6.0
        p = hero_base(mix(DASH_A, DASH_B, ease(t, "io")), path0.lerp(path1, ease(t, "out")), yaw)
        p["hair"] = sf * 0.4
        p["hair_wind"] = -2.0
        return p, ("hand",)
    t = (sf - 271) / 17.0
    ready = hero_base(READY, b1, unwrap(yaw, yaw1))
    p = mix(hero_base(DASH_B, path1, yaw), ready, ease(t, "out3"))
    p["hair"] = sf * 0.3
    p["hair_wind"] = -1.5 * (1 - t)
    return p, ("hand",)


def hero_c10(sf):
    last = track(c09(), 347)
    crouch = hero_base(CROUCH2, F_LAUNCH, 0.0)
    if sf < 356:
        t = ease((sf - 348) / 8.0, "io")
        p = mix(last, crouch, t)
        p["yaw"] = unwrap(0.0, last["yaw"]) * (1 - t)
        return p
    rise = hero_base(RISE, F_LAUNCH.lerp(APEX, 0.6) + Vector((0, 0, 0.9)), 0.0)
    apex = apex_pose(404)
    p = track([(356, crouch, "io"), (372, rise, "out"), (404, apex, "io")], sf)
    p["hair"] = sf * 0.3
    p["hair_wind"] = -1.2
    return p


APEX_B = None


def apex_pose(t):
    """Apex keeps drifting very slowly (so the 0.01x hold is never a dead frame)."""
    a0 = hero_base(OVERHEAD, APEX, 0.0)
    a1 = dict(a0)
    a1.update(spine=(21, 0, 0), head=(-23, 0, 0), pel=(0, 0, 0.86), rh=(0.06, -0.06, 1.71))
    return mix(a0, a1, max(0.0, min(1.0, (t - 404) / 13.0)))


C11_SCAB = (436, 444, 468, 478, -26.0, -8.0)   # landing crouch: swing the empty scabbard out of the left thigh


def hero_c11(sf):
    p, sw = _hero_c11(sf)
    a0, a1, b0, b1, yaw, pitch = C11_SCAB
    if a0 <= sf < b1:
        w = ease((sf - a0) / float(a1 - a0), "io") if sf < a1 else (1.0 if sf < b0 else 1.0 - ease((sf - b0) / float(b1 - b0), "io"))
        p = dict(p)
        p["scab_yaw"] = p.get("scab_yaw", 0.0) + yaw * w
        p["scab_pitch"] = p.get("scab_pitch", 0.0) + pitch * w
    return p, sw


def _hero_c11(sf):
    hit = hit420_pose()
    if sf < 417:
        return apex_pose(sf), ("hand", 1.3)
    if sf < 420:     # downstroke: overhead -> blade level in front (418) -> contact (420)
        mid = dict(mix(apex_pose(417), hit, 0.5))
        mid.update(rh=(0.0, 0.62, 1.45), rh_dir=(0.0, 0.85, 0.52), rh_up=(0, 0.5, -1), spine=(-8, 0, 0))
        return track([(416, apex_pose(417), "io"), (418, mid, "in"), (420, hit, "in")], sf), ("hand", 1.3)
    landb = Vector((0.25, -1.95, 0.0))
    land = hero_base(LAND, landb, 0.0)
    if sf < 442:
        u = (sf - 420) / 22.0
        return mix(hit, land, 0.15 * u + 0.85 * ease(u, "in")), ("hand", 1.3)
    t = (sf - 442) / 38.0
    rise = dict(LAND)
    rise.update(pel=(0, -0.04, 0.50), spine=(-28, 0, -10), head=(22, 0, 8))
    return hero_base(mix(LAND, rise, ease(t, "io")), landb, 0.0), ("hand", 1.3)


def hero_c14(sf):
    zan = hero_base(ZANSHIN, ZAN, 192)
    st = hero_base(STAND_SHEATH, ZAN, 192)
    st.update(scab_yaw=NOTO_YAW, spine=NOTO_SPINE, head=(10, 0, -8), pel_rot=(0, 0, 10), r_pole=NOTO_POLE, scab_off=NOTO_OFF)
    pre = dict(st)
    pre["rh_on_hilt"] = 0
    pre["rh"], pre["rh_dir"], pre["rh_up"] = sheath_hand(st, 0.75)
    if sf < 572:
        up = dict(pre)
        up.update(rh=(0.30, 0.45, 1.10), rh_dir=(-0.35, 0.35, 0.87), rh_up=(0, 1, 0))   # blade raised in front first
        tipdown = dict(pre)
        g, d, u = sheath_hand(st, NOTO_TIPK)
        tipdown.update(rh=g, rh_dir=d, rh_up=u)
        # v4.1: a small chiburi first (habit - there is no blood on stone and armour), then the noto as before
        chib_up = dict(zan, rh=(0.52, 0.30, 1.08), rh_dir=(0.55, 0.35, 0.76), rh_up=(0, 0, 1))
        chib_snap = dict(zan, rh=(0.70, 0.22, 0.78), rh_dir=(0.80, 0.05, -0.60), rh_up=(0, 0, 1))
        p = track([(552, zan, "io"), (554, chib_up, "in"), (556, chib_snap, "out"), (558, chib_snap, "io"), (562, up, "io"),
                   (568, tipdown, "io"), (572, pre, "io")], sf)
        p["rh_on_hilt"] = 0
        p["lh_on_scab"] = 1
        return p, ("hand",)
    if sf < 584:      # first 2/3 of the push: slow, on 2s
        return dict(st), ("sheath", 0.75 - 0.30 * (sf - 572) / 12.0)
    if sf < 588:      # last 4 frames: on 1s, fast to home
        return dict(st), ("sheath", 0.45 * (1 - ease((sf - 583) / 5.0, "in")))
    p = dict(st)
    p["scab_yaw"] = NOTO_YAW + (SCAB_YAW_WALK - NOTO_YAW) * ease((sf - 588) / 12.0, "io")
    p["scab_off"] = lerpv(NOTO_OFF, (0.0, 0.0, 0.0), ease((sf - 588) / 12.0, "io"))
    p["scab_pitch"] = SCAB_PITCH_WALK * ease((sf - 588) / 12.0, "io")       # settle the scabbard lower (wrap-up item 4)
    p["spine"] = lerpv(st["spine"], STAND_SHEATH["spine"], ease((sf - 588) / 12.0, "io"))
    p["hair"] = (sf - 588) * 0.15
    p["hair_wind"] = 1.0
    return p, ("sheath", 0.0)


WALK = (609, ZAN, 192, 5, 0.40, 12.0)     # v4: 1.40 m stride
SCAB_YAW_WALK = -30.0     # and swung out so it foreshortens in the C15 camera (wrap-up item 4)
SCAB_PITCH_WALK = 10.0    # C15/C16: scabbard 10 deg lower than worn; projected length in C15 -35% (no "pole" through the hips)


def hero_c15_16(sf):
    p, sw = _hero_c15_16(sf)
    p["scab_pitch"] = SCAB_PITCH_WALK
    p["scab_yaw"] = SCAB_YAW_WALK
    return p, sw


def _hero_c15_16(sf):
    st = hero_base(STAND_SHEATH, ZAN, 192)
    st["scab_pitch"] = SCAB_PITCH_WALK
    st["scab_yaw"] = SCAB_YAW_WALK
    if sf < 672:
        if sf < 609:
            t = (sf - 600) / 9.0
            w0 = walk_pose(WALK[0], *WALK)
            p = mix(st, w0, ease(t, "io"))
            p["rh_on_hilt"] = 1 if t < 0.34 else 0
            if p["rh_on_hilt"] == 0:
                g, d, u = sheath_hand(st, 0.0)
                e = ease((t - 0.34) / 0.66, "io")
                p["rh"], p["rh_dir"], p["rh_up"] = lerpv(g, w0["rh"], e), lerpv(d, w0["rh_dir"], e), lerpv(u, w0["rh_up"], e)
        else:
            p = walk_pose(sf, *WALK)
        if sf < 630:                     # de-AI pass: the head keeps the zanshin angle through the blink (612-620), then settles
            k = ease((sf - 621) / 9.0, "io") if sf >= 621 else 0.0
            p["head"] = tuple(a + (b - a) * k for a, b in zip(st["head"], p["head"]))
        p["hair"] = sf * 0.12
        p["hair_wind"] = 1.0
        return p, ("sheath", 0.0)
    p = walk_pose(9999, *WALK)
    s0 = min(sf, 696)
    t = (s0 - 672) / 24.0
    p["head"] = (-4 - 3 * ease(t, "io"), 0, 0)
    p["mouth"] = 0.6 * (1 - ease((s0 - 672) / 15.0, "io"))
    p["hair"] = s0 * 0.12
    p["hair_wind"] = 1.0
    return p, ("sheath", 0.0)


# =============================================================================== particles (world-clock driven)
rng = random.Random(11)
PARTS = []
for i in range(110):   # ambient wind-blown dust
    PARTS.append(dict(kind="dust", p0=Vector((rng.uniform(-3.5, 2.5), rng.uniform(-7.5, 1.8), rng.uniform(0.15, 2.3))),
                      v=Vector((rng.uniform(0.004, 0.010), rng.uniform(-0.002, 0.002), rng.uniform(-0.0015, 0.0015))),
                      size=rng.uniform(0.022, 0.05), rot=rng.uniform(0, 6), t0=-1, g=0.0016))
for i in range(60):    # embers
    PARTS.append(dict(kind="ember", p0=Vector((rng.uniform(-3.0, 3.0), rng.uniform(-8.0, 2.0), rng.uniform(0.2, 2.0))),
                      v=Vector((rng.uniform(0.003, 0.008), 0.0, rng.uniform(0.004, 0.010))),
                      size=rng.uniform(0.012, 0.024), rot=rng.uniform(0, 6), t0=-1, g=0.0010))
for i in range(30):    # knee-impact dust burst at f14, lingers in the air
    a = rng.uniform(0, 2 * math.pi)
    PARTS.append(dict(kind="burst", c=Vector((0.25, -0.55, 0.0)), a=a, r=rng.uniform(0.8, 2.6), h=rng.uniform(0.3, 1.5),
                      size=rng.uniform(0.04, 0.09), rot=rng.uniform(0, 6), t0=14, life=60, g=0.0016))
for i in range(12):    # stones lifted by the domain (90->108), frozen mid-air
    a = rng.uniform(0, 2 * math.pi)
    ctr = Vector((0, -5.0, 0)) if i % 2 == 0 else Vector((0, 0, 0))
    r = rng.uniform(1.2, 3.0)
    PARTS.append(dict(kind="stone", p0=ctr + Vector((math.cos(a) * r, math.sin(a) * r, 0.0)), h=rng.uniform(0.6, 2.6),
                      size=rng.uniform(0.08, 0.22), rot=rng.uniform(0, 6), t0=90, g=0.017))
for i in range(30):    # enemy falls (C15), after time resumes
    a = rng.uniform(0, 2 * math.pi)
    PARTS.append(dict(kind="falldust", c=Vector((0.0, 1.3, 0.0)), a=a, r=rng.uniform(1.0, 3.0), h=rng.uniform(0.2, 0.8),
                      size=rng.uniform(0.06, 0.12), rot=rng.uniform(0, 6), t0=630, life=42, g=0.0))
PART_NAMES = [f"fx_p{i:03d}_{d['kind']}" for i, d in enumerate(PARTS)]
PART_DISP = {}


def part_pos_running(d, wt):
    k = d["kind"]
    if k in ("dust", "ember"):
        return d["p0"] + d["v"] * wt, d["size"]
    if k == "burst":
        t = (wt - d["t0"]) / d["life"]
        if t < 0:
            return None, 0.0
        e = ease(min(t, 1.0), "out3")
        drift = max(0.0, wt - d["t0"] - d["life"]) * Vector((0.004, 0.0015, 0.0006))   # keeps floating after the burst
        return d["c"] + Vector((math.cos(d["a"]) * d["r"] * e, math.sin(d["a"]) * d["r"] * e, d["h"] * e)) + drift, d["size"] * (0.6 + 0.8 * e)
    if k == "stone":
        t = (wt - d["t0"]) / 18.0
        lift = 0.0 if t < 0 else d["h"] * ease(min(t, 1.0), "out")
        return d["p0"] + Vector((0, 0, d["size"] * 0.4 + lift)), d["size"]
    return None, 0.0


def compute_parting():
    """C08: particles near the dash path are pushed sideways (they stay suspended)."""
    p0, p1 = dash_path()
    a, b = Vector((p0.x, p0.y, 0)), Vector((p1.x, p1.y, 0))
    ab = b - a
    L = ab.length
    u = ab / L
    perp = Vector((-u.y, u.x, 0))
    for i, d in enumerate(PARTS):
        if d["kind"] not in ("dust", "ember", "burst"):
            continue
        pos, _ = part_pos_running(d, C.TIME_STOP[0])
        if pos is None or pos.z > 1.8:
            continue
        rel = Vector((pos.x, pos.y, 0)) - a
        al = rel.dot(u)
        side = rel.dot(perp)
        if al < -0.2 or al > L + 0.2 or abs(side) > 0.75:
            continue
        sgn = 1.0 if side >= 0 else -1.0
        target = 0.78 + 0.25 * random.Random(i).random()
        PART_DISP[i] = (perp * (sgn * target - side) + Vector((0, 0, 0.12)), max(0.0, min(1.0, al / L)))


def part_matrix(i, sf):
    """sf here is the REAL frame (particles are continuous, not stepped)."""
    d = PARTS[i]
    zero = Matrix.Diagonal((0, 0, 0, 1))
    wt = C.world_time(sf)
    k = d["kind"]
    ts = C.TIME_STOP[0]
    if k == "falldust":
        t = (sf - d["t0"]) / d["life"]
        if t < 0 or t >= 1:
            return zero
        e = ease(t, "out3")
        p = d["c"] + Vector((math.cos(d["a"]) * d["r"] * e, math.sin(d["a"]) * d["r"] * e,
                             d["h"] * math.sin(math.pi * min(1, t * 1.2)) * 0.8 + 0.05))
        sc = d["size"] * (1 + 1.5 * e) * (1 - t * t)
        return Matrix.Translation(p) @ Matrix.Rotation(d["rot"] + t * 2, 4, "Z") @ Matrix.Diagonal((sc, sc, sc, 1))
    pos, sc = part_pos_running(d, min(wt, ts))
    if pos is None:
        return zero
    if i in PART_DISP and sf >= 266:
        disp, al = PART_DISP[i]
        fac = 1.0 if sf >= 272 else (1.0 if ease((sf - 265) / 6.0, "out") >= al else 0.0)
        pos = pos + disp * fac
    rot = d["rot"] + 0.02 * min(wt, ts)
    if wt > ts:   # time resumed: everything falls
        dt = wt - ts
        if "v" in d:
            pos = pos + Vector((d["v"].x, d["v"].y, 0)) * dt
        pos = Vector((pos.x, pos.y, max(sc * 0.5, pos.z - 0.5 * d["g"] * dt * dt)))
        rot += 0.15 * dt if k == "stone" and pos.z > sc * 0.5 else 0.0
    return Matrix.Translation(pos) @ Matrix.Rotation(rot, 4, "Z") @ Matrix.Rotation(rot * 0.7, 4, "X") @ Matrix.Diagonal((sc, sc, sc, 1))


# =============================================================================== birds (fly, freeze at 108, fly off after 588)
BIRDS = []
for i in range(4):
    p108 = Vector((-1.3 + 0.9 * i, 1.0 + 0.7 * (i % 2), 2.6 + 0.25 * i))
    v = Vector((0.020 + 0.006 * (i % 2), 0.075, -0.010))
    BIRDS.append(dict(p108=p108, v=v, ph=1.3 * i))
BIRD_PARTS = ("body", "wl", "wr")


def bird_mats(i, f):
    d = BIRDS[i]
    ts = C.TIME_STOP[0]
    wt = C.world_time(f)
    if wt <= ts:
        pos = d["p108"] + d["v"] * (wt - ts)
        vel = d["v"]
    else:
        dt = wt - ts
        acc = Vector((0.0, 0.0012, 0.0016))
        pos = d["p108"] + d["v"] * dt + acc * (0.5 * dt * dt)
        vel = d["v"] + acc * dt
    rot = frame_from_dir(vel)
    flap = 0.9 * math.sin(wt * 0.85 + d["ph"])
    base = Matrix.Translation(pos) @ rot.to_4x4()
    return {"body": base,
            "wl": base @ Matrix.Translation((-0.03, 0, 0)) @ Matrix.Rotation(-flap, 4, "Y"),
            "wr": base @ Matrix.Translation((0.03, 0, 0)) @ Matrix.Rotation(flap, 4, "Y")}


def frame_from_dir(v):
    y = Vector(v).normalized()
    x = y.cross(Vector((0, 0, 1)))
    if x.length < 1e-6:
        x = Vector((1, 0, 0))
    x.normalize()
    z = x.cross(y)
    return Matrix((x, y, z)).transposed()


# =============================================================================== slash planes (C09)
SLASH_CENTERS = {}


def slash_plane_geom(idx):
    """World-space crescent strip in the swing plane of slash idx (built from the hero's solved blade)."""
    h = SLASH_SLOTS[idx][0]
    sw_h = solve(HERO, hero_pose(h)[0], ("hand",))[0]["sword"]
    sw_s = solve(HERO, hero_pose(h - 2)[0], ("hand",))[0]["sword"]
    piv = sw_h @ Vector((0, 0, GRIP_R))
    dh = (sw_h.to_3x3() @ Vector((0, 0, 1))).normalized()
    ds = (sw_s.to_3x3() @ Vector((0, 0, 1))).normalized()
    n = ds.cross(dh)
    if n.length < 1e-4:
        n = Vector((0, 0, 1))
    n.normalize()
    u = ds
    v = n.cross(u).normalized()
    a_end = math.atan2(dh.dot(v), dh.dot(u))
    a0, a1 = -0.3, a_end + 0.9
    vs, fs = [], []
    N = 24
    for j in range(N + 1):
        t = j / N
        a = a0 + (a1 - a0) * t
        w = 0.11 * (1.0 - t) ** 0.85 + 0.004            # v4 ink brush stroke: thick at the start, thin at the end
        dirv = u * math.cos(a) + v * math.sin(a)
        vs.append(tuple(piv + dirv * (0.90 - w)))
        vs.append(tuple(piv + dirv * 0.90))
    for j in range(N):
        fs.append((2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2))
    return vs, fs


def slash_matrix(idx, sf):
    h = SLASH_SLOTS[idx][0]
    if sf < h or sf >= 594:
        return Matrix.Diagonal((0, 0, 0, 1))
    if sf >= 590:   # all strikes take effect: flare, then gone
        s = 1.0 + 0.15 * (sf - 589)
        c = SLASH_CENTERS[idx]
        return Matrix.Translation(c) @ Matrix.Diagonal((s, s, s, 1)) @ Matrix.Translation(-c)
    return Matrix.Identity(4)


# =============================================================================== character state at sample frame
HAIR_RATE = 0.10


def hair_phase(f, s, hpose):
    """v4: hair secondary motion on 2s while time runs, frozen during the stop / holds."""
    bt = C.beat_of(f)
    return xiyin.hair_phase_2s(f, s, hpose, C.time_running(f) and bt not in ("hold", "slow", "card"))


def axe_matrix(sf, esegs):
    ground = Matrix.Translation((1.35, -0.85, 0.032)) @ Matrix.Rotation(math.radians(30), 4, "Z") @ \
        Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Rotation(math.pi / 2, 4, "Z")
    if sf < 30:     # v4: knocked away in B16, it comes down out of the sky and lands here at C01 frame 30 (global 1110)
        import act12
        return act12.axe_world(sf + 1080)
    if sf < 14:
        return esegs["r_hand"]
    if sf >= 30:
        return ground
    h14 = esegs_at(14)["r_hand"]
    t = (sf - 14) / 16.0
    l0, r0, _ = h14.decompose()
    l1, r1, _ = ground.decompose()
    loc = l0.lerp(l1, t)
    loc.z = l0.z * (1 - t * t) + l1.z * t * t
    return Matrix.Translation(loc) @ r0.slerp(r1, ease(t, "in")).to_matrix().to_4x4()


FINISHER_FORM = dict(sleeve=1.0, tasuki=1.0, beads=8.0, eye_open=1.0)     # v4: the finisher is played in form B


def hair_objects(head, hpose, ph):
    """v4: XIYIN waist-length hair (3 sheets x 2 segments)."""
    return xiyin.hair(head, hpose, ph)


def char_state(sf):
    epose = enemy_pose(sf)
    epose, esegs, einfo = solve_enemy(epose)
    hpose, sword = hero_pose(sf)
    blade_scale = 1.0
    if sword[0] == "hand":
        sw = ("hand",)
        if len(sword) > 1:
            blade_scale = sword[1]
    else:
        sw = ("sheath", sword[1])
    hpose = dict(hpose)
    hpose.update(FINISHER_FORM)
    hpose["sole_lift"] = rig_sole_lift(1080 + sf)
    hpose.setdefault("tail_ph", 0.0)
    hpose["tail_ph"] = hpose.get("tail_ph", 0.0) + sf * 0.07
    hsegs, hinfo = solve(HERO, hpose, sw)
    out = {}
    hide = Matrix.Diagonal((0, 0, 0, 1))
    for k, m in hsegs.items():
        if k != "sword":
            out["hero_" + k] = m
    sm = hsegs["sword"]
    out["sword_hilt"] = sm
    out["sword_tsuba"] = sm
    out["sword_blade"] = sm @ Matrix.Diagonal((1, 1, blade_scale, 1))
    # v4: the blade stays in the scabbard until C07 (global 1320): before local 240 the scabbard is the sword's own frame
    # (sheathed sword used as a brush / club); at k = 0 this equals the waist scabbard, so the hand-over is continuous
    out["hero_scabbard"] = sm if sf < 240 else scab_matrix(HERO, hpose)
    head = hsegs["head"]
    out.update(xiyin.extras(hsegs, hpose, scab_matrix(HERO, hpose), hpose.get("hair", 0.0)))
    if 600 <= sf < 675:                       # v4.1 zanshin ear: one ear keeps pointing at MUTE until it settles (672)
        zanshin_ear(out, head, hpose, esegs, sf)
    mo = hpose.get("mouth", 0.0)
    hinge = Vector((0, 0.0, 0.11))
    out["hero_jaw"] = head @ Matrix.Translation(hinge) @ Matrix.Rotation(math.radians(-2.0 * mo), 4, "X") @ Matrix.Translation(-hinge)
    out["hero_mouth"] = head @ Matrix.Translation((0, 0.099, 0.091 - 0.002 * mo)) @ Matrix.Diagonal((1.0, 1.0, 0.35 + 1.6 * mo, 1))
    out.update(xiyin.lid_matrices(head, hpose.get("blink", xiyin.LID_E0)))     # de-AI pass: lids scaled with the v4 head
    out["hero_l_thumb"] = thumb_matrix(hpose, sw, hsegs)
    for k, m in esegs.items():
        if k != "sword" and m is not None:
            out["enemy_" + k] = m
    out["enemy_kuwagata"] = esegs["head"]
    ch = esegs["chest"]
    crack = ease(min(1.0, (sf - 590) / 10.0), "out") if sf >= 590 else 0.0
    for side, sx in (("l", -1), ("r", 1)):
        base_m = ch @ Matrix.Translation((0, 0.115 * ENEMY.s * ENEMY.t + 0.02, 0.28 * ENEMY.s))
        off = Matrix.Translation((sx * 0.10 * crack, 0.10 * crack, -0.25 * crack * crack)) @ Matrix.Rotation(sx * -0.5 * crack, 4, "Y") \
            @ Matrix.Rotation(0.35 * crack, 4, "X")
        out[f"enemy_plate_{side}"] = base_m @ off
    out["enemy_axe"] = axe_matrix(sf, esegs)
    for i in range(len(SLASH_SLOTS)):
        out[f"fx_slash{i}"] = slash_matrix(i, sf)
    cm = Matrix.Translation((H0.x, H0.y, 0.004))      # v4.1 enso: stone dust on the slab, stays (no expansion)
    arc = arc_len(sf)
    for j in range(N_ARC):
        out[f"fx_arc{j:02d}"] = cm if arc >= DG.ENSO_SEG_DEG * (j + 1) - 1e-6 else hide
    out["hero_kojiri_dust"] = kojiri_dust(sf, out.get("hero_scabbard"))
    out["origin_mote"] = mote_matrix(sf)
    if 192 <= sf < 240:   # C06 test: chrome probe sphere at the tsuba
        out["fx_probe"] = sm @ Matrix.Translation((0.0, 0.07, 0.0))
    else:
        out["fx_probe"] = hide
    meta = {"hero_pose": hpose, "enemy_pose": epose, "hero_info": hinfo, "enemy_info": einfo, "sword": sword,
            "blade_scale": blade_scale, "head": head}
    return out, meta


# =============================================================================== seal: mote + one-stroke circle + shide barrier
MOTE_T = C.MOTE
N_ARC = 25
MOTE_TIP = MOTE_LAND = None
ARC_THETA0 = 0.0
R0 = 0.5


ENSO_R = 1.1                       # v4.1: enso radius (arm + sheathed sword), she stands at the centre
ENSO_THETA0 = math.radians(-125.0)  # stroke start: in front of her right foot (she faces south)
ENSO_SPAN = 375.0                  # full circle + 15 deg overshoot past the start
ENSO_F = (96, 108)                 # one stroke; the frame it ends (108) = time stop


def arc_len(sf):
    """Degrees of the enso stroke: 0 before 96, strictly increasing 96..108 (speeds up a little), 375 from 108 on."""
    if sf < ENSO_F[0]:
        return 0.0
    t = min(1.0, (sf - ENSO_F[0]) / float(ENSO_F[1] - ENSO_F[0]))
    return ENSO_SPAN * t ** 1.2


def mote_pos(sf):
    """origin_mote: drips from the blade tip (75), lands (84), waits, drifts to her face (600-672), fades 672-696."""
    if sf < MOTE_T["drip"] or sf >= MOTE_T["vanish"]:
        return None, 0.0
    if sf < MOTE_T["detach"]:
        return MOTE_TIP.copy(), 0.4 + 0.6 * (sf - MOTE_T["drip"]) / 3.0
    if sf < MOTE_T["land"]:
        t = (sf - MOTE_T["detach"]) / float(MOTE_T["land"] - MOTE_T["detach"])
        p = MOTE_TIP.lerp(MOTE_LAND, 0.0)
        p.z = MOTE_TIP.z + (MOTE_LAND.z - MOTE_TIP.z) * t * t
        return p, 1.0
    if sf < 600:
        return MOTE_LAND.copy(), 1.0
    face = HEAD_C16 @ Vector((0.07, 0.30, 0.07))
    if sf < 672:
        t = ease((sf - 600) / 72.0, "io")
        p = MOTE_LAND.lerp(face, t)
        p.z += 0.4 * math.sin(math.pi * t)
        return p, 1.0
    t = (sf - 672) / 24.0
    side = HEAD_C16.to_3x3() @ Vector((1, 0, 0))
    up = Vector((0, 0, 1))
    return face + (side + up).normalized() * 0.06 * ease(t, "out"), 1.0 - t   # optional: 45deg drift while it fades


def mote_matrix(sf):
    p, s = mote_pos(sf)
    if p is None or s <= 0:
        return Matrix.Diagonal((0, 0, 0, 1))
    return Matrix.Translation(p) @ Matrix.Diagonal((s, s, s, 1))


# =============================================================================== collapse / cut
COLLAPSE_AXIS = None
COLLAPSE_C = None
COLLAPSE_MIN = 0.045


def collapse_scale(sf):
    a, b = C.COLLAPSE
    if sf < a:
        return 1.0
    if sf < b:
        return 1.0 - (1.0 - COLLAPSE_MIN) * ease((sf - a) / float(b - a), "io")
    if sf < C.TIME_STOP[1]:
        return COLLAPSE_MIN
    if sf < 599:
        return COLLAPSE_MIN + (1.0 - COLLAPSE_MIN) * ease((sf - 587) / 12.0, "out")
    return 1.0


def collapse_rot():
    x = COLLAPSE_AXIS.normalized()
    z = Vector((0, 0, 1))
    y = z.cross(x).normalized()
    return Matrix((x, y, z)).transposed()


def collapse_matrix(sf):
    s = collapse_scale(sf)
    R = collapse_rot().to_4x4()
    T = Matrix.Translation(COLLAPSE_C)
    return T @ R @ Matrix.Diagonal((s, 1, 1, 1)) @ R.inverted() @ T.inverted()


def cut_offset(sf):
    if sf < C.CUT_F:
        return None
    if sf < 590:
        return 0.05
    return 0.05 + 0.10 * ease(min(1.0, (sf - 589) / 11.0), "out")


# =============================================================================== environment (continuous, real frame)
LAYER_BANDS = [(-130.0, -12.0), (-12.0, -6.0), (-6.0, -1.5), (-1.5, 4.0), (4.0, 12.0), (12.0, 130.0)]
LAYER_START = [154, 148, 142, 134, 126, 122]
LAYER_END = 190
LAYER_D = 320.0


def layer_offset(i, f):
    y0, y1 = LAYER_BANDS[i]
    sgn = 1.0 if i >= 3 else -1.0
    if f < LAYER_START[i] or f >= 599:
        D = 0.0
    elif f < LAYER_END:
        D = LAYER_D * ease((f - LAYER_START[i]) / float(LAYER_END - LAYER_START[i]), "in3")
    elif f < 588:
        D = LAYER_D
    else:
        D = LAYER_D * (1 - ease((f - 587) / 12.0, "out"))
    return Vector((0, sgn * D, -0.35 * max(0.0, D - 60.0)))


def domain_factor(f):
    if f < 126 or f >= 599:
        return 0.0
    if f < 170:
        return ease((f - 126) / 44.0, "io")
    if f < 588:
        return 1.0
    return 1.0 - ease((f - 587) / 12.0, "io")


def halo_angle(i, f):
    c1 = C.HALO_CLAP1 - 1
    if f <= c1:
        return HALO_W[i] * (f - HALO_T0)
    return HALO_W[i] * (c1 - HALO_T0) + 0.5 * HALO_W[i] * (min(f, C.HALO_STOP - 1) - c1)


def halo_split_alpha(i):
    """Ring-local angle that points straight up at the stop: the split line and every ring's marker feature
    (nail / gap / long tooth / cusp / leaf tip) are placed here, i.e. the initial phase is solved backwards from 228."""
    return math.pi / 2 - halo_angle(i, C.HALO_STOP - 1)


N_SHARD = 6          # max shards per half (ring (4) = 4 crescents per half)
n_shard = DG.n_shard


def halo_half_matrix(i, side, f):
    """Intact half-ring transform (before it shatters). side 0 = world -X half, 1 = +X half."""
    z = -9.0 + (HALO_C.z + 9.0) * ease((f - HALO_T0) / 48.0, "out")
    off = Vector((0, 0, 0))
    co = cut_offset(min(f, 589))
    if co is not None:
        off.x = -co if side == 0 else co
    rot = Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Rotation(halo_angle(i, f), 4, "Z")
    return Matrix.Translation(Vector((HALO_C.x, HALO_C.y, z)) + off) @ rot


def shard_center_local(i, side, j):
    a = halo_split_alpha(i) + (0 if side == 0 else math.pi) + (j + 0.5) * math.pi / n_shard(i)
    R = HALO_R[i] - (0.45 if DG.HALO_RING[i] == "arcs" else 0.0)
    return Vector((R * math.cos(a), R * math.sin(a), 0.0))


def halo_shard_matrix(i, side, j, f):
    if f < HALO_T0:
        return Matrix.Diagonal((0, 0, 0, 1))
    ts = C.SHATTER[side]
    if f < ts:
        return halo_half_matrix(i, side, f)
    dt = f - ts + 1
    M0 = halo_half_matrix(i, side, ts - 1)
    cl = shard_center_local(i, side, j)
    if DG.HALO_RING[i] == "arcs":            # the 8 crescents: petals - tiny start speed, strong drag, flutter, linger
        tau, vt = 10.0, 0.020 + 0.003 * j
        drop = vt * (dt - tau * (1 - math.exp(-dt / tau)))
        sway = 0.22 * math.sin(dt * 0.16 + 1.7 * j + 3 * side) * (1 - math.exp(-dt / 14.0))
        spin = Matrix.Rotation(0.05 * math.sin(dt * 0.11 + j), 4, Vector((1.0, 0.2, 0.0)).normalized()) @ \
            Matrix.Rotation(0.02 * dt * (1 if j % 2 else -1), 4, "Z")
        sc = 1.0 if dt < 27 else max(0.0, 1.0 - (dt - 27) / 25.0)     # fall 588-620, gone by ~640
        local = Matrix.Translation(cl) @ spin @ Matrix.Diagonal((sc, sc, sc, 1)) @ Matrix.Translation(-cl)
        return Matrix.Translation((sway, 0, -drop)) @ M0 @ local
    tau, vt = 7.0, 0.035 + 0.004 * ((i * 7 + j * 3) % 5)      # small start speed, air drag, drifts down like petals
    drop = vt * (dt - tau * (1 - math.exp(-dt / tau)))
    sway = 0.06 * math.sin(dt * 0.25 + j + i) * (1 - math.exp(-dt / 10.0))
    spin = Matrix.Rotation(0.035 * dt * (1 if (i + j) % 2 else -1), 4, Vector((0.3, 1.0, 0.2)).normalized())
    sc = 1.0 if dt < 16 else max(0.0, 1.0 - (dt - 16) / 16.0)
    local = Matrix.Translation(cl) @ spin @ Matrix.Diagonal((sc, sc, sc, 1)) @ Matrix.Translation(-cl)
    return Matrix.Translation((sway, 0, -drop)) @ M0 @ local


def env_state(f):
    out = {}
    for i in range(len(LAYER_BANDS)):
        out[f"env_layer{i}"] = Matrix.Translation(layer_offset(i, f))
    for i in range(len(HALO_R)):
        for side in (0, 1):
            for j in range(n_shard(i)):
                out[f"fx_halo{i}_{side}_s{j}"] = halo_shard_matrix(i, side, j, f)
    for i in range(len(PARTS)):
        out[PART_NAMES[i]] = part_matrix(i, f)
    for i in range(len(BIRDS)):
        for k, m in bird_mats(i, f).items():
            out[f"fx_bird{i}_{k}"] = m
    # sea-like mirror: texture-space driver moves until the halo stops (228), then the surface is frozen
    ft = min(f, C.HALO_STOP - 1)
    out["fx_wavectrl"] = Matrix.Translation((0.03 * ft, 0.021 * ft, 0.0))
    if 120 <= f < 600:
        z = -0.003 - (0.6 * ease((f - 587) / 12.0, "in") if f >= 588 else 0.0)
        out["fx_mirror"] = Matrix.Translation((H0.x, H0.y, z))      # v4.1: centred on the enso (it spread from there)
    else:
        out["fx_mirror"] = Matrix.Diagonal((0, 0, 0, 1))
    out.update(naijin.state(f))                          # v4.1 inner sanctuary (replaces the v4 gold screens)
    out["fx_cut"] = Matrix.Identity(4) if C.CUT_F <= f < 480 else Matrix.Diagonal((0, 0, 0, 1))
    return out


# =============================================================================== cameras
def look(eye, target, lens, roll=0.0, sx=0.0, sy=0.0):
    return dict(eye=Vector(eye), target=Vector(target), lens=lens, roll=roll, shift_x=sx, shift_y=sy)


def cam_matrix(c):
    eye, tgt = c["eye"], c["target"]
    z = -(tgt - eye).normalized()
    x = Vector((0, 0, 1)).cross(z)
    if x.length < 1e-6:
        x = Vector((1, 0, 0))
    x.normalize()
    y = z.cross(x)
    r = Matrix((x, y, z)).transposed() @ Matrix.Rotation(c["roll"] * D2R, 3, "Z")
    return Matrix.Translation(eye) @ r.to_4x4()


def shake(f, f0, amp, decay):
    if f < f0 or f >= f0 + decay:
        return 0.0, 0.0
    a = amp * (1 - (f - f0) / decay)
    seq = [(1, -0.6), (-0.8, 0.9), (0.7, -1), (-1, 0.4), (0.9, 0.8), (-0.5, -0.9)]
    s = seq[(f - f0) % len(seq)]
    return a * s[0], a * s[1]


def handheld(f, amp=0.004):
    return (amp * (math.sin(f * 0.61) + 0.6 * math.sin(f * 1.37 + 1)), amp * (math.sin(f * 0.47 + 2) + 0.5 * math.sin(f * 1.13)))


HEAD_C02 = HEAD_C16 = TSUBA_C07 = None
HEADC_C06 = HEADC_C12 = None            # v4.1: head centres used to put her head on the halo knob


def init_refs():
    global HEAD_C02, HEAD_C16, TSUBA_C07, COLLAPSE_AXIS, COLLAPSE_C, HEADC_C06, HEADC_C12
    HEAD_C02 = solve(HERO, hero_pose(36)[0], ("sheath", 0.0))[0]["head"]
    HEAD_C16 = solve(HERO, hero_pose(672)[0], ("sheath", 0.0))[0]["head"]
    hp252, sw252 = hero_pose(252)             # after the saya-biki push (wrap-up item 4)
    TSUBA_C07 = solve(HERO, hp252, sw252)[0]["sword"].translation.copy()
    COLLAPSE_C = chest_center(esegs_at(C.TIME_STOP[0]))
    for nm, fr in (("C06", 228), ("C12", 480)):
        hp_, sw_ = hero_pose(fr)
        hc = solve(HERO, hp_, sw_)[0]["head"] @ (Vector((0.0, 0.02, 0.12)) * HERO.s)
        if nm == "C06":
            HEADC_C06 = hc
        else:
            HEADC_C12 = hc
    global MOTE_TIP, MOTE_LAND, ARC_THETA0, R0
    sw = solve(HERO, hero_pose(MOTE_T["drip"])[0], ("hand",))[0]["sword"]
    MOTE_TIP = sw @ Vector((0, 0, 0.78 + 0.008))          # v4: the kojiri (club mode: scabbard = sword frame)
    MOTE_LAND = Vector((MOTE_TIP.x, MOTE_TIP.y, 0.009))
    dv = MOTE_LAND - H0
    ARC_THETA0 = math.atan2(dv.y, dv.x)
    R0 = Vector((dv.x, dv.y)).length
    COLLAPSE_AXIS = Vector((0.0, 1.0, 0.0))     # = C10 view direction at f348 (camera placed straight down -Y of the enemy)
    compute_parting()
    for i in range(len(SLASH_SLOTS)):
        vs, _ = slash_plane_geom(i)
        SLASH_CENTERS[i] = sum((Vector(v) for v in vs), Vector()) / len(vs)
    naijin.init(COLLAPSE_C)


def camera_state(f):
    cut = C.cut_of(f)
    cid, c0, c1 = cut[0], cut[1], cut[2]
    t = (f - c0) / float(c1 - c0 - 1) if c1 - c0 > 1 else 0.0
    cc = COLLAPSE_C if COLLAPSE_C is not None else chest_center(esegs_at(C.TIME_STOP[0]))
    if cid == "C01":
        eye = Vector((3.0, 1.2, 0.35)).lerp(Vector((2.7, 0.9, 0.38)), ease(t, "io"))
        return look(eye, (0.28, -1.72, 1.0), 24)
    if cid == "C02":
        h = HEAD_C02
        fwd = h.to_3x3() @ Vector((0, 1, 0))
        side = h.to_3x3() @ Vector((1, 0, 0))
        e = h @ Vector((0.0, 0.10, 0.14))
        return look(e + fwd * 0.62 + side * 0.10 + Vector((0, 0, 0.01)), e, 85)
    if cid in ("C03", "C13"):
        return look((0, -20, 1.6), (0, 0, 1.6), 50)
    if cid == "C04":
        # v4.1: high front three-quarter so the whole enso (r 1.1 m) is on the slab in frame while she draws it
        e = ease(t, "io")
        return look(Vector((0.95, -7.30, 1.95)).lerp(Vector((0.92, -7.22, 2.02)), e), Vector((0.0, -5.15, 0.50)), 43)
    if cid == "C05":
        e = ease(t, "io")
        eye = Vector((1.3, -9.0, 1.5)).lerp(Vector((2.6, -12.5, 5.0)), e)
        tgt = Vector((0, -4.0, 1.4)).lerp(Vector((0, -3.0, 1.6)), e)
        return look(eye, tgt, 24 + 6 * e)
    if cid == "C06":
        # v4.1: worm's-eye on the line knob -> her head, so her head sits exactly on the halo's knob seat (cheat list)
        d = (HEADC_C06 - HALO_C).normalized()
        t_ = (HEADC_C06.z - 0.10) / -d.z
        return look(HEADC_C06 + d * t_, HALO_C, 24)
    if cid == "C07":
        g = TSUBA_C07
        # wrap-up item 4: side-on from her left (outside), slightly above -> thumb on the tsuba reads in silhouette
        return look(g + Vector((-0.555, -0.202, 0.104)), g + Vector((0.0, -0.025, -0.005)), 60)
    if cid == "C08":
        eye = Vector((1.6, -3.7, 0.95))
        a = H0 + Vector((0, 0, 0.8))
        b1, _, _ = slot_frame(SLASH_SLOTS[0][1])
        b = (b1 + Vector((0, 0, 1.0))).lerp(cc, 0.5)
        if f < 266:
            tgt = a
        elif f < 272:
            hb = Vector(hero_c08(f)[0]["base"]) + Vector((0, 0, 0.8))
            tgt = hb.lerp(b, 0.15 * ease((f - 265) / 6.0, "in"))
            a = hb
        else:
            tt = (f - 271) / 16.0
            over = math.sin(min(1.0, tt) * math.pi) * 0.25 * (1 - tt)
            a = Vector(hero_c08(271)[0]["base"]) + Vector((0, 0, 0.8))
            tgt = a.lerp(b, 0.15 + 0.85 * ease(tt, "out3")) + Vector((over, over, 0))
        return look(eye, tgt, 38)
    if cid == "C09" and C.V6:
        # v6 (brief v6 section 5): the camera rides outside her arc, 45 deg ahead of her slot in her direction of travel
        # (her right-back): she stays screen-left, the frozen giant screen-right. Through each strike (h-3..h+4) it drifts
        # round 1 deg/f (frozen in the hit-stop: it runs on the shown time); from her R14 hold it whips on to the next slot
        # over 5 frames (h+4..h+9), ahead of her 2-frame dash, so she never crosses to the right; the aim moves between
        # the slots with it, not with her stepped drawings. No handheld (time is stopped); 4f shake from each hit-stop (R6)
        hits = (300, 312, 324, 336)
        bs = [Vector(hero_c09(h)["base"]) for h in hits]
        angs = []
        for b in bs:
            x = math.atan2(b.y - cc.y, b.x - cc.x)
            while angs and x < angs[-1]:
                x += 2 * math.pi
            angs.append(x)
        te = C.sample_frame(f) if C.beat_range(f)[2] == "slow" else float(f)
        d1 = math.radians(1.0)
        k, w = 0, 0.0
        for i, h in enumerate(hits):
            if te >= h - 3:
                k = i
        h = hits[k]
        ang = angs[k] + d1 * (te - h)
        if k + 1 < len(hits) and te > h + 4:
            w = ease(min(1.0, (te - (h + 4)) / 5.0), "io")
            ang = (angs[k] + d1 * (te - h)) * (1 - w) + (angs[k + 1] + d1 * (te - hits[k + 1])) * w
        bb = bs[k].lerp(bs[k + 1], w) if k + 1 < len(hits) else bs[k]
        a = ang + math.radians(45.0)
        eye = Vector((cc.x + math.cos(a) * 3.2, cc.y + math.sin(a) * 3.2, 1.20))
        tgt = (bb + Vector((0, 0, 0.85))).lerp(cc, 0.35)
        hold = 1.0 if any(h_ + 4 <= f <= h_ + 5 for h_ in hits) else 0.0
        sx = sy = 0.0
        for i, h_ in enumerate(hits):
            if h_ + 1 <= f < h_ + 5:
                kk = f - h_ - 1
                amp = 0.015 * (1.0 - kk / 4.0) * (1 if kk % 2 == 0 else -1)
                sx, sy = amp * math.cos(math.radians(35 + 70 * i)), 0.6 * amp * math.sin(math.radians(35 + 70 * i))
        return look(eye, tgt, 28 + 5 * hold, 0.0, sx, sy)
    if cid == "C09":
        # v4 item: the orbit only advances on non-hit-stop frames (attacker and camera stop together); 330 deg in total,
        # same first and last camera as v3
        hs = set()
        for h0, h1 in (C.HITSTOP[h] for h in (300, 312, 324, 336)):
            hs.update(range(h0, h1))
        m = sum(1 for x in range(289, f + 1) if x not in hs)
        M = sum(1 for x in range(289, 348) if x not in hs)
        a = math.radians(-80 + 330 * m / float(M))
        eye = Vector((cc.x + math.cos(a) * 3.3, cc.y + math.sin(a) * 3.3, 1.30))
        return look(eye, cc + Vector((0, 0, -0.1)), 28)
    if cid == "C10":
        e = ease(t, "io")
        a = math.radians(-90 + 180 * e)
        hb = Vector(hero_c10(f)["base"]) + Vector((0, 0, 1.15))
        w = 0.85 * ease((f - 348) / 14.0, "io") * (1 - 0.45 * ease((f - 392) / 15.0, "io"))
        tgt = cc.lerp(hb, w)
        r = 3.2 - 1.0 * math.sin(math.pi * e) - 0.5 * e
        eye = Vector((tgt.x + math.cos(a) * r, tgt.y + math.sin(a) * r, tgt.z - 0.1 + 0.5 * e))
        if eye.y < -3.5:
            eye.y = -3.5
        lens = 32 + 10 * math.sin(math.pi * e)
        bw = ease((f - 378) / 18.0, "io")      # settle on a low shot from behind the paper enemy, hero above
        eye = eye.lerp(Vector((-1.15, -4.6, 1.25)), bw)      # v4: in front of the screen the enemy is pasted on
        tgt = tgt.lerp(Vector((0.0, -0.4, 1.75)), bw)
        return look(eye, tgt, lens + (28 - lens) * bw + 26 * math.sin(math.pi * bw))
    if cid == "C11":
        # v4 item: the camera holds still through the apex hold (408-416) and through the 420 hit-stop (421-425)
        eff = 417 if f <= 417 else (f if f <= 420 else (420 if f <= 424 else f - 4))     # still on 421-424 (= the hit-stop frames)
        tt = ease(min(1.0, max(0.0, (eff - 417) / 24.0)), "io")
        eye = Vector((0.0, -5.6, 2.5)).lerp(Vector((0.0, -5.0, 1.0)), tt)
        tgt = Vector((0.0, -1.0, 1.6)).lerp(Vector((0.0, -1.2, 0.95)), tt)
        return look(eye, tgt, 40 + 2 * tt)
    if cid == "C12":
        # v4.1: high, behind the halo on the line head -> knob: her head sits inside the hollow knob seat (head halo);
        # slow push along that line (cheat list)
        d = (HALO_C - HEADC_C12).normalized()
        eye0 = HALO_C + d * 1.9
        return look(eye0 - d * 0.10 * ease(t, "io"), HEADC_C12, 85)
    if cid == "C14":
        a, b = shake(f, 590, 0.012, 10)      # C14 (40mm medium close): sharp, decays by 599
        return look((-1.3, -5.2, 1.2), (0.0, -2.4, 1.1), 40, sx=a, sy=b)
    if cid == "C15":
        e = ease(t, "io")
        hb = Vector(hero_c15_16(f)[0]["base"])
        tgt = Vector((hb.x - 0.1, hb.y + 0.9, 0.85))
        eye = tgt + Vector((-1.7, -1.9, 0.0)).lerp(Vector((-1.9, -2.6, 0.9)), e)
        a = 0.0035 * math.exp(-(f - 600) / 30.0) * math.sin((f - 590) * 0.35)      # C15: small, low-frequency
        b = 0.0025 * math.exp(-(f - 600) / 30.0) * math.cos((f - 590) * 0.27)
        if 630 <= f < 640:
            b += 0.004 * (1 - (f - 630) / 10.0) * (1 if f % 2 else -1)
        return look(eye, tgt, 32, sx=a, sy=b)
    if cid == "C16":
        h = HEAD_C16
        fwd = h.to_3x3() @ Vector((0, 1, 0))
        side = h.to_3x3() @ Vector((1, 0, 0))
        face = h @ Vector((0, 0.05, 0.13))
        return look(face + fwd * 1.05 - side * 0.25 + Vector((0, 0, 0.02)), face + Vector((0, 0, -0.01)), 85)
    raise ValueError(cid)
