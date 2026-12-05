"""Partial beauty re-render after the de-AI eyelid / blink / head pass (frames rendered before the rebuild).

Only the screen region of the objects that moved (old -> new world matrices, union of both, plus a margin) is
re-rendered with the same settings as the beauty pass (border render, same seed); its inner part (margin trimmed so
the denoiser edge never shows) is pasted into the existing frame. Frames where the camera itself changed are
re-rendered whole.

python rerender_region.py OLD_NPZ NEW_NPZ FRAMES_TXT  (npz: per-frame world matrices from both blends)

Other passes (e.g. the light/shadow and AO masks of the drawing frames) use the same code through env vars:
RR_MODE (render.py mode, default beauty), RR_W / RR_H / RR_SPP, RR_DIR (folder, relative to the output root) and
RR_NAME (file pattern with {mode} {f} {cut}, as render.py NAME). RR_LOG names the log file.
"""
import os
import sys
import json
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from PIL import Image
import common as C
import render as RD

import timeline as T

MODE = os.environ.get("RR_MODE", "beauty")
W, H, SPP = int(os.environ.get("RR_W", 960)), int(os.environ.get("RR_H", 540)), int(os.environ.get("RR_SPP", 4))
MARGIN, TRIM = 24 * W // 960, 8 * W // 960
DIR = os.environ.get("RR_DIR", os.path.join("frames", "beauty"))
NAME = os.environ.get("RR_NAME", "beauty_{f:04d}.png")
LOG = os.environ.get("RR_LOG", "rerender_region_log.json")


def main():
    old, new, ftxt = sys.argv[-3], sys.argv[-2], sys.argv[-1]
    frames = [int(x) for x in open(ftxt).read().split(",") if x]
    _o, _n = np.load(old), np.load(new)
    names = list(_o["names"])
    AO, AN = _o["A"], _n["A"]
    D = np.abs(AO - AN).max(axis=2)
    ci = names.index("Cam")
    bpy.ops.wm.open_mainfile(filepath=os.path.join(C.OUT, "finisher_previs.blend"))
    RD.setup(MODE, W, H, SPP)
    sc = bpy.context.scene
    out_dir = os.path.join(C.OUT, DIR)
    tmp = os.path.join(C.OUT, "frames", f"_region_tmp_{MODE}.png")
    log = []
    verts = {}
    for i, g in enumerate(frames):
        sc.frame_set(g)
        path = os.path.join(out_dir, NAME.format(mode=MODE, f=g, cut=T.cut_of(g)[0]))
        whole = float(np.abs(AO[g, ci] - AN[g, ci]).max()) > 1e-5 or not os.path.exists(path)
        cam = sc.camera
        Minv = np.array(cam.matrix_world.inverted())
        f = cam.data.lens / cam.data.sensor_width * W
        pts = []
        for j in np.where(D[g] > 1e-5)[0]:
            nm = names[j]
            ob = bpy.data.objects.get(nm)
            if nm == "Cam" or ob is None or ob.type != "MESH":
                continue
            if nm not in verts:
                v = np.array([list(x.co) + [1.0] for x in ob.data.vertices])
                verts[nm] = v[:: max(1, len(v) // 300)]
            for A in (AO, AN):
                m = A[g, j].reshape(4, 4).astype(float)
                if not m.any():
                    continue
                c = (Minv @ (m @ verts[nm].T)).T[:, :3]
                z = -c[:, 2]
                ok = z > 0.05
                u = W / 2 + f * c[ok, 0] / z[ok] + cam.data.shift_x * W
                v_ = H / 2 - f * c[ok, 1] / z[ok] - cam.data.shift_y * W
                pts += list(zip(u, v_))
        if not pts and not whole:
            continue
        if not whole:
            P = np.array(pts)
            x0, x1 = max(0, int(P[:, 0].min()) - MARGIN), min(W, int(P[:, 0].max()) + MARGIN + 1)
            y0, y1 = max(0, int(P[:, 1].min()) - MARGIN), min(H, int(P[:, 1].max()) + MARGIN + 1)
            if x1 <= x0 or y1 <= y0:
                continue
            if (x1 - x0) * (y1 - y0) > 0.6 * W * H:
                whole = True
        if whole:
            sc.render.use_border = False
            sc.render.filepath = path
            bpy.ops.render.render(write_still=True)
            log.append({"frame": g, "whole": True})
        else:
            sc.render.use_border = True
            sc.render.use_crop_to_border = False
            sc.render.border_min_x, sc.render.border_max_x = x0 / W, x1 / W
            sc.render.border_min_y, sc.render.border_max_y = 1 - y1 / H, 1 - y0 / H
            sc.render.filepath = tmp
            bpy.ops.render.render(write_still=True)
            base = Image.open(path)
            base.load()
            new_im = Image.open(tmp).convert(base.mode)
            box = (min(W, x0 + (TRIM if x0 > 0 else 0)), min(H, y0 + (TRIM if y0 > 0 else 0)),
                   max(0, x1 - (TRIM if x1 < W else 0)), max(0, y1 - (TRIM if y1 < H else 0)))
            base.paste(new_im.crop(box), box[:2])
            base.save(path)
            log.append({"frame": g, "whole": False, "box": box})
        if i % 25 == 0:
            print(f"[region] {i + 1}/{len(frames)} f{g}", flush=True)
    sc.render.use_border = False
    if os.path.exists(tmp):
        os.remove(tmp)
    json.dump(log, open(os.path.join(C.OUT, LOG), "w"))
    print("REGION DONE", len(log), "frames;", sum(1 for x in log if x["whole"]), "whole")


if __name__ == "__main__":
    main()
