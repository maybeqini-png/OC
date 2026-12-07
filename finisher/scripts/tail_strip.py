"""v4.2 acceptance 9: tail before / after, frames 130, 160, 336, 548, 564, 700, 1584, 1700.

python tail_strip.py  -> ../tail_fix_strip.png
Before = the v4.1 beauty frames kept in ../tail_before/ (copied before the v4.2 re-render); after = ../frames/beauty.
Each pair: before on top, after below, full frame (960x540 renders shown at 480x270).
"""
import os
from PIL import Image, ImageDraw

O = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
FRAMES = [130, 160, 336, 548, 564, 700, 1584, 1700]
TW, TH, LAB, GAP = 480, 270, 22, 8


def main():
    cols = 4
    rows = (len(FRAMES) + cols - 1) // cols
    cw, ch = TW + GAP, 2 * (TH + LAB) + GAP
    out = Image.new("RGB", (cols * cw + GAP, rows * ch + GAP + 30), (24, 24, 24))
    d = ImageDraw.Draw(out)
    d.text((GAP, 8), "XIYIN tail: v4.1 (top, tail ran forwards through the pelvis) vs v4.2 (bottom, J-shaped, backwards)",
           fill=(235, 235, 235))
    for k, f in enumerate(FRAMES):
        x = GAP + (k % cols) * cw
        y = 30 + GAP + (k // cols) * ch
        for j, (lab, path) in enumerate((("before (v4.1)", os.path.join(O, "tail_before", f"beauty_{f:04d}.png")),
                                         ("after (v4.2)", os.path.join(O, "frames", "beauty", f"beauty_{f:04d}.png")))):
            yy = y + j * (TH + LAB)
            d.text((x, yy + 4), f"frame {f}  {lab}", fill=(255, 220, 0) if j else (200, 200, 200))
            im = Image.open(path).convert("RGB").resize((TW, TH), Image.LANCZOS)
            out.paste(im, (x, yy + LAB))
    p = os.path.join(O, "tail_fix_strip.png")
    out.save(p)
    print("written", p, out.size)


if __name__ == "__main__":
    main()
