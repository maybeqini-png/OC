"""v4 acts 1-2 (序 / 破, global frames 0-1079): XIYIN form A -> B, MUTE, axe, lantern, bead, cameras.

Positions follow v4_plan.md (act 1-2 layout).  Hero poses are authored in 1.60 m pose units (rig scales them by HERO.k).
MUTE is drawn on 3s (timeline.ENEMY_BEATS) except its one fast backhand (B07) and the final swing (B16-B17).
"""
import math
import os
from mathutils import Matrix, Vector

import timeline as T
import common as C
import anim
import xiyin
import axe_v4
from rig import HERO, ENEMY, solve, scab_matrix, GRIP_R, frame_from, sole_lift
from anim import hp, hand_pose, ep, hero_base, enemy_base, track, mix, ease, lerpv, walk_pose, solve_enemy

V = Vector
HIDE = Matrix.Diagonal((0, 0, 0, 1))
SUN_DIR = V((0.857, -0.515, 0.0))          # from the scene towards the sun (horizontal)

# ----------------------------------------------------------------------------- positions (v4_plan.md)
M_SEAT = V((0.0, 4.25, 0.0))
M_STAND = V((0.0, 4.4, 0.0))
M_B16 = V((0.0, 1.2, 0.0))
H_A06 = V((0.25, 2.15, 0.0))
H_B05 = V((-1.2, 4.6, 0.0))
PILLAR = V((-2.5, 6.5, 0.0))
PRONE_DIR = (H_B05 - PILLAR).normalized()              # she slid down the pillar and toppled forward (head towards MUTE)
PRONE_BASE = PILLAR + PRONE_DIR * 0.44                   # feet just clear of the pillar
H_PRONE = PRONE_BASE + PRONE_DIR * 0.89                  # her chest on the slab = where the axe bites in B12
M_STRIKE = H_PRONE + PRONE_DIR * 1.6                     # MUTE stands over her (B10-B14)
H_DODGE = V((0.9, 3.4, 0.0))
H_B16 = V((0.3, -0.9, 0.0))
LANTERN = V((2.0, 3.2, 0.0))
B01_STEP, B01_H, B01_R = 0.72, 1.50, 0.80                # B01: MUTE steps in so the edge passes 5-15 cm from her nose
B07_HAND, B07_DIR = (0.92, -0.30, 1.18), (0.7, -0.6, 0.3)  # B07: backhand end (MUTE base frame)
PILLAR_GAP = 0.41                                        # B08: her back meets the pillar surface

# ----------------------------------------------------------------------------- hero poses (form A unless noted)
SLEEVES_IN = dict(lh_on_scab=0, lh_on_hilt=0, rh_on_hilt=0, rh=(0.06, 0.20, 0.93), rh_dir=(-0.9, 0.35, 0.05), rh_up=(0, 0, 1),
                  lh=(-0.06, 0.20, 0.93), lh_dir=(0.9, 0.35, 0.05), lh_up=(0, 0, 1), r_pole=(0.6, -0.4, -0.6), l_pole=(-0.6, -0.4, -0.6))
STAND_A = hp(pel=(0, 0, 0.82), spine=(-2, 0, 0), head=(-6, 0, 0), **SLEEVES_IN)
TILT_A = dict(STAND_A, head=(-6, 14, 0))      # de-AI pass: A07 tilts (roll) - the head does not turn
LEAN_A = dict(STAND_A, pel=(0, -0.16, 0.78), spine=(20, 0, 0), head=(12, 0, 0), lf=(-0.12, 0.10, 0, 8), rf=(0.12, -0.22, 0, -8))
CLUB_HOLD = hand_pose(pel=(0, 0, 0.80), spine=(-6, 0, 0), head=(-4, 0, 0), lh_on_hilt=0, lh=(-0.25, 0.05, 0.80), lh_dir=(0, 0.5, -0.86),
                      rh=(0.24, 0.30, 0.95), rh_dir=(0.1, 0.6, 0.79), rh_up=(0, -1, 0), lf=(-0.14, -0.10, 0, 15), rf=(0.14, 0.20, 0, -8))
CROUCH_A = hand_pose(pel=(0, -0.05, 0.50), spine=(-32, 0, 0), head=(26, 0, 0), lf=(-0.20, -0.25, 0, 20), rf=(0.16, 0.30, 0, -6),
                     lh_on_hilt=0, lh=(-0.30, 0.10, 0.62), lh_dir=(0, 0.3, -0.95), rh=(0.25, 0.30, 0.75), rh_dir=(0.2, 0.9, 0.2), rh_up=(0, 0, 1))
LOOKBACK = dict(CLUB_HOLD, head=(-4, 0, 75), spine=(-4, 0, 25))
HIT_A = hand_pose(pel=(0, -0.05, 0.75), pel_rot=(0, 0, 25), spine=(-35, 10, 30), head=(-20, 0, 20), lh_on_hilt=0,
                  lh=(-0.35, -0.20, 0.95), lh_dir=(-0.6, -0.5, 0.3), rh=(0.40, 0.10, 0.95), rh_dir=(0.6, 0.4, 0.4), rh_up=(0, 0, 1),
                  lf=(-0.10, 0.15, 0.25, 0), rf=(0.12, -0.20, 0.30, 0))
SLUMP = hand_pose(pel=(0, -0.05, 0.22), spine=(18, 0, 0), head=(-30, 0, 12), lf=(-0.16, 0.55, 0, 0), rf=(0.18, 0.48, 0.0, -10),
                  lh_on_hilt=0, lh=(-0.30, 0.15, 0.10), lh_dir=(0, 0.6, -0.8), rh=(0.28, 0.20, 0.10), rh_dir=(0.2, 0.8, -0.12), rh_up=(0, 0, 1))
# v4.2 (main window): the club rests with its kojiri on the ground (was 31 deg down, 0.31 m into the slab)
# PRONE is authored in the body frame and used with pitch = -82 (face down): body +z -> world forward, body -y -> world up
PRONE = hand_pose(pel=(0, 0, 0.82), spine=(10, 0, 0), head=(50, 0, 0), lf=(-0.12, 0.0, 0.0, 0), rf=(0.12, 0.0, 0.0, 0),
                  lf_pitch=-75, rf_pitch=-75, lh_on_hilt=0, lh=(-0.25, 0.07, 1.0), lh_dir=(-0.29, 0.13, 0.95), lh_up=(0, -0.99, 0.14),
                  rh=(0.25, 0.07, 1.0), rh_dir=(0.97, 0.0, 0.22), rh_up=(0, -0.99, 0.14), r_pole=(0.9, 0.3, 0.0), l_pole=(-0.9, 0.3, 0.0))   # sword lies flat to her right (clears the forearm)
KNEEL_A = hand_pose(pel=(0, -0.02, 0.52), spine=(-12, 0, 0), head=(-8, 0, 0), lf=(-0.15, -0.38, 0.10, 0), rf=(0.15, 0.30, 0, -6),
                    lf_pitch=-60, lh_on_hilt=0, lh=(-0.22, 0.12, 0.62), lh_dir=(0, 0.5, -0.85), rh=(0.26, 0.32, 0.70), rh_dir=(0.1, 0.9, 0.3), rh_up=(0, 0, 1))
STAND_B = hp(pel=(0, 0, 0.82), spine=(-4, 0, 0), head=(-2, 0, 0), rh=(0.24, 0.10, 0.80), rh_dir=(0, 0.3, -0.95), rh_up=(1, 0, 0))
TIE_HOLD = dict(STAND_B, lh_on_scab=0, lh=(-0.10, 0.25, 1.25), lh_dir=(0.3, 0.6, 0.7), lh_up=(0, 0, 1), rh=(0.12, 0.25, 1.15),
                rh_dir=(-0.3, 0.6, 0.6), rh_up=(0, 0, 1), head=(10, 0, 0), r_pole=(0.7, -0.3, -0.5), l_pole=(-0.7, -0.3, -0.5))
TIE_WRAP = dict(TIE_HOLD, lh=(-0.20, -0.10, 1.30), lh_dir=(-0.2, -0.6, 0.7), rh=(0.22, -0.12, 1.05), rh_dir=(0.3, -0.7, 0.2), head=(4, 0, -10))
TIE_PULL = dict(TIE_HOLD, lh=(-0.25, 0.10, 1.00), lh_dir=(-0.6, 0.2, -0.3), rh=(0.25, 0.10, 1.00), rh_dir=(0.6, 0.2, -0.3), head=(-6, 0, 0))
LUNGE_B = hand_pose(pel=(0, 0.20, 0.62), spine=(-30, 0, -10), head=(14, 0, 8), lf=(-0.16, -0.40, 0, 25), rf=(0.14, 0.45, 0, -6),
                    lh_on_hilt=0, lh=(-0.35, -0.10, 0.85), lh_dir=(-0.5, -0.5, 0.2), rh=(0.10, 0.62, 1.20), rh_dir=(0, 0.75, 0.66), rh_up=(0, 0, 1))
DASH_BACK = hand_pose(pel=(0, -0.10, 0.62), spine=(-28, 0, 0), head=(22, 0, 0), lf=(-0.15, 0.25, 0.10, 10), rf=(0.15, -0.30, 0.0, -10),
                      lh_on_hilt=0, lh=(-0.30, 0.0, 0.75), lh_dir=(0, 0.3, -0.9), rh=(0.28, 0.25, 0.85), rh_dir=(0.1, 0.8, 0.4), rh_up=(0, 0, 1))

FORM_A = dict(sleeve=0.0, tasuki=0.0, beads=9.0, eye_open=0.0)
TAIL_FREEZE = [(448, 458), (462, 472), (508, 518), (1029, 1040)]   # before the wrist / knee / helmet / haft contacts


def hb(p, pos, yaw):
    return hero_base(p, pos, yaw)


def yaw_to(src, dst):
    return math.degrees(math.atan2(-(dst.x - src.x), (dst.y - src.y)))


def walk_a(g, start_g, start, yaw, steps, step_len=0.40, half=12.0):
    p = walk_pose(g, start_g, start, yaw, steps, step_len, half)
    q = dict(p)
    q.update(SLEEVES_IN)
    q["head"] = (-6, 0, 0)
    return q


# ----------------------------------------------------------------------------- MUTE poses (pose units = metres)
def axe_hand(rh, d, up=(0, 0, 1), **kw):
    return dict(rh=rh, rh_dir=d, rh_up=up, **kw)


E_SEATED = ep(pel=(0, -0.62, 0.62), spine=(10, 0, 0), head=(14, 0, 0), lf=(-0.32, 0.25, 0, 6), rf=(0.32, 0.25, 0, -6),
              lh=(-0.42, 0.30, 0.82), lh_dir=(0, 1, -0.2), autoground=0, **axe_hand((0.55, 0.28, 0.80), (0.05, 0.1, 1)))
E_STAND = ep(pel=(0, 0, 1.24), spine=(-4, 0, 0), head=(0, 0, 0), lf=(-0.30, 0, 0, 6), rf=(0.30, 0, 0, -6),
             lh=(-0.52, 0.10, 1.02), lh_dir=(0, 0.2, -1), **axe_hand((0.58, 0.20, 1.00), (0.05, 0.15, 1)))
E_STAND_HEAD = dict(E_STAND, head=(-8, 0, 0))


def e_sweep(angle_deg, h=1.30, r=0.95):
    """Horizontal sweep: hand on a circle of radius r, haft radial (axe head outwards) at height h; angle in MUTE's base frame
    (0 = its right / +x local, 90 = straight ahead, 180 = its left). A longer r leans the pelvis into the swing."""
    a = math.radians(angle_deg)
    d = (math.cos(a), math.sin(a), -0.02)
    return ep(pel=(0, 0.05 + 0.6 * (r - 0.95), 1.18 - 0.3 * (r - 0.95)), spine=(-8, 0, -(angle_deg - 90) * 0.45), head=(0, 0, -(angle_deg - 90) * 0.25),
              lf=(-0.32, 0.25, 0, 10), rf=(0.34, -0.20, 0, -10), lh=(-0.45, 0.20, 1.10), lh_dir=(0, 0.5, -0.8),
              r_pole=(0.6, -0.5, -0.4), **axe_hand((math.cos(a) * r, math.sin(a) * r, h), d, (0, 0, 1)))


E_RAISE = ep(pel=(0, 0, 1.22), spine=(10, 0, 0), head=(-10, 0, 0), lf=(-0.32, 0.1, 0, 6), rf=(0.32, -0.1, 0, -6),
             lh=(-0.25, 0.10, 2.05), lh_dir=(0.3, -0.5, 0.8), **axe_hand((0.20, 0.0, 2.15), (0.0, -0.6, 0.8), (0, 1, 0)))
E_CHOP = ep(pel=(0, 0.15, 1.05), spine=(-28, 0, 0), head=(18, 0, 0), lf=(-0.32, 0.30, 0, 6), rf=(0.32, -0.25, 0, -6),
            lh=(-0.12, 0.70, 0.95), lh_dir=(0.1, 0.8, -0.6),
            **axe_hand((0.05, 0.85, 0.95), (-0.05, 0.62, -0.78), (0, 1, 0)))
# B07 backhand: she is behind its right shoulder -> wind up across the body to the left-front, whip out to the right-back
E_BACK_WIND = ep(pel=(0, 0, 1.20), spine=(-6, 0, 35), head=(0, 0, 25), lf=(-0.30, 0.10, 0, 6), rf=(0.32, -0.10, 0, -6),
                 lh=(-0.55, 0.20, 1.05), lh_dir=(0, 0.5, -0.8), **axe_hand((-0.45, 0.55, 1.35), (-0.5, 0.7, 0.4), (0, 0, 1)))
E_BACK_END = ep(pel=(0, -0.05, 1.18), spine=(-4, 0, -55), head=(0, 0, -60), lf=(-0.32, 0.05, 0, 6), rf=(0.30, -0.10, 0, -6),
                lh=(-0.30, 0.35, 1.05), lh_dir=(0.2, 0.6, -0.6), **axe_hand(B07_HAND, B07_DIR, (0, 0, 1)))
E_RAISE_HIGH = dict(E_RAISE, head=(-24, 0, 0))
E_STRIKE = ep(pel=(0, 0.25, 0.95), spine=(-35, 0, 0), head=(20, 0, 0), lf=(-0.34, 0.45, 0, 6), rf=(0.32, -0.30, 0, -6),
              lh=(-0.10, 0.95, 0.75), lh_dir=(0, 0.6, -0.8), **axe_hand((0.0, 1.05, 0.70), (0.0, 0.55, -0.83), (0, 1, 0)))
E_FULL_WIND = ep(pel=(0, -0.05, 1.20), spine=(-4, 0, 45), head=(0, 0, 20), lf=(-0.34, 0.25, 0, 10), rf=(0.30, -0.25, 0, -10),
                 lh=(0.15, -0.35, 1.55), lh_dir=(0.6, -0.6, 0.5), **axe_hand((0.45, -0.45, 1.70), (0.6, -0.5, 0.6), (0, 0, 1)))
