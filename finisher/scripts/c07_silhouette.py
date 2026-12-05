"""Wrap-up item 4 (C07): does 'the left thumb pushes the tsuba' read in silhouette over 1320-1343 (finisher 240-263)?

Renders an ID pass of C07 where the left thumb and the tsuba get their own colours, then measures per frame:
  thumb_px        thumb pixels visible
  thumb_free_px   thumb outline pixels that border background or the sword (not other body parts)
  contact_px      thumb pixels touching tsuba pixels (the push is visible)
  tsuba_edge_px   tsuba pixels on the outer silhouette (the disc shape is readable)
Writes ../c07_silhouette.json and ../c07_silhouette_strip.png (two-tone silhouettes: body black, sword grey).

python c07_silhouette.py [W H]
"""
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from PIL import Image, ImageDraw
import common as C
import timeline as T
import render as R

W = int(sys.argv[1]) if len(sys.argv) > 2 else 960
H = int(sys.argv[2]) if len(sys.argv) > 2 else 540
FR = list(range(240 + T.OFF, 264 + T.OFF))          # v4: global frames 1320-1343
TMP = os.path.join(C.OUT, "frames", "c07_sil")
MIN_FREE, MIN_CONTACT, MIN_TSUBA = 30, 5, 30     # pixels at 960x540


def dil(m):
    d = m.copy()
    d[1:, :] |= m[:-1, :]
    d[:-1, :] |= m[1:, :]
    d[:, 1:] |= m[:, :-1]
    d[:, :-1] |= m[:, 1:]
    return d


def classify(a):
    bg = a.max(axis=2) < 60
    thumb = (a[..., 0] > 150) & (a[..., 1] > 150) & (a[..., 2] < 100)
    tsuba = (a[..., 0] < 100) & (a[..., 1] > 150) & (a[..., 2] > 150)
    sword = (a[..., 2] > 150) & (a[..., 0] < 100) & (a[..., 1] < 100)
    body = ~bg & ~thumb & ~tsuba & ~sword
    return bg, thumb, tsuba, sword, body


def main():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(C.OUT, "finisher_previs.blend"))
    R.setup("id", W, H, 1)
    bpy.data.objects["hero_l_thumb"].color = (1, 1, 0, 1)
    bpy.data.objects["sword_tsuba"].color = (0, 1, 1, 1)
    os.makedirs(TMP, exist_ok=True)
    sc = bpy.context.scene
    rows, tiles = [], []
    for f in FR:
        sc.frame_set(f)
        p = os.path.join(TMP, f"c07id_{f:04d}.png")
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
        a = np.asarray(Image.open(p).convert("RGB")).astype(int)
        bg, thumb, tsuba, sword, body = classify(a)
        free = thumb & ~dil(body) & dil(bg | sword | tsuba)
        row = dict(frame=f, thumb_px=int(thumb.sum()), thumb_free_px=int(free.sum()),
                   contact_px=int((thumb & dil(tsuba)).sum()), tsuba_edge_px=int((tsuba & dil(bg)).sum()))
        row["pass"] = row["thumb_free_px"] >= MIN_FREE and row["contact_px"] >= MIN_CONTACT and row["tsuba_edge_px"] >= MIN_TSUBA
        rows.append(row)
        if f % 2 == 0:
            sil = np.full(a.shape, 255, np.uint8)
            sil[body | thumb] = 0
            sil[sword | tsuba] = 110
            tiles.append((f, Image.fromarray(sil)))
    tw, th = 320, 180
    sheet = Image.new("RGB", (tw * 4, (th + 16) * 3), (255, 255, 255))
    d = ImageDraw.Draw(sheet)
    for i, (f, im) in enumerate(tiles):
        x, y = (i % 4) * tw, (i // 4) * (th + 16)
        sheet.paste(im.resize((tw, th)), (x, y))
        d.text((x + 4, y + th + 2), f"C07 g{f}  (body+thumb black, sword+tsuba grey)", fill=(0, 0, 0))
    sheet.save(os.path.join(C.OUT, "c07_silhouette_strip.png"))
    out = dict(frames=rows, thresholds=dict(thumb_free_px=MIN_FREE, contact_px=MIN_CONTACT, tsuba_edge_px=MIN_TSUBA,
                                            resolution=[W, H]),
               min_thumb_free_px=min(r["thumb_free_px"] for r in rows), min_contact_px=min(r["contact_px"] for r in rows),
               min_tsuba_edge_px=min(r["tsuba_edge_px"] for r in rows), pass_=all(r["pass"] for r in rows))
    json.dump(out, open(os.path.join(C.OUT, "c07_silhouette.json"), "w"), indent=1)
    print("C07 SILHOUETTE", "PASS" if out["pass_"] else "FAIL", out["min_thumb_free_px"], out["min_contact_px"], out["min_tsuba_edge_px"])


if __name__ == "__main__":
    main()
