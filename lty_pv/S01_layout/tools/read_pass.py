"""Decode the ID / depth PNGs written by render_view.py (PNG stores sRGB-encoded values)."""
import numpy as np, cv2
def _lin(v):
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)
def read_id(path):
    a = cv2.imread(path, cv2.IMREAD_UNCHANGED)[..., 2].astype(np.float64) / 65535.0
    return np.round(_lin(a) * 255).astype(int)
def read_depth(path):
    a = cv2.imread(path, cv2.IMREAD_UNCHANGED)[..., 2].astype(np.float64) / 65535.0
    return _lin(a) * 100.0