E_OFFBAL = ep(pel=(0, -0.20, 1.10), spine=(14, 0, -10), head=(20, 0, 0), lf=(-0.34, 0.35, 0.10, 10), rf=(0.30, -0.35, 0, -10),
              lh=(-0.70, 0.10, 1.50), lh_dir=(-0.6, 0, 0.8), rh=(0.70, 0.10, 1.55), rh_dir=(0.6, 0, 0.8), rh_up=(0, 0, 1), autoground=0)


def eb(p, pos, yaw=180.0):
    return enemy_base(p, pos, yaw)


# ----------------------------------------------------------------------------- hero track (global frame g, already sampled)
def hero_pose_g(g):
    """-> (pose, sword spec, scabbard mode 'waist'|'club')"""
    north = 0.0
    if g < 72:                                      # A01: she is not in frame yet (walking up the outer steps)
        p = walk_a(g, -40, V((0.1, -19.2, -0.95)), north, 4)
        return form(p, g), ("sheath", 0.0), "waist"
    if g < 108:                                     # A02: last stone step, boot lands at 84, stops
        a = walk_a(72, 60, V((0.1, -17.2, -0.16)), north, 2)
        b = hb(STAND_A, V((0.1, -16.25, 0.0)), north)
        p = track([(72, a, "io"), (84, b, "out"), (107, b, "io")], g)
        return form(p, g), ("sheath", 0.0), "waist"
    if g < 168:                                     # A03: walks up the sando, hands in the sleeves
        p = walk_a(g, 106, V((0.1, -16.0, 0.0)), north, 5, 0.42)
        return form(p, g), ("sheath", 0.0), "waist"
    if g < 228:                                     # A04: stops, half-closed eyes, smile, one ear turns forward
        p = hb(STAND_A, V((0.1, -13.5, 0.0)), north)
        p["ear_r"] = 40.0 * ease((g - 183) / 6.0)
        if g >= 186:                                # E1: the gaze rises (chin up) only after the slow blink (171-182)
            p["head"] = (-1, 0, 0)
        return form(p, g), ("sheath", 0.0), "waist"
    if g < 300:                                     # A06: (card ellipsis) she stands before MUTE
        p = hb(STAND_A, H_A06, north)
        p["ear_l"] = p["ear_r"] = -15.0 * ease((g - 240) / 30.0)
        return form(p, g), ("sheath", 0.0), "waist"
    if g < 360:                                     # A07: head tilt, ears up towards it, tail stops
        p = track([(300, hb(STAND_A, H_A06, north), "io"), (312, hb(TILT_A, H_A06, north), "io")], g)
        p["ear_l"] = p["ear_r"] = 35.0 * ease((g - 315) / 6.0)
        p["tail_amp"] = 12.0 * (1 - ease((g - 333) / 6.0))
        return form(p, g), ("sheath", 0.0), "waist"
    if g < 396:                                     # B01: leans back half a step as the axe passes (closest 378)
        p = track([(360, hb(STAND_A, H_A06, north), "io"), (372, hb(STAND_A, H_A06, north), "io"),
                   (377, hb(LEAN_A, H_A06, north), "out"), (388, hb(LEAN_A, H_A06, north), "io"), (395, hb(TILT_A, H_A06, north), "io")], g)
        p["ear_l"] = p["ear_r"] = -40.0 * ease((g - 369) / 3.0) * (1 - ease((g - 386) / 6.0))
        return form(p, g), ("sheath", 0.0), "waist"
    if g < 444:                                     # B02: glance at the lantern, back, smile
        p = hb(dict(TILT_A, head=(-6, 0, -45 if 405 <= g < 423 else 10)), H_A06, north)     # blinks 396-404, 414-422
        if V5 and g >= 438:                         # v5: the shoulders drop - the cut into B03 is on this move
            p["spine"] = (p["spine"][0] - 8, p["spine"][1], p["spine"][2])
            p["head"] = (p["head"][0] + 6, p["head"][1], p["head"][2])
        return form(p, g), ("sheath", 0.0), "waist"
    if g < 492:                                     # B03: sheathed sword as a club - wrist (456), knee (470)
        if V5:
            return club_fixed("B03", g, form(v5_hero(g), g)), ("hand",), "club"
        p = b03(g)
        if g in B03_FOOT:                           # v4.2 (contact scan): mid-arc the left foot clipped a stone block corner
            key, off = B03_FOOT[g]
            M = anim.base_matrix(p)
            w = M @ (V(p[key][:3]) * HERO.k) + V(off)
            loc = M.inverted() @ w
            p[key] = (loc.x / HERO.k, loc.y / HERO.k, loc.z / HERO.k) + tuple(p[key][3:])
        return club_fixed("B03", g, form(p, g)), ("hand",), "club"
    if g < 540:                                     # B04: runs up the haft, kojiri on the helmet (510, held 4 frames), flips over
        if V5 and g <= 500:                         # v5: the dodge under the 498 chop and the run-in
            return club_fixed("B04", g, form(v5_hero(g), g)), ("hand",), "club"
        if V5 and g >= 535:                         # v5: landing absorbed, slides on
            return club_fixed("B05", g, form(v5_hero(g), g)), ("hand",), "club"
        p = b04(g)
        if g < 510:
            return club_fixed("B04", g, form(p, g)), ("hand",), "club"
        if 514 <= g < 522:
            return club_fixed("B04F", g, form(p, g)), ("hand",), "club"
        return form(p, g), ("hand",), "club"
    if g < 600:                                     # B05-B06: lands with her back to it, looks back, tail flick
        if V5 and g < 576:
            return club_fixed("B05", g, form(v5_hero(g), g)), ("hand",), "club"
        y = yaw_to(M_STAND, H_B05) + 180.0
        p = track([(540, hb(CROUCH_A, H_B05, y), "io"), (552, hb(CLUB_HOLD, H_B05, y), "io"), (558, hb(LOOKBACK, H_B05, y), "io")], g)
        if B05_RH_DIR is not None:
            p["rh_dir"] = B05_RH_DIR                # v4.2: the club points off MUTE (it lay in its forearm / axe 534-599)
        p["tail_amp"] = 35.0 if 561 <= g < 570 else 8.0
        p["tail_ph"] = 1.6 if 561 <= g < 564 else (-1.4 if 564 <= g < 570 else 0.0)
        return form(p, g), ("hand",), "club"
    if g < 624:                                     # B07: the backhand hits her (606)
        y = yaw_to(M_STAND, H_B05) + 180.0
        p = track([(600, hb(LOOKBACK, H_B05, y), "io"), (606, hb(LOOKBACK, H_B05, y), "io"), (608, hb(HIT_A, H_B05, y), "out")], g)
        if g >= 606:
            # v4.2 (contact scan): the axe went 27 mm through her head on the hit (606-607). The two impact frames now
            # hold one pose (607's, eased 5 cm up and back off the blade): the haft meets her head (<= 5 mm) and holds
            # for the two impact frames; the flight goes on from 608 as before
            p = fly(607 if g == 606 else g, y)
            if g in B07_PUSH:
                p["base"] = tuple(V(p["base"]) + V(B07_PUSH[g]))
        if 603 <= g < 606:                          # E3: ears snap up and forward 3 frames before the blow lands (ears lead)
            p["ear_l"] = p["ear_r"] = -18.0
            p["ear_flat"] = -0.2
        return form(p, g), ("hand",), "club"
    if g < 720:                                     # B08-B09: into the pillar (632), slides down, slumps
        y = yaw_to(M_STAND, H_B05) + 180.0
        if g < 632:
            p = fly(g, y)
        else:
            p = track([(632, slump_pose(0.0), "io"), (647, slump_pose(1.0), "in"), (660, slump_pose(1.0), "io")], g)
            p["tail_floor"] = 1                     # v4.2: the sageo cord keeps off the tail's floor path
        return form(p, g), ("hand",), "club"
    if g < 816:                                     # B10-B11: prone, ears flat; one ear twitches (801)
        p = hb(PRONE, PRONE_BASE, yaw_to(PRONE_BASE, H_PRONE))
        p["pitch"] = -82.0
        p["ear_l"] = 25.0 if 801 <= g < 807 else 0.0
        return form(p, g), ("hand",), "club"
    if g < 852:                                     # B12: already gone - half-kneeling at the frame edge
        y = yaw_to(H_DODGE, H_PRONE)
        p = track([(816, hb(CROUCH_A, H_DODGE + V((0.5, -0.4, 0)), y), "out"), (828, hb(KNEEL_A, H_DODGE, y), "io")], g)
        return form(p, g), ("hand",), "club"
    if g < 948:                                     # B13: the cord becomes a tasuki, sleeves tied up (on 3s, hold 900-911)
        y = yaw_to(H_DODGE, M_STRIKE)
        base = hb(STAND_B, H_DODGE, y)
        p = track([(852, hb(KNEEL_A, H_DODGE, y), "io"), (864, hb(TIE_HOLD, H_DODGE, y), "io"), (900, hb(TIE_WRAP, H_DODGE, y), "io"),
                   (924, hb(TIE_PULL, H_DODGE, y), "io"), (942, base, "io")], g)
        p["head"] = head_track(B13_HEAD, g)         # de-AI pass: blink first (852, 870, 912), then the head turns
        return form(p, g), ("sheath", 0.0), "waist"
    if g < 1008:                                    # B14-B15: eyes open fully (963)
        y = yaw_to(H_DODGE, M_STRIKE)
        return form(hb(STAND_B, H_DODGE, y), g), ("sheath", 0.0), "waist"
    if g < 1056:                                    # B16: steps in, kojiri on the thinnest point of the haft (1038)
        p = b16(g)
        if g >= (1021 if V5 else 1029):             # ears lead the body (v5: the hand closes at 1024)
            p["ear_l"] = p["ear_r"] = -22.0
        return form(p, g), ("hand",), "club"
    # B17: dashes back to the C01 start
    p0 = b16(1055)
    p1, sw1 = anim.hero_pose(0)
    q = track([(1056, p0, "io"), (1062, hb(DASH_BACK, V(p0["base"]).lerp(V(p1["base"]), 0.4), p1["yaw"]), "io"), (1079, p1, "io")], g)
    return form(q, g), ("hand",), "club"


# ------------------------------------------------------------------ de-AI pass: eyelids and acting blinks (design doc v2 3.1 / 3.2)
# Every blink comes right before a gaze shift or a head turn (A04 slow blink -> gaze up 186; A07 -> side glance 336;
# B02 -> glance 405 and back 423; B05 -> side glance 552 / look back 555; B13 -> head up 861, turn 879, turn 921).
# No blinks in B01 (E0, no blink), B07-B12 (E4) and from B14 on (E6 / E7). (first drawing, beat, kind)
BLINKS12 = [(171, 3, "slow"), (327, 3, "norm"), (396, 3, "norm"), (414, 3, "norm"), (540, 1, "norm"), (547, 1, "norm"),   # v5: B05 blinks before each turn
            (852, 3, "norm"), (870, 3, "norm"), (912, 3, "norm")]
B13_HEAD = [(852, KNEEL_A["head"]), (861, KNEEL_A["head"]), (867, TIE_HOLD["head"]), (879, TIE_HOLD["head"]),
            (897, TIE_WRAP["head"]), (921, TIE_WRAP["head"]), (930, TIE_PULL["head"]), (942, STAND_B["head"])]


def head_track(keys, g):
    """Head angles (deg) eased between (frame, (x, y, z)) keys."""
    if g <= keys[0][0]:
        return tuple(keys[0][1])
    for (f0, a), (f1, b) in zip(keys, keys[1:]):
        if g <= f1:
            k = ease((g - f0) / float(f1 - f0), "io")
            return tuple(x + (y - x) * k for x, y in zip(a, b))
    return tuple(keys[-1][1])


def lid_level(g):
    """Expression ladder on the lids: E0 to B06, E4 squeeze at the blow (B07) then half open (B08-B12),
    E5 half-closed (B13), B14 lids rise 951-963 to fully open (E6); never fully open before B14."""
    if g < 606:
        base = xiyin.LID_E0
    elif g < 624:
        base = xiyin.LID_CLOSED                     # E4: squeezed shut by the blow
    elif g < 852:
        base = xiyin.LID_E4
    elif g < 951:
        base = xiyin.LID_E0                         # E5: still half-closed
    else:
        base = xiyin.LID_E0 + (xiyin.LID_OPEN - xiyin.LID_E0) * ease((g - 951) / 12.0)
    return xiyin.blink_level(base, xiyin.blink_at(g, BLINKS12))


def form(p, g):
    """Form A -> B (B13), bead count, eyes, tail phase on the grid."""
    p = dict(p)
    p.update(FORM_A)
    if g >= 852:
        t = ease((g - 864) / (936.0 - 864.0))
        p["tasuki"] = t
        p["sleeve"] = ease((g - 900) / 36.0)
    p["beads"] = 9.0 if g < T.BEAD_BREAK else 8.0
    p["blink"] = lid_level(g)
    # v4.1 ika-mimi: ears pressed flat to the sides from the blow (B07) to B12; they rise again slowly in B13 (E5)
    if 606 <= g < 852:
        p["ear_ika"] = 1.0
    elif 852 <= g < 912:
        p["ear_ika"] = 1.0 - ease((g - 852) / 60.0)
    # the tail tip freezes before each of her strikes (tension), then moves again
    for w0, w1 in TAIL_FREEZE:
        if w0 <= g < w1:
            p["tail_ph"] = p.get("tail_ph", 0.0) - (g - w0) * 0.06
            p["tail_amp"] = min(p.get("tail_amp", 10.0), 6.0)
    p.setdefault("tail_ph", 0.0)
    p["tail_ph"] = p.get("tail_ph", 0.0) + g * 0.06
    p["hair_wind"] = 0.6 if g >= 360 else 0.25
    return p


# ----------------------------------------------------------------------------- MUTE track
# v4.2 (main window, option B): in B03 MUTE no longer just raises the axe - it lifts it to its right shoulder (not over
# the helmet: the old overhead raise put the hands and axe through it) and chops; at 456 its right
# wrist comes down in front of it (seen from the B03 camera, south) and her kojiri cuts it (kote); the wrist is knocked
# out to its right, the axe off its line, and it is back on the old raise by 474 (E_RAISE at 480, B04 unchanged).
# Arms and axe only (pelvis / legs as before: the knee tap at 470 is unchanged). MUTE is on 3s here: 444-456 has only 4
# drawings before the hit (B02 is not touched); 6 after it.
B03_CHOP = (444, 474)
B03_CHOP_ARMS = [
    (450, dict(lh=(0.22, 0.05, 1.55), lh_dir=(0.3, -0.3, 0.9), **axe_hand((0.45, -0.05, 1.80), (0.15, -0.45, 0.88), (0, 1, 0)))),
    (456, dict(lh=(0.02, 0.55, 1.42), lh_dir=(0.1, 0.6, 0.8), **axe_hand((0.14, 0.52, 1.55), (0.0, 0.45, 0.89), (0, 1, 0)))),
    (462, dict(lh=(0.05, 0.48, 1.30), lh_dir=(0.4, 0.5, 0.75), **axe_hand((0.50, 0.50, 1.32), (0.70, 0.30, 0.65), (0, 1, 0)))),
]


