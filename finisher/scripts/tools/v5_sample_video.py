"""v5 sample: B03-B05 (444-575) video with its part of the new mix, the v4.2b / v5 comparison (stacked) and a strip.

python tools/v5_sample_video.py
Inputs : ../v5_sample/beauty/beauty_GGGG.png (v5), ../frames/beauty/beauty_GGGG.png (v4.2b, untouched),
         ../audio_mix/previs_mix_75s.wav (v5 mix)
Outputs: ../v5_sample/v5_B03-B05_sample.mp4, ../v5_sample/v5_B03-B05_compare.mp4, ../v5_sample/v5_B03-B05_strip.png
"""
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
O = os.path.join(HERE, "..", "..")
NEW = os.path.join(O, "v5_sample", "beauty")
OLD = os.path.join(O, "frames", "beauty")
OUT = os.path.join(O, "v5_sample")
MIX = os.path.join(O, "audio_mix", "previs_mix_75s.wav")
A, B, FPS = 444, 576, 24
FONT = "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"


def frame(d, g):
    return Image.open(os.path.join(d, f"beauty_{g:04d}.png")).convert("RGB")


def label(im, text):
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONT, 22)
    d.rectangle((0, 0, 12 + 13 * len(text), 30), fill=(0, 0, 0))
    d.text((6, 3), text, fill=(255, 255, 255), font=f)
    return im


def encode(seq, out, pattern, audio=True):
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-start_number", str(A), "-i", os.path.join(seq, pattern)]
    if audio:
        cmd += ["-ss", "%.4f" % (A / FPS), "-t", "%.4f" % ((B - A) / FPS), "-i", MIX, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-frames:v", str(B - A), out]
    subprocess.run(cmd, check=True)


def main():
    tmp = os.path.join(OUT, "_cmp")
    os.makedirs(tmp, exist_ok=True)
    for g in range(A, B):
        top = label(frame(OLD, g), f"v4.2b  {g}")
        bot = label(frame(NEW, g), f"v5  {g}")
        im = Image.new("RGB", (top.width, top.height * 2))
        im.paste(top, (0, 0))
        im.paste(bot, (0, top.height))
        im.save(os.path.join(tmp, f"cmp_{g:04d}.png"))
    encode(NEW, os.path.join(OUT, "v5_B03-B05_sample.mp4"), "beauty_%04d.png")
    encode(tmp, os.path.join(OUT, "v5_B03-B05_compare.mp4"), "cmp_%04d.png")
    tw, th, cols = 240, 135, 11
    fr = list(range(A, B, 2))
    rows = (len(fr) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * (th + 18)), (0, 0, 0))
    d = ImageDraw.Draw(sheet)
    f = ImageFont.truetype(FONT, 14)
    for k, g in enumerate(fr):
        x, y = (k % cols) * tw, (k // cols) * (th + 18)
        sheet.paste(frame(NEW, g).resize((tw, th)), (x, y + 18))
        d.text((x + 3, y + 1), str(g), fill=(255, 255, 0), font=f)
    sheet.save(os.path.join(OUT, "v5_B03-B05_strip.png"))
    for n in os.listdir(tmp):
        os.remove(os.path.join(tmp, n))
    os.rmdir(tmp)
    print("ok")


if __name__ == "__main__":
    sys.exit(main())
