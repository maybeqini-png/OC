"""Fit and check S01 close-up cameras against the posed blockout (points exported by export_points.py).
Prints framing numbers and clearance checks; --write adds the cameras to params.json."""
import json, sys, math, numpy as np
pts = {k: np.array(v) for k, v in json.load(open(sys.argv[1])).items()}
# the shaft mesh only has end rings: sample its axis densely
_s = pts['shaft']; _o = np.argsort(_s[:, 2]); _a = _s[_o[:16]].mean(0); _b = _s[_o[-16:]].mean(0)
pts['shaft'] = np.array([_a + (_b - _a) * t for t in np.linspace(0, 1, 200)])
P = json.load(open('tools/params.json'))
W, H = 1920, 1080
head = pts['head'].mean(0); face = pts['face'].mean(0)
def cam_axes(h, th):
    fwd = np.array([math.cos(th) * math.cos(h), math.cos(th) * math.sin(h), math.sin(th)])
    right = np.array([math.sin(h), -math.cos(h), 0.0]); up = np.cross(right, fwd); return fwd, right, up
def project(p, C, h, th, f_mm, shift_y=0.0):
    fwd, right, up = cam_axes(h, th); d = p - C
    zc = d @ fwd; fpx = f_mm / 36.0 * W
    u = W / 2 + fpx * (d @ right) / zc; v = H / 2 - fpx * (d @ up) / zc - shift_y * W
    return u, v, zc
def heading_for(C, target, frac_x, th, f_mm):
    # heading so that target projects at u = frac_x * W
    best = None
    base = math.atan2(target[1] - C[1], target[0] - C[0])
    for dh in np.linspace(-0.4, 0.4, 801):
        u, v, _ = project(target[None], C, base + dh, th, f_mm)
        e = abs(u[0] - frac_x * W)
        if best is None or e < best[0]: best = (e, base + dh)
    return best[1]
def frame(D, az, cam_h, f_mm, th, frac_x=0.30):
    C = np.array([head[0] + D * math.cos(az), head[1] + D * math.sin(az), cam_h])
    h = heading_for(C, head, frac_x, th, f_mm); return C, h
def checks(C, h, th, f_mm, label):
    r = {'label': label, 'cam': C.round(3).tolist(), 'heading_deg': round(math.degrees(h), 2), 'pitch_deg': round(math.degrees(th), 2), 'lens_mm': f_mm}
    pr = {k: project(v, C, h, th, f_mm) for k, v in pts.items()}
    u, v, z = pr['head']; r['head_x_pct'] = round(float(np.mean(u)) / W * 100, 1)
    fu, fv, fz = pr['ferrule']; r['umbrella_top_from_top_pct'] = round(float(fv.min()) / H * 100, 1)
    lu, lv, lz = pr['loops']; r['loops_top_from_top_pct'] = round(float(lv.min()) / H * 100, 1)
    # front rim = rim points closer to the camera than the head centre
    ru, rv, rz = pr['rim']; zh = float(np.mean(z)); front = rz < zh
    inside = front & (ru > lu.min()) & (ru < lu.max())
    r['front_rim_lowest_over_loops_pct'] = round(float(lv.min() - rv[inside].max()) / H * 100, 1) if inside.any() else None
    # face clearance: umbrella parts in front of the face, inside the face's projected bbox
    gu, gv, gz = pr['face']; bb = (gu.min(), gu.max(), gv.min(), gv.max()); zf = gz.min()
    hit = {}
    for k in ('shaft', 'rim', 'ribs', 'stretchers', 'handle', 'canopy'):
        a, b, c = pr[k]; m = (a > bb[0]) & (a < bb[1]) & (b > bb[2]) & (b < bb[3]) & (c < zf + 0.02)
        hit[k] = int(m.sum())
    r['umbrella_pts_over_face'] = hit
    # shaft image lean (deg from vertical; + = top leans right)
    su, sv, sz = pr['shaft']; top = sv.argmin(); bot = sv.argmax()
    r['shaft_lean_deg'] = round(math.degrees(math.atan2(su[top] - su[bot], sv[bot] - sv[top])), 1)
    r['shaft_min_px_from_face_bbox'] = round(float(np.min(np.maximum.reduce([bb[0] - su, su - bb[1], np.zeros_like(su)])[(sv > bb[2]) & (sv < bb[3])], initial=999)), 1)
    hu, hv, hz = pr['fist_R']; r['grip_in_frame'] = bool(((hv > 0) & (hv < H) & (hu > 0) & (hu < W)).any())
    # horizon row (camera height) and frame bottom at the character plane
    r['horizon_from_top_pct'] = round((H / 2 + (f_mm / 36 * W) * math.tan(th)) / H * 100, 1)
    fwd, right, up = cam_axes(h, th); fpx = f_mm / 36 * W
    dirb = fwd + up * (-(H / 2) / fpx); dist = np.linalg.norm(head[:2] - C[:2])
    r['frame_bottom_z_at_char'] = round(float(C[2] + dirb[2] / np.linalg.norm(dirb[:2]) * dist), 3)
    dirt = fwd + up * ((H / 2) / fpx); r['frame_top_z_at_char'] = round(float(C[2] + dirt[2] / np.linalg.norm(dirt[:2]) * dist), 3)
    r['vertical_span_at_char_m'] = round(r['frame_top_z_at_char'] - r['frame_bottom_z_at_char'], 3)
    r['dist_to_head_m'] = round(float(np.linalg.norm(head - C)), 3)
    return r
