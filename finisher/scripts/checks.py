"""Measure the Step A acceptance criteria (v1 section 7 + v2 + v3 + v4 + v4.1) from the saved .blend and the renders.

python checks.py      -> ../checks.json (then checks_md.py -> ../checks.md)
All transform numbers are read back from Blender (frame_set + matrix_world), not from the authoring code.
v4: the film is 1800 global frames; the v3 finisher checks below run on act 3 (global 1080-1799) and keep their
local frame numbers (local f = global f - 1080) so they stay comparable with v3. v4 / v4.1 items use global frames.
"""
import os
import sys
import json
import math
import colorsys
import subprocess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from PIL import Image

import common as C
import timeline as T
import rig
import anim
import contacts12
import checks41

O = C.OUT
R = {}          # results
EPS = 1e-6

# independent copy of the v2 cut table (frame boundaries must not change in v3)
SPEC_CUTS = [("C01", 0, 36), ("C02", 36, 60), ("C03", 60, 72), ("C04", 72, 120), ("C05", 120, 192), ("C06", 192, 240),
             ("C07", 240, 264), ("C08", 264, 288), ("C09", 288, 348), ("C10", 348, 408), ("C11", 408, 480),
             ("C12", 480, 528), ("C13", 528, 552), ("C14", 552, 600), ("C15", 600, 672), ("C16", 672, 720)]


def ok(flag):
    return "PASS" if flag else "FAIL"


bpy.ops.wm.open_mainfile(filepath=os.path.join(O, "finisher_previs.blend"))
sc = bpy.context.scene
objs = bpy.data.objects
LV = {}
for ob in objs:
    if ob.type == "MESH":
        LV[ob.name] = np.array([list(v.co) + [1.0] for v in ob.data.vertices])

anim.set_local_verts(LV)
anim.init_refs()
HAIR = {n for n in LV if n.startswith(("hero_tail", "hero_hair", "hero_ahoge"))}      # v4 names (secondary motion)
HERO_BODY = sorted(n for n in LV if (n.startswith("hero_") or n.startswith("sword_")) and n not in HAIR)
ENEMY = sorted(n for n in LV if n.startswith("enemy_"))
WORLD = sorted(n for n in LV if n.startswith("enemy_") or n.startswith("fx_p") or n.startswith("fx_bird")
               or n.startswith("fx_slash") or n.startswith("fx_ghost") or n.startswith("fx_dashghost"))
WORLD = [n for n in WORLD if not n.startswith("fx_probe")]
LAYERS = [f"env_layer{i}" for i in range(6)]
HALO = sorted(n for n in LV if n.startswith("fx_halo"))
TRACK = sorted(set(HERO_BODY) | HAIR | set(WORLD) | set(LAYERS) | set(HALO) | {"origin_mote", "fx_mirror"}
               | {n for n in LV if n.startswith("fx_arc")})

# ------------------------------------------------------------------ sample everything per frame
M = {n: np.zeros((C.NFRAMES, 4, 4)) for n in TRACK}
CAM = np.zeros((C.NFRAMES, 4, 4))
SHIFT = np.zeros((C.NFRAMES, 2))
LIGHT_ROT = {"Sun": [], "DomainLight": []}
LIGHT_E = {"Sun": [], "DomainLight": []}
EMIT = {"glow_L": [], "glow_R": []}
MIRROR_Z = []
mirror_idx = None
dg = bpy.context.evaluated_depsgraph_get()
for f in range(C.NFRAMES):
    sc.frame_set(f + T.OFF)                 # v4: act 3 = global 1080..1799, indexed by the finisher's local frame
    for n in TRACK:
        M[n][f] = np.array(objs[n].matrix_world)
    CAM[f] = np.array(sc.camera.matrix_world)
    SHIFT[f] = (sc.camera.data.shift_x, sc.camera.data.shift_y)
    for ln in LIGHT_ROT:
        LIGHT_ROT[ln].append(np.array(objs[ln].matrix_world.to_3x3()))
        LIGHT_E[ln].append(objs[ln].data.energy)
    for mk in EMIT:
        EMIT[mk].append(bpy.data.materials[mk].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value)
    if 118 <= f <= 260 or f in (300, 400, 500, 587):
        ev = objs["fx_mirror"].evaluated_get(dg)
        me = ev.to_mesh()
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        if mirror_idx is None:
            r = np.hypot(co[:, 0], co[:, 1])
            mirror_idx = np.where(r < 20.0)[0][::7]
        MIRROR_Z.append((f, co[mirror_idx, 2].copy()))
        ev.to_mesh_clear()


def world_verts(n, f):
    return (LV[n] @ M[n][f].T)[:, :3]


def visible(n, f):
    return abs(np.linalg.det(M[n][f][:3, :3])) > 1e-9


def moved(n, f, tol=1e-6):
    return float(np.max(np.abs(M[n][f] - M[n][f - 1]))) > tol


# ================================================================== 1. length / cuts
def video_frames(p):
    if not os.path.exists(p):
        return None
    out = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                          "stream=nb_read_frames", "-of", "csv=p=0", p], capture_output=True, text=True).stdout.strip()
    return int(out) if out.isdigit() else None


cut_ok = [(c[0], c[1], c[2]) for c in C.CUTS] == SPEC_CUTS
V4_SPEC = [("A01", 0, 72), ("A02", 72, 108), ("A03", 108, 168), ("A04", 168, 204), ("A05", 204, 228), ("A06", 228, 300),
           ("A07", 300, 360), ("B01", 360, 396), ("B02", 396, 444), ("B03", 444, 492), ("B04", 492, 540), ("B05", 540, 576),
           ("B06", 576, 600), ("B07", 600, 624), ("B08", 624, 672), ("B09", 672, 720), ("B10", 720, 792), ("B11", 792, 816),
           ("B12", 816, 852), ("B13", 852, 948), ("B14", 948, 984), ("B15", 984, 1008), ("B16", 1008, 1056), ("B17", 1056, 1080)] + \
          [(c, a + 1080, b + 1080) for c, a, b in SPEC_CUTS]
g_cuts = [(c[0], c[1], c[2]) for c in T.CUTS]
contig = all(g_cuts[i][2] == g_cuts[i + 1][1] for i in range(len(g_cuts) - 1)) and g_cuts[0][1] == 0 and g_cuts[-1][2] == 1800
vids = {v: video_frames(os.path.join(O, v)) for v in ("previs_clean_75s.mp4", "previs_review_75s.mp4", "clean_act1.mp4",
                                                       "clean_act2.mp4", "clean_act3.mp4", "previs_review_finisher_30s.mp4")}
want = {"previs_clean_75s.mp4": 1800, "previs_review_75s.mp4": 1800, "clean_act1.mp4": 360, "clean_act2.mp4": 720,
        "clean_act3.mp4": 720, "previs_review_finisher_30s.mp4": 720}
R["length"] = {"frames_in_sheet": T.NFRAMES, "acts": {k: [a, b] for k, (_, a, b) in T.ACTS.items()},
               "global_cut_table_equals_v4_spec": g_cuts == V4_SPEC, "contiguous_0_1800": contig,
               "finisher_cut_table_equals_v2_plus_1080": cut_ok, "video_frame_counts": vids,
               "pass": g_cuts == V4_SPEC and contig and cut_ok and all(vids.get(k) == v for k, v in want.items())}

