"""Frame QA for generated clips: contact sheets for the eye, drift numbers for the record.

usage:
  python3 pv4/qa.py sheet  clip.mp4 out_prefix [--step 1] [--start 0] [--end -1] [--crop x,y,w,h]
  python3 pv4/qa.py stats  clip.mp4 [--first key_first.jpg] [--last key_last.jpg]
Sheets hold 16 frames (4x4, 400x225 each) with the frame number burnt in; --crop makes close-up sheets
(e.g. the head) so ahoge / ears / clip side / tie emblem can be read on every frame.
Stats: per-frame change (catches flicker and pops), edge density (cel lines melting into soft 3D shading
shows as a falling curve), mean colour in the darkest and the most saturated-blue pixels (sweater / hair drift),
and distance of the first / last frame to the key frames they were asked to match.
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def frames(clip, w=None):
    d = Path(tempfile.mkdtemp())
    vf = ["-vf", f"scale={w}:-2"] if w else []
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(clip), *vf, "-q:v", "2", str(d / "%05d.jpg")], check=True)
    return sorted(d.glob("*.jpg"))


def sheet(a):
    fs = frames(a.clip)
    end = len(fs) if a.end < 0 else a.end
    pick = list(range(a.start, end, a.step))
    tw, th = 400, 225
    for s in range(0, len(pick), 16):
        im = Image.new("RGB", (tw * 4, th * 4), "black")
        dr = ImageDraw.Draw(im)
        for k, fi in enumerate(pick[s:s + 16]):
            f = Image.open(fs[fi]).convert("RGB")
            if a.crop:
                x, y, w, h = [float(v) for v in a.crop.split(",")]   # fractions of the frame
                f = f.crop((int(x * f.width), int(y * f.height), int((x + w) * f.width), int((y + h) * f.height)))
            f.thumbnail((tw, th))
            ox, oy = (k % 4) * tw + (tw - f.width) // 2, (k // 4) * th + (th - f.height) // 2
            im.paste(f, (ox, oy))
            dr.rectangle((ox, oy, ox + 46, oy + 14), fill="black")
            dr.text((ox + 3, oy + 1), f"f{fi}", fill="white")
        out = f"{a.out}_{s // 16:02d}.jpg"
        im.save(out, quality=88)
        print(out)


def feat(path):
    im = Image.open(path).convert("RGB").resize((480, 270))
    a = np.asarray(im, dtype=np.float32) / 255
    g = a @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    e = np.asarray(im.convert("L").filter(ImageFilter.FIND_EDGES), dtype=np.float32) / 255
    blue = (a[..., 2] > a[..., 0] + 0.12) & (a[..., 2] > 0.35)                 # hair / stripes / screens
    dark = g < 0.2                                                           # sweater, boots, shadows
    return a, {"luma": float(g.mean()), "edge": float((e > 0.25).mean()),
               "blue_rgb": [float(v) for v in a[blue].mean(0)] if blue.sum() > 200 else None,
               "dark_frac": float(dark.mean())}


def stats(a):
    fs = frames(a.clip, 480)
    arrs, rows = [], []
    for f in fs:
        arr, r = feat(f)
        arrs.append(arr)
        rows.append(r)
    diff = [float(np.abs(arrs[i] - arrs[i - 1]).mean()) for i in range(1, len(arrs))]
    med = float(np.median(diff))
    pops = [i + 1 for i, d in enumerate(diff) if d > 4 * med and d > 0.02]
    frozen = [i + 1 for i, d in enumerate(diff) if d < 0.0008]
    out = {"frames": len(fs), "diff_median": med, "diff_max": float(max(diff)), "pop_frames": pops,
           "frozen_frames": len(frozen),
           "edge_first_last": [rows[0]["edge"], rows[-1]["edge"]],
           "edge_min": min(r["edge"] for r in rows),
           "luma_first_last": [rows[0]["luma"], rows[-1]["luma"]],
           "blue_first_last": [rows[0]["blue_rgb"], rows[-1]["blue_rgb"]]}
    for tag, key, idx in (("first", a.first, 0), ("last", a.last, -1)):
        if key:
            k = np.asarray(Image.open(key).convert("RGB").resize((480, 270)), dtype=np.float32) / 255
            out[f"{tag}_key_mae"] = float(np.abs(k - arrs[idx]).mean())
    print(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["sheet", "stats"])
    ap.add_argument("clip")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--step", type=int, default=1)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=-1)
    ap.add_argument("--crop")
    ap.add_argument("--first")
    ap.add_argument("--last")
    a = ap.parse_args()
    sheet(a) if a.cmd == "sheet" else stats(a)
