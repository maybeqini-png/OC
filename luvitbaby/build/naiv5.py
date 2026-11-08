"""Thin wrapper around the repo's oc-gen nai.py for in-memory NAI V5 calls (auth injected by proxy)."""
import sys, json, time, base64, io
from pathlib import Path
from types import SimpleNamespace
from PIL import Image
sys.path.insert(0, '/home/user/OC/.claude/skills/oc-gen/scripts')
import nai  # noqa: E402

CHAR = ("1girl, solo, cat girl, navy cat ears, pink inner ears, very long hair, dark blue hair, messy bangs, hair between eyes, "
        "light blue cat-shaped hair clip, blue eyes, half-closed eyes, white headphones, blue cat ear cups, "
        "navy sailor shirt, black oversized sweater, blue sailor collar stripes, striped sleeve cuffs")
STYLE = "soft pastel blue palette, clean lineart, anime illustration, moe, masterpiece, best quality, very aesthetic"
NEG = ("blunt bangs, hime cut, text, watermark, signature, logo, lowres, bad anatomy, bad hands, extra fingers, missing fingers, "
       "human ears, extra ears, cyan hair, purple hair, pink hair, grey hair, red eyes, multiple views, jpeg artifacts, blurry, nsfw")

def b64img(im):
    buf = io.BytesIO(); im.save(buf, 'PNG'); return base64.b64encode(buf.getvalue()).decode()

def run(action, prompt, out, w, h, seed, image=None, mask=None, strength=0.5, model='nai-diffusion-5-full', negative=NEG, scale=5.0, steps=28):
    assert w * h <= 1024 * 1024, 'keep to normal size (free on Opus)'
    a = SimpleNamespace(w=w, h=h, scale=scale, steps=steps, seed=seed, prompt=prompt, negative=negative, charref=None)
    if action == 'generate':
        body = {"input": prompt, "model": model, "action": "generate", "parameters": nai.params(a)}
    elif action == 'img2img':
        body = {"input": prompt, "model": model, "action": "img2img",
                "parameters": nai.params(a, {"image": b64img(image), "strength": strength, "noise": 0, "extra_noise_seed": seed})}
    else:
        body = {"input": prompt, "model": model, "action": "infill",
                "parameters": nai.params(a, {"image": b64img(image), "mask": b64img(mask), "strength": strength, "noise": 0,
                                             "extra_noise_seed": seed, "add_original_image": False})}
    before = nai.anlas()
    raw, ctype = nai.call('/ai/generate-image', body)
    nai.save(raw, ctype, out)
    after = nai.anlas()
    rec = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "cmd": action, "model": model, "prompt": prompt, "negative": negative,
           "seed": seed, "strength": strength, "size": [w, h], "out": str(out), "anlas_before": before, "anlas_after": after}
    with open(Path(out).parent / 'manifest.jsonl', 'a') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    print(f'{Path(out).name}: Anlas {before}->{after}', flush=True)
    if after < before:
        raise SystemExit('STOP: this call cost Anlas; only free calls are allowed')
    return Image.open(out).convert('RGB')
