"""GPT/diffusion 'fish-scale' cleanup, following the method published with ADK's tutorial BV1EC4B6rEMs
(github.com/CXP-2024/gpt-anime-denoise, default: downscale to 60% -> Real-ESRGAN x4plus anime 6B -> resize back ->
L0 gradient smoothing lambda 0.001). Re-implemented here; the model weights are the official Real-ESRGAN release,
loaded as a plain state dict (weights_only=True) through spandrel.

python3 anime_denoise.py IN.png OUT.png [--down 0.6] [--l0 0.001] [--weights PATH]
RGBA input keeps its alpha (only RGB is processed).
Weights: lty_pv/models/RealESRGAN_x4plus_anime_6B.pth (not in git; see lty_pv/README.md for the download and SHA256)."""
import os, sys, numpy as np, torch
from PIL import Image
def l0_smooth(img, lam, kappa=2.0, beta_max=1e5):
    S = img.astype(np.float64); H, W, _ = S.shape
    fx = np.zeros((H, W)); fx[0, 0], fx[0, -1] = -1, 1
    fy = np.zeros((H, W)); fy[0, 0], fy[-1, 0] = -1, 1
    otf = np.abs(np.fft.fft2(fx)) ** 2 + np.abs(np.fft.fft2(fy)) ** 2
    N1 = np.fft.fft2(S, axes=(0, 1)); beta = 2 * lam
    while beta < beta_max:
        h = np.roll(S, -1, 1) - S; v = np.roll(S, -1, 0) - S
        t = (h ** 2 + v ** 2).sum(2) < lam / beta; h[t] = 0; v[t] = 0
        div = (np.roll(h, 1, 1) - h) + (np.roll(v, 1, 0) - v)
        S = np.real(np.fft.ifft2((N1 + beta * np.fft.fft2(div, axes=(0, 1))) / (1 + beta * otf)[..., None], axes=(0, 1)))
        beta *= kappa
    return S.clip(0, 1)
def load_model(path):
    import spandrel
    sd = torch.load(path, map_location='cpu', weights_only=True)
    if 'params_ema' in sd: sd = sd['params_ema']
    elif 'params' in sd: sd = sd['params']
    return spandrel.ModelLoader().load_from_state_dict(sd).model.eval()
def upscale(model, im, tile=384):
    a = np.asarray(im, np.float32) / 255; H, W, _ = a.shape; out = np.zeros((H * 4, W * 4, 3), np.float32); pad = 16
    with torch.no_grad():
        for y in range(0, H, tile):
            for x in range(0, W, tile):
                y0, x0 = max(0, y - pad), max(0, x - pad); y1, x1 = min(H, y + tile + pad), min(W, x + tile + pad)
                t = torch.from_numpy(a[y0:y1, x0:x1]).permute(2, 0, 1)[None]
                o = model(t).clamp(0, 1)[0].permute(1, 2, 0).numpy()
                oy, ox = (y - y0) * 4, (x - x0) * 4; hh, ww = min(tile, H - y) * 4, min(tile, W - x) * 4
                out[y * 4:y * 4 + hh, x * 4:x * 4 + ww] = o[oy:oy + hh, ox:ox + ww]
    return Image.fromarray((out * 255 + 0.5).astype(np.uint8))
def denoise(img, model, down=0.6, lam=0.001):
    W, H = img.size
    small = img.convert('RGB').resize((round(W * down), round(H * down)), Image.BOX)
    up = upscale(model, small).resize((W, H), Image.LANCZOS)
    return Image.fromarray((l0_smooth(np.asarray(up, np.float64) / 255, lam) * 255 + 0.5).astype(np.uint8)) if lam > 0 else up
if __name__ == '__main__':
    a = sys.argv; opt = lambda k, d: a[a.index(k) + 1] if k in a else d
    src = Image.open(a[1]); w = opt('--weights', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'models', 'RealESRGAN_x4plus_anime_6B.pth'))
    torch.set_num_threads(4)
    out = denoise(src, load_model(w), float(opt('--down', 0.6)), float(opt('--l0', 0.001)))
    if src.mode == 'RGBA': out.putalpha(src.getchannel('A'))
    out.save(a[2]); print('denoised', a[2])
