"""Assemble the v4.1 videos and sheets on the global 75 s timeline (1800 frames @24 fps).

python post.py
Inputs : ../frames/beauty/beauty_GGGG.png (960x540; title-card frames are not rendered)
         ../frames/id960/id_1501..1504.png (C11 impact silhouettes), ../frames/id_lo/ (320x180 ID masks)
         ../keyframes/beauty_GGGG.png (1920x1080)
         ../audio_mix/previs_mix_75s.wav (real recordings only, made by sfx_mix.py; not committed)
Outputs: ../previs_review_75s.mp4 (overlays + temp track), ../previs_clean_75s.mp4 (no overlays, no text, silent),
         ../clean_act1.mp4 / clean_act2.mp4 / clean_act3.mp4 (silent slices), ../previs_review_finisher_30s.mp4 (optional
         30 s export of act 3 with its part of the track), ../contact_sheet.png, ../keyposes_contact.png
No sound is generated here (v3's procedural temp track was removed in v4.1).
"""
import os
import sys
import json
import shutil
import subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
import timeline as T
from keyframes import keyframes

O = C.OUT
FR = os.path.join(O, "frames")
TMP = os.path.join(FR, "_seq")
W, H = 960, 540
FONT = "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"
DESAT = 0.15            # saturation kept while time is stopped (enso closes at 1188, resumes 1668)
MIX = os.path.join(O, "audio_mix", "previs_mix_75s.wav")
CARD_CUT = {}
for c in T.CUTS:
    if c[5] is None:
        for f in range(c[1], c[2]):
            CARD_CUT[f] = c[0]
C11_IMPACT = {f + T.OFF: k for f, k in C.IMPACT_KIND.items()}          # 1501..1504 (white / silhouette)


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
    if f in CARD_CUT:
        im = Image.new("RGB", (W, H), (0, 0, 0))
    elif f in C11_IMPACT:
        im = clean_frame(f - 1, cache)      # C11 impact markers sit on the 420 hit-stop: clean shows the previous frame
    else:
        im = beauty(f)
        if not T.time_running(f):
            im = desaturate(im, DESAT)
    cache[f] = im
    return im


def silhouette(f, inverse=False):
    a = np.asarray(Image.open(os.path.join(FR, "id960", f"id_{f:04d}.png")).convert("RGB")).astype(int)
    m = a.max(axis=2) > 100
    out = np.full((H, W, 3), 0 if inverse else 255, np.uint8)
    out[m] = 255 if inverse else 0
    return Image.fromarray(out)


def magenta_negative(im):
    """B07 impact marker (review only): negative image pushed to magenta."""
    a = 255 - np.asarray(im).astype(np.int32)
    lum = a.mean(axis=2)
    out = np.stack([np.clip(lum * 1.1 + 40, 0, 255), lum * 0.25, np.clip(lum * 1.0 + 30, 0, 255)], axis=2)
    return Image.fromarray(out.astype(np.uint8))


def pending_damage(f):
    """Delayed hits stored while time is stopped; released at 1670."""
    if f >= 590 + T.OFF or f < T.TIME_STOP[0]:
        return 0
    return sum(1 for h in C.HITS if h + T.OFF <= f)


def cue_index():
    """frame -> cue instance ids placed there (from the mixer report)."""
    p = os.path.join(O, "audio_report.json")
    out = {}
    if os.path.exists(p):
        for r in json.load(open(p))["cues"]:
            out.setdefault(int(r["frame"]), []).append(r["inst"].split("#")[0])
    return out


CUES = cue_index()
BEAT_TXT = {1: "1s", 2: "2s", 3: "3s", "hold": "HOLD", "card": "CARD", "slow": "0.01x hit-stop"}