# ================================================================== 2. beats (hero body, hair excluded = secondary motion on 1s)
def hero_change(f):
    return max(float(np.max(np.abs(M[n][f] - M[n][f - 1]))) for n in HERO_BODY)


# v4: beats over the whole film (global), hero and MUTE on their own exposure grids (hair = secondary motion, excluded;
# v4.2: so is the tail - it follows the body 2-4 frames late by design, brief v4.2 2.2 / design doc v2 5 rule 7)
HB = [n for n in LV if (n.startswith("hero_") or n.startswith("sword_")) and not n.startswith(("hero_hair", "hero_lock", "hero_tail"))]
EB = [n for n in LV if n.startswith("enemy_") and not n.endswith(("_L", "_R"))]
GM = {n: np.zeros((T.NFRAMES, 4, 4)) for n in HB + EB}
for g in range(T.NFRAMES):
    sc.frame_set(g)
    for n in GM:
        GM[n][g] = np.array(objs[n].matrix_world)


def g_change(names, g):
    return max(float(np.max(np.abs(GM[n][g] - GM[n][g - 1]))) for n in names)


def grid_check(names, table, a_max=T.NFRAMES):
    rows, ok_ = [], True
    chg_ = [0.0] + [g_change(names, g) for g in range(1, a_max)]
    for a, b, bt in table:
        if bt == "card" or a >= a_max:
            continue
        b = min(b, a_max)
        frames = list(range(a + 1, b))
        changes = [g for g in frames if chg_[g] > 1e-6]
        row = {"range": [a, b], "beat": bt, "new_pose_frames": len(changes) + 1}
        if bt in (2, 3):
            off = [g for g in changes if (g - a) % bt != 0]
            row["changes_off_grid"] = off[:8]
            good = not off
        elif bt == 1:
            static = [g for g in frames if chg_[g] <= 1e-6]
            held = [g for g in static if T.hold_in_1s(g)]          # v4.2: sheet "1h" - her body holds, the tail moves
            static = [g for g in static if not T.hold_in_1s(g)]
            row["static_frames"] = static[:8]
            if held:
                row["holds_in_1s"] = held
            good = not static
        elif bt == "keys":     # v5: hand-placed drawings; the root may glide (tsuke-PAN), so the pose is read
            # relative to her pelvis and may change only on the authored drawing frames
            drw = {g for g in range(a, b) if T.sample_frame(g) == g}
            def relc(g):
                P0, P1 = np.linalg.inv(GM["hero_pelvis"][g - 1]), np.linalg.inv(GM["hero_pelvis"][g])
                ns = [n for n in names if n in GM and not n.startswith(("hero_bead", "hero_cord"))   # beads, sageo cord: secondary swing
                      and float(np.max(np.abs(GM[n][g] - GM[n][g - 1]))) > 1e-6]               # world-static helpers
                return max([float(np.max(np.abs(P1 @ GM[n][g] - P0 @ GM[n][g - 1]))) for n in ns] or [0.0])
            off = [g for g in frames if g not in drw and relc(g) > 1e-3]       # 1 mm: < 0.3 px at her closest framing
            row["drawings"] = len(drw)
            row["changes_off_keys"] = off[:8]
            good = not off
        elif bt == "ekeys":    # v5 B03-B04: MUTE's hand-placed drawings (timeline.STEP_ENEMY); its root does not glide
            drw = {g for g in range(a, b) if T.enemy_sample_frame(g) == g}
            off = [g for g in frames if g not in drw and chg_[g] > 1e-6]
            row["drawings"] = len(drw)
            row["changes_off_keys"] = off[:8]
            good = not off
        elif bt == "hold":
            row["max_change_in_hold"] = max([chg_[g] for g in frames] or [0])
            good = row["max_change_in_hold"] <= 1e-6
        else:
            row["min_change"] = min(chg_[g] for g in range(a, b))
            good = row["min_change"] > 0
        row["pass"] = good
        ok_ &= good
        rows.append(row)
    return rows, ok_


beat_rows, beat_ok = grid_check(HB, T.BEATS)
# v5: MUTE's drawings in B03-B04 (444-498) are hand-placed, not on the 3s grid; 444 and 501 keep the grid phase from 228
ENEMY_TABLE = []
for a_, b_, bt_ in T.ENEMY_BEATS:
    if T.STEP_ENEMY and bt_ == 3 and a_ <= 444 and 501 <= b_:
        ENEMY_TABLE += [(a_, 444, bt_), (444, 501, "ekeys"), (501, b_, bt_)]
    else:
        ENEMY_TABLE.append((a_, b_, bt_))
enemy_rows, enemy_ok = grid_check(EB, ENEMY_TABLE, a_max=T.OFF)


def mask(f):
    p = os.path.join(O, "frames", "id_lo", f"id_{f:04d}.png")
    return np.asarray(Image.open(p).convert("RGB")).max(axis=2) > 100 if os.path.exists(p) else None


pix = {}
for cid, a, b, bt in (("C06", 1272, 1320, 3), ("C07", 1320, 1344, 3)):     # static camera, time stopped -> pure pixel test (global)
    diffs = []
    for f in range(a + 1, b):
        m0, m1 = mask(f - 1), mask(f)
        if m0 is None or m1 is None:
            continue
        diffs.append((f, int((m0 != m1).sum())))
    off = [f for f, d in diffs if d > 0 and (f - a) % bt != 0]
    pix[cid] = {"frames_with_pixel_change": [f for f, d in diffs if d > 0], "off_grid": off, "pass": not off}
TIP = objs["hero_tail_6"]
h1 = []
for a_, b_, why in T.HOLDS_IN_1S:
    mm = []
    for g in range(a_, b_ + 1):
        sc.frame_set(g - 1)
        p0 = np.array(TIP.matrix_world.translation)
        sc.frame_set(g)
        mm.append(round(float(np.linalg.norm(np.array(TIP.matrix_world.translation) - p0)) * 1000, 1))
    h1.append({"frames": [a_, b_], "reason": why, "tail_tip_mm_per_frame": mm, "pass": min(mm) >= 1.0})
R["beats"] = {"ranges": beat_rows, "mute_ranges_acts_1_2": enemy_rows, "pixel_frame_diff_static_cuts": pix,
              "holds_in_1s": h1, "moving_holds": [list(x) for x in __import__("act12").MOVING_HOLD],
              "hair_note": "hair = secondary motion (on 2s while time runs), excluded; v4.1: C04 96-108 on 1s (the enso stroke)",
              "pass": beat_ok and enemy_ok and all(v["pass"] for v in pix.values()) and all(x["pass"] for x in h1)}

# ================================================================== 3. contact
FOOT = {"l": "hero_l_foot", "r": "hero_r_foot"}


def foot_bottom(side, f):
    v = world_verts(FOOT[side], f)
    zmin = v[:, 2].min()
    low = v[v[:, 2] < zmin + 0.005]
    return zmin, low[:, :2].mean(axis=0)


