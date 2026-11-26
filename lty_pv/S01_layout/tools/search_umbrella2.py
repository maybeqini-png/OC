"""Umbrella hold search v2: 3D clearances + 2D 'no visual merge' with hair loops / eyes in the S01 camera."""
import json, sys, math, itertools, numpy as np, cv2
P = json.load(open('tools/params.json')); U = P['umbrella']; C = P['character']
pts0 = {k: np.array(v) for k, v in json.load(open(sys.argv[1])).items()}
org = np.array(C['feet_XY'] + [0.0]); yaw = math.radians(C['facing_yaw_deg'])
Rz = np.array([[math.cos(yaw), -math.sin(yaw), 0], [math.sin(yaw), math.cos(yaw), 0], [0, 0, 1]])
W_ = lambda l: org + Rz @ np.array(l, float)
R, D, L = U['rib_radius'], U['canopy_depth'], U['grip_to_apex']
def umb(grip, apt, roll=math.radians(C['umbrella_roll_deg'])):
    a = apt - grip; a /= np.linalg.norm(a); apex = grip + a * L
    t = np.cross(a, [0, 0, 1.0]); t /= np.linalg.norm(t); b = np.cross(a, t)
    P3 = lambda r, th, z: apex + np.outer(r * np.cos(th + roll), t) + np.outer(r * np.sin(th + roll), b) + np.outer(z, a)
    rr, tt = np.meshgrid(np.linspace(0.02, 1, 14) * R, np.linspace(0, 2 * np.pi, 48, endpoint=False))
    th = np.linspace(0, 2 * np.pi, 240, endpoint=False); g = 2 * np.pi / 8; d = (th % g) - g / 2
    re = R * math.cos(g / 2) / np.cos(d) - U['scallop'] * (1 - (np.abs(d) / (g / 2)) ** 2)
    ribs = np.concatenate([P3(np.linspace(0, R, 40), np.full(40, 2 * np.pi * (k + .5) / 8), -D * (np.linspace(0, R, 40) / R) ** 1.7) for k in range(8)])
    st = []
    for k in range(8):
        thk = 2 * np.pi * (k + .5) / 8; e = P3(np.array([0.30]), np.array([thk]), np.array([-D * (0.30 / R) ** 1.7]))[0]; s0 = apex - a * U['runner_drop']
        st += [s0 + (e - s0) * q for q in np.linspace(0, 1, 30)]
    return {'canopy': P3(rr.ravel(), tt.ravel(), -D * (rr.ravel() / R) ** 1.7), 'rim': P3(re, th, -D * (re / R) ** 1.7), 'ribs': ribs,
            'stretchers': np.array(st), 'shaft': np.array([apex + a * 0.065 + (grip - apex - a * 0.065) * q for q in np.linspace(0, 1, 120)]),
            'ferrule': (apex + a * 0.075)[None]}
def mind(A, B): return float(np.min(np.linalg.norm(A[:, None, :] - B[None, :, :], axis=2)))
cam = P['shot_cameras']['CAM_S01']; Cc = np.array(cam['loc']); rx, _, rz = [math.radians(v) for v in cam['rot_deg']]
th0 = rx - math.pi / 2; h0 = rz + math.pi / 2
fwd = np.array([math.cos(th0) * math.cos(h0), math.cos(th0) * math.sin(h0), math.sin(th0)]); right = np.array([math.sin(h0), -math.cos(h0), 0]); up = np.cross(right, fwd)
fpx = 80 / 36 * 1920
def pr(p): d = p - Cc; z = d @ fwd; return np.stack([960 + fpx * (d @ right) / z, 540 - fpx * (d @ up) / z], 1), z
lp, lz = pr(pts0['loops']); hp, hz = pr(np.concatenate([pts0['hair'], pts0['head'], pts0['loops'], pts0['face'], pts0['headset']]))
fp, fz = pr(pts0['face'])
mask_l = np.zeros((1080, 1920), np.uint8); cv2.fillPoly(mask_l, [cv2.convexHull(lp[lp[:, 0] < 960 + 0].astype(np.int32))], 1) if False else None
# loops hull (both loops) and head silhouette hull for occlusion
def hullmask(p):
    m = np.zeros((1080, 1920), np.uint8); q = np.clip(p, -5000, 5000).astype(np.int32)
    cv2.fillPoly(m, [cv2.convexHull(q)], 1); return m
