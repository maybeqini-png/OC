"""v4.2 (main window, scene-contact round): before / after images of the visible contact fixes.

python contact_strip.py  -> ../contact_fix_strip.png
Before = the same frames rendered from the v4.2a .blend (the one the full beauty pass used; ../contact_before/,
RENDER_BLEND=... render.py beauty); after = ../frames/beauty. Each row: before | after (full frame at 480x270), then
before | after cropped to the pixels that changed between the two (padded, 16:9), so a few-mm fix is readable.
"""
import os
from PIL import Image, ImageDraw, ImageChops

O = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ROWS = [
    (74, "A02 74: soles raised 6.4 mm in this cut (feet were 6.4 mm in the ground, 12.6 px at 1920)"),
    (456, "B03 456: MUTE now chops - its wrist comes down in front and her kojiri cuts it (seen, 4.8 mm off); v4.2a: arm held up, club through it"),
    (470, "B03 470: kojiri 5-8 mm off MUTE's shin (v4.2a: the club went through the thigh into the hips); stance turned -100 deg"),
    (502, "B04 502: right knee points forward-up, leg off the axe haft (25.6 mm in -> 0)"),
    (527, "B04 527: vault path keeps pelvis / chest >= 1 cm off the breastplate"),
    (632, "B08 632: back on the pillar at impact (<= 5 mm), tail no longer in the pillar"),
    (660, "B08 660: scabbard flat on the floor, sageo cord and beads on the floor, tail round her right side"),
    (1038, "B16 1038: kojiri 0.8 mm off the haft, blade and scabbard clear of her right forearm (1038-1057)"),
    (1398, "C09 1398 (hit-stop): ahoge out of MUTE (38.8 mm in -> 0), hit-stop frames unchanged"),
    (1428, "C09 1428: hands / forearms / chest no longer through each other (1424-1431)"),
]
TW, TH, LAB, GAP = 480, 270, 22, 8


def crop_box(a, b):
    """Changed-pixel box (padded, 16:9, at least 160x90) in a 960x540 frame."""
    d = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > 24 else 0)
    bb = d.getbbox()
    W, H = a.size
    if bb is None:
        return (0, 0, W, H)
    x0, y0, x1, y1 = bb
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    w = max(x1 - x0 + 40, (y1 - y0 + 40) * 16 / 9, 160)
    w = min(w, W)
    h = w * 9 / 16
    x0 = min(max(cx - w / 2, 0), W - w)
    y0 = min(max(cy - h / 2, 0), H - h)
    return (int(x0), int(y0), int(x0 + w), int(y0 + h))


def main():
    cw = 4 * (TW + GAP) + GAP
    rh = TH + LAB + GAP
    out = Image.new("RGB", (cw, 30 + len(ROWS) * rh + GAP), (24, 24, 24))
    d = ImageDraw.Draw(out)
    d.text((GAP, 8), "Scene contacts: before (v4.2a .blend) | after | before, changed area | after, changed area",
           fill=(235, 235, 235))
    for k, (f, lab) in enumerate(ROWS):
        a = Image.open(os.path.join(O, "contact_before", f"beauty_{f:04d}.png")).convert("RGB")
        b = Image.open(os.path.join(O, "frames", "beauty", f"beauty_{f:04d}.png")).convert("RGB")
        box = crop_box(a, b)
        y = 30 + k * rh
        d.text((GAP, y + 4), lab, fill=(255, 220, 0))
        for j, im in enumerate((a, b, a.crop(box), b.crop(box))):
            out.paste(im.resize((TW, TH), Image.LANCZOS), (GAP + j * (TW + GAP), y + LAB))
    p = os.path.join(O, "contact_fix_strip.png")
    out.save(p)
    print("written", p, out.size)


if __name__ == "__main__":
    main()
