"""Measure 'how many frames per drawing' (一拍几 / on 1s, 2s, 3s) in a video and compare with the exposure sheet.

For every frame: is it a NEW drawing or a HOLD of the previous one?
  d(t) = mean |I(t) - shift(I(t-1))| (8-bit levels) after removing the global 2-D camera slide (phase correlation),
         optionally only inside a character mask (ID-mask sequence, e.g. the previs ID pass).
Per beat run (from the exposure sheet, or per cut when no sheet is given):
  card  : all frames black
  hold  : d stays at the noise floor
  B=2/3 : d spikes every 2nd / 3rd frame (best phase), contrast = (mean_on - mean_off) / mean_on >= CONTRAST,
          and the on frame is the biggest change in >= CONSIST of the B-frame groups
  1     : changes every frame without a 2/3 pattern
'slow' runs (v3 hit-stops at 0.01x) are expected to read as 'hold' (tiny sub-level motion).

CLI:
  python beat_measure.py VIDEO --sheet ../../exposure_sheet.csv [--masks DIR --mask-pattern id_{f:04d}.png]
                         [--film-offset 0] [--out report.json]
Film frame of video frame i = film_offset + i (use ref_in from seedance_refs.csv for a Seedance clip).
"""
import os
import csv
import json
import argparse
import subprocess
import numpy as np
from PIL import Image

W, H = 320, 180
CONTRAST = 0.25        # on/off contrast needed to call a 2s/3s pattern
CONSIST = 0.76         # share of the B-frame groups whose first (on) frame is the group's biggest change (C10, a real 2s: 0.77; uneven 1s misread as 2s / 3s: <= 0.75)
HOLD_LEVEL = 0.06      # mean abs diff (8-bit levels) under which a frame is a hold (encoder noise floor)


def decode(video):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-vf", f"scale={W}:{H},format=gray", "-f", "rawvideo", "-"],
                         check=True, stdout=subprocess.PIPE).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)


def phase_shift(a, b):
    """Integer (dy, dx) that best aligns b onto a (global camera slide)."""
    fa, fb = np.fft.fft2(a - a.mean()), np.fft.fft2(b - b.mean())
    r = fa * np.conj(fb)
    r /= np.abs(r) + 1e-9
    c = np.real(np.fft.ifft2(r))
    dy, dx = np.unravel_index(np.argmax(c), c.shape)
    if dy > H // 2:
        dy -= H
    if dx > W // 2:
        dx -= W
    return int(dy), int(dx)


def load_mask(d, pattern, f):
    p = os.path.join(d, pattern.format(f=f))
    if not os.path.exists(p):
        return None
    m = np.asarray(Image.open(p).convert("RGB").resize((W, H), Image.NEAREST)).max(axis=2) > 100
    for _ in range(3):   # dilate a little so silhouette changes are inside
        m = m | np.roll(m, 1, 0) | np.roll(m, -1, 0) | np.roll(m, 1, 1) | np.roll(m, -1, 1)
    return m


BS, SR = 12, 5          # block size / local search radius (px at 320x180) for the camera-motion fit