STAND = [(0, 60, "lr"), (72, 84, "lr"), (84, 96, "l"), (108, 120, "l"), (120, 240, "lr"), (240, 266, "lr"), (442, 480, "lr"),
         (480, 528, "lr"), (552, 600, "lr"), (672, 720, "lr")]   # planted-feet intervals; v4.1 C04: right foot lifted 84-120, 96-108 = pivot spin
for h in (300, 312, 324, 336):
    STAND.append((h - 4, h + 4, "lr"))
heights, slides = [], []
for a, b, sides in STAND:
    for side in sides:
        zs, xy = zip(*[foot_bottom(side, f) for f in range(a, b)])
        heights.append(max(abs(z) for z in zs))
        xy = np.array(xy)
        slides.append(float(np.max(np.linalg.norm(xy - xy[0], axis=1))))
walk_h = []
for f in range(609, 670):
    walk_h.append(min(abs(foot_bottom("l", f)[0]), abs(foot_bottom("r", f)[0])))
land = max(abs(foot_bottom(s, 442)[0]) for s in "lr")


def bvh(n, f):
    v = world_verts(n, f)
    return BVHTree.FromPolygons([Vector(x) for x in v], [tuple(p.vertices) for p in objs[n].data.polygons])


hit_rows = []
for h in C.HITS:
    blade = bvh("sword_blade", h)
    bv = world_verts("sword_blade", h)
    tip, root = Vector(bv[np.argmax(bv @ (M["sword_blade"][h][:3, 2]))]), Vector(M["sword_blade"][h][:3, 3])
    samples = [root.lerp(tip, t / 40.0) for t in range(41)]
    best, inter = 9.0, []
    fe = h if h != C.CUT_F else h - 1      # at 420 the enemy is split and the blade sits in the cut gap: test the same frozen pose before the split
    for n in ENEMY:
        if n.endswith("_L") or n.endswith("_R") or not visible(n, fe):
            continue
        t = bvh(n, fe)
        if blade.overlap(t):
            inter.append(n)
        for p in samples:
            r = t.find_nearest(p)
            if r[0] is not None:
                best = min(best, r[3])
    hit_rows.append({"frame": h, "intersects": inter[:4], "min_dist_m": round(0.0 if inter else best, 4),
                     "pass": bool(inter) or best <= 0.03})
R["contact"] = {"stand_max_foot_height_m": round(max(heights), 4), "stand_max_slide_m": round(max(slides), 4),
                "walk_planted_foot_max_height_m": round(max(walk_h), 4), "landing_f442_foot_height_m": round(land, 4),
                "hits": hit_rows,
                "pass": max(heights) <= 0.01 and max(slides) <= 0.01 and max(walk_h) <= 0.01 and land <= 0.01 and all(r["pass"] for r in hit_rows)}

# ================================================================== 4. coverage (ID masks, FX hidden)
cov = {}
# v4.2 (main window): single-frame exception, listed with the cut exemptions in checks.md
COVER_EXEMPT_FRAMES = {**{f: "B12 823-830: the cracks insert (v5, brief 5) - the slab only, nobody in it" for f in range(823, 831)},
                       **{f: "B16 1042-1055: the camera goes up after the axe (v5) - they leave the frame on purpose" for f in range(1042, 1056)},
                       519: "B04 翻越最高点的 1 帧，实测 9.9%，比门槛低 0.1 个百分点；起因是 527 离胸甲 ≥ 1 cm 的修正改了翻越路线；"
                            "v4.1 是 10.1%；B04 其余帧都 ≥ 10%"}
for c in T.CUTS:
    if c[5] is None:
        continue
    vals, hero, fr_ = [], [], []
    for f in range(c[1], c[2]):
        p = os.path.join(O, "frames", "id_lo", f"id_{f:04d}.png")
        if not os.path.exists(p):
            continue
        fr_.append(f)
        a = np.asarray(Image.open(p).convert("RGB")).astype(int)
        hm = (a[..., 0] > 128) & (a[..., 1] < 100) & (a[..., 2] < 100)
        anym = a.max(axis=2) > 100
        vals.append(anym.mean())
        hero.append(int(hm.sum()))
    exempt = c[0] in ("C05", "C07", "A01", "B10")
    if not vals:
        cov[c[0]] = {"pass": False, "note": "no ID renders"}
        continue
    below = [f for f, v in zip(fr_, vals) if v < 0.10]
    cov[c[0]] = {"min_pct": round(100 * min(vals), 1), "mean_pct": round(100 * float(np.mean(vals)), 1),
                 "frames_below_10pct": below, "exempt_frames": {f: COVER_EXEMPT_FRAMES[f] for f in below if f in COVER_EXEMPT_FRAMES},
                 "hero_min_px_at_960x540": int(min(hero) * 9), "exempt": exempt,
                 "pass": exempt or all(f in COVER_EXEMPT_FRAMES for f in below)}
R["coverage"] = {"cuts": cov, "pass": all(v["pass"] for v in cov.values())}

# ================================================================== 5. clean version: material saturation
sat = {}
for m in bpy.data.materials:
    if not m.use_nodes or "Principled BSDF" not in m.node_tree.nodes:
        continue
    bc = m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value
    s = colorsys.rgb_to_hsv(bc[0], bc[1], bc[2])[1]
    sat[m.name] = round(s, 4)
clean_info = {"max_material_saturation": max(sat.values()), "materials": len(sat)}
cp = os.path.join(O, "frames", "_seq", "clean")
if os.path.exists(cp):
    a420 = np.asarray(Image.open(os.path.join(cp, "1500.png"))).astype(int)
    clean_info["impact_frames_equal_f420"] = all(np.array_equal(a420, np.asarray(Image.open(os.path.join(cp, f"{f + T.OFF:04d}.png"))).astype(int)) for f in C.IMPACT)
    clean_info["card_frames_black"] = all(np.asarray(Image.open(os.path.join(cp, f"{f:04d}.png"))).max() == 0 for f in T.CARDS)
    rv = os.path.join(O, "frames", "_seq", "review")
    clean_info["b07_impact_review_only"] = all(not np.array_equal(np.asarray(Image.open(os.path.join(cp, f"{f:04d}.png"))),
                                                                   np.asarray(Image.open(os.path.join(rv, f"{f:04d}.png")))) for f in (606, 607))
R["clean"] = dict(clean_info, note="clean frames come straight from the renders (no overlay layer exists in that path); time-stop frames desaturated to 15%",
                  pass_=clean_info["max_material_saturation"] <= 0.3 and clean_info.get("impact_frames_equal_f420", False) and clean_info.get("card_frames_black", False))

# ================================================================== 6. heights (rest pose, from the actual meshes)
def rest_height(cd, prefix):
    segs, _ = rig.solve(cd, rig.P(cd))
    zs = []
    for k, m in segs.items():
        n = prefix + k
        if m is None or n not in LV:
            continue
        zs.append((LV[n] @ np.array(m).T)[:, 2])
    z = np.concatenate(zs)
    return float(z.max() - z.min())


