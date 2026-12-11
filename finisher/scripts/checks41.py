"""v4.1 acceptance measurements (brief v4.1 section 8, items 1-4), read back from the saved .blend.

Used by checks.py; standalone: python checks41.py -> prints JSON.
"""
import os
import sys
import json
import math

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Matrix, Vector

import timeline as T
import anim
import naijin as N
import domain_geo as DG
import contacts12 as K

OFF = T.OFF
HC = np.array(anim.HALO_C)


def ring_mat(S, i, f, side=0, j=0):
    return S.M(f"fx_halo{i}_{side}_s{j}", f)


def ring_angle(S, i, f):
    """Ring rotation angle about the world Y axis (from the shard matrix x axis projected on XZ)."""
    m = ring_mat(S, i, f)
    x = m[:3, 0]
    return math.atan2(x[2], x[0])


def halo(S):
    R = {}
    rows = []
    for i in range(len(anim.HALO_R)):
        w = []
        for f in range(1280, 1316):
            d = ring_angle(S, i, f) - ring_angle(S, i, f - 1)
            d = (d + math.pi) % (2 * math.pi) - math.pi
            w.append((f, d))
        full = np.median([abs(d) for f, d in w if f < 1300])
        half_from = next((f for f, d in w if f >= 1300 and abs(abs(d) - 0.5 * full) < 0.05 * full), None)
        zero_from = next((f for f, d in w if abs(d) < 1e-7 and all(abs(d2) < 1e-7 for f2, d2 in w if f2 >= f)), None)
        # marker straight up at 1308: marker point of the ring through its shard matrix
        m = ring_mat(S, i, 1308)
        p = m @ np.append(np.array(DG.halo_marker_local(i, anim.HALO_R[i], anim.halo_split_alpha(i))), 1.0)
        v = p[:3] - (m[:3, 3])
        ang = math.degrees(math.atan2(v[0], v[2]))
        rows.append({"ring": ["(5) leaves 1.5", "(4) arcs 2.6", "(3) teeth 3.9", "(2) double 5.6", "(1) rim 8.0"][i],
                     "dir_seen_from_south": "cw" if anim.HALO_W[i] < 0 else "ccw",
                     "w_rad_per_frame": round(full, 4), "half_speed_from": half_from, "stopped_from": zero_from,
                     "marker_deg_from_up_at_1308": round(ang, 3)})
    R["rings"] = rows
    R["speed_pass"] = all(r["half_speed_from"] is not None and abs(r["half_speed_from"] - 1304) <= 1 and r["stopped_from"] == 1308 for r in rows)
    R["lock_pass"] = all(abs(r["marker_deg_from_up_at_1308"]) <= 0.5 for r in rows)
    # brightness after the cut
    em = {}
    for f in (1499, 1500, 1520, 1600, 1667):
        S.sc.frame_set(f)
        em[f] = [round(bpy.data.materials[k].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value, 3)
                 for k in ("glow_L", "glow_R")]
    R["emission_L_R"] = em
    R["brightness_pass"] = all(v == [1.0, 0.0] for f, v in em.items() if f >= 1500)
    # shatter frames and the falling crescents
    def first_move(side):
        names = [f"fx_halo{i}_{side}_s{j}" for i in range(5) for j in range(anim.n_shard(i))]
        for f in range(1662, 1680):
            if any(np.max(np.abs(S.M(n, f) - S.M(n, f - 1))) > 1e-6 for n in names):
                return f
    R["shatter_right"] = first_move(1)
    R["shatter_left"] = first_move(0)
    R["shatter_pass"] = R["shatter_right"] == 1668 and R["shatter_left"] == 1672
    falling = 0
    for side in (0, 1):
        for j in range(anim.n_shard(1)):
            n = f"fx_halo1_{side}_s{j}"
            z = [float(S.wv(n, f)[:, 2].mean()) for f in range(1668, 1700, 4) if S.visible(n, f)]   # crescent centre (vertices)
            if len(z) >= 3 and z[-1] < z[0] - 0.05:
                falling += 1
    R["falling_crescents"] = falling
    R["crescent_pass"] = falling == 8
    R["pass"] = R["speed_pass"] and R["lock_pass"] and R["brightness_pass"] and R["shatter_pass"] and R["crescent_pass"]
    return R


