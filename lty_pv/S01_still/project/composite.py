"""S01 still composite: projected approved street (DOF) + 3D umbrella layers + registered drawing of Luo Tianyi.
python3 composite.py OUT_PREFIX [--grade 1] ; writes OUT_PREFIX.png, OUT_PREFIX_layers/*.png, OUT_PREFIX.psd
Depth order comes from the 3D scene (umbrella depth vs the character's depth); nothing is hidden with blur/glow/rain."""
import sys, json, numpy as np, cv2, OpenEXR
from skimage.morphology import skeletonize
OUT = sys.argv[1]; GEN = '../gen/'
W, H = 1920, 1080
def exr(path, ch=0):
    a = OpenEXR.File(path).channels()['RGBA'].pixels
    return a[..., ch] if ch is not None else a
def down(a):  # 2x -> 1x area average
    return cv2.resize(a.astype(np.float32), (W, H), interpolation=cv2.INTER_AREA)
bg = cv2.cvtColor(cv2.imread('S01_bg_projected.png'), cv2.COLOR_BGR2RGB).astype(np.float32) / 255

# ---------------- character: key, protect interior, despill, register
N = cv2.cvtColor(cv2.imread(GEN + 'nbpro.png'), cv2.COLOR_BGR2RGB).astype(np.float32)
r, g, b = N[..., 0], N[..., 1], N[..., 2]
d = g - np.maximum(r, b)
a = np.clip(1.0 - (d - 30) / 60.0, 0, 1)
bgmask = (a < 0.5).astype(np.uint8)
nlab, lab = cv2.connectedComponents(bgmask)
border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])))
outer = np.isin(lab, [l for l in border if l != 0]) & (bgmask > 0)          # green connected to the border = real background
chroma = (np.abs(r - 0) + np.abs(g - 177) + np.abs(b - 64)) < 75             # pure screen green anywhere (loop holes, gaps under hair)
outer = outer | cv2.morphologyEx(chroma.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)).astype(bool)
near = cv2.dilate(outer.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
alpha = np.where(near, a, 1.0); alpha[outer] = 0
edge = near & (alpha > 0)
g2 = np.where(edge, np.minimum(g, np.maximum(r, b) + 4), g); N = np.dstack([r, g2, b])
reg = json.load(open(GEN + 'nbpro_reg.json')); s = reg['scale']; tx, ty = reg['tx'], reg['ty'] + 12
sw, sh = int(round(N.shape[1] * s)), int(round(N.shape[0] * s))
pm = cv2.resize(N * alpha[..., None], (sw, sh), interpolation=cv2.INTER_AREA); al = cv2.resize(alpha, (sw, sh), interpolation=cv2.INTER_AREA)
C = np.zeros((H, W, 3), np.float32); A = np.zeros((H, W), np.float32)
y0, x0 = max(0, ty), max(0, tx); y1, x1 = min(H, ty + sh), min(W, tx + sw)
C[y0:y1, x0:x1] = pm[y0 - ty:y1 - ty, x0 - tx:x1 - tx] / 255; A[y0:y1, x0:x1] = al[y0 - ty:y1 - ty, x0 - tx:x1 - tx]
# extend the cut at the drawing's bottom edge to the frame edge (repeat last rows; <= 13 px)
last = y1 - 1
if last < H - 1:
    C[last + 1:] = C[last:last + 1]; A[last + 1:] = A[last:last + 1]
col = np.where(A[..., None] > 1e-4, C / np.maximum(A[..., None], 1e-4), 0)      # un-premultiply

# ---------------- light / colour match to the overcast street (white point of the plate: wall, white line, sky)
grade = '--nograde' not in sys.argv
if grade:
    lum = col @ np.array([0.299, 0.587, 0.114], np.float32)
    sat_keep = 0.92
    col = lum[..., None] + (col - lum[..., None]) * sat_keep
    white_t = np.array([0.885, 0.905, 0.945], np.float32); black_t = np.array([0.075, 0.085, 0.115], np.float32)
    col = black_t + col * (white_t - black_t)
    # cool the shadow tones a little more than the lights (overcast sky fill)
    shadow = np.clip(1.0 - lum / 0.62, 0, 1)[..., None]
    col = col + shadow * np.array([-0.012, -0.004, 0.02], np.float32)
col = np.clip(col, 0, 1)

# ---------------- umbrella passes (2x) and depth ordering
uid = np.rint(exr(GEN + 'umb_id.exr')).astype(np.int32); udep = exr(GEN + 'umb_depth.exr'); unrm = exr(GEN + 'umb_normal.exr', None)[..., :3]
cid = np.rint(exr(GEN + 'char_id.exr')).astype(np.int32); cdep = exr(GEN + 'char_depth.exr')
mann = cid > 0
_, labels = cv2.distanceTransformWithLabels((~mann).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
ys, xs = np.where(mann); idx_depth = np.zeros(labels.max() + 1, np.float32)
lbl_at = labels[ys, xs]; idx_depth[lbl_at] = cdep[ys, xs]
cdep_f = idx_depth[labels]                                      # character depth extended to the drawn silhouette
front2 = (uid > 0) & (udep < cdep_f - 0.01)
canopy2 = uid == 30; ribs2 = uid == 31; shaft2 = uid == 32
# lines: thin the rib/rim tubes to a hairline, then give them an anime line width (~2.2 px at 1x)
sk = skeletonize(ribs2)
def stroke(mask2, rad):
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * rad + 1, 2 * rad + 1))
    m = cv2.dilate(mask2.astype(np.uint8), k).astype(np.float32); return np.clip(down(cv2.GaussianBlur(m, (3, 3), 0)), 0, 1)
