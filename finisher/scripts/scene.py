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
