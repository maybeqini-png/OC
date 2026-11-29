"""Plate camera (R01) projection, from S01_layout/tools/params.json: camera at (0,0,1.05), yaw 26.34 deg, pitch 0,
f = 1600 px at 1536x864, horizon row 440 (shift_y +8/1536). World: X along the road, Y across, Z up, metres."""
import json, math, numpy as np, os
P = json.load(open(os.path.join(os.path.dirname(__file__), '..', '..', 'S01_layout', 'tools', 'params.json')))
pc = P['plate_camera']; Wp, Hp = 1536, 864
F = pc['lens_mm'] / 36.0 * Wp; CX = Wp / 2; CY = Hp / 2 + pc['shift_y'] * Wp
yaw = math.radians(pc['yaw_deg']); CAM = np.array([0.0, 0.0, pc['height']])
FWD = np.array([math.sin(yaw), math.cos(yaw), 0.0]); RIGHT = np.array([math.cos(yaw), -math.sin(yaw), 0.0]); UP = np.array([0, 0, 1.0])
def project(p, cam=CAM):
    d = np.atleast_2d(p) - cam; z = d @ FWD
    return np.stack([CX + F * (d @ RIGHT) / z, CY - F * (d @ UP) / z], 1), z
def ray(u, v, cam=CAM):
    d = FWD + RIGHT * (u - CX) / F - UP * (v - CY) / F; return d / np.linalg.norm(d)
def ground_hit(u, v, z0=0.0):
    d = ray(u, v); t = (z0 - CAM[2]) / d[2]; return CAM + d * t
def rise_10_90(prof):
    """Sub-pixel 10%-90% rise width of a 1-D edge profile (low side first), or None."""
    lo, hi = prof[:3].mean(), prof[-3:].mean()
    if abs(hi - lo) < 0.06: return None
    p = (prof - lo) / (hi - lo)
    def cross(th):
        i = int(np.argmax(p > th))
        if i == 0: return None
        return i - 1 + (th - p[i - 1]) / max(p[i] - p[i - 1], 1e-6)
    a, b = cross(0.1), cross(0.9)
    return (b - a) if (a is not None and b is not None and b > a) else None