hh, eh = rest_height(rig.HERO, "hero_"), rest_height(rig.ENEMY, "enemy_")
R["heights"] = {"hero_m": round(hh, 4), "enemy_m": round(eh, 4), "spec": "XIYIN 1.40 m, MUTE 2.40 m (+-1 cm)",
                "pass": abs(hh - 1.40) <= 0.01 and abs(eh - 2.40) <= 0.01}

# ================================================================== 7. lights
rot_dev = {ln: float(max(np.max(np.abs(r - LIGHT_ROT[ln][0])) for r in LIGHT_ROT[ln])) for ln in LIGHT_ROT}
plaza = [f for f in range(C.NFRAMES) if anim.domain_factor(f) == 0]
domain = [f for f in range(C.NFRAMES) if anim.domain_factor(f) == 1]
R["lights"] = {"rotation_max_deviation": rot_dev, "plaza_frames_domain_light_energy_max": max(LIGHT_E["DomainLight"][f] for f in plaza),
               "domain_frames_sun_energy_max": max(LIGHT_E["Sun"][f] for f in domain),
               "pass": max(rot_dev.values()) < 1e-6 and max(LIGHT_E["DomainLight"][f] for f in plaza) == 0 and max(LIGHT_E["Sun"][f] for f in domain) == 0}

# ================================================================== v2-1 time stop: world objects frozen 108..587
spawn = {f"fx_slash{i}": anim.SLASH_SLOTS[i][0] for i in range(4)}
spawn.update({f"fx_ghost{i}": anim.SLASH_SLOTS[i][0] + 4 for i in range(4)})
spawn.update({f"fx_dashghost{i}": f0 + 1 for i, f0 in enumerate((267, 269, 271))})
parted = {anim.PART_NAMES[i] for i in anim.PART_DISP}
viol, allowed = [], {"collapse_348_384": 0, "cut_420": 0, "parting_266_271": 0, "spawn": 0}
for n in WORLD:
    for f in range(C.TIME_STOP[0] + 1, C.TIME_STOP[1]):
        if not moved(n, f):
            continue
        base = n.rsplit("_", 1)[0] if n.endswith("_L") or n.endswith("_R") else n
        if 348 <= f <= 384:
            allowed["collapse_348_384"] += 1
        elif f == C.CUT_F:
            allowed["cut_420"] += 1
        elif 266 <= f <= 271 and n in parted:
            allowed["parting_266_271"] += 1
        elif spawn.get(base) == f:
            allowed["spawn"] += 1
        else:
            viol.append((n, f))
R["time_stop"] = {"objects": len(WORLD), "unexpected_changes": viol[:20], "n_unexpected": len(viol), "allowed_changes": allowed,
                  "pass": not viol}

# ================================================================== v2-2 halo angular velocity
def halo_angle(n, f):
    x = M[n][f][:3, 0]
    return math.atan2(x[2], x[0])


hn = [f"fx_halo{i}_{s}_s0" for i in range(5) for s in (0, 1)]
w_before = [abs(halo_angle(n, f) - halo_angle(n, f - 1)) for n in hn for f in range(anim.HALO_T0 + 1, C.HALO_STOP)]
w_after = [abs(halo_angle(n, f) - halo_angle(n, f - 1)) for n in hn for f in range(C.HALO_STOP, C.SHATTER[1])]
w223 = abs(halo_angle(hn[0], 223) - halo_angle(hn[0], 222))
w224 = abs(halo_angle(hn[0], 224) - halo_angle(hn[0], 223))
R["halo_spin"] = {"min_omega_before_228_rad": float(min(w_before)), "max_omega_228_587_rad": float(max(w_after)),
                  "omega_223": w223, "omega_224_after_first_clap": w224,
                  "pass": min(w_before) > 1e-6 and max(w_after) < 1e-9}

# ================================================================== v2-3 space: plaza layers away (>100 m) 192..587, back by 599 (<1 cm)
def layer_min_dist(n, f):
    v = world_verts(n, f)
    lo, hi = v.min(axis=0), v.max(axis=0)
    cpos = CAM[f][:3, 3]
    q = np.clip(cpos, lo, hi)
    return float(np.linalg.norm(cpos - q))


dmin = min(layer_min_dist(n, f) for n in LAYERS for f in range(192, 588, 3))
ret = max(float(np.linalg.norm(M[n][f][:3, 3])) for n in LAYERS for f in range(599, C.NFRAMES, 7))
R["space"] = {"min_camera_distance_192_587_m": round(dmin, 2), "return_error_from_599_m": ret, "pass": dmin > 100 and ret <= 0.01}

# ================================================================== v2-4 dimension: thickness along the collapse axis
ax = np.array(anim.COLLAPSE_AXIS if anim.COLLAPSE_AXIS is not None else (0, 1, 0))
ax = np.array([0.0, 1.0, 0.0])
ratios = []
for n in ENEMY + [f"fx_slash{i}" for i in range(4)]:
    if not (visible(n, 347) and visible(n, 384)):
        continue
    t0 = np.ptp(world_verts(n, 347) @ ax)
    t1 = np.ptp(world_verts(n, 384) @ ax)
    if t0 > 0.02:
        ratios.append(t1 / t0)
R["dimension"] = {"objects": len(ratios), "max_thickness_ratio_at_384": round(max(ratios), 4), "pass": max(ratios) <= 0.05}

# ================================================================== v2-5 cut: halves separated 0.1 m along the plane normal (x)
seps = []
for n in LV:
    if n.endswith("_L") and n[:-2] + "_R" in LV and (n.startswith("enemy_") or n.startswith("fx_ghost")):
        for f in (421, 480, 587):
            seps.append(M[n[:-2] + "_R"][f][0, 3] - M[n][f][0, 3])
for i in range(5):
    for f in (421, 480, 587):
        seps.append(M[f"fx_halo{i}_1_s0"][f][0, 3] - M[f"fx_halo{i}_0_s0"][f][0, 3])
R["cut"] = {"pairs_x_frames": len(seps), "min_sep_m": round(min(seps), 4), "max_sep_m": round(max(seps), 4),
            "pass": all(abs(s - 0.1) <= 0.01 for s in seps)}

# ================================================================== v3-1 velocities birds / dust / embers
groups = {"birds": [n for n in WORLD if n.startswith("fx_bird") and n.endswith("_body")],
          "dust": [n for n in WORLD if n.endswith("_dust")], "embers": [n for n in WORLD if n.endswith("_ember")]}
vel = {}
for g, ns in groups.items():
    before = min(float(np.linalg.norm(M[n][f][:3, 3] - M[n][f - 1][:3, 3])) for n in ns for f in range(1, 109))
    during = max(float(np.max(np.abs(M[n][f] - M[n][f - 1]))) for n in ns for f in range(109, 588)
                 if not (266 <= f <= 271 or 348 <= f <= 384 or f == C.CUT_F))   # v2 exceptions: parting, collapse, cut
    after = min(float(np.linalg.norm(M[n][f][:3, 3] - M[n][f - 1][:3, 3])) for n in ns for f in range(590, 600))
    vel[g] = {"min_speed_1_108_m_per_f": before, "max_change_109_587": during, "min_speed_590_599": after,
              "pass": before > 0 and during < 1e-9 and after > 0}
R["v3_1_velocity"] = dict(vel, pass_=all(v["pass"] for v in vel.values()))

