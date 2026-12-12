"""v5: framing measured on ID renders (hero red, MUTE green, sword/scabbard blue, scene black).

python tools/v5_id_framing.py ID_DIR A B [out.json]
Per frame: her visible height (rows holding her red/blue pixels) / frame height, her visible pixel share, MUTE share,
screen side (centroid x of her vs MUTE). A frame where she covers < 1 % of the frame, or where the camera sits inside
scene geometry (no hero, no MUTE, frame almost all black), is listed.
"""
import json
import os
import sys

import numpy as np
from PIL import Image


def measure(path):
    a = np.asarray(Image.open(path).convert("RGB")).astype(int)
    h, w = a.shape[:2]
    her = ((a[..., 0] > 128) & (a[..., 1] < 100)) | ((a[..., 2] > 128) & (a[..., 0] < 100) & (a[..., 1] < 100))
    mute = (a[..., 1] > 128) & (a[..., 0] < 100)
    r = {"her_share": round(float(her.mean()), 4), "mute_share": round(float(mute.mean()), 4)}
    if her.any():
        ys, xs = np.nonzero(her)
        r["her_h"] = round((ys.max() - ys.min() + 1) / h, 3)
        r["her_cx"] = round(float(xs.mean()) / w, 3)
        r["her_cut"] = bool(ys.min() == 0 or ys.max() == h - 1)
    if mute.any():
        r["mute_cx"] = round(float(np.nonzero(mute)[1].mean()) / w, 3)
    return r


def main(d, a, b, out=None):
    rows = {}
    for g in range(int(a), int(b)):
        p = os.path.join(d, f"id_{g:04d}.png")
        if os.path.exists(p):
            rows[g] = measure(p)
    bad = [g for g, r in rows.items() if r["her_share"] < 0.01]
    side = "".join("-" if ("her_cx" not in r or "mute_cx" not in r) else ("L" if r["her_cx"] < r["mute_cx"] else "R")
                   for r in rows.values())
    low = [(g, r.get("her_h")) for g, r in rows.items() if r.get("her_h", 0) < 0.40]
    print("side", side)
    print("her < 1% of frame:", bad)
    print("her_h < 0.40:", low)
    if out:
        json.dump(rows, open(out, "w"), indent=0)


if __name__ == "__main__":
    main(*sys.argv[1:])