def enemy_pose_g(g):
    """-> (pose, axe mode 'hand'|'embed'|'flight'|'gone')"""
    face_s = 180.0
    if g < 228:
        return eb(E_SEATED, M_SEAT, face_s), "hand"
    if g < 300:                                     # A06: stands up slowly
        p = track([(228, eb(E_SEATED, M_SEAT, face_s), "io"), (288, eb(E_STAND, M_STAND, face_s), "io")], g)
        return p, "hand"
    if g < 360:
        return eb(E_STAND, M_STAND, face_s), "hand"
    if g < 396:                                     # B01: steps in with the first sweep (right -> left): edge past her nose at 378,
        ang = track_scalar([(360, -25.0), (372, -20.0), (378, 96.0), (381, 162.0), (387, 190.0), (395, 195.0)], g)   # lantern at 381
        stp = track_scalar([(360, 0.0), (372, 0.0), (378, B01_STEP), (395, B01_STEP)], g)
        p = eb(e_sweep(ang, B01_H, B01_R), M_STAND + V((0, -stp, 0)), face_s)
        if V5:      # weight back before the sweep (360-377), carried on by the axe after it (382-395)
            wb = track_scalar([(360, 0.0), (372, 1.0), (377, 1.0), (378, 0.0)], g)
            co = track_scalar([(380, 0.0), (386, 1.0), (395, 0.6)], g)
            p = _e(p, pel=(0, -0.06 * wb, -0.02 * wb), spine=(6 * wb, 0, 10 * co))
        return p, "hand"
    if g < 444:                                     # B02: steps back (slowly, on 3s)
        stp = track_scalar([(396, B01_STEP), (432, 0.0)], g)
        return eb(e_sweep(195.0, B01_H, B01_R), M_STAND + V((0, -stp, 0)), face_s), "hand"
    if g < 492:                                     # B03: raises the axe for a chop
        if V5:
            return v5_enemy(g), "hand"
        orig = [(444, eb(e_sweep(195.0, B01_H, B01_R), M_STAND, face_s), "io"), (480, eb(E_RAISE, M_STAND, face_s), "io")]
        if B03_CHOP[0] < g < B03_CHOP[1]:            # v4.2 (main window, option B): the kojiri cuts the wrist mid-chop
            keys = [(B03_CHOP[0], track(orig, B03_CHOP[0]), "io")]
            for h, arms in B03_CHOP_ARMS:
                keys.append((h, dict(track(orig, h), **arms), "io"))
            keys.append((B03_CHOP[1], track(orig, B03_CHOP[1]), "io"))
            return track(keys, g), "hand"
        return track(orig, g), "hand"
    if g < 540:                                     # B04: chop lands at 498, held while she runs up the haft
        if V5 and g < 498:
            return v5_enemy(g), "hand"
        p = track([(492, eb(E_RAISE, M_STAND, face_s), "in"), (498, eb(E_CHOP, M_STAND, face_s), "out"), (528, eb(E_CHOP, M_STAND, face_s), "io"),
                   (539, eb(E_STAND_HEAD, M_STAND, face_s), "io")], g)
        return v5_nod(g, p), "hand"
    if g < 600:                                     # B05-B06: the helmet turns slowly towards her
        p = eb(E_STAND, M_STAND, face_s)
        p["head"] = (0, 0, -min(1.0, (g - 576) / 21.0) * 70.0) if g >= 576 else (0, 0, 0)
        return v5_nod(g, p), "hand"
    if g < 624:                                     # B07: the one fast move, 6 frames on 1s
        p = track([(600, eb(E_BACK_WIND, M_STAND, face_s), "io"), (606, eb(E_BACK_END, M_STAND, face_s), "out")], g)
        return p, "hand"
    if g < 720:
        return eb(E_BACK_END if g < 650 else E_STAND, M_STAND, face_s), "hand"
    if g < 816:                                     # B10: walks in against the sunset, raises the axe
        tgt = M_STRIKE
        yaw = yaw_to(tgt, H_PRONE)
        pos = M_STAND.lerp(tgt, ease((g - 720) / 50.0))
        p = track([(720, eb(E_STAND, pos, yaw), "io"), (774, eb(E_RAISE_HIGH, pos, yaw), "io")], g)
        p["base"] = tuple(pos)
        return p, "hand"
    if g < 852:                                     # B12: strike into the slab (822)
        tgt = M_STRIKE
        yaw = yaw_to(tgt, H_PRONE)
        p = track([(816, eb(E_RAISE_HIGH, tgt, yaw), "in"), (822, eb(E_STRIKE, tgt, yaw), "out")], g)
        return p, ("embed" if g >= 822 else "hand")
    if g < 1008:                                    # B13-B14: pulls the axe out, turns to her
        tgt = M_STRIKE
        yaw0, yaw1 = yaw_to(tgt, H_PRONE), yaw_to(tgt, H_DODGE)
        p = track([(852, eb(E_STRIKE, tgt, yaw0), "io"), (900, eb(E_STAND, tgt, yaw0), "io"), (948, eb(E_STAND, tgt, yaw1), "io")], g)
        return p, ("embed" if g < 870 else "hand")
    if g < 1038:                                    # B16: full swing (on 2s then 1s)
        w0 = _e(eb(E_FULL_WIND, M_B16, face_s), spine=(-4, 0, -12)) if V5 else eb(E_FULL_WIND, M_B16, face_s)   # v5: still winding
        p = track([(1008, w0, "io"), (1030, eb(E_FULL_WIND, M_B16, face_s), "io"),
                   (1038, eb(e_sweep(72.0, 1.25), M_B16, face_s), "in")], g)
        return p, "hand"
    if g < 1080:                                    # B16-B17: the axe is gone, it loses its balance -> C01 start pose
        e0 = anim.enemy_pose(0)
        p = track([(1038, eb(e_sweep(80.0, 1.25), M_B16, face_s), "out"), (1050, eb(E_OFFBAL, M_B16.lerp(V(e0["base"]), 0.4), face_s), "io"),
                   (1079, e0, "io")], g)
        return p, "flight"
    return anim.enemy_pose(0), "flight"


def track_scalar(keys, g):
    if g <= keys[0][0]:
        return keys[0][1]
    for (f0, v0), (f1, v1) in zip(keys, keys[1:]):
        if f0 <= g <= f1:
            return v0 + (v1 - v0) * ease((g - f0) / float(f1 - f0))
    return keys[-1][1]


# ----------------------------------------------------------------------------- choreography helpers
_ESEG = {}


def eseg(g):
    sg = T.enemy_sample_frame(g)
    if sg not in _ESEG:
        p, mode = enemy_pose_g(sg)
        _ESEG[sg] = solve_enemy(p)
    return _ESEG[sg][1]


def club_strike(target, base_pos, yaw, frame_pose, reach=0.48, base_z=None):
    """Hand target so that the sheathed sword (grip at GRIP_R) passes through `target` with its scabbard `reach` m from the tsuba.
    base_z: airborne base height (set before solving, so the hand target is computed in the elevated body frame)."""
    p = hb(frame_pose, base_pos, yaw)
    if base_z is not None:
        p["base"] = (base_pos.x, base_pos.y, base_z)
    B = anim.base_matrix(p)
    sh = B @ (V((0.18, 0.0, 1.30)) * HERO.k)
    d = (target - sh).normalized()
    hand_w = target - d * (reach - GRIP_R)
    inv = B.inverted()
    p["rh"] = tuple((inv @ hand_w) / HERO.k)
    p["rh_dir"] = tuple(B.to_3x3().inverted() @ d)
    p["rh_up"] = (0, 0, 1)
    return p


_EGEO = {}


def enemy_surface(part, g, centre_local, from_w, gap=0.002):
    """v4.2: the point where a line from `from_w` to a point inside MUTE's `part` (part space) meets that part's mesh,
    moved `gap` m back towards `from_w` - where a kojiri tap touches the surface instead of going in."""
    from mathutils.bvhtree import BVHTree
    import models
    if part not in _EGEO:
        d = models.enemy_defs()["enemy_" + part]
        vs, fs = [], []
        for pt in d:
            off = len(vs)
            vs += [V(v) for v in pt[0]]
            fs += [tuple(i + off for i in f) for f in pt[1]]
        _EGEO[part] = BVHTree.FromPolygons(vs, fs)
    M = _emats(g)[part]
    Mi = M.inverted()
    a, c = Mi @ from_w, V(centre_local)
    hit = _EGEO[part].ray_cast(a, (c - a).normalized(), (c - a).length + 0.5)
    if hit[0] is None:
        return M @ c
    w = M @ hit[0]
    return w + (from_w - w).normalized() * gap


# v4.2 (main window, contact scan): windows where the club is turned about her hand so it keeps off MUTE (club_fix.py);
# the taps listed touch only their target part
CLUB_WINDOWS = {"B03": (444, 492, lambda h: form(b03(h), h), {456: {"r_forearm"}, 470: {"r_shin", "r_thigh"}}),
                "B04": (492, 510, lambda h: form(b04(h), h), {}, True),   # (B04: the run ends in the tap pose at 510)
                "B04F": (514, 522, lambda h: form(b04(h), h), {})}         # v4.2: start of the flip, club off her forearm
_CLUB_TURN = {}
CLUB_REPORT = {}


def _emats(g):
    m = {k: v for k, v in eseg(g).items() if k != "sword" and v is not None}
    m["kuwagata"] = m["head"]
    for side in ("l", "r"):                       # (as char_state places them)
        m[f"plate_{side}"] = m["chest"] @ Matrix.Translation((0, 0.115 * ENEMY.s * ENEMY.t + 0.02, 0.28 * ENEMY.s))
    m["axe"] = axe_world(g)
    return m


def club_fixed(win, g, p):
    import club_fix
    if win not in _CLUB_TURN:
        a, b, fn, taps = CLUB_WINDOWS[win][:4]
        end_free = CLUB_WINDOWS[win][4] if len(CLUB_WINDOWS[win]) > 4 else False
        frames = sorted({T.sample_frame(h) for h in range(a, b)})
        _CLUB_TURN[win], CLUB_REPORT[win] = club_fix.solve_window(frames, fn, lambda h: _emats(h), taps, clear=0.003,
                                                                  max_ang=90, max_delta=20, end_free=end_free)
    sv = _CLUB_TURN[win].get(g)
    return club_fix.apply(p, sv) if sv else p


_TAP = {}
TAP_REPORT = {}
TAP_VIEW = {}
TAP_DEBUG = None                                    # a list: every tap candidate tried (diagnostics)
TAP_CHECK = {"r_forearm": ("r_forearm", "r_hand"), "r_shin": ("r_thigh", "r_shin"), "axe": ("axe",)}   # contacts12's parts


def tap_pose(part, g_tap, centre_local, pos0, frame_pose, ts=(1.0, 0.85, 0.7, 0.55), also=(), phis=range(-90, 91, 10), view=None):
    """Kojiri tap on MUTE's `part` at g_tap: club_strike with reach 0.78 at the part's surface (seen from her shoulder),
    her base turned about the target by the smallest angle (0, +-10 .. +-60 deg) for which the club touches only that
    part (in <= 5 mm, off <= 10 mm) and stays off every other MUTE part (>= 2 mm; the hand and the haft sit next to
    the wrist, the shin next to the knee). The point may also move up the forearm / thigh (t = 1 .. 0.55)."""
    import club_fix
    import contact_depth as CD
    import models
    HD_, ED_ = models.hero_defs(), models.enemy_defs()
    key = (part, g_tap)
    if key in _TAP:
        return dict(_TAP[key])
    em = _emats(g_tap)
    best = None
    cands = [(abs(phi) + 40 * abs(t - 1.0), phi, t) for phi in phis for t in ts]
    for _, phi, t in sorted(cands):
        cl = V(centre_local) * t
        c = _emats(g_tap)[part] @ cl
        off = Matrix.Rotation(math.radians(phi), 3, "Z") @ V((pos0.x - c.x, pos0.y - c.y, 0.0))
        pos = V((c.x + off.x, c.y + off.y, 0.0))
        if in_stairs(pos):                              # v4.2: never a stance on the haiden stairs
            continue
        for gap in (0.005, 0.015, 0.025, 0.035):
            sh = anim.base_matrix(hb(frame_pose, pos, yaw_to(pos, c))) @ (V((0.18, 0.0, 1.30)) * HERO.k)
            tgt = enemy_surface(part, g_tap, tuple(cl), sh, gap=gap)
            p = club_strike(tgt, pos, yaw_to(pos, c), frame_pose, reach=0.78)
            segs = solve(HERO, p, ("hand",))[0]
            dep = club_fix.club_depths(segs["sword"], em)
            allowed = {part, *also}
            tap = max([v for q, v in dep.items() if q in allowed] or [-9.0])
            other = max([v for q, v in dep.items() if q not in allowed] or [-9.0])
            # v4.2 (main window): touching by the acceptance measure (mesh overlap or <= 10 mm, the parts it checks),
            # <= 5 mm in, off every other MUTE part, and not through her own body
            if TAP_DEBUG is not None:
                TAP_DEBUG.append((g_tap, phi, t, gap, round(tap, 4), round(other, 4),
                                  round(club_fix.tap_gap(segs["sword"], TAP_CHECK.get(part, (part,)), em), 4), club_fix.self_clip(segs)))
            if other > -0.002:
                continue
            tg = club_fix.tap_gap(segs["sword"], TAP_CHECK.get(part, (part,)), em)
            if tg > 0.010 or tg <= 0.0:                 # v4.2: a near touch (0-10 mm), not into the part - the
                continue                                # sampled depth can miss a shallow overlap (the scan found 6.5 mm)
            tap = max(CD.depth("hero_scabbard", HD_["hero_scabbard"], segs["sword"], "enemy_" + q, ED_["enemy_" + q], em[q])
                      for q in TAP_CHECK.get(part, (part,)) if q in em)       # mesh depth, as scene_contacts measures it
            if tap <= 0.003 and not club_fix.self_clip(segs):     # 2 mm under the 5 mm limit (the scan samples finer)
                if view is not None:                    # v4.2 (main window): the contact is seen in the shot
                    hm = {"hero_" + k: m for k, m in segs.items() if k != "sword"}
                    hm.update({k: m for k, m in xiyin.extras(segs, p, segs["sword"], p.get("hair", 0.0)).items()
                               if k.startswith("hero_")})
                    vw = club_fix.tap_view(hm, segs["sword"], TAP_CHECK.get(part, (part,)), em,
                                           view[0](segs["pelvis"].translation), view[1])
                    if not (vw[0] and vw[1] >= view[2] and vw[2] >= 1):
                        continue
                    TAP_VIEW[key] = {"ray_unblocked": vw[0], "scabbard_px": vw[1], "part_px": vw[2], "contact_px": vw[3]}
                best = (p, (phi, t), gap, tap, other)
                break
        if best:
            break
    if best is None:
        c = _emats(g_tap)[part] @ V(centre_local)
        best = (club_strike(c, pos0, yaw_to(pos0, c), frame_pose), None, None, None, None)
    _TAP[key] = best[0]
    TAP_REPORT[key] = {"turn_deg": best[1], "gap_m": best[2], "tap_mm": round(1000 * best[3], 1) if best[3] is not None else None,
                       "other_mm": round(1000 * best[4], 1) if best[4] is not None else None}
    return dict(best[0])


