"""v5 act 2 deliverables after the final render: dead frames measured on the clean videos (v4.2b vs v5), framing on
frames/id_lo, the act 2 comparison video, and the 'v5 new items' section appended to checks.md.

python tools/v5_act2_finish.py OLD_CLEAN.mp4 V5_CHECKS.json
"""
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
O = os.path.abspath(os.path.join(HERE, "..", ".."))
A, B, FPS, CARD = 360, 1080, 24, (984, 1008)
FONT = "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"


def dead_frames(mp4):
    cmd = ["ffmpeg", "-nostdin", "-loglevel", "error", "-i", mp4, "-vf", "scale=192:108,format=gray", "-f", "rawvideo", "-"]
    raw = subprocess.check_output(cmd)
    fr = np.frombuffer(raw, np.uint8).reshape(-1, 108, 192).astype(np.float32)
    d = np.zeros(len(fr))
    d[1:] = np.abs(fr[1:] - fr[:-1]).mean(axis=(1, 2))
    runs, cur = [], []
    for g in range(A + 1, B):
        if CARD[0] <= g < CARD[1]:
            if cur:
                runs.append((cur[0] - 1, cur[-1])); cur = []
            continue
        if d[g] < 0.6:
            cur.append(g)
        elif cur:
            runs.append((cur[0] - 1, cur[-1])); cur = []
    if cur:
        runs.append((cur[0] - 1, cur[-1]))
    long_ = [r for r in runs if r[1] - r[0] + 1 >= 12]
    tot = sum(r[1] - r[0] + 1 for r in long_)
    n = (B - A) - (CARD[1] - CARD[0])
    return {"runs_ge_0.5s": long_, "dead_s": round(tot / FPS, 2), "share": round(tot / n, 3)}


def compare_video(old_dir, new_dir, out):
    tmp = os.path.join(O, "v5_act2", "_cmp")
    os.makedirs(tmp, exist_ok=True)
    f = ImageFont.truetype(FONT, 22)
    for g in range(A, B):
        ims = []
        for d, lab in ((old_dir, "v4.2b"), (new_dir, "v5")):
            p = os.path.join(d, f"beauty_{g:04d}.png")
            im = Image.open(p).convert("RGB") if os.path.exists(p) else Image.new("RGB", (960, 540))
            dr = ImageDraw.Draw(im)
            dr.rectangle((0, 0, 170, 30), fill=(0, 0, 0))
            dr.text((6, 3), f"{lab}  {g}", fill=(255, 255, 255), font=f)
            ims.append(im)
        c = Image.new("RGB", (960, 1080))
        c.paste(ims[0], (0, 0)); c.paste(ims[1], (0, 540))
        c.save(os.path.join(tmp, f"c_{g:04d}.png"))
    mix = os.path.join(O, "audio_mix", "previs_mix_75s.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-start_number", str(A), "-i", os.path.join(tmp, "c_%04d.png"),
                    "-ss", "%.4f" % (A / FPS), "-t", "%.4f" % ((B - A) / FPS), "-i", mix, "-map", "0:v", "-map", "1:a",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "22", "-c:a", "aac", "-b:a", "160k", "-frames:v", str(B - A), out], check=True)
    for n in os.listdir(tmp):
        os.remove(os.path.join(tmp, n))
    os.rmdir(tmp)


def main(old_clean, v5json):
    R = json.load(open(v5json))
    R["dead_frames"] = {"v4.2b": dead_frames(old_clean), "v5": dead_frames(os.path.join(O, "previs_clean_75s.mp4"))}
    compare_video(os.path.join(O, "v5_baseline", "beauty_act2_v42b"), os.path.join(O, "frames", "beauty"),
                  os.path.join(O, "v5_act2", "v5_act2_compare.mp4"))
    json.dump(R, open(os.path.join(O, "v5_checks.json"), "w"), indent=1, ensure_ascii=False)
    print(json.dumps(R["dead_frames"]))


if __name__ == "__main__":
    main(*sys.argv[1:])