ml = np.zeros((1080, 1920), np.uint8)
for side in (lp[:, 0] < np.median(lp[:, 0]), lp[:, 0] >= np.median(lp[:, 0])): ml |= hullmask(lp[side])
mlb = cv2.dilate(ml, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (47, 47)))
mh = hullmask(hp)            # head+hair silhouette (approx) for occlusion of things behind it
eb = hullmask(fp); ys = np.where(eb)[0]; eye = eb.copy(); eye[:int(ys.min() + 0.25 * (ys.max() - ys.min()))] = 0; eye[int(ys.min() + 0.6 * (ys.max() - ys.min())):] = 0
eyeb = cv2.dilate(eye, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (93, 93)))
head_depth = float(np.median(hz))
def merge_count(u):
    n = 0; e = 0
    for k in ('rim', 'ribs', 'stretchers', 'shaft'):
        p, z = pr(u[k]); xi = np.clip(p[:, 0].astype(int), 0, 1919); yi = np.clip(p[:, 1].astype(int), 0, 1079)
        inside = (p[:, 0] >= 0) & (p[:, 0] < 1920) & (p[:, 1] >= 0) & (p[:, 1] < 1080)
        occluded = (z > head_depth) & (mh[yi, xi] > 0) & ~(ml[yi, xi] > 0)     # behind head/hair (loop holes stay visible)
        vis = inside & ~occluded
        n += int((vis & (mlb[yi, xi] > 0)).sum()); e += int((vis & (eyeb[yi, xi] > 0)).sum())
    return n, e
rows = []
grid = itertools.product([-0.24, -0.20, -0.16], [0.96, 1.00, 1.04], [-0.32, -0.26, -0.20, -0.14, -0.08], [-0.22, -0.16, -0.10, -0.04, 0.02, 0.08], [0, 22.5])
for gx, gz, ax, ay, roll in grid:
    grip = W_([gx, -0.17, gz]); apt = W_([ax, ay, gz + 0.88]); u = umb(grip, apt, math.radians(roll))
    cl = {'loops_canopy': mind(u['canopy'], pts0['loops']), 'loops_stretch': mind(u['stretchers'], pts0['loops']), 'loops_shaft': mind(u['shaft'], pts0['loops']),
          'hair_shaft': mind(u['shaft'], pts0['hair']), 'headset_shaft': mind(u['shaft'], pts0['headset']), 'face_canopy': mind(u['canopy'], pts0['face']),
          'body_shaft': mind(u['shaft'][:-25], pts0['body'])}
    if min(cl['loops_canopy'], cl['loops_shaft']) < 0.05 or cl['loops_stretch'] < 0.04 or cl['hair_shaft'] < 0.03 or cl['headset_shaft'] < 0.03 or cl['body_shaft'] < 0.02: continue
    mc, me = merge_count(u)
    rp, rzz = pr(u['rim']); front = rzz < head_depth
    lt = lp[:, 1].min(); xin = (rp[:, 0] > lp[:, 0].min() - 60) & (rp[:, 0] < lp[:, 0].max() + 60)
    gap = (lt - rp[front & xin, 1].max()) / 1080 * 100 if (front & xin).any() else 99
    fpnt, _ = pr(u['ferrule']); top = fpnt[0, 1] / 1080 * 100
    sp, _ = pr(u['shaft']); lean = math.degrees(math.atan2(sp[0, 0] - sp[-1, 0], sp[-1, 1] - sp[0, 1]))
    rows.append(((gx, gz, ax, ay, roll), mc, me, round(gap, 1), round(top, 1), round(lean, 1), {k: round(v, 3) for k, v in cl.items()}))
good = [r for r in rows if r[1] == 0 and r[2] == 0 and r[3] >= 6]
print(len(rows), 'pass 3D;', len(good), 'with no merge and front rim >= 6% above loops')
good.sort(key=lambda r: -(min(r[6]['loops_canopy'], .12) * 30 + min(r[6]['hair_shaft'], .1) * 20 + min(r[3], 15) * 0.1 - abs(r[5]) * 0.15 - max(0, r[4] - 2) * 0.05 * 0))
for r in good[:12]: print(r)