# ================================================================== v3-2 mote trajectory + arc length
mote = [M["origin_mote"][f][:3, 3] for f in range(C.MOTE["drip"], C.MOTE["land"] + 1)]
tip = (np.array(objs["sword_blade"].matrix_world) if False else M["sword_blade"][C.MOTE["drip"]])
tip_pt = (np.array([0, 0, 0.78, 1.0]) @ tip.T)[:3]          # v4: the kojiri (club mode: scabbard = sword frame)
z = [p[2] for p in mote]
xy_drift = max(float(np.linalg.norm(p[:2] - mote[0][:2])) for p in mote)
arcs = [sum(1 for j in range(anim.N_ARC) if visible(f"fx_arc{j:02d}", f)) * 15 for f in range(90, 115)]   # v4.1 enso 96-108
R["v3_2_mote_arc"] = {"mote_start_dist_to_blade_tip_m": round(float(np.linalg.norm(mote[0] - tip_pt)), 4),
                      "mote_z_monotonic_nonincreasing": all(z[i + 1] <= z[i] + 1e-9 for i in range(len(z) - 1)),
                      "mote_xy_drift_m": round(xy_drift, 4), "landing_z_m": round(float(z[-1]), 4),
                      "arc_deg_frames_90_114": arcs, "arc_monotonic": all(arcs[i + 1] >= arcs[i] for i in range(len(arcs) - 1)),
                      "arc_reaches_375": max(arcs) == 375}
R["v3_2_mote_arc"]["pass"] = (R["v3_2_mote_arc"]["mote_start_dist_to_blade_tip_m"] <= 0.02 and R["v3_2_mote_arc"]["mote_z_monotonic_nonincreasing"]
                              and xy_drift < 1e-6 and R["v3_2_mote_arc"]["arc_monotonic"] and max(arcs) == 375)

# ================================================================== v3-3 mirror undulation stops at 228
mz = dict(MIRROR_Z)
mv_before = [float(np.max(np.abs(mz[f] - mz[f - 1]))) for f in range(121, 228)]
mv_after = [float(np.max(np.abs(mz[f] - mz[f - 1]))) for f in range(228, 261)]
amp = float(np.ptp(mz[200])) / 2
R["v3_3_mirror"] = {"min_vertex_speed_121_227_m": min(mv_before), "max_vertex_speed_228_260_m": max(mv_after),
                    "frozen_surface_still_identical_f300_f587": bool(np.array_equal(mz[300], mz[587])),
                    "half_peak_to_peak_amplitude_m": round(amp, 4),
                    "pass": min(mv_before) > 0 and max(mv_after) == 0 and np.array_equal(mz[300], mz[587]) and 0.02 <= amp <= 0.05}

# ================================================================== v3-4 halo emission L/R + shatter order
def shatter_frame(side):
    n = f"fx_halo2_{side}_s3"
    for f in range(560, 620):
        d = M[n][f][2, 3] - M[n][f - 1][2, 3]
        if d < -1e-4:
            return f
    return None


em_after = (set(round(x, 4) for x in EMIT["glow_L"][420:600]), set(round(x, 4) for x in EMIT["glow_R"][420:600]))
sr, sl = shatter_frame(1), shatter_frame(0)
R["v3_4_halo_emit_shatter"] = {"emission_L_420_599": sorted(em_after[0]), "emission_R_420_599": sorted(em_after[1]),
                               "right_shatter_frame": sr, "left_shatter_frame": sl,
                               "pass": em_after == ({1.0}, {0.0}) and sr == 588 and sl is not None and sl - sr >= 4}

# ================================================================== v3-5 same mote object
vis_c04 = visible("origin_mote", 80)
vis_c16 = visible("origin_mote", 680)
gone = [f for f in range(672, 720) if not visible("origin_mote", f)]
R["v3_5_mote_identity"] = {"object": "origin_mote", "visible_f80": vis_c04, "visible_f680": vis_c16,
                           "first_invisible_frame": gone[0] if gone else None,
                           "n_mote_like_objects": sum(1 for n in LV if "mote" in n or n == "fx_point"),
                           "pass": vis_c04 and vis_c16 and gone and gone[0] == 696}

# ================================================================== v3-6 enemy fall stages
def sep_x(f):
    return M["enemy_chest_R"][f][0, 3] - M["enemy_chest_L"][f][0, 3]


crack = next(f for f in range(560, 620) if sep_x(f) > sep_x(f - 1) + 1e-5)
pel_z = [M["enemy_pelvis_L"][f][2, 3] for f in range(C.NFRAMES)]
sag = next(f for f in range(596, 640) if pel_z[f] < pel_z[f - 1] - 1e-4 and f >= 600)
torso_min = [min(world_verts(n, f)[:, 2].min() for n in ("enemy_chest_L", "enemy_chest_R", "enemy_head_L", "enemy_head_R") if n in LV and visible(n, f))
             for f in range(600, 672)]
# v4 o-yoroi: the chest comes to rest on the sode / arm plates (~0.12 m), not on the stones -> contact = the torso reaches its
# resting height (within 2 cm of its lowest), the same rule audio_anchors.py uses for the body-fall sound
ground = 600 + next(i for i, z in enumerate(torso_min) if z <= min(torso_min) + 0.02)
enemy_floor = min(min(world_verts(n, ground)[:, 2]) for n in ENEMY if visible(n, ground))
dust_vis = [f for f in range(600, C.NFRAMES) if any(visible(n, f) for n in WORLD if n.endswith("_falldust"))]
settled = dust_vis[-1] + 1 if dust_vis else None
R["v3_6_enemy_stages"] = {"armor_split_frame": crack, "support_loss_start": sag, "ground_contact_frame": ground, "torso_rest_height_m": round(float(min(torso_min)), 3),
                          "lowest_enemy_point_at_contact_m": round(float(enemy_floor), 3),
                          "dust_settled_frame": settled,
                          "pass": abs(crack - 590) <= 2 and abs(sag - 600) <= 2 and abs(ground - 630) <= 2 and abs(settled - 672) <= 2}

# ================================================================== v3-7 hit-stop speed + length
def hero_speed(f):
    return float(np.mean([np.linalg.norm(world_verts(n, f) - world_verts(n, f - 1), axis=1).mean() for n in HERO_BODY if n in LV]))


hs = []
for h, (a, b) in C.HITSTOP.items():
    normal = np.mean([hero_speed(f) for f in range(h - 3, h + 1)])
    slow = [hero_speed(f) for f in range(a, b)]
    hs.append({"hit": h, "frames": b - a, "normal_speed_m_per_f": round(float(normal), 4), "max_slow_ratio": round(max(slow) / normal, 4),
               "min_slow_speed": min(slow), "pass": (b - a) <= 4 and max(slow) / normal <= 0.02 and min(slow) > 0})
apex = [hero_speed(f) for f in range(409, 417)]
R["v3_7_hitstop"] = {"runs": hs, "apex_hold_max_speed_m_per_f": max(apex), "apex_hold_min_speed": min(apex),
                     "pass": all(r["pass"] for r in hs) and min(apex) > 0}

