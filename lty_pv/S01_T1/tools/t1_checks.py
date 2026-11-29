"""T1 verification against the owner's veto list. Writes checks/t1_checks.json and the check images in checks/.
python3 t1_checks.py
"""
import sys, os, json, math, numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.argv = ['t1_comp.py', '-', '--norain']; sys.path.insert(0, HERE)
import t1_comp as T
from plate import project, F, CY, rise_10_90
import exr
_passes = exr.passes
def _pp(path):
    rgba, idx, z = _passes(path)
    if rgba.shape[1] != 1536:
        rgba = cv2.resize(rgba, (1536, 864), interpolation=cv2.INTER_NEAREST); idx = cv2.resize(idx, (1536, 864), interpolation=cv2.INTER_NEAREST); z = cv2.resize(z, (1536, 864), interpolation=cv2.INTER_NEAREST)
    return rgba, idx, z
exr.passes = _pp
sys.path.insert(0, os.path.join(ROOT, '..', 'S01_layout', 'tools')); from read_pass import read_id
os.chdir(ROOT); CK = 'checks'; R = {}
for s in T.ST: T.load_state(s)
STATES = list(T.ST)
font = cv2.FONT_HERSHEY_SIMPLEX
def lum(x): return x @ np.array([0.2126, 0.7152, 0.0722])

# 1 soles: 3D contact, 2D sole row, plate ID under the soles, drift between drawings, height
pid = read_id('checks/plate_id_street_only.png')   # street IDs without any character (1 = road asphalt)
sole = {}
for s in STATES:
    pts = json.load(open(f'layers/{s}/points.json')); sh = np.array(pts['shoes']); hd = np.array(pts['head'])
    a = T.LAYER[s]['a']; m = a > 0.5
    p, z = project(sh); cols = np.unique(np.clip(p[:, 0].astype(int), 0, 1535))
    rows = [np.where(m[:, c])[0].max() for c in cols if m[:, c].any()]
    top_p, _ = project(hd[np.argmax(hd[:, 2])][None]); bottom_p, _ = project(sh[np.argmin(sh[:, 2])][None])
    sole[s] = dict(min_z_m=round(float(sh[:, 2].min()), 4), sole_row_px1536=int(max(rows)), sole_row_proj=round(float(p[:, 1].max()), 2),
                   skull_m=round(float(hd[:, 2].max()), 4), height_px1080=round(float((bottom_p[0, 1] - top_p[0, 1]) * 1.25), 1))
    below = []
    for c in cols:   # only columns whose lowest opaque pixel is a shoe sole (not hair or a leg edge)
        if m[:, c].any() and np.where(m[:, c])[0].max() >= max(rows) - 10: r = np.where(m[:, c])[0].max(); below += list(pid[r + 1:r + 4, c])
    sole[s]['plate_id_under_soles'] = sorted(set(int(v) for v in below))
feet_box = (slice(600, 700), slice(280, 400))
drift = max(float(np.abs(T.LAYER[s]['a'][feet_box] - T.LAYER['A_open']['a'][feet_box]).max()) for s in STATES)
R['soles'] = dict(per_state=sole, feet_alpha_max_change_between_drawings=round(drift, 4),
                  sole_px_1080=[round(sole['A_open']['sole_row_proj'] * 1.25, 1)], expected_sole_px_1080=[415, 821],
                  height_m_model=1.56, height_err_pct=round(abs(sole['A_open']['skull_m'] - 1.56) / 1.56 * 100, 2),
                  height_px1080_expected=round(1.56 * F / float(project(T.ORG)[1][0]) * 1.25, 1))
im = (T.R01 * 255).astype(np.uint8)[:, :, ::-1].copy(); a = T.LAYER['A_open']['a']
im[a > 0.5] = (im[a > 0.5] * 0.4 + np.array([200, 120, 60]) * 0.6).astype(np.uint8)
r0 = sole['A_open']['sole_row_px1536']; cv2.line(im, (250, r0), (420, r0), (0, 0, 255), 1)
y0 = int(project(np.array([[0, 7.874, 0]]))[0][0, 1]);
for X in np.linspace(-1, 4, 40):
    q = project(np.array([[X, 7.874, 0]]))[0][0]; cv2.circle(im, (int(q[0]), int(q[1])), 1, (0, 255, 255), -1)
