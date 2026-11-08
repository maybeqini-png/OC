"""Face variant patches on the ORIGINAL hero plate (owner's drawing, upscale only).

Variant pixels (NAI V5 img2img outputs in art/gen/face) are used only inside tight feature regions:
  eyes  : hull of the original upper lash + iris (+ small margin), minus the original brows and hair strands,
          which are always copied back from the owner's drawing, so nothing above the lids moves on a blink.
  mouth : small ellipse around the smile.
Each patch is aligned (best integer shift) and colour-matched on a ring around its region.
"""
import json
import math
import numpy as np
import cv2
from PIL import Image, ImageDraw

G = '/home/user/OC/luvitbaby/art/gen/face'
F = '/home/user/OC/luvitbaby/art/final'
X0, Y0 = 1040, 300  # variants are 1024x1024 crops of the 2x plate at this offset
ANG = -31.4
plate = np.asarray(Image.open(f'{F}/hero_plate.png').convert('RGB')).astype(np.float32)
crop = plate[Y0:Y0 + 1024, X0:X0 + 1024].copy()
cu8 = crop.astype(np.uint8)
r, g, b = crop[..., 0], crop[..., 1], crop[..., 2]
L = 0.3 * r + 0.59 * g + 0.11 * b
EYES = {'L': (312, 580), 'R': (770, 300)}
MOUTH = (656, 652)


def comp_near(mask, c, maxd=170, min_area=150):
    n, lab, st, cen = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    keep = np.zeros(mask.shape, bool)
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] > min_area and np.hypot(*(cen[i] - np.array(c))) < maxd:
            keep |= lab == i
    return keep


lash_all = (L < 150) & (r > b + 20) & (b < 135)  # dark-brown lash (+ antialiased wing tips); pink brows have b > 135
iris_all = (b > r + 30) & (L > 120) & (L < 232)
hair_all = (b > r + 45) & (L < 175)  # saturated dark blue = hair strands
brow_all = (r > b + 12) & (L > 140) & (L < 236) & (r > 180)  # thin pink/red brow + lid crease lines
eye_region = {}
for k, c in EYES.items():
    lash = comp_near(lash_all, c) | comp_near(lash_all & ~hair_all, c, 240, 25)  # + detached wing tips
    iris = comp_near(iris_all & ~hair_all, c, 140)
    pts = np.column_stack(np.where(lash | iris))[:, ::-1].astype(np.int32)
    hull = np.zeros(L.shape, np.uint8)
    cv2.fillConvexPoly(hull, cv2.convexHull(pts), 1)
    hull = cv2.dilate(hull, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (29, 29)))
    eye_region[k] = (hull > 0, lash, iris)
# original pixels that must never change on a blink: hair strands and brows/crease lines outside the lash itself
core = np.zeros(L.shape, np.uint8)
for k, c in EYES.items():
    lash, iris = eye_region[k][1], eye_region[k][2]
    pts = np.column_stack(np.where(lash | iris))[:, ::-1].astype(np.int32)
    cv2.fillConvexPoly(core, cv2.convexHull(pts), 1)
