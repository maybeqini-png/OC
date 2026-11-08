"""Face variants via NAI V5 img2img on the 2x hero face crop with clean drawn guides, then region transplant.
(V5/V4.5 inpainting returned flat grey fills on this account in Nov 2026, see art/gen/face/manifest.jsonl.)"""
import os, sys, json, time, base64, io
sys.path.insert(0, '/home/user/OC/.claude/skills/oc-gen/scripts')
import nai, numpy as np, cv2
from types import SimpleNamespace
from PIL import Image
SP = '/tmp/claude-0/-home-user/320fa1b1-03c2-5ed8-970d-8d7b93bf5caa/scratchpad/art/final'
G = '/home/user/OC/luvitbaby/art/gen/face'
PLATE = '/home/user/OC/luvitbaby/art/final/hero_plate.png'
X0, Y0 = 1040, 300  # 1024 crop on the 2x plate (= 1x crop (520,150,512))
META = json.load(open(f'{SP}/hero_meta.json'))['patches']
CH = ("1girl, solo, cat girl, dark blue hair, messy bangs, hair between eyes, blue eyes, light blue cat hair clip, white headphones, "
      "lying on side, head on pillow, hugging white plush toy, close-up, face, light blush")
ST = "anime illustration, clean lineart, flat cel shading, soft pastel blue palette, moe, masterpiece, best quality, very aesthetic"
NEG = ("lowres, bad anatomy, text, watermark, signature, jpeg artifacts, blurry, realistic, 3d, lipstick, red lips, thick lips, "
       "big mouth, teeth, fangs, deformed mouth, extra mouth, asymmetrical eyes, cross-eyed, multiple views, blunt bangs")


def b64im(im):
    buf = io.BytesIO(); im.save(buf, 'PNG'); return base64.b64encode(buf.getvalue()).decode()


def guide(keys, name=None):
    if name and os.path.exists(f'{G}/{name}_guide.png'):  # stored guides (drawn patches no longer needed)
        return Image.open(f'{G}/{name}_guide.png').convert('RGB')
    im = Image.open(PLATE).convert('RGBA').crop((X0, Y0, X0 + 1024, Y0 + 1024))
    for k in keys:
        p = Image.open(f'{SP}/{META[k]["file"]}').convert('RGBA')
        x, y = META[k]['xy']
        im.alpha_composite(p, (x - X0, y - Y0))
    return im.convert('RGB')


def run(name, keys, expr, strength, seed):
    g = guide(keys, name)
    g.save(f'{G}/{name}_guide.png')
    prompt = f'{expr}, {CH}, {ST}'
    a = SimpleNamespace(w=1024, h=1024, scale=5.0, steps=28, seed=seed, prompt=prompt, negative=NEG, charref=None)
    p = nai.params(a, {"image": b64im(g), "strength": strength, "noise": 0, "extra_noise_seed": seed})
    body = {"input": prompt, "model": "nai-diffusion-5-full", "action": "img2img", "parameters": p}
    before = nai.anlas()
    raw, ct = nai.call('/ai/generate-image', body)
    out = f'{G}/{name}_i2i_s{seed}.png'
    nai.save(raw, ct, out)
    after = nai.anlas()
    open(f'{G}/manifest.jsonl', 'a').write(json.dumps({"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "cmd": "img2img", "model": "nai-diffusion-5-full",
        "guide": f'{name}_guide.png', "strength": strength, "prompt": prompt, "negative": NEG, "seed": seed, "size": [1024, 1024],
        "out": out, "anlas_before": before, "anlas_after": after}, ensure_ascii=False) + '\n')
    print(f'{name} s{seed}: cost {before - after}', flush=True)


JOBS = {
    'A': (['mouth_A'], 'open mouth, singing, small mouth', 0.34),
    'O': (['mouth_O'], 'open mouth, :o, singing, small mouth', 0.34),
    'E': (['mouth_E'], 'open mouth, smile, singing, small mouth', 0.34),
    'I': (['mouth_I'], 'smile, parted lips, singing', 0.32),
    'U': (['mouth_U'], 'small open mouth, :o', 0.32),
    'N': (['mouth_N'], 'parted lips, slightly open mouth, smile', 0.32),
    'closed': (['eyes_closed'], 'closed eyes, smile, peaceful', 0.45),
    'half': (['eyes_half'], 'half-closed eyes, sleepy, smile', 0.42),
}
if __name__ == '__main__':
    for n in sys.argv[1].split(','):
        for s in [int(x) for x in sys.argv[2].split(',')]:
            run(n, *JOBS[n], s)
