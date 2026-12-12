"""v5.1 checks asked by the main window after the act 2 review (bpy). Writes ../../v5_extra.json.

- B07 600-616: share of her head and ear vertices inside the frame (projected through the render camera, shift included).
- B07 600-639: tail segments (hero_tail_0..7 origins) inside the frame.
- B08 632-639: share of the bell's vertices inside the frame, and its swing angle (deg) per frame.
- B12 823-830: projected area of the crack mesh and chips (polygons rasterised at 960x540, occlusion not removed).
- B04 499-510: BVH overlap of her left foot / shin with MUTE's right forearm and hand.
"""
import json
import math
import os
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils.bvhtree import BVHTree
from PIL import Image, ImageDraw

O = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
W, H = 960, 540


def verts(o):
    return [o.matrix_world @ v.co for v in o.data.vertices]


def inside_share(sc, cam, pts):
    n = 0
    for p in pts:
        c = world_to_camera_view(sc, cam, p)
        n += c.z > 0 and 0.0 <= c.x <= 1.0 and 0.0 <= c.y <= 1.0
    return n / max(1, len(pts))


def bvh(o):
    m = o.data
    return BVHTree.FromPolygons(verts(o), [tuple(p.vertices) for p in m.polygons])


def main():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(O, "finisher_previs.blend"))
    sc = bpy.context.scene
    ob = bpy.data.objects
    R = {}
    head = [n for n in ("hero_head", "hero_ear_l", "hero_ear_r") if n in ob]
    rows = {}
    for g in range(600, 617):
        sc.frame_set(g)
        pts = [p for n in head for p in verts(ob[n])]
        rows[g] = round(inside_share(sc, sc.camera, pts), 3)
    R["b07_head_ears_in_frame"] = {"frames": rows, "min": min(rows.values()), "pass": min(rows.values()) >= 0.95}
    tail = {}
    for g in range(600, 640):
        sc.frame_set(g)
        segs = [ob[f"hero_tail_{i}"].matrix_world.translation for i in range(8) if f"hero_tail_{i}" in ob]
        tail[g] = sum(1 for p in segs if inside_share(sc, sc.camera, [p]) == 1.0)
    R["b07_tail_segments_in_frame"] = {"frames": tail, "min_from_622": min(tail[g] for g in range(622, 640)),
                                       "pass": min(tail[g] for g in range(622, 640)) >= 6}
    bell, ang = {}, {}
    for g in range(632, 640):
        sc.frame_set(g)
        o = ob["prop_suzu"]
        bell[g] = round(inside_share(sc, sc.camera, verts(o)), 3)
        z = o.matrix_world.to_3x3() @ __import__("mathutils").Vector((0, 0, 1))
        ang[g] = round(math.degrees(math.acos(max(-1.0, min(1.0, z.normalized().z)))), 2)
    in_frames = [g for g, v in bell.items() if v >= 0.9]
    R["b08_bell"] = {"in_frame_share": bell, "frames_in_frame": len(in_frames), "swing_deg": ang,
                     "swing_range_deg": round(max(ang.values()) - min(ang.values()), 2),
                     "pass": len(in_frames) >= 8 and max(ang.values()) - min(ang.values()) >= 1.0}
    share = {}
    names = ["fx_slabcrack"] + [f"fx_chip_{i}" for i in range(8)]
    for g in range(823, 831):
        sc.frame_set(g)
        im = Image.new("L", (W, H), 0)
        d = ImageDraw.Draw(im)
        for n in names:
            if n not in ob or abs(ob[n].matrix_world.determinant()) < 1e-12:
                continue
            vs = [world_to_camera_view(sc, sc.camera, p) for p in verts(ob[n])]
            for poly in ob[n].data.polygons:
                q = [vs[i] for i in poly.vertices]
                if any(c.z <= 0 for c in q):
                    continue
                d.polygon([(c.x * W, (1.0 - c.y) * H) for c in q], fill=255)
        share[g] = round(sum(1 for px in im.getdata() if px) / float(W * H), 4)
    R["b12_crack_share"] = {"frames": share, "min": min(share.values()), "pass": min(share.values()) >= 0.05}
    ov, gaps = {}, []
    for g in range(499, 511):
        sc.frame_set(g)
        hs = {n: bvh(ob[n]) for n in ("hero_l_foot", "hero_l_shin") if n in ob}
        es = {n: bvh(ob[n]) for n in ("enemy_r_forearm", "enemy_r_hand") if n in ob}
        hits = [f"{a[5:]}~{b[6:]}" for a, ta in hs.items() for b, tb in es.items() if ta.overlap(tb)]
        if hits:
            ov[g] = hits
        if 501 <= g <= 509:                      # gap between her left sole and MUTE's forearm / hand (designed contact <= 5 mm)
            gaps.append(min(tb.find_nearest(p)[3] for p in verts(ob["hero_l_foot"]) for tb in es.values()))
    R["b04_foot_vs_mute_arm_overlaps"] = {"frames": ov, "min_gap_mm_501_509": round(1000 * min(gaps), 1) if gaps else None,
                                          "max_gap_mm_501_509": round(1000 * max(gaps), 1) if gaps else None, "pass": not ov}
    json.dump(R, open(os.path.join(O, "v5_extra.json"), "w"), indent=1)
    print(json.dumps({k: v.get("pass") for k, v in R.items()}))
    print(json.dumps({"b07_min": R["b07_head_ears_in_frame"]["min"], "tail622": R["b07_tail_segments_in_frame"]["min_from_622"],
                      "bell_frames": R["b08_bell"]["frames_in_frame"], "bell_swing": R["b08_bell"]["swing_range_deg"],
                      "crack_min": R["b12_crack_share"]["min"], "b04": ov}))


if __name__ == "__main__":
    main()