def enso(S):
    R = {}
    arcs = []
    for f in range(1170, 1196):
        n = sum(1 for j in range(anim.N_ARC) if S.visible(f"fx_arc{j:02d}", f))
        arcs.append((f, n * DG.ENSO_SEG_DEG))
    grow = [a for f, a in arcs if 1176 <= f <= 1188]
    R["arc_deg_by_frame"] = {f: a for f, a in arcs if 1174 <= f <= 1190}
    R["monotonic"] = all(b > a for a, b in zip(grow[1:], grow[2:])) and grow[0] <= grow[1]
    R["first_drawn"] = next(f for f, a in arcs if a > 0)
    R["closure_frame"] = next(f for f, a in arcs if a >= 360.0)
    # radius: the kojiri during the stroke and the drawn geometry
    H0 = np.array(anim.H0)
    kr = []
    for f in range(1176, 1189):
        tip = K.scab_tip(S, f)
        kr.append(float(np.hypot(tip.x - H0[0], tip.y - H0[1])))
    rad = []
    widths = []
    for j in range(anim.N_ARC):
        v = S.wv(f"fx_arc{j:02d}", 1190)
        r = np.hypot(v[:, 0] - H0[0], v[:, 1] - H0[1])
        rad.append(float(r.mean()))
        widths.append(float(r.max() - r.min()))
    R["kojiri_radius_m"] = [round(min(kr), 3), round(max(kr), 3)]
    R["stroke_radius_m"] = round(float(np.mean(rad)), 3)
    R["width_first_last_m"] = [round(widths[0], 4), round(widths[-1], 4)]
    R["width_monotonic_thinner"] = all(b <= a + 1e-6 for a, b in zip(widths, widths[1:]))
    R["pass"] = (R["monotonic"] and R["closure_frame"] == 1188 and abs(R["stroke_radius_m"] - 1.1) <= 0.05
                 and all(abs(x - 1.1) <= 0.05 for x in R["kojiri_radius_m"]) and R["width_monotonic_thinner"])
    return R


def naijin(S):
    R = {}
    names = [n for n in S.LV if n.startswith("nj_") or n.startswith("fx_nj_")]

    def first_vis(prefix, a=1180, b=1320):
        for f in range(a, b):
            if any(S.visible(n, f) for n in names if n.startswith(prefix)):
                return f

    def settled(prefix, a=1180, b=1330):
        """first frame from which none of the objects with this prefix moves any more (until 1330)."""
        objs = [n for n in names if n.startswith(prefix)]
        last = None
        for f in range(a + 1, b):
            if any(np.max(np.abs(S.M(n, f) - S.M(n, f - 1))) > 1e-6 for n in objs):
                last = f
        return last
    tbl = {
        "floor_first": (first_vis("nj_floor"), 1188), "floor_spread_done": (max(first_vis(f"nj_floor{k}") for k in range(N.N_FLOOR)), 1200),
        "pillars_first": (first_vis("nj_pillar"), 1200), "pillars_done": (settled("nj_pillar"), 1248),
        "halo_rises": (next(f for f in range(1180, 1300) if S.visible("fx_halo0_0_s0", f)), 1220),
        "misu_first": (first_vis("nj_misu"), 1230), "misu_done": (settled("nj_misu"), 1272),
        "shimenawa_taut": (settled("nj_rope"), 1272),
        "ceiling_first": (first_vis("nj_ceil"), 1272), "ceiling_last_closed": (settled("nj_ceil"), 1308),
    }
    R["build_table"] = {k: {"measured": v[0], "spec": v[1], "pass": v[0] is not None and abs(v[0] - v[1]) <= 2} for k, v in tbl.items()}
    viol, allowed = [], 0
    for n in names:
        for f in range(1309, 1668):
            if np.max(np.abs(S.M(n, f) - S.M(n, f - 1))) > 1e-7:
                if n == "nj_ema" and 1428 <= f <= 1464:
                    allowed += 1
                else:
                    viol.append((n, f))
    R["delta0_1308_1667"] = {"objects": len(names), "violations": viol[:10], "n_violations": len(viol),
                             "allowed_collapse_window_changes": allowed, "pass": not viol}
    R["pass"] = all(v["pass"] for v in R["build_table"].values()) and R["delta0_1308_1667"]["pass"]
    return R


