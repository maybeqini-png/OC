"""v4 per-frame scene state for the global timeline (0..1799).

g >= OFF: the finisher (anim.py, local frame f = g - OFF).
g <  OFF: act12 characters / props / cameras over the finisher's world at negative local time
          (plaza = shrine intact, domain FX hidden), with the birds circling the shrine and the
          drifting dust / embers cycled so they stay around the precinct.
"""
import math
from mathutils import Matrix, Vector

import timeline as T
import common as C
import anim
import act12
import xiyin

PART_CYCLE = 220          # act 1-2 dust / embers replay their first 220 world frames (continuous drift, wraps out of sight)
_FIN = {}


def finisher_char(sf):
    if sf not in _FIN:
        _FIN[sf] = anim.char_state(sf)
    return _FIN[sf]


def bird_mats_act12(i, g):
    """Birds circle the shrine (A01 'birds pass'); from g 960 they glide onto their v3 approach path."""
    d = anim.BIRDS[i]
    R = 11.0 + 1.5 * i
    w = 0.078 / R
    th = 1.9 + 0.8 * i + w * g
    c = Vector((0.5, -3.0, 6.5 + 0.6 * i))
    pos = c + Vector((math.cos(th) * R, math.sin(th) * R, 0.6 * math.sin(0.02 * g + i)))
    vel = Vector((-math.sin(th), math.cos(th), 0.0)) * 0.078
    k = anim.ease((g - 960) / 120.0, "io")
    if k > 0:
        v3 = anim.bird_mats(i, T.local(g))["body"]
        pos = pos.lerp(v3.translation, k)
        vel = vel.lerp(d["v"], k)
    rot = anim.frame_from_dir(vel)
    flap = 0.9 * math.sin(T.world_time(g) * 0.85 + d["ph"])
    base = Matrix.Translation(pos) @ rot.to_4x4()
    return {"body": base, "wl": base @ Matrix.Translation((-0.03, 0, 0)) @ Matrix.Rotation(-flap, 4, "Y"),
            "wr": base @ Matrix.Translation((0.03, 0, 0)) @ Matrix.Rotation(flap, 4, "Y")}


NAIJIN_FLOOR_LIFT = (1188, 1256, 0.002)
C09_ARC = {306: 1.14, 318: 1.02, 330: 0.98}             # C09 dash frame (local) -> radius from MUTE (m), measured
_C09C = []


def _c09_centre():
    if not _C09C:
        _C09C.append(anim.chest_center(anim.esegs_at(C.TIME_STOP[0])))
    return _C09C[0]
FIN_SHIFT = {276: (0.011, -0.019, 0.0), 277: (0.022, -0.038, 0.0), 278: (0.033, -0.057, 0.0), 279: (0.044, -0.076, 0.0), 280: (0.055, -0.095, 0.0), 281: (0.055, -0.095, 0.0), 282: (0.055, -0.095, 0.0), 283: (0.055, -0.095, 0.0), 284: (0.055, -0.095, 0.0), 285: (0.055, -0.095, 0.0), 286: (0.055, -0.095, 0.0), 287: (0.055, -0.095, 0.0), 288: (0.055, -0.095, 0.0), 289: (0.055, -0.095, 0.0), 290: (0.0471, -0.0814, 0.0), 291: (0.0393, -0.0679, 0.0), 292: (0.0314, -0.0543, 0.0), 293: (0.0236, -0.0407, 0.0), 294: (0.0157, -0.0271, 0.0), 295: (0.0079, -0.0136, 0.0), 307: (-0.03, 0.0, 0.0), 308: (-0.03, 0.0, 0.0), 309: (-0.03, 0.0, 0.0), 310: (-0.03, 0.0, 0.0), 311: (-0.03, 0.0, 0.0), 312: (-0.03, 0.0, 0.0), 313: (-0.03, 0.0, 0.0), 314: (-0.03, 0.0, 0.0), 315: (-0.03, 0.0, 0.0), 316: (-0.03, 0.0, 0.0), 317: (-0.03, 0.0, 0.0), 319: (-0.02, 0.035, 0.0), 341: (-0.0125, 0.0, 0.0), 342: (-0.025, 0.0, 0.0), 343: (-0.0375, 0.0, 0.0), 344: (-0.05, 0.0, 0.0), 345: (-0.067, -0.0535, 0.0), 346: (-0.06, -0.1043, 0.0), 347: (-0.0779, -0.0804, 0.0), 348: (-0.0953, -0.055, 0.0), 349: (-0.0908, -0.0525, 0.0), 350: (-0.0863, -0.05, 0.0), 351: (-0.0863, -0.05, 0.0), 352: (-0.0552, -0.032, 0.0), 353: (-0.0414, -0.024, 0.0), 354: (-0.0276, -0.016, 0.0), 355: (-0.0138, -0.008, 0.0)}   # C10 (local frame, on 1s) -> her offset (m): searched at 344/346/348/350, between them interpolated, eased in 341-343 (after the last hit-stop, 337-340) / out 352-355
# (C08 276-295: arriving at slot A the drawn blade lay 55 mm in MUTE's left hand - 11 cm off, eased in / out before
#  the hit at 300; C09 319: the blade 31 mm in MUTE's right upper arm before slot C - 4 cm off;
#  C09 307-317: her left foot stood 20 mm in MUTE's fallen axe at slot B - 3 cm off it, constant through the hit 312
#  and the hit-stop 313-316; C10 341-355: hands / chest off MUTE's right hand, searched, +2 cm at 346-351)