def review_frame(f, cache):
    cut = T.cut_of(f)
    if f in CARD_CUT:
        cid = CARD_CUT[f]
        im = Image.new("RGB", (W, H), (18, 18, 18))
        d = ImageDraw.Draw(im)
        d.text((W // 2, H // 2 - 20), T.CARD_TEXT.get(cid, cid), font=font(64), fill=(235, 235, 235), anchor="mm")
        sub = f"title card {cid} (black in clean)"
        if cid in getattr(T, "CARD_PROVISIONAL", {}):
            sub += " - PROVISIONAL: " + T.CARD_PROVISIONAL[cid].split(" - ")[-1]
        d.text((W // 2, H // 2 + 50), sub, font=font(20), fill=(170, 170, 170), anchor="mm")
    elif f in T.IMPACT_KIND and T.IMPACT_KIND[f] == "magenta_neg":
        im = magenta_negative(beauty(f))
    elif f in C11_IMPACT:
        kind = C11_IMPACT[f]
        im = Image.new("RGB", (W, H), (255, 255, 255)) if kind == "white" else silhouette(f, inverse=(kind == "inv"))
    else:
        im = clean_frame(f, cache).copy()
    d = ImageDraw.Draw(im)
    bt = T.beat_of(f)
    loc = f" (finisher f{f - T.OFF:03d})" if f >= T.OFF else ""
    mute = ""
    if f < T.OFF:
        mute = "  MUTE " + BEAT_TXT.get(T._run(T.ENEMY_BEATS, f)[2], "?")
    lines = [f"{cut[0]}  g{f:04d}{loc}  {f / T.FPS:05.2f}s  her {BEAT_TXT.get(bt, bt)}{mute}",
             T.ACTS[T.act_of(f)][0],
             ("TIME: RUN" if T.time_running(f) else "TIME: STOP") + (f"   PENDING DAMAGE: {pending_damage(f)}" if f >= T.OFF else "")]
    ev = T.events_of(f)
    if ev:
        lines.append("EVENT: " + ", ".join(ev))
    if f in CUES:
        lines.append("SOUND: " + ", ".join(CUES[f]))
    if 590 + T.OFF <= f < 600 + T.OFF:
        lines.append("1670 FX LAYERS START: light / radial blur / particles / heat haze / scene colour")
    d.rectangle((0, 0, 760, 24 * len(lines) + 10), fill=(0, 0, 0))
    for i, t in enumerate(lines):
        col = (255, 255, 255)
        if t.startswith("TIME: STOP"):
            col = (120, 200, 255)
        if t.startswith("EVENT") or t.startswith("1670"):
            col = (255, 210, 80)
        if t.startswith("SOUND"):
            col = (150, 255, 150)
        d.text((8, 6 + 24 * i), t[:86], font=font(18), fill=col)
    if f in T.IMPACT:
        d.text((W - 10, H - 10), "IMPACT FRAME MARKER (review only)", font=font(18), fill=(255, 60, 60), anchor="rd")
    return im


def encode(seq_dir, out, start=0, n=T.NFRAMES, audio=None, audio_start_s=0.0):
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(T.FPS), "-start_number", str(start), "-i",
           os.path.join(seq_dir, "%04d.png")]
    if audio:
        cmd += ["-ss", "%.4f" % audio_start_s, "-t", "%.4f" % (n / T.FPS), "-i", audio]
    cmd += ["-frames:v", str(n), "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", "-r", str(T.FPS)]
    cmd += ["-c:a", "aac", "-b:a", "160k", "-shortest"] if audio else ["-an"]
    cmd += [out]
    subprocess.run(cmd, check=True)


def contact_sheet(path):
    tw, th = 320, 180
    cards = []
    for c in T.CUTS:
        mid = (c[1] + c[2]) // 2
        if c[5] is None:
            im = Image.new("RGB", (tw, th), (20, 20, 20))
            ImageDraw.Draw(im).text((tw // 2, th // 2), T.CARD_TEXT.get(c[0], "card"), font=font(26), fill=(200, 200, 200), anchor="mm")
        else:
            im = beauty(mid).resize((tw, th))
        cards.append((im, f"{c[0]} g{c[1]}-{c[2] - 1} (mid {mid})"))
    for f, label in keyframes().items():
        p = os.path.join(O, "keyframes", f"beauty_{f:04d}.png")
        if os.path.exists(p):
            cards.append((Image.open(p).convert("RGB").resize((tw, th)), f"KEY g{f}: {label}"))
    cols, lab = 8, 24
    rows = (len(cards) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * (th + lab) + 50), (10, 10, 10))
    d = ImageDraw.Draw(sheet)
    d.text((10, 10), "XIYIN vs MUTE previs Step A v4.1 - contact sheet (one thumb per cut, then the Step B key frames)", font=font(26), fill=(255, 255, 255))
    for i, (im, label) in enumerate(cards):
        x, y = (i % cols) * tw, 50 + (i // cols) * (th + lab)
        sheet.paste(im, (x, y))
        d.text((x + 4, y + th + 3), label[:44], font=font(15), fill=(230, 230, 230))
    sheet.save(path)


def keyposes_contact(path):
    """Every 3rd frame of every 3s run as a black-on-white silhouette (readability test)."""
    frames = []
    for a, b, bt in T.BEATS:
        if bt == 3:
            frames += [(f, T.cut_of(f)[0]) for f in range(a, b, 3)]
    tw, th, lab, cols = 160, 90, 16, 14
    rows = (len(frames) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * (th + lab) + 40), (255, 255, 255))
    d = ImageDraw.Draw(sheet)
    d.text((8, 8), "Key poses on 3s - silhouettes only (hero + sword + MUTE from the ID masks), global frames", font=font(22), fill=(0, 0, 0))
    for i, (f, cid) in enumerate(frames):
        a = np.asarray(Image.open(os.path.join(FR, "id_lo", f"id_{f:04d}.png")).convert("RGB")).astype(int)
        m = a.max(axis=2) > 100
        sil = np.full(m.shape + (3,), 255, np.uint8)
        sil[m] = 0
        im = Image.fromarray(sil).resize((tw - 4, th - 4))
        x, y = (i % cols) * tw, 40 + (i // cols) * (th + lab)
        sheet.paste(im, (x + 2, y + 2))
        ImageDraw.Draw(sheet).rectangle((x + 1, y + 1, x + tw - 2, y + th - 2), outline=(180, 180, 180))
        d.text((x + 4, y + th), f"{cid} g{f}", font=font(12), fill=(60, 60, 60))
    sheet.save(path)


def main():
    if os.path.exists(TMP):
        shutil.rmtree(TMP)
    os.makedirs(os.path.join(TMP, "clean"))
    os.makedirs(os.path.join(TMP, "review"))
    cache = {}
    for f in range(T.NFRAMES):
        clean_frame(f, cache).save(os.path.join(TMP, "clean", f"{f:04d}.png"))
        review_frame(f, cache).save(os.path.join(TMP, "review", f"{f:04d}.png"))
        for k in [k for k in cache if k < f - 2]:
            del cache[k]
    audio = MIX if os.path.exists(MIX) else None
    encode(os.path.join(TMP, "clean"), os.path.join(O, "previs_clean_75s.mp4"))
    for k, (_, a, b) in T.ACTS.items():
        encode(os.path.join(TMP, "clean"), os.path.join(O, f"clean_act{k}.mp4"), start=a, n=b - a)
    encode(os.path.join(TMP, "review"), os.path.join(O, "previs_review_75s.mp4"), audio=audio)
    encode(os.path.join(TMP, "review"), os.path.join(O, "previs_review_finisher_30s.mp4"), start=T.OFF, n=T.NFRAMES - T.OFF,
           audio=audio, audio_start_s=T.OFF / T.FPS)
    contact_sheet(os.path.join(O, "contact_sheet.png"))
    keyposes_contact(os.path.join(O, "keyposes_contact.png"))
    print("POST OK", "audio" if audio else "NO AUDIO")


if __name__ == "__main__":
    main()