STAIRS = (0.9, 4.5)          # build.SHRINE stairs_x, stairs_y0: the haiden's central stairs, |x| <= 0.9, y >= 4.5


def in_stairs(pos, margin=0.35):
    """v4.2 (contact scan): a stance whose body (~0.35 m round her base) would stand in the haiden's central stairs."""
    return abs(pos.x) < STAIRS[0] + margin and pos.y > STAIRS[1] - margin


def b03_arc(pos_w, pos_k, t):
    """v4.2: stances between the taps go round MUTE on an arc (angle interpolated about its pelvis, 0.15 m further out
    than the farther tap stance) - the taps now come from different sides of it."""
    c = eseg(462)["pelvis"].translation
    c = V((c.x, c.y, 0.0))
    a, b = V((pos_w.x - c.x, pos_w.y - c.y, 0.0)), V((pos_k.x - c.x, pos_k.y - c.y, 0.0))
    aa, ab = math.atan2(a.y, a.x), math.atan2(b.y, b.x)
    d = (ab - aa + math.pi) % (2 * math.pi) - math.pi
    r = max(a.length, b.length) + 0.15

    def pt(dd, s):
        an = aa + dd * s
        return c + V((math.cos(an), math.sin(an), 0.0)) * r
    if any(in_stairs(pt(d, s / 20.0)) for s in range(21)):          # v4.2: round the other side, off the haiden stairs
        d2 = d - math.copysign(2 * math.pi, d)
        if not any(in_stairs(pt(d2, s / 20.0)) for s in range(21)):
            d = d2
    return pt(d, t)


def b03_mid(pos_w, pos_k):
    """v4.2: the stance between the two taps goes round MUTE (the taps now come from either side of it), 0.1 m further
    out than the farther tap stance."""
    c = eseg(462)["pelvis"].translation
    c = V((c.x, c.y, 0.0))
    m = (pos_w + pos_k) * 0.5 - c
    m.z = 0.0
    r = max((pos_w - c).length, (pos_k - c).length) + 0.10
    return c + (m.normalized() if m.length > 1e-6 else V((1.0, 0.0, 0.0))) * r


def b03(g):
    yaw = 0.0
    wrist = eseg(456)["r_forearm"] @ V((0, 0, -ENEMY.forearm * 0.85))
    knee = eseg(470)["r_thigh"] @ V((0, 0, -ENEMY.thigh * 0.95))
    pos_w = V((wrist.x + 0.55, wrist.y - 0.85, 0.0))
    pos_k = V((knee.x + 0.55, knee.y - 0.80, 0.0))
    k0 = hb(CLUB_HOLD, H_A06, yaw)
    # v4.2 (main window, contact scan): the taps were struck with the middle of the club, which went on through MUTE's
    # wrist / thigh into its other arm and hips. Now the kojiri meets the part's surface; her stance turns about the
    # target by the smallest angle that leaves the club clear of everything else (tap_pose).
    k1 = tap_pose("r_forearm", 456, (0, 0, -ENEMY.forearm * 0.85), pos_w,
                  dict(CLUB_HOLD, pel=(0, 0.10, 0.74), spine=(-18, 0, -20), head=(15, -30, 0)),
                  phis=range(-180, 180, 10), ts=(1.0, 0.85, 1.15, 0.7, 0.55, 0.4, 0.3),   # v4.2: head off the club line
                  view=(lambda pel: anim.cam_matrix(anim.look(pel + V((0.6, -3.0, 0.70)), pel.lerp(V((0, 4.4, 1.2)), 0.45), 32)),
                        32, 30))                # the B03 camera (camera_state): contact seen, >= 30 scabbard px round it
    # (MUTE's kusazuri - the tassets of its pelvis mesh - hang over the knee all round: the kojiri meets the top of the
    # shin just under them)
    k2 = tap_pose("r_shin", 470, (0, 0, -ENEMY.shin * 0.12), pos_k, dict(CROUCH_A, rh_on_hilt=0), ts=(1.0, 1.5, 2.0, 2.5, 0.8, 3.0),
                  also=("r_thigh",), phis=range(-180, 180, 10))
    pos_w = V(k1["base"][:2] + (0.0,))
    pos_k = V(k2["base"][:2] + (0.0,))
    k3 = hb(CLUB_HOLD, pos_k + V((0.3, -0.5, 0)), yaw)
    # tame-tsume: each tap accelerates into the contact frame (ease in), so the first touch is the hit frame
    return track([(444, k0, "io"), (450, hb(CROUCH_A, H_A06.lerp(pos_w, 0.5), yaw), "io"), (456, k1, "in"),
                  (459, hb(CROUCH_A, b03_arc(pos_w, pos_k, 0.25), yaw_to(b03_arc(pos_w, pos_k, 0.25), knee)), "io"),
                  (462, hb(CROUCH_A, b03_arc(pos_w, pos_k, 0.5), yaw_to(b03_arc(pos_w, pos_k, 0.5), knee)), "io"),
                  (466, hb(CROUCH_A, b03_arc(pos_w, pos_k, 0.8), yaw_to(b03_arc(pos_w, pos_k, 0.8), knee)), "io"), (470, k2, "in"), (484, k3, "io")], g)


def haft_line(g):
    m = axe_world(g)
    a = m @ V((0, 0, 1.0))       # near the head
    b = m @ V((0, 0, -0.2))      # near the grip
    return a, b, m


B03_FOOT = {465: ("lf", (0.02, 0.04, 0.0))}        # frame -> (foot key, world offset m): off the corner of the stone block to her south-west
B07_PUSH = {606: (-0.0306, -0.0177, 0.0354), 607: (-0.0306, -0.0177, 0.0354)}   # base offset (m), searched
B04_R_POLE = (0.4, 0.9, 0.2)                     # right knee direction (her frame) while she runs up the haft: forward, a little out and up (keeps the leg off the haft)
B04_RUN_LIFT = 0.0                                 # m: her body raised while she runs up the haft
B04_RUN_SIDE = 0.0                                 # m: her body offset across the haft while she runs up it
B04_FOOT_LIFT = (0.011, 0.018)                     # v4.2: right / left foot raised by their measured depth in the haft - 2-3 mm
B04_TOP = (-0.2, -0.75, 0.75)                      # her body relative to the helmet at the tap (x, y, drop below); clears her head/arm
B04_FLIP_RH = ((0.633, -0.754, -0.174), (0, 0, 1))  # sword direction / up in the tucked flip (v4.2: 31 deg round, off MUTE)
B04_TAP = dict(spine=(0, 0, 30), head=(-10, 0, 40))  # frame-pose overrides for the tap (head / spine clear of the sword)
B04_FLIP_HAND = (0.45, 0.30, 0.95)                   # right hand held out in the tucked flip (sword clear of the upper arm)


def b04(g, raw=False):
    yaw = 0.0
    a, b, m = haft_line(501)
    foot = a.lerp(b, 0.35) + V((0, 0, 0.035 + B04_FOOT_LIFT[0]))
    up = (b - a).normalized()
    yaw_run = yaw_to(V((a.x, a.y, 0)), V((b.x, b.y, 0)))
    run0 = hand_pose(pel=(0, 0.05, 0.66), spine=(-30, 0, 0), head=(20, 0, 0), lf=(-0.14, -0.30, 0.0, 10), rf=(0.14, 0.35, 0.10, -6),
                     lh_on_hilt=0, lh=(-0.32, -0.10, 0.85), lh_dir=(0, -0.3, -0.9), rh=(0.28, 0.25, 0.95), rh_dir=(0.1, 0.7, 0.6), rh_up=(0, 0, 1))
    if g < 501:
        p = track([(492, hb(CLUB_HOLD, V((0.6, 1.2, 0)), yaw), "io"), (500, hb(run0, foot - up * 0.45 * 0.0 + V((0.25, -0.5, -foot.z)), yaw_run), "io")], g)
        return p
    if g < 510:                                     # right foot planted on the haft (no slide) while the body moves up
        k = (g - 501) / 9.0
        side = V((-up.y, up.x, 0.0)).normalized() if abs(up.x) + abs(up.y) > 1e-6 else V((1.0, 0.0, 0.0))
        base = foot + up * (0.18 * k) + side * B04_RUN_SIDE + V((0.0, 0.0, B04_RUN_LIFT))   # v4.2: right leg off the haft
        p = hb(run0, V((base.x, base.y, 0.0)), yaw_run)
        p["base"] = (base.x, base.y, base.z)
        if B04_R_POLE is not None:
            p["rk_pole"] = B04_R_POLE
        inv = anim.base_matrix(p).inverted()
        rf = inv @ foot
        # v4.2 (main window): the planted sole follows the haft's 51 deg slope a little (toe up 15 % of it, ~8 deg) and is
        # brought down onto it (feet_on_haft) - a flat sole had its toe 6 mm in; more tilt puts the ankle out of reach
        p["rf"] = (rf.x / HERO.k, rf.y / HERO.k, rf.z / HERO.k, -6)
        p["rf_pitch"] = B04_RF_PITCH * math.degrees(math.atan2(up.z, math.hypot(up.x, up.y)))
        lw = foot + up * (0.32 + 0.20 * k) + V((0.0, 0.0, 0.05 + B04_FOOT_LIFT[1] - B04_FOOT_LIFT[0]))
        lf_yaw = 10.0
        if V5:      # v5 (main window b): the run's end is his hands - her left foot is planted on the back of his right hand
            lw = eseg(g)["r_hand"].translation - up * 0.10 + V((0.0, 0.0, 0.13))   # knuckle end: the shin stays off the forearm
            lf_yaw = -40.0      # v5.1: toe to her right-front, away from MUTE's right forearm (75 put the toe into it)
            p["lk_pole"] = (0.15, 0.55, 0.82)   # v5.1: knee up / forward (a crouch on his hand): the shin no longer lies across the forearm
        lf = inv @ lw
        p["lf"] = (lf.x / HERO.k, lf.y / HERO.k, lf.z / HERO.k, lf_yaw if V5 else 10)
        return p if raw else feet_on_haft(p, g)
    return b04_air(g, a, b, foot, up, yaw_run, run0)


_FEET_HAFT_GEO = {}


_HAFT_RF = {}
B04_RF_PITCH = float(os.environ.get("B04_RF_PITCH", "0.15"))  # share of the 51 deg haft slope the planted right sole follows (toe up)


def feet_on_haft(p, g):
    """v4.2 (contact scan): the soles stand on the round, sloping haft (<= 5 mm in) instead of 13-20 mm in it, and the
    left leg keeps off MUTE's hands on the haft: a foot target is raised just enough (bisection) for the measured depth
    (both ways, as the scan measures it) to be <= 0.5 mm."""
    import contact_depth as CD
    import models
    hd, ed = models.hero_defs(), models.enemy_defs()
    em = _emats(g)
    parts = ("axe", "r_hand", "r_forearm")
    def dmax(q, key, names):
        segs = solve(HERO, q, ("hand",))[0]
        ps = ("axe",) if key == "rf" else parts         # v4.2: the planted right sole is lifted off the haft only
        return max(CD.depth("hero_" + n, hd["hero_" + n], segs[n], "enemy_" + r, ed["enemy_" + r], em[r])
                   for n in names for r in ps)

    def raised(q, key, z):
        f = q[key]
        M = anim.base_matrix(q)
        l = M.inverted() @ (M @ (V(f[:3]) * HERO.k) + V((0.0, 0.0, z)))
        out = dict(q)
        out[key] = (l.x / HERO.k, l.y / HERO.k, l.z / HERO.k, f[3])
        return out

    def need(q, key, names):
        d0 = dmax(q, key, names)
        if d0 <= 0.0005:
            if key != "rf":
                return 0.0
            # v4.2: the planted right sole is also brought DOWN onto the haft (it floated 23 mm above it once its toe
            # followed the slope): the lowest offset (>= -4 cm) that keeps it <= 0.5 mm in
            lo, hi = -0.04, 0.0
            if dmax(raised(q, key, lo), key, names) <= 0.0005:
                return lo
            for _ in range(8):
                mid = 0.5 * (lo + hi)
                if dmax(raised(q, key, mid), key, names) > 0.0005:
                    lo = mid
                else:
                    hi = mid
            return hi
        lo, hi = 0.0, d0 + 0.003
        while dmax(raised(q, key, hi), key, names) > 0.0005 and hi < 0.08:
            lo, hi = hi, hi * 2.0
        for _ in range(8):
            mid = 0.5 * (lo + hi)
            if dmax(raised(q, key, mid), key, names) > 0.0005:
                lo = mid
            else:
                hi = mid
        return hi

    # v4.2 (main window): raise a foot target only as far as needed (bisection to <= 0.5 mm in) - adding the measured
    # depth + 3 mm per pass overshot to a 13.6 mm gap above the haft. The planted right foot gets one lift for the
    # whole run (the largest any frame needs), so it does not slide on the haft; the stepping left foot per frame.
    if "rf" not in _HAFT_RF:
        _HAFT_RF["rf"] = max(need(b04(h, raw=True), "rf", ("r_foot",)) for h in range(501, 510))
    if _HAFT_RF["rf"] != 0.0:
        p = raised(p, "rf", _HAFT_RF["rf"])
    z = need(p, "lf", ("l_foot", "l_shin"))
    if V5 and 501 <= g <= 509:      # v5.1: the depth model's forearm is slimmer than MUTE's armoured mesh - at "touching" by the
        z += 0.028                  # model the scan measured 13 mm in; the forearm slopes ~50 deg, so ~2x that lift clears it
    if z > 0.0:
        p = raised(p, "lf", z)
    return p