def _bilinear(img, x, y):
    h, w = img.shape
    x0 = np.clip(np.floor(x).astype(int), 0, w - 2)
    y0 = np.clip(np.floor(y).astype(int), 0, h - 2)
    fx, fy = np.clip(x - x0, 0, 1), np.clip(y - y0, 0, 1)
    a, b = img[y0, x0], img[y0, x0 + 1]
    c, d = img[y0 + 1, x0], img[y0 + 1, x0 + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def affine_residual(cur, prev, region, g0):
    """Fit a 2-D affine map (cur -> prev) to block matches inside `region` (camera move of a held drawing is close to
    affine over one frame); return the mean abs residual after warping, i.e. the change a camera move cannot explain."""
    h, w = cur.shape
    gy, gx = g0
    src, dst, wts = [], [], []
    pad = np.pad(prev, SR + max(abs(gy), abs(gx)) + 1, mode="edge")
    off = SR + max(abs(gy), abs(gx)) + 1
    for y in range(0, h - BS, BS // 2):
        for x in range(0, w - BS, BS // 2):
            if region[y:y + BS, x:x + BS].mean() < 0.5:
                continue
            blk = cur[y:y + BS, x:x + BS]
            var = blk.var()
            if var < 4.0:
                continue
            yy, xx = y + off - gy, x + off - gx
            win = pad[yy - SR:yy + SR + BS, xx - SR:xx + SR + BS]
            sw = np.lib.stride_tricks.sliding_window_view(win, (BS, BS))
            sad = np.abs(sw - blk).mean(axis=(2, 3))
            iy, ix = np.unravel_index(np.argmin(sad), sad.shape)
            # sub-pixel refinement: parabola through the SAD minimum and its neighbours
            sx = sy = 0.0
            if 0 < ix < sad.shape[1] - 1:
                a_, b_, c_ = sad[iy, ix - 1], sad[iy, ix], sad[iy, ix + 1]
                den = a_ - 2 * b_ + c_
                sx = 0.5 * (a_ - c_) / den if den > 1e-9 else 0.0
            if 0 < iy < sad.shape[0] - 1:
                a_, b_, c_ = sad[iy - 1, ix], sad[iy, ix], sad[iy + 1, ix]
                den = a_ - 2 * b_ + c_
                sy = 0.5 * (a_ - c_) / den if den > 1e-9 else 0.0
            src.append((x + BS / 2, y + BS / 2))
            dst.append((x + BS / 2 - gx + ix - SR + sx, y + BS / 2 - gy + iy - SR + sy))
            wts.append(var)
    ys, xs = np.nonzero(region)
    if len(src) < 6:
        M = np.array([[1, 0, -gx], [0, 1, -gy]], float)
    else:
        P = np.c_[np.array(src), np.ones(len(src))]
        Q = np.array(dst)
        keep = np.ones(len(src), bool)
        for _ in range(3):
            M, *_ = np.linalg.lstsq(P[keep], Q[keep], rcond=None)
            M = M.T
            r = np.linalg.norm(P @ M.T - Q, axis=1)
            keep = r < max(1.5, np.median(r) * 2.5)
            if keep.sum() < 6:
                keep[:] = True
                break
    px = M[0, 0] * xs + M[0, 1] * ys + M[0, 2]
    py = M[1, 0] * xs + M[1, 1] * ys + M[1, 2]
    ok = (px >= 0) & (px < w - 1) & (py >= 0) & (py < h - 1)
    if ok.sum() == 0:
        return 0.0
    pred = _bilinear(prev, px[ok], py[ok])
    return float(np.abs(cur[ys[ok], xs[ok]] - pred).mean())


def frame_diffs(frames, masks=None):
    d = np.zeros(len(frames))
    shifts = [(0, 0)]
    for t in range(1, len(frames)):
        a, b = frames[t], frames[t - 1]
        dy, dx = phase_shift(a, b)
        if abs(dy) > H // 4 or abs(dx) > W // 4:
            dy = dx = 0
        if (dy, dx) != (0, 0) and np.abs(a - np.roll(np.roll(b, dy, 0), dx, 1)).mean() > np.abs(a - b).mean():
            dy = dx = 0            # the global slide estimate made things worse: keep the frames unshifted
        bs = np.roll(np.roll(b, dy, 0), dx, 1)
        diff = np.abs(a - bs)
        m = np.ones_like(a, bool)
        m[:abs(dy) + 1, :] = m[-abs(dy) - 1:, :] = False      # drop wrapped borders
        m[:, :abs(dx) + 1] = m[:, -abs(dx) - 1:] = False
        if masks is not None and masks[t] is not None:
            mm = masks[t] | (masks[t - 1] if masks[t - 1] is not None else False)
            if mm.sum() > 50:
                m &= mm
        d[t] = float(diff[m].mean()) if m.any() else 0.0
        if d[t] >= HOLD_LEVEL:
            # something changed: keep only what a (local, affine) camera move of the same drawing cannot explain
            reg = m if masks is not None else np.ones_like(m)
            d[t] = min(d[t], affine_residual(a, b, reg, (dy, dx)), affine_residual(a, b, reg, (0, 0)))
        shifts.append((dy, dx))
    return d, shifts


def grid_beat(changed):
    """Smallest B in (1, 2, 3) such that every changed frame sits on one B-grid; None if no frame changed."""
    ks = [k for k, c in enumerate(changed) if c]
    if not ks:
        return None, None
    if len(ks) == 1:
        return 3, ks[0] % 3          # a single new drawing fits any grid
    for B in (3, 2):
        for ph in range(B):
            if all((k - ph) % B == 0 for k in ks) and len(ks) >= 2:
                return B, ph
    return 1, 0


MOTION_LEVEL = 3.0     # a run whose change floor is above this is continuously animated (on 1s or camera + stepped)


def classify_run(d, lum, idx):
    """idx: frame indices of one run (in video order). Returns (beat, info).

    floor = 30th percentile of d in the run (render noise of a moving camera + 1s secondary motion such as hair tips).
    Low floor  -> new drawings are the spikes above 1.8 x floor; their spacing gives the beat (grid test);
                  no spikes -> 'hold' (only secondary motion).
    High floor -> continuous change: on/off contrast test for a 2s/3s pattern on top of the motion, else 1."""
    if len(idx) == 0:
        return None, {}
    if max(lum[i] for i in idx) < 3.0:
        return "card", {}
    dd = np.array([d[i] for i in idx])
    body = dd[1:] if len(dd) > 1 else dd          # first frame of a run may carry a cut / run change
    floor = float(np.percentile(body, 30)) if len(body) else 0.0
    info = dict(floor=round(floor, 3))
    if floor < MOTION_LEVEL:
        thr = max(HOLD_LEVEL, 1.8 * floor + 0.3)
        changed = [False] + list(body > thr)
        info.update(method="spikes", threshold=round(thr, 3), changed=int(sum(changed)))
        B, ph = grid_beat(changed)
        if B is None:
            return "hold", info
        info["phase"] = ph
        return B, info
    best = (0.0, 1, 0)
    for B in (2, 3):
        if len(dd) < 2 * B:
            continue
        for ph in range(B):
            on = np.array([dd[k] for k in range(len(dd)) if (k - ph) % B == 0])
            off = np.array([dd[k] for k in range(len(dd)) if (k - ph) % B != 0])
            if len(on) == 0 or len(off) == 0 or on.mean() <= 0:
                continue
            c = (np.median(on) - np.median(off)) / max(np.median(on), 1e-6)
            # v4.2: a real 2s / 3s also has its new drawing as the biggest change inside each group of B frames;
            # very uneven 1s spacing (a 1 m dash frame next to 2 mm frames) can pass the median test without that
            groups = [dd[k:k + B] for k in range(ph, len(dd) - B + 1, B)]
            cons = float(np.mean([int(np.argmax(q) == 0) for q in groups])) if groups else 0.0
            info.setdefault("groups", {})[f"{B}s{ph}"] = [round(float(c), 3), round(cons, 2)]
            if c > best[0] + 0.05 and cons >= CONSIST:      # prefer the smaller beat unless the larger one is clearly better
                best = (c, B, ph)
    if best[0] >= CONTRAST:
        info.update(method="contrast", contrast=round(float(best[0]), 3), phase=best[2])
        return best[1], info
    info.update(method="contrast", contrast=round(float(best[0]), 3))
    return 1, info


def read_sheet(path):
    rows = list(csv.DictReader(open(path)))
    runs = []
    for r in rows:
        f, b, cut = int(r["frame"]), r["beat"], r["cut"]
        if runs and runs[-1]["beat"] == b and runs[-1]["cut"] == cut and runs[-1]["end"] == f:
            runs[-1]["end"] = f + 1
        else:
            runs.append(dict(cut=cut, beat=b, start=f, end=f + 1))
    sample = {int(r["frame"]): r["sample_frame"] for r in rows}
    return runs, sample


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--sheet", required=True)
    ap.add_argument("--masks")
    ap.add_argument("--mask-pattern", default="id_{f:04d}.png")
    ap.add_argument("--film-offset", type=int, default=0)
    ap.add_argument("--out")
    a = ap.parse_args()
    frames = decode(a.video)
    n = len(frames)
    film = [a.film_offset + i for i in range(n)]
    masks = [load_mask(a.masks, a.mask_pattern, f) for f in film] if a.masks else None
    d, shifts = frame_diffs(frames, masks)
    lum = frames.mean(axis=(1, 2))
    runs, sample = read_sheet(a.sheet)
    out_runs = []
    for r in runs:
        idx = [i for i in range(n) if r["start"] <= film[i] < r["end"]]
        if len(idx) == 1:                   # v4.2: a 1-frame run is one drawing - nothing to measure, fits any beat
            out_runs.append({"cut": r.get("cut", ""), "frames": f"{film[idx[0]]}-{film[idx[0]]}", "expected": r["beat"],
                             "measured": "1帧", "match": True, "off_grid_changes": [], "note": "1-frame run, not measurable"})
            continue
        if len(idx) < 2:
            continue
        m, info = classify_run(d, lum, idx)
        exp = r["beat"]
        # compatible: same beat; or no new drawing at all inside a 2s/3s run (held pose); hit-stops ('slow') read as hold
        if exp in ("2", "3"):
            ok = str(m) in (exp, "hold")
        elif exp in ("slow", "hold"):
            ok = m == "hold"
        elif exp == "keys":                 # v5: hand-placed drawings under a moving camera; checked in checks.py (beats)
            ok = True
        elif exp == "1h":                   # v4.2: her body holds inside a 1s run, the tail keeps moving in the mask
            ok = str(m) in ("hold", "1")
        else:
            ok = str(m) == exp
        # drawings that change OFF the sheet's own grid (sample_frame unchanged but the image jumps)
        thr = info.get("threshold")
        off = []
        if thr is not None:
            off = [film[i] for i in idx[1:] if film[i] in sample and (film[i] - 1) in sample
                   and sample[film[i]] == sample[film[i] - 1] and d[i] > thr]
        out_runs.append(dict(cut=r["cut"], frames=f"{r['start']}-{r['end'] - 1}", expected=exp, measured=m, match=ok,
                             off_grid_changes=off, **info))
    # per-frame new/hold agreement with the sheet's sample_frame (ground truth for the previs)
    agree = tot = 0
    thr_of = {}
    for r in out_runs:
        if r.get("threshold") is not None:
            a0, a1 = (int(x) for x in r["frames"].split("-"))
            for f in range(a0, a1 + 1):
                thr_of[f] = r["threshold"]
    for i in range(1, n):
        f = film[i]
        if f in thr_of and f in sample and (f - 1) in sample:      # only runs judged on spikes (low change floor)
            truth_new = sample[f] != sample[f - 1]
            meas_new = d[i] > thr_of[f]
            tot += 1
            agree += int(truth_new == meas_new or (truth_new and not meas_new))   # a held drawing on a grid frame is fine
    res = dict(video=os.path.basename(a.video), frames=n, film_offset=a.film_offset, masks=bool(a.masks),
               runs=out_runs, runs_matching=sum(r["match"] for r in out_runs), runs_total=len(out_runs),
               per_frame_no_off_grid_change=round(agree / tot, 4) if tot else None, per_frame_judged=tot,
               thresholds=dict(hold_level=HOLD_LEVEL, contrast=CONTRAST))
    for r in out_runs:
        print(f"{r['cut']} {r['frames']:>9}  expected {str(r['expected']):>5}  measured {str(r['measured']):>5}  {'OK' if r['match'] else 'DIFF'}  {({k: v for k, v in r.items() if k in ('method', 'floor', 'contrast', 'changed', 'off_grid_changes')})}")
    print(f"runs matching: {res['runs_matching']}/{res['runs_total']}   frames without off-grid change: {res['per_frame_no_off_grid_change']} of {tot} judged")
    if a.out:
        json.dump(res, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