BODY_SKIP = ("hero_ear", "hero_tail", "hero_hair", "hero_ahoge", "hero_lock", "hero_cord", "hero_bead", "hero_sleeve",
             "hero_cuff", "hero_lid", "hero_mouth", "hero_jaw", "hero_kojiri")


def ears(S):
    R = {}
    body = [n for n in S.LV if n.startswith("hero_") and not n.startswith(BODY_SKIP)]
    ear = ["hero_ear_l", "hero_ear_r"]
    tail = [n for n in S.LV if n.startswith("hero_tail")]

    import act12                                    # v4.2: a moving hold (act12.MOVING_HOLD) is a hold, not the next action
    mh = {g for a_, b_ in act12.MOVING_HOLD for g in range(a_, b_ + 1)}

    def change(names, a, b, skip=()):
        for f in range(a + 1, b):
            if f in skip:
                continue
            if any(np.max(np.abs(S.M(n, f) - S.M(n, f - 1))) > 1e-5 for n in names):
                return f

    def change_rel(names, parent, a, b):
        """v4.2: first frame where the ears move on the head (their own flick) - not just carried by a head that moves,
        e.g. in a moving hold"""
        def rel(n, f):
            return np.linalg.inv(S.M(parent, f)) @ S.M(n, f)
        for f in range(a + 1, b):
            if any(np.max(np.abs(rel(n, f) - rel(n, f - 1))) > 1e-5 for n in names):
                return f

    def tail_change(a, b):
        """first frame where the tail motion changes character (amplitude / phase step), not just its steady sway"""
        prev = None
        for f in range(a + 1, b):
            d = np.array([np.max(np.abs(S.M(n, f) - S.M(n, f - 1))) for n in tail])
            if prev is not None and np.max(np.abs(d - prev)) > 0.004:
                return f
            prev = d
    rows = {}
    for cid, a, b in (("B01", 360, 396), ("B07", 600, 624), ("B16", 1008, 1056)):
        fb = change(body, a, b, mh)
        fe = change_rel(ear, "hero_head", a, b)
        ft = tail_change(a, b)
        lead_frame = fe if fe is not None else ft          # ears are the measured signal (the tail sways on the beat grid)
        rows[cid] = {"body_first_change": fb, "ear_first_change": fe, "tail_first_change": ft,
                     "lead_frames": fb - lead_frame, "pass": 2 <= fb - lead_frame <= 4}
    R["lead"] = rows
    # C15: one ear keeps pointing at MUTE until 1752
    side = anim.ZAN_EAR_SIDE
    errs = []
    for f in range(1680, 1752):
        m = S.M(f"hero_ear_{side}", f)
        d = m[:3, :3] @ np.array([0, 1, 0])
        d[2] = 0
        tgt = S.M("enemy_chest_L", f)[:3, 3] - m[:3, 3]
        tgt[2] = 0
        c = np.dot(d, tgt) / (np.linalg.norm(d) * np.linalg.norm(tgt))
        errs.append(math.degrees(math.acos(max(-1, min(1, c)))))
    back = []
    for f in (1755, 1760):
        m = S.M(f"hero_ear_{side}", f)
        hd = S.M("hero_head", f)
        back.append(round(math.degrees(math.acos(max(-1, min(1, float(np.dot(m[:3, 1] / np.linalg.norm(m[:3, 1]), hd[:3, 1] / np.linalg.norm(hd[:3, 1]))))))), 1))
    R["zanshin_ear"] = {"ear": side, "max_yaw_error_deg_1680_1751": round(max(errs), 2), "ear_vs_head_forward_after_deg": back,
                        "pass": max(errs) <= 15.0}
    R["pass"] = all(r["pass"] for r in rows.values()) and R["zanshin_ear"]["pass"]
    return R


def measure(S):
    anim.set_local_verts({n: v for n, v in S.LV.items()})
    anim.init_refs()
    if anim.ZAN_EAR_SIDE is None:
        anim.char_state(600)
    return {"halo": halo(S), "enso": enso(S), "naijin": naijin(S), "ears": ears(S)}


if __name__ == "__main__":
    bpy.ops.wm.open_mainfile(filepath=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "finisher_previs.blend"))
    R = measure(K.Sampler(bpy))
    print(json.dumps(R, indent=1, ensure_ascii=False, default=str))
