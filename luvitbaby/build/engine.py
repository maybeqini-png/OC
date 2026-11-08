"""Small 2.5D compositor: textured quads in 3D seen through a perspective camera (AE-style).

World units = pixels on the z=0 plane when the camera sits at its default position.
Textures are premultiplied RGBA uint8 with mip levels. All motion comes from keyframes.
"""
import math
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1920, 1080
ZOOM = 2666.67  # AE 50mm-equivalent for a 1920 comp

# ---------------------------------------------------------------- easing / keyframes
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def lin(x): return x
def in_quad(x): return x * x
def out_quad(x): return 1 - (1 - x) ** 2
def io_quad(x): return 2 * x * x if x < .5 else 1 - (-2 * x + 2) ** 2 / 2
def out_cubic(x): return 1 - (1 - x) ** 3
def in_cubic(x): return x ** 3
def io_cubic(x): return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2
def out_expo(x): return 1 if x >= 1 else 1 - 2 ** (-10 * x)
def in_expo(x): return 0 if x <= 0 else 2 ** (10 * x - 10)
def io_expo(x):
    if x <= 0: return 0
    if x >= 1: return 1
    return 2 ** (20 * x - 10) / 2 if x < .5 else (2 - 2 ** (-20 * x + 10)) / 2
def out_back(x, s=1.9): return 1 + (s + 1) * (x - 1) ** 3 + s * (x - 1) ** 2
def out_back_soft(x): return out_back(x, 1.2)
def io_sine(x): return -(math.cos(math.pi * x) - 1) / 2
def out_elastic(x):
    if x <= 0: return 0
    if x >= 1: return 1
    return 2 ** (-10 * x) * math.sin((x * 10 - 0.75) * (2 * math.pi) / 3) + 1
def io_quint(x): return 16 * x ** 5 if x < .5 else 1 - (-2 * x + 2) ** 5 / 2
def out_quint(x): return 1 - (1 - x) ** 5


def kf(t, keys):
    """keys: [(time, value), (time, value, ease), ...]; ease on a key shapes the segment that ENDS at it."""
    if t <= keys[0][0]:
        return keys[0][1]
    for i in range(1, len(keys)):
        t1 = keys[i][0]
        if t <= t1:
            t0, v0 = keys[i - 1][0], keys[i - 1][1]
            v1 = keys[i][1]
            e = keys[i][2] if len(keys[i]) > 2 else io_cubic
            u = e(clamp((t - t0) / (t1 - t0) if t1 > t0 else 1.0))
            if isinstance(v0, (tuple, list)):
                return tuple(a + (b - a) * u for a, b in zip(v0, v1))
            return v0 + (v1 - v0) * u
    return keys[-1][1]


def pop(t, t0, dur=0.28, ease=out_back):
    """0..1 progress of an entrance starting at t0"""
    return ease(clamp((t - t0) / dur)) if t >= t0 else 0.0


def smooth_noise(t, seed=0, freq=0.5):
    """cheap 1D smooth noise in [-1,1] (sum of sines with seeded phases)"""
    r = np.random.RandomState(seed)
    ph = r.rand(3) * 6.283
    fr = freq * np.array([1.0, 1.731, 2.913])
    return float(np.sum(np.sin(t * fr * 6.283 + ph) * np.array([0.6, 0.3, 0.15])) / 1.05)


# ---------------------------------------------------------------- textures
class Tex:
    def __init__(self, rgba_u8, premultiplied=False):
        a = rgba_u8
        if a.shape[2] == 3:
            a = np.dstack([a, np.full(a.shape[:2], 255, np.uint8)])
        if not premultiplied:
            al = a[..., 3:4].astype(np.float32) / 255.0
            a = np.dstack([(a[..., :3].astype(np.float32) * al + 0.5).astype(np.uint8), a[..., 3]])
        self.levels = [np.ascontiguousarray(a)]
        while min(self.levels[-1].shape[:2]) > 64 and len(self.levels) < 6:
            self.levels.append(cv2.pyrDown(self.levels[-1]))
        self.h, self.w = a.shape[:2]

    @staticmethod
    def from_pil(im):
        return Tex(np.asarray(im.convert('RGBA')))

    @staticmethod
    def from_file(path):
        return Tex(np.asarray(Image.open(path).convert('RGBA')))

    @staticmethod
    def solid(w, h, rgb, a=255):
        return Tex(np.dstack([np.full((h, w, 3), rgb, np.uint8), np.full((h, w), a, np.uint8)]))


