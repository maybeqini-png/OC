"""XIYIN "Luv It Baby" PV v15 - every shot is keyframed 2.5D compositing through a perspective camera.
usage: pv.py frames <start> <end> <outdir>   |   pv.py still <t> <out.png>
"""
import json
import math
import os
import sys
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(__file__))
from engine import *  # noqa

B = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(B, '..', 'art', 'final')
FPS = 60
DUR = 36.1667
NFR = 2170

# ---------------------------------------------------------------- palette (sampled from v14)
PINK = (245, 137, 204)
PINK2 = (242, 146, 206)
SKY = (158, 188, 238)
PALE = (222, 232, 252)
HOT = (237, 17, 108)
CORN = (92, 130, 228)
BLUE = (60, 150, 240)
INK = (70, 96, 170)
TILEBLUE = (122, 158, 232)
WHITE = (255, 255, 255)
WASH = (236, 242, 255, 0.17)  # art wash like the v14 look, a little crisper

# ---------------------------------------------------------------- assets
META = json.load(open(os.path.join(ART, 'hero_meta.json')))
HERO = Tex.from_file(os.path.join(ART, 'hero_plate.png'))
PATCH = {k: (Tex.from_file(os.path.join(ART, v['file'])), v['xy']) for k, v in META['patches'].items() if os.path.exists(os.path.join(ART, v['file']))}
POSE = {n: Tex.from_file(os.path.join(ART, f'pose_{n}.png')) for n in ['peek', 'hug', 'flustered', 'shh_crop']}
WIDE = Tex.from_file(os.path.join(ART, 'hero_wide.png'))
LYR = json.load(open(os.path.join(B, 'lyrics.json')))['lines']
BEATS = np.load(os.path.join(B, 'beats.npy'))
ENV = np.load(os.path.join(B, 'voc_env60.npy'))
HW, HH = HERO.w, HERO.h  # 2560 x 1536
FACE = (1650, 760)  # face centre in plate px
HAIR = (1430, 420)  # hair point above the eyes (disc hubs sit here, never on the eyes)
MOUTH = (1696, 952)


# ---------------------------------------------------------------- lip-sync + blinks
VOW = {'わ': 'a', 'か': 'a', 'っ': 'X', 'て': 'e', 'る': 'u', 'き': 'i', 'み': 'i', 'の': 'o', 'せ': 'e', 'い': 'i', 'だ': 'a',
       'よ': 'o', 'く': 'u', 'な': 'a', 'た': 'a', 'し': 'i', 'ら': 'a', 'は': 'a', 'に': 'i', 'も': 'o', 'め': 'e', 'さ': 'a',
       'び': 'i', 'ど': 'o', 'う': 'u', 'と': 'o', 'LUV': 'a', 'IT': 'i', 'BA': 'a', 'BY': 'i', 'RA': 'a', 'BBIT': 'i',
       '最': 'ai', '近': 'iN', '私': 'aai', '勇': 'uu', '気': 'i', '出': 'a', '奇': 'i', '跡': 'ei', '起': 'o', '好': 'u',
       '抱': 'a', '傷': 'iu', '付': 'u', '恋': 'oi', '(ah)': 'a'}
SHAPE = {'a': 'A', 'i': 'E', 'u': 'U', 'e': 'E', 'o': 'O', 'N': 'U', 'X': None}  # 4 NAI V5 mouths + closed
SEQ = []  # (time, vowel)
for L in LYR:
    syl = L['syl']
    for i, (ch, t0) in enumerate(syl):
        t1 = syl[i + 1][1] if i + 1 < len(syl) else L['end']
        vs = VOW.get(ch, 'a')
        for k, v in enumerate(vs):
            SEQ.append((t0 + (t1 - t0) * k / len(vs), v))
SEQ.sort()
SEQ_T = np.array([s[0] for s in SEQ])


def viseme(t):
    f = int(t * FPS)
    e = float(ENV[min(max(f, 0), len(ENV) - 1)])
    i = int(np.searchsorted(SEQ_T, t + 0.03, 'right')) - 1  # 30ms lead: mouth forms just before the sound
    if i < 0 or e < 0.16:
        return None
    v = SHAPE[SEQ[i][1]]
    if v is None:
        return None
    if e < 0.34 and v == 'A':
        return 'E'  # quieter syllables open less
    if e < 0.30 and v in ('E', 'O'):
        return 'U'
    return v


_r = np.random.RandomState(1511)
BLINKS = []
_t = 0.7
while _t < DUR:
    BLINKS.append(_t)
    _t += _r.uniform(2.1, 4.2)
BLINKS = np.array(BLINKS)


def eyes(t, wink_at=None):
    if wink_at is not None and wink_at <= t <= wink_at + 0.9:
        return 'wink'
    i = int(np.searchsorted(BLINKS, t, 'right')) - 1
    if i < 0:
        return None
    d = t - BLINKS[i]
    if d < 0.034: return 'half'   # 2 frames half
    if d < 0.117: return 'closed'  # 5 frames closed
    if d < 0.167: return 'half'   # 3 frames opening
    return None


def beat_pulse(t, decay=0.16):
    i = int(np.searchsorted(BEATS, t, 'right')) - 1
    if i < 0:
        return 0.0
    return math.exp(-(t - BEATS[i]) / decay)


def syl_time(line, idx):
    return [L for L in LYR if L['id'] == line][0]['syl'][idx][1]


