"""2D 'visual merge' check in a shot: visible umbrella lines (ribs, rim, shaft, handle, canopy seams/outline that are
not occlusion edges) that fall inside or hug the hair loops (holes included) or the eye band.
usage: merge_check.py ID_ALL ID_NO_UMBRELLA [OUT_VIS.png]"""
import sys, numpy as np, cv2
sys.path.insert(0, 'tools'); from read_pass import read_id
ida = read_id(sys.argv[1]); idn = read_id(sys.argv[2]); H, W = ida.shape
char = np.isin(ida, [20, 21, 22, 23, 24, 25, 26])
can = ida == 30
ce = np.zeros_like(can)
for dy, dx in ((1, 0), (0, 1), (-1, 0), (0, -1)):
    nb = np.roll(np.roll(ida, dy, 0), dx, 1)
    ce |= can & (nb != 30) & ~np.isin(nb, [20, 21, 22, 23, 24, 25, 26])
lines = np.isin(ida, [31, 32, 33]) | ce
def hull(mask):
    out = np.zeros(mask.shape, np.uint8)
    cs, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for c in cs: cv2.fillPoly(out, [cv2.convexHull(c)], 1)
    return out.astype(bool)
loops = hull(idn == 22)
face = idn == 25; ys, xs = np.where(face)
eyes = face & (np.arange(H)[:, None] > ys.min() + 0.25 * (ys.max() - ys.min())) & (np.arange(H)[:, None] < ys.min() + 0.6 * (ys.max() - ys.min()))
def band(mask, r): return cv2.dilate(mask.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))).astype(bool)
r = int(round(0.012 * W))                       # ~23 px at 1920: lines closer than this read as touching
res = {'band_px': r, 'lines_in_loops_or_holes': int((lines & loops).sum()), 'lines_hugging_loops': int((lines & band(loops, r) & ~loops).sum()),
       'lines_near_eyes': int((lines & band(eyes, 2 * r)).sum())}
dt = cv2.distanceTransform((~loops).astype(np.uint8), cv2.DIST_L2, 5); res['min_line_to_loops_px'] = round(float(dt[lines].min()), 1)
dt = cv2.distanceTransform((~eyes).astype(np.uint8), cv2.DIST_L2, 5); res['min_line_to_eyes_px'] = round(float(dt[lines].min()), 1)
print(res)
if len(sys.argv) > 3:
    vis = np.full((H, W, 3), 235, np.uint8); vis[char] = (180, 180, 180); vis[loops] = (120, 120, 255); vis[eyes] = (120, 220, 120)
    vis[band(loops, r) & ~loops] = (200, 200, 255); vis[lines] = (30, 30, 30); vis[lines & band(loops, r)] = (0, 0, 255); vis[lines & band(eyes, 2 * r)] = (0, 0, 255)
    cv2.imwrite(sys.argv[3], vis)