dep_head = float(np.median(cdep[cid == 25])) if (cid == 25).any() else float(np.median(cdep[mann]))
far2 = udep > dep_head + 0.05
line_near = stroke(sk & ~far2, 2); line_far = stroke(sk & far2, 1)
# shaft: two-tone rod with outline (key light from upper right, camera space)
Lc = np.array([0.55, 0.55, 0.63], np.float32); Lc /= np.linalg.norm(Lc)
ndl = (unrm @ Lc)
SHAFT_ERODE = 4   # anime simplification: draw the 15 mm shaft ~10 px wide instead of 18 px
shaft2 = cv2.erode(shaft2.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * SHAFT_ERODE + 1, 2 * SHAFT_ERODE + 1))).astype(bool)
shaft_a = np.clip(down(shaft2.astype(np.float32)), 0, 1)
shaft_lit = np.clip(down((shaft2 & (ndl > 0.15)).astype(np.float32)), 0, 1)
sh_edge = cv2.morphologyEx(shaft2.astype(np.uint8), cv2.MORPH_GRADIENT, np.ones((5, 5), np.uint8)) > 0
shaft_line = np.clip(down(sh_edge.astype(np.float32)), 0, 1)
# canopy film: faint milky vinyl, brighter where it faces the sky, a soft crescent highlight near the top
can_a = np.clip(down(canopy2.astype(np.float32)), 0, 1)
up_face = np.clip(down((unrm[..., 1] * canopy2).astype(np.float32)), -1, 1)
film_alpha = can_a * (0.045 + 0.035 * np.clip(up_face, 0, 1))
rimband = cv2.dilate((uid == 31).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
spec = np.clip(down(((ndl > 0.93) & canopy2 & ~rimband).astype(np.float32)), 0, 1) * 0.10 + np.clip(down((rimband & canopy2).astype(np.float32)), 0, 1) * 0.10
front = np.clip(down(front2.astype(np.float32)), 0, 1)
film_col = np.array([0.93, 0.96, 0.99], np.float32)
LINE_N = np.array([0.24, 0.27, 0.34], np.float32); LINE_F = np.array([0.42, 0.46, 0.53], np.float32)
SH_LIT = np.array([0.74, 0.77, 0.82], np.float32); SH_DK = np.array([0.47, 0.51, 0.58], np.float32)
def umbrella_layer(sel):
    """RGBA of the umbrella parts selected by the per-pixel weight `sel` (front or back)."""
    rgb = np.zeros((H, W, 3), np.float32); a = np.zeros((H, W), np.float32)
    def over(c, al):
        nonlocal rgb, a
        al = al * sel; rgb = rgb * (1 - al[..., None]) + c * al[..., None]; a = a + al * (1 - a)
    over(film_col, film_alpha); over(np.ones(3, np.float32), spec * can_a)
    over(LINE_F, line_far * 0.85); over(LINE_N, line_near)
    shade = np.where(shaft_lit[..., None] > 0.5, SH_LIT, SH_DK); over(shade, shaft_a); over(LINE_N, shaft_line * shaft_a)
    return rgb, a
# premultiplied-style "over" for layers (rgb already premultiplied by construction)
ub_rgb, ub_a = umbrella_layer(1 - front); uf_rgb, uf_a = umbrella_layer(front)
def comp(base, rgb, a): return base * (1 - a[..., None]) + rgb
out = comp(bg, ub_rgb, ub_a)
out = out * (1 - A[..., None]) + col * A[..., None]
out = comp(out, uf_rgb, uf_a)
out8 = (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)
cv2.imwrite(OUT + '.png', cv2.cvtColor(out8, cv2.COLOR_RGB2BGR))
# ---------------- layers + PSD
import os
from PIL import Image
os.makedirs(OUT + '_layers', exist_ok=True)
def rgba_img(rgb_pm, a):
    un = np.where(a[..., None] > 1e-4, rgb_pm / np.maximum(a[..., None], 1e-4), 0)
    return Image.fromarray(np.dstack([(np.clip(un, 0, 1) * 255).astype(np.uint8), (np.clip(a, 0, 1) * 255).astype(np.uint8)]), 'RGBA')
L = [('01_background_projected_plate', Image.fromarray((np.clip(bg, 0, 1) * 255).astype(np.uint8)).convert('RGBA')),
     ('02_umbrella_behind_character', rgba_img(ub_rgb, ub_a)), ('03_luo_tianyi', rgba_img(col * A[..., None], A)),
     ('04_umbrella_in_front', rgba_img(uf_rgb, uf_a))]
for n, im in L: im.save(f'{OUT}_layers/{n}.png')
from psd_tools import PSDImage
from psd_tools.api.layers import PixelLayer
psd = PSDImage.new(mode='RGB', size=(W, H))
for n, im in L: psd.append(PixelLayer.frompil(im, psd, n, 0, 0))
psd.save(OUT + '.psd')
print('composite written', OUT)
