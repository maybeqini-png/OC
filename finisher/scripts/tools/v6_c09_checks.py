"""v6 C09 sample checks (brief v6 sections 5 and 7). bpy.

usage: v6_c09_checks.py ID_DIR GHOSTID_DIR BEAUTY_DIR OUT_JSON
  ID_DIR / GHOSTID_DIR: 960x540 id and ghostid renders of the key frames (antic h-4, contact h, follow h+4 / h+5);
  BEAUTY_DIR: the rendered sample frames (dead frames). Frames are global (C09 = 1368-1427, hits 1380/1392/1404/1416).
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from PIL import Image

O = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
A, B = 1368, 1428
HITS = [1380, 1392, 1404, 1416]


def proj(sc, p):
    c = world_to_camera_view(sc, sc.camera, p)
    return (c.x, c.y) if c.z > 0 else None


def masks(p_id, p_gh=None):
    a = np.asarray(Image.open(p_id).convert("RGB")).astype(np.int32)
    her = (a[..., 0] > 127) & (a[..., 1] < 100) & (a[..., 2] < 100)
    mute = (a[..., 1] > 127) & (a[..., 0] < 100) & (a[..., 2] < 100)
    gh = np.zeros_like(her)
    if p_gh and os.path.exists(p_gh):
        b = np.asarray(Image.open(p_gh).convert("RGB")).astype(np.int32)
        gh = (b[..., 0] > 127) & (b[..., 2] > 127) & (b[..., 1] < 100)
    return her, mute, gh


def outline_share(her, mute, gh):
    """Of her outline (mask pixels with a 4-neighbour outside), the share whose outside ring touches pure background,
    afterimages and MUTE."""
    pad = np.pad(her, 1)
    inner = pad[1:-1, 1:-1]
    edge = inner & ~(pad[:-2, 1:-1] & pad[2:, 1:-1] & pad[1:-1, :-2] & pad[1:-1, 2:])
    ys, xs = np.nonzero(edge)
    H, W = her.shape
    n_bg = n_gh = n_mu = 0
    for y, x in zip(ys, xs):
        y0, y1, x0, x1 = max(0, y - 2), min(H, y + 3), max(0, x - 2), min(W, x + 3)
        ring = ~her[y0:y1, x0:x1]
        g = (gh[y0:y1, x0:x1] & ring).any()
        m = (mute[y0:y1, x0:x1] & ring).any()
        n_gh += g
        n_mu += m
        n_bg += not (g or m)
    n = max(1, len(ys))
    return round(n_bg / n, 3), round(n_gh / n, 3), round(n_mu / n, 3)


def main(id_dir, gh_dir, beauty_dir, out):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(O, "finisher_previs.blend"))
    sc = bpy.context.scene
    ob = bpy.data.objects
    blade = ob["sword_blade"]
    tip_i = max(range(len(blade.data.vertices)), key=lambda i: blade.data.vertices[i].co.z)
    parts = [n for n in ("hero_head", "hero_l_foot", "hero_r_foot", "hero_pelvis") if n in ob]
    rel_names = [o.name for o in ob if o.type == "MESH" and (o.name.startswith("hero_") or o.name.startswith("sword_"))
                 and not o.name.startswith(("hero_hair", "hero_lock", "hero_tail", "hero_bead", "hero_cord"))]
    R = {"frames": {}}
    prev = None
    eyes, dirs, tips, poses = {}, {}, {}, {}
    for g in range(A - 12, B + 12):
        sc.frame_set(g)
        cam = sc.camera
        eyes[g] = cam.matrix_world.translation.copy()
        dirs[g] = (cam.matrix_world.to_3x3() @ Vector((0, 0, -1))).normalized()
        tips[g] = blade.matrix_world @ blade.data.vertices[tip_i].co
        P = ob["hero_pelvis"].matrix_world.inverted()
        poses[g] = np.array([np.array(P @ ob[n].matrix_world) for n in rel_names])
        if not (A <= g < B):
            continue
        top = ob["hero_head"].matrix_world @ Vector((0, 0, 0.20))
        ys = [q[1] for q in (proj(sc, ob[n].matrix_world.translation) for n in parts) if q] + ([proj(sc, top)[1]] if proj(sc, top) else [])
        her = proj(sc, ob["hero_pelvis"].matrix_world.translation)
        mu = proj(sc, ob["enemy_pelvis"].matrix_world.translation)
        R["frames"][g] = dict(her_h=round(max(ys) - min(ys), 3) if ys else 0.0,
                              side=("L" if her and mu and her[0] < mu[0] else ("R" if her and mu else "-")),
                              shift=(round(cam.data.shift_x, 4), round(cam.data.shift_y, 4)), lens=round(cam.data.lens, 1))
    # camera
    path = sum((eyes[g] - eyes[g - 1]).length for g in range(A + 1, B))
    ang = [math.degrees(dirs[g - 1].angle(dirs[g], 0.0)) * 24 for g in range(A + 1, B)]
    mv = [g for g in range(A + 1, B) if (eyes[g] - eyes[g - 1]).length * 24 > 0.02 or ang[g - A - 1] > 2]
    R["camera"] = dict(eye_path_m=round(path, 2), max_turn_deg_s=round(max(ang), 1), moving_frames_frac=round(len(mv) / (B - A - 1), 2))
    # holds: frames whose pose (relative to the pelvis) does not change from the previous frame
    held = [g for g in range(A + 1, B) if float(np.abs(poses[g] - poses[g - 1]).max()) < 1e-3]
    R["held_frames"] = held
    # per hit
    hits = {}
    for h in HITS:
        travel = sum((tips[g] - tips[g - 1]).length for g in range(h - 3, h + 1))
        last2 = (tips[h] - tips[h - 1]).length + (tips[h - 1] - tips[h - 2]).length
        row = dict(tsume=dict(antic=h - 4, total_m=round(travel, 3), last2_m=round(last2, 3), ratio=round(last2 / max(1e-6, travel), 2)),
                   hold_frames=[g for g in range(h, h + 6) if g in held])
        m = {}
        for key, g in (("antic", h - 4), ("contact", h), ("follow", h + 4), ("follow2", h + 5)):
            p = os.path.join(id_dir, f"id_{g:04d}.png")
            if os.path.exists(p):
                m[key] = masks(p, os.path.join(gh_dir, f"ghostid_{g:04d}.png"))
        iou = lambda a, b: round(float((a & b).sum()) / max(1, float((a | b).sum())), 2)
        if all(k in m for k in ("antic", "contact", "follow")):
            row["iou"] = dict(antic_contact=iou(m["antic"][0], m["contact"][0]), contact_follow=iou(m["contact"][0], m["follow"][0]),
                              antic_follow=iou(m["antic"][0], m["follow"][0]))
        row["outline"] = {key: dict(zip(("background", "ghost", "mute"), outline_share(*m[key]))) for key in ("contact", "follow", "follow2") if key in m}
        sc.frame_set(h + 5)
        chips = [o for o in ob if o.name.startswith(f"fx_chip3_{HITS.index(h)}_")]
        row["chips_in_frame"] = sum(1 for o in chips if abs(o.matrix_world.determinant()) > 1e-12 and proj(sc, o.matrix_world.translation)
                                    and all(0 <= v <= 1 for v in proj(sc, o.matrix_world.translation)))
        row["shake"] = [R["frames"][g]["shift"] for g in range(h, h + 6)]
        hits[h] = row
    R["hits"] = hits
    # dead frames on the rendered sample
    gray = {}
    for g in range(A, B):
        p = os.path.join(beauty_dir, f"beauty_{g:04d}.png")
        if os.path.exists(p):
            gray[g] = np.asarray(Image.open(p).convert("L").resize((192, 108))).astype(np.float32)
    runs, cur = [], []
    for g in range(A + 1, B):
        if g in gray and g - 1 in gray and float(np.abs(gray[g] - gray[g - 1]).mean()) < 0.6:
            cur.append(g)
        elif cur:
            runs.append((cur[0] - 1, cur[-1])); cur = []
    if cur:
        runs.append((cur[0] - 1, cur[-1]))
    R["dead_runs_ge_12f"] = [r for r in runs if r[1] - r[0] + 1 >= 12]
    an = json.load(open(os.path.join(O, "audio_anchors.json")))
    R["sound_anchors_in_C09"] = {k: [x for x in v if A <= x < B] for k, v in an.items() if any(A <= x < B for x in v)}
    fr = R["frames"]
    R["summary"] = dict(her_h_min=min(r["her_h"] for r in fr.values()), sides="".join(fr[g]["side"] for g in sorted(fr)),
                        camera=R["camera"], dead=R["dead_runs_ge_12f"],
                        tsume=[hits[h]["tsume"]["ratio"] for h in HITS], iou={h: hits[h].get("iou") for h in HITS},
                        outline={h: hits[h]["outline"] for h in HITS}, chips=[hits[h]["chips_in_frame"] for h in HITS],
                        holds={h: hits[h]["hold_frames"] for h in HITS}, sound=R["sound_anchors_in_C09"])
    json.dump(R, open(out, "w"), indent=1)
    print(json.dumps(R["summary"]))


if __name__ == "__main__":
    main(*sys.argv[1:])