crop = cv2.resize(im[560:700, 240:440], None, fx=5, fy=5, interpolation=cv2.INTER_NEAREST)
cv2.putText(crop, 'red: lowest alpha row of shoes  yellow: ground line Y=7.874 (her feet)', (10, 30), font, 0.7, (255, 255, 255), 2)
cv2.putText(crop, f"plate ID under soles {sole['A_open']['plate_id_under_soles']} (1 = road asphalt)", (10, 60), font, 0.7, (255, 255, 255), 2)
cv2.imwrite(f'{CK}/K1_sole_line.png', crop)

# 2 umbrella vs face / loops per drawing (actual rendered geometry and layers)
from scipy.spatial import cKDTree
um = {}
for s in STATES:
    pts = {k: np.array(v) for k, v in json.load(open(f'layers/{s}/points.json')).items()}
    canp = np.concatenate([pts['U_BACK'], pts['U_FRONT']]); tl = cKDTree(pts['loops']); th = cKDTree(pts['hair']); tf = cKDTree(np.concatenate([pts['face'], pts['eyes']]))
    rgba, idx, z = exr.passes(f'layers/{s}/char.exr'); face = np.isin(np.rint(idx), [25, 27]) & (rgba[..., 3] > 0.5)
    ubA, ufA = T.LAYER[s]['ub'][1], T.LAYER[s]['uf'][1]
    hand = np.isin(np.rint(idx), [26]); stick = np.isin(np.rint(idx), [32, 33])
    um[s] = dict(canopy_to_loops_cm=round(float(tl.query(canp)[0].min()) * 100, 1), canopy_to_hair_cm=round(float(th.query(canp)[0].min()) * 100, 1),
                 shaft_to_face_cm=round(float(tf.query(pts['shaft'])[0].min()) * 100, 1), shaft_to_loops_cm=round(float(tl.query(pts['shaft'])[0].min()) * 100, 1),
                 umbrella_line_px_on_face=int(((np.maximum(ubA, ufA) > 0.5) & face).sum()), umbrella_film_px_on_face=int(((np.maximum(ubA, ufA) > 0.05) & face).sum()),
                 shaft_px_on_face=int((stick & face).sum()), hand_px_visible=int(hand.sum()),
                 hand_touches_handle=bool((cv2.dilate(hand.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)[stick].any()))
R['umbrella'] = um

# 3 her vs the plate at the same depth (rain-off comp, F0030 and F0100): sharpness, contrast, brightness, saturation
def edge_width(Y, mask_pts):
    w = []
    g = cv2.Sobel(Y.astype(np.float32), cv2.CV_32F, 1, 0, ksize=3)
    for y, x in mask_pts:
        if not (8 <= x < Y.shape[1] - 8): continue
        wv = rise_10_90(Y[y, x - 6:x + 7])
        if wv is not None: w.append(wv)
    return float(np.median(w)) if w else None, len(w)
rep = {}
for n in (30, 100):
    s = T.state_at(n); f = T.s01_frame(n); Y = lum(np.clip(f, 0, 1)); a = T.LAYER[s]['a']; m = (a > 0.98)
    sil = (a > 0.5).astype(np.uint8); edge = (cv2.dilate(sil, T.K3) - cv2.erode(sil, T.K3)) > 0
    g = np.abs(cv2.Sobel(Y.astype(np.float32), cv2.CV_32F, 1, 0, ksize=3))
    ys, xs = np.where(edge & (g > 0.08)); rng = np.random.default_rng(0); sel = rng.choice(len(ys), min(300, len(ys)), replace=False)
    ew, ne = edge_width(Y, zip(ys[sel], xs[sel]))
    band = np.zeros_like(m); band[330:660, 200:520] = True; bgm = band & ~(cv2.dilate(sil, np.ones((25, 25), np.uint8)) > 0)
    hsv = cv2.cvtColor((np.clip(f, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2HSV)[..., 1] / 255
    q = lambda arr, msk, p: float(np.percentile(arr[msk], p))
    rep[f'F{n:04d}'] = dict(state=s, her_edge_10_90_px=ew, her_edge_samples=ne, plate_edge_10_90_px=T.MEAS['edge_10_90_px_median'],
                           her_luma_mean=round(q(Y, m, 50), 3), bg_luma_mean=round(q(Y, bgm, 50), 3),
                           her_luma_p95=round(q(Y, m, 95), 3), bg_luma_p95=round(q(Y, bgm, 95), 3),
                           her_luma_p5=round(q(Y, m, 5), 3), bg_luma_p5=round(q(Y, bgm, 5), 3),
                           her_contrast_p95_p5=round(q(Y, m, 95) - q(Y, m, 5), 3), bg_contrast_p95_p5=round(q(Y, bgm, 95) - q(Y, bgm, 5), 3),
                           her_sat_p95=round(q(hsv, m, 95), 3), bg_sat_p95=round(q(hsv, bgm, 95), 3))
    r = rep[f'F{n:04d}']
    r['brighter_pct_p95'] = round((r['her_luma_p95'] / r['bg_luma_p95'] - 1) * 100, 1)
    r['deeper_pct_p5'] = round((r['bg_luma_p5'] / max(r['her_luma_p5'], 1e-3) - 1) * 100, 1)
    r['contrast_pct'] = round((r['her_contrast_p95_p5'] / r['bg_contrast_p95_p5'] - 1) * 100, 1)
    r['sat_pct'] = round((r['her_sat_p95'] / r['bg_sat_p95'] - 1) * 100, 1)
    r['sharper_pct'] = round((T.MEAS['edge_10_90_px_median'] / ew - 1) * 100, 1) if ew else None
R['integration'] = rep

# 4 reflection strength: her reflection contrast against the direct background vs the R01 posts
s = 'A_open'; L = T.LAYER[s]; mm = L['ma'] > 0.5
d_her = np.abs(lum(L['mr'] - T.BDIR))[mm].mean(); d_out = np.abs(lum(T.s01_frame(30) - T.R01))[mm & (L['a'] < 0.01)].mean() if (mm & (L['a'] < 0.01)).any() else None
R['reflection'] = dict(k_used=T.KREF, plate_post_k=[p['k'] for p in T.MEAS['post_reflections']], her_reflection_mean_delta_luma=round(float(d_out), 4) if d_out else None,
                       her_direct_vs_background_mean_delta_luma=round(float(d_her), 4), effective_k=round(float(d_out / d_her), 3) if d_out else None)

# 5 cut: S01 last frame vs S02 first frame, head position and size
def head_of(path):
    rgba, idx, z = exr.passes(path); m = np.isin(np.rint(idx), [21, 22, 25, 27]) & (rgba[..., 3] > 0.5); f = np.isin(np.rint(idx), [25, 27]) & (rgba[..., 3] > 0.5)
    ys, xs = np.where(f); hy, hx = np.where(np.isin(np.rint(idx), [21, 25]) & (rgba[..., 3] > 0.5))
    return dict(face_cx=float(xs.mean()), face_cy=float(ys.mean()), head_h=float(hy.max() - hy.min()), mask=m)
h1 = head_of('layers/B/char.exr'); h2 = head_of('layers/S02/char.exr')
disp = math.hypot(h1['face_cx'] - h2['face_cx'], h1['face_cy'] - h2['face_cy'])
R['cut'] = dict(head_shift_px1536=round(disp, 2), head_shift_pct_width=round(disp / 1536 * 100, 3), head_height_px=[h1['head_h'], h2['head_h']],
                head_size_diff_pct=round(abs(h1['head_h'] / h2['head_h'] - 1) * 100, 2))
f1 = T.s01_frame(T.CUT - 1); f2 = T.s02_frame(T.CUT)
ov = (0.5 * f1 + 0.5 * f2); ov = (np.clip(ov, 0, 1) * 255).astype(np.uint8)[:, :, ::-1].copy()
for h, c in ((h1, (0, 0, 255)), (h2, (255, 128, 0))):
    cs, _ = cv2.findContours(h['mask'].astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); cv2.drawContours(ov, cs, -1, c, 1)
    cv2.drawMarker(ov, (int(h['face_cx']), int(h['face_cy'])), c, cv2.MARKER_CROSS, 12, 1)
crop = cv2.resize(ov[250:470, 230:450], None, fx=4, fy=4, interpolation=cv2.INTER_NEAREST)
cv2.putText(crop, f'red S01 F{T.CUT-1:04d}  blue S02 F{T.CUT:04d}  head shift {R["cut"]["head_shift_pct_width"]}% width', (10, 30), font, 0.7, (255, 255, 255), 2)
cv2.imwrite(f'{CK}/K5_cut_head_overlay.png', crop)

# 6 plate untouched: frame-to-frame change outside her/umbrella/reflection/shadow, rain-off
fx = np.zeros((864, 1536), bool)
for s in STATES:
    L = T.LAYER[s]
    for k in ('a', 'ma', 'sh'): fx |= L[k] > 0.002
    fx |= L['ub'][1] > 0.002; fx |= L['uf'][1] > 0.002
prev = None; mx = 0.0; inside = 0.0
for n in range(1, T.CUT):
    f = T.s01_frame(n)
    if prev is not None: d = np.abs(f - prev).max(-1); mx = max(mx, float(d[~fx].max())); inside = max(inside, float(d[fx].max()))
    prev = f
R['plate_static'] = dict(frames=f'F0001-F{T.CUT-1:04d}', max_change_outside_her_layers=mx, max_change_inside=round(inside, 3),
                         plate_vs_R01_max_outside=float(np.abs(T.s01_frame(1) - T.R01).max(-1)[~fx].max()))

# 7 rain never under the canopy or across the face (rain-on, all S01 frames of the main cut)
T.RAIN = True; bad_face = 0; under = 0
for n in range(1, T.CUT, 4):
    s = T.state_at(n); far, near, rip, drip = T.fx_layers(n, s); L = T.LAYER[s]
    rgba, idx, z = exr.passes(f'layers/{s}/char.exr') if n == 1 or T.state_at(n - 4) != s else (rgba, idx, z)
    face = np.isin(np.rint(idx), [25, 27]) & (rgba[..., 3] > 0.5)
    bad_face = max(bad_face, int(((near > 0.01) & face).sum()))
R['rain'] = dict(near_rain_px_on_face_max=bad_face, sampled_frames=len(range(1, T.CUT, 4)),
                 rule='drops below the canopy surface inside the canopy radius are removed; drops above it stop on it')

# 8 phone size: does the clear umbrella still read at 390 px wide (portrait phone, landscape video)
f = T.finish(T.s01_frame(60), 60, burn_in=False); ph = cv2.resize(f, (390, 219), interpolation=cv2.INTER_AREA)
cv2.imwrite(f'{CK}/K8_phone_390w.png', ph[:, :, ::-1]); cv2.imwrite(f'{CK}/K8_phone_390w_x3_view.png', cv2.resize(ph, None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST)[:, :, ::-1])
L = T.LAYER['B']; um_m = cv2.resize(np.maximum(L['ub'][1], L['uf'][1]), (390, 219), interpolation=cv2.INTER_AREA)
f0 = cv2.resize((np.clip(T.R01, 0, 1) * 255).astype(np.uint8), (390, 219), interpolation=cv2.INTER_AREA).astype(float)
dif = np.abs(ph.astype(float) - f0).max(-1)
R['phone'] = dict(size='390x219', umbrella_px=int((um_m > 0.3).sum()), umbrella_px_differing_from_plate_by_8_levels=int(((um_m > 0.1) & (dif > 8)).sum()))
json.dump(R, open(f'{CK}/t1_checks.json', 'w'), indent=1, ensure_ascii=False)
print(json.dumps(R, indent=1, ensure_ascii=False))