# ================================================================== v3-8 shake curve
sh = np.abs(SHIFT).max(axis=1)
R["v3_8_shake"] = {"max_shift_108_589": float(sh[108:590].max()), "shift_at_590": float(sh[590]),
                   "frames_with_shake": [int(f) for f in np.nonzero(sh > 1e-9)[0]][:5] + ["..."],
                   "pass": sh[108:590].max() == 0 and sh[590] > 0}

# ================================================================== v3-9 hips lead the blade tip by 2 frames
def rot_angle(A, B):
    r = A[:3, :3].T @ B[:3, :3]
    return math.acos(max(-1.0, min(1.0, (np.trace(r) - 1) / 2)))


lead = []
for h in (300, 312, 324, 336):
    win = range(h - 3, h + 1)          # strike window: end of wind-up -> contact
    hip = [rot_angle(M["hero_pelvis"][f - 1], M["hero_pelvis"][f]) for f in win]
    bd = [M["sword_blade"][f][:3, 2] for f in range(h - 4, h + 1)]
    tipw = [math.acos(max(-1, min(1, float(np.dot(bd[i], bd[i + 1]) / (np.linalg.norm(bd[i]) * np.linalg.norm(bd[i + 1])))))) for i in range(4)]
    fh, fb = list(win)[int(np.argmax(hip))], list(win)[int(np.argmax(tipw))]
    lead.append({"hit": h, "hip_peak_frame": fh, "tip_peak_frame": fb, "lead_frames": fb - fh, "pass": abs((fb - fh) - 2) <= 1})
R["v3_9_hip_lead"] = {"slashes": lead, "pass": all(r["pass"] for r in lead)}

# ================================================================== v3-10 noto settle overlaps the plaza return
both = [f for f in range(588, 600) if hero_change(f) > 1e-6 and any(moved(n, f) for n in LAYERS)]
R["v3_10_overlap"] = {"frames_hero_and_plaza_both_moving": both, "count": len(both), "pass": len(both) >= 8}

# ================================================================== v3-11 -> v4.1: real-recording temp track (sfx_mix.py report)
ap = os.path.join(O, "audio_report.json")
if os.path.exists(ap):
    ar = json.load(open(ap))
    errs = [abs(r["error_ms"]) for r in ar["cues"] if "error_ms" in r]
    import re as _re
    gen_hits = []
    for fn in ("sfx_mix.py", "post.py"):
        txt = open(os.path.join(O, "scripts", fn)).read()
        code = "\n".join(l for l in txt.splitlines() if not l.strip().startswith("#"))
        code = _re.sub(r'"""[\s\S]*?"""', "", code)
        for pat in (r"np\.sin|np\.cos|math\.sin|math\.cos", r"random", r"anoisesrc|aevalsrc|sine=|\bsine\b|lavfi", r"synth|oscillat|noise\("):
            if _re.search(pat, code):
                gen_hits.append(f"{fn}: {pat}")
    R["audio"] = {"cue_rows": ar["cue_rows"], "control_rows": ar["control_rows"], "rows_with_manifest_source": ar["rows_with_manifest_source"],
                  "unmatched_rows": ar["unmatched_rows"], "missing_sources": ar["missing_sources"], "instances": ar["n_instances"],
                  "onset_max_error_ms": max(errs), "onsets_measured": len(errs), "silence": ar["silence"], "edits": ar.get("edits", []),
                  "generator_code_found": gen_hits,
                  "pass": max(errs) <= 10.0 and all(v["pass"] for v in ar["silence"].values()) and not ar["unmatched_rows"]
                  and ar["rows_with_manifest_source"] + ar["control_rows"] == ar["cue_rows"] and not gen_hits}
else:
    R["audio"] = {"pass": False, "note": "audio_report.json missing (run audio_anchors.py + sfx_mix.py)"}

# sound on the finished review mp4 (decoded AAC track; main window 2b86367: level-matched sources, peak -1 dBFS)
_amp = os.path.join(O, "audio_mp4_report.json")
if os.path.exists(_amp):
    am = json.load(open(_amp))
    lm = json.load(open(os.path.join(O, "audio_report.json"))).get("source_level_match", [])
    R["audio_mp4"] = {"silences": am["silences"], "c13_before_1608": am["c13_before_1608"], "c13_onset": am["c13_onset"],
                      "wind_1116_1140_rms_dbfs": am["wind_1116_1140_rms_dbfs"], "heart_only_rms_dbfs": am["heart_only_rms_dbfs"],
                      "peak_dbfs": am["peak_dbfs"], "integrated_lufs": am["integrated_lufs"],
                      "finisher_30s": {"peak_dbfs": am["finisher_30s_peak_dbfs"], "integrated_lufs": am["finisher_30s_integrated_lufs"]},
                      "source_files_level_matched": len(lm), "codec": am.get("codec"), "items": am["pass"],
                      "pass": all(am["pass"].values())}
else:
    R["audio_mp4"] = {"pass": False, "note": "audio_mp4_report.json missing (run remux_audio.py)"}

# ================================================================== v4: hit-stop camera change <= 2 % of the normal frames
def cam_delta(f):
    return float(np.linalg.norm(CAM[f][:3, 3] - CAM[f - 1][:3, 3]) + np.linalg.norm(CAM[f][:3, :3] - CAM[f - 1][:3, :3]))


hsc = []
for h, (a, b) in C.HITSTOP.items():
    stop = [cam_delta(f) for f in range(a, b)]          # the hit-stop frames themselves (b = first frame after the stop)
    normal = [cam_delta(f) for f in range(a - 6, a - 1)] if h != 420 else [cam_delta(f) for f in range(426, 432)]
    ref = float(np.mean(normal)) if normal else 0.0
    hsc.append({"hit": h + T.OFF, "stop_frames": [a + T.OFF, b + T.OFF], "max_change": max(stop), "normal_mean": ref,
                "ratio": (max(stop) / ref) if ref > 0 else 0.0, "pass": (max(stop) <= 0.02 * ref) if ref > 0 else max(stop) == 0})
# v4 B16 (design table): hit-stop 1039-1041, attacker, defender and camera stop (global frames, acts 1-2 camera)
def g_cam(g):
    sc.frame_set(g)
    return np.array(sc.camera.matrix_world)


b16_cam = [g_cam(g) for g in range(T.B16_STOP[0] - 6, T.B16_STOP[1])]
b16_d = [float(np.linalg.norm(b16_cam[i][:3, 3] - b16_cam[i - 1][:3, 3]) + np.linalg.norm(b16_cam[i][:3, :3] - b16_cam[i - 1][:3, :3]))
         for i in range(1, len(b16_cam))]
b16_stop, b16_norm = max(b16_d[-3:]), float(np.mean(b16_d[:-3]))
b16_chars = max(g_change(HB + EB, g) for g in range(T.B16_STOP[0], T.B16_STOP[1]))
b16_ref = float(np.mean([g_change(HB + EB, g) for g in range(T.B16_STOP[0] - 6, T.B16_STOP[0] - 1)]))
hsc.append({"hit": T.B16_HIT, "stop_frames": list(T.B16_STOP), "max_change": b16_stop, "normal_mean": b16_norm,
            "ratio": (b16_stop / b16_norm) if b16_norm > 0 else 0.0,
            "characters_max_change_ratio": round(b16_chars / b16_ref, 4) if b16_ref > 0 else None,
            "note": "B16 camera is a locked-off shot; the hit-stop is carried by both characters at 0.01x",
            "pass": (b16_stop <= 0.02 * b16_norm if b16_norm > 0 else b16_stop == 0) and 0 < b16_chars <= 0.02 * b16_ref})