feat_d = cv2.dilate(core, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (19, 19))) > 0  # whole eye (incl. dark iris rim)
protect = (hair_all | brow_all) & ~feat_d
protect = cv2.dilate(protect.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(np.float32)
protect = cv2.GaussianBlur(protect, (0, 0), 0.8)


def region(key):
    m = np.zeros(L.shape, np.float32)
    if key.startswith('mouth'):
        cv2.ellipse(m, MOUTH, (100, 60), ANG, 0, 360, 1.0, -1)
        return cv2.GaussianBlur(m, (0, 0), 8)
    eyes = ['R'] if key == 'eyes_wink' else ['L', 'R']
    for k in eyes:
        m[eye_region[k][0]] = 1.0
    m = cv2.GaussianBlur(m, (0, 0), 6)
    return m * (1 - protect)


def clean_closed(v, key):
    """remove stray dark lash fragments (e.g. the old outer-corner flick) not connected to the main closed-lid stroke"""
    if key not in ('eyes_closed', 'eyes_wink'):
        return v
    vr, vg, vb = v[..., 0], v[..., 1], v[..., 2]
    vl = 0.3 * vr + 0.59 * vg + 0.11 * vb
    dark = (vl < 135) & (vr > vb + 6)
    out = v.copy()
    for k, c in EYES.items():
        reg = eye_region[k][0]
        n, lab, st, _ = cv2.connectedComponentsWithStats((dark & reg).astype(np.uint8))
        if n < 2:
            continue
        main = 1 + np.argmax(st[1:, cv2.CC_STAT_AREA])
        stray = (lab > 0) & (lab != main)
        if k == 'R':  # redraw this lid as one smooth tapered stroke (the generated tail was a broken vertical flick)
            stroke = lab == main
            col = np.median(out[stroke], 0)
            cols = np.where(stroke.any(0))[0]
            lowy = np.array([np.where(stroke[:, cc])[0].max() for cc in cols], float)
            topy = np.array([np.where(stroke[:, cc])[0].min() for cc in cols], float)
            n_body = int(len(cols) * 0.72)
            th0 = float(np.median((lowy - topy)[:n_body])) + 1
            cfit = np.polyfit(cols[:n_body], ((lowy + topy) / 2)[:n_body], 2)
            m8 = cv2.dilate(((lab > 0)).astype(np.uint8) * 255, np.ones((7, 7), np.uint8))
            out = cv2.inpaint(out.astype(np.uint8), m8, 6, cv2.INPAINT_TELEA).astype(np.float32)
            xa, xb = float(cols[0]), float(cols[n_body - 1]) + (cols[-1] - cols[n_body - 1]) * 0.45
            xs_ = np.linspace(xa, xb, 80)
            ys_ = np.polyval(cfit, xs_)
            # short outer flick: continue along the tangent, turned 22 deg upward, tapering out
            dy = np.polyval(np.polyder(cfit), xb); ang = math.atan2(dy, 1.0) - math.radians(22)
            fl = (xb - xa) * 0.13
            fx = xb + np.linspace(0, fl, 14)[1:] * math.cos(ang); fy = ys_[-1] + np.linspace(0, fl, 14)[1:] * math.sin(ang)
            px = np.r_[xs_, fx]; py = np.r_[ys_, fy]
            u = np.linspace(0, 1, len(px))
            w = th0 * np.clip(np.minimum(u / 0.18, 1.0), 0.25, 1) * np.where(u > 0.86, np.clip((1 - u) / 0.14, 0.1, 1), 1.0) * (0.85 + 0.25 * u)
            nx = -np.gradient(py); ny = np.gradient(px); nn = np.hypot(nx, ny) + 1e-6; nx /= nn; ny /= nn
            S = 4
            poly = [(float((x + a * hw / 2) * S), float((y + bb * hw / 2) * S)) for x, y, a, bb, hw in zip(px, py, nx, ny, w)]
            poly += [(float((x - a * hw / 2) * S), float((y - bb * hw / 2) * S)) for x, y, a, bb, hw in zip(px[::-1], py[::-1], nx[::-1], ny[::-1], w[::-1])]
            x0_, y0_ = int(px.min() - 20), int(py.min() - 20); x1_, y1_ = int(px.max() + 20), int(py.max() + 20)
            lay = Image.new('L', ((x1_ - x0_) * S, (y1_ - y0_) * S), 0)
            ImageDraw.Draw(lay).polygon([(a - x0_ * S, bb - y0_ * S) for a, bb in poly], fill=255)
            al = np.asarray(lay.resize((x1_ - x0_, y1_ - y0_), Image.LANCZOS)).astype(np.float32)[..., None] / 255
            sub = out[y0_:y1_, x0_:x1_]
            out[y0_:y1_, x0_:x1_] = sub * (1 - al) + col * al
            stray[:] = False
        if stray.any():
            m8 = cv2.dilate(stray.astype(np.uint8) * 255, np.ones((5, 5), np.uint8))
            out = cv2.inpaint(out.astype(np.uint8), m8, 5, cv2.INPAINT_TELEA).astype(np.float32)
    return out


MOUTH_GAIN = 1.9
PICK = {'mouth_A': 'A2_i2i_s64002', 'mouth_E': 'E2_i2i_s64002', 'mouth_O': 'O2_i2i_s64002', 'mouth_U': 'O2_i2i_s64001',
        'eyes_closed': 'closed_i2i_s63001', 'eyes_half': 'half_i2i_s63001', 'eyes_wink': 'closed_i2i_s63001'}

if __name__ == '__main__':
    meta = json.load(open(f'{F}/hero_meta.json'))
    meta['patches'] = {}
    g1 = cv2.cvtColor(cu8, cv2.COLOR_RGB2GRAY).astype(np.float32)
    for key, src in PICK.items():
        v = np.asarray(Image.open(f'{G}/{src}.png').convert('RGB')).astype(np.float32)
        m = region(key)
        ring = (cv2.dilate((m > 0.02).astype(np.uint8), np.ones((61, 61), np.uint8)) > 0) & (m < 0.02) & ~hair_all
        g2 = cv2.cvtColor(v.astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
        best = (1e9, 0, 0)
        for dy in range(-3, 4):
            for dx in range(-3, 4):
                e = np.abs(np.roll(np.roll(g2, dy, 0), dx, 1) - g1)[ring].mean()
                best = min(best, (e, dx, dy))
        v = np.roll(np.roll(v, best[2], 0), best[1], 1)
        v = np.clip(v + (crop[ring] - v[ring]).mean(0), 0, 255)
        v = clean_closed(v, key)
        if key.startswith('mouth'):  # paint the inside like an anime mouth: deep rose on top, tongue pink below
            skin = np.median(crop[ring & (L > 200)], 0)
            vl = 0.3 * v[..., 0] + 0.59 * v[..., 1] + 0.11 * v[..., 2]
            outline = ((vl < np.dot(skin, [0.3, 0.59, 0.11]) - 45) & (m > 0.3)).astype(np.uint8)
            closed = cv2.morphologyEx(outline, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
            ff = closed.copy() * 255
            h_, w_ = ff.shape
            msk = np.zeros((h_ + 2, w_ + 2), np.uint8)
            cv2.floodFill(ff, msk, (0, 0), 128)
            dm = np.abs(v - skin).sum(2)
            blob = ((dm > 24) | (closed > 0)) & (m > 0.3)
            blob = cv2.morphologyEx(blob.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
            cnts, _ = cv2.findContours(blob, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            filled = np.zeros_like(blob)
            if cnts:
                cv2.drawContours(filled, [max(cnts, key=cv2.contourArea)], -1, 1, -1)
            inside = (((ff == 0) | (filled > 0)) & (m > 0.3) & ~outline.astype(bool))
            if inside.sum() > 30:
                yy, xx = np.nonzero(inside)
                # position along the face's "down" axis (perpendicular to the eye line)
                dn = np.array([math.sin(math.radians(-ANG)), math.cos(math.radians(-ANG))])
                proj = (xx - xx.mean()) * dn[0] + (yy - yy.mean()) * dn[1]
                u = (proj - proj.min()) / max(proj.max() - proj.min(), 1)
                top_c, tng_c = np.array([186, 84, 102], float), np.array([238, 150, 162], float)
                t_ = np.clip((u - 0.42) / 0.30, 0, 1)[:, None]
                col = top_c * (1 - t_) + tng_c * t_
                shade = np.clip(vl[yy, xx] / max(np.median(vl[yy, xx]), 1), 0.9, 1.04)[:, None]  # V5's shading, no pale rim
                a_ = cv2.GaussianBlur(inside.astype(np.float32), (0, 0), 0.7)[yy, xx][:, None]
                v[yy, xx] = v[yy, xx] * (1 - a_) + np.clip(col * shade, 0, 255) * a_
            # firm up the outline a little
            ol = cv2.GaussianBlur(outline.astype(np.float32), (0, 0), 0.6)[..., None]
            v = v * (1 - 0.5 * ol) + np.array([120, 46, 60], float) * 0.5 * ol
        ys, xs = np.where(m > 0.004)
        x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        rgba = np.dstack([v[y0:y1, x0:x1], m[y0:y1, x0:x1] * 255]).clip(0, 255).astype(np.uint8)
        fn = f'hero_{key}.png'
        Image.fromarray(rgba, 'RGBA').save(f'{F}/{fn}')
        meta['patches'][key] = {'file': fn, 'xy': [int(X0 + x0), int(Y0 + y0)], 'source': f'art/gen/face/{src}.png'}
        print(key, 'shift', best[1:], 'ring err %.1f' % best[0])
    json.dump(meta, open(f'{F}/hero_meta.json', 'w'), indent=1)
    # review sheet: every state on the plate, same crop
    P = Image.open(f'{F}/hero_plate.png').convert('RGBA')
    def state(keys):
        im = P.copy()
        for k in keys:
            p = meta['patches'][k]
            im.alpha_composite(Image.open(f'{F}/{p["file"]}'), tuple(p['xy']))
        return im.convert('RGB')
    box = (1100, 320, 2100, 1100)
    states = [[], ['eyes_half'], ['eyes_closed'], ['eyes_wink'], ['mouth_A'], ['mouth_E'], ['mouth_O'], ['mouth_U']]
    sh = Image.new('RGB', (1000 * 4, 780 * 2))
    for i, s in enumerate(states):
        sh.paste(state(s).crop(box), ((i % 4) * 1000, (i // 4) * 780))
    sh.resize((2000, 780)).save('/tmp/claude-0/-home-user/320fa1b1-03c2-5ed8-970d-8d7b93bf5caa/scratchpad/test/states_v2.jpg', quality=92)
    Image.fromarray(np.uint8(protect * 255)).save('/tmp/claude-0/-home-user/320fa1b1-03c2-5ed8-970d-8d7b93bf5caa/scratchpad/test/protect.png')