def b04_air(g, a, b, foot, up, yaw_run, run0):
    helmet = eseg(T.EV["b04_helmet"])["head"] @ V(B04_KOJIRI_ON_HELMET)
    top = V((helmet.x + B04_TOP[0], helmet.y + B04_TOP[1], 0.0))
    tap = club_strike(helmet, top, yaw_to(top, helmet), dict(anim.TUCK, pel=(0, 0, 0.8), **B04_TAP), reach=0.78,
                      base_z=helmet.z - 0.55 * HERO.k - B04_TOP[2])
    tuck = dict(anim.TUCK, rh_dir=B04_FLIP_RH[0], rh_up=B04_FLIP_RH[1])     # sword held clear of her own arm in the flip
    if B04_FLIP_HAND is not None:
        tuck["rh"] = B04_FLIP_HAND
    flip0 = hb(tuck, top, yaw_to(top, H_B05))
    flip0["base"] = (top.x, top.y + 0.2, helmet.z - 0.2)
    flip1 = hb(tuck, H_B05.lerp(top, 0.4), yaw_to(top, H_B05))
    flip1["base"] = tuple(H_B05.lerp(top, 0.4) + V((0, 0, 1.3)))
    flip1["pitch"] = -300.0
    land = hb(CROUCH_A, H_B05, yaw_to(M_STAND, H_B05) + 180.0)
    land["pitch"] = -360.0
    if B05_RH_DIR is not None:
        land["rh_dir"] = B05_RH_DIR
    q = track([(510, tap, "io"), (513, tap, "io"), (519, flip0, "io"), (526, flip1, "io"), (534, land, "out")], g)   # apex hold 510-513 (4 frames)
    if g >= 534:
        q["pitch"] = 0.0
    if 513 < g < 534:
        # v4.2 (main window): the flip turned about the base point, so her pelvis swung round a 0.7 m circle (0.4-0.8 m a
        # frame, and through MUTE's breastplate at 527). Now the pelvis follows one smooth arc over MUTE's right shoulder
        # (B04_ARC, ~0.19 m a frame) and the body turns about it; the pitch keys are unchanged.
        def pel_w(pp):
            return anim.base_matrix(pp) @ (V(pp["pel"]) * HERO.k)
        a = track([(510, tap, "io"), (513, tap, "io")], 513)
        b = dict(land)
        b["pitch"] = 0.0
        pts = [(513.0, pel_w(a))] + [(t_, V(p_)) for t_, p_ in B04_ARC] + [(534.0, pel_w(b))]
        c = _catmull(pts, g)
        R = anim.base_matrix(dict(q, base=(0.0, 0.0, 0.0)))
        q["base"] = tuple(c - R @ (V(q["pel"]) * HERO.k))
    return q


B04_ARC = [(519.5, (-0.55, 3.60, 2.75)), (526.0, (-0.98, 4.35, 1.85))]   # pelvis over MUTE's right shoulder (world)
# v4.2 (main window): the kojiri touched (0, 0, 0.40) inside the helmet, 3 cm deep, through the kuwagata; it now meets
# the helmet's front face beside the right horn (head space; the point is moved off the face along its normal by the
# scabbard rim at the 15 deg approach), so it touches without going in and the club passes outside the horn
B04_KOJIRI_ON_HELMET = (0.204, 0.168, 0.319)
B05_RH_DIR = (0.0, 0.342, 0.94)                  # club direction (her frame) from the B04 landing through B06 (18 deg up)


def _catmull(pts, t):
    """Catmull-Rom through (time, point) pairs (ends: tangent of the first / last segment)."""
    ts = [p_[0] for p_ in pts]
    i = max(0, min(len(pts) - 2, next(k for k in range(len(ts) - 1) if ts[k] <= t <= ts[k + 1])))
    p0, p1, p2, p3 = (pts[max(0, i - 1)][1], pts[i][1], pts[i + 1][1], pts[min(len(pts) - 1, i + 2)][1])
    t0, t1, t2, t3 = (ts[max(0, i - 1)], ts[i], ts[i + 1], ts[min(len(pts) - 1, i + 2)])
    h = t2 - t1
    m1 = (p2 - p0) / max(t2 - t0, 1e-6) * h if i > 0 else (p2 - p1)
    m2 = (p3 - p1) / max(t3 - t1, 1e-6) * h if i + 2 < len(pts) else (p2 - p1)
    u = (t - t1) / h
    h00, h10, h01, h11 = 2 * u ** 3 - 3 * u ** 2 + 1, u ** 3 - 2 * u ** 2 + u, -2 * u ** 3 + 3 * u ** 2, u ** 3 - u ** 2
    return p1 * h00 + m1 * h10 + p2 * h01 + m2 * h11


# v4.2 (main window): nothing of her goes into the haiden pillar. In the last third of the flight she straightens (the
# backward pitch eases out, so her back - not her head - meets the pillar at 632) and the left arm, flung behind her,
# swings out to her side.
HIT_W = dict(HIT_A, lh=(-0.32, 0.32, 0.80), lh_dir=(-0.3, 0.7, -0.6), rf=(0.12, -0.05, 0.30, 0))
FLY_STRAIGHTEN = (0.50, 0.42)           # t (0..1 of 606-632) where the pitch starts to ease out, and over how long
SLUMP_LEAN = 4.5                        # deg back from the impact (632): her upper back - not a hand - meets the pillar


def fly(g, y):
    """B07-B08: knocked off her feet at 606, flies into the pillar (632)."""
    start = H_B05
    stop = PILLAR + (H_B05 - PILLAR).normalized() * PILLAR_GAP
    t = (g - 606) / 26.0
    pos = start.lerp(stop, ease(min(1.0, t)) if t < 1 else 1.0)
    w = ease((t - FLY_STRAIGHTEN[0]) / FLY_STRAIGHTEN[1])
    p = hb(mix(HIT_A, HIT_W, w), V((pos.x, pos.y, 0.0)), y)
    p["base"] = (pos.x, pos.y, 0.25 + 0.55 * math.sin(math.pi * min(1.0, t)))
    p["pitch"] = 55.0 * math.sin(math.pi * min(1.0, t)) * (1.0 - w)
    return p


def slump_pose(k):
    spot = PILLAR + (H_B05 - PILLAR).normalized() * PILLAR_GAP
    y = yaw_to(PILLAR, spot)
    a = hb(HIT_W, V((spot.x, spot.y, 0)), y)
    a["base"] = (spot.x, spot.y, 0.25)
    a["pitch"] = SLUMP_LEAN
    b = hb(SLUMP, V((spot.x, spot.y, 0)), y)
    b["pitch"] = 0.0
    return mix(a, b, k)


B16_RECOVER = (0.10, 0.0, 1.0)           # after the hit: step back (m), rise (pose units), spine bend factor


def b16(g):
    yaw = 0.0
    p0 = hb(STAND_B, H_B16, yaw)
    if g < 1030:
        p = hb(dict(CLUB_HOLD, sleeve=1.0), H_B16, yaw)
        if V5 and g >= 1024:            # v5 B16a': the hand closes on the scabbard
            p["rh"] = (p["rh"][0], p["rh"][1] - 0.012, p["rh"][2] - 0.008)
        return p
    hm = eseg(1038)["r_hand"]
    haft_pt = hm @ V((0, 0, 0.35))          # thinnest point of the haft, just above the grip
    pos = V((H_B16.x, H_B16.y + 0.55, 0.0))
    # v4.2 (main window, contact scan): the kojiri went 27 mm into the haft (reach 0.80 to its axis); it now meets the
    # haft's surface (tap_pose: <= 5 mm in, clear of MUTE's hand just below)
    lunge = tap_pose("axe", 1038, tuple(axe_world(1038).inverted() @ haft_pt), pos, LUNGE_B, ts=(1.0, 0.8, 1.2, 0.6, 1.4),
                     phis=range(-180, 180, 10))
    # the kojiri springs back off the haft: she settles out of the lunge (body back / up, arm and club unchanged in her frame)
    recover = dict(lunge)
    b0 = V(lunge["base"])
    back = V((H_B16.x - b0.x, H_B16.y - b0.y, 0.0))
    recover["base"] = tuple(b0 + (back.normalized() * min(B16_RECOVER[0], back.length) if back.length > 1e-6 else V((0, 0, 0))))
    recover["pel"] = (lunge["pel"][0], lunge["pel"][1], lunge["pel"][2] + B16_RECOVER[1])
    recover["spine"] = (lunge["spine"][0] * B16_RECOVER[2], lunge["spine"][1], lunge["spine"][2])
    if V5 and g <= 1038:                # v5: explicit drawings (not the 0.01x hit-stop times 1038.01..) - coil 1032 (held), one breakdown 1036, contact 1038
        coil = hb(dict(CLUB_HOLD, pel=(0, -0.06, 0.72), spine=(-14, 0, 14), head=(10, 0, -8)), H_B16, yaw)
        return {1030: hb(CLUB_HOLD, H_B16, yaw), 1032: coil, 1036: mix(coil, lunge, 0.30), 1038: lunge}[max(f for f in (1030, 1032, 1036, 1038) if f <= g)]
    return track([(1030, hb(CLUB_HOLD, H_B16, yaw), "io"), (1036, hb(LUNGE_B, pos.lerp(H_B16, 0.4), yaw), "in"), (1038, lunge, "out"),
                  (1050, recover, "out")], g)        # fast off the haft, then settles (keeps moving at 0.01x in the hit-stop)


# ----------------------------------------------------------------------------- axe, props
_AXE_LAND = None


def axe_land_matrix():
    global _AXE_LAND
    if _AXE_LAND is None:
        _AXE_LAND = anim.axe_matrix(30, anim.esegs_at(30))
    return _AXE_LAND


def axe_world(g):
    p, mode = enemy_pose_g(T.enemy_sample_frame(g))
    es = eseg(g)
    if mode == "embed":
        strike = eseg(822)["r_hand"]
        return strike
    if g >= T.AXE_KNOCK:
        return axe_v4.flight(T.hitstop_time(g), eseg(T.AXE_KNOCK)["r_hand"], axe_land_matrix())
    return es["r_hand"]


def lantern_top(g):
    base = Matrix.Translation(LANTERN + V((0, 0, 1.38)))
    if g < T.EV["lantern_split"]:
        return base
    t = min(g, T.EV["lantern_land"]) - T.EV["lantern_split"]
    v = V((0.07, -0.035, -0.053))
    p = LANTERN + V((0, 0, 1.38)) + v * t + V((0, 0, -0.5 * 0.017 * t * t))
    if g >= T.EV["lantern_land"]:
        p.z = 0.0
        return Matrix.Translation(p) @ Matrix.Rotation(1.35, 4, "Y") @ Matrix.Rotation(0.4, 4, "Z")
    return Matrix.Translation(p) @ Matrix.Rotation(0.13 * t, 4, "Y") @ Matrix.Rotation(0.04 * t, 4, "Z")


FRAG_REST = [V((-2.18, 6.02, 0.008)), V((-2.05, 5.80, 0.006)), V((-2.31, 5.86, 0.005))]
FRAG_C15 = V((0.70, -1.55, 0.008))          # logged cheat: shown on the slab inside the C15 frame (behind her path)


def fragments(g, bead_pos):
    out = {}
    for i, rest in enumerate(FRAG_REST):
        if g < T.BEAD_BREAK:
            out[f"fx_frag_{i}"] = HIDE
            continue
        if i == 0 and g >= 600 + T.OFF:
            out[f"fx_frag_{i}"] = Matrix.Translation(FRAG_C15)
            continue
        tt = g - T.BEAD_BREAK
        b1, b2 = T.EV["frag_bounce"]
        if g < b1:
            k = tt / float(b1 - T.BEAD_BREAK)
            p = bead_pos.lerp(rest.lerp(bead_pos, 0.55), k)
            p.z = rest.z + (bead_pos.z - rest.z) * (1 - k) + 0.10 * math.sin(math.pi * k) * (1 - k)
        elif g < b2:
            k = (g - b1) / float(b2 - b1)
            p = rest.lerp(bead_pos, 0.55).lerp(rest, k)
            p.z = rest.z + 0.05 * math.sin(math.pi * k)
        else:
            p = rest
        out[f"fx_frag_{i}"] = Matrix.Translation(p) @ Matrix.Rotation(0.4 * min(tt, 25) + i, 4, "Z")
    return out


_BEAD8_AT_BREAK = None


SUZU_PIVOT = V((0.0, 5.95, 3.30))          # v4.1: honzen bell + rope under the haiden eave (A01); swings silently from B08
EMA_HAIDEN = V((-3.55, 6.38, 2.55))         # v4.1: faded votive ema under the eave (blank board; C10 is the same ema)


def suzu_angle(g):
    """B08: she hits the pillar (632) -> the bell swings (no sound), damped; still before B10 ends (792)."""
    t0 = T.EV["b08_pillar"]
    if g < t0 or g >= 780:
        return 0.0, 0.0
    dt = g - t0
    env = math.exp(-dt / 38.0) * (1 - (dt / 148.0) ** 4)
    return math.radians(13.0) * env * math.sin(2 * math.pi * dt / 52.0), math.radians(4.0) * env * math.sin(2 * math.pi * dt / 47.0 + 0.8)


def props(g, layer_off=None):
    """Lantern (split in B01) and bead fragments; follow the peel offset of their band during the domain."""
    out = {"prop_lantern_base": Matrix.Translation(LANTERN), "prop_lantern_top": lantern_top(g)}
    if V5 and 822 <= g < 852:                       # v5.1: B12 slab cracks + chips round the blade's bite point
        import slab_crack
        bite = axe_world(822) @ V((0, 0, 1.0))
        out.update(slab_crack.state(g, V((bite.x, bite.y, 0.0))))
    ax, ay = suzu_angle(g)
    out["prop_suzu"] = Matrix.Translation(SUZU_PIVOT) @ Matrix.Rotation(ax, 4, "X") @ Matrix.Rotation(ay, 4, "Y")
    out["prop_ema_haiden"] = Matrix.Translation(EMA_HAIDEN)
    global _BEAD8_AT_BREAK
    if _BEAD8_AT_BREAK is None:
        _BEAD8_AT_BREAK = char_state(T.BEAD_BREAK - 1)[0]["hero_bead_8"].translation.copy()
    out.update(fragments(g, _BEAD8_AT_BREAK))
    if layer_off is not None:
        for k, band in (("prop_lantern_base", 3), ("prop_lantern_top", 3), ("fx_frag_0", 4), ("fx_frag_1", 4), ("fx_frag_2", 4),
                        ("prop_suzu", 4), ("prop_ema_haiden", 4)):
            out[k] = Matrix.Translation(layer_off(band)) @ out[k]
    return out


# ----------------------------------------------------------------------------- state
# v4.2 (main window, option B): frames where her body AND tail were still inside a 1s run (whole-body dead frames) get a
# moving hold - the pelvis settles 5 mm and the chest leans 1.5 deg, eased over the hold, so every frame moves a little
MOVING_HOLD = ((361, 369), (378, 386), (539, 539), (604, 605), (1052, 1055))


