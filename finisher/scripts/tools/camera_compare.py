"""Camera-lock check for generated shots: overlay the previs line pass on video frames, and per-frame mask IoU.

overlay: for video frame i the film frame is f = film_start + i (clamped to --clamp a-b, e.g. a Seedance clip whose
         head/tail are holds of the first/last cut frame).  The 1920x1080 line pass of f (black lines on white) is
         drawn in red over the frame (scaled to 1920x1080).  Missing line passes can be rendered on the fly
         (--render-missing, needs the bpy venv).  Also reports a lock score per frame: median distance (px at
         960x540) from each previs line pixel to the nearest image edge of the video frame (small = camera kept).
iou:     per-frame IoU of two mask sequences (any non-black pixel = inside, or one channel).

CLI:
  python camera_compare.py overlay VIDEO --film-start F0 [--clamp a-b] [--every 1] [--lines DIR] [--render-missing] --out DIR
  python camera_compare.py iou DIR_A DIR_B --frames a-b [--pattern-a id_{f:04d}.png] [--pattern-b ...] [--channel any|r|g|b] [--out x.json]
  python camera_compare.py iou-video MASKDIR VIDEO --film-start F0 --frames a-b [--pattern id_{f:04d}.png] [--out x.json]
"""
import os
import sys
import json
import argparse
import subprocess
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
VENV_PY = "/home/user/.venv_bpy/bin/python"


# ----------------------------------------------------------------------------- masks / IoU
def to_mask(img, channel="any", thr=100):
    a = np.asarray(img.convert("RGB")).astype(int)
    if channel == "any":
        return a.max(axis=2) > thr
    return a[..., "rgb".index(channel)] > thr


def mask_iou(a, b):
    """IoU of two boolean masks (resized to the smaller one's size if they differ)."""
    if a.shape != b.shape:
        h, w = min(a.shape[0], b.shape[0]), min(a.shape[1], b.shape[1])
        a = np.asarray(Image.fromarray(a.astype(np.uint8) * 255).resize((w, h), Image.NEAREST)) > 127
        b = np.asarray(Image.fromarray(b.astype(np.uint8) * 255).resize((w, h), Image.NEAREST)) > 127
    u = (a | b).sum()
    return float((a & b).sum() / u) if u else 1.0


def iou_sequences(seq_a, seq_b):
    """seq_a, seq_b: lists of boolean masks (same length). Returns per-frame IoU list."""
    return [mask_iou(x, y) for x, y in zip(seq_a, seq_b)]


def decode(video, w, h):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         check=True, stdout=subprocess.PIPE).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)


def parse_range(s):
    a, b = s.split("-")
    return list(range(int(a), int(b) + 1))


# ----------------------------------------------------------------------------- line overlay
def line_path(lines_dir, f):
    return os.path.join(lines_dir, f"line_{f:04d}.png")


def ensure_lines(lines_dir, frames):
    missing = [f for f in frames if not os.path.exists(line_path(lines_dir, f))]
    if missing:
        subprocess.run([VENV_PY, os.path.join(ROOT, "scripts", "render.py"), "line", lines_dir,
                        ",".join(str(f) for f in sorted(set(missing))), "1920", "1080", "1"], check=True)


def edges(gray, thr=12.0):
    gx = np.abs(np.diff(gray, axis=1, prepend=gray[:, :1]))
    gy = np.abs(np.diff(gray, axis=0, prepend=gray[:1, :]))
    return np.maximum(gx, gy) > thr


def lock_score(frame_rgb, line_img, max_r=12):
    """Median / 90th-percentile distance (px at 960x540) from previs line pixels to the nearest video edge."""
    fr = np.asarray(Image.fromarray(frame_rgb).resize((960, 540))).astype(float)
    g = fr[..., 0] * 0.2126 + fr[..., 1] * 0.7152 + fr[..., 2] * 0.0722
    e = edges(g)
    ln = np.asarray(line_img.convert("L").resize((960, 540))) < 128
    if ln.sum() == 0:
        return None, None
    dist = np.full(e.shape, max_r + 1, float)
    cur = e.copy()
    dist[cur] = 0
    for r in range(1, max_r + 1):
        nxt = cur | np.roll(cur, 1, 0) | np.roll(cur, -1, 0) | np.roll(cur, 1, 1) | np.roll(cur, -1, 1)
        dist[nxt & ~cur] = r
        cur = nxt
    dl = dist[ln]
    return float(np.median(dl)), float(np.percentile(dl, 90))


def overlay_img(frame_rgb, line_img, color=(255, 30, 30)):
    base = Image.fromarray(frame_rgb).resize((1920, 1080)).convert("RGB")
    ln = np.asarray(line_img.convert("L").resize((1920, 1080))).astype(float)
    alpha = np.clip((255.0 - ln) / 255.0, 0, 1)[..., None]
    out = np.asarray(base).astype(float) * (1 - alpha) + np.array(color, float) * alpha
    return Image.fromarray(out.astype(np.uint8))


