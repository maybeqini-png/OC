"""T1 compositor: S01 (R01 + white-model Luo Tianyi + clear umbrella + rain) cut to S02 grey model, 1920x1080, 24 fps.
python3 t1_comp.py OUT.mp4 [--cut 115] [--norain] [--audio song.mp3] [--frames a-b] [--png DIR] [--size 1920x1080] [--noburn]
Everything is composited at R01's native 1536x864 and the whole frame is upscaled once (Lanczos) to the output size.
Layer order (back to front), as briefed:
  1 R01  2 back canopy half  3 mid/far rain (behind her)  4 reflection (mirror-camera render, strength k from R01 posts)
  5 contact sky-occlusion shadow  (ground ripples drawn here: they lie on the road, so her shoes must cover them)
  6 her (tone mapped to R01's white/dark/saturation, 7.7 m air, 1 px light wrap, darker under the canopy, dark lines)
  7 shaft + J handle (rendered with her, depth-correct with the hand)  8 front canopy half (film, Fresnel edge, rim, ribs, drops)
  9 near rain + drips  10 (ripples, see 5)  11 static grain over the whole frame (same pattern every frame).
No blur, glow or rain is used to hide anything; the only resampling is the final 1536->1920 upscale.
"""
import sys, os, json, math, subprocess, numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import exr
from plate import project, P, F, CX, CY, CAM, FWD, RIGHT, UP
from PIL import Image, ImageDraw, ImageFont
ROOT = os.path.dirname(HERE); LAYERS = os.path.join(ROOT, 'layers')
args = sys.argv; opt = lambda k, d=None: args[args.index(k) + 1] if k in args else d
OUT = args[1]; TM = json.load(open(os.path.join(HERE, 'timing.json'))); ST = json.load(open(os.path.join(HERE, 'states.json')))['states']
MEAS = json.load(open(os.path.join(ROOT, 'checks', 'r01_measure.json')))
FPS = TM['fps']; NF = TM['frames']; CUT = int(opt('--cut', TM['cut_first_s02_frame'])); RAIN = '--norain' not in args
OW, OH = [int(v) for v in opt('--size', '1920x1080').split('x')]
W, H = 1536, 864
def to_srgb(x): x = np.clip(x, 0, 1); return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)
R01 = cv2.imread(os.path.join(ROOT, '..', 'S01_layout', '01_plate_analysis', 'approved_rain_street_bg.png'))[:, :, ::-1].astype(np.float32) / 255
WHITE = np.array(MEAS['plate_white_p99_srgb']) * 1.04; DARK = np.array(MEAS['plate_dark_p1_srgb']) * 0.80
AIR = np.array(MEAS['air_srgb_sky_mean']); KREF = MEAS['reflection_k_median']; SATP = MEAS['plate_sat_p95_band']
FOG = 1 - math.exp(-7.74 / 85.0)       # ~8.7% air at her 7.74 m (judgement; checked by the contrast/saturation report)
U = P['umbrella']; CH = P['character']; ORG = np.array(CH['feet_XY'] + [0.0])

# ------------------------------------------------------------------ timing
def t_of(n): return (n - 1) / FPS
BEAT = 60.0 / TM['bpm']; B0 = TM['bar1_downbeat_s']
def state_at(n):
    t0 = int(round(TM['tilt_anchor_s'] * FPS)) + 1     # first frame of the first tilt drawing
    seq = []; f = t0 - sum(d for _, d in TM['blink_drawings'])
    for s, d in TM['blink_drawings']: seq.append((f, s)); f += d
    f = t0
    for s, d in TM['tilt_drawings']: seq.append((f, s)); f += d
    cur = 'A_open'
    for f0, s in seq:
        if n >= f0: cur = s
    if t0 - sum(d for _, d in TM['blink_drawings']) <= n < t0: pass
    return cur

# ------------------------------------------------------------------ umbrella geometry (same formulas as search_umbrella5 / t1_scene)
def rotm(axis, ang):
    axis = axis / np.linalg.norm(axis); K = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    return np.eye(3) + math.sin(ang) * K + (1 - math.cos(ang)) * K @ K
