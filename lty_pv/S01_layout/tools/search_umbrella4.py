"""Umbrella hold v5: a natural hold (hand at the chest in front of the body, elbow down, shaft near-vertical beside the right
cheek, canopy over the head) + 3D clearances + 2D no-merge with loops/eyes (mannequin) for a re-framed S01 camera."""
import json, sys, math, itertools, numpy as np, cv2
P = json.load(open('tools/params.json')); U = P['umbrella']; C = P['character']
pts0 = {k: np.array(v) for k, v in json.load(open(sys.argv[1])).items()}
org = np.array(C['feet_XY'] + [0.0]); yaw = math.radians(C['facing_yaw_deg'])
Rz = np.array([[math.cos(yaw), -math.sin(yaw), 0], [math.sin(yaw), math.cos(yaw), 0], [0, 0, 1]])
W_ = lambda l: org + Rz @ np.array(l, float)
R, D, L = U['rib_radius'], U['canopy_depth'], U['grip_to_apex']
def umb(grip, apt, roll):
    a = apt - grip; a /= np.linalg.norm(a); apex = grip + a * L
    t = np.cross(a, [0, 0, 1.0]); t /= np.linalg.norm(t); b = np.cross(a, t)
    P3 = lambda r, th, z: apex + np.outer(r * np.cos(th + roll), t) + np.outer(r * np.sin(th + roll), b) + np.outer(z, a)
    th = np.linspace(0, 2 * np.pi, 480, endpoint=False); g = 2 * np.pi / 8; d = (th % g) - g / 2
    re = R * math.cos(g / 2) / np.cos(d) - U['scallop'] * (1 - (np.abs(d) / (g / 2)) ** 2); rr = np.linspace(0, R, 80)
    ribs = np.concatenate([P3(rr, np.full(80, 2 * np.pi * (k + .5) / 8), -D * (rr / R) ** 1.7) for k in range(8)])
    st = []
    for k in range(8):
        thk = 2 * np.pi * (k + .5) / 8; e = P3(np.array([0.30]), np.array([thk]), np.array([-D * (0.30 / R) ** 1.7]))[0]; s0 = apex - a * U['runner_drop']
        st += [s0 + (e - s0) * q for q in np.linspace(0, 1, 40)]
    cr, ct = np.meshgrid(np.linspace(0.02, 1, 14) * R, np.linspace(0, 2 * np.pi, 48, endpoint=False))
    return {'rim': P3(re, th, -D * (re / R) ** 1.7), 'ribs': ribs, 'stretchers': np.array(st), 'canopy': P3(cr.ravel(), ct.ravel(), -D * (cr.ravel() / R) ** 1.7),
            'shaft': np.array([apex + a * 0.065 + (grip - apex - a * 0.065) * q for q in np.linspace(0, 1, 200)]), 'ferrule': (apex + a * 0.075)[None], 'apex': apex}
def mind(A_, B_): return float(np.min(np.linalg.norm(A_[:, None, :] - B_[None, :, :], axis=2)))
Wf, Hf = 1920, 1080
head = pts0['head'].mean(0); facing = math.atan2(-math.cos(yaw), math.sin(yaw)); az = facing - math.radians(20)
def camera(D_, th, h_cam=1.30, frac_x=0.30):
    Cc = np.array([head[0] + D_ * math.cos(az), head[1] + D_ * math.sin(az), h_cam]); base = math.atan2(head[1] - Cc[1], head[0] - Cc[0])
    fpx = 80 / 36 * Wf; best = None
    for dh in np.linspace(-0.3, 0.3, 601):
        hh = base + dh; f_ = np.array([math.cos(th) * math.cos(hh), math.cos(th) * math.sin(hh), math.sin(th)]); r_ = np.array([math.sin(hh), -math.cos(hh), 0])
        dd = head - Cc; u = Wf / 2 + fpx * (dd @ r_) / (dd @ f_); e = abs(u - frac_x * Wf)
        if best is None or e < best[0]: best = (e, hh)
    hh = best[1]; f_ = np.array([math.cos(th) * math.cos(hh), math.cos(th) * math.sin(hh), math.sin(th)]); r_ = np.array([math.sin(hh), -math.cos(hh), 0]); u_ = np.cross(r_, f_)
    def pr(p): d = p - Cc; z = d @ f_; return np.stack([Wf / 2 + fpx * (d @ r_) / z, Hf / 2 - fpx * (d @ u_) / z], 1), z
    return pr, Cc, hh
def hull(p):
    m = np.zeros((Hf, Wf), np.uint8); cv2.fillPoly(m, [cv2.convexHull(np.clip(p, -4000, 4000).astype(np.int32))], 1); return m > 0
