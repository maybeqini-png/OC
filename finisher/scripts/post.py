"""Assemble clean/review videos, slices, temp audio, contact sheets and the daily-cut preview (Step A v3).

python post.py
Inputs : ../frames/beauty/beauty_XXXX.png (960x540; title-card frames are not rendered)
         ../frames/id960/id_0421..0424.png (silhouettes for impact markers), ../frames/id_lo/ (320x180 ID masks)
         ../keyframes/beauty_XXXX.png (1920x1080)
Outputs: ../previs_clean_30s.mp4, ../clean_seg01..03.mp4, ../previs_review_30s.mp4, ../temp_audio.wav,
         ../contact_sheet.png, ../keyposes_contact.png, ../daily_cut_8s.csv, ../daily_cut_8s_preview.mp4
"""
import os
import sys
import csv
import wave
import shutil
import subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
from keyframes import keyframes

O = C.OUT
FR = os.path.join(O, "frames")
TMP = os.path.join(FR, "_seq")
W, H = 960, 540
FONT = "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"
SR = 48000
DESAT = 0.15          # saturation kept while time is stopped (v3 C04: desaturate at f108)


def font(sz):
    try:
        return ImageFont.truetype(FONT, sz)
    except Exception:
        return ImageFont.load_default()


def beauty(f):
    return Image.open(os.path.join(FR, "beauty", f"beauty_{f:04d}.png")).convert("RGB")


def desaturate(im, k):
    a = np.asarray(im).astype(np.float32)
    lum = (a[..., 0] * 0.2126 + a[..., 1] * 0.7152 + a[..., 2] * 0.0722)[..., None]
    return Image.fromarray(np.clip(lum + (a - lum) * k, 0, 255).astype(np.uint8))


def clean_frame(f, cache):
    if f in cache:
        return cache[f]
    if f in C.CARDS:
        im = Image.new("RGB", (W, H), (0, 0, 0))
    elif f in C.IMPACT:
        im = clean_frame(f - 1, cache)      # impact markers are replaced by the previous frame
    else:
        im = beauty(f)
        if not C.time_running(f):
            im = desaturate(im, DESAT)
    cache[f] = im
    return im


def silhouette(f, inverse=False):
    a = np.asarray(Image.open(os.path.join(FR, "id960", f"id_{f:04d}.png")).convert("RGB")).astype(int)
    m = a.max(axis=2) > 100
    out = np.full((H, W, 3), 0 if inverse else 255, np.uint8)
    out[m] = 255 if inverse else 0
    return Image.fromarray(out)


def pending_damage(f):
    """G9: delayed hits stored while time is stopped; released (zeroed) at 590."""
    if f >= 590 or f < C.TIME_STOP[0]:
        return 0
    return sum(1 for h in C.HITS if h <= f)


FX_LAYERS_590 = "590 FX LAYERS START: light / radial blur / particles / heat haze / scene colour"


