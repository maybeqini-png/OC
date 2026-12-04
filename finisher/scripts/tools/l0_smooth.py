"""Image 'wash' for repaint inputs: L0 gradient-minimisation smoothing (Xu, Lu, Xu, Jia, SIGGRAPH Asia 2011).

Pure NumPy (FFT solver).  Defaults follow the wrap-up brief: lambda=0.001, kappa=2, beta_max=1e5, image in [0, 1].
The optional 'shrink to 60 % + ESRGAN upscale' step is NOT implemented here (no PyTorch available offline);
`downscale_upscale()` is the hook: pass your own `upscaler(img)->img` callable once one is available.

CLI:
  python l0_smooth.py IN.png OUT.png [--lam 0.001] [--kappa 2] [--beta-max 1e5] [--report]
  python l0_smooth.py --selftest DIR_OUT IMG1 IMG2 IMG3      # wrap-up item 6 test: flat-area high-frequency before/after
"""
import sys
import json
import argparse
import numpy as np
from PIL import Image


def _psf2otf_diff(shape):
    """OTFs of the forward-difference kernels [1, -1] (x) and [1; -1] (y) for circular convolution."""
    h, w = shape
    fx = np.zeros((h, w))
    fx[0, 0], fx[0, -1] = -1.0, 1.0
    fy = np.zeros((h, w))
    fy[0, 0], fy[-1, 0] = -1.0, 1.0
    return np.fft.fft2(fx), np.fft.fft2(fy)


def l0_smooth(img, lam=0.001, kappa=2.0, beta_max=1e5):
    """img: float array HxW or HxWxC in [0, 1]. Returns the L0-smoothed image (same shape)."""
    S = np.asarray(img, dtype=np.float64)
    squeeze = S.ndim == 2
    if squeeze:
        S = S[..., None]
    h, w, c = S.shape
    otfx, otfy = _psf2otf_diff((h, w))
    normin1 = np.fft.fft2(S, axes=(0, 1))
    denorm2 = (np.abs(otfx) ** 2 + np.abs(otfy) ** 2)[..., None]
    beta = 2.0 * lam
    while beta < beta_max:
        denorm = 1.0 + beta * denorm2
        # forward differences (circular)
        gx = np.roll(S, -1, axis=1) - S
        gy = np.roll(S, -1, axis=0) - S
        zero = (gx ** 2 + gy ** 2).sum(axis=2) < lam / beta      # L0 hard threshold on the colour gradient
        gx[zero] = 0.0
        gy[zero] = 0.0
        # transpose of the difference operators (backward differences)
        normin2 = (np.roll(gx, 1, axis=1) - gx) + (np.roll(gy, 1, axis=0) - gy)
        fs = (normin1 + beta * np.fft.fft2(normin2, axes=(0, 1))) / denorm
        S = np.real(np.fft.ifft2(fs, axes=(0, 1)))
        beta *= kappa
    S = np.clip(S, 0.0, 1.0)
    return S[..., 0] if squeeze else S


def downscale_upscale(img, scale=0.6, upscaler=None):
    """Hook for the 'shrink to 60 % + ESRGAN x(1/0.6)' wash. Skipped (returns the input) until an upscaler is given."""
    if upscaler is None:
        return img
    h, w = img.shape[:2]
    small = Image.fromarray((img * 255).astype(np.uint8)).resize((int(w * scale), int(h * scale)), Image.LANCZOS)
    up = upscaler(np.asarray(small).astype(np.float64) / 255.0)
    return np.asarray(Image.fromarray((np.clip(up, 0, 1) * 255).astype(np.uint8)).resize((w, h), Image.LANCZOS)) / 255.0


# ----------------------------------------------------------------------------- measurement
def _gray(a):
    return a[..., 0] * 0.2126 + a[..., 1] * 0.7152 + a[..., 2] * 0.0722 if a.ndim == 3 else a


def _blur(a, r):
    """Gaussian blur (sigma = r px) of a 2-D float array, FFT with reflect padding."""
    p = int(4 * r + 1)
    b = np.pad(a, p, mode="reflect")
    h, w = b.shape
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.fftfreq(w)[None, :]
    g = np.exp(-2.0 * (np.pi * r) ** 2 * (fx ** 2 + fy ** 2))
    return np.real(np.fft.ifft2(np.fft.fft2(b) * g))[p:-p, p:-p]


def flat_mask(img, grad_thr=0.004, erode=4):
    """Flat areas = where the image blurred at r=3 px has a tiny gradient (shading ramps allowed), eroded."""
    g = _blur(_gray(img), 3.0)
    gm = np.hypot(np.gradient(g, axis=1), np.gradient(g, axis=0))
    m = gm < grad_thr
    for _ in range(erode):
        m = m & np.roll(m, 1, 0) & np.roll(m, -1, 0) & np.roll(m, 1, 1) & np.roll(m, -1, 1)
    return m


def hf_energy(img, mask):
    """RMS of the high-pass residual (image - Gaussian r=1.5) inside the mask, in 8-bit levels."""
    g = _gray(img)
    hp = g - _blur(g, 1.5)
    return float(np.sqrt((hp[mask] ** 2).mean()) * 255.0)


def edge_strength(img, orig_for_mask):
    """Mean gradient magnitude on the strongest 2 % edges of the original (edge preservation check)."""
    go = _gray(orig_for_mask)
    gmo = np.hypot(np.gradient(go, axis=1), np.gradient(go, axis=0))
    sel = gmo > np.percentile(gmo, 98)
    g = _gray(img)
    gm = np.hypot(np.gradient(g, axis=1), np.gradient(g, axis=0))
    return float(gm[sel].mean() * 255.0)


def load(path):
    return np.asarray(Image.open(path).convert("RGB")).astype(np.float64) / 255.0


def save(a, path):
    Image.fromarray(np.clip(a * 255.0 + 0.5, 0, 255).astype(np.uint8)).save(path)


def report(orig, out):
    m = flat_mask(orig)
    return dict(flat_fraction=round(float(m.mean()), 4),
                flat_hf_rms_before=round(hf_energy(orig, m), 4), flat_hf_rms_after=round(hf_energy(out, m), 4),
                edge_grad_before=round(edge_strength(orig, orig), 3), edge_grad_after=round(edge_strength(out, orig), 3))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--lam", type=float, default=0.001)
    ap.add_argument("--kappa", type=float, default=2.0)
    ap.add_argument("--beta-max", type=float, default=1e5)
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        outdir, imgs = a.paths[0], a.paths[1:]
        import os
        import time
        os.makedirs(outdir, exist_ok=True)
        rows = []
        for p in imgs:
            src = load(p)
            t0 = time.time()
            out = l0_smooth(src, a.lam, a.kappa, a.beta_max)
            dt = time.time() - t0
            name = os.path.splitext(os.path.basename(p))[0]
            save(out, os.path.join(outdir, name + "_l0.png"))
            r = report(src, out)
            r.update(image=os.path.basename(p), seconds=round(dt, 1), lam=a.lam, kappa=a.kappa, beta_max=a.beta_max,
                     esrgan_step="skipped (hook downscale_upscale, no upscaler available)")
            rows.append(r)
            print(json.dumps(r))
        json.dump(rows, open(os.path.join(outdir, "l0_selftest.json"), "w"), indent=1)
        return
    src = load(a.paths[0])
    out = l0_smooth(src, a.lam, a.kappa, a.beta_max)
    save(out, a.paths[1])
    if a.report:
        print(json.dumps(report(src, out)))


if __name__ == "__main__":
    main()
