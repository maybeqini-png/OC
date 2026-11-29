"""Measure R01 (read-only plate) for the compositor: wet-road reflection strength from the wall posts, the plate's white point,
dark level and saturation near her depth, its edge sharpness. Writes checks/r01_measure.json.
"""
import json, sys, numpy as np, cv2
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from plate import project, P, rise_10_90
R01 = '../S01_layout/01_plate_analysis/approved_rain_street_bg.png'
im = cv2.imread(R01)[:, :, ::-1].astype(np.float32) / 255
lin = np.where(im <= 0.04045, im / 12.92, ((im + 0.055) / 1.055) ** 2.4)
Y = (lin @ np.array([0.2126, 0.7152, 0.0722])).astype(np.float32)
S = P['street']; out = {}
# 1. reflection strength: each wall post vs the wall beside it, and the same pair mirrored in the road
ks = []
for X in S['post_X']:
    rows = []
    for z in np.linspace(0.12, 0.56, 9):
        (u, v) = project([X, S["wall_front_Y"], z])[0][0]; (u2, v2) = project([X, S["wall_front_Y"], -z])[0][0]
        rows.append((u, v, u2, v2))
    rows = np.array(rows)
    pw = max(3, int(round(abs(project([X - 0.07, S['wall_front_Y'], 0.3])[0][0, 0] - project([X + 0.07, S['wall_front_Y'], 0.3])[0][0, 0]) / 2)))
    if rows[:, 0].min() < 20 or rows[:, 0].max() > 1516 or rows[:, 3].max() > 860: continue
    def contrast(u, v):
        c = Y[int(v), int(u) - pw // 2:int(u) + pw // 2 + 1].mean(); n = np.r_[Y[int(v), int(u) - 3 * pw:int(u) - 2 * pw], Y[int(v), int(u) + 2 * pw:int(u) + 3 * pw]].mean(); return c - n
    d = np.array([contrast(u, v) for u, v, _, _ in rows]); r = np.array([contrast(u2, v2) for _, _, u2, v2 in rows])
    if abs(d.mean()) < 0.01: continue
    k = float((d * r).sum() / (d * d).sum()); ks.append({'X': X, 'post_minus_wall': round(float(d.mean()), 4), 'refl_contrast': round(float(r.mean()), 4), 'k': round(k, 3)})
out['post_reflections'] = ks; kv = [p['k'] for p in ks if 0 < p['k'] < 1]
out['reflection_k_median'] = round(float(np.median(kv)), 3) if kv else None
# 2. tone near her depth: wall/hedge/posts band (12-13 m) and the road around her feet (7.7 m)
(u0, v0) = project([1.544, 7.874, 0])[0][0]
band = im[300:620, 0:700].reshape(-1, 3); bl = Y[300:620, 0:700].ravel()
out['plate_white_p99_srgb'] = [round(float(x), 3) for x in np.percentile(band, 99, axis=0)]
out['plate_white_p995_luma_lin'] = round(float(np.percentile(bl, 99.5)), 4)
out['plate_dark_p1_srgb'] = [round(float(x), 3) for x in np.percentile(band, 1, axis=0)]
out['plate_dark_p1_luma_lin'] = round(float(np.percentile(bl, 1)), 4)
hsv = cv2.cvtColor((im * 255).astype(np.uint8), cv2.COLOR_RGB2HSV)
out['plate_sat_p95_band'] = round(float(np.percentile(hsv[300:620, 0:700, 1], 95)) / 255, 3)
out['plate_sat_median_band'] = round(float(np.median(hsv[300:620, 0:700, 1])) / 255, 3)
road = im[int(v0) - 10:int(v0) + 30, int(u0) - 120:int(u0) + 120].reshape(-1, 3)
out['road_at_feet_srgb_mean'] = [round(float(x), 3) for x in road.mean(0)]
out['air_srgb_sky_mean'] = [round(float(x), 3) for x in im[10:120, 700:1400].reshape(-1, 3).mean(0)]
# 3. edge sharpness: 10-90% rise of strong vertical edges (post sides, window frames) in the 300-620 band
g = cv2.Sobel(Y, cv2.CV_32F, 1, 0, ksize=3); widths = []
ys, xs = np.where(np.abs(g[300:620, 20:1500]) > 0.08); ys += 300; xs += 20
rng = np.random.default_rng(0)
for i in rng.choice(len(ys), min(400, len(ys)), replace=False):
    y, x = ys[i], xs[i]; prof = Y[y, x - 6:x + 7]
    if prof.size < 13: continue
    wv = rise_10_90(prof)
    if wv is not None: widths.append(wv)
out['edge_10_90_px_median'] = float(np.median(widths)) if widths else None
out['edge_samples'] = len(widths)
json.dump(out, open('checks/r01_measure.json', 'w'), indent=1); print(json.dumps(out, indent=1))
