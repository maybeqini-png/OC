"""Singing mouths for XIYIN, drawn the way anime mouths are drawn (studied on pixivision features 猫口 / ドヤ顔 / 八重歯 /
歌うキャラクター): compact, centred under the nose, ~1/3 of the eye spacing wide, upper edge a soft curve with the
corners up, dark-rose inside with a pink tongue, rounded lower edge.

Guide = owner's original face crop with the closed smile removed and a rough mouth blob painted in face-aligned
coordinates; NAI V5 img2img (strength ~0.5) then draws the actual mouth. face_patches.py keeps only the mouth region.
"""
import io, json, math, sys, time, base64
import numpy as np, cv2
from PIL import Image, ImageDraw
sys.path.insert(0, '/home/user/OC/.claude/skills/oc-gen/scripts')
import nai
from types import SimpleNamespace

G = '/home/user/OC/luvitbaby/art/gen/face'
PLATE = '/home/user/OC/luvitbaby/art/final/hero_plate.png'
X0, Y0 = 1040, 300
ANG = -31.4                      # face tilt (eye line)
MC = (656 - 4, 652 + 6)          # mouth centre in crop coords (smile centre, slightly toward the nose side)
CH = ("1girl, solo, cat girl, dark blue hair, messy bangs, hair between eyes, blue eyes, half-closed eyes, light blue cat hair clip, "
      "white headphones, lying on side, head on pillow, close-up, face, light blush")
ST = "anime illustration, clean lineart, flat cel shading, soft pastel blue palette, moe, masterpiece, best quality, very aesthetic"
NEG = ("lowres, bad anatomy, text, watermark, signature, jpeg artifacts, blurry, realistic, 3d, lipstick, red lips, thick lips, "
       "big mouth, wide mouth, teeth, fangs, tongue out, deformed mouth, extra mouth, asymmetrical mouth, multiple views")


def b64im(im):
    buf = io.BytesIO(); im.save(buf, 'PNG'); return base64.b64encode(buf.getvalue()).decode()


def base_without_smile():
    im = np.asarray(Image.open(PLATE).convert('RGB'))[Y0:Y0 + 1024, X0:X0 + 1024].copy()
    r, g, b = [im[..., i].astype(int) for i in range(3)]
    L = 0.3 * r + 0.59 * g + 0.11 * b
    reg = np.zeros(L.shape, np.uint8)
    cv2.ellipse(reg, (656, 652), (95, 45), ANG, 0, 360, 1, -1)
    line = ((L < 225) & (r > b + 6) & (reg > 0)).astype(np.uint8) * 255
    return cv2.inpaint(im, cv2.dilate(line, np.ones((5, 5), np.uint8)), 7, cv2.INPAINT_TELEA)


def paint(im, w, h, kind):
    """rough mouth blob in face-aligned coords (upright), rotated onto the tilted face"""
    S = 4; B = 220
    lay = Image.new('RGBA', (B * S, B * S), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    cx = cy = B * S / 2
    top = cy - h * S * 0.40; bot = cy + h * S * 0.60
    if kind == 'O':
        d.ellipse([cx - w * S / 2, top, cx + w * S / 2, bot], fill=(150, 62, 78, 255))
        d.ellipse([cx - w * S * 0.32, cy + h * S * 0.12, cx + w * S * 0.32, bot - S * 2], fill=(232, 134, 146, 255))
    else:
        # rounded "D" (flat-ish top, round bottom), corners up
        pts = [(cx - w * S / 2, top - h * S * 0.06)]
        for k in range(1, 20):
            a = math.pi * k / 20
            pts.append((cx - w * S / 2 * math.cos(a), top + (bot - top) * math.sin(a) ** 0.85))
        pts.append((cx + w * S / 2, top - h * S * 0.06))
        d.polygon(pts, fill=(150, 62, 78, 255))
        d.ellipse([cx - w * S * 0.30, cy + h * S * 0.10, cx + w * S * 0.30, bot - S * 1], fill=(232, 134, 146, 255))
        d.line([(cx - w * S / 2 - 4 * S, top - h * S * 0.10), (cx + w * S / 2 + 4 * S, top - h * S * 0.10)], fill=(120, 50, 62, 255), width=int(2.4 * S))
    lay = lay.resize((B, B), Image.LANCZOS).rotate(-ANG, resample=Image.BICUBIC)
    out = Image.fromarray(im).convert('RGBA')
    out.alpha_composite(lay, (int(MC[0] - B / 2), int(MC[1] - B / 2)))
    return out.convert('RGB')


JOBS = {  # name: (w, h, kind, tags, strength)
    'A2': (66, 44, 'D', 'open mouth, singing, :d, smile, small mouth', 0.52),
    'E2': (60, 28, 'D', 'open mouth, smile, singing, small mouth', 0.50),
    'O2': (38, 40, 'O', 'open mouth, :o, singing, small mouth', 0.52),
}


def run(name, seed):
    w, h, kind, tags, strength = JOBS[name]
    g = paint(base_without_smile(), w, h, kind)
    g.save(f'{G}/{name}_guide.png')
    prompt = f'{tags}, {CH}, {ST}'
    a = SimpleNamespace(w=1024, h=1024, scale=5.0, steps=28, seed=seed, prompt=prompt, negative=NEG, charref=None)
    p = nai.params(a, {"image": b64im(g), "strength": strength, "noise": 0, "extra_noise_seed": seed})
    body = {"input": prompt, "model": "nai-diffusion-5-full", "action": "img2img", "parameters": p}
    before = nai.anlas()
    raw, ct = nai.call('/ai/generate-image', body)
    out = f'{G}/{name}_i2i_s{seed}.png'
    nai.save(raw, ct, out)
    after = nai.anlas()
    open(f'{G}/manifest.jsonl', 'a').write(json.dumps({"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "cmd": "img2img",
        "model": "nai-diffusion-5-full", "guide": f'{name}_guide.png', "strength": strength, "prompt": prompt, "negative": NEG,
        "seed": seed, "size": [1024, 1024], "out": out, "anlas_before": before, "anlas_after": after}, ensure_ascii=False) + '\n')
    print(f'{name} s{seed}: cost {before - after}', flush=True)


if __name__ == '__main__':
    for n in sys.argv[1].split(','):
        for s in [int(x) for x in sys.argv[2].split(',')]:
            run(n, s)