def umb_geom(s):
    st = ST[s]; g = ORG + np.array(st['grip_local']); apt = ORG + np.array(st['apex_local'])
    a = rotm(np.array([1.0, 0, 0]), -math.radians(st['tilt_deg'])) @ (apt - g); a /= np.linalg.norm(a); apex = g + a * U['grip_to_apex']
    t = np.cross(a, [0, 0, 1.0]); t /= np.linalg.norm(t); b = np.cross(a, t); roll = math.radians(st['roll_deg'])
    tips = [apex + U['rib_radius'] * (math.cos(th + roll) * t + math.sin(th + roll) * b) - U['canopy_depth'] * a for th in [2 * math.pi * (k + .5) / 8 for k in range(8)]]
    return {'apex': apex, 'axis': a, 'tips': np.array(tips), 'grip': g}
GEO = {s: umb_geom(s) for s in ST}
def under_canopy(p, geo, margin=0.0):
    """True where the world point p (N,3) is sheltered: inside the canopy radius and below the canopy surface."""
    rel = p - geo['apex']; along = rel @ geo['axis']; rad = np.linalg.norm(rel - np.outer(along, geo['axis']), axis=1)
    zc = -U['canopy_depth'] * np.clip(rad / U['rib_radius'], 0, 1) ** 1.7
    return (rad < U['rib_radius'] + margin) & (along < zc + 0.005)

# ------------------------------------------------------------------ per-state layers, processed once
def read_png(p):
    im = cv2.imread(p, cv2.IMREAD_UNCHANGED).astype(np.float32) / 65535.0
    return im[..., [2, 1, 0]], im[..., 3]