def cmd_overlay(a):
    vid = decode(a.video, 960, 540)
    lo, hi = (parse_range(a.clamp)[0], parse_range(a.clamp)[-1]) if a.clamp else (-10 ** 9, 10 ** 9)
    idx = list(range(0, len(vid), a.every))
    films = [min(max(a.film_start + i, lo), hi) for i in idx]
    if a.render_missing:
        ensure_lines(a.lines, films)
    os.makedirs(a.out, exist_ok=True)
    rows, thumbs = [], []
    for i, f in zip(idx, films):
        p = line_path(a.lines, f)
        if not os.path.exists(p):
            rows.append(dict(video_frame=i, film_frame=f, line_pass="missing"))
            continue
        ln = Image.open(p)
        ov = overlay_img(vid[i], ln)
        ov.save(os.path.join(a.out, f"cmp_{i:04d}_f{f:04d}.png"))
        med, p90 = lock_score(vid[i], ln)
        rows.append(dict(video_frame=i, film_frame=f, median_px=med, p90_px=p90))
        thumbs.append((i, f, ov.resize((480, 270))))
    if thumbs:
        cols = 4
        sheet = Image.new("RGB", (480 * cols, 290 * ((len(thumbs) + cols - 1) // cols)), (20, 20, 20))
        d = ImageDraw.Draw(sheet)
        for k, (i, f, t) in enumerate(thumbs):
            x, y = (k % cols) * 480, (k // cols) * 290
            sheet.paste(t, (x, y))
            d.text((x + 4, y + 273), f"video {i} / film f{f}", fill=(255, 255, 255))
        sheet.save(os.path.join(a.out, "overlay_sheet.png"))
    json.dump(rows, open(os.path.join(a.out, "lock_scores.json"), "w"), indent=1)
    ok = [r["median_px"] for r in rows if r.get("median_px") is not None]
    print(f"overlay: {len(rows)} frames, median line-to-edge distance {np.median(ok) if ok else None} px (960x540)")


def cmd_iou(a):
    frames = parse_range(a.frames)
    A = [to_mask(Image.open(os.path.join(a.dir_a, a.pattern_a.format(f=f))), a.channel) for f in frames]
    B = [to_mask(Image.open(os.path.join(a.dir_b, a.pattern_b.format(f=f))), a.channel) for f in frames]
    v = iou_sequences(A, B)
    res = dict(frames=frames, iou=[round(x, 4) for x in v], min=round(min(v), 4), mean=round(float(np.mean(v)), 4))
    print(f"IoU mean {res['mean']} min {res['min']} over {len(frames)} frames")
    if a.out:
        json.dump(res, open(a.out, "w"), indent=1)


def cmd_iou_video(a):
    frames = parse_range(a.frames)
    first = Image.open(os.path.join(a.mask_dir, a.pattern.format(f=frames[0])))
    w, h = first.size
    vid = decode(a.video, w, h)
    A, B = [], []
    for f in frames:
        i = f - a.film_start
        if 0 <= i < len(vid):
            A.append(to_mask(Image.open(os.path.join(a.mask_dir, a.pattern.format(f=f))), a.channel))
            B.append(to_mask(Image.fromarray(vid[i]), a.channel))
    v = iou_sequences(A, B)
    res = dict(frames=frames[:len(v)], iou=[round(x, 4) for x in v], min=round(min(v), 4), mean=round(float(np.mean(v)), 4))
    print(f"IoU mean {res['mean']} min {res['min']} over {len(v)} frames")
    if a.out:
        json.dump(res, open(a.out, "w"), indent=1)


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    o = sp.add_parser("overlay")
    o.add_argument("video")
    o.add_argument("--film-start", type=int, required=True)
    o.add_argument("--clamp")
    o.add_argument("--every", type=int, default=1)
    o.add_argument("--lines", default=os.path.join(ROOT, "frames", "line1080"))
    o.add_argument("--render-missing", action="store_true")
    o.add_argument("--out", required=True)
    i = sp.add_parser("iou")
    i.add_argument("dir_a")
    i.add_argument("dir_b")
    i.add_argument("--frames", required=True)
    i.add_argument("--pattern-a", default="id_{f:04d}.png")
    i.add_argument("--pattern-b", default="id_{f:04d}.png")
    i.add_argument("--channel", default="any")
    i.add_argument("--out")
    v = sp.add_parser("iou-video")
    v.add_argument("mask_dir")
    v.add_argument("video")
    v.add_argument("--film-start", type=int, required=True)
    v.add_argument("--frames", required=True)
    v.add_argument("--pattern", default="id_{f:04d}.png")
    v.add_argument("--channel", default="any")
    v.add_argument("--out")
    a = ap.parse_args()
    {"overlay": cmd_overlay, "iou": cmd_iou, "iou-video": cmd_iou_video}[a.cmd](a)


if __name__ == "__main__":
    main()
