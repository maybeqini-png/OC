"""Umbrella hold search v3: occlusion and no-merge zones from the DRAWN character silhouette (camera fixed)."""
import json, sys, math, itertools, numpy as np, cv2
sys.argv += []
P = json.load(open('tools/params.json')); U = P['umbrella']; C = P['character']
pts0 = {k: np.array(v) for k, v in json.load(open(sys.argv[1])).items()}
A = cv2.imread(sys.argv[2], cv2.IMREAD_UNCHANGED)[..., 3] > 128          # drawn character alpha (frame size)
H, W = A.shape
org = np.array(C['feet_XY'] + [0.0]); yaw = math.radians(C['facing_yaw_deg'])
Rz = np.array([[math.cos(yaw), -math.sin(yaw), 0], [math.sin(yaw), math.cos(yaw), 0], [0, 0, 1]])
W_ = lambda l: org + Rz @ np.array(l, float)
R, D, L = U['rib_radius'], U['canopy_depth'], U['grip_to_apex']
def umb(grip, apt, roll):
    a = apt - grip; a /= np.linalg.norm(a); apex = grip + a * L
    t = np.cross(a, [0, 0, 1.0]); t /= np.linalg.norm(t); b = np.cross(a, t)
    P3 = lambda r, th, z: apex + np.outer(r * np.cos(th + roll), t) + np.outer(r * np.sin(th + roll), b) + np.outer(z, a)
    th = np.linspace(0, 2 * np.pi, 480, endpoint=False); g = 2 * np.pi / 8; d = (th % g) - g / 2
    re = R * math.cos(g / 2) / np.cos(d) - U['scallop'] * (1 - (np.abs(d) / (g / 2)) ** 2)
    rr = np.linspace(0, R, 80)
    ribs = np.concatenate([P3(rr, np.full(80, 2 * np.pi * (k + .5) / 8), -D * (rr / R) ** 1.7) for k in range(8)])
    st = []
    for k in range(8):
        thk = 2 * np.pi * (k + .5) / 8; e = P3(np.array([0.30]), np.array([thk]), np.array([-D * (0.30 / R) ** 1.7]))[0]; s0 = apex - a * U['runner_drop']
        st += [s0 + (e - s0) * q for q in np.linspace(0, 1, 40)]
    can_r, can_t = np.meshgrid(np.linspace(0.02, 1, 14) * R, np.linspace(0, 2 * np.pi, 48, endpoint=False))
    return {'rim': P3(re, th, -D * (re / R) ** 1.7), 'ribs': ribs, 'stretchers': np.array(st),
            'shaft': np.array([apex + a * 0.065 + (grip - apex - a * 0.065) * q for q in np.linspace(0, 1, 200)]),
            'canopy': P3(can_r.ravel(), can_t.ravel(), -D * (can_r.ravel() / R) ** 1.7), 'ferrule': (apex + a * 0.075)[None], 'apex': apex}
cam = P['shot_cameras']['CAM_S01']; Cc = np.array(cam['loc']); rx, _, rz = [math.radians(v) for v in cam['rot_deg']]
th0 = rx - math.pi / 2; h0 = rz + math.pi / 2
fwd = np.array([math.cos(th0) * math.cos(h0), math.cos(th0) * math.sin(h0), math.sin(th0)]); right = np.array([math.sin(h0), -math.cos(h0), 0]); up = np.cross(right, fwd)
fpx = 80 / 36 * W
def pr(p): d = p - Cc; z = d @ fwd; return np.stack([W / 2 + fpx * (d @ right) / z, H / 2 - fpx * (d @ up) / z], 1), z
head_depth = float(np.median(pr(pts0['head'])[1]))
rows = np.where(A.any(1))[0]; t0 = rows.min()
loops = A.copy(); loops[t0 + 80:] = False
lz = cv2.dilate(loops.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (47, 47))) > 0
fp, _ = pr(pts0['face']); ey0, ey1 = int(fp[:, 1].min()), int(fp[:, 1].max())
eyeband = A.copy(); eyeband[:ey0 + int(0.15 * (ey1 - ey0))] = False; eyeband[ey0 + int(0.65 * (ey1 - ey0)):] = False
cols = np.where(A[t0:t0 + 300].any(0))[0]; eyeband[:, :cols.min()] = False; eyeband[:, cols.max():] = False
ez = cv2.dilate(eyeband.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (93, 93))) > 0
def score(u):
    bad = 0
    for k in ('rim', 'ribs', 'stretchers', 'shaft'):
        p, z = pr(u[k]); xi = np.clip(p[:, 0].astype(int), 0, W - 1); yi = np.clip(p[:, 1].astype(int), 0, H - 1)
        inside = (p[:, 0] >= 0) & (p[:, 0] < W) & (p[:, 1] >= 0) & (p[:, 1] < H)
        hidden = (z > head_depth) & A[yi, xi]
        vis = inside & ~hidden
        bad += int((vis & (lz[yi, xi] | ez[yi, xi])).sum())
    return bad
def mind(A_, B_): return float(np.min(np.linalg.norm(A_[:, None, :] - B_[None, :, :], axis=2)))
res = []
for gx, gz, ax, ay, roll in itertools.product([-0.20, -0.16, -0.12], [0.96, 1.00], [-0.34, -0.30, -0.26, -0.22, -0.18], [-0.10, -0.04, 0.02, 0.08], [0, 11.25, 22.5, 33.75]):
    grip = W_([gx, -0.17, gz]); apt = W_([ax, ay, gz + 0.88]); u = umb(grip, apt, math.radians(roll))
    fp_, _ = pr(u['ferrule'])
    if fp_[0, 1] < 8: continue                                        # umbrella top must stay inside the fixed frame
    b = score(u)
    if b: continue
    cl = {'loops': mind(u['canopy'], pts0['loops']), 'stretch': mind(u['stretchers'], pts0['loops']), 'shaft_hair': mind(u['shaft'], pts0['hair']),
          'shaft_headset': mind(u['shaft'], pts0['headset']), 'shaft_body': mind(u['shaft'][:-30], pts0['body'])}
    if cl['loops'] < 0.06 or cl['stretch'] < 0.05 or cl['shaft_hair'] < 0.05 or cl['shaft_headset'] < 0.05 or cl['shaft_body'] < 0.02: continue
    sp, _ = pr(u['shaft']); lean = math.degrees(math.atan2(sp[0, 0] - sp[-1, 0], sp[-1, 1] - sp[0, 1]))
    # head coverage: apex should be roughly above the head (horizontal offset)
    off = np.linalg.norm((u['apex'] - pts0['head'].mean(0))[:2])
    res.append(((gx, gz, ax, ay, roll), round(lean, 1), round(float(fp_[0, 1]), 0), round(off, 3), {k: round(v, 3) for k, v in cl.items()}))
res.sort(key=lambda r: (abs(r[1]) * 0.05 + r[3]))
print(len(res), 'candidates with zero visible line points in the drawn loop/eye zones')
for r in res[:10]: print(r)