class Canvas:
    """premultiplied float32 RGBA"""
    def __init__(self, w=W, h=H, bg=None):
        self.w, self.h = w, h
        self.px = np.zeros((h, w, 4), np.float32)
        if bg is not None:
            self.px[..., :3] = np.array(bg, np.float32) / 255.0
            self.px[..., 3] = 1.0

    def to_tex(self):
        a = np.clip(self.px * 255 + 0.5, 0, 255).astype(np.uint8)
        t = Tex.__new__(Tex)
        t.levels = [a]
        while min(t.levels[-1].shape[:2]) > 64 and len(t.levels) < 6:
            t.levels.append(cv2.pyrDown(t.levels[-1]))
        t.h, t.w = a.shape[:2]
        return t

    def rgb_u8(self):
        return np.clip(self.px[..., :3] * 255 + 0.5, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------- camera
def rot_matrix(rx, ry, rz):
    rx, ry, rz = map(math.radians, (rx, ry, rz))
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


class Cam:
    """camera at pos looking along +z (rotated by rx,ry,rz). Default pos (0,0,-ZOOM)."""
    def __init__(self, x=0.0, y=0.0, z=-ZOOM, rx=0.0, ry=0.0, rz=0.0, zoom=ZOOM, shake=(0, 0)):
        self.pos = np.array([x, y, z], float)
        self.R = rot_matrix(rx, ry, rz)
        self.zoom = zoom
        self.shake = shake

    def project(self, P):
        """P: (n,3) world -> (n,2) screen, (n,) depth"""
        Q = (np.asarray(P, float) - self.pos) @ self.R  # world->camera (R orthonormal)
        z = Q[:, 2]
        zz = np.where(z > 1.0, z, 1.0)
        x = self.zoom * Q[:, 0] / zz + W / 2 + self.shake[0]
        y = self.zoom * Q[:, 1] / zz + H / 2 + self.shake[1]
        return np.stack([x, y], 1), z


SCREEN = Cam()


# ---------------------------------------------------------------- drawing
def _blend(dst, src, mode, opacity):
    if opacity < 1.0:
        src = src * opacity
    if mode == 'normal':
        dst *= (1.0 - src[..., 3:4])
        dst += src
    elif mode == 'add':
        dst[..., :3] += src[..., :3]
        dst[..., 3:4] = np.maximum(dst[..., 3:4], src[..., 3:4])
    elif mode == 'screen':
        dst[..., :3] = dst[..., :3] + src[..., :3] - dst[..., :3] * src[..., :3]
        dst[..., 3:4] = dst[..., 3:4] + src[..., 3:4] - dst[..., 3:4] * src[..., 3:4]
    elif mode == 'multiply':
        # multiply colour by src colour where src has alpha (src is premultiplied)
        sa = src[..., 3:4]
        dst[..., :3] = dst[..., :3] * (1 - sa) + dst[..., :3] * src[..., :3]
    elif mode == 'erase':  # cut alpha (track matte style hole)
        dst *= (1.0 - src[..., 3:4])


def draw_quad(cv, tex, corners_screen, opacity=1.0, mode='normal', src_rect=None, back=None, tint=None):
    """corners_screen: 4x2 (tl,tr,br,bl). src_rect: (x0,y0,x1,y1) in texture px (default full)."""
    if opacity <= 0.002:
        return
    C = np.asarray(corners_screen, np.float32)
    area = 0.5 * np.sum(C[:, 0] * np.roll(C[:, 1], -1) - np.roll(C[:, 0], -1) * C[:, 1])
    if area < 0:  # back-facing
        if back is None:
            return
        tex = back
        C = C[[1, 0, 3, 2]]  # mirror so the back reads correctly
    x0, y0 = np.floor(C.min(0)).astype(int)
    x1, y1 = np.ceil(C.max(0)).astype(int) + 1
    x0, y0 = max(x0, 0), max(y0, 0)
    x1, y1 = min(x1, cv.w), min(y1, cv.h)
    if x1 <= x0 or y1 <= y0:
        return
    sx0, sy0, sx1, sy1 = src_rect if src_rect is not None else (0, 0, tex.w, tex.h)
    # mip selection by edge length ratio
    edge = max(np.linalg.norm(C[1] - C[0]), np.linalg.norm(C[2] - C[1]), 1.0)
    ratio = max((sx1 - sx0) / max(np.linalg.norm(C[1] - C[0]), 1.0), (sy1 - sy0) / max(np.linalg.norm(C[3] - C[0]), 1.0))
    lvl = int(clamp(math.floor(math.log2(ratio)) if ratio > 1.4 else 0, 0, len(tex.levels) - 1))
    T = tex.levels[lvl]
    f = 2 ** lvl
    src = np.float32([[sx0 / f, sy0 / f], [sx1 / f, sy0 / f], [sx1 / f, sy1 / f], [sx0 / f, sy1 / f]])
    dst = C - np.float32([x0, y0])
    M = cv2.getPerspectiveTransform(src, dst)
    out = cv2.warpPerspective(T, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    s = out.astype(np.float32) * (1.0 / 255.0)
    if tint is not None:  # (r,g,b,amount): blend premultiplied colour toward tint
        r, g, b, k = tint
        tc = np.array([r, g, b], np.float32) / 255.0
        s[..., :3] = s[..., :3] * (1 - k) + tc * s[..., 3:4] * k
    _blend(cv.px[y0:y1, x0:x1], s, mode, opacity)


class Layer:
    """a textured rectangle in 3D. size in world units; anchor in 0..1."""
    def __init__(self, tex, w=None, h=None, x=0, y=0, z=0, rx=0, ry=0, rz=0, s=1.0, sx=1.0, sy=1.0,
                 ax=0.5, ay=0.5, opacity=1.0, mode='normal', src_rect=None, back=None, tint=None, parent=None):
        self.tex = tex
        sr = src_rect if src_rect is not None else (0, 0, tex.w, tex.h)
        self.w = w if w is not None else (sr[2] - sr[0]) if h is None else h * (sr[2] - sr[0]) / (sr[3] - sr[1])
        self.h = h if h is not None else self.w * (sr[3] - sr[1]) / (sr[2] - sr[0])
        self.x, self.y, self.z, self.rx, self.ry, self.rz = x, y, z, rx, ry, rz
        self.s, self.sx, self.sy, self.ax, self.ay = s, sx, sy, ax, ay
        self.opacity, self.mode, self.src_rect, self.back, self.tint = opacity, mode, sr, back, tint
        self.parent = parent  # (x,y,z,rx,ry,rz,s) group transform

    def world_corners(self, u0=0.0, v0=0.0, u1=1.0, v1=1.0):
        w, h = self.w * self.s * self.sx, self.h * self.s * self.sy
        local = np.array([[(u0 - self.ax) * w, (v0 - self.ay) * h, 0], [(u1 - self.ax) * w, (v0 - self.ay) * h, 0],
                          [(u1 - self.ax) * w, (v1 - self.ay) * h, 0], [(u0 - self.ax) * w, (v1 - self.ay) * h, 0]])
        P = local @ rot_matrix(self.rx, self.ry, self.rz).T + np.array([self.x, self.y, self.z])
        if self.parent is not None:
            gx, gy, gz, grx, gry, grz, gs = self.parent
            P = (P * gs) @ rot_matrix(grx, gry, grz).T + np.array([gx, gy, gz])
        return P

    def draw(self, cv, cam=SCREEN, opacity_mul=1.0):
        C, z = cam.project(self.world_corners())
        if (z < 5).any():
            return
        draw_quad(cv, self.tex, C, self.opacity * opacity_mul, self.mode, self.src_rect, self.back, self.tint)

    def draw_patch(self, cv, cam, ptex, px, py, opacity_mul=1.0):
        """draw a sub-texture that sits at texture pixel (px,py) of this layer's texture (same plane)"""
        sx0, sy0, sx1, sy1 = self.src_rect
        u0 = (px - sx0) / (sx1 - sx0); v0 = (py - sy0) / (sy1 - sy0)
        u1 = (px + ptex.w - sx0) / (sx1 - sx0); v1 = (py + ptex.h - sy0) / (sy1 - sy0)
        if u1 < 0 or v1 < 0 or u0 > 1 or v0 > 1:
            return
        # clip patch to the visible src_rect
        cu0, cv0, cu1, cv1 = max(u0, 0), max(v0, 0), min(u1, 1), min(v1, 1)
        pr = ((cu0 - u0) / (u1 - u0) * ptex.w, (cv0 - v0) / (v1 - v0) * ptex.h,
              (cu1 - u0) / (u1 - u0) * ptex.w, (cv1 - v0) / (v1 - v0) * ptex.h)
        C, z = cam.project(self.world_corners(cu0, cv0, cu1, cv1))
        if (z < 5).any():
            return
        draw_quad(cv, ptex, C, self.opacity * opacity_mul, 'normal', pr, None, self.tint)


# ---------------------------------------------------------------- shapes & text
FONTS = {
    'pixel': '/usr/share/fonts/truetype/dotgothic16/DotGothic16-Regular.ttf',
    'round': '/home/user/OC/pv/fonts/MPLUSRounded1c-ExtraBold.ttf',
    'roundb': '/home/user/OC/pv/fonts/MPLUSRounded1c-Bold.ttf',
    'roundm': '/home/user/OC/pv/fonts/MPLUSRounded1c-Medium.ttf',
    'gothic': '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',
    'black': '/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc',
    'cond': '/usr/share/fonts/opentype/bebas-neue/BebasNeue-Bold.otf',
    'mono': '/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Regular.ttf',
    'monob': '/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Bold.ttf',
    'inter': '/usr/share/fonts/opentype/inter/Inter-SemiBold.otf',
    'interb': '/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf',
}


@lru_cache(maxsize=64)
def font(name, size):
    f = FONTS[name]
    idx = 0
    if f.endswith('.ttc'):
        idx = 0  # Noto Sans CJK ttc: JP is index 0
    return ImageFont.truetype(f, size, index=idx)


@lru_cache(maxsize=2048)
def text_tex(text, fname='round', size=80, color=(255, 255, 255), stroke=0, stroke_color=(0, 0, 0),
             pad=8, vertical=False, spacing=0, ss=2, pixelate=0):
    """render text (supersampled) to a premultiplied Tex. vertical stacks characters."""
    f = font(fname, size * ss)
    chars = list(text)
    if vertical:
        cw = int(size * ss * 1.0) + spacing * ss
        Wd = int(size * ss * 1.15) + 2 * pad * ss
        Hd = cw * len(chars) + 2 * pad * ss
        im = Image.new('RGBA', (Wd, Hd), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for i, c in enumerate(chars):
            bb = d.textbbox((0, 0), c, font=f, stroke_width=stroke * ss)
            x = (Wd - (bb[2] - bb[0])) / 2 - bb[0]
            y = pad * ss + i * cw + (cw - (bb[3] - bb[1])) / 2 - bb[1]
            d.text((x, y), c, font=f, fill=color + (255,), stroke_width=stroke * ss, stroke_fill=stroke_color + (255,))
    else:
        d0 = ImageDraw.Draw(Image.new('RGBA', (8, 8)))
        bb = d0.textbbox((0, 0), text, font=f, stroke_width=stroke * ss)
        tw = bb[2] - bb[0] + spacing * ss * max(len(chars) - 1, 0)
        Wd, Hd = tw + 2 * pad * ss, (bb[3] - bb[1]) + 2 * pad * ss
        im = Image.new('RGBA', (int(Wd), int(Hd)), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        if spacing:
            x = pad * ss - bb[0]
            for c in chars:
                d.text((x, pad * ss - bb[1]), c, font=f, fill=color + (255,), stroke_width=stroke * ss, stroke_fill=stroke_color + (255,))
                x += d.textlength(c, font=f) + spacing * ss
        else:
            d.text((pad * ss - bb[0], pad * ss - bb[1]), text, font=f, fill=color + (255,), stroke_width=stroke * ss,
                   stroke_fill=stroke_color + (255,))
    im = im.resize((max(1, im.width // ss), max(1, im.height // ss)), Image.LANCZOS)
    if pixelate:
        a = np.asarray(im)
        small = cv2.resize(a, (max(1, a.shape[1] // pixelate), max(1, a.shape[0] // pixelate)), interpolation=cv2.INTER_AREA)
        a = cv2.resize(small, (a.shape[1], a.shape[0]), interpolation=cv2.INTER_NEAREST)
        im = Image.fromarray(a)
    return Tex.from_pil(im)


@lru_cache(maxsize=512)
def rrect_tex(w, h, r, fill, outline=None, ow=0, ss=3, alpha=255):
    im = Image.new('RGBA', (w * ss, h * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([ow * ss / 2, ow * ss / 2, w * ss - 1 - ow * ss / 2, h * ss - 1 - ow * ss / 2], radius=r * ss,
                        fill=fill + (alpha,), outline=(outline + (255,)) if outline else None, width=ow * ss)
    return Tex.from_pil(im.resize((w, h), Image.LANCZOS))


@lru_cache(maxsize=256)
def ellipse_tex(w, h, fill, outline=None, ow=0, ss=3, alpha=255):
    im = Image.new('RGBA', (w * ss, h * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([ow * ss / 2, ow * ss / 2, w * ss - 1 - ow * ss / 2, h * ss - 1 - ow * ss / 2], fill=(fill + (alpha,)) if fill else None,
              outline=(outline + (255,)) if outline else None, width=ow * ss)
    return Tex.from_pil(im.resize((w, h), Image.LANCZOS))


@lru_cache(maxsize=64)
def shadow_tex(w, h, r, blur=18, alpha=90, color=(40, 60, 120)):
    pad = blur * 3
    a = np.zeros((h + 2 * pad, w + 2 * pad), np.uint8)
    cv2.rectangle(a, (pad, pad), (pad + w, pad + h), 255, -1)
    a = cv2.GaussianBlur(a, (0, 0), blur)
    rgba = np.dstack([np.full(a.shape + (3,), color, np.uint8), (a.astype(np.float32) * alpha / 255).astype(np.uint8)])
    t = Tex(rgba)
    t.pad = pad
    return t


def fill_rect(cv, x0, y0, x1, y1, rgb, a=1.0, mode='normal'):
    x0, y0, x1, y1 = int(max(0, x0)), int(max(0, y0)), int(min(cv.w, x1)), int(min(cv.h, y1))
    if x1 <= x0 or y1 <= y0 or a <= 0:
        return
    s = np.empty((y1 - y0, x1 - x0, 4), np.float32)
    s[..., :3] = np.array(rgb, np.float32) / 255.0 * a
    s[..., 3] = a
    _blend(cv.px[y0:y1, x0:x1], s, mode, 1.0)


def mask_alpha(cv, mask01):
    """multiply canvas (premultiplied) by a 0..1 mask (h,w)"""
    cv.px *= mask01[..., None]


# ---------------------------------------------------------------- post
_GRAIN = None


def grain(img, t, amt=3.0, seed=0):
    global _GRAIN
    if _GRAIN is None:
        r = np.random.RandomState(7)
        _GRAIN = [r.normal(0, 1, (H // 2, W // 2)).astype(np.float32) for _ in range(8)]
    g = _GRAIN[int(t * 30) % 8]
    g = cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR)
    return img + g[..., None] * (amt / 255.0)


def bloom(img, thr=0.82, amt=0.18, sigma=14):
    l = img.max(2)
    m = np.clip((l - thr) / (1 - thr), 0, 1)[..., None] * img
    b = cv2.GaussianBlur(m, (0, 0), sigma)
    return img + b * amt


def chroma(img, px=2.0):
    if px <= 0.05:
        return img
    out = img.copy()
    M1 = np.float32([[1, 0, px], [0, 1, 0]])
    M2 = np.float32([[1, 0, -px], [0, 1, 0]])
    out[..., 0] = cv2.warpAffine(img[..., 0], M1, (W, H), borderMode=cv2.BORDER_REPLICATE)
    out[..., 2] = cv2.warpAffine(img[..., 2], M2, (W, H), borderMode=cv2.BORDER_REPLICATE)
    return out


def slice_glitch(img, t, amount, seed=0, bands=14):
    """horizontal band displacement glitch (amount in px)"""
    if amount <= 0.5:
        return img
    r = np.random.RandomState(seed + int(t * 60))
    out = img.copy()
    for _ in range(bands):
        y0 = r.randint(0, H - 8)
        h = r.randint(4, 60)
        dx = int(r.uniform(-1, 1) * amount)
        out[y0:y0 + h] = np.roll(img[y0:y0 + h], dx, axis=1)
    return out


def vignette_mask():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = ((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2
    return (1 - 0.10 * np.clip(d - 0.35, 0, 1))[..., None]


VIG = None


def finish(cv, t, grade=True, glitch=0.0, ca=0.6, bloom_amt=0.14, grain_amt=2.2, seed=0):
    global VIG
    if VIG is None:
        VIG = vignette_mask()
    img = cv.px[..., :3] + (1 - cv.px[..., 3:4]) * 1.0  # unpremultiply onto white
    if bloom_amt > 0:
        img = bloom(img, amt=bloom_amt)
    img = chroma(img, ca)
    if glitch > 0:
        img = slice_glitch(img, t, glitch, seed)
    img = img * VIG
    img = grain(img, t, grain_amt)
    return np.clip(img * 255 + 0.5, 0, 255).astype(np.uint8)
