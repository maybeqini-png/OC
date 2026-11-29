"""Extra T1 checks: sub-pixel sole contact per drawing; 8-bit plate change between frames in the final 1920x1080 output
(rain-off, burn-in off) outside her/umbrella/reflection/shadow layers. Appends to checks/t1_checks.json."""
import sys, os, json, numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); sys.argv = ['t1_comp.py', '-', '--norain']; sys.path.insert(0, HERE)
import t1_comp as T
from plate import project
os.chdir(os.path.dirname(HERE)); R = json.load(open('checks/t1_checks.json'))
for s in T.ST: T.load_state(s)
sole = {}
for s in T.ST:
    pts = np.array(json.load(open(f'layers/{s}/points.json'))['shoes']); p, _ = project(pts[pts[:, 2] < 0.004]); a = T.LAYER[s]['a']
    errs = []
    for u, v in p:
        c = int(u)
        if not (0 <= c < 1536): continue
        col = a[600:720, c]; rr = np.where((col[:-1] >= 0.5) & (col[1:] < 0.5))[0]
        if not len(rr): continue
        r = rr[-1]; edge = 600 + r + 0.5 + (col[r] - 0.5) / max(col[r] - col[r + 1], 1e-6)   # 50% crossing, pixel centres at +0.5
        errs.append(edge - v)
    e = np.array(errs); sole[s] = dict(cols=len(e), mean_px1536=round(float(e.mean()), 3), max_abs_px1080=round(float(np.abs(e).max() * 1.25), 3))
R['soles']['subpixel_edge_vs_ground_contact'] = sole
fx = np.zeros((864, 1536), np.uint8)
for s in T.ST:
    L = T.LAYER[s]
    for m in (L['a'], L['ma'], L['sh'], L['ub'][1], L['uf'][1]): fx |= (m > 1e-4).astype(np.uint8)
fx = cv2.resize(cv2.dilate(fx, np.ones((9, 9), np.uint8)), (1920, 1080), interpolation=cv2.INTER_NEAREST) > 0
prev = None; changed = 0; mx = 0
for n in range(1, T.CUT):
    f = T.finish(T.s01_frame(n), n, burn_in=False).astype(int)
    if prev is not None: d = np.abs(f - prev).max(-1)[~fx]; changed = max(changed, int((d > 0).sum())); mx = max(mx, int(d.max()))
    prev = f
R['plate_static_8bit'] = dict(frames=f'F0001-F{T.CUT-1:04d}', output='1920x1080 rain-off, no burn-in', excluded='her, umbrella, reflection, shadow layers dilated 4 px',
                              max_level_change=mx, max_pixels_changed_between_two_frames=changed)
R['cut']['note'] = 'head_height_px = height of the hair+face mask (IDs 21,25) in the 1536 grid'
json.dump(R, open('checks/t1_checks.json', 'w'), indent=1, ensure_ascii=False)
print(json.dumps(sole), R['plate_static_8bit'])
