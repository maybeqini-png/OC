"""Key the chroma-green drawing and register it to the 3D pose guide by the head (similarity: scale + translation)."""
import numpy as np, cv2, json, sys
src = sys.argv[1]; out = sys.argv[2]
G = cv2.imread('gen/guide_flat_S01.png'); gk = (np.abs(G.astype(int) - [64, 177, 0]).sum(2) > 60)     # guide: BGR of #00B140
Hg, Wg = gk.shape
def key(img):
    b, g, r = [img[..., i].astype(np.float32) for i in range(3)]
    d = g - np.maximum(r, b)                                     # greenness
    a = np.clip(1.0 - (d - 30) / 60.0, 0, 1)                      # 30..90 -> opaque..transparent
    return a
N = cv2.imread(src); a = key(N); Hn, Wn = a.shape
# head band in the guide: from loops top to the chin row (from the head/face colours)
rows = np.where(gk.any(1))[0]; gtop = rows.min()
skin = (np.abs(G.astype(int) - [220, 230, 248]).sum(2) < 40)
face_rows = np.where(skin[:, :int(Wg * 0.5)].any(1))[0]
gchin = int(np.percentile(face_rows[face_rows < gtop + 400], 98)) if len(face_rows) else gtop + 250
band_g = gk.copy(); band_g[gchin:] = False
best = None
mn = (a > 0.5)
for s in np.linspace(0.25, 0.5, 51):
    m = cv2.resize(mn.astype(np.uint8), (int(Wn * s), int(Hn * s)), interpolation=cv2.INTER_AREA) > 0
    rr = np.where(m.any(1))[0]; ntop = rr.min()
    for dx in range(-60, 61, 4):
        cxg = np.where(band_g.any(0))[0].mean() if band_g.any() else Wg * 0.3
        tx = int(cxg - np.where(m[:int(gchin - gtop + ntop)].any(0))[0].mean()) + dx
        ty = gtop - ntop
        canvas = np.zeros((Hg, Wg), bool)
        y0, x0 = max(0, ty), max(0, tx); y1, x1 = min(Hg, ty + m.shape[0]), min(Wg, tx + m.shape[1])
        if y1 <= y0 or x1 <= x0: continue
        canvas[y0:y1, x0:x1] = m[y0 - ty:y1 - ty, x0 - tx:x1 - tx]
        cb = canvas.copy(); cb[gchin:] = False
        iou = (cb & band_g).sum() / max(1, (cb | band_g).sum())
        if best is None or iou > best[0]: best = (iou, s, tx, ty)
iou, s, tx, ty = best
print(json.dumps({'iou_head': round(float(iou), 3), 'scale': round(float(s), 4), 'tx': int(tx), 'ty': int(ty), 'guide_head_top': int(gtop), 'guide_chin': int(gchin)}))
# write the registered RGBA at frame size (character layer) and an overlay check
rgba = np.dstack([N, (a * 255).astype(np.uint8)])
M = np.float32([[s, 0, tx], [0, s, ty]])
reg = cv2.warpAffine(rgba, M, (Wg, Hg), flags=cv2.INTER_AREA, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
cv2.imwrite(out, reg)
ov = G.copy(); al = reg[..., 3:4] / 255.0; ov = (ov * (1 - al * 0.6) + reg[..., :3] * al * 0.6).astype(np.uint8)
cv2.line(ov, (0, gchin), (Wg, gchin), (0, 0, 255), 2); cv2.imwrite(out.replace('.png', '_check.jpg'), ov)
json.dump({'scale': float(s), 'tx': int(tx), 'ty': int(ty), 'iou_head': float(iou)}, open(out.replace('.png', '.json'), 'w'))
