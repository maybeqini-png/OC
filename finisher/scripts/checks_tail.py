"""v4.2 tail acceptance (brief v4.2 section 5), measured on the baked .blend (frame_set + matrix_world, real meshes).

1 direction: every tail joint (hero_tail_0..6 origins + tip) at least 0.02 m behind the rearmost point of the pelvis
  mesh, pelvis-local y, all 1800 frames except B08-B09 633-719, where the main window asked for the tail to come round
  her side and lie on the floor along her thigh (measured separately as 2b).
2 no intersection: BVH overlap of the tail meshes (7 segments + root stub) with her body, sleeves, hair, sword,
  scabbard, sageo cord, beads (every visible object), and with every scene object she touches somewhere in the film
  (MUTE's body / armour / axe, the plaza meshes = ground, steps, haiden pillars, the lantern / bell / ema, the bead
  fragments, the inner sanctuary's floor boards, pillars, walls, ema, stand ...), every frame; floor: lowest tail vertex
  vs the ground plane (plaza z = 0, naijin lacquer z = 0.04 = the frozen wave's crest).
2b B08-B09 on the floor: from 651 (4 frames after her body stops) the segments on the floor and the tip touch the
  ground (lowest vertex 0..5 mm above it) and stay still until the B10 cut.
3 visible: tail-only id pass (render.py tailid) pixel share; B08 / B09: the tip itself is in frame and not covered.
4 B05 flick, 5 A07 hold, 6 E4 puff, 7 follow-through (tail stops 2-4 frames after the body), + shape and C15 info.
"""
import os
import math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import timeline as T
import tail42

BODY_SKIP = ("hero_ear", "hero_tail", "hero_hair", "hero_ahoge", "hero_lock", "hero_cord", "hero_bead", "hero_sleeve",
             "hero_cuff", "hero_lid", "hero_mouth", "hero_jaw", "hero_kojiri")     # = checks41 (ears lead)
FOLLOW = {"B01": (360, 396, None), "B05": (540, 576, 564), "B08": (632, 672, None), "B16": (1008, 1056, None)}
# (B05: the flick (564) is its own act; B08: she slumps at 647, the tail settles on the floor)
# body stop = the last body change followed by >= 4 still frames (B01's body still moves at 396, B02's first frame);
# the tail is followed until the next body change, the next cut or the next acted tail event, whichever comes first
VIS = {"A03": [120, 144, 167], "A04_first": [168], "A07": [336], "B05": list(range(561, 571)),
       "B08": [651, 660, 671], "B09": [680, 700, 719]}
SLUMP_EXEMPT = (tail42.SLUMP[0] + 1, tail42.SLUMP[1])          # 633-719: the side / floor pose (item 2b)
FLOOR_FROM = tail42.SLUMP_REST + 4                              # 651


def _bvh(wv, polys):
    return BVHTree.FromPolygons([Vector(v) for v in wv], polys)