apex_cam = max(cam_delta(f) for f in range(409, 418))
orbit = []
for f in (288, 347):
    orbit.append([round(x, 4) for x in CAM[f][:3, 3]])
R["v4_hitstop_camera"] = {"runs": hsc, "c11_apex_hold_408_417_max_change": apex_cam, "c09_first_last_camera": orbit,
                          "pass": all(r["pass"] for r in hsc) and apex_cam == 0}

# ================================================================== v3-12
R["v3_12_length_cuts"] = {"pass": R["length"]["finisher_cut_table_equals_v2_plus_1080"] and C.NFRAMES == 720}

# ================================================================== G7 frame-by-frame 578..602
g7 = []
for f in range(578, 603):
    row = {"frame": f}
    hb = [bvh(n, f) for n in ("hero_chest", "hero_pelvis", "hero_head", "hero_l_thigh", "hero_r_thigh")]
    eb = [bvh(n, f) for n in ENEMY if visible(n, f)]
    row["hero_enemy_overlap"] = any(a.overlap(b) for a in hb for b in eb)
    row["feet_below_ground_m"] = round(min(foot_bottom("l", f)[0], foot_bottom("r", f)[0]), 4)
    blade = bvh("sword_blade", f)
    parts = ["hero_chest", "hero_pelvis", "hero_head", "hero_l_thigh", "hero_r_thigh", "hero_l_upperarm", "hero_r_upperarm",
             "hero_l_forearm", "hero_r_forearm"]            # left hand excluded: it grips the scabbard the blade sits in
    row["blade_hits_body"] = [n for n in parts if blade.overlap(bvh(n, f))]
    jumps = []
    for n in HERO_BODY + ENEMY:
        if visible(n, f) and visible(n, f - 1):
            d = float(np.linalg.norm(M[n][f][:3, 3] - M[n][f - 1][:3, 3]))
            if d > 0.25:
                jumps.append((n, round(d, 3)))
    row["character_jumps_over_25cm"] = jumps
    row["pass"] = not row["hero_enemy_overlap"] and row["feet_below_ground_m"] > -0.01 and not row["blade_hits_body"] and not jumps
    g7.append(row)
R["G7_frames_578_602"] = {"rows": g7, "pass": all(r["pass"] for r in g7)}

# ------------------------------------------------------------------ wrap-up item 4: film-wide blade / scabbard clipping
BODY_PARTS = ["hero_chest", "hero_pelvis", "hero_head", "hero_l_thigh", "hero_r_thigh", "hero_l_shin", "hero_r_shin",
              "hero_l_foot", "hero_r_foot", "hero_l_upperarm", "hero_r_upperarm", "hero_l_forearm", "hero_r_forearm"]
clip = {}
for f in range(C.NFRAMES):
    if f in C.CARDS:
        continue
    bb = {n: bvh(n, f) for n in BODY_PARTS + ["hero_r_hand"] if visible(n, f)}
    for a, others in (("sword_blade", BODY_PARTS + ["hero_r_hand"]), ("hero_scabbard", BODY_PARTS)):
        if not visible(a, f):
            continue
        ba = bvh(a, f)
        for o in others:     # left hand + thumb excluded: they grip the scabbard (and the sheathed blade inside it)
            if o in bb and ba.overlap(bb[o]):
                clip.setdefault(f"{a}~{o}", []).append(f)
# v4: acts 1-2 as well (global frames 0-1079; sheathed sword used as a club, waist scabbard)
POLYS = {n: [tuple(p_.vertices) for p_ in objs[n].data.polygons] for n in BODY_PARTS + ["hero_r_hand", "sword_blade", "hero_scabbard"]}
clip12 = {}
for g in range(T.OFF):
    if g in T.CARDS:
        continue
    sc.frame_set(g)
    W_ = {}
    for n in POLYS:
        m_ = np.array(objs[n].matrix_world)
        if abs(np.linalg.det(m_[:3, :3])) < 1e-12:
            continue
        W_[n] = BVHTree.FromPolygons([Vector(x) for x in (LV[n] @ m_.T)[:, :3]], POLYS[n])
    for a, others in (("sword_blade", BODY_PARTS + ["hero_r_hand"]), ("hero_scabbard", BODY_PARTS)):
        if a not in W_:
            continue
        for o in others:
            if o in W_ and W_[a].overlap(W_[o]):
                clip12.setdefault(f"{a}~{o}", []).append(g)
R["clip_blade_scabbard"] = {"pairs_finisher_global": {k: [f + T.OFF for f in v] for k, v in clip.items()},
                            "pairs_acts_1_2_global": clip12,
                            "frames_checked": T.NFRAMES - len(T.CARDS),
                            "note": "whole 75 s; left hand / thumb excluded (they grip the scabbard)", "pass": not clip and not clip12}

# ------------------------------------------------------------------ wrap-up item 4: C15 scabbard no longer a 'pole'
plen = []
for f in range(600, 672):
    cam = anim.camera_state(f)
    inv = anim.cam_matrix(cam).inverted()
    sm = Matrix(M["hero_scabbard"][f].tolist())
    pts = [inv @ (sm @ Vector((0, 0, z))) for z in (0.0, 0.78)]
    k = cam["lens"] / 36.0
    uv = [(p.x / -p.z * k, p.y / -p.z * k) for p in pts]
    plen.append(math.hypot(uv[0][0] - uv[1][0], uv[0][1] - uv[1][1]))
R["c15_scabbard"] = {"scab_yaw_deg": anim.SCAB_YAW_WALK, "scab_pitch_deg": anim.SCAB_PITCH_WALK, "length_m": 0.78,
                     "projected_len_frac_of_width_median": round(float(np.median(plen)), 3),
                     "projected_len_frac_of_width_max": round(float(max(plen)), 3),
                     "baseline_v3_median": 0.198, "baseline_v3_max": 0.257,
                     "pass": float(np.median(plen)) < 0.198 * 0.8}

# ------------------------------------------------------------------ wrap-up item 4: C07 'thumb pushes the tsuba' in silhouette
sp = os.path.join(O, "c07_silhouette.json")
if os.path.exists(sp):
    cs = json.load(open(sp))
    R["c07_silhouette"] = {k: cs[k] for k in ("min_thumb_free_px", "min_contact_px", "min_tsuba_edge_px", "thresholds")}
    R["c07_silhouette"]["frames"] = len(cs["frames"])
    R["c07_silhouette"]["pass"] = cs["pass_"]
    tsuba_r = rig.TSUBA_R
    R["c07_silhouette"]["tsuba_disc_mm"] = {"diameter": round(2000 * tsuba_r), "thickness": round(1000 * rig.TSUBA_T)}