# v4.2 (de-AI item 4): B01's ear pin-back started on the same frame as her body (370); the ears now lead it by 3 frames
EAR_LEAD = {(360, 396): 3}
EAR_OVERSHOOT = {370: -6.0, 371: -3.0}               # deg: -40 at 369, -46, -43, back to -40 at 372 (her body holds 371-372)


def moving_hold(g, hpose):
    for a, b in MOVING_HOLD:
        if a <= g <= b:
            s = (g - a + 1) / float(b - a + 2)
            s = s * s * (3 - 2 * s)
            hp = dict(hpose)
            px, py, pz = hp["pel"]
            hp["pel"] = (px, py, pz - 0.005 / HERO.k * s)
            sp = tuple(hp.get("spine", (0.0, 0.0, 0.0)))
            hp["spine"] = (sp[0] + 1.5 * s, sp[1], sp[2])
            return hp
    return hpose


_CS = {}


def char_state(g):
    """Characters at global frame g < 1080 -> (dict name -> Matrix, meta)."""
    sh = T.sample_frame(g)
    lift = sole_lift(g)
    cont = V5 and root_continuous(g) and sh != g and T.next_drawing(g) is not None
    key = (sh, T.enemy_sample_frame(g), lift, g if cont else None)
    if key in _CS:
        return _CS[key]
    hpose, sw, mode = hero_pose_g(sh)
    if cont:                                        # v5 (tsuke-PAN): the root travels on 1s, the drawing (pose) holds
        nx = T.next_drawing(g)
        p1 = hero_pose_g(nx)[0]
        t = (g - sh) / float(nx - sh)
        b0, b1 = V(hpose["base"]), V(p1["base"])
        dy = (p1["yaw"] - hpose["yaw"] + 180.0) % 360.0 - 180.0
        hpose = dict(hpose, base=tuple(b0.lerp(b1, t)), yaw=hpose["yaw"] + dy * t)
    if lift:
        hpose = dict(hpose, sole_lift=lift)
    hpose = moving_hold(g, hpose)
    for (ea, eb_), k in EAR_LEAD.items():            # v4.2: the ears anticipate the body by k frames (design: 2-4)
        if ea <= g < eb_:
            ep_ = hero_pose_g(T.sample_frame(min(g + k, eb_ - 1)))[0]
            hpose = dict(hpose, **{n: ep_[n] for n in ("ear_l", "ear_r", "ear_flat", "ear_ika") if n in ep_})
            if g in EAR_OVERSHOOT:                  # pinned back early, they overshoot and settle while her body holds
                hpose = dict(hpose, ear_l=hpose.get("ear_l", 0.0) + EAR_OVERSHOOT[g], ear_r=hpose.get("ear_r", 0.0) + EAR_OVERSHOOT[g])
    hsegs, hinfo = solve(HERO, hpose, sw)
    out = {}
    for k, m in hsegs.items():
        if k != "sword":
            out["hero_" + k] = m
    smat = hsegs["sword"]
    out["sword_hilt"] = out["sword_tsuba"] = out["sword_blade"] = smat
    scab = smat if mode == "club" else scab_matrix(HERO, hpose)
    out["hero_scabbard"] = scab
    # v4.1: stone dust from the slab MUTE split in B12 sticks to the kojiri (used for the enso in C04)
    out["hero_kojiri_dust"] = scab @ Matrix.Translation((0, 0, 0.78 - 0.03)) if sh >= T.EV["b12_embed"] else HIDE
    head = hsegs["head"]
    out.update(xiyin.extras(hsegs, hpose, scab, hpose.get("hair", 0.0)))
    mo = hpose.get("mouth", 0.0)
    hinge = V((0, 0.0, 0.11))
    out["hero_jaw"] = head @ Matrix.Translation(hinge) @ Matrix.Rotation(math.radians(-2.0 * mo), 4, "X") @ Matrix.Translation(-hinge)
    out["hero_mouth"] = head @ Matrix.Translation((0, 0.099 * HERO.s, (0.091 - 0.002 * mo) * HERO.s)) @ Matrix.Diagonal((1.0, 1.0, 0.35 + 1.6 * mo, 1))
    out.update(xiyin.lid_matrices(head, hpose.get("blink", xiyin.LID_E0)))
    out["hero_l_thumb"] = anim.thumb_matrix(hpose, sw, hsegs)
    ep_, amode = enemy_pose_g(T.enemy_sample_frame(g))
    es = eseg(g)
    for k, m in es.items():
        if k != "sword" and m is not None:
            out["enemy_" + k] = m
    out["enemy_kuwagata"] = es["head"]
    ch = es["chest"]
    for side in ("l", "r"):
        out[f"enemy_plate_{side}"] = ch @ Matrix.Translation((0, 0.115 * ENEMY.s * ENEMY.t + 0.02, 0.28 * ENEMY.s))
    out["enemy_axe"] = axe_world(g)
    meta = {"head": head, "hero_pose": hpose, "hero_info": hinfo, "enemy_info": {"reach_err": 0.0}, "sword": sw, "blade_scale": 1.0,
            "scab_mode": mode}
    _CS[key] = (out, meta)
    return _CS[key]


# ----------------------------------------------------------------------------- cameras
def look(eye, tgt, lens, roll=0.0):
    return anim.look(V(eye), V(tgt), lens, roll)


def hero_at(g, part="hero_chest", off=(0, 0, 0)):
    return char_state(g)[0][part] @ V(off)


def camera_state(g):
    if V5 and 444 <= g < 576:
        return v5_camera(g)
    if V5 and 360 <= g < 1080 and not (984 <= g < 1008):
        c = v5_camera_act2(g)
        if c is not None:
            return c
    cid = T.cut_of(g)[0]
    c = T.cut_of(g)
    t = (g - c[1]) / float(max(1, c[2] - c[1] - 1))
    if cid == "A01":
        return look((1.4, -12.8, 0.42), (0.0, 4.6, 2.2), 24)
    if cid == "A02":
        st = char_state(g)[0]
        ft = (st["hero_l_foot"].translation + st["hero_r_foot"].translation) / 2      # pan with the boots until they stop
        fy = min(max(ft.y, -16.9), -16.25)
        return look((0.78, fy + 1.15, 0.17), (0.1, fy - 0.05, 0.10), 50)
    if cid == "A03":
        b = hero_at(g, "hero_pelvis")
        return look(b + V((0.38, -1.85, 0.45)), b + V((0.0, 2.0, 0.25)), 35)
    if cid in ("A04", "A05"):
        hd = hero_at(min(g, 203), "hero_head", (0, 0.05, 0.14))
        return look(hd + V((0.06, 0.95, 0.03)), hd, 85)
    if cid == "A06":
        e = ease(t)
        return look((0.95, 0.85, 0.30), V((0.25, 2.3, 0.9)).lerp(V((0.0, 4.4, 2.4)), e), 24)
    if cid == "A07":
        return look((3.9, 0.7, 1.30), (0.1, 3.3, 1.35), 40)
    if cid == "B01":
        return look((-2.7, 0.9, 1.2), (0.7, 3.4, 1.35), 24)
    if cid == "B02":
        hd = hero_at(g, "hero_head", (0, 0.05, 0.12))
        return look(hd + V((0.45, 0.75, 0.05)), hd, 60)
    if cid == "B03":
        b = hero_at(g, "hero_pelvis")
        return look(b + V((0.6, -3.0, 0.70)), b.lerp(V((0, 4.4, 1.2)), 0.45), 32)
    if cid == "B04":
        a = math.radians(50 + 80 * ease(t))             # half-orbit on the south side (clear of the two stone lanterns)
        cc = V((0.0, 3.6, 0.0))
        st = char_state(g)[0]
        tg = st["hero_pelvis"].translation.lerp(st["enemy_chest"].translation, 0.5)
        return look(cc + V((math.cos(a) * 2.7, -math.sin(a) * 2.7, 0.40)), tg + V((0, 0, 0.3)), 24)
    if cid == "B05":
        return look((-3.5, 4.2, 1.0), (-0.9, 4.55, 0.95), 40)
    if cid == "B06":
        hd = char_state(g)[0]["enemy_head"] @ V((0, 0.10, 0.20))
        return look(hd + V((-0.95, 0.75, 0.05)), hd, 85)
    if cid == "B07":
        return look((-3.7, 3.3, 1.25), (-1.0, 4.75, 1.10), 32)
    if cid == "B08":
        return look((0.7, 2.2, 1.2), (-1.9, 5.7, 0.9), 24)
    if cid == "B09":
        p = FRAG_REST[0]
        return look(p + V((0.42, -0.55, 0.20)), p + V((0.0, 0.0, 0.03)), 100)
    if cid == "B10":
        hm = char_state(g)[0]["hero_head"]
        eye = hm @ (V((0.0, 0.11, 0.15)) * HERO.s)          # her eyes (POV)
        mh = char_state(g)[0]["enemy_head"].translation
        e = ease(t)
        return look(eye.lerp(mh, 0.06 * e), V(mh) + V((0, 0, -0.5)), 28)
    if cid == "B11":
        hm = char_state(g)[0]["hero_head"]
        ear = char_state(g)[0]["hero_ear_l"] @ V((0, 0, 0.035))
        left = (hm.to_3x3().normalized() @ V((-1, 0, 0))).normalized()
        fwd = (hm.to_3x3().normalized() @ V((0, 1, 0))).normalized()
        return look(ear + left * 0.42 + fwd * 0.30 + V((0, 0, 0.10)), ear, 135)
    if cid == "B12":
        u = (H_DODGE - H_PRONE).normalized()             # frame horizontal: axe in the slab -> her at the frame edge
        v = V((-u.y, u.x, 0.0))
        c = H_PRONE.lerp(H_DODGE, 0.42)
        return look(c - v * 0.06 + V((0, 0, 7.0)), c, 50, 0.0)
    if cid == "B13":
        b = hero_at(g, "hero_chest", (0, 0, 0.18))
        d = Matrix.Rotation(math.radians(-35), 3, "Z") @ SUN_DIR      # into the sun, 35 deg off so MUTE is not in the way
        eye = b - d * 2.0 + V((0, 0, 0.05))
        return look(eye, b, 50)
    if cid in ("B14", "B15"):
        hm = char_state(min(g, 983))[0]["hero_head"]
        hd = hm @ V((0.0, 0.10 * HERO.s, 0.137 * HERO.s))
        fwd = (hm.to_3x3().normalized() @ V((0, 1, 0))).normalized()
        return look(hd + fwd * 0.65 + V((0, 0, 0.02)), hd, 100)
    if cid == "B16":
        return look((3.3, 0.35, 1.30), (0.15, 0.35, 1.30), 35)
    # B17: worm's-eye from behind MUTE (backlit): MUTE staggering in the foreground, the axe a spinning speck high above
    return look((-0.9, 1.9, 0.30), V((0.15, 0.2, 2.0)).lerp(V((0.2, 0.1, 3.0)), ease(t)), 18)


# ============================================================================= v5 action pass (brief v5): B03-B05
# Every drawing is placed by hand (stepped keys on explicit drawing frames, timeline.STEP_*), no eased in-betweens:
# anticipation (held 2-8f) -> one or two drawings cover most of the distance (tsume) -> contact -> hit-stop 3f ->
# zanshin. MUTE: weight back before every swing, carried on by the axe after it, slow recovery.
V5 = os.environ.get("V5", "1") == "1"
FACE_S = 180.0

# her poses (body frame: +y forward, +x right; club = sheathed sword in the right hand, kojiri = its tip)
GEDAN = hand_pose(pel=(0, -0.02, 0.70), spine=(-14, 0, 0), head=(10, 0, 0), lf=(-0.14, -0.20, 0, 15), rf=(0.13, 0.22, 0, -6),
                  lh_on_hilt=0, lh=(-0.28, 0.06, 0.72), lh_dir=(0, 0.4, -0.9), rh=(0.20, 0.30, 0.68), rh_dir=(0.05, 0.75, -0.66),
                  rh_up=(0, 0, 1))                                        # gedan: kojiri low between them, knees bent
KOTE_ANTIC = dict(GEDAN, pel=(0, -0.06, 0.60), spine=(-20, 0, 12), head=(16, 0, -6), rh=(0.22, 0.16, 0.62),
                  rh_dir=(0.15, 0.80, -0.50), lf=(-0.15, -0.26, 0, 18), rf=(0.12, 0.30, 0, -4))   # coiled: wrist turned down (kojiri off the slab)
THRUST_ANTIC = dict(CROUCH_A, pel=(0, -0.10, 0.48), spine=(-26, 0, 18), head=(22, 0, -10), rh=(0.26, -0.02, 0.62),
                    rh_dir=(0.05, 0.95, 0.10), rh_up=(0, 0, 1))          # tsuki: club drawn back along the hip
WAKI = dict(CROUCH_A, pel=(0, -0.06, 0.46), spine=(-30, 0, -8), head=(28, 0, 4), rh=(0.28, -0.06, 0.70),
            rh_dir=(0.35, -0.90, -0.22), rh_up=(0, 0, 1), lh=(-0.30, 0.12, 0.60))   # waki-gamae: kojiri behind her right hip
TSUGI_DRAW = dict(WAKI, pel=(0, -0.02, 0.52), lf=(-0.10, 0.02, 0, 10), rf=(0.12, 0.26, 0, -6))       # tsugi-ashi: rear foot drawn up
TSUGI_STEP = dict(WAKI, pel=(0, 0.14, 0.50), spine=(-34, 0, -6), lf=(-0.14, -0.34, 0.04, 14), rf=(0.13, 0.46, 0, -6))
BRACE = dict(WAKI, pel=(0, -0.04, 0.44), spine=(-24, 0, -20), head=(20, 0, 24))     # sideways out of the axe line, eyes on it
LAND_LOW = dict(CROUCH_A, pel=(0, -0.08, 0.36), spine=(-40, 0, 0), head=(34, 0, 0), lf=(-0.22, -0.20, 0, 22), rf=(0.18, 0.34, 0, -8))
LAND_ZAN = dict(LAND_LOW, pel=(0, -0.06, 0.40), spine=(-34, 0, 14), head=(30, 0, 30), rh=(0.30, 0.04, 0.58),
                rh_dir=(0.30, -0.86, 0.40), rh_up=(0, 0, 1))             # club reversed under the right arm, at MUTE behind her
P_FRONT = V((-0.22, 2.62, 0.0))          # in front of MUTE (it faces south), where the 498 chop comes down
P_ASIDE = V((0.32, 2.52, 0.0))           # one hiraki-ashi step east of the axe line (axe head lands at x ~ 0, y 2.94)


