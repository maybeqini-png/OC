"""Umbrella hold search for the LOCKED PLATE CAMERA (R01, 37.5 mm, 1.05 m), re-run of S01_layout/tools/search_umbrella4.py.
python3 search_umbrella5.py ptsA.json ptsB.json OUT.json
ptsA = pose A (head as 11-26), ptsB = pose B (head pitched up 6 deg); in-between drawings interpolate the head points.
Every candidate is tested at tilt fractions 0, .15, .5, .85, 1 of the 10 deg back-tilt (the four drawings + start).
Pass (owner's rules): 0 px of umbrella line over the face (plate view, visible lines only), canopy/ribs/stretchers to hair
loops >= 5 cm and to hair >= 5 cm, shaft to face >= 5 cm, shaft to hair/headset >= 2.5 cm, grip hand not hidden by her body.
Hands: right (near side, 11-26) and left (far side) both searched.
"""
import json, sys, math, itertools, numpy as np, cv2
from scipy.spatial import cKDTree
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from plate import project, Wp, Hp
LAY = __file__.rsplit('/', 2)[0] + '/../S01_layout/tools/params.json'
P = json.load(open(LAY)); U = P['umbrella']; C = P['character']
A = {k: np.array(v) for k, v in json.load(open(sys.argv[1])).items()}; B = {k: np.array(v) for k, v in json.load(open(sys.argv[2])).items()}
org = np.array(C['feet_XY'] + [0.0])
R, D, L = U['rib_radius'], U['canopy_depth'], U['grip_to_apex']
def rot(axis, ang):
    axis = axis / np.linalg.norm(axis); K = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    return np.eye(3) + math.sin(ang) * K + (1 - math.cos(ang)) * K @ K
def umb(grip, apt, roll, tilt):
    a = apt - grip; a = rot(np.array([1.0, 0, 0]), -tilt) @ a; a /= np.linalg.norm(a); apex = grip + a * L
    t = np.cross(a, [0, 0, 1.0]); t /= np.linalg.norm(t); b = np.cross(a, t)
    P3 = lambda r, th, z: apex + np.outer(r * np.cos(th + roll), t) + np.outer(r * np.sin(th + roll), b) + np.outer(z, a)
    th = np.linspace(0, 2 * np.pi, 480, endpoint=False); g = 2 * np.pi / 8; d = (th % g) - g / 2
    re = R * math.cos(g / 2) / np.cos(d) - U['scallop'] * (1 - (np.abs(d) / (g / 2)) ** 2); rr = np.linspace(0, R, 80)
    ribs = np.concatenate([P3(rr, np.full(80, 2 * np.pi * (k + .5) / 8), -D * (rr / R) ** 1.7) for k in range(8)])
    st = []
    for k in range(8):
        thk = 2 * np.pi * (k + .5) / 8; e = P3(np.array([0.30]), np.array([thk]), np.array([-D * (0.30 / R) ** 1.7]))[0]; s0 = apex - a * U['runner_drop']
        st += [s0 + (e - s0) * q for q in np.linspace(0, 1, 40)]
    cr, ct = np.meshgrid(np.linspace(0.02, 1, 20) * R, np.linspace(0, 2 * np.pi, 96, endpoint=False))
    return {'rim': P3(re, th, -D * (re / R) ** 1.7), 'ribs': ribs, 'stretchers': np.array(st), 'canopy': P3(cr.ravel(), ct.ravel(), -D * (cr.ravel() / R) ** 1.7),
            'shaft': np.array([apex + a * 0.065 + (grip - apex - a * 0.065) * q for q in np.linspace(0, 1, 200)]), 'apex': apex}
FR = [0.0, 0.15, 0.5, 0.85, 1.0]
HEADK = ('face', 'eyes', 'hair', 'loops', 'headset', 'head')
heads = []
for f in FR:
    h = {k: A[k] * (1 - f) + B[k] * f for k in HEADK}
    h['tree'] = {k: cKDTree(h[k]) for k in ('face', 'hair', 'loops', 'headset')}
    fp, fz = project(np.concatenate([h['face'], h['eyes']]))
    m = np.zeros((Hp, Wp), np.uint8); cv2.fillPoly(m, [cv2.convexHull(fp.astype(np.float32)).astype(np.int32)], 1); h['facem'] = m > 0
    hp, hz = project(np.concatenate([h[k] for k in HEADK])); hm = np.zeros((Hp, Wp), np.uint8)
    cv2.fillPoly(hm, [cv2.convexHull(hp.astype(np.float32)).astype(np.int32)], 1); h['headm'] = hm > 0; h['hd'] = float(np.median(hz))
    heads.append(h)