def measure(S, O):
    sc, objs = S.sc, S.objs
    segs = [f"hero_tail_{i}" for i in range(tail42.N)]
    tail = segs + ["hero_tail_root"]
    obst = sorted(n for n in S.LV if n.startswith(tail42.OBSTACLE_PREFIX) and not n.startswith(tail42.OBSTACLE_SKIP))
    body = [n for n in S.LV if n.startswith("hero_") and not n.startswith(BODY_SKIP)]
    env = [n for n in S.LV if n.startswith("env_layer")]
    scene = sorted(n for n in S.LV if n.startswith(tail42.SCENE_PREFIX))
    bsph = {}                                       # local bounding sphere (centre, radius) for a quick distance filter
    for n in scene + env:
        lv = S.LV[n][:, :3]
        c = lv.mean(axis=0) if len(lv) else np.zeros(3)
        bsph[n] = (np.append(c, 1.0), float(np.max(np.linalg.norm(lv - c, axis=1))) if len(lv) else 0.0)
    env_cache = {}

    def env_bvh_at():
        key = tuple(np.round(np.concatenate([np.array(objs[n].matrix_world).ravel() for n in env]), 6))
        if key not in env_cache:
            vs, fs = [], []
            for n in env:
                M = np.array(objs[n].matrix_world)
                if abs(np.linalg.det(M[:3, :3])) < 1e-9:
                    continue
                off = len(vs)
                vs.extend((S.LV[n] @ M.T)[:, :3].tolist())
                fs.extend(tuple(i + off for i in p) for p in S.POLY[n])
            env_cache.clear()
            env_cache[key] = BVHTree.FromPolygons([Vector(v) for v in vs], fs) if fs else None
        return env_cache[key]
    tip_local = np.array([0.0, 0.0, -tail42.SEG, 1.0])
    scene_hits, floor2b, still2b, prev2b = [], {}, 0.0, None
    margin_ex = (1e9, None)

    margin_min, margin_at = 1e9, None
    hits, floor_hits, env_hits, pairs = [], [], [], 0
    lowest = (1e9, None)
    tipL, tipW, puff, bodyM, tailM = {}, {}, {}, {}, {}
    win = set()
    for a, b, _ in FOLLOW.values():
        win |= set(range(a - 1, b + 10))
    for g in range(T.NFRAMES):
        sc.frame_set(g)
        P = np.array(objs["hero_pelvis"].matrix_world)
        Pi = np.linalg.inv(P)
        Ms = {n: np.array(objs[n].matrix_world) for n in tail}
        # 1 joints behind the pelvis
        exempt = SLUMP_EXEMPT[0] <= g < SLUMP_EXEMPT[1]
        tw = Ms[segs[-1]] @ tip_local
        tl = Pi @ tw
        for i, y in [(i, (Pi @ Ms[n][:, 3])[1]) for i, n in enumerate(segs)] + [("tip", tl[1])]:
            m = (tail42.BACK_Y - 0.02) - y
            if exempt:
                if m < margin_ex[0]:
                    margin_ex = (m, (g, i))
            elif m < margin_min:
                margin_min, margin_at = m, (g, i)
        tipL[g], tipW[g] = tl[:3], tw[:3]
        puff[g] = float(np.linalg.norm(Ms[segs[0]][:3, 0]) / max(1e-9, np.linalg.norm(P[:3, 0])))
        # 2 intersections
        twv = [((S.LV[n] @ Ms[n].T)[:, :3], S.POLY[n]) for n in tail]
        allv, allf = [], []
        for v_, f_ in twv:
            off = len(allv)
            allv.extend(v_.tolist())
            allf.extend(tuple(i + off for i in p) for p in f_)
        tb = _bvh(allv, allf)
        zmin = min(float(v_[:, 2].min()) for v_, _ in twv)
        fz = 0.04 if g >= 1188 else 0.0
        if zmin - fz < lowest[0]:
            lowest = (zmin - fz, g)
        if zmin <= fz:
            floor_hits.append(g)
        for n in obst:
            M = np.array(objs[n].matrix_world)
            if abs(np.linalg.det(M[:3, :3])) < 1e-9:
                continue
            pairs += 1
            ob_ = _bvh((S.LV[n] @ M.T)[:, :3], S.POLY[n])
            if tb.overlap(ob_):
                hits.append((g, n))
        eb = env_bvh_at()
        if eb is not None and tb.overlap(eb):
            env_hits.append(g)
        tc = np.mean(np.concatenate([v_ for v_, _ in twv]), axis=0)
        trad = 0.7
        for n in scene:
            M = np.array(objs[n].matrix_world)
            if abs(np.linalg.det(M[:3, :3])) < 1e-9:
                continue
            c, r = bsph[n]
            if np.linalg.norm((M @ c)[:3] - tc) > trad + r * max(np.linalg.norm(M[:3, :3], axis=0)):
                continue
            pairs += 1
            if tb.overlap(_bvh((S.LV[n] @ M.T)[:, :3], S.POLY[n])):
                scene_hits.append((g, n))
        if FLOOR_FROM <= g < SLUMP_EXEMPT[1]:
            floor2b[g] = [round(float(v_[:, 2].min()), 4) for v_, _ in twv[3:7]] + [round(float(tw[2] - tail42.RAD[-1] * puff[g]), 4)]
            cur = np.concatenate([Ms[n].ravel() for n in tail])
            if prev2b is not None:
                still2b = max(still2b, float(np.max(np.abs(cur - prev2b))))
            prev2b = cur
        if g in win:
            bodyM[g] = np.concatenate([np.array(objs[n].matrix_world).ravel() for n in body])
            tailM[g] = np.concatenate([Ms[n].ravel() for n in tail])
    R = {}
    R["1_direction"] = {"min_margin_m": round(margin_min, 4), "at": list(margin_at) if margin_at else None,
                        "rule": "joint y <= pelvis back (%.4f) - 0.02 m, pelvis space" % tail42.BACK_Y,
                        "pass": bool(margin_min >= 0.0)}
    R["1_direction"]["exempt_B08_B09"] = {"frames": list(SLUMP_EXEMPT), "min_margin_m": round(margin_ex[0], 4),
                                          "at": list(margin_ex[1]) if margin_ex[1] else None,
                                          "note": "side / floor pose asked by the main window (2b)"}
    R["2_no_intersection"] = {"frames": T.NFRAMES, "object_pairs_tested": pairs, "obstacle_objects": len(obst),
                              "scene_objects": len(scene) + len(env),
                              "hits": [list(h) for h in hits[:20]], "frames_with_hits": len({g for g, _ in hits}),
                              "scene_hits": [list(h) for h in scene_hits[:20]],
                              "frames_with_scene_hits": len({g for g, _ in scene_hits}),
                              "floor_contact_frames": floor_hits[:20], "lowest_clearance_above_floor_m": round(lowest[0], 4),
                              "lowest_at": lowest[1], "plaza_mesh_contact_frames": env_hits[:20],
                              "plaza_mesh_contact_count": len(env_hits),
                              "plaza_mesh_contact_range": [min(env_hits), max(env_hits)] if env_hits else None,
                              "pass": not hits and not floor_hits and not scene_hits and not env_hits}
    lows = [v for g in floor2b for v in floor2b[g]]
    tipb = [floor2b[g][-1] for g in floor2b]
    R["2b_B08_B09_floor"] = {"frames": [FLOOR_FROM, SLUMP_EXEMPT[1] - 1],
                             "lowest_vertex_above_ground_m_segments_3_6": [min(floor2b[g][k] for g in floor2b) for k in range(4)],
                             "highest_lowest_vertex_m_segments_3_6": [max(floor2b[g][k] for g in floor2b) for k in range(4)],
                             "tip_cap_bottom_above_ground_m": [round(min(tipb), 4), round(max(tipb), 4)],
                             "max_matrix_change_651_719": round(still2b, 7),
                             "pass": bool(lows and min(lows) > 0.0 and max(lows) <= 0.005 and still2b < 1e-6)}
    # 3 visibility (tail-only id pass)
    from PIL import Image
    vis = {}
    for k, fr in VIS.items():
        for g in fr:
            p = os.path.join(O, "passes", "tailid", f"tailid_{g:04d}.png")
            if not os.path.exists(p):
                vis[g] = None
                continue
            a = np.asarray(Image.open(p).convert("RGB")).astype(int)
            m = (a[..., 0] > 128) & (a[..., 1] > 128) & (a[..., 2] < 100)
            vis[g] = round(100.0 * float(m.mean()), 3)
    ok3 = all(vis.get(g) is not None and vis[g] >= 0.3 for g in VIS["A03"] + VIS["B05"]) and (vis.get(336) or 0) > 0
    from bpy_extras.object_utils import world_to_camera_view
    tipvis = {}
    for g in VIS["B08"] + VIS["B09"]:
        p = os.path.join(O, "passes", "tailid", f"tailid_{g:04d}.png")
        if not os.path.exists(p):
            tipvis[g] = None
            continue
        a = np.asarray(Image.open(p).convert("RGB")).astype(int)
        m = (a[..., 0] > 128) & (a[..., 1] > 128) & (a[..., 2] < 100)
        sc.frame_set(g)
        q = world_to_camera_view(sc, sc.camera, Vector(tipW[g]))
        h, w = m.shape
        x, y = int(q.x * w), int((1 - q.y) * h)
        inside = 0 <= q.x <= 1 and 0 <= q.y <= 1
        wnd = m[max(0, y - 4): y + 5, max(0, x - 4): x + 5] if inside else np.zeros((1, 1), bool)
        tipvis[g] = {"tail_px": int(m.sum()), "tip_px": [x, y], "tip_in_frame": bool(inside), "tip_visible": bool(wnd.any())}
    ok3b = all(v is not None and v["tip_visible"] for v in tipvis.values())
    R["3_visible"] = {"percent": vis, "B08_B09_tip": tipvis,
                      "note": "A03 is 108-167 (the cut table's 168 is the first frame of A04, a face close-up "
                      "with the hips out of frame); A03 and B05 >= 0.3 %, A07 336 > 0; B08 / B09: tail id pixels at the "
                      "projected tip (9x9 px window)", "pass": bool(ok3 and ok3b)}
    # 4 B05 flick: lateral tip travel (pelvis x) 561-570
    xs = [tipL[g][0] for g in range(561, 571)]
    R["4_B05_flick"] = {"tip_lateral_travel_m": round(max(xs) - min(xs), 4), "pass": bool(max(xs) - min(xs) >= 0.15)}
    # 5 A07: tip still 339-360
    sp = max(float(np.linalg.norm(tipW[g] - tipW[g - 1])) for g in range(339, 361))
    R["5_A07_hold"] = {"max_tip_step_m_339_360": round(sp, 6), "pass": bool(sp < 1e-6)}
    # 6 E4 puff
    on = next((g for g in range(590, 700) if puff[g] >= 1.4999), None)
    full_end = max((g for g in range(600, 950) if puff[g] >= 1.4999), default=None)
    back = next((g for g in range(852, 1000) if puff[g] <= 1.001), None)
    dec = all(puff[g] <= puff[g - 1] + 1e-6 for g in range(853, 913))
    R["6_puff"] = {"x1.5_from": on, "x1.5_until": full_end, "back_to_1_at": back, "monotonic_852_912": dec,
                   "radius_scale_at": {g: round(puff[g], 3) for g in (605, 606, 607, 608, 700, 851, 852, 870, 890, 911, 912)},
                   "note": "852-912 on the ika-mimi curve, sampled on B13's 3s grid like the ears (first step down at 855)",
                   "pass": on is not None and on <= 608 and full_end is not None and 851 <= full_end <= 854
                   and back is not None and 905 <= back <= 912 and dec}
    # 7 follow-through
    import act12
    MH_ = {g for a_, b_ in act12.MOVING_HOLD for g in range(a_, b_ + 1)}
    rows = {}
    for cid, (a, b, ev) in FOLLOW.items():
        def bchg(g):                                # v4.2: moving-hold frames (act12.MOVING_HOLD) count as a hold
            return g not in MH_ and g in bodyM and g - 1 in bodyM and np.max(np.abs(bodyM[g] - bodyM[g - 1])) > 1e-5
        bch = [g for g in range(a + 1, b) if bchg(g)]
        bstop = bch[-1]
        while any(bchg(g) for g in range(bstop + 1, bstop + 4)):        # the body has not stopped yet (continues <= 3 frames on)
            bstop = next(g for g in range(bstop + 1, bstop + 4) if bchg(g))
        nxt = next((g for g in range(bstop + 1, b + 10) if bchg(g)), b + 10)
        cut_next = next((c[1] for c in T.CUTS if c[1] > bstop), T.NFRAMES)
        end = min(nxt, cut_next, ev or T.NFRAMES)
        tch = [g for g in range(bstop + 1, end) if np.max(np.abs(tailM[g] - tailM[g - 1])) > 1e-5]
        tstop = tch[-1] if tch else None
        lag = (tstop - bstop) if tstop is not None else None
        rows[cid] = {"body_stops": bstop, "window_end": end, "tail_stops": tstop, "lag_frames": lag,
                     "pass": lag is not None and 2 <= lag <= 4}
    R["7_follow"] = {"cuts": rows, "pass": all(r["pass"] for r in rows.values())}
    # info: relaxed shape (A06, standing still) and A03 sway, C15 tip events
    g = 260
    sc.frame_set(g)
    P = np.array(objs["hero_pelvis"].matrix_world)
    Pi = np.linalg.inv(P)
    J = [(Pi @ np.array(objs[n].matrix_world)[:, 3])[:3] for n in segs] + [tipL[g]]
    t23 = tail42.N * 2.0 / 3.0                                  # the point at 2/3 of the length
    q = J[int(t23)] + (t23 - int(t23)) * (J[int(t23) + 1] - J[int(t23)])
    d = q - J[0]
    knee = (Pi @ np.array(objs["hero_l_shin"].matrix_world)[:, 3])[2]
    thigh = (Pi @ np.array(objs["hero_l_thigh"].matrix_world)[:, 3])[2]
    R["shape_relaxed_A06_260"] = {"first_two_thirds_deg_from_vertical": round(math.degrees(math.atan2(math.hypot(d[0], d[1]), -d[2])), 1),
                                  "tip_height_m": round(float(J[-1][2] + P[2, 3]), 3), "knee_height_m": round(float(knee + P[2, 3]), 3),
                                  "mid_thigh_height_m": round(float((knee + thigh) / 2 + P[2, 3]), 3),
                                  "tip_behind_pelvis_back_m": round(float(tail42.BACK_Y - J[-1][1]), 3),
                                  "tip_higher_than_lowest_joint_m": round(float(J[-1][2] - min(j[2] for j in J)), 3)}
    xs = np.array([tipL[g][0] for g in range(108, 168)])
    odd = [g for g in range(109, 168, 2) if np.linalg.norm(tipL[g] - tipL[g - 1]) > 1e-6]
    zc = [g for g in range(109, 168) if (xs[g - 108] - xs.mean()) * (xs[g - 109] - xs.mean()) < 0]
    R["A03_sway"] = {"lateral_range_m": round(float(xs.max() - xs.min()), 3), "changes_on_odd_frames": odd[:10],
                     "zero_crossings": zc, "period_s_estimate": round(2 * float(np.mean(np.diff(zc))) / T.FPS, 2) if len(zc) > 1 else None}
    ev, prev = 0, False
    for g in range(1681, 1752):
        mv = np.linalg.norm(tipL[g] - tipL[g - 1]) > 1e-3
        ev += 1 if (mv and not prev) else 0
        prev = mv
    R["C15_tip_events"] = ev
    R["pass"] = bool(all(v["pass"] for k, v in R.items() if isinstance(v, dict) and "pass" in v))
    return R