def _v5_k1():
    wrist = eseg(456)["r_forearm"] @ V((0, 0, -ENEMY.forearm * 0.85))
    pos_w = V((wrist.x + 0.55, wrist.y - 0.85, 0.0))
    return tap_pose("r_forearm", 456, (0, 0, -ENEMY.forearm * 0.85), pos_w,
                    dict(CLUB_HOLD, pel=(0, 0.10, 0.74), spine=(-18, 0, -20), head=(15, -30, 0)),
                    phis=range(-180, 180, 10), ts=(1.0, 0.85, 1.15, 0.7, 0.55, 0.4, 0.3),
                    view=(lambda pel: anim.cam_matrix(anim.look(pel + V((0.6, -3.0, 0.70)), pel.lerp(V((0, 4.4, 1.2)), 0.45), 32)),
                          32, 30))      # the v4.2b solve (verified 4.8 mm); its visibility in the v5 B03a camera is checked separately


def _v5_k2():
    knee = eseg(470)["r_thigh"] @ V((0, 0, -ENEMY.thigh * 0.95))
    pos_k = V((knee.x + 0.55, knee.y - 0.80, 0.0))
    return tap_pose("r_shin", 470, (0, 0, -ENEMY.shin * 0.12), pos_k, dict(CROUCH_A, rh_on_hilt=0), ts=(1.0, 1.5, 2.0, 2.5, 0.8, 3.0),
                    also=("r_thigh",), phis=range(-180, 180, 10))


_V5H = {}


def v5_hero_keys():
    """{drawing frame: pose} for 444-500 (B03 + B04 run-in) and 535-575 (landing + B05)."""
    if _V5H:
        return _V5H
    k1, k2 = _v5_k1(), _v5_k2()
    pw, pk = V(k1["base"][:2] + (0.0,)), V(k2["base"][:2] + (0.0,))
    h0 = H_A06
    y0 = 0.0
    yk = yaw_to(pw, pk)
    c = eseg(462)["pelvis"].translation
    away = V((pk.x - c.x, pk.y - c.y, 0.0)).normalized()
    pr = pk + V((0.10, -0.26, 0.0))                                        # okuri-ashi back after the knee, south-east (off the lantern)
    K = {}
    K[444] = hb(GEDAN, h0, y0)
    K[448] = hb(dict(GEDAN, rf=(0.13, 0.30, 0, -6)), h0.lerp(pw, 0.22), y0)          # okuri-ashi: front foot slides
    K[450] = hb(GEDAN, h0.lerp(pw, 0.42), y0 + 0.4 * (k1["yaw"] - y0))              # ... the rear foot follows
    K[453] = hb(KOTE_ANTIC, h0.lerp(pw, 0.70), y0 + 0.8 * (k1["yaw"] - y0))         # coiled, wrist turned down (held 2f)
    K[455] = mix(K[453], k1, 0.35)
    K[456] = k1                                                            # contact (held 456-458: hit-stop)
    fw1 = V((-math.sin(math.radians(k1["yaw"])), math.cos(math.radians(k1["yaw"])), 0.0))
    rd = V(k1["rh_dir"]).normalized()
    K[459] = dict(k1, base=tuple(V(k1["base"]) + fw1 * 0.22), spine=tuple(a + b for a, b in zip(k1["spine"], (-14, 0, -32))),
                  head=tuple(a + b for a, b in zip(k1["head"], (10, 0, -16))), rh=tuple(a + b for a, b in zip(k1["rh"], (0.06, 0.06, 0.22))),
                  rh_dir=tuple((rd + V((0, 0, 1.4))).normalized()), lf=(-0.18, -0.36, 0.0, 22), rf=(0.16, 0.38, 0.0, -10))       # nuke: she passes through, the club carries on up
    east = V((0.15, 0.0, 0.0))                                             # the arc kept off the west stone lantern's base
    K[462] = hb(dict(GEDAN, pel=(0, 0.04, 0.62)), b03_arc(pw, pk, 0.30) + east, yaw_to(b03_arc(pw, pk, 0.30), pk))   # hiraki-ashi round it
    K[464] = hb(dict(GEDAN, pel=(0, 0.02, 0.58)), b03_arc(pw, pk, 0.62) + east, yaw_to(b03_arc(pw, pk, 0.62), pk))
    K[466] = hb(THRUST_ANTIC, b03_arc(pw, pk, 0.86) + east * 0.6, yaw_to(b03_arc(pw, pk, 0.86), pk))   # tsuki drawn back (held 2f)
    K[468] = mix(K[466], k2, 0.25)
    K[470] = k2                                                            # contact (held 470-472)
    helm = eseg(470)["head"].translation
    K[473] = hb(dict(GEDAN, pel=(0, -0.02, 0.66), rh=(0.20, 0.30, 0.86), rh_dir=(0.05, 0.80, 0.60), head=(-6, 0, 0)),
                pk + V((0.06, -0.12, 0.0)), yaw_to(pk, helm))                # zanshin: half a step out, kojiri up at the helmet
    K[476] = hb(dict(WAKI, pel=(0, -0.04, 0.50)), pk.lerp(pr, 0.75), yk)             # okuri-ashi back, sinking
    K[478] = hb(WAKI, pr, yk)                                              # deep knee bend (held 2f) while it raises the axe
    yf = yaw_to(pr, P_FRONT)
    K[480] = hb(TSUGI_DRAW, pr.lerp(P_FRONT, 0.12), yf)                    # tsugi-ashi: rear foot drawn up
    K[483] = hb(TSUGI_STEP, pr.lerp(P_FRONT, 0.55), yf)                    # ... long step under the raised axe
    K[486] = hb(TSUGI_DRAW, pr.lerp(P_FRONT, 0.82), yf + 0.5 * (0.0 - yf))
    K[488] = hb(WAKI, P_FRONT, 0.0)                                        # in front of it, low, waiting for the chop
    K[490] = hb(dict(WAKI, pel=(-0.05, -0.04, 0.46)), P_FRONT, 0.0)        # weight on the left foot (anticipation)
    K[492] = hb(dict(BRACE, lf=(-0.20, -0.10, 0, 20)), P_FRONT.lerp(P_ASIDE, 0.72), -12.0)   # hiraki-ashi: out of the axe line
    K[494] = hb(BRACE, P_ASIDE, -18.0)
    K[496] = hb(dict(BRACE, pel=(0, -0.05, 0.42)), P_ASIDE, -18.0)        # braced as the axe comes down beside her
    K[498] = K[496]
    p500 = b04(500)
    K[499] = mix(K[498], p500, 0.5)
    K[500] = p500
    # landing (534 in b04_air) -> absorb + slide on (momentum of the vault), club reversed at MUTE behind her
    y5 = yaw_to(M_STAND, H_B05) + 180.0
    sl = (H_B05 - V((M_STAND.x, M_STAND.y, 0.0))).normalized()
    pl = V(b04(534)["base"][:2] + (0.0,))
    K[535] = hb(dict(CROUCH_A, pel=(0, -0.06, 0.42)), pl, y5)
    K[537] = hb(LAND_LOW, pl + sl * 0.05, y5)
    K[539] = hb(LAND_LOW, pl + sl * 0.09, y5)
    K[540] = hb(LAND_LOW, pl + sl * 0.12, y5)
    K[542] = hb(LAND_LOW, pl + sl * 0.14, y5)                              # head still down: she blinks (540-543), then turns on 544
    K[544] = hb(LAND_ZAN, pl + sl * 0.15, y5)                              # low zanshin, held 544-551 (ears / tail move)
    base5 = pl + sl * 0.15
    K[552] = hb(dict(CROUCH_A, pel=(0, -0.04, 0.56)), base5.lerp(H_B05, 0.4), y5)   # rises on 3s and takes the half step back
    K[555] = mix(hb(CROUCH_A, base5.lerp(H_B05, 0.8), y5), hb(CLUB_HOLD, base5.lerp(H_B05, 0.8), y5), 0.6)
    K[558] = hb(LOOKBACK, H_B05, y5)                                       # = B07's verified start (H_B05)
    _V5H.update(K)
    return _V5H


def v5_hero(g):
    """Hero pose at drawing frame g (444-500, 535-575)."""
    K = v5_hero_keys()
    fs = sorted(K)
    f = max(x for x in fs if x <= g) if g >= fs[0] else fs[0]
    p = dict(K[f])
    if 535 <= g < 576:
        if B05_RH_DIR is not None and g >= 555:
            p["rh_dir"] = B05_RH_DIR
        p["tail_amp"] = 35.0 if 561 <= g < 570 else (14.0 if 544 <= g < 552 else 8.0)
        p["tail_ph"] = 1.6 if 561 <= g < 564 else (-1.4 if 564 <= g < 570 else 0.0)
        if 545 <= g < 552:                                     # ears turn back to MUTE while she holds low
            p["ear_l"] = p["ear_r"] = 25.0
    return p


# MUTE: weight back -> swing -> carried on -> knee gives -> raise again -> gravity chop (498)
def _e(p, pel=(0, 0, 0), spine=(0, 0, 0), head=(0, 0, 0)):
    q = dict(p)
    q["pel"] = tuple(a + b for a, b in zip(p["pel"], pel))
    q["spine"] = tuple(a + b for a, b in zip(p["spine"], spine))
    q["head"] = tuple(a + b for a, b in zip(p["head"], head))
    return q


_V5E = {}


def v5_enemy_keys():
    if _V5E:
        return _V5E
    orig = [(444, eb(e_sweep(195.0, B01_H, B01_R), M_STAND, FACE_S), "io"), (480, eb(E_RAISE, M_STAND, FACE_S), "io")]
    arms = dict(B03_CHOP_ARMS)
    p450 = _e(dict(track(orig, 450), **arms[450]), pel=(0, -0.06, -0.02), spine=(6, 0, 0))     # shouldered, weight back
    p456 = dict(track(orig, 456), **arms[456])                                                 # the kote contact pose (as v4.2b)
    p462 = _e(dict(track(orig, 462), **arms[462]), pel=(0.05, 0, 0), spine=(0, 0, -12))        # deflected: the axe takes it
    p465 = _e(p462, pel=(0.03, 0.02, -0.03), spine=(-4, 0, -6))                                # carried on, weight on the right leg
    buckle = _e(p465, pel=(0, 0.02, -0.07), spine=(-6, 0, 0), head=(6, 0, 0))                 # the struck knee gives
    top = _e(eb(E_RAISE_HIGH, M_STAND, FACE_S), pel=(0, -0.08, 0), spine=(8, 0, 0))            # axe overhead, weight back
    chop = eb(E_CHOP, M_STAND, FACE_S)
    K = {444: track(orig, 444)}
    K[447] = mix(K[444], p450, 0.5)
    K[450] = p450
    K[453] = mix(p450, p456, 0.30)
    K[456] = p456
    K[459] = mix(p456, p462, 0.55)
    K[462] = p462
    K[465] = p465
    K[473] = mix(p465, buckle, 0.35)                                                           # reacts 3f late, on 3s
    K[476] = mix(p465, buckle, 0.85)
    K[479] = mix(buckle, top, 0.25)
    K[482] = mix(buckle, top, 0.55)
    K[485] = mix(buckle, top, 0.85)
    K[486] = top                                                                               # held 486-490
    for f, t in ((491, 0.08), (493, 0.22), (495, 0.45), (496, 0.62), (497, 0.82)):            # gravity: slow, then fast
        K[f] = mix(top, chop, t)
    K[498] = chop
    _V5E.update(K)
    return _V5E


def v5_enemy(g):
    K = v5_enemy_keys()
    f = max(x for x in K if x <= g) if g >= 444 else 444
    return dict(K[f])


V5_NOD = [(511, 0.0), (514, 5.0), (517, 9.0), (530, 10.0), (539, 7.0), (545, 2.0), (549, 0.0)]   # helmet bows 2f after the tap


def v5_nod(g, p):
    if not (V5 and 511 <= g < 549):
        return p
    q = dict(p)
    q["head"] = (p["head"][0] + track_scalar(V5_NOD, g), p["head"][1], p["head"][2])
    return q


# ---- cameras: one camera move per drawing frame (on 1s); the characters stay on their drawings
V5_HITS = {456: (0.003, 4), 470: (0.006, 4), 498: (0.008, 4), 510: (0.004, 4),
           606: (0.020, 6), 632: (0.008, 4), 822: (0.006, 4), 1039: (0.010, 8)}    # shake from the hit frame: amp (frame width), frames
V5_FREEZE = [(456, 459), (470, 473), (510, 514), (608, 611), (632, 635), (1039, 1042)]                                   # hit-stops: the camera holds with them


def _cam_t(g):
    for a, b in V5_FREEZE:
        if a <= g < b:
            return a
    return g


V5_ROOT_HOLD = [(453, 455), (456, 459), (466, 468), (470, 473),   # anticipation / hit-stop: the root holds too
                (459, 462), (473, 476), (490, 492)]                   # last drawing before a cut: no travel into the next shot


def root_continuous(g):
    """v5 (main window, tsuke-PAN): in the followed shots her root moves on 1s between drawings."""
    if not (444 <= g < 501 or 535 <= g < 576):
        return False
    return not any(a <= g < b for a, b in V5_ROOT_HOLD)


def smooth_hero(g, part="hero_pelvis", w=2):
    """The camera follows her root (x, y: continuous on 1s) at her pelvis height, low-passed over +-w frames."""
    acc, ws = V((0, 0, 0)), 0.0
    cuts = (444, 462, 476, 492, 540, 576)                  # the window stays inside the shot (no drift across a cut)
    lo = max(c for c in cuts if c <= g)
    hi = min(c for c in cuts if c > g) - 1
    for d in range(-w, w + 1):
        k = w + 1 - abs(d)
        st, meta = char_state(min(max(g + d, lo), hi))
        b = meta["hero_pose"]["base"]
        acc += V((b[0], b[1], st[part].translation.z)) * k
        ws += k
    return acc / ws


def _shake(g):
    sx = sy = 0.0
    for f0, (amp, n) in V5_HITS.items():
        a, b = anim.shake(g, f0, amp, n)
        sx, sy = sx + a, sy + b
    return sx, sy


def _hand(g, amp):
    a, b = anim.handheld(g, amp)
    return a, b


def cam_b03a_at(pel, g):
    """B03a (444-461): 50 mm from the south-south-east, low; slow push-in 444-455."""
    e = min(1.0, max(0.0, (g - 444) / 11.0))
    d = V((0.75, -3.80, 0.0)) * (0.95 - 0.08 * e)                          # SSE: the kote contact is not hidden by its left hand
    wrist = V((-0.14, 3.97, 1.37))
    tgt = V((pel.x, pel.y, 0.62)).lerp(wrist, 0.30)                      # feet in frame: the okuri-ashi is part of the cut
    return anim.look(V((pel.x, pel.y, 0.0)) + d + V((0, 0, 2.05)), tgt, 45)   # v5 full: high, her outline on the slab