FAIL = {}
res = []
for gx, gy, gz, lat, back, roll in itertools.product([-0.15, -0.12, -0.09], [-0.20, -0.16], [1.14, 1.18, 1.22], [-0.06, -0.03, 0.0], [0.04, 0.10, 0.16, 0.22], [0, 11.25, 22.5, 33.75]):
    grip = W_([gx, gy, gz]); apt = W_([gx + lat, gy + back, gz + 0.88]); u = umb(grip, apt, math.radians(roll))
    cl = {'loops': mind(u['canopy'], pts0['loops']), 'stretch': mind(u['stretchers'], pts0['loops']), 'shaft_hair': mind(u['shaft'], pts0['hair']),
          'shaft_face': mind(u['shaft'], pts0['face']), 'shaft_headset': mind(u['shaft'], pts0['headset']), 'shaft_loops': mind(u['shaft'], pts0['loops'])}
    why = [k for k, lim in (('loops', .06), ('stretch', .05), ('shaft_hair', .025), ('shaft_face', .05), ('shaft_headset', .025), ('shaft_loops', .04)) if cl[k] < lim]
    if why: FAIL[why[0]] = FAIL.get(why[0], 0) + 1; continue
    # frame: umbrella top 5% from the top, hand (grip -0.06 m) inside the bottom edge with margin
    best = None
    for D_ in np.arange(3.4, 5.61, 0.2):
        for thd in np.arange(1.0, 7.01, 0.5):
            pr, Cc, hh = camera(D_, math.radians(thd))
            ftop = pr(u['ferrule'])[0][0, 1]; gb = pr((grip - np.array([0, 0, 0.07]))[None])[0][0, 1]
            e = abs(ftop - 0.05 * Hf) + max(0, gb - 0.93 * Hf) * 2 + max(0, 0.85 * Hf - gb) * 0.5
            if best is None or e < best[0]: best = (e, D_, thd, pr)
    e, D_, thd, pr = best
    lp, lz = pr(pts0['loops']); fp, fz = pr(pts0['face']); hp, hz = pr(np.concatenate([pts0['hair'], pts0['head'], pts0['loops'], pts0['face'], pts0['headset']]))
    loopm = np.zeros((Hf, Wf), bool)
    for side in (lp[:, 0] < np.median(lp[:, 0]), lp[:, 0] >= np.median(lp[:, 0])): loopm |= hull(lp[side])
    lzone = cv2.dilate(loopm.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (47, 47))) > 0
    facem = hull(fp); ys = np.where(facem)[0]; eye = facem.copy(); eye[:int(ys.min() + .2 * (ys.max() - ys.min()))] = False; eye[int(ys.min() + .62 * (ys.max() - ys.min())):] = False
    ezone = cv2.dilate(eye.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (93, 93))) > 0
    headm = hull(hp); hd = float(np.median(hz)); eyeb = 0; loopb = 0; holes = 0
    lz_thin = cv2.dilate(loopm.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25))) > 0
    for k in ('rim', 'ribs', 'stretchers', 'shaft'):
        p, z = pr(u[k]); xi = np.clip(p[:, 0].astype(int), 0, Wf - 1); yi = np.clip(p[:, 1].astype(int), 0, Hf - 1)
        ins = (p[:, 0] >= 0) & (p[:, 0] < Wf) & (p[:, 1] >= 0) & (p[:, 1] < Hf); hid = (z > hd) & headm[yi, xi] & ~loopm[yi, xi]
        v = ins & ~hid
        eyeb += int((v & ezone[yi, xi]).sum())                      # nothing near the eyes / face band
        loopb += int((v & lz_thin[yi, xi] & ~loopm[yi, xi]).sum())  # little hugging of the loop outline (12 px band)
        holes += int((v & loopm[yi, xi] & (z < hd)).sum())          # nothing in front of the loops
    if eyeb or holes or loopb > 40: FAIL['2d'] = FAIL.get('2d', 0) + 1; continue
    sp, _ = pr(u['shaft']); lean = math.degrees(math.atan2(sp[0, 0] - sp[-1, 0], sp[-1, 1] - sp[0, 1]))
    gp, _ = pr(grip[None]); rp, rz = pr(u['rim']); front = rz < hd
    xin = (rp[:, 0] > lp[:, 0].min() - 60) & (rp[:, 0] < lp[:, 0].max() + 60)
    gap = (lp[:, 1].min() - rp[front & xin, 1].max()) / Hf * 100 if (front & xin).any() else 99
    res.append(((gx, gy, gz, lat, back, roll), round(lean, 1), round(gap, 1), loopb, round(D_, 2), round(thd, 2), int(gp[0, 1]), {k: round(v, 3) for k, v in cl.items()}))
res.sort(key=lambda r: abs(r[1]) * 0.2 + r[3] * 0.05 - min(r[7]['shaft_hair'], 0.06) * 30 - min(r[2], 12) * 0.05)
print(len(res), 'natural holds pass; fails:', FAIL); [print(r) for r in res[:12]]