def tone(col, mask, sat_scale=None):
    c = DARK + (WHITE - DARK) * col
    lum = c.mean(-1, keepdims=True)
    if sat_scale is None:
        hsv = cv2.cvtColor((np.clip(c, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2HSV)[..., 1][mask > 0.9] / 255.0
        p95 = np.percentile(hsv, 95) if hsv.size else 1; sat_scale = min(1.0, 1.15 * SATP / max(p95, 1e-3))
    c = lum + (c - lum) * sat_scale
    c = c * (1 - FOG) + AIR * FOG
    return c, sat_scale
K3 = np.ones((3, 3), np.uint8)
def process_char(rgba, idx, z, umbrella=True, sat_scale=None):
    h_, w_ = rgba.shape[:2]; sc_ = w_ / W                      # layers may be rendered at R01's effective resolution
    a = rgba[..., 3]; col = to_srgb(rgba[..., :3] / np.maximum(a, 1e-6)[..., None])
    col, ss = tone(col, a, sat_scale)
    if umbrella:  # under the canopy: world height of each pixel from depth; above the shoulders 7% darker, soft ramp
        v = np.arange(h_, dtype=np.float32)[:, None]; zz = np.where(a > 0.01, z, 0)
        h = CAM[2] - (v - CY * sc_) * zz / (F * sc_); d = 1 - 0.07 * np.clip((h - 1.12) / 0.22, 0, 1)
        col = col * d[..., None]
    solid = (a > 0.5).astype(np.uint8)
    ide = np.where(a > 0.5, np.rint(idx), 0).astype(np.int32)
    edge = np.zeros((h_, w_), bool)
    for dy, dx in ((1, 0), (0, 1)):
        nb = np.roll(np.roll(ide, dy, 0), dx, 1); zb = np.roll(np.roll(z, dy, 0), dx, 1)
        e = (ide != nb) & (ide > 0) & (nb > 0) | ((np.abs(z - zb) > 0.05) & (ide > 0) & (nb > 0))
        edge |= e
    sil = (solid > 0) & (cv2.erode(solid, K3) == 0)
    line = (edge | sil).astype(np.float32) * 0.78
    lc = col * 0.42 + np.array([0.13, 0.12, 0.20]) * 0.58          # dark line, picks up the local colour
    col = col * (1 - line[..., None]) + lc * line[..., None]
    wrap = (sil & (a > 0.2)).astype(np.float32) * 0.35               # 1 px light wrap from the plate behind her
    return col, a, wrap, ss, (solid > 0)
def umb_outline(c, a):
    """Canopy layer in the plate's light (no white-point multiply: the vinyl reflects the sky) plus a thin cool-grey outline
    on the film's silhouette so the clear umbrella reads against the light wall, as clear umbrellas are drawn in TV anime."""
    m = (a > 0.12).astype(np.uint8); edge = ((m > 0) & (cv2.erode(m, K3) == 0)).astype(np.float32) * 0.55
    lc = np.array([0.42, 0.47, 0.54]); c = c * (1 - edge[..., None]) + lc * edge[..., None]; a = np.maximum(a, edge)
    return c * 0.97, a
def up(c, a=None):
    """Layer at R01's effective resolution -> R01's pixel grid (Lanczos, premultiplied), like the plate's own upscale."""
    if c.shape[1] == W: return (c, a) if a is not None else c
    if a is None: return np.clip(cv2.resize(c, (W, H), interpolation=cv2.INTER_LANCZOS4), 0, 1)
    pa = np.clip(cv2.resize(a, (W, H), interpolation=cv2.INTER_LANCZOS4), 0, 1); pc = cv2.resize(c * a[..., None], (W, H), interpolation=cv2.INTER_LANCZOS4)
    return np.clip(pc / np.maximum(pa, 1e-4)[..., None], 0, 1), pa
# Resolve match: R01's edges rise 10-90% over 3.28 px (sub-pixel, measure_r01.py); her raw render rises over ~1.8 px.
# One Gaussian of sigma 1.0 px on her finished layers (premultiplied) brings her to the plate's resolve. This is the
# only softening in the comp; nothing else is blurred (no depth of field, no glow, no rain veil).
SIGMA = float(opt('--resolve-sigma', 1.0))
def resolve(c, a=None):
    if SIGMA <= 0: return (c, a) if a is not None else c
    g = lambda x: cv2.GaussianBlur(x, (0, 0), SIGMA)
    if a is None: return g(c)
    pa = g(a); return np.clip(g(c * a[..., None]) / np.maximum(pa, 1e-4)[..., None], 0, 1), pa
LAYER = {}
def load_state(s):
    d = os.path.join(LAYERS, s); rgba, idx, z = exr.passes(os.path.join(d, 'char.exr'))
    col, a, wrap, ss, solid = process_char(rgba, idx, z)
    col, a = up(col, a); wrap = up(wrap); solid = up(solid.astype(np.float32)) > 0.5
    col = col * (1 - wrap[..., None]) + GLOW_SRC * wrap[..., None]; wrap = np.zeros_like(wrap)   # wrap before the resolve match
    col, a = resolve(col, a)
    ub = resolve(*up(*umb_outline(*read_png(os.path.join(d, 'ub.png'))))); uf = resolve(*up(*umb_outline(*read_png(os.path.join(d, 'uf.png')))))
    mr, ma = read_png(os.path.join(d, 'mirror_raw.png')); mr, ma = np.flipud(mr), np.flipud(ma)
    mr, _ = tone(mr, ma, ss); mr, ma = resolve(*up(mr, ma))
    sh = up(read_png(os.path.join(d, 'shadow.png'))[1])
    pts = json.load(open(os.path.join(d, 'points.json')))
    hp, _ = project(np.concatenate([np.array(pts[k]) for k in ('face', 'eyes', 'hair', 'loops', 'headset', 'head')]))
    headm = np.zeros((H, W), np.uint8); cv2.fillPoly(headm, [cv2.convexHull(hp.astype(np.float32)).astype(np.int32)], 1)
    LAYER[s] = dict(col=col, a=a, wrap=wrap, ub=ub, uf=uf, mr=mr, ma=ma, sh=sh, head=cv2.dilate(headm, np.ones((7, 7), np.uint8)) > 0, solid=solid, sat=ss)
# reflection: the plate pixel her reflection covers shows the reflected wall/hedge behind her; that pixel's direct view is
# R01 at row 2*CY + 2*1.05*F/z - v (z = her depth). out = road + k * alpha * (her_reflected - that direct background).
ZH = float(project(ORG)[1][0]); VMAP = (2 * CY + 2 * CAM[2] * F / ZH - np.arange(H)).astype(int)
BDIR = R01[np.clip(VMAP, 0, H - 1)]
GLOW_SRC = R01.copy()  # light wrap source = the plate itself (no blur)

# ------------------------------------------------------------------ rain, ripples, drips (world space, deterministic)
RNG = np.random.default_rng(20261128)
def make_drops(n, z0, z1, seed):
    r = np.random.default_rng(seed); u = r.uniform(-60, W + 60, n); zz = r.uniform(z0, z1, n)
    top = CAM[2] + (CY + 40) * zz / F; h0 = r.uniform(-0.3, top + 0.3)
    base = CAM + zz[:, None] * (FWD + np.outer((u - CX) / F, RIGHT))
    return dict(base=base, h0=h0, top=top + 0.3, z=zz)
VFALL = 5.0; STREAK = VFALL / 24.0                                   # 5 m/s light rain, 360-degree shutter
DROPS = {'far': make_drops(2600, 9.0, 30.0, 1), 'mid': make_drops(500, 7.9, 9.0, 2), 'near': make_drops(110, 1.6, 7.6, 3)}
RSTYLE = {'far': (0.06, 1), 'mid': (0.14, 1), 'near': (0.22, 2)}
RCOL = np.array([0.86, 0.90, 0.95])
def rain_layer(name, t, geo, head=None):
    d = DROPS[name]; span = d['top'] + 0.3
    h = (d['h0'] - VFALL * t) % span - 0.3
    p_bot = d['base'].copy(); p_bot[:, 2] = h; p_top = p_bot.copy(); p_top[:, 2] = h + STREAK
    ok = (h + STREAK > 0)
    if geo is not None:
        ok &= ~under_canopy(p_bot, geo) | ~under_canopy(p_top, geo)
        lowcut = under_canopy(p_bot, geo); p_bot[lowcut, 2] = p_top[lowcut, 2] - 0.02   # stops on the canopy
    p_bot[:, 2] = np.maximum(p_bot[:, 2], 0)
    a2, _ = project(p_bot); b2, _ = project(p_top)
    canvas = np.zeros((H, W), np.uint8); alpha, wid = RSTYLE[name]
    for i in np.where(ok)[0]:
        x0, y0 = a2[i]; x1, y1 = b2[i]
        if head is not None:
            ys = np.linspace(y0, y1, 6).astype(int); xs = np.linspace(x0, x1, 6).astype(int)
            inb = (ys >= 0) & (ys < H) & (xs >= 0) & (xs < W)
            if head[ys[inb], xs[inb]].any(): continue                    # never across her face/head
        cv2.line(canvas, (int(x0 * 4), int(y0 * 4)), (int(x1 * 4), int(y1 * 4)), 255, wid, cv2.LINE_AA, 2)
    return canvas.astype(np.float32) / 255 * alpha
def ripple_draw(canvas, centre, r, alpha, thick=1):
    th = np.linspace(0, 2 * np.pi, 40); pts = centre + np.stack([r * np.cos(th), r * np.sin(th), np.zeros_like(th)], 1)
    p, _ = project(pts); cv2.polylines(canvas, [np.int32(p * 4)], True, float(alpha), thick, cv2.LINE_AA, 2)
RIP = []
r2 = np.random.default_rng(7)
for k in range(int(NF / FPS * 70)):
    RIP.append((r2.uniform(0, NF / FPS), np.array([r2.uniform(-3, 13), r2.uniform(0.6, 11.5), 0.0])))
def drips():
    out = []
    for j, bi in enumerate(TM['drip_land_beats']):
        tl = B0 + bi * BEAT; out.append((tl, [1, 0, 7, 6][j % 4]))
    return out
DRIPS = drips()
def fx_layers(n, s):
    """near rain + drips (over her), ripples (on the road), mid/far rain (behind her) for S01 frame n in state s."""
    t = t_of(n); geo = GEO[s]; L = LAYER[s]
    far = rain_layer('far', t, None) + rain_layer('mid', t, geo); near = rain_layer('near', t, geo, L['head'])
    rip = np.zeros((H, W), np.float32)
    for t0, c in RIP:
        age = t - t0
        if 0 <= age < 0.45 and not under_canopy(c[None] + [0, 0, 0.01], geo, 0.02)[0] and True:
            ripple_draw(rip, c, 0.02 + 0.24 * age, 0.30 * (1 - age / 0.45))
    drip = np.zeros((H, W), np.float32)
    for tl, k in DRIPS:
        g0 = GEO[state_at(int(round((tl - 0.6) * FPS)) + 1)]; tip = g0['tips'][k]
        tf = math.sqrt(2 * max(tip[2], 0.1) / 9.81); td = tl - tf
        if td - 0.35 <= t < td:                                            # bead swelling on the rib tip
            p, _ = project(tip[None] - [0, 0, 0.008]); cv2.circle(drip, (int(p[0, 0] * 4), int(p[0, 1] * 4)), int(4 * (1 + 1.5 * (t - td + 0.35) / 0.35)), 0.55, -1, cv2.LINE_AA, 2)
        elif td <= t < tl:                                                 # falling, streaked by the shutter
            z1 = tip[2] - 0.5 * 9.81 * (t - td) ** 2; z0 = max(tip[2] - 0.5 * 9.81 * (t + 1 / 24 - td) ** 2, 0)
            p, _ = project(np.array([[tip[0], tip[1], z1], [tip[0], tip[1], z0]]))
            cv2.line(drip, tuple(np.int32(p[0] * 4)), tuple(np.int32(p[1] * 4)), 0.6, 2, cv2.LINE_AA, 2)
        if tl <= t < tl + 0.6:                                             # landing ring at the beat
            age = t - tl; ripple_draw(rip, np.array([tip[0], tip[1], 0.0]), 0.03 + 0.35 * age, 0.55 * (1 - age / 0.6), 1)
    return far, near, rip, drip

# ------------------------------------------------------------------ S02
S02B = cv2.imread(os.path.join(LAYERS, 'S02', 's02_beauty.png'))[:, :, ::-1].astype(np.float32) / 255
def s02_frame(n):
    o = S02B.copy(); t = t_of(n) - t_of(CUT) - TM['s02_leaf_start_after_cut_s']; dur = TM['s02_leaf_duration_s']
    if 0 <= t < dur:   # one ginkgo leaf crosses in front of her (4.5 m from camera, ~3 m in front of her), over her body on screen
        from plate import ray
        q = t / dur; u = 520 - 300 * q + 18 * math.sin(q * 8); v = 330 + 300 * q ** 1.3
        c = CAM + ray(u, v) * 4.5 / float(ray(u, v) @ FWD)
        ang = q * 7.0; w = 0.032 * abs(math.cos(ang)) + 0.006
        shape = np.array([[0, 0, 0], [-w, 0, 0.045], [-0.6 * w, 0, 0.065], [0, 0, 0.058], [0.6 * w, 0, 0.065], [w, 0, 0.045]]) @ rotm(np.array([0, 1.0, 0]), q * 3).T + c
        p, _ = project(shape); m = np.zeros((H, W), np.uint8); cv2.fillPoly(m, [np.int32(p * 4)], 255, cv2.LINE_AA, 2)
        a = m.astype(np.float32)[..., None] / 255; o = o * (1 - a) + np.array([0.86, 0.74, 0.36]) * a
    return o

# ------------------------------------------------------------------ assemble
def over(b, c, a): return b * (1 - a[..., None]) + c * a[..., None]
def s01_frame(n):
    s = state_at(n); L = LAYER[s]; o = R01.copy()
    if RAIN: far, near, rip, drip = fx_layers(n, s)
    o = over(o, L['ub'][0], L['ub'][1])                                              # 2
    if RAIN: o = over(o, np.broadcast_to(RCOL, o.shape), far)                               # 3
    o = o + (KREF * L['ma'])[..., None] * (L['mr'] - BDIR)                                   # 4
    o = o * (1 - (0.55 * L['sh'])[..., None] * (1 - np.array([0.80, 0.86, 0.95])))           # 5 (bluish sky-occlusion)
    if RAIN: o = over(o, np.broadcast_to(np.array([0.80, 0.85, 0.90]), o.shape), rip)        # ripples on the road
    col = L['col'] * (1 - L['wrap'][..., None]) + GLOW_SRC * L['wrap'][..., None]
    o = over(o, col, L['a'])                                                                  # 6 + 7
    o = over(o, L['uf'][0], L['uf'][1])                                              # 8
    if RAIN: o = over(o, np.broadcast_to(RCOL, o.shape), near); o = over(o, np.broadcast_to(np.array([0.92, 0.95, 0.98]), o.shape), drip)  # 9
    return o
GRAIN = np.random.default_rng(99).normal(0, 0.010, (OH, OW, 1)).astype(np.float32)          # 11: static, whole frame
FONT = ImageFont.truetype('/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc', max(12, OH // 45)); FS = ImageFont.truetype('/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc', max(10, OH // 60))
def burn(img, n):
    t = t_of(n); pil = Image.fromarray(img); d = ImageDraw.Draw(pil); s = OH / 1080
    bb = (t - B0) / BEAT; bar = int(math.floor(bb / 4)) + 1; beat = int(math.floor(bb)) % 4 + 1
    on_beat = abs(bb - round(bb)) * BEAT < 0.5 / FPS
    lines = [f'F{n:04d}  {t:6.3f} s   {"S01" if n < CUT else "S02"}   cut@F{CUT:04d}', f'小节 {bar}.{beat}（前测 103.4 BPM，未复测）' + ('  ●拍' if on_beat else '')]
    for name, tt in TM['lrc']:
        if 0 <= t - tt < 0.75: lines.append(f'LRC「{name}」{tt:.3f}（歌词时间戳，非实测起唱）')
    if TM['measured_vocal_onsets']:
        for name, tt in TM['measured_vocal_onsets']:
            if 0 <= t - tt < 0.75: lines.append(f'实测起唱「{name}」{tt:.3f}')
    else: lines.append('实测起唱：待 MP3（本版无音频）')
    d.rectangle([0, 0, int(640 * s), int((14 + 30 * len(lines)) * s)], fill=(0, 0, 0))
    for i, l in enumerate(lines): d.text((int(10 * s), int((6 + 30 * i) * s)), l, font=FONT, fill=(255, 255, 255) if i else (255, 230, 120))
    if n < CUT:
        d.rectangle([OW - int(150 * s), OH - int(44 * s), OW, OH], fill=(0, 0, 0)); d.text((OW - int(140 * s), OH - int(40 * s)), '占位 白模', font=FONT, fill=(255, 200, 80))
    x = int(OW * (n - 1) / (NF - 1)); d.rectangle([0, OH - int(6 * s), OW, OH], fill=(40, 40, 40)); d.rectangle([0, OH - int(6 * s), x, OH], fill=(255, 200, 80))
    for k in range(-3, 20):
        tb = B0 + k * BEAT
        if 0 <= tb <= NF / FPS: xb = int(OW * tb / ((NF - 1) / FPS)); d.rectangle([xb, OH - int((14 if k % 4 == 0 else 9) * s), xb + 1, OH - int(6 * s)], fill=(255, 255, 255))
    return np.asarray(pil)
def finish(o, n, burn_in=True):
    o = cv2.resize(np.clip(o, 0, 1), (OW, OH), interpolation=cv2.INTER_LANCZOS4)
    o = np.clip(o + GRAIN, 0, 1); img = (o * 255 + 0.5).astype(np.uint8)
    return burn(img, n) if burn_in else img
def frame(n): return s01_frame(n) if n < CUT else s02_frame(n)

if __name__ == '__main__':
    for s in ST: load_state(s)
    rng = opt('--frames'); a, b = (int(v) for v in rng.split('-')) if rng else (1, NF)
    png = opt('--png'); burn_in = '--noburn' not in args
    if png: os.makedirs(png, exist_ok=True)
    cmd = None
    if OUT != '-':
        cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{OW}x{OH}', '-r', str(FPS), '-i', '-']
        if opt('--audio'): cmd += ['-i', opt('--audio'), '-map', '0:v', '-map', '1:a', '-c:a', 'aac', '-b:a', '192k', '-shortest']
        cmd += ['-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'medium', OUT]
        ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for n in range(a, b + 1):
        img = finish(frame(n), n, burn_in)
        if png: cv2.imwrite(os.path.join(png, f'F{n:04d}.png'), img[:, :, ::-1])
        if cmd: ff.stdin.write(img.tobytes())
    if cmd: ff.stdin.close(); ff.wait()
    print('done', OUT, 'cut', CUT, 'rain', RAIN, 'sat_scale', {s: round(LAYER[s]['sat'], 3) for s in LAYER})