def review_frame(f, cache):
    cut = C.cut_of(f)
    if f in C.CARDS:
        im = Image.new("RGB", (W, H), (18, 18, 18))
        d = ImageDraw.Draw(im)
        n = 1 if f < 300 else 2
        d.text((W // 2, H // 2 - 30), "技名カード" + ("①" if n == 1 else "②"), font=font(64), fill=(235, 235, 235), anchor="mm")
        d.text((W // 2, H // 2 + 40), f"TITLE CARD {n} (placeholder - black in clean)", font=font(22), fill=(160, 160, 160), anchor="mm")
    elif f in C.IMPACT:
        kind = C.IMPACT_KIND[f]
        im = Image.new("RGB", (W, H), (255, 255, 255)) if kind == "white" else silhouette(f, inverse=(kind == "inv"))
    else:
        im = clean_frame(f, cache).copy()
    d = ImageDraw.Draw(im)
    bt = C.beat_of(f)
    beat = {1: "1s (一拍一)", 2: "2s (一拍二)", 3: "3s (一拍三)", "hold": "HOLD (停)", "card": "CARD",
            "slow": "0.01x (顿帧)"}[bt]
    lines = [f"{cut[0]}  f{f:03d}  {f / C.FPS:05.2f}s  beat {beat}", C.SEGMENTS[cut[3]][0],
             ("TIME: RUN" if C.time_running(f) else "TIME: STOP") + f"   PENDING DAMAGE: {pending_damage(f)}"]
    ev = C.events_of(f)
    if ev:
        lines.append("EVENT: " + ", ".join(ev))
    if 590 <= f < 600:
        lines.append(FX_LAYERS_590)
    d.rectangle((0, 0, 700, 26 * len(lines) + 10), fill=(0, 0, 0))
    for i, t in enumerate(lines):
        col = (255, 255, 255)
        if t.startswith("TIME: STOP"):
            col = (120, 200, 255)
        if t.startswith("EVENT") or t.startswith("590"):
            col = (255, 210, 80)
        d.text((8, 6 + 26 * i), t[:80], font=font(19), fill=col)
    if f in C.IMPACT:
        d.text((W - 10, H - 10), "IMPACT FRAME MARKER (clean: previous frame)", font=font(18), fill=(255, 60, 60), anchor="rd")
    return im


def encode(seq_dir, out, start=0, n=C.NFRAMES, audio=None):
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(C.FPS), "-start_number", str(start), "-i",
           os.path.join(seq_dir, "%04d.png")]
    if audio:
        cmd += ["-i", audio]
    cmd += ["-frames:v", str(n), "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-pix_fmt", "yuv420p", "-r", str(C.FPS)]
    if audio:
        cmd += ["-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd += [out]
    subprocess.run(cmd, check=True)


# ----------------------------------------------------------------------------- temp audio (procedural; cue sheet = common.SOUNDS)
def env_adsr(n, a, d):
    t = np.arange(n) / SR
    return np.minimum(1.0, t / max(a, 1e-4)) * np.exp(-t / d)


def lowpass(x, k):
    return x if k <= 1 else np.convolve(x, np.ones(k) / k, mode="same")


def synth_audio():
    rng = np.random.default_rng(3)
    N = int(SR * C.NFRAMES / C.FPS)
    out = np.zeros(N)

    def at(f):
        return int(round(f / C.FPS * SR))

    def add(f, sig, gain=1.0):
        i = at(f)
        j = min(N, i + len(sig))
        out[i:j] += sig[: j - i] * gain

    def tone(dur, freq, noise, lp, decay=None):
        n = int(SR * dur)
        t = np.arange(n) / SR
        s = np.sin(2 * np.pi * freq * t * (1 - 0.4 * t / dur)) * (1 - noise) + rng.standard_normal(n) * noise
        return lowpass(s, lp) * env_adsr(n, 0.002, decay or dur / 4)

    def click(freq, dur, metal):
        n = int(SR * dur)
        t = np.arange(n) / SR
        s = np.sin(2 * np.pi * freq * t) + (0.6 * np.sin(2 * np.pi * freq * 2.71 * t) if metal else 0) + rng.standard_normal(n) * 0.3
        return s * env_adsr(n, 0.0005, dur / 5)

    def hyoshigi():     # hard wood clap: bright resonant knock
        n = int(SR * 0.22)
        t = np.arange(n) / SR
        s = (np.sin(2 * np.pi * 1150 * t) + 0.5 * np.sin(2 * np.pi * 2370 * t) + 0.4 * rng.standard_normal(n) * np.exp(-t / 0.004))
        return s * env_adsr(n, 0.0003, 0.035)

    def boom(dur, freq):
        n = int(SR * dur)
        t = np.arange(n) / SR
        s = np.sin(2 * np.pi * freq * t * (1 - 0.3 * t / dur)) + 0.4 * lowpass(rng.standard_normal(n), 60)
        return s * env_adsr(n, 0.004, dur / 3)

    # ambience runs only while time runs; hard cut at 108, returns from 590
    wind = lowpass(rng.standard_normal(N), 400) * 4.0
    gate = np.zeros(N)
    gate[: at(C.TIME_STOP[0])] = 1.0
    t = np.arange(N) / SR
    gate[at(590):] = np.clip((t[at(590):] - 590 / C.FPS) / 0.8, 0, 1)
    out += wind * gate * 0.08
    for f, kind, txt in C.SOUNDS:
        if kind == "env":
            if f == 0:
                add(f, tone(0.4, 140, 0.7, 6), 0.6)
            elif f == 14:
                add(f, tone(0.35, 70, 0.5, 20), 0.6)
            elif f == 30:
                add(f, click(1300, 0.35, True), 0.35)
                add(f, tone(0.2, 220, 0.6, 4), 0.3)
            else:
                add(f, tone(0.6, 60, 0.5, 30), 0.6)
        elif kind == "soft":
            add(f, click(5200, 0.05, False) * np.hanning(int(SR * 0.05)), 0.06)    # barely audible tick
        elif kind == "hardwood":
            add(f, hyoshigi(), 0.7)
        elif kind == "sharp":
            add(f, click(1800, 0.09, False) if f == 240 else click(3200, 0.25, True), 0.55 if f == 240 else 0.6)
        elif kind == "dull":
            add(f, lowpass(tone(0.12, 160, 0.5, 1), 80), 0.05)
        elif kind == "burst":
            for k, df in enumerate((0, 0.4, 0.8, 1.2, 1.6)):
                add(f + df, tone(0.35, 150 + 20 * k, 0.6, 3), 0.45)
            add(f, boom(2.2, 40), 0.9)
            add(f, lowpass(rng.standard_normal(int(SR * 0.8)), 2) * env_adsr(int(SR * 0.8), 0.002, 0.15), 0.35)
    return np.clip(out, -1, 1)


def write_wav(path, x):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32000).astype(np.int16).tobytes())


# ----------------------------------------------------------------------------- sheets
def contact_sheet(path):
    tw, th = 384, 216
    cards = []
    for c in C.CUTS:
        mid = (c[1] + c[2]) // 2
        if c[5] is None:
            im = Image.new("RGB", (tw, th), (20, 20, 20))
            ImageDraw.Draw(im).text((tw // 2, th // 2), "title card", font=font(26), fill=(200, 200, 200), anchor="mm")
        else:
            im = beauty(mid).resize((tw, th))
        cards.append((im, f"{c[0]} f{c[1]}-{c[2] - 1} (mid f{mid})"))
    for f, label in keyframes().items():
        p = os.path.join(O, "keyframes", f"beauty_{f:04d}.png")
        if os.path.exists(p):
            cards.append((Image.open(p).convert("RGB").resize((tw, th)), f"KEY f{f}: {label}"))
    cols, lab = 6, 26
    rows = (len(cards) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * (th + lab) + 50), (10, 10, 10))
    d = ImageDraw.Draw(sheet)
    d.text((10, 10), "Finisher previs Step A v3 - contact sheet (first 16: one thumb per cut; then key poses for Step B)", font=font(26), fill=(255, 255, 255))
    for i, (im, label) in enumerate(cards):
        x, y = (i % cols) * tw, 50 + (i // cols) * (th + lab)
        sheet.paste(im, (x, y))
        d.text((x + 4, y + th + 3), label[:48], font=font(17), fill=(230, 230, 230))
    sheet.save(path)


def keyposes_contact(path):
    """G6: every 3rd frame of every 3s section as a black-on-white silhouette (readability test)."""
    frames = []
    for a, b, bt in C.BEATS:
        if bt == 3:
            frames += [(f, C.cut_of(f)[0]) for f in range(a, b, 3)]
    tw, th, lab, cols = 192, 108, 18, 10
    rows = (len(frames) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * (th + lab) + 40), (255, 255, 255))
    d = ImageDraw.Draw(sheet)
    d.text((8, 8), "G6 key poses on 3s - silhouettes only (hero+sword+enemy from ID masks)", font=font(22), fill=(0, 0, 0))
    for i, (f, cid) in enumerate(frames):
        a = np.asarray(Image.open(os.path.join(FR, "id_lo", f"id_{f:04d}.png")).convert("RGB")).astype(int)
        m = a.max(axis=2) > 100
        sil = np.full(m.shape + (3,), 255, np.uint8)
        sil[m] = 0
        im = Image.fromarray(sil).resize((tw - 4, th - 4))
        x, y = (i % cols) * tw, 40 + (i // cols) * (th + lab)
        sheet.paste(im, (x + 2, y + 2))
        ImageDraw.Draw(sheet).rectangle((x + 1, y + 1, x + tw - 2, y + th - 2), outline=(180, 180, 180))
        d.text((x + 4, y + th), f"{cid} f{f}", font=font(14), fill=(60, 60, 60))
    sheet.save(path)


DAILY = [("C04", 84, 108, "mote lands, circle drawn, time stops"), ("C06", 220, 232, "two hyoshigi, halo stops"),
         ("C09", 296, 344, "four strikes in stopped time"), ("C11", 412, 460, "apex, the cut line, fall"),
         ("C14", 572, 608, "noto push -> click 588 -> 590 burst"), ("C16", 672, 696, "eyes close, mote fades")]


def daily_cut(audio, clean_dir):
    """Optional: 192-frame (8 s) daily-use edit; CSV + preview only, the main film is unchanged."""
    d = os.path.join(TMP, "daily")
    os.makedirs(d, exist_ok=True)
    rows, k, pieces = [], 0, []
    for cid, a, b, note in DAILY:
        rows.append({"order": len(rows) + 1, "cut": cid, "src_in": a, "src_out_excl": b, "frames": b - a,
                     "edit_in": k, "edit_out_excl": k + b - a, "note": note})
        for f in range(a, b):
            shutil.copy(os.path.join(clean_dir, f"{f:04d}.png"), os.path.join(d, f"{k:04d}.png"))
            k += 1
        pieces.append(audio[int(a / C.FPS * SR): int(b / C.FPS * SR)])
    assert k == 192, k
    with open(os.path.join(O, "daily_cut_8s.csv"), "w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        wr.writeheader()
        wr.writerows(rows)
    wav = os.path.join(TMP, "daily.wav")
    write_wav(wav, np.concatenate(pieces))
    encode(d, os.path.join(O, "daily_cut_8s_preview.mp4"), n=192, audio=wav)


def main():
    if os.path.exists(TMP):
        shutil.rmtree(TMP)
    os.makedirs(os.path.join(TMP, "clean"))
    os.makedirs(os.path.join(TMP, "review"))
    cache = {}
    for f in range(C.NFRAMES):
        clean_frame(f, cache).save(os.path.join(TMP, "clean", f"{f:04d}.png"))
        review_frame(f, cache).save(os.path.join(TMP, "review", f"{f:04d}.png"))
        for k in [k for k in cache if k < f - 2]:
            del cache[k]
    audio = synth_audio()
    wav = os.path.join(O, "temp_audio.wav")
    write_wav(wav, audio)
    encode(os.path.join(TMP, "clean"), os.path.join(O, "previs_clean_30s.mp4"))
    for i in range(3):
        encode(os.path.join(TMP, "clean"), os.path.join(O, f"clean_seg0{i + 1}.mp4"), start=240 * i, n=240)
    encode(os.path.join(TMP, "review"), os.path.join(O, "previs_review_30s.mp4"), audio=wav)
    contact_sheet(os.path.join(O, "contact_sheet.png"))
    keyposes_contact(os.path.join(O, "keyposes_contact.png"))
    daily_cut(audio, os.path.join(TMP, "clean"))
    print("POST OK")


if __name__ == "__main__":
    main()
