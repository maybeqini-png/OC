"""Grid-search the umbrella hold (grip + apex, her local frame) for clearance and framing; numpy model of the umbrella."""
import json, sys, math, numpy as np, itertools, importlib.util
P = json.load(open('tools/params.json')); U = P['umbrella']; C = P['character']
pts0 = {k: np.array(v) for k, v in json.load(open(sys.argv[1])).items()}
org = np.array(C['feet_XY'] + [0.0]); yaw = math.radians(C['facing_yaw_deg'])
Rz = np.array([[math.cos(yaw), -math.sin(yaw), 0], [math.sin(yaw), math.cos(yaw), 0], [0, 0, 1]])
W_ = lambda l: org + Rz @ np.array(l)
def umb(grip, apex_dir_pt):
    R, D, L = U['rib_radius'], U['canopy_depth'], U['grip_to_apex']
    a = apex_dir_pt - grip; a /= np.linalg.norm(a); apex = grip + a * L
    t = np.cross(a, [0, 0, 1.0]); t /= np.linalg.norm(t); b = np.cross(a, t)
    def P3(r, th, z): return apex + t * (r * np.cos(th))[..., None] + b * (r * np.sin(th))[..., None] + a * z[..., None]
    rr, tt = np.meshgrid(np.linspace(0.02, 1, 14) * R, np.linspace(0, 2 * np.pi, 48, endpoint=False))
    can = P3(rr.ravel(), tt.ravel(), -D * (rr.ravel() / R) ** 1.7)
    th = np.linspace(0, 2 * np.pi, 192, endpoint=False); rim = P3(np.full_like(th, R * 0.95), th, np.full_like(th, -D * 0.95 ** 1.7))
    st = []
    for k in range(8):
        thk = 2 * np.pi * (k + .5) / 8; e = P3(np.array([0.30]), np.array([thk]), np.array([-D * (0.30 / R) ** 1.7]))[0]; s0 = apex - a * U['runner_drop']
        st += [s0 + (e - s0) * q for q in np.linspace(0, 1, 30)]
    shaft = np.array([apex + a * 0.065 + (grip - apex - a * 0.065) * q for q in np.linspace(0, 1, 120)])
    return {'canopy': can, 'rim': rim, 'stretchers': np.array(st), 'shaft': shaft, 'ferrule': (apex + a * 0.075)[None], 'apex': apex}
def mind(A, B): return float(np.min(np.linalg.norm(A[:, None, :] - B[None, :, :], axis=2)))
spec = importlib.util.spec_from_file_location('cam', 'tools/s01_camera.py')
rows = []
g0 = np.array(C['grip_local']); fist0 = pts0['fist_R']; gw0 = W_(g0)
for gx, gz, ax, ay in itertools.product([-0.26, -0.22, -0.18], [0.96, 1.00, 1.04], [-0.28, -0.24, -0.20, -0.16, -0.12], [0.02, 0.06, 0.10, 0.14, 0.18, 0.22]):
    grip = W_([gx, -0.17, gz]); apt = W_([ax, ay, gz + 0.88])
    u = umb(grip, apt)
    cl = {'loops_canopy': mind(u['canopy'], pts0['loops']), 'loops_stretch': mind(u['stretchers'], pts0['loops']),
          'loops_shaft': mind(u['shaft'], pts0['loops']), 'hair_shaft': mind(u['shaft'], pts0['hair']),
          'headset_shaft': mind(u['shaft'], pts0['headset']), 'body_shaft': mind(u['shaft'][:-25], pts0['body'])}
    rows.append(((gx, gz, ax, ay), cl, u))
ok = [r for r in rows if r[1]['loops_canopy'] > 0.05 and r[1]['loops_stretch'] > 0.04 and r[1]['loops_shaft'] > 0.05 and r[1]['hair_shaft'] > 0.03 and r[1]['headset_shaft'] > 0.03]
print(len(rows), 'candidates,', len(ok), 'clear')
# camera-dependent checks for the clear ones (fixed corrected camera from params)
cam = P['shot_cameras']['CAM_S01']; Cc = np.array(cam['loc']); rx, _, rz = [math.radians(v) for v in cam['rot_deg']]
th = rx - math.pi / 2; h = rz + math.pi / 2
fwd = np.array([math.cos(th) * math.cos(h), math.cos(th) * math.sin(h), math.sin(th)]); right = np.array([math.sin(h), -math.cos(h), 0]); up = np.cross(right, fwd)
fpx = 80 / 36 * 1920
def pr(p): d = p - Cc; z = d @ fwd; return 960 + fpx * (d @ right) / z, 540 - fpx * (d @ up) / z, z
lu, lv, lz = pr(pts0['loops']); hz = pr(pts0['head'])[2].mean()
out = []
for (k, cl, u) in ok:
    su, sv, sz = pr(u['shaft']); top, bot = sv.argmin(), sv.argmax(); lean = math.degrees(math.atan2(su[top] - su[bot], sv[bot] - sv[top]))
    ru, rv, rz_ = pr(u['rim']); m = (rz_ < hz) & (ru > lu.min()) & (ru < lu.max()); rim_gap = (lv.min() - rv[m].max()) / 1080 * 100 if m.any() else None
    fu, fv, _ = pr(u['ferrule']); top_pct = fv.min() / 1080 * 100
    gu, gv, gz_ = pr(pts0['face']); hu, hv, _ = pr(pts0['hair'])
    zone = (ru > gu.min() - 30) & (ru < gu.max() + 90) & (rv > gv.min() - 60) & (rv < gv.max() + 60)
    back_rim_near_face = int(zone.sum())
    # where the back rim crosses the face's right side, in % of frame height (want above the eyes or below the chin)
    out.append((k, round(lean, 1), None if rim_gap is None else round(rim_gap, 1), round(top_pct, 1), back_rim_near_face, {q: round(v, 3) for q, v in cl.items()}))
out = [r for r in out if r[4] == 0]
out.sort(key=lambda r: -(min(r[5]['loops_shaft'], 0.10) * 40 + min(r[5]['loops_canopy'], 0.10) * 40 + min(r[5]['hair_shaft'], 0.08) * 40 - abs(r[1]) * 0.3 + (0 if r[2] is None else min(r[2], 10)) * 0.2))
print(len(out), 'with no rim near the face')
for r in out[:12]: print(r)