def min_dist(A, B):
    best = 9
    for i in range(0, len(A), 200):
        d = np.linalg.norm(A[i:i + 200, None, :] - B[None, :, :], axis=2).min(); best = min(best, d)
    return round(float(best), 3)
clear = {'canopy_to_loops': min_dist(pts['canopy'], pts['loops']), 'canopy_to_hair': min_dist(pts['canopy'], pts['hair']),
         'ribs_to_loops': min_dist(pts['ribs'], pts['loops']), 'shaft_to_loops': min_dist(pts['shaft'], pts['loops']),
         'shaft_to_hair': min_dist(pts['shaft'], pts['hair']), 'shaft_to_face': min_dist(pts['shaft'], pts['face']),
         'shaft_to_headset': min_dist(pts['shaft'], pts['headset']), 'stretchers_to_loops': min_dist(pts['stretchers'], pts['loops'])}
feet = pts['shoes']; sY = P['street']
clear['feet_Y_range'] = [round(float(feet[:, 1].min()), 3), round(float(feet[:, 1].max()), 3)]
clear['strip_Y'] = [sY['near_curb_face_Y'], sY['white_line_Y'][0]]
clear['feet_margin_to_curb_m'] = round(float(feet[:, 1].min() - sY['near_curb_face_Y']), 3)
clear['feet_margin_to_line_m'] = round(float(sY['white_line_Y'][0] - feet[:, 1].max()), 3)
clear['soles_z_min'] = round(float(feet[:, 2].min()), 3)
print('3D clearances (m):', json.dumps(clear))
# her facing and the camera azimuth (camera at her right-front: body turned 20 deg off the lens axis toward screen right)
yaw = math.radians(P['character']['facing_yaw_deg']); facing = math.atan2(-math.cos(yaw), math.sin(yaw))
az = facing - math.radians(20)
out = []
# Gemini literal: 3.0 m, 80 mm, +6.5 deg, camera 1.30 m
C, h = frame(3.0, az, 1.30, 80, math.radians(6.5)); out.append(checks(C, h, math.radians(6.5), 80, 'gemini_literal_3m_80mm_up6.5'))
# corrected: solve D and pitch so the umbrella top sits 5% from the top and the frame bottom ~1.03 m (below the chest)
best = None
for D in np.arange(3.0, 6.01, 0.05):
    for thd in np.arange(0.0, 8.01, 0.1):
        th = math.radians(thd); C, h = frame(D, az, float(sys.argv[2]) if len(sys.argv) > 2 else 1.30, 80, th)
        fu, fv, _ = project(pts['ferrule'], C, h, th, 80)
        fwd, right, up = cam_axes(h, th); fpx = 80 / 36 * W; dirb = fwd + up * (-(H / 2) / fpx)
        zb = C[2] + dirb[2] / np.linalg.norm(dirb[:2]) * np.linalg.norm(head[:2] - C[:2])
        e = abs(fv.min() / H - 0.05) * 10 + abs(zb - 1.00)
        if best is None or e < best[0]: best = (e, D, th, C, h)
e, D, th, C, h = best
out.append(checks(C, h, th, 80, f'corrected_80mm_D{D:.2f}'))
for r in out: print(json.dumps(r))
if '--write' in sys.argv:
    def rot(h, th): return [90 + math.degrees(th), 0, math.degrees(h) - 90]
    sc = {}
    g = out[0]; Cg = np.array(g['cam']); hg = math.radians(g['heading_deg']); tg = math.radians(g['pitch_deg'])
    sc['CAM_S01_GEMINI_LITERAL'] = {'loc': Cg.tolist(), 'rot_deg': rot(hg, tg), 'lens_mm': 80, 'res': [1920, 1080]}
    sc['CAM_S01'] = {'loc': C.tolist(), 'rot_deg': rot(h, th), 'lens_mm': 80, 'res': [1920, 1080]}
    sc['CAM_S01_EXTENDED'] = {'loc': C.tolist(), 'rot_deg': rot(h, th), 'lens_mm': 80, 'res': [2880, 2160], 'sensor': 54.0, 'shift': [0.0, -0.1667]}
    P['shot_cameras'].update(sc); json.dump(P, open('tools/params.json', 'w'), indent=1); print('cameras written')