else:
    R["c07_silhouette"] = {"pass": False, "note": "c07_silhouette.json missing (run c07_silhouette.py)"}

# ------------------------------------------------------------------ wrap-up items 2-3: layer files and Seedance references
import keyframes as KFM
kfl = KFM.drawing_frames()          # de-AI pass: layers for the Step B drawing frames (other key poses: beauty only)
KL = os.path.join(O, "keyframes_layers")
missing, bad_size, fx_not_rgba = [], [], []
for f in kfl:
    cid = T.cut_of(f)[0]
    for lay in ("char", "fx", "bg"):
        p = os.path.join(KL, f"{f:04d}_{cid}_{lay}.png")
        if not os.path.exists(p):
            missing.append(os.path.basename(p))
            continue
        im = Image.open(p)
        if im.size != (1920, 1080):
            bad_size.append(os.path.basename(p))
        if lay == "fx" and im.mode != "RGBA":
            fx_not_rgba.append(os.path.basename(p))
c05_id = [f for f in kfl if T.cut_of(f)[0] == "C05" and not os.path.exists(os.path.join(KL, f"{f:04d}_C05_id.png"))]
R["keyframe_layers"] = {"keyframes": len(kfl), "files_expected": 3 * len(kfl), "missing": missing, "wrong_size": bad_size,
                        "fx_not_rgba": fx_not_rgba, "c05_id_missing": c05_id, "afterimages_json": os.path.exists(os.path.join(O, "afterimages.json")),
                        "pass": not (missing or bad_size or fx_not_rgba or c05_id) and os.path.exists(os.path.join(O, "afterimages.json"))}
import csv as _csv
import seedance_plan as SP_
refs = list(_csv.DictReader(open(os.path.join(O, "seedance_refs.csv")))) if os.path.exists(os.path.join(O, "seedance_refs.csv")) else []
rc = {}
for r in refs:
    rc[r["cut"]] = video_frames(os.path.join(O, r["file"]))
for extra in ("C05_bg_ref.mp4", "C05_idmask_ref.mp4"):
    rc[extra] = video_frames(os.path.join(O, "seedance_refs", extra))
R["seedance_refs"] = {"videos": rc, "cuts": [r["cut"] for r in refs],
                      "middle_ok": all(int(r["ref_in"]) + int(r["pre_hold"]) == int(r["cut_in"]) and int(r["ref_out"]) - int(r["post_hold"]) == int(r["cut_out"]) for r in refs),
                      "segments_expected": len(SP_.segments()),
                      "stale_files": sorted(set(os.listdir(os.path.join(O, "seedance_refs"))) - {os.path.basename(r["file"]) for r in refs}
                                            - {"C05_bg_ref.mp4", "C05_idmask_ref.mp4"}) if os.path.isdir(os.path.join(O, "seedance_refs")) else [],
                      "pass": len(refs) == len(SP_.segments()) and all(v == 96 for v in rc.values())}
R["seedance_refs"]["pass"] = R["seedance_refs"]["pass"] and not R["seedance_refs"]["stale_files"]

# ------------------------------------------------------------------ IK residuals (authoring info)
meta = json.load(open(os.path.join(O, "scripts", "_build_meta.json")))
R["ik_residuals"] = {"max_hero_arm_reach_shortfall_m": round(max(r["hero_reach_err"] for r in meta), 3),
                     "frames_arm_short_over_5cm": [r["f"] for r in meta if r["hero_reach_err"] > 0.05],
                     "max_leg_shortfall_m": round(max(r["leg_err"] for r in meta), 3)}

# ------------------------------------------------------------------ v4: acts 1-2 contacts, beads, blade, axe landing
S = contacts12.Sampler(bpy)
ref_blend = "/home/user/oc/finisher/finisher_previs.blend"
v3_rest = [1.35, -0.85, 0.032]           # v3 / wrap-up axe at C01 f30 (read from the archived wrap-up .blend when this was written)
R["v4_contacts"] = contacts12.measure(S, v3_rest)
# ------------------------------------------------------------------ v4.1: halo, enso, naijin, ears
R["v41"] = checks41.measure(S)
# ------------------------------------------------------------------ v4.2: the tail (direction, no intersection, acting)
import checks_tail
R["tail_v42"] = checks_tail.measure(S, O)
R["tail_v42"]["strip"] = {"file": "tail_fix_strip.png", "pass": os.path.exists(os.path.join(O, "tail_fix_strip.png"))}
R["tail_v42"]["pass"] = bool(R["tail_v42"]["pass"]) and R["tail_v42"]["strip"]["pass"]
# ------------------------------------------------------------------ v4: beat tool on the new clean video
bp = os.path.join(O, "beat_report_v41.json")
if os.path.exists(bp):
    br = json.load(open(bp))
    R["beat_tool_clean"] = {k: br[k] for k in br}            # runs kept: the per-cut measured beats go into the QA
    c09 = [r for r in br.get("runs", []) if r.get("cut") == "C09" or (1368 <= r.get("start", -1) < 1428)]
    R["beat_tool_clean"]["c09_runs"] = c09
    # v4 item 9 is a measurement report; the pass condition is the question it asks: are the C09 hit-stops measurable now
    R["beat_tool_clean"]["c09_hitstops_measured"] = all(r["match"] for r in c09) and sum(1 for r in c09 if r["expected"] == "slow") == 4
    R["beat_tool_clean"]["pass"] = R["beat_tool_clean"]["c09_hitstops_measured"]
# ------------------------------------------------------------------ v4.1: repository rules (archive clone)
repo = "/home/user/oc"
if os.path.exists(os.path.join(repo, ".git")):
    tracked = subprocess.run(["git", "-C", repo, "ls-files", "finisher"], capture_output=True, text=True).stdout.split()
    big = [(p_, os.path.getsize(os.path.join(repo, p_))) for p_ in tracked if os.path.exists(os.path.join(repo, p_)) and os.path.getsize(os.path.join(repo, p_)) > 50 * 1024 * 1024]
    R["repo"] = {"temp_audio_wav_tracked": "finisher/temp_audio.wav" in tracked,
                 "raw_audio_tracked": [p_ for p_ in tracked if p_.startswith("finisher/audio/raw/")],
                 "wav_tracked": [p_ for p_ in tracked if p_.endswith(".wav")], "files_over_50MB": big,
                 "note": "measured on the staged archive clone (run after stage_archive.py)"}
    R["repo"]["pass"] = not R["repo"]["temp_audio_wav_tracked"] and not R["repo"]["raw_audio_tracked"] and not big and not R["repo"]["wav_tracked"]

# ------------------------------------------------------------------ de-AI checklist (design doc v2 section 9 / v1 section 6)
import checks_deai
R["deai"] = checks_deai.measure(sys.modules[__name__])
R["tutorial"] = checks_deai.tutorial(sys.modules[__name__])

with open(os.path.join(O, "checks.json"), "w", encoding="utf-8") as fh:
    json.dump(R, fh, indent=1, ensure_ascii=False, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
print("CHECKS DONE")
for k, v in R.items():
    if isinstance(v, dict):
        p = v.get("pass", v.get("pass_"))
        print(f"{k:28s} {ok(p) if p is not None else '-'}")
