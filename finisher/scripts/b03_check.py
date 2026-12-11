"""v4.2 (main window, after the B03 stances changed): the two kojiri taps in B03 (wrist 456, knee 470).

python b03_check.py   (after render.py id ../passes/b03_id 456,470 960 540 1)  -> ../b03_check.json
1. seen: the contact point (midpoint of the closest scabbard / target vertices) projected into the B03 camera; a ray from
   the camera to it must first hit the scabbard or the tapped part (not her body, not another MUTE part); in the 960x540
   ID pass, her group (red - the scabbard is hero_) + sword (blue) and MUTE (green) pixels are counted in the 15 x 15 px
   window round it.
2. framing: share of ID pixels (her, MUTE, sword) in the frame, as the coverage check (>= 10 %); screen side of her pelvis
   against MUTE's pelvis in B02's last and B04's first frame with both of them in the frame, and the B03 frames (same side
   = no axis jump; a frame with one of them off screen has no side).
"""
import os
import json
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
O = os.path.abspath(os.path.join(HERE, ".."))
TAPS = {456: ("enemy_r_forearm", "enemy_r_hand"), 470: ("enemy_r_thigh", "enemy_r_shin")}
SIDES = [443, 444, 456, 462, 470, 491, 492]
W, H, WIN = 960, 540, 7


def wverts(o):
    m = o.matrix_world
    return [m @ v.co for v in o.data.vertices]


def wbvh(o):
    return BVHTree.FromPolygons(wverts(o), [tuple(p.vertices) for p in o.data.polygons])


def px(sc, p):
    v = world_to_camera_view(sc, sc.camera, p)
    return int(round(v.x * W)), int(round((1 - v.y) * H)), v.z


def main():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(O, "finisher_previs.blend"))
    sc = bpy.context.scene
    ob = bpy.data.objects
    out = {"taps": {}, "sides": {}}
    for g, parts in TAPS.items():
        sc.frame_set(g)
        dg = bpy.context.evaluated_depsgraph_get()
        scab = ob["hero_scabbard"]
        best = (9.0, None, None, None)
        for n in parts:
            t = wbvh(ob[n])
            for p in wverts(scab):
                r = t.find_nearest(p)
                if r[0] is not None and r[3] < best[0]:
                    best = (r[3], p, r[0], n)
        d, ps, pt, part = best
        c = (ps + pt) * 0.5
        cam = sc.camera.matrix_world.translation
        ray = c - cam
        hit, loc, nrm, idx, hob, mat = sc.ray_cast(dg, cam, ray.normalized(), distance=ray.length + 0.05)
        first = hob.name if hit else None
        x, y, z = px(sc, c)
        im = os.path.join(O, "passes", "b03_id", f"id_{g:04d}.png")
        a = np.asarray(Image.open(im).convert("RGB")).astype(int)
        win = a[max(0, y - WIN):y + WIN + 1, max(0, x - WIN):x + WIN + 1]
        blue = int(((win[..., 2] > 128) & (win[..., 0] < 100) & (win[..., 1] < 100)).sum())
        green = int(((win[..., 1] > 128) & (win[..., 0] < 100) & (win[..., 2] < 100)).sum())
        red = int(((win[..., 0] > 128) & (win[..., 1] < 100) & (win[..., 2] < 100)).sum())
        cover = float((a.max(axis=2) > 100).mean())
        seen = (first in ("hero_scabbard", part) or first is None) and red + blue > 0 and green > 0 and 0 <= x < W and 0 <= y < H
        out["taps"][str(g)] = {"part": part, "gap_mm": round(1000 * d, 1), "contact_px": [x, y], "first_hit_from_camera": first,
                               "window_px": f"{2 * WIN + 1}x{2 * WIN + 1}", "scabbard_and_her_px": red, "sword_px": blue, "mute_px": green,
                               "seen": bool(seen), "coverage_pct": round(100 * cover, 1), "coverage_pass": cover >= 0.10}
    def side(g):
        sc.frame_set(g)
        hx = px(sc, ob["hero_pelvis"].matrix_world.translation)[0]
        ex = px(sc, ob["enemy_pelvis"].matrix_world.translation)[0]
        both = 0 <= hx < W and 0 <= ex < W
        return {"her_x": hx, "mute_x": ex, "both_in_frame": both, "she_is": ("left" if hx < ex else "right") if both else "n/a"}
    # B02's last and B04's first frame with both in the frame (a side with one of them off screen means nothing)
    b02 = next((g for g in range(443, 395, -1) if side(g)["both_in_frame"]), None)
    b04 = next((g for g in range(492, 540) if side(g)["both_in_frame"]), None)
    for g in [x for x in (b02,) if x is not None] + SIDES + [x for x in (b04,) if x is not None]:
        out["sides"][str(g)] = side(g)
    out["b02_last_both_in_frame"], out["b04_first_both_in_frame"] = b02, b04
    s = {v["she_is"] for v in out["sides"].values() if v["she_is"] != "n/a"}
    out["same_side_B02_B03_B04"] = len(s) == 1
    out["pass"] = all(v["seen"] and v["coverage_pass"] for v in out["taps"].values()) and out["same_side_B02_B03_B04"]
    json.dump(out, open(os.path.join(O, "b03_check.json"), "w"), indent=1, ensure_ascii=False)
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