def state(g):
    """-> (objects dict, meta, env dict, camera dict, local frame f, local sample frame sf)"""
    f = T.local(g)
    if g >= T.OFF:
        sf = C.sample_frame(f)
        st, meta = finisher_char(sf)
        st = dict(st)
        env = anim.env_state(f)
        st.update(anim.hair_objects(meta["head"], meta["hero_pose"], anim.hair_phase(f, sf, meta["hero_pose"])))
        cam = anim.camera_state(f)
        if sf in C09_ARC:                               # v4.2 (contact scan): the one dash frame between two slash slots
            c = _c09_centre()                           # cut the chord through MUTE's kusazuri (0.60-0.81 m from it);
            pv = st["hero_pelvis"].translation          # it now lies on the arc, at the mean radius of the frames
            v = Vector((pv.x - c.x, pv.y - c.y, 0.0))   # before and after (hit frames / hit-stops untouched)
            if 1e-6 < v.length < C09_ARC[sf]:
                mv = Matrix.Translation(v.normalized() * (C09_ARC[sf] - v.length))
                st = {k: (mv @ m if k.startswith(("hero_", "sword_")) else m) for k, m in st.items()}
        sh_ = FIN_SHIFT.get(int(math.floor(sf + 1e-6)))     # (hit-stops sample 312.01, 312.02 ...: same offset)
        if sh_:                                         # v4.2 (contact scan): C10 1424-1431 her hands / forearms went into
            mv = Matrix.Translation(sh_)                # MUTE's right hand; she stands that much further off it
            st = {k: (mv @ m if k.startswith(("hero_", "sword_")) else m) for k, m in st.items()}
        if NAIJIN_FLOOR_LIFT[0] <= g < NAIJIN_FLOOR_LIFT[1]:      # v4.2: the inner sanctuary's boards are 1.5 mm above the
            up = Matrix.Translation((0.0, 0.0, NAIJIN_FLOOR_LIFT[2]))  # plaza: she stands on them, not 7.9 mm in
            st = {k: (up @ m if k.startswith(("hero_", "sword_")) else m) for k, m in st.items()}
    else:
        sf = -1
        st, meta = act12.char_state(g)
        st = dict(st)
        env = dict(anim.env_state(f))
        sh = T.sample_frame(g)
        bt = T.beat_of(g)
        ph = xiyin.hair_phase_2s(g, sh, meta["hero_pose"], bt not in ("hold", "card", "slow"))
        st.update(xiyin.hair(meta["head"], meta["hero_pose"], ph))
        cam = act12.camera_state(g)
        for i in range(len(anim.BIRDS)):
            for part, m in bird_mats_act12(i, g).items():
                env[f"fx_bird{i}_{part}"] = m
        cyc = -PART_CYCLE + (f % PART_CYCLE)
        for i, d in enumerate(anim.PARTS):
            if d["kind"] in ("dust", "ember"):
                env[anim.PART_NAMES[i]] = anim.part_matrix(i, cyc)
    st.update(act12.props(g, layer_off=lambda b: anim.layer_offset(b, f)))
    return st, meta, env, cam, f, sf


def camera(g):
    return anim.camera_state(T.local(g)) if g >= T.OFF else act12.camera_state(g)