bodyp, bodyz = project(np.concatenate([A['body'], A['hair']]))
def mind(tree, pts): return float(tree.query(pts)[0].min())
FAIL = {}; res = []
grid = []
for side in ('R', 'L'):
    sx = 1 if side == 'L' else -1
    for gx, gy, gz, lat, back, roll in itertools.product([0.09, 0.12, 0.15], [-0.20, -0.16, -0.12], [1.14, 1.18, 1.22], [-0.06, -0.03, 0.0], [0.04, 0.10, 0.16, 0.22], [0, 11.25, 22.5, 33.75]):
        grid.append((side, sx * gx, gy, gz, sx * lat, back, roll))
for side, gx, gy, gz, lat, back, roll in grid:
    grip = org + np.array([gx, gy, gz]); apt = org + np.array([gx + lat, gy + back, gz + 0.88])
    worst = {}; ok = True; face_px = 0
    for f, h in zip(FR, heads):
        u = umb(grip, apt, math.radians(roll), math.radians(10 * f))
        canp = np.concatenate([u['canopy'], u['ribs'], u['rim'], u['stretchers']])
        cl = {'canopy_loops': mind(h['tree']['loops'], canp), 'canopy_hair': mind(h['tree']['hair'], canp),
              'shaft_face': mind(h['tree']['face'], u['shaft']), 'shaft_hair': mind(h['tree']['hair'], u['shaft']),
              'shaft_headset': mind(h['tree']['headset'], u['shaft']), 'shaft_loops': mind(h['tree']['loops'], u['shaft'])}
        for k, v in cl.items(): worst[k] = min(worst.get(k, 9), v)
        why = [k for k, lim in (('canopy_loops', .05), ('canopy_hair', .05), ('shaft_face', .05), ('shaft_hair', .025), ('shaft_headset', .025), ('shaft_loops', .05)) if cl[k] < lim]
        if why: FAIL[why[0]] = FAIL.get(why[0], 0) + 1; ok = False; break
        n = 0
        for k in ('rim', 'ribs', 'stretchers', 'shaft'):
            p, z = project(u[k]); xi = np.clip(p[:, 0].astype(int), 0, Wp - 1); yi = np.clip(p[:, 1].astype(int), 0, Hp - 1)
            vis = ~((z > h['hd']) & h['headm'][yi, xi])
            n += int((vis & h['facem'][yi, xi]).sum())
        face_px = max(face_px, n)
        if n: FAIL['face_px'] = FAIL.get('face_px', 0) + 1; ok = False; break
    if not ok: continue
    gp, gzc = project(grip[None]); d = np.hypot(*(bodyp - gp).T); hidden = int(((d < 4) & (bodyz < gzc[0] - 0.03)).sum())
    if hidden: FAIL['hand_hidden'] = FAIL.get('hand_hidden', 0) + 1; continue
    u0 = umb(grip, apt, math.radians(roll), 0.0); sp, _ = project(u0['shaft'])
    lean = math.degrees(math.atan2(sp[0, 0] - sp[-1, 0], sp[-1, 1] - sp[0, 1]))
    fp, _ = project(np.concatenate([heads[0]['face'], heads[0]['eyes']])); dist2d = float(np.min(np.hypot(*(sp[:, None, :] - fp[None]).transpose(2, 0, 1)))) * 1.25
    res.append({'hand': side, 'grip_local': [round(gx, 3), gy, gz], 'apex_local': [round(gx + lat, 3), round(gy + back, 3), round(gz + 0.88, 3)], 'roll_deg': roll,
                'lean_deg_screen': round(lean, 1), 'shaft_to_face_px_1080': round(dist2d, 1), 'min_3d_m': {k: round(v, 3) for k, v in worst.items()}})
# rank: biggest loop/hair clearance through the whole tilt, shaft near vertical on screen, shaft not hugging the face
for r in res:
    w = r['min_3d_m']; r['score'] = round(min(w['canopy_loops'], 0.15) * 40 + min(w['canopy_hair'], 0.15) * 20 + min(r['shaft_to_face_px_1080'], 30) * 0.05 - abs(r['lean_deg_screen']) * 0.05, 3)
res.sort(key=lambda r: -r['score'])
json.dump({'tested': len(grid), 'passed': len(res), 'fails_first_reason': FAIL, 'top': res[:20],
           'best_per_hand': {s: next((r for r in res if r['hand'] == s), None) for s in ('R', 'L')}}, open(sys.argv[3], 'w'), indent=1)
print(len(grid), 'tested', len(res), 'pass; fails', FAIL)
for s in ('R', 'L'):
    print(s, next((r for r in res if r['hand'] == s), None))