def _lin(x, a, b):
    return min(1.0, max(0.0, (x - a) / float(b - a)))


def cam_b04(t):
    """B04 as one shot: low from the east while she dodges the chop (492-500), tethered up the haft (501-510, her
    size held), held with the tap (510-513), then ~180 deg round her via the south through the vault (514-539).
    Angle, radius, height and aim are continuous (no jump at 501 / 514)."""
    pel = smooth_hero(t)
    if t <= 500:
        ang, r, dz = -28.0, 2.885, 0.05
    elif t <= 510:      # round to her right-front (ENE) up the haft: her left leg and MUTE's right hand stay behind her
        k = _lin(t, 501, 510)
        ang, r, dz = -28.0 + 40.0 * k, 2.885 - 0.185 * k, 0.05 + 0.90 * ease(k, "io")   # up over the stair block east of the haft
    elif t < 514:
        ang, r, dz = 12.0, 2.70, 0.95
    else:
        k = ease(_lin(t, 514, 539), "io")
        ang = 12.0 - 204.0 * k
        # close while she is tucked over its shoulder (k 0.15-0.42), then wide round the west stone lantern
        # (x -2.3..-1.7, y 2.9..3.5) and in again for the landing
        r = (2.70 - 1.05 * _lin(k, 0.0, 0.15) + 0.80 * _lin(k, 0.42, 0.55) - 0.05 * _lin(k, 0.78, 1.0))
        dz = 0.95 + 0.55 * math.sin(math.pi * k) - 1.15 * k
    a = math.radians(ang)
    eye = V((pel.x, pel.y, pel.z + dz)) + V((math.cos(a) * r, math.sin(a) * r, 0.0))
    # south-west of her the west stone lantern (x -2.47..-1.51, y 2.77..3.63, top 1.92 m) stands between camera and her:
    # through that sector the camera rises over it (looking down on her descent), then comes down with her landing
    if t < 528:          # rise 523-528 (she is still high: the camera is already about there), hold, come down 531-537
        w = ease(_lin(t, 523, 528), "io")
    elif t <= 531:
        w = 1.0
    else:
        w = 1.0 - ease(_lin(t, 531, 537), "io")
    if 514 <= t < 540 and w > 0.0:
        eye.z = eye.z * (1.0 - w) + max(eye.z, 2.95) * w
    if 498 <= t < 500:                                                     # the axe bites the slab: camera dips 2f
        eye.z -= 0.03
    aim0 = V((pel.x, pel.y, 0.80)).lerp(V((0.0, 3.3, 1.2)), 0.30)         # her and the falling axe
    aim1 = pel + V((0, 0, 0.12))
    tgt = aim0.lerp(aim1, ease(_lin(t, 499, 505), "io"))
    zoom = ease(_lin(t, 514, 517), "io") - ease(_lin(t, 522, 526), "io")    # 28 -> 31.5 mm over the tuck (514-526)
    return anim.look(eye, tgt, 28.0 * (1.0 + 0.125 * zoom))


def v5_camera(g):
    t = _cam_t(g)
    sx, sy = _shake(g)
    if g < 462:                                                            # B03a: kote
        c = cam_b03a_at(smooth_hero(t), t)
        hx, hy = _hand(t, 0.002)
    elif g < 476:                                                          # B03b: knee, 35 mm, knee height, trucks with her
        pel = smooth_hero(t)
        knee = V((-0.40, 4.25, 0.50))
        tgt = V((pel.x, pel.y, 0.60)).lerp(knee, 0.40)
        c = anim.look(V((pel.x, pel.y, 0.0)) + V((0.55, -2.55, 0.40)), tgt, 35)
        hx, hy = _hand(t, 0.002)
    elif g < 492:                                                          # B03c: her left-back, crane up with the raised axe
        e = min(1.0, max(0.0, (t - 476) / 13.0))
        pel = smooth_hero(t)
        # 20 mm low angle from her right-back (SE: she stays screen-left): she fills the lower half, the axe going up
        # over MUTE's head stays in the top of the frame; the camera rises a little and tilts up with the axe
        tgt = V((pel.x, pel.y, 1.00 + 0.30 * e))
        c = anim.look(V((pel.x, pel.y, 0.0)) + V((0.75, -2.10, 0.35 + 0.20 * e)), tgt, 20)
        hx, hy = _hand(t, 0.002)
    elif g < 540:                                                          # B04: one continuous move 492-539
        c = cam_b04(t)
        hx, hy = _hand(t, 0.002)
    else:                                                                  # B05: low, 40 mm, arcs ~15 deg from her right-back to her side
        pel = smooth_hero(t)
        k = min(1.0, max(0.0, (t - 540) / 32.0))
        mute = V((0.0, 4.4, 1.3))
        d = V((pel.x - mute.x, pel.y - mute.y, 0.0)).normalized()
        a = math.radians(30 + 16 * k)      # her screen-left of MUTE; MUTE further right of her; the west lantern stays under the line to MUTE
        r = V((d.x * math.cos(a) - d.y * math.sin(a), d.x * math.sin(a) + d.y * math.cos(a), 0.0))
        tgt = V((pel.x, pel.y, 0.62)).lerp(mute, 0.18)                    # her whole figure, feet in
        c = anim.look(V((pel.x, pel.y, 0.0)) + r * 2.75 + V((0, 0, 0.50)), tgt, 35)
        hx, hy = _hand(t, 0.002)
    c["shift_x"] += sx + hx
    c["shift_y"] += sy + hy
    return c


if V5:      # v5: the club solve windows follow the new drawings (B03 taps unchanged; B05 keeps the reversed club off her)
    CLUB_WINDOWS["B03"] = (444, 492, lambda h: form(v5_hero(h), h), {456: {"r_forearm"}, 470: {"r_shin", "r_thigh"}})
    CLUB_WINDOWS["B04"] = (492, 510, lambda h: form(v5_hero(h) if h <= 500 else b04(h), h), {}, True)
    CLUB_WINDOWS["B05"] = (535, 576, lambda h: form(v5_hero(h), h), {})



# ---- v5: cameras of the rest of act 2 (brief v5 section 5); None = the v4.2b camera
def _her(g, part="hero_pelvis"):
    return char_state(g)[0][part].translation


def v5_camera_act2(g):
    cid = T.cut_of(g)[0]
    c = T.cut_of(g)
    t = _cam_t(g)
    u = (t - c[1]) / float(max(1, c[2] - c[1] - 1))
    sx, sy = _shake(g)
    hx = hy = 0.0
    if cid == "B01":            # from the east (x > 0: same side as B02/B03); push, whip with the edge to the lantern, drift
        mid = V((0.12, 3.25, 1.30))
        lant = V((2.0, 3.2, 1.35))
        aim = mid.lerp(lant, 0.38 * ease(_lin(t, 377, 381), "io") * (1.0 - 0.6 * _lin(t, 383, 395)))
        eye = V((3.6, 0.6, 1.0)).lerp(V((0.12, 3.25, 1.0)), 0.10 * _lin(t, 360, 377) + 0.03 * _lin(t, 383, 395))
        cc = anim.look(eye, aim, 35)
    elif cid == "B02":          # close-up, slow push 0.03 w/s
        hd = hero_at(g, "hero_head", (0, 0.05, 0.12))
        cc = anim.look(hd + V((0.45, 0.75, 0.05)) * (1.0 - 0.07 * u), hd, 60)
    elif cid == "B06":          # helmet close-up: slow push (the silence holds, the frame does not)
        hd = char_state(g)[0]["enemy_head"] @ V((0, 0.10, 0.20))
        cc = anim.look(hd + V((-0.95, 0.75, 0.05)) * (1.0 - 0.07 * u), hd, 85)
    elif cid == "B07":
        # v5.1 (main window): her head, ears and face stay in frame 600-616. Her face points north-north-east (away from the
        # south side), so the camera starts at her left-front (NNW of her): MUTE's arm comes in from the left edge. As she
        # is blown away (611-623) the camera swings round her west side back to the south (B08a's side): a visible,
        # motivated cross back; B06 (the helmet alone) is the neutral bridge in front of it.
        hd0 = _her(600, "hero_head")
        k = ease(_lin(t, 611, 623), "io")
        if t < 611:
            hd = _her(t, "hero_head")
            ctr = hd0
        else:
            hd = _her(max(611, t - (1 if t < 617 else 2)), "hero_head")
            ctr = hd0.lerp(hd, ease(_lin(t, 615, 621), "io"))    # the orbit centre stays put until 615: it passes clear of the haiden pillar
        th = math.radians(104.0 + 116.0 * k)                             # NNW of her -> SW of her
        rr = (1.75 - 0.08 * _lin(t, 600, 606)) if t < 611 else 1.67 + 0.55 * k
        eye = V((ctr.x + rr * math.cos(th), ctr.y + rr * math.sin(th), ctr.z + 0.04 + 0.22 * k))
        pel = _her(max(611, t - 2)) if t >= 611 else hd
        aim = (hd + V((0, 0, 0.05))).lerp(pel, ease(_lin(t, 616, 622), "io"))    # head (ears in) until 616, then her body and tail
        lens = 32.0 - 8.0 * ease(_lin(t, 610, 613), "io") + 8.0 * ease(_lin(t, 618, 622), "io")   # 24 mm while she flies at the camera
        cc = anim.look(eye, aim, lens)
        hx, hy = anim.handheld(t, 0.002)
    elif cid == "B08":
        if t < 632:             # B08a: tethered on her flight (her size held), from the south-west of her path
            p = smooth_hero(t) if False else _her(t)
            cc = anim.look(p + V((-0.9, -2.1, 0.25)), p + V((0, 0, 0.05)), 32)
            hx, hy = anim.handheld(t, 0.002)
        elif t < 640:           # v5.1 (main window): the pillar from her south-west, low, 18 mm: she is low left against the
            # pillar, the bell (SUZU_PIVOT) high right swinging silently; MUTE far at the right edge (she stays screen-left);
            # after the hit-stop the camera tilts up a little towards the bell
            eye = V((-3.30, 4.30, 0.45))
            az, el = math.radians(42.0), math.radians(14.0 + 3.0 * ease(_lin(t, 635, 639), "io"))
            cc = anim.look(eye, eye + V((math.cos(az), math.sin(az), math.tan(el))), 18)
        elif t < 650:           # B08b: MUTE swung round by its own blow comes back, slow and heavy (insert)
            ch = char_state(t)[0]["enemy_chest"].translation
            k = _lin(t, 640, 649)
            cc = anim.look(ch + V((-1.3, -1.6, -0.9)) * (1.0 - 0.05 * k), ch + V((0, 0, 0.35)), 40)
        else:                   # B08c: she slides down the pillar; the camera tilts down with her, then holds and drifts
            k = ease(_lin(t, 650, 660), "io")           # (from 650: her tail lands on the floor in this shot, 651-671)
            p = _her(t)
            eye = V((PILLAR.x + 1.25, PILLAR.y - 1.65, 0.80 - 0.30 * k)) + V((0.12, 0.0, 0.0)) * _lin(t, 660, 671)
            cc = anim.look(eye, V((p.x, p.y, 0.50 - 0.20 * k)), 28)   # tail tip in frame from 651
    elif cid == "B09":          # the bead: follows the fragment's second bounce (680, 691), 0.1 w/s
        p0 = FRAG_REST[0]
        st = char_state(t)[0]
        fp = st["fx_frag_0"].translation if "fx_frag_0" in st else p0
        aim = p0.lerp(V(fp), 0.35) + V((0, 0, 0.03))
        cc = anim.look(aim + (V((0.42, -0.55, 0.20)) + V((-0.10, 0.06, 0.0)) * u) * (1.0 - 0.08 * u), aim, 100)   # drifts and pushes
    elif cid == "B10":          # POV push (as v4.2b) + her breathing (0.3 % of the frame height, ~23f); no handheld
        cc = dict(camera_state_v42(g))
        cc["shift_y"] += 0.0017 * math.sin(2 * math.pi * (g - 720) / 23.0)
        return cc
    elif cid == "B11":          # micro push
        cc = dict(camera_state_v42(g))
        cc["eye"] = cc["target"] + (cc["eye"] - cc["target"]) * (1.0 - 0.05 * u)
    elif cid == "B12":          # top-down; the blade bites the slab (822): dip 2f + shake; 823-830 the result: cracks, close
        if 823 <= t <= 830:
            ah = axe_world(822) @ V((0, 0, 1.0))
            ah = V((ah.x, ah.y, 0.02))
            cc = anim.look(ah + V((0.55, -0.70, 0.30)), ah, 50)
        else:
            cc = dict(camera_state_v42(g))
            if 822 <= t < 824:
                cc["eye"] = cc["eye"] + V((0, 0, -0.07))
            if t > 830:         # the hold breathes: a very slow pull-out (she stays at the frame edge, in)
                cc["lens"] = cc["lens"] - 5.0 * _lin(t, 831, 851)
    elif cid == "B13":          # the slowest shot: a very slow drift round her
        cc = dict(camera_state_v42(g))
        cc["eye"] = cc["eye"] + V((0.18, -0.10, 0.0)) * u
    elif cid == "B14":          # the eyes: push 0.02 w/s
        cc = dict(camera_state_v42(g))
        cc["eye"] = cc["target"] + (cc["eye"] - cc["target"]) * (1.0 - 0.10 * u)
    elif cid == "B16":
        if t < 1020:            # B16a: over her right shoulder at MUTE's full wind-up, pushing in 0.05 w/s
            hb_ = V((H_B16.x, H_B16.y, 0.0))
            k = _lin(t, 1008, 1019)
            eye = hb_ + V((0.55, -1.30, 1.35)) + V((-0.10, 0.25, 0.0)) * k
            cc = anim.look(eye, V((0.0, 1.2, 1.85)), 35)
        elif t < 1028:          # B16a': her hand closes on the scabbard (insert)
            hm = char_state(t)[0]["hero_r_hand"].translation
            cc = anim.look(hm + V((0.32, -0.30, 0.08)), hm, 85)
        else:                   # B16b: side medium; the interception at 1038; then up after the axe
            k = ease(_lin(t, 1042, 1055), "io")
            ax = axe_world(min(t, 1055)).translation
            aim = V((0.15, 0.20, 1.20)).lerp(V((ax.x * 0.3, 0.2, max(1.2, min(ax.z, 4.0)))), 0.6 * k)
            cc = anim.look(V((2.7, 0.15, 1.20)), aim, 35)
            hx, hy = anim.handheld(t, 0.002)
    else:
        return None
    cc["shift_x"] += sx + hx
    cc["shift_y"] += sy + hy
    return cc


def camera_state_v42(g):
    """The v4.2b camera of g (for the shots that keep it and only add a push / drift / breath)."""
    global V5
    old = V5
    V5 = False
    try:
        return camera_state(g)
    finally:
        V5 = old