# ---------------------------------------------------------------- textures / helpers
@lru_cache(maxsize=None)
def tile_tex(ch, size=120, fg=TILEBLUE, bg=WHITE, border=(196, 214, 246), fname='pixel', fs=0.7, r=10, bw=3):
    im = Image.new('RGBA', (size * 3, size * 3), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if bg is not None:
        d.rounded_rectangle([0, 0, size * 3 - 1, size * 3 - 1], r * 3, fill=bg + (255,), outline=border + (255,) if border else None, width=bw * 3)
    f = font(fname, int(size * 3 * fs))
    bb = d.textbbox((0, 0), ch, font=f)
    d.text(((size * 3 - (bb[2] - bb[0])) / 2 - bb[0], (size * 3 - (bb[3] - bb[1])) / 2 - bb[1]), ch, font=f, fill=fg + (255,))
    return Tex.from_pil(im.resize((size, size), Image.LANCZOS))


@lru_cache(maxsize=None)
def chip_tex(text, h=34, fg=WHITE, bg=PINK, fname='roundb', padx=10):
    f = font(fname, int(h * 0.62 * 3))
    d0 = ImageDraw.Draw(Image.new('RGBA', (4, 4)))
    bb = d0.textbbox((0, 0), text, font=f)
    w = (bb[2] - bb[0]) // 3 + 2 * padx
    im = Image.new('RGBA', (w * 3, h * 3), bg + (255,))
    d = ImageDraw.Draw(im)
    d.text(((w * 3 - (bb[2] - bb[0])) / 2 - bb[0], (h * 3 - (bb[3] - bb[1])) / 2 - bb[1]), text, font=f, fill=fg + (255,))
    return Tex.from_pil(im.resize((w, h), Image.LANCZOS))


@lru_cache(maxsize=None)
def dots_tex(w, h, step=26, r=2.2, col=(255, 255, 255), a=120):
    im = Image.new('RGBA', (w * 2, h * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for yy in range(0, h * 2, step * 2):
        for xx in range(0, w * 2, step * 2):
            o = step if (yy // (step * 2)) % 2 else 0
            d.ellipse([xx + o - r * 2, yy - r * 2, xx + o + r * 2, yy + r * 2], fill=col + (a,))
    return Tex.from_pil(im.resize((w, h), Image.LANCZOS))


@lru_cache(maxsize=None)
def halftone_tex(w, h, step=14, r=2.6, col=(40, 60, 140), a=60):
    return dots_tex(w, h, step, r, col, a)


@lru_cache(maxsize=None)
def scallop_tex(w, r=9, col=WHITE):
    im = Image.new('RGBA', (w * 2, r * 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w * 2, r * 2], fill=col + (255,))
    for x in range(0, w * 2 + r * 4, r * 4):
        d.ellipse([x - r * 2, 0, x + r * 2, r * 4], fill=col + (255,))
    return Tex.from_pil(im.resize((w, r * 2), Image.LANCZOS))


@lru_cache(maxsize=None)
def star_tex(s=64, col=WHITE):
    im = Image.new('RGBA', (s * 3, s * 3), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = s * 1.5
    k = s * 1.5
    pts = []
    for i in range(8):
        a = i * math.pi / 4
        rr = k if i % 2 == 0 else k * 0.16
        pts.append((c + rr * math.sin(a), c - rr * math.cos(a)))
    d.polygon(pts, fill=col + (255,))
    return Tex.from_pil(im.resize((s, s), Image.LANCZOS))


@lru_cache(maxsize=None)
def xbox_tex(s=34, col=(160, 186, 236)):
    im = Image.new('RGBA', (s * 3, s * 3), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([3, 3, s * 3 - 4, s * 3 - 4], outline=col + (255,), width=6)
    d.line([12, 12, s * 3 - 12, s * 3 - 12], fill=col + (255,), width=5)
    d.line([s * 3 - 12, 12, 12, s * 3 - 12], fill=col + (255,), width=5)
    return Tex.from_pil(im.resize((s, s), Image.LANCZOS))


@lru_cache(maxsize=None)
def checker_tex(w, h, cell, c1=CORN, c2=WHITE):
    a = np.zeros((h, w, 3), np.uint8)
    yy, xx = np.mgrid[0:h, 0:w]
    m = ((xx // cell + yy // cell) % 2) == 0
    a[m] = c1
    a[~m] = c2
    return Tex(a)


@lru_cache(maxsize=None)
def grid_tex(w, h, cell, col=WHITE, a=150, lw=2):
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for x in range(0, w + 1, cell):
        d.line([x, 0, x, h], fill=col + (a,), width=lw)
    for y in range(0, h + 1, cell):
        d.line([0, y, w, y], fill=col + (a,), width=lw)
    return Tex.from_pil(im)


@lru_cache(maxsize=None)
def mask_circle(w, h):
    m = np.zeros((h, w), np.float32)
    cv2.ellipse(m, (w // 2, h // 2), (w // 2 - 2, h // 2 - 2), 0, 0, 360, 1.0, -1, lineType=cv2.LINE_AA)
    return cv2.GaussianBlur(m, (0, 0), 0.8)


@lru_cache(maxsize=None)
def mask_rrect(w, h, r):
    im = Image.new('L', (w * 2, h * 2), 0)
    ImageDraw.Draw(im).rounded_rectangle([0, 0, w * 2 - 1, h * 2 - 1], r * 2, fill=255)
    return np.asarray(im.resize((w, h), Image.LANCZOS)).astype(np.float32) / 255.0


@lru_cache(maxsize=None)
def window_tex(w, h, title='', bar=(255, 255, 255), border=(150, 170, 230), body=(255, 255, 255), bar_h=26, dots=True, title_col=(120, 140, 210)):
    im = Image.new('RGBA', (w * 2, h * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w * 2 - 1, h * 2 - 1], fill=body + (255,), outline=border + (255,), width=4)
    d.rectangle([0, 0, w * 2 - 1, bar_h * 2], fill=bar + (255,), outline=border + (255,), width=4)
    if dots:
        for i in range(3):
            d.ellipse([16 + i * 22, bar_h - 7, 16 + i * 22 + 14, bar_h + 7], fill=border + (255,))
    if title:
        f = font('monob', 22)
        d.text((100, bar_h - 13), title, font=f, fill=title_col + (255,))
    return Tex.from_pil(im.resize((w, h), Image.LANCZOS))


@lru_cache(maxsize=None)
def magnifier_tex(s=26, col=(110, 140, 220)):
    im = Image.new('RGBA', (s * 3, s * 3), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([6, 6, s * 2, s * 2], outline=col + (255,), width=7)
    d.line([s * 1.8, s * 1.8, s * 2.8, s * 2.8], fill=col + (255,), width=9)
    return Tex.from_pil(im.resize((s, s), Image.LANCZOS))


@lru_cache(maxsize=None)
def folder_tex(w=64, h=48, col=(130, 160, 232)):
    im = Image.new('RGBA', (w * 3, h * 3), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 12, w * 1.3, 40], 8, fill=col + (255,))
    d.rounded_rectangle([0, 30, w * 3 - 1, h * 3 - 1], 12, fill=col + (255,))
    d.rounded_rectangle([10, 48, w * 3 - 11, h * 3 - 11], 8, outline=(255, 255, 255, 200), width=4)
    return Tex.from_pil(im.resize((w, h), Image.LANCZOS))


@lru_cache(maxsize=None)
def cursor_tex(s=44):
    im = Image.new('RGBA', (s * 3, s * 3), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pts = [(6, 6), (6, s * 2.6), (s * 0.85, s * 1.95), (s * 1.35, s * 2.9), (s * 1.75, s * 2.7), (s * 1.25, s * 1.8), (s * 2.1, s * 1.8)]
    d.polygon(pts, fill=(255, 255, 255, 255), outline=(50, 70, 140, 255), width=7)
    return Tex.from_pil(im.resize((s, s), Image.LANCZOS))


def precomp(w, h, fn, bg=None, mask=None):
    c = Canvas(w, h, bg)
    fn(c)
    if mask is not None:
        c.px *= mask[..., None]
    return c.to_tex()


def hero_on(cv, cam, x, y, z=0.0, s=1.0, rz=0.0, rx=0.0, ry=0.0, t=0.0, face=True, opacity=1.0, tint=WASH, wink_at=None,
            src_rect=None, ax=None, ay=None):
    """draw the hero plate (with lip-sync + blinks). (x,y) = world position of plate point (ax,ay) (default face)."""
    if ax is None:
        ax, ay = FACE[0] / HW, FACE[1] / HH
    L = Layer(HERO, w=HW, h=HH, x=x, y=y, z=z, s=s, rx=rx, ry=ry, rz=rz, ax=ax, ay=ay, opacity=opacity, tint=tint)
    if src_rect is not None:
        L.src_rect = src_rect
        L.w, L.h = src_rect[2] - src_rect[0], src_rect[3] - src_rect[1]
        L.ax = (ax * HW - src_rect[0]) / L.w
        L.ay = (ay * HH - src_rect[1]) / L.h
    L.draw(cv, cam)
    if face:
        m = viseme(t)
        if m:
            p, xy = PATCH['mouth_' + m]
            L.draw_patch(cv, cam, p, xy[0], xy[1])
        e = eyes(t, wink_at)
        if e:
            p, xy = PATCH['eyes_' + e]
            L.draw_patch(cv, cam, p, xy[0], xy[1])
    return L


def tile_pop(cv, cam, ch, t, t0, x, y, z=0, size=120, rz=0, fg=TILEBLUE, bg=WHITE, border=(196, 214, 246), fname='pixel',
             dur=0.32, from_s=0.2, spin=-12, out_t=None, shadow=True, fs=0.7, flip=False):
    if t < t0:
        return
    p = pop(t, t0, dur)
    sc = from_s + (1 - from_s) * p
    rot = rz + spin * (1 - p)
    op = clamp((t - t0) / 0.06)
    if out_t is not None and t > out_t:
        q = clamp((t - out_t) / 0.18)
        sc *= 1 - in_cubic(q)
        op *= 1 - q
    tx = tile_tex(ch, size, fg, bg, border, fname, fs)
    rx = (1 - p) * 70 if flip else 0
    if shadow and bg is not None:
        sh = shadow_tex(size, size, 10, 10, 70)
        Layer(sh, w=sh.w, h=sh.h, x=x + 6, y=y + 10, z=z + 1, s=sc, rz=rot, rx=rx, opacity=op).draw(cv, cam)
    Layer(tx, x=x, y=y, z=z, s=sc, rz=rot, rx=rx, opacity=op).draw(cv, cam)


def small_text(cv, cam, txt, x, y, z=0, size=18, col=(120, 140, 210), fname='mono', op=1.0, ax=0.0):
    tx = text_tex(txt, fname, size, col, pad=2)
    Layer(tx, x=x, y=y, z=z, ax=ax, ay=0.5, opacity=op).draw(cv, cam)


def sparkle(cv, cam, x, y, z, t, t0, s=40, col=WHITE, life=0.6):
    if t < t0 or t > t0 + life:
        return
    u = (t - t0) / life
    sc = math.sin(u * math.pi)
    Layer(star_tex(64, col), x=x, y=y, z=z, s=sc * s / 64, rz=u * 90, mode='normal').draw(cv, cam)


# ================================================================= SHOTS
# Each shot: f(t) -> (Canvas, post-params). t is global time.

def s01_wakatteru(t):
    """0.00-2.40  わかってる？ きみのせいだよ : pink frame, CD with lip-synced XIYIN, pixel tiles on syllables"""
    cv = Canvas(bg=PINK)
    lt = t
    push = kf(lt, [(0, 0.92), (2.4, 1.04, out_quad)])
    cam = Cam(x=kf(lt, [(0, -40), (2.4, 30, io_sine)]), y=kf(lt, [(0, 10), (2.4, -8, io_sine)]), z=-ZOOM / push,
              ry=kf(lt, [(0, -9), (0.7, -2, out_cubic), (2.4, 3, io_sine)]), rz=kf(lt, [(0, -2.5), (2.4, 1.0, io_sine)]))
    # dot field on pink (far)
    Layer(dots_tex(2600, 1500, 30, 2.4, WHITE, 70), x=-60 * lt, y=0, z=400).draw(cv, cam)
    # white panel with border
    pw, ph = 1560, 780
    Layer(rrect_tex(pw + 20, ph + 20, 6, (250, 214, 236)), z=2).draw(cv, cam)
    Layer(rrect_tex(pw, ph, 4, (252, 253, 255), (236, 196, 226), 3), z=1).draw(cv, cam)
    Layer(grid_tex(pw, ph, 52, (222, 230, 248), 255, 1), z=0.8, opacity=0.5).draw(cv, cam)
    for xx, yy in [(-pw / 2 + 10, -ph / 2 + 10), (pw / 2 - 10, -ph / 2 + 10), (pw / 2 - 10, ph / 2 - 10), (-pw / 2 + 10, ph / 2 - 10)]:
        Layer(rrect_tex(16, 16, 2, (236, 196, 226)), x=xx, y=yy, z=0.5).draw(cv, cam)
    # thin wave line + pink diamonds (pulse on beat)
    bp = beat_pulse(t)
    for i, (xx, yy) in enumerate([(-470, 300), (420, -250), (520, 260), (-520, -260)]):
        for k in range(5):
            Layer(star_tex(48, PINK), x=xx + k * 26, y=yy, z=-10, s=(0.38 + 0.25 * bp) * (1.3 if k == 2 else 0.9), rz=45 * 0).draw(cv, cam)
    # CD / disc
    dsz = 470
    ds = kf(lt, [(0, 0.16), (0.12, 0.16), (0.55, 1.0, out_back)])

    def disc(c):
        cam2 = Cam(z=-ZOOM, rz=0)
        hero_on(c, SCREEN, x=c.w / 2 - W / 2, y=c.h / 2 - H / 2, s=0.42, rz=kf(lt, [(0, 8), (2.4, -10)]), t=t, ax=HAIR[0] / HW, ay=HAIR[1] / HH)
        fill_rect(c, 0, 0, c.w, c.h, (255, 255, 255), 0.08)
    dt = precomp(dsz, dsz, disc, bg=PALE, mask=mask_circle(dsz, dsz))
    Layer(shadow_tex(dsz, dsz, dsz // 2, 22, 70), x=10, y=22, z=-4, s=ds).draw(cv, cam)
    Layer(dt, x=0, y=-10, z=-30, s=ds, rz=kf(lt, [(0, -20), (0.6, 0, out_cubic)])).draw(cv, cam)
    Layer(ellipse_tex(dsz + 26, dsz + 26, None, (250, 214, 236), 6), x=0, y=-10, z=-30, s=ds).draw(cv, cam)
    Layer(ellipse_tex(70, 70, CORN, WHITE, 6), x=0, y=-10, z=-32, s=ds).draw(cv, cam)
    Layer(ellipse_tex(24, 24, WHITE), x=0, y=-10, z=-33, s=ds).draw(cv, cam)
    # player controls
    Layer(text_tex('◀◀   ❚❚   ▶▶', 'gothic', 26, CORN, pad=2), x=0, y=290, z=-12, opacity=clamp((lt - 0.45) / 0.3)).draw(cv, cam)
    small_text(cv, cam, 'XIYIN  /  LUV IT BABY', -pw / 2 + 40, ph / 2 - 30, -5, 18, (226, 150, 200))
    small_text(cv, cam, 'HatenaPlaylist feat. Nqsi', pw / 2 - 40, ph / 2 - 30, -5, 18, (226, 150, 200), ax=1.0)
    # lyric tiles (each pops on its syllable) - left block わかってる？  right block きみの / せいだよ
    S = LYR[0]['syl']
    left = [('わ', -610, -160), ('か', -478, -170), ('っ', -640, -24), ('て', -508, -14), ('る', -376, -6), ('？', -258, 4)]
    right = [('き', 330, -150), ('み', 462, -160), ('の', 594, -170), ('せ', 300, 2), ('い', 432, -6), ('だ', 564, 6), ('よ', 696, 16)]
    times = {'わ': S[0][1], 'か': S[1][1], 'っ': S[2][1], 'て': S[3][1], 'る': S[4][1], '？': S[4][1] + 0.16}
    for ch, x, y in left:
        tile_pop(cv, cam, ch, t, times[ch] + 0.02, x, y, -60, 124, rz=(-3 if ch in 'わて' else 4), flip=True)
    rt = [S[5][1], S[6][1], S[7][1], S[8][1], S[9][1], S[10][1], S[11][1]]
    for (ch, x, y), t0 in zip(right, rt):
        tile_pop(cv, cam, ch, t, t0, x, y, -60, 124, rz=(3 if ch in 'きせだ' else -4), flip=True)
    for k, (xx, yy) in enumerate([(-300, -260), (250, 220), (-180, 250), (700, -280), (-720, 230)]):
        Layer(xbox_tex(30), x=xx, y=yy, z=-20 - k * 6, rz=10 * math.sin(t * 2 + k)).draw(cv, cam)
    for k in range(6):
        sparkle(cv, cam, -700 + k * 280, -320 + (k % 2) * 620, -80, t, 0.3 + k * 0.31, 46, WHITE)
    # exit: square-tile wipe (blue/white) 2.18 -> 2.40
    wipe_tiles(cv, t, 2.16, 2.40, cols=16)
    return cv, dict(glitch=0)


def wipe_tiles(cv, t, t0, t1, cols=16, colors=(SKY, WHITE, (186, 206, 246)), reverse=False):
    if t < t0:
        return
    cell = W / cols
    rows = int(math.ceil(H / cell))
    rnd = np.random.RandomState(5)
    for j in range(rows):
        for i in range(cols):
            d = math.hypot(i - cols / 2, (j - rows / 2) * 1.2) / (cols / 2)
            st = t0 + (t1 - t0) * 0.75 * (d + rnd.rand() * 0.25) / 1.25
            p = clamp((t - st) / ((t1 - t0) * 0.35))
            if reverse:
                p = 1 - p
            if p <= 0:
                continue
            sz = cell * out_cubic(p) + 1
            cx, cy = i * cell + cell / 2, j * cell + cell / 2
            col = colors[(i * 7 + j * 3) % len(colors)]
            fill_rect(cv, cx - sz / 2, cy - sz / 2, cx + sz / 2, cy + sz / 2, col, 1.0)


def s02_saikin(t):
    """2.40-5.42  最近 私かわいくなったの : vertical cards carousel in 3D"""
    cv = Canvas(bg=SKY)
    lt = t - 2.40
    cam = Cam(x=kf(lt, [(0, -260), (3.02, 260, lin)]), y=0, z=-ZOOM * kf(lt, [(0, 1.06), (3.0, 0.98, io_sine)]),
              ry=kf(lt, [(0, 7), (3.02, -6, io_sine)]), rz=kf(lt, [(0, 1.2), (3.0, -1.0, io_sine)]))
    Layer(dots_tex(3200, 1400, 34, 2.4, WHITE, 90), x=0, y=0, z=600).draw(cv, cam)
    # pink bars + scallops
    for xx in range(-1500, 1700, 452):
        Layer(Tex.solid(372, 70, PINK2), x=xx, y=-470, z=40).draw(cv, cam)
        Layer(Tex.solid(372, 70, PINK2), x=xx + 40, y=470, z=40).draw(cv, cam)
    Layer(scallop_tex(3400, 10), x=0, y=-560, z=30).draw(cv, cam)
    Layer(scallop_tex(3400, 10), x=0, y=560, z=30, rz=180).draw(cv, cam)
    small_text(cv, cam, 'XIYIN   /   LUV IT BABY', -1000, -505, 20, 24, WHITE, 'mono')
    S2 = LYR[1]['syl']
    cards = [(-904, 'heroL'), (-452, 'text'), (0, 'shh'), (452, 'big'), (904, 'heroR'), (1356, 'peek'), (-1356, 'heroR')]
    cw, ch = 384, 800
    for i, (cx, kind) in enumerate(cards):
        ent = clamp((lt - 0.02 * abs(i)) / 0.5)
        yoff = (1 - out_back(ent)) * 300 * (1 if i % 2 else -1)
        rz = 0.0

        def content(c, kind=kind):
            if kind == 'heroL':
                hero_on(c, SCREEN, x=40 - W / 2 + c.w / 2, y=40 - H / 2 + c.h / 2, s=0.62, t=t, ax=0.52, ay=0.55)
                Layer(halftone_tex(c.w, c.h, 14, 2.4, (40, 60, 140), 46), x=c.w / 2 - W / 2, y=c.h / 2 - H / 2).draw(c, SCREEN)
            elif kind == 'heroR':
                hero_on(c, SCREEN, x=-60 - W / 2 + c.w / 2, y=-120 - H / 2 + c.h / 2, s=0.9, t=t, face=True)
                Layer(halftone_tex(c.w, c.h, 14, 2.4, (40, 60, 140), 46), x=c.w / 2 - W / 2, y=c.h / 2 - H / 2).draw(c, SCREEN)
            elif kind == 'shh':
                p = POSE['shh_crop']
                Layer(p, w=c.w * 1.25, x=c.w / 2 - W / 2 + 30 + 10 * math.sin(lt), y=c.h / 2 - H / 2 + 40, tint=WASH).draw(c, SCREEN)
                Layer(halftone_tex(c.w, c.h, 14, 2.4, (40, 60, 140), 40), x=c.w / 2 - W / 2, y=c.h / 2 - H / 2).draw(c, SCREEN)
            elif kind == 'peek':
                Layer(POSE['peek'], w=c.w * 1.5, x=c.w / 2 - W / 2, y=c.h / 2 - H / 2 + 120, tint=WASH).draw(c, SCREEN)
            elif kind == 'text':
                fill_rect(c, 0, 0, c.w, c.h, WHITE)
                Layer(grid_tex(c.w, c.h, 40, (226, 234, 250), 255, 1), x=c.w / 2 - W / 2, y=c.h / 2 - H / 2).draw(c, SCREEN)
                # vertical text: right column 私かわいく, left column なったの (read right->left)
                colR = [('私', S2[2][1]), ('か', S2[3][1]), ('わ', S2[4][1]), ('い', S2[5][1]), ('く', S2[6][1])]
                colL = [('な', S2[7][1]), ('っ', S2[8][1]), ('た', S2[9][1]), ('の', S2[10][1])]
                for k, (chh, t0) in enumerate(colR):
                    tile_pop(c, SCREEN, chh, t, t0, c.w / 2 - W / 2 + 70, c.h / 2 - H / 2 - 300 + k * 118, 0, 110, bg=None, border=None, fs=0.9, dur=0.25, from_s=0.5, spin=0)
                for k, (chh, t0) in enumerate(colL):
                    tile_pop(c, SCREEN, chh, t, t0, c.w / 2 - W / 2 - 70, c.h / 2 - H / 2 - 180 + k * 118, 0, 110, bg=None, border=None, fs=0.9, dur=0.25, from_s=0.5, spin=0)
                small_text(c, SCREEN, 'XIYIN / LUV IT', c.w / 2 - W / 2 - 160, c.h / 2 - H / 2 + 370, 0, 16, (150, 170, 220))
            elif kind == 'big':
                fill_rect(c, 0, 0, c.w, c.h, WHITE)
                for k in range(3):
                    Layer(Tex.solid(60, 1400, (226, 236, 252)), x=c.w / 2 - W / 2 - 120 + k * 160, y=c.h / 2 - H / 2, rz=35).draw(c, SCREEN)
                for k, (chh, t0) in enumerate([('最', S2[0][1]), ('近', S2[1][1])]):
                    tile_pop(c, SCREEN, chh, t, t0, c.w / 2 - W / 2, c.h / 2 - H / 2 - 150 + k * 300, 0, 280, fg=(126, 160, 232), bg=None, border=None, fs=0.95, dur=0.3, from_s=1.6, spin=0)
                small_text(c, SCREEN, 'XIYIN / LUV IT', c.w / 2 - W / 2 - 160, c.h / 2 - H / 2 + 370, 0, 16, (150, 170, 220))
        tx = precomp(cw, ch, content, bg=PALE, mask=mask_rrect(cw, ch, 6))
        Layer(shadow_tex(cw, ch, 6, 16, 80), x=cx + 8, y=yoff + 14, z=6).draw(cv, cam)
        Layer(rrect_tex(cw + 16, ch + 16, 8, WHITE), x=cx, y=yoff, z=4).draw(cv, cam)
        Layer(tx, x=cx, y=yoff, z=0, rz=rz).draw(cv, cam)
        for (ox, oy) in [(-cw / 2 + 12, -ch / 2 + 12), (cw / 2 - 12, -ch / 2 + 12), (cw / 2 - 12, ch / 2 - 12), (-cw / 2 + 12, ch / 2 - 12)]:
            Layer(Tex.solid(12, 12, (40, 50, 90)), x=cx + ox, y=yoff + oy, z=-1).draw(cv, cam)
    # pink lyric tiles in front (closer -> parallax)
    for k, (chh, t0) in enumerate([('最', S2[0][1]), ('近', S2[1][1])]):
        tile_pop(cv, cam, chh, t, t0, 40 + k * 112, 250 + k * 62, -160, 118, fg=WHITE, bg=(246, 170, 214), border=(255, 228, 244), fname='pixel', fs=0.74)
    for k, (chh, t0) in enumerate([('私', S2[2][1]), ('か', S2[3][1]), ('わ', S2[4][1]), ('い', S2[5][1])]):
        tile_pop(cv, cam, chh, t, t0, -760 + k * 128, 250 + (k % 2) * 40, -200, 118, fg=WHITE, bg=(246, 170, 214), border=(255, 228, 244), fs=0.74)
    for k, (chh, t0) in enumerate([('く', S2[6][1]), ('な', S2[7][1]), ('っ', S2[8][1]), ('た', S2[9][1]), ('の', S2[10][1])]):
        tile_pop(cv, cam, chh, t, t0, 330 + k * 104, -330 + (k % 2) * 36, -220, 100, fg=WHITE, bg=(246, 170, 214), border=(255, 228, 244), fs=0.74)
    for k, (xx, yy) in enumerate([(-230, -390), (230, 400), (680, -380), (-680, 390)]):
        Layer(xbox_tex(56, (210, 226, 252)), x=xx, y=yy, z=-120, rz=5 * math.sin(t + k)).draw(cv, cam)
    g = kf(t, [(5.22, 0), (5.36, 60, in_quad), (5.42, 140)]) if t > 5.22 else 0
    return cv, dict(glitch=g, ca=0.6 + g / 25)


def s03_yuuki(t):
    """5.42-8.40  勇気出したら 奇跡は起きる？ : wide XIYIN, grid, pixel-stair bands, slow push"""
    cv = Canvas(bg=PALE)
    lt = t - 5.42
    cam = Cam(x=kf(lt, [(0, 40), (3.0, -30, io_sine)]), y=kf(lt, [(0, 12), (3.0, -6, io_sine)]),
              z=-ZOOM / kf(lt, [(0, 1.0), (3.0, 1.07, out_quad)]), rz=kf(lt, [(0, -1.2), (3.0, 0.8, io_sine)]),
              ry=kf(lt, [(0, 4), (3.0, -3, io_sine)]))
    hero_on(cv, cam, x=210, y=-20, z=120, s=0.82, t=t)
    Layer(grid_tex(2400, 1500, 120, WHITE, 120, 2), x=-0, y=0, z=40).draw(cv, cam)
    for k in range(10):
        sparkle(cv, cam, -900 + (k * 233) % 1900, -400 + (k * 377) % 820, 30, t, 5.5 + (k * 0.27) % 2.6, 40, WHITE, 0.8)
    # pink pixel-stair bands top/bottom (scrolling steps)
    for side in (-1, 1):
        y0 = side * 540
        fill = PINK
        Layer(Tex.solid(2600, 120, fill), x=0, y=y0 + side * 10, z=-20).draw(cv, cam)
        off = (lt * 90) % 80
        for k in range(-18, 19):
            hgt = 30 + 30 * ((k * 7) % 3)
            Layer(Tex.solid(80, hgt, fill), x=k * 80 - off * side, y=y0 - side * (60 + hgt / 2), z=-20).draw(cv, cam)
        Layer(scallop_tex(2600, 8), x=0, y=y0 + side * 64, z=-22, rz=0 if side < 0 else 180).draw(cv, cam)
    small_text(cv, cam, 'GENTLE - DROWSY  [ XIYIN ]', 0, -505, -24, 16, WHITE, 'mono', ax=0.5)
    small_text(cv, cam, '- HatenaPlaylist / Nqsi -', 0, 500, -24, 18, WHITE, 'mono', ax=0.5)
    S3 = LYR[2]['syl']
    # big 勇気 title (top-left) and 奇跡 (bottom)
    tile_pop(cv, cam, '勇', t, S3[0][1], -760, -380, -40, 96, fg=WHITE, bg=(150, 180, 236), border=WHITE, fs=0.78)
    tile_pop(cv, cam, '気', t, S3[1][1], -662, -380, -40, 96, fg=WHITE, bg=(150, 180, 236), border=WHITE, fs=0.78)
    tile_pop(cv, cam, '奇', t, S3[6][1], 120, 360, -60, 116, fg=WHITE, bg=(150, 180, 236), border=WHITE, fs=0.78)
    tile_pop(cv, cam, '跡', t, S3[7][1], 238, 372, -60, 116, fg=WHITE, bg=(150, 180, 236), border=WHITE, fs=0.78)
    # vertical-ish block on the right: 勇気出 / したら / 奇跡は / 起きる？
    rows = [[('勇', 0), ('気', 1), ('出', 2)], [('し', 3), ('た', 4), ('ら', 5)], [('奇', 6), ('跡', 7), ('は', 8)], [('起', 9), ('き', 10), ('る', 11)]]
    for r_, row in enumerate(rows):
        for c_, (chh, k) in enumerate(row):
            t0 = S3[k][1]
            tile_pop(cv, cam, chh, t, t0, 470 + c_ * 92, -250 + r_ * 100, -30, 96, fg=WHITE, bg=None, border=None, fname='black', fs=0.82,
                     dur=0.22, from_s=1.5, spin=0, shadow=False)
            tile_pop(cv, cam, chh, t, t0, 470 + c_ * 92 + 3, -250 + r_ * 100 + 4, -29, 96, fg=(110, 140, 220), bg=None, border=None, fname='black',
                     fs=0.82, dur=0.22, from_s=1.5, spin=0, shadow=False)
    tile_pop(cv, cam, '？', t, S3[11][1] + 0.14, 470 + 3 * 92, -250 + 3 * 100, -30, 96, fg=WHITE, bg=None, border=None, fname='black', fs=0.82, spin=20)
    # mini chips bottom-left
    chips = ['勇気', '出し', 'たら', '奇跡', 'は起', 'きる']
    for k, c_ in enumerate(chips):
        st = S3[min(k * 2, 11)][1]
        if t > st:
            Layer(chip_tex(c_, 30, WHITE, PINK), x=-760 + (k % 2) * 76, y=170 + (k // 2) * 40, z=-50, opacity=clamp((t - st) / 0.1)).draw(cv, cam)
    g = kf(t, [(8.22, 0), (8.36, 40, in_quad), (8.40, 120)]) if t > 8.22 else 0
    return cv, dict(glitch=g)


def s04_suki(t):
    """8.40-12.05  好きになっても いいの？ だめなの？ : 3D card-flip grid over a drifting close-up"""
    cv = Canvas(bg=PALE)
    lt = t - 8.40
    cam = Cam(x=kf(lt, [(0, -50), (3.65, 60, io_sine)]), y=kf(lt, [(0, 20), (3.65, -25, io_sine)]),
              z=-ZOOM / kf(lt, [(0, 1.0), (3.65, 1.09, lin)]), rz=kf(lt, [(0, 1.5), (3.65, -1.5, io_sine)]))
    hero_on(cv, cam, x=250, y=-40, z=200, s=1.25, t=t, rz=-2)
    Layer(grid_tex(2600, 1600, 200, WHITE, 140, 2), x=0, y=0, z=20).draw(cv, cam)
    # flipping cards: each cell either shows a face for a while then flips (rx) with stagger
    rnd = np.random.RandomState(42)
    cell = 200
    for j in range(-3, 4):
        for i in range(-5, 6):
            r = rnd.rand()
            if r < 0.55:
                continue
            kind = rnd.choice(['white', 'blue', 'xpink'], p=[0.55, 0.3, 0.15])
            if -1 <= i <= 2 and -2 <= j <= 1:
                continue  # composition: eyes and mouth stay visible
            t_in = 8.4 + rnd.rand() * 1.4
            period = rnd.choice([1.16, 1.74, 2.32])
            ph = ((t - t_in) % period) / period if t > t_in else -1
            if ph < 0:
                continue
            # flip in quickly, hold, flip out
            if ph < 0.18:
                ang = 180 * (1 - out_back(ph / 0.18, 1.2))
            elif ph < 0.8:
                ang = 0
            else:
                ang = -180 * in_cubic((ph - 0.8) / 0.2)
            if abs(ang) >= 90:
                continue
            col = {'white': WHITE, 'blue': (150, 182, 238), 'xpink': (250, 214, 236)}[kind]
            tx = rrect_tex(cell - 24, cell - 24, 18, col)
            x, y = i * cell, j * cell
            Layer(shadow_tex(cell - 24, cell - 24, 18, 12, 60), x=x + 6, y=y + 12, z=10, rx=ang).draw(cv, cam)
            Layer(tx, x=x, y=y, z=0, rx=ang).draw(cv, cam)
            if kind == 'xpink':
                Layer(xbox_tex(70, (240, 160, 210)), x=x, y=y, z=-1, rx=ang).draw(cv, cam)
    S4 = LYR[3]['syl']
    tile_pop(cv, cam, '好', t, S4[0][1] + 0.02, -760, -390, -60, 104)
    tile_pop(cv, cam, 'き', t, S4[1][1], -660, -372, -60, 104)
    for k, idx in enumerate([2, 3, 4, 5]):  # になって
        tile_pop(cv, cam, 'になって'[k], t, S4[idx][1], -330 + k * 92, -40 + (k % 2) * 18, -80, 96)
    for k, (chh, idx) in enumerate([('も', 6), ('い', 7), ('い', 8), ('の', 9)]):
        tile_pop(cv, cam, chh, t, S4[idx][1], -770 + k * 90, 230 + (k % 2) * 20, -80, 96)
    tile_pop(cv, cam, '？', t, S4[9][1] + 0.14, -770 + 4 * 90, 250, -80, 96)
    for k, (chh, idx) in enumerate([('だ', 10), ('め', 11), ('な', 12), ('の', 13)]):
        tile_pop(cv, cam, chh, t, S4[idx][1], 560 + (k % 2) * 30, -330 + k * 96, -80, 96)
    tile_pop(cv, cam, '？', t, S4[13][1] + 0.14, 610, -330 + 4 * 96, -80, 96)
    # outro: all cards slam pink 11.86-12.05
    if t > 11.86:
        wipe_tiles(cv, t, 11.86, 12.05, cols=12, colors=(HOT, (246, 120, 170), WHITE))
    return cv, dict()


def s05_luvit(t):
    """12.05-13.78  LUV IT ×3 stamped on the sung syllables, then a tilted XIYIN panel slides in"""
    cv = Canvas(bg=(246, 248, 253))
    lt = t - 12.05
    cam = Cam(x=kf(lt, [(0, 0), (1.73, -40)]), z=-ZOOM / kf(lt, [(0, 1.0), (1.73, 1.05)]), rz=kf(lt, [(0, 0.8), (1.73, -0.6)]))
    hero_on(cv, cam, x=300, y=0, z=300, s=1.0, t=t, opacity=0.18, face=False)
    small_text(cv, cam, 'XIYIN PROJECT', -900, -500, 0, 16, (226, 120, 170))
    small_text(cv, cam, 'BACK / TOP DOWN', 900, -500, 0, 16, (226, 120, 170), ax=1)
    small_text(cv, cam, 'HatenaPlaylist feat. Nqsi', 900, 500, 0, 16, (226, 120, 170), ax=1)
    Layer(Tex.solid(70, 640, (150, 180, 236)), x=820, y=-60, z=-10, opacity=0.8).draw(cv, cam)
    S5 = LYR[4]['syl']
    luv = [S5[0][1], S5[2][1], S5[4][1]]
    n = sum(1 for x in luv if t >= x)
    colh = kf(t, [(12.05, 260), (luv[0], 260), (luv[0] + 0.12, 420, out_expo), (luv[1], 420), (luv[1] + 0.12, 600, out_expo), (luv[2], 600), (luv[2] + 0.12, 780, out_expo)])
    slide = kf(t, [(13.30, 0), (13.62, 1, io_expo)])
    cx = -kf(slide, [(0, 0), (1, 1100)])
    Layer(Tex.solid(330, int(colh) + 40, HOT), x=cx, y=0, z=-20).draw(cv, cam)
    for k in range(n):
        st = luv[k]
        p = pop(t, st, 0.22, out_expo)
        sc = 1.5 - 0.5 * p
        it_on = t >= S5[k * 2 + 1][1]
        txt = 'LUV IT' if it_on else 'LUV'
        tx = text_tex(txt, 'cond', 150, WHITE, pad=4)
        Layer(tx, x=cx, y=-(n - 1) * 92 + k * 184, z=-24, s=sc, opacity=clamp((t - st) / 0.05)).draw(cv, cam)
    # tilted panel (XIYIN wide) slides in from the right on the 3rd "it"
    if t > 13.30:
        px = kf(t, [(13.30, 1500), (13.62, 60, out_expo), (13.78, 0)])

        def pan(c):
            hero_on(c, SCREEN, x=c.w / 2 - W / 2 + 60, y=c.h / 2 - H / 2 + 20, s=0.9, t=t)
        tx = precomp(1500, 620, pan, bg=PALE)
        Layer(shadow_tex(1500, 620, 4, 24, 80), x=px + 12, y=24, z=-40, rz=-5).draw(cv, cam)
        Layer(tx, x=px, y=0, z=-42, rz=-5).draw(cv, cam)
    return cv, dict(bloom_amt=0.1)


def s06_baby(t):
    """13.78-15.50  BA-BY : CD disc with lip-synced XIYIN, BABY lettering on an arc, decor"""
    cv = Canvas(bg=(246, 248, 253))
    lt = t - 13.78
    cam = Cam(x=kf(lt, [(0, 30), (1.72, -30, io_sine)]), z=-ZOOM / kf(lt, [(0, 0.95), (0.4, 1.0, out_cubic), (1.72, 1.06)]),
              rz=kf(lt, [(0, -6), (0.5, 0, out_back), (1.72, 2, io_sine)]))
    hero_on(cv, cam, x=0, y=0, z=400, s=1.1, t=t, opacity=0.16, face=False)
    dsz = 560
    ds = kf(lt, [(0, 0.3), (0.34, 1.0, out_back)])

    def disc(c):
        hero_on(c, SCREEN, x=c.w / 2 - W / 2, y=c.h / 2 - H / 2, s=0.5, rz=kf(lt, [(0, -30), (1.72, 25)]), t=t, ax=HAIR[0] / HW, ay=HAIR[1] / HH)
    dt = precomp(dsz, dsz, disc, bg=PALE, mask=mask_circle(dsz, dsz))
    Layer(shadow_tex(dsz, dsz, dsz // 2, 24, 70), x=10, y=20, z=6, s=ds).draw(cv, cam)
    Layer(dt, x=0, y=0, z=0, s=ds).draw(cv, cam)
    Layer(ellipse_tex(dsz + 20, dsz + 20, None, (246, 196, 230), 8), z=-1, s=ds).draw(cv, cam)
    Layer(ellipse_tex(170, 170, (240, 240, 244), (30, 30, 40), 22), z=-2, s=ds).draw(cv, cam)
    Layer(ellipse_tex(90, 90, WHITE, (200, 200, 210), 3), z=-3, s=ds).draw(cv, cam)
    for k, (xx, yy, txt) in enumerate([(-620, -150, '× × ×'), (640, -40, '× × ×'), (-560, 40, '////'), (560, -170, '////')]):
        Layer(text_tex(txt, 'interb', 46, HOT, pad=2), x=xx, y=yy, z=-30, s=1 + 0.1 * beat_pulse(t), opacity=clamp((lt - k * 0.06) / 0.15)).draw(cv, cam)
    small_text(cv, cam, '(799.83', -660, -330, -30, 22, HOT, 'monob')
    small_text(cv, cam, '52.3)', -640, -300, -30, 22, HOT, 'monob')
    small_text(cv, cam, 'LUV IT', -700, -400, -30, 16, HOT, 'monob')
    S5 = LYR[4]['syl']
    tb, tby = S5[6][1], S5[7][1]
    # BABY on an arc below the disc
    letters = 'BABY'
    arc_r = 360
    spin = kf(lt, [(0, 18), (1.72, -8, io_sine)])
    for k, chh in enumerate(letters):
        st = tb if k < 2 else tby
        if t < st:
            continue
        a = math.radians(140 - k * 33 + spin)
        p = pop(t, st + (k % 2) * 0.05, 0.3)
        x, y = arc_r * math.cos(a) * 1.0, arc_r * math.sin(a) * 0.9 + 30
        tx = text_tex(chh, 'black', 150, HOT, stroke=0, pad=4)
        Layer(tx, x=x, y=y, z=-60, s=(0.3 + 0.7 * p) * (1 + 0.06 * beat_pulse(t)), rz=math.degrees(a) - 90).draw(cv, cam)
    if t > tby:
        for k in range(8):
            a = k * math.pi / 4
            sparkle(cv, cam, 330 * math.cos(a), 330 * math.sin(a), -70, t, tby + 0.05 * k, 50, (255, 180, 220), 0.7)
    return cv, dict(bloom_amt=0.1)


def s07_sabishii(t):
    """15.50-16.60  さびしいの？ : window with the peek pose, pink labels per syllable, drifting big glyphs"""
    cv = Canvas(bg=(246, 248, 253))
    lt = t - 15.50
    cam = Cam(x=kf(lt, [(0, -40), (1.1, 20, io_sine)]), z=-ZOOM / kf(lt, [(0, 0.96), (1.1, 1.04, out_quad)]), ry=kf(lt, [(0, 6), (1.1, -4)]))
    hero_on(cv, cam, x=0, y=0, z=500, s=1.2, t=t, opacity=0.14, face=False)
    S6 = LYR[5]['syl']
    for k, chh in enumerate('さびしい'):
        st = S6[k][1]
        if t < st - 0.2:
            continue
        x = -780 + k * 520 - lt * (60 + 40 * k)
        y = -330 + (k % 2) * 650
        tx = text_tex(chh, 'gothic', 260, (168, 196, 244), pad=4)
        Layer(tx, x=x, y=y, z=200 - k * 60, opacity=0.85 * clamp((t - st + 0.2) / 0.2), rz=-6 + k * 5).draw(cv, cam)
    ww, wh = 760, 560
    ent = kf(lt, [(0, 0), (0.28, 1, out_back)])

    def win(c):
        Layer(POSE['peek'], w=c.w * 1.05, x=c.w / 2 - W / 2, y=c.h / 2 - H / 2 + 260 - 40 * lt, tint=WASH).draw(c, SCREEN)
    tx = precomp(ww, wh - 34, win, bg=PALE)
    Layer(shadow_tex(ww, wh, 2, 22, 80), x=10, y=22, z=8, s=ent).draw(cv, cam)
    Layer(window_tex(ww, wh, 'sabishii_no.png', bar=HOT, border=HOT, title_col=WHITE), z=2, s=ent).draw(cv, cam)
    Layer(tx, x=0, y=17 * ent, z=0, s=ent).draw(cv, cam)
    labels = [('さ', S6[0][1]), ('び', S6[1][1]), ('し', S6[2][1]), ('い', S6[3][1]), ('の', S6[4][1]), ('？', S6[4][1] + 0.12)]
    for k, (chh, st) in enumerate(labels):
        if t < st:
            continue
        p = pop(t, st, 0.2, out_expo)
        tx = chip_tex(chh, 58, WHITE, HOT, 'roundb', 12)
        side = -1 if k < 3 else 1
        x = side * (ww / 2 + 30) + side * (k % 3) * 0 - (0 if side > 0 else 0)
        y = -150 + (k % 3) * 74
        Layer(tx, x=x - side * 40 * (1 - p), y=y, z=-20, opacity=p, ax=1.0 if side < 0 else 0.0).draw(cv, cam)
    return cv, dict()


def s08_rabbit(t):
    """16.60-18.58  Rabbit Baby : wide XIYIN panel slides, RABBIT label, BABY bar + echoes"""
    cv = Canvas(bg=(246, 248, 253))
    lt = t - 16.60
    cam = Cam(x=kf(lt, [(0, 80), (1.98, -60, io_sine)]), z=-ZOOM / kf(lt, [(0, 1.0), (1.98, 1.08)]), rz=kf(lt, [(0, -1), (1.98, 1)]))
    px = kf(lt, [(0, 900), (0.3, 0, out_expo)])

    def pan(c):
        hero_on(c, SCREEN, x=c.w / 2 - W / 2 + 160, y=c.h / 2 - H / 2 + 60, s=0.78, t=t)
    tx = precomp(1400, 720, pan, bg=PALE)
    Layer(shadow_tex(1400, 720, 4, 22, 70), x=px + 10, y=20, z=8).draw(cv, cam)
    Layer(tx, x=px, y=0, z=0).draw(cv, cam)
    Layer(WIDE, h=520, x=px + 1100, y=0, z=30, tint=WASH, opacity=0.9).draw(cv, cam)
    Layer(WIDE, h=520, x=px - 1100, y=0, z=30, tint=WASH, opacity=0.9).draw(cv, cam)
    rnd = np.random.RandomState(3)
    for k in range(9):
        x, y = -760 + (k % 3) * 64, 120 + (k // 3) * 64
        if rnd.rand() < 0.7:
            Layer(Tex.solid(60, 60, (150, 182, 238)), x=x, y=y + 10 * math.sin(t * 3 + k), z=-30, opacity=0.9).draw(cv, cam)
    S6 = LYR[5]['syl']
    tra, tbb, tba, tby = S6[5][1], S6[6][1], S6[7][1], S6[8][1]
    if t > tra:
        txt = 'RABBIT' if t > tbb else 'RAB'
        p = pop(t, tra, 0.2, out_expo)
        Layer(chip_tex(txt, 64, WHITE, HOT, 'interb', 16), x=520 + 60 * (1 - p), y=260, z=-40, ax=0, opacity=p).draw(cv, cam)
    if t > tba:
        p = pop(t, tba, 0.25, out_back)
        word = 'BABY' if t > tby else 'BA'
        Layer(chip_tex(' '.join(word), 120, WHITE, HOT, 'interb', 30), x=-470, y=-250, z=-60, s=0.4 + 0.6 * p).draw(cv, cam)
        if t > tby + 0.1:
            for k in range(1, 3):
                q = clamp((t - tby - 0.1 * k) / 0.2)
                Layer(chip_tex(' '.join('BABY'), 120, WHITE, HOT, 'interb', 30), x=-470 - 30 * k, y=-250 + k * 150, z=-60 + k * 30, opacity=0.5 * q / k).draw(cv, cam)
    small_text(cv, cam, 'XIYIN PROJECT', -900, 500, 0, 16, (226, 120, 170))
    small_text(cv, cam, 'LOVE / XIYIN', 900, 500, 0, 16, (226, 120, 170), ax=1)
    return cv, dict()


def card3d(cv, cam, tx, x, y, z, rx, ry, rz, size, depth=14, side_col=(70, 120, 210), back=None, shadow=True, opacity=1.0):
    """rounded tile with fake thickness (stacked darker layers)"""
    if shadow:
        Layer(shadow_tex(size, size, 20, 14, 70), x=x + 10, y=y + 16, z=z + depth + 4, rx=rx, ry=ry, rz=rz, opacity=opacity).draw(cv, cam)
    sideT = rrect_tex(size, size, int(size * 0.16), side_col)
    for k in range(4, 0, -1):
        Layer(sideT, x=x, y=y, z=z + depth * k / 4, rx=rx, ry=ry, rz=rz, opacity=opacity, back=sideT).draw(cv, cam)
    Layer(tx, x=x, y=y, z=z, rx=rx, ry=ry, rz=rz, back=back or tx, opacity=opacity).draw(cv, cam)


def s09_doushiyou(t):
    """18.58-19.78  どうしよう : romaji rows in perspective + 3D cards on syllables + flustered card"""
    cv = Canvas(bg=(214, 228, 252))
    lt = t - 18.58
    cam = Cam(x=kf(lt, [(0, -80), (1.2, 60, io_sine)]), y=-20, z=-ZOOM / kf(lt, [(0, 0.95), (1.2, 1.05)]),
              ry=kf(lt, [(0, 16), (1.2, -6, io_sine)]), rx=kf(lt, [(0, -6), (1.2, 4, io_sine)]))
    for r_ in range(-3, 4):
        d = 1 if r_ % 2 else -1
        txt = 'DOUSHIYOU  DOUSHIYOU  DOUSHIYOU  '
        tx = text_tex(txt, 'interb', 210, (120, 160, 240) if r_ % 2 else (88, 132, 232), pad=0)
        Layer(tx, x=d * (lt * 520) - 400 * d, y=r_ * 220, z=300, opacity=0.95).draw(cv, cam)
    S7 = LYR[6]['syl']
    pos = [(-560, -120), (-300, 150), (-60, -160), (220, 140), (480, -90)]
    for k, ((x, y), chh) in enumerate(zip(pos, 'どうしよう')):
        st = S7[k][1]
        if t < st - 0.05:
            continue
        p = clamp((t - st + 0.05) / 0.28)
        ang = 180 * (1 - out_back(p, 1.3))
        card3d(cv, cam, tile_tex(chh, 200, WHITE, (70, 130, 236), (150, 190, 250), 'pixel', 0.62, 30, 4), x, y, -60, ang, 10 * math.sin(t * 2 + k), -6 + 4 * k, 200,
               back=rrect_tex(200, 200, 30, WHITE))
    # flustered XIYIN card slides in
    ent = kf(lt, [(0.15, 0), (0.55, 1, out_expo)])
    if ent > 0:
        def fc(c):
            Layer(POSE['flustered'], w=c.w * 1.6, x=c.w / 2 - W / 2, y=c.h / 2 - H / 2 + 330, tint=WASH).draw(c, SCREEN)
        tx = precomp(400, 500, fc, bg=PALE, mask=mask_rrect(400, 500, 36))
        x = kf(ent, [(0, 1300), (1, 470)])
        Layer(shadow_tex(400, 500, 36, 20, 80), x=x + 12, y=20, z=-80, ry=-14).draw(cv, cam)
        Layer(tx, x=x, y=0, z=-90, ry=-14, rz=4).draw(cv, cam)
    for k, chh in enumerate('どうしよう'):
        if t > S7[k][1]:
            Layer(chip_tex(chh, 40, WHITE, PINK if k % 2 == 0 else CORN), x=-120 + k * 54, y=430, z=-100).draw(cv, cam)
    return cv, dict()


def s10_dakishi(t):
    """19.78-20.45  抱きし : blue field, white windows, tiles flip in on syllables, hug card"""
    cv = Canvas(bg=BLUE)
    lt = t - 19.78
    cam = Cam(x=kf(lt, [(0, 40), (0.67, -40)]), z=-ZOOM / kf(lt, [(0, 1.0), (0.67, 1.08)]), rz=kf(lt, [(0, 2), (0.67, -2)]))
    for k, (x, y, w, h) in enumerate([(-820, -330, 300, 200), (840, 300, 320, 220), (-760, 320, 220, 160), (760, -350, 240, 180)]):
        Layer(rrect_tex(w, h, 30, (240, 246, 255)), x=x + 30 * math.sin(t * 2 + k), y=y, z=100).draw(cv, cam)
    S7 = LYR[6]['syl']
    items = [('抱', S7[5][1]), ('き', S7[6][1]), ('し', S7[7][1])]
    for k, (chh, st) in enumerate(items):
        if t < st - 0.05:
            continue
        p = clamp((t - st + 0.05) / 0.25)
        card3d(cv, cam, tile_tex(chh, 220, (60, 140, 236), WHITE, (200, 220, 250), 'pixel', 0.66, 28, 4), -330 + k * 250, -30 + (k % 2) * 30, -40,
               0, -180 * (1 - out_back(p, 1.2)), -4 + 4 * k, 220, side_col=(200, 214, 240))
    for k, chh in enumerate('どうしよう抱きし'):
        st = S7[k][1]
        if t > st:
            Layer(chip_tex(chh, 36, WHITE, PINK if k % 2 == 0 else CORN), x=-200 + k * 50, y=420, z=-60).draw(cv, cam)
    return cv, dict()


def s11_kizutsuki(t):
    """20.45-24.38  (抱きし)めたい / 傷付きたくないのに : orbiting window wall, mosaic, big flip tiles in reading order"""
    cv = Canvas(bg=(244, 247, 254))
    lt = t - 20.45
    orbit = kf(lt, [(0, -14), (3.93, 12, io_sine)])
    cam = Cam(x=0, y=0, z=-ZOOM / kf(lt, [(0, 1.0), (3.93, 1.07)]), ry=orbit, rz=kf(lt, [(0, -1), (3.93, 1)]))
    # curved wall of windows (pink/blue headers with NNN text) far behind
    for k in range(-7, 8):
        a = math.radians(k * 12 + lt * 4)
        R = 1900
        x, z = R * math.sin(a), 900 + R * (1 - math.cos(a))
        col = PINK if k % 2 == 0 else (160, 188, 240)
        Layer(window_tex(360, 300, 'N N N N N N', bar=col, border=col, title_col=WHITE), x=x, y=-120 + 40 * math.sin(k), z=z,
              ry=-math.degrees(a), opacity=0.55).draw(cv, cam)
        Layer(halftone_tex(360, 300, 16, 3.5, (120, 150, 230), 70), x=x, y=-120 + 40 * math.sin(k), z=z - 2, ry=-math.degrees(a)).draw(cv, cam)
    Layer(text_tex('LUV IT BABY', 'interb', 150, (150, 180, 236), pad=2), x=-600 - lt * 40, y=-70, z=600, ry=20, opacity=0.6).draw(cv, cam)
    Layer(Tex.solid(3000, 70, (110, 160, 240)), x=0, y=210, z=500, opacity=0.6).draw(cv, cam)
    # centre mosaic (3x3) of small cards: picture cells + icons
    S7, S8 = LYR[6]['syl'], LYR[7]['syl']
    hug_on = t < S8[0][1]
    pic = POSE['hug'] if hug_on else POSE['peek']
    cs = 120
    for j in range(3):
        for i in range(3):
            x, y = (i - 1) * (cs + 8), (j - 1) * (cs + 8) - 20
            wob = 6 * math.sin(t * 3 + i + j)

            def cell(c, i=i, j=j):
                Layer(pic, w=3 * cs * 1.25, x=c.w / 2 - W / 2 - (i - 1) * cs, y=c.h / 2 - H / 2 - (j - 1) * cs + 60, tint=WASH).draw(c, SCREEN)
            if (i, j) in [(0, 2), (2, 0)]:
                tx = tile_tex('☾' if i else '◯', cs, (120, 150, 230), WHITE, (210, 222, 250), 'gothic', 0.6, 14, 3)
            else:
                tx = precomp(cs, cs, cell, bg=PALE, mask=mask_rrect(cs, cs, 14))
            Layer(shadow_tex(cs, cs, 14, 8, 50), x=x + 4, y=y + 8, z=-5, ry=wob).draw(cv, cam)
            Layer(tx, x=x, y=y, z=-10, ry=wob).draw(cv, cam)
    # big tiles, reading order fixed: め た い / 傷 付 き た / く な い / の に
    groups = [
        [('め', S7[8][1], -560, -260), ('た', S7[9][1], 560, -300), ('い', S7[10][1], 520, 120)],
        [('傷', S8[0][1], -560, -220), ('付', S8[1][1], 520, -260), ('き', S8[2][1], 560, 140), ('た', S8[3][1], -520, 160)],
        [('く', S8[4][1], -330, -60), ('な', S8[5][1], -60, -60), ('い', S8[6][1], 210, -60)],
        [('の', S8[7][1], -200, 190), ('に', S8[8][1], 90, 200)],
    ]
    ends = [S8[0][1] - 0.02, S8[4][1] - 0.02, 99, 99]
    for gi, grp in enumerate(groups):
        for k, (chh, st, x, y) in enumerate(grp):
            if t < st - 0.05 or t > ends[gi] + 0.2:
                continue
            p = clamp((t - st + 0.05) / 0.26)
            outp = clamp((t - ends[gi]) / 0.2) if t > ends[gi] else 0
            ry = -180 * (1 - out_back(p, 1.2)) + 90 * in_cubic(outp)
            sc = 1 - 0.3 * outp
            card3d(cv, cam, tile_tex(chh, 190, WHITE, (88, 142, 238), (170, 200, 250), 'pixel', 0.66, 26, 4), x, y, -120,
                   8 * math.sin(t * 2 + k), ry, -5 + 5 * (k % 3), int(190), side_col=(60, 110, 210), opacity=1 - outp)
    # running subtitle chips (pink/blue alternating) at the bottom
    line = [(c, s) for c, s in S7] if t < S8[0][1] - 0.05 else [(c, s) for c, s in S8]
    vis = [(c, s) for c, s in line if t >= s]
    for k, (c, s) in enumerate(vis):
        Layer(chip_tex(c, 38, WHITE, PINK if k % 2 == 0 else CORN), x=-len(line) * 26 + k * 52, y=430, z=-150, opacity=clamp((t - s) / 0.08)).draw(cv, cam)
    return cv, dict(bloom_amt=0.1)


def s12_explode(t):
    """24.38-25.56  LUV IT LUV IT : mosaic bursts into floating 3D cards; LUV/IT reveal on flips"""
    cv = Canvas(bg=(244, 248, 254))
    lt = t - 24.38
    cam = Cam(x=kf(lt, [(0, 0), (1.18, -30)]), z=-ZOOM * kf(lt, [(0, 0.85), (1.18, 1.0, out_cubic)]), rz=kf(lt, [(0, -3), (1.18, 2, io_sine)]))
    Layer(grid_tex(2600, 1600, 330, (200, 214, 244), 255, 2), z=300).draw(cv, cam)
    rnd = np.random.RandomState(11)
    S9 = LYR[8]['syl']
    labels = {3: ('LUV', S9[0][1]), 7: ('IT', S9[1][1]), 12: ('LUV', S9[2][1]), 16: ('IT', S9[3][1])}
    for k in range(22):
        ang = rnd.rand() * 6.283
        dist = 300 + rnd.rand() * 650
        e = out_expo(clamp(lt / 0.9))
        x, y = math.cos(ang) * dist * e, math.sin(ang) * dist * 0.62 * e
        z = -100 + rnd.rand() * 500 - 300 * e
        size = int(110 + rnd.rand() * 70)
        spin = (rnd.rand() - 0.5) * 120 * (1 - e) + 25 * math.sin(t * 1.5 + k)
        if k in labels:
            txt, st = labels[k]
            p = clamp((t - st) / 0.25)
            front = tile_tex(txt, size, HOT, WHITE, (250, 200, 230), 'interb', 0.34 if len(txt) > 2 else 0.42, 18, 3)
            card3d(cv, cam, front, x, y, z, 0, 180 * (1 - out_back(p, 1.2)) + 180, spin * 0.2, size, 10, (230, 200, 220),
                   back=rrect_tex(size, size, 18, (210, 226, 252)))
            continue

        def cell(c, k=k):
            hero_on(c, SCREEN, x=c.w / 2 - W / 2 + (k % 5 - 2) * 80, y=c.h / 2 - H / 2 + (k % 3 - 1) * 60, s=0.45 + 0.08 * (k % 3), t=t, face=False)
        if k % 4 == 0:
            tx = tile_tex('◯☾⬡✦'[k % 4], size, (120, 150, 230), WHITE, (210, 222, 250), 'gothic', 0.5, 18, 3)
        else:
            tx = precomp(size, size, cell, bg=PALE, mask=mask_rrect(size, size, 18))
        card3d(cv, cam, tx, x, y, z, spin * 0.6, spin, spin * 0.3, size, 10, (200, 214, 240))
    return cv, dict()


def s13_frames(t):
    """25.56-27.85  LUV IT BABY : ellipse XIYIN + windows; third LUV IT and BABY pop on syllables"""
    cv = Canvas(bg=(246, 249, 255))
    lt = t - 25.56
    cam = Cam(x=kf(lt, [(0, -60), (2.29, 60, io_sine)]), z=-ZOOM / kf(lt, [(0, 0.95), (2.29, 1.06)]), ry=kf(lt, [(0, -5), (2.29, 4, io_sine)]))
    Layer(grid_tex(2800, 1600, 400, (196, 210, 244), 255, 2), z=200).draw(cv, cam)
    Layer(Tex.solid(60, 400, (110, 146, 236)), x=-960, y=0, z=150).draw(cv, cam)
    Layer(Tex.solid(60, 400, (110, 146, 236)), x=960, y=0, z=150).draw(cv, cam)
    small_text(cv, cam, 'はてなぷれいりすと / Nqsi', 0, -480, 100, 18, (120, 140, 210), 'gothic', ax=0.5)
    small_text(cv, cam, 'LUV IT BABY / XIYIN', 0, 480, 100, 18, (120, 140, 210), 'mono', ax=0.5)
    # ellipse portrait (lip-synced) with a small ring "lens"
    ew, eh = 860, 640
    ent = kf(lt, [(0, 0.6), (0.3, 1.0, out_back)])

    def por(c):
        hero_on(c, SCREEN, x=c.w / 2 - W / 2 + 40, y=c.h / 2 - H / 2 + 10, s=0.72, t=t)
    tx = precomp(ew, eh, por, bg=PALE, mask=mask_circle(ew, eh))
    Layer(shadow_tex(ew, eh, 300, 24, 70), x=-150 + 10, y=20, z=10, s=ent).draw(cv, cam)
    Layer(tx, x=-150, y=0, z=0, s=ent).draw(cv, cam)
    Layer(ellipse_tex(ew + 14, eh + 14, None, (170, 196, 246), 4), x=-150, y=0, z=-1, s=ent).draw(cv, cam)
    Layer(ellipse_tex(70, 70, WHITE, (130, 160, 236), 10), x=-470, y=-120, z=-6, s=ent).draw(cv, cam)
    S9 = LYR[8]['syl']
    wins = [('LUV IT', S9[4][1], S9[5][1], 500, -250, 400, 250), ('BABY', S9[6][1], S9[7][1], 470, 170, 400, 260)]
    for k, (txt, st, st2, x, y, w, h) in enumerate(wins):
        if t < st:
            continue
        p = pop(t, st, 0.3, out_back)
        word = txt if t >= st2 else txt.split()[0] if ' ' in txt else txt[:2]
        Layer(shadow_tex(w, h, 2, 16, 60), x=x + 8, y=y + 14, z=-28, s=p).draw(cv, cam)
        Layer(window_tex(w, h, '', bar=WHITE, border=(150, 170, 230)), x=x, y=y, z=-30, s=p).draw(cv, cam)
        Layer(text_tex(word, 'inter', 64, (110, 140, 220), pad=2), x=x, y=y + 12, z=-32, s=p * (1 + 0.05 * beat_pulse(t))).draw(cv, cam)
        Layer(Tex.solid(int(w * 0.8), 10, (226, 232, 250)), x=x, y=y + h / 2 - 22, z=-31, s=p).draw(cv, cam)
    return cv, dict()


def s14_kimitonara(t):
    """27.85-29.25  きみとなら : two framed panels slide (wide illustration) -> close-up with lip-sync"""
    lt = t - 27.85
    cv = Canvas(bg=(246, 249, 255))
    if t < 28.62:
        cam = Cam(x=kf(lt, [(0, -200), (0.77, 200, lin)]), z=-ZOOM / 1.0)
        for k in range(-2, 3):
            tx = WIDE if k % 2 == 0 else None
            x = k * 980
            if tx is not None:
                Layer(shadow_tex(860, 680, 2, 20, 60), x=x + 10, y=20, z=6).draw(cv, cam)
                Layer(rrect_tex(880, 700, 4, WHITE), x=x, y=0, z=2).draw(cv, cam)
                Layer(WIDE, h=660, x=x, y=0, z=0, tint=WASH).draw(cv, cam)
            else:
                Layer(POSE['hug'], h=900, x=x, y=120, z=0, tint=WASH, src_rect=(0, 300, 1664, 2000)).draw(cv, cam)
        bx = kf(lt, [(0.5, -1200), (0.77, 1200, io_expo)])
        fill_rect(cv, W / 2 + bx - 22, 0, W / 2 + bx + 22, H, (110, 146, 236))
        small_text(cv, cam, 'HatenaPlaylist', -800, -430, 0, 18, (120, 140, 210))
    else:
        l2 = t - 28.62
        cam = Cam(x=kf(l2, [(0, 30), (0.63, -20)]), z=-ZOOM / kf(l2, [(0, 1.0), (0.63, 1.05)]), rz=kf(l2, [(0, -1.5), (0.63, 0.5)]))
        hero_on(cv, cam, x=60, y=40, z=0, s=1.0, t=t)
        for xx in (-930, 930):
            for k in range(6):
                Layer(Tex.solid(26, 90, (110, 146, 236)), x=xx, y=-450 + k * 180, z=-5).draw(cv, cam)
        g = kf(t, [(29.05, 0), (29.2, 50), (29.25, 0)]) if t > 29.05 else 0
    S10 = LYR[9]['syl']
    for k in range(5):
        st = S10[k][1]
        if t > st:
            p = pop(t, st, 0.2, out_back)
            Layer(chip_tex('きみとなら'[k], 54, WHITE, CORN, 'roundb', 12), x=500 + k * 62, y=380 - (k % 2) * 8, z=-60, s=0.5 + 0.5 * p).draw(cv, SCREEN)
    return cv, dict(glitch=(kf(t, [(29.1, 0), (29.22, 60)]) if t > 29.1 else 0))


def s15_checker(t):
    """29.25-30.20  (きみとなら) ah : checker side panels, framed XIYIN, title text"""
    cv = Canvas(bg=WHITE)
    lt = t - 29.25
    cam = Cam(x=kf(lt, [(0, 40), (0.95, -40)]), z=-ZOOM / kf(lt, [(0, 1.0), (0.95, 1.05)]))
    Layer(checker_tex(2400, 1300, 120, (104, 136, 230), WHITE), x=-kf(lt, [(0, 0), (0.95, 120)]), z=200).draw(cv, cam)
    fw, fh = 1360, 760
    ent = kf(lt, [(0, 0.85), (0.25, 1, out_back)])

    def fr(c):
        hero_on(c, SCREEN, x=c.w / 2 - W / 2 - 40, y=c.h / 2 - H / 2 + 40, s=0.8, t=t)
    tx = precomp(fw, fh, fr, bg=PALE)
    Layer(rrect_tex(fw + 40, fh + 40, 4, (248, 250, 255)), z=4, s=ent).draw(cv, cam)
    Layer(tx, z=0, s=ent).draw(cv, cam)
    for (x, y) in [(-fw / 2 - 20, -fh / 2 - 20), (fw / 2 + 20, -fh / 2 - 20), (fw / 2 + 20, fh / 2 + 20), (-fw / 2 - 20, fh / 2 + 20)]:
        Layer(Tex.solid(12, 12, (110, 146, 236)), x=x, y=y, z=-1).draw(cv, cam)
    Layer(text_tex('きみとなら', 'roundb', 64, WHITE, stroke=3, stroke_color=(110, 146, 236), pad=6), x=fw / 2 - 210, y=fh / 2 - 70, z=-10,
          s=ent).draw(cv, cam)
    if lt < 0.3:  # pink panel wipes off to the right, revealing the frame
        fill_rect(cv, W * out_expo(lt / 0.3), 0, W, H, (246, 186, 220), 1.0)
    return cv, dict()


def s16_circle(t):
    """30.20-32.70  きみとなら恋したいの : rotating checker ring, characters light up as sung"""
    cv = Canvas(bg=(246, 249, 255))
    lt = t - 30.20
    cam = Cam(x=kf(lt, [(0, -30), (2.5, 30)]), z=-ZOOM / kf(lt, [(0, 0.98), (2.5, 1.06)]), rz=kf(lt, [(0, -3), (2.5, 2, io_sine)]))
    R = 880

    def ring(c):
        Layer(checker_tex(1300, 1300, 108, (104, 136, 230), WHITE), x=c.w / 2 - W / 2, y=c.h / 2 - H / 2, rz=lt * -8).draw(c, SCREEN)
    tx = precomp(R, R, ring, mask=mask_circle(R, R))
    Layer(tx, z=0).draw(cv, cam)
    Layer(ellipse_tex(R + 80, R + 80, None, (170, 196, 246), 3), z=1, rz=lt * 20).draw(cv, cam)
    pr = 470

    def por(c):
        hero_on(c, SCREEN, x=c.w / 2 - W / 2 - 20, y=c.h / 2 - H / 2 + 30, s=0.56, t=t, rz=kf(lt, [(0, 160), (0.6, 0, out_expo), (2.5, -8)]))
    ptx = precomp(pr, pr, por, bg=PALE, mask=mask_circle(pr, pr))
    Layer(ptx, z=-10).draw(cv, cam)
    S10 = LYR[9]['syl']
    chars = list('きみとなら') + list('恋したいの')
    times = [S10[k][1] for k in range(5)] + [S10[6][1], S10[7][1], S10[8][1], S10[9][1], S10[10][1]]
    for k, (chh, st) in enumerate(zip(chars, times)):
        a = math.radians(-120 + k * 26 + lt * -4) if k < 5 else math.radians(-60 - (k - 5) * 26 + lt * -4)
        if k >= 5:
            a = math.radians(-60 + 180 - (9 - k) * 26 + lt * -4)
        rr = 340
        x, y = rr * math.cos(a), rr * math.sin(a)
        lit = t >= st
        col = WHITE if lit else (190, 206, 246)
        bg = (104, 136, 230) if lit else None
        Layer(tile_tex(chh, 104, col, bg, None, 'roundb', 0.72, 52, 0), x=x, y=y, z=-20, s=1 + 0.12 * pop(t, st, 0.25) * (1 - clamp((t - st - 0.25) / 0.3))).draw(cv, cam)
    if t > 32.45:
        fill_rect(cv, 0, H / 2 - 30, W, H / 2 + 30, WHITE, clamp((t - 32.45) / 0.1))
    return cv, dict(glitch=(kf(t, [(32.55, 0), (32.66, 40)]) if t > 32.55 else 0))


def s17_desktop(t):
    """32.70-36.17  (恋)したいの : desktop windows; search bar types the lyric; YES is clicked on の"""
    cv = Canvas(bg=(246, 249, 255))
    lt = t - 32.70
    cam = Cam(x=kf(lt, [(0, 0), (3.47, -40, io_sine)]), y=kf(lt, [(0, 0), (3.47, 10)]), z=-ZOOM / kf(lt, [(0, 1.0), (3.47, 1.07, io_sine)]),
              ry=kf(lt, [(0, 3), (3.47, -3, io_sine)]))
    hero_on(cv, cam, x=200, y=0, z=600, s=1.4, t=t, opacity=0.10, face=False)
    for (x, y) in [(-860, -360), (-860, -300), (-860, -240)]:
        Layer(rrect_tex(44, 44, 6, (246, 249, 255), (170, 190, 236), 2), x=x, y=y, z=-2).draw(cv, cam)
    small_text(cv, cam, 'Ps', -874, -360, -4, 18, (120, 140, 210), 'monob')
    small_text(cv, cam, 'Ai', -874, -300, -4, 18, (120, 140, 210), 'monob')
    small_text(cv, cam, 'Ae', -874, -240, -4, 18, (120, 140, 210), 'monob')
    Layer(Tex.solid(2200, 40, (104, 136, 230)), x=0, y=520, z=-3).draw(cv, cam)
    small_text(cv, cam, 'LUV IT BABY   00:36', 900, 520, -5, 16, WHITE, 'mono', ax=1)
    S10 = LYR[9]['syl']
    wins = [
        ('pic1', -260, -120, 380, 300, 32.72), ('search', -560, -60, 420, 330, 32.95), ('folders', 360, -250, 360, 230, 33.15),
        ('pic2', 100, -160, 420, 300, 33.35), ('pic3', -120, 120, 420, 320, 33.75), ('label', -560, 300, 300, 120, 34.0),
        ('dialog', 560, 230, 320, 220, 34.3),
    ]
    for k, (kind, x, y, w, h, st) in enumerate(wins):
        if t < st:
            continue
        p = pop(t, st, 0.3, out_back)
        z = -20 - k * 12
        Layer(shadow_tex(w, h, 2, 14, 60), x=x + 8, y=y + 12, z=z + 2, s=p).draw(cv, cam)
        Layer(window_tex(w, h, '', bar=WHITE, border=(150, 170, 230)), x=x, y=y, z=z, s=p).draw(cv, cam)
        if kind.startswith('pic'):
            def pc(c, kind=kind):
                off = {'pic1': (200, -40, 0.4), 'pic2': (50, 15, 0.75), 'pic3': (-40, -170, 0.9)}[kind]
                hero_on(c, SCREEN, x=c.w / 2 - W / 2 + off[0], y=c.h / 2 - H / 2 + off[1], s=off[2], t=t, wink_at=S10[10][1])
            tx = precomp(w - 8, h - 34, pc, bg=PALE)
            Layer(tx, x=x, y=y + 13 * p, z=z - 1, s=p).draw(cv, cam)
        elif kind == 'search':
            Layer(rrect_tex(w - 60, 48, 24, WHITE, (170, 190, 236), 2), x=x, y=y - 40, z=z - 1, s=p).draw(cv, cam)
            typed = ''.join(ch for ch, st2 in zip('恋したいの', [S10[6][1], S10[7][1], S10[8][1], S10[9][1], S10[10][1]]) if t >= st2)
            cur = '|' if int(t * 3) % 2 == 0 else ' '
            Layer(magnifier_tex(), x=x - w / 2 + 56, y=y - 40, z=z - 2, s=p).draw(cv, cam)
            Layer(text_tex(typed + cur, 'gothic', 26, (110, 140, 220), pad=2), x=x - w / 2 + 76, y=y - 40, z=z - 2, ax=0, s=p).draw(cv, cam)
            for r_ in range(3):
                Layer(Tex.solid(w - 120, 10, (230, 236, 250)), x=x, y=y + 30 + r_ * 36, z=z - 1, s=p).draw(cv, cam)
        elif kind == 'folders':
            for r_ in range(2):
                for c_ in range(3):
                    Layer(folder_tex(), x=x - 110 + c_ * 110, y=y - 20 + r_ * 80, z=z - 1, s=p).draw(cv, cam)
        elif kind == 'label':
            Layer(text_tex('LUV IT BABY', 'inter', 30, (110, 140, 220), pad=2), x=x, y=y + 10, z=z - 1, s=p).draw(cv, cam)
        elif kind == 'dialog':
            Layer(text_tex('ARE YOU SURE?', 'interb', 26, (110, 140, 220), pad=2), x=x, y=y - 20, z=z - 1, s=p).draw(cv, cam)
            yes_hot = t >= S10[10][1]
            Layer(rrect_tex(90, 36, 6, HOT if yes_hot else WHITE, (150, 170, 230), 2), x=x - 60, y=y + 50, z=z - 1, s=p * (1 + 0.15 * pop(t, S10[10][1], 0.25) * (1 - clamp((t - S10[10][1] - 0.2) / 0.3)))).draw(cv, cam)
            Layer(text_tex('YES', 'interb', 20, WHITE if yes_hot else (110, 140, 220), pad=2), x=x - 60, y=y + 50, z=z - 2, s=p).draw(cv, cam)
            Layer(rrect_tex(90, 36, 6, WHITE, (150, 170, 230), 2), x=x + 60, y=y + 50, z=z - 1, s=p).draw(cv, cam)
            Layer(text_tex('NO', 'interb', 20, (110, 140, 220), pad=2), x=x + 60, y=y + 50, z=z - 2, s=p).draw(cv, cam)
    # cursor glides to YES and clicks on the final "の"
    tn = S10[10][1]
    if t > 34.4:
        cx = kf(t, [(34.4, 200), (tn - 0.05, 505, io_cubic)])
        cy = kf(t, [(34.4, 420), (tn - 0.05, 285, io_cubic)])
        cs_ = 1 - 0.2 * pop(t, tn, 0.12) * (1 - clamp((t - tn - 0.1) / 0.2))
        Layer(cursor_tex(), x=cx, y=cy, z=-200, ax=0.1, ay=0.05, s=cs_).draw(cv, cam)
        for k in range(6):
            sparkle(cv, cam, 500 + 90 * math.cos(k), 280 + 90 * math.sin(k), -210, t, tn + 0.04 * k, 50, (255, 170, 210), 0.7)
    fade = clamp((t - 35.92) / 0.24)
    if fade > 0:
        fill_rect(cv, 0, 0, W, H, (250, 251, 255), fade * 0.85)
    return cv, dict()


SHOTS = [
    (0.00, 2.40, s01_wakatteru, 1), (2.40, 5.42, s02_saikin, 2), (5.42, 8.40, s03_yuuki, 1), (8.40, 12.05, s04_suki, 1),
    (12.05, 13.78, s05_luvit, 2), (13.78, 15.50, s06_baby, 1), (15.50, 16.60, s07_sabishii, 1), (16.60, 18.58, s08_rabbit, 1),
    (18.58, 19.78, s09_doushiyou, 2), (19.78, 20.45, s10_dakishi, 2), (20.45, 24.38, s11_kizutsuki, 1), (24.38, 25.56, s12_explode, 2),
    (25.56, 27.85, s13_frames, 1), (27.85, 29.25, s14_kimitonara, 2), (29.25, 30.20, s15_checker, 1), (30.20, 32.70, s16_circle, 1),
    (32.70, 36.17, s17_desktop, 1),
]


def render(t):
    for t0, t1, fn, mb in SHOTS:
        if t0 <= t < t1 or (fn is s17_desktop and t >= t0):
            break
    if mb > 1:  # 180-degree shutter: average sub-frames
        acc = None
        post = None
        for k in range(mb):
            tt = min(max(t + (k / (mb - 1) - 0.5) * 0.5 / FPS, t0), t1 - 1e-4)
            c, post = fn(tt)
            acc = c.px if acc is None else acc + c.px
        c.px = acc / mb
    else:
        c, post = fn(t)
    return finish(c, t, **post)


if __name__ == '__main__':
    if sys.argv[1] == 'still':
        t = float(sys.argv[2])
        Image.fromarray(render(t)).save(sys.argv[3])
    elif sys.argv[1] == 'frames':
        a, b, out = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
        os.makedirs(out, exist_ok=True)
        for f in range(a, b):
            Image.fromarray(render(f / FPS)).save(os.path.join(out, f'{f:05d}.png'), compress_level=1)
            if f % 30 == 0:
                print('frame', f, flush=True)
