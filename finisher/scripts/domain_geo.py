"""v4.1 geometry for the naijin domain (naijin.py) and the mirror-back halo (anim.HALO_*).

Every builder returns a list of (verts, faces, material key) parts for build.mesh_obj.
"""
import math
from mathutils import Matrix, Vector

from rig import box, cyl, xform
import naijin as N

V = Vector


# ----------------------------------------------------------------------------- small helpers
def strip(r_in, r_out, a0, a1, z=0.015, nseg=None):
    """Flat annular strip (ring-local XY plane) between angles a0..a1, thickness 2z."""
    if nseg is None:
        nseg = max(2, int(abs(a1 - a0) / math.radians(2.0)))
    vs = []
    for k in range(nseg + 1):
        a = a0 + (a1 - a0) * k / nseg
        c, s = math.cos(a), math.sin(a)
        for zz in (-z, z):
            vs += [(r_in * c, r_in * s, zz), (r_out * c, r_out * s, zz)]
    fs = []
    for k in range(nseg):
        b, n = 4 * k, 4 * (k + 1)
        fs += [(b + 0, n + 0, n + 1, b + 1), (b + 2, b + 3, n + 3, n + 2), (b + 0, b + 2, n + 2, n + 0), (b + 1, n + 1, n + 3, b + 3)]
    fs += [(0, 1, 3, 2), (4 * nseg, 4 * nseg + 2, 4 * nseg + 3, 4 * nseg + 1)]
    return vs, fs


def prism(poly, z=0.015):
    """Extruded convex/fan-able polygon (list of 2D points, CCW)."""
    n = len(poly)
    vs = [(x, y, -z) for x, y in poly] + [(x, y, z) for x, y in poly]
    fs = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        fs.append((i, j, n + j, n + i))
    return vs, fs


def ribbon(inner, outer, z=0.015):
    """Quad strip between two polylines of equal length."""
    n = len(inner)
    vs = []
    for (xi, yi), (xo, yo) in zip(inner, outer):
        vs += [(xi, yi, -z), (xo, yo, -z), (xi, yi, z), (xo, yo, z)]
    fs = []
    for k in range(n - 1):
        b, m = 4 * k, 4 * (k + 1)
        fs += [(b, m, m + 1, b + 1), (b + 2, b + 3, m + 3, m + 2), (b, b + 2, m + 2, m), (b + 1, m + 1, m + 3, b + 3)]
    fs += [(0, 1, 3, 2), (4 * (n - 1), 4 * (n - 1) + 2, 4 * (n - 1) + 3, 4 * (n - 1) + 1)]
    return vs, fs


def polar(r, a):
    return (r * math.cos(a), r * math.sin(a))


def ang_in(a, a0, a1):
    """a in [a0, a1) modulo 2pi."""
    t = (a - a0) % (2 * math.pi)
    return t < (a1 - a0) - 1e-9


# ----------------------------------------------------------------------------- halo: mirror back (内行花文鏡)
HALO_RING = {0: "leaves", 1: "arcs", 2: "teeth", 3: "double", 4: "rim"}   # index into anim.HALO_R (1.5 .. 8.0)
N_TEETH = 96
GAP_DEG = 6.0


def n_shard(i):
    return 4 if HALO_RING[i] == "arcs" else 6


def halo_elements(i, R, phi):
    """All pattern elements of ring i as [(centroid angle, part)] in ring-local coordinates; phi = marker angle.
    Elements that sit on the split line (marker and the opposite side) are cut in two halves."""
    kind = HALO_RING[i]
    el = []
    two_pi = 2 * math.pi
    if kind == "rim":                                         # wide flat rim + 4 nails (one at the marker)
        for q in range(36):
            a0, a1 = phi + two_pi * q / 36, phi + two_pi * (q + 1) / 36
            el.append(((a0 + a1) / 2, strip(R - 0.10, R + 0.08, a0, a1)))
        for k in range(4):
            a = phi + k * math.pi / 2
            c = V(polar(R - 0.03, a) + (0,))
            for side in (1, -1):                              # two half-domes either side of the radial line
                pts = [(c.x, c.y)]
                for m in range(9):
                    t = a + side * math.pi * m / 8.0               # half split by the radial line through the nail
                    pts.append((c.x + 0.17 * math.cos(t), c.y + 0.17 * math.sin(t)))
                if side < 0:
                    pts = [pts[0]] + pts[1:][::-1]
                el.append((a + side * 0.004, prism(pts, 0.05)))
    elif kind == "double":                                    # two thin lines with a 6 deg gap at the marker
        g = math.radians(GAP_DEG / 2)
        for q in range(36):
            a0, a1 = phi + g + (two_pi - 2 * g) * q / 36, phi + g + (two_pi - 2 * g) * (q + 1) / 36
            for rr in (R - 0.08, R + 0.08):
                el.append(((a0 + a1) / 2, strip(rr - 0.022, rr + 0.022, a0, a1)))
    elif kind == "teeth":                                     # comb band, 96 teeth, one long marker tooth
        for q in range(36):
            a0, a1 = phi + two_pi * q / 36, phi + two_pi * (q + 1) / 36
            el.append(((a0 + a1) / 2, strip(R - 0.03, R + 0.01, a0, a1)))
        for k in range(N_TEETH):
            a = phi + two_pi * k / N_TEETH
            long_ = k == 0
            r1 = R + (0.50 if long_ else 0.24)
            w = (0.07 if long_ else 0.04) / 2
            rad, tan = V(polar(1, a) + (0,)), V(polar(1, a + math.pi / 2) + (0,))
            p0, p1 = rad * (R + 0.01), rad * r1
            if k in (0, N_TEETH // 2):                        # on the split line: two half-width teeth
                for side in (1, -1):
                    pts = [p0, p0 + tan * side * w, p1 + tan * side * w, p1]
                    pts = [(p.x, p.y) for p in pts]
                    if side < 0:
                        pts = pts[::-1]
                    el.append((a + side * 0.004, prism(pts)))
            else:
                pts = [p0 - tan * w, p0 + tan * w, p1 + tan * w, p1 - tan * w]
                el.append((a, prism([(p.x, p.y) for p in pts])))
    elif kind == "arcs":                                      # 8 inward linked arcs = 8 crescents (cusps at the marker + k*45)
        for k in range(8):
            a0, a1 = phi + k * math.pi / 4, phi + (k + 1) * math.pi / 4
            inner, outer = [], []
            for m in range(25):
                u = m / 24.0
                a = a0 + (a1 - a0) * u
                b = math.sin(math.pi * u)
                outer.append(polar(R - 0.36 * b, a))
                inner.append(polar(R - 0.48 * b, a))           # a thin crescent: 12 cm at the middle, 0 at the cusps
            el.append(((a0 + a1) / 2, ribbon(inner, outer)))
    elif kind == "leaves":                                    # eight-petal flower drawn as outlines (light lines), tip at the marker
        for k in range(8):
            a = phi + k * math.pi / 4
            rad, tan = V(polar(1, a) + (0,)), V(polar(1, a + math.pi / 2) + (0,))
            for side in (1, -1):                              # each half-outline is its own element (split line safe)
                outer, inner = [], []
                for m in range(13):
                    t = m / 12.0
                    r = 0.40 + (R - 0.40) * t
                    w = 0.18 * math.sin(math.pi * t) ** 0.8
                    wi = max(0.0, w - 0.035)
                    p, q = rad * r + tan * side * w, rad * r + tan * side * wi
                    outer.append((p.x, p.y))
                    inner.append((q.x, q.y))
                el.append((a + side * 0.004, ribbon(inner, outer)))
        for side in (1, -1):                                  # knob seat = hollow ring: her head shows inside it (head halo)
            a0 = phi if side > 0 else phi - math.pi
            el.append((phi + side * (math.pi / 2), strip(0.085, 0.14, a0, a0 + math.pi, z=0.03)))
    return el


def halo_shard(i, side, j, R, phi, mk):
    """Parts of shard j on side (0 = the half CCW from the marker = world -X at the stop) of ring i."""
    n = n_shard(i)
    a0 = phi + side * math.pi + j * math.pi / n
    a1 = a0 + math.pi / n
    parts = [(vs, fs, mk) for ang, (vs, fs) in halo_elements(i, R, phi) if ang_in(ang, a0, a1)]
    return parts


def halo_marker_local(i, R, phi):
    """Ring-local point of the marker feature (for the lock check): nail / gap centre / long tooth tip / cusp / leaf tip."""
    kind = HALO_RING[i]
    r = {"rim": R - 0.03, "double": R, "teeth": R + 0.50, "arcs": R, "leaves": R}[kind]
    return V(polar(r, phi) + (0.0,))


# ----------------------------------------------------------------------------- naijin parts
def pillar_drum(s):
    h = N.PH / N.N_DRUM
    parts = [(*cyl(N.PR, N.PR, h, seg=20, axis_down=False, cz=-h / 2), "nj_pillar")]
    if s == 0:
        parts.append((*cyl(N.PR + 0.04, N.PR + 0.04, 0.22, seg=20, axis_down=False, cz=-h / 2 + 0.05), "kanagu"))
    if s == N.N_DRUM - 1:
        parts.append((*cyl(N.PR + 0.04, N.PR + 0.04, 0.22, seg=20, axis_down=False, cz=h / 2 - 0.45), "kanagu"))
    return parts


def misu_band(y0, y1, b):
    W = (y1 - y0) - 2 * N.PR - 0.12
    Hb = N.MISU_H / N.N_MISU_BAND
    parts = []
    n = 16
    pitch = Hb / n
    for k in range(n):
        zc = -(k + 0.5) * pitch
        parts.append((*box(0.025, W, pitch - 0.022, cz=zc), "misu"))
    if b == 0:
        parts.append((*box(0.05, W + 0.04, 0.32, cz=-0.16), "misu_edge"))       # mokou (top border)
        parts.append((*xform(cyl(0.05, 0.05, W + 0.3, seg=10, axis_down=False, cz=-(W + 0.3) / 2),
                             Matrix.Rotation(math.pi / 2, 4, "X")), "lattice"))      # top rail
    if b == N.N_MISU_BAND - 1:
        parts.append((*box(0.04, W + 0.02, 0.10, cz=-Hb + 0.05), "misu_edge"))
    return parts


def door_half(d, h):
    y0, y1 = N.DOOR_Y[d]
    W = (y1 - y0) - 0.08
    H = (N.DOOR_Z[1] - N.DOOR_Z[0]) / 2
    parts = []
    t = 0.12
    for zc in (-H / 2 + t / 2, H / 2 - t / 2):
        parts.append((*box(0.10, W, t, cz=zc), "lattice"))
    for yc in (-W / 2 + t / 2, W / 2 - t / 2):
        parts.append((*box(0.10, t, H, cy=yc), "lattice"))
    ny = int(W / 0.22)
    for k in range(1, ny):
        parts.append((*box(0.06, 0.035, H - t, cy=-W / 2 + k * W / ny), "lattice"))
    nz = int(H / 0.30)
    for k in range(1, nz):
        parts.append((*box(0.06, W - t, 0.035, cz=-H / 2 + k * H / nz), "lattice"))
    return parts


def east_wall_parts():
    """Solid wall above and below the doors (so the sun only comes in through the lattice). Static with the doors."""
    out = []
    for d, (y0, y1) in enumerate(N.DOOR_Y):
        out.append((f"nj_ewall{d}_lo", (*box(0.2, y1 - y0, N.DOOR_Z[0], cy=0, cz=0), "nj_wall"), V((N.DOOR_X + 0.06, (y0 + y1) / 2, N.DOOR_Z[0] / 2))))
        hh = N.PH - N.DOOR_Z[1]
        out.append((f"nj_ewall{d}_hi", (*box(0.2, y1 - y0, hh), "nj_wall"), V((N.DOOR_X + 0.06, (y0 + y1) / 2, N.DOOR_Z[1] + hh / 2))))
    return out


def ceil_cell():
    c, t = N.CELL, 0.14
    parts = []
    for yc in (-c / 2 + t / 2, c / 2 - t / 2):
        parts.append((*box(c, t, 0.24, cy=yc, cz=0.12), "coffer_frame"))
    for xc in (-c / 2 + t / 2, c / 2 - t / 2):
        parts.append((*box(t, c - 2 * t, 0.24, cx=xc, cz=0.12), "coffer_frame"))
    parts.append((*box(c - 2 * t, c - 2 * t, 0.04, cz=0.22), "coffer_panel"))
    return parts


def rope_seg():
    return [(*xform(cyl(0.13, 0.13, 1.0, seg=10, axis_down=False), Matrix.Rotation(math.pi / 2, 4, "Y")), "rope")]


def shide_parts():
    parts = []
    for k in range(4):
        dx = 0.05 if k % 2 else -0.05
        parts.append((*box(0.11, 0.008, 0.13, cx=dx, cz=-0.08 - k * 0.135), "shide"))
    return parts


def nageshi_part():
    return [(*box(2 * N.PX / 4 + 0.02, 0.22, 0.30), "wood")]


def ema_parts():
    W, H = N.EMA_W, N.EMA_H
    parts = [(*box(W, 0.06, H), "wood"),
             (*box(W + 0.12, 0.10, 0.08, cz=H / 2 + 0.04), "stand"), (*box(W + 0.12, 0.10, 0.08, cz=-H / 2 - 0.04), "stand"),
             (*box(0.08, 0.10, H, cx=-W / 2 - 0.04), "stand"), (*box(0.08, 0.10, H, cx=W / 2 + 0.04), "stand")]
    for sx in (-1, 1):                                        # little gable on top
        parts.append((*xform(box(W / 2 + 0.25, 0.16, 0.05), Matrix.Translation((sx * W / 4, 0, H / 2 + 0.28)) @ Matrix.Rotation(sx * -0.42, 4, "Y")), "stand"))
    return parts


def mirror_parts():
    return [(*cyl(N.MIRROR_R, N.MIRROR_R, 0.05, seg=40, axis_down=False, cz=-0.025), "shinkyo"),
            (*cyl(N.MIRROR_R + 0.05, N.MIRROR_R + 0.05, 0.03, seg=40, axis_down=False, cz=-0.06), "stand")]


def stand_parts():
    p = [(*box(1.5, 0.8, 0.35, cz=0.175), "stand"), (*box(0.34, 0.30, 1.10, cz=0.35 + 0.55 - 0.25), "stand")]
    for sx in (-1, 1):                                        # cloud curls either side of the mirror
        for k, (r, dx, dz) in enumerate(((0.26, 0.55, 1.05), (0.18, 0.80, 1.30), (0.14, 0.42, 1.38))):
            p.append((*xform(cyl(r, r, 0.22, seg=16, axis_down=False, cz=-0.11), Matrix.Translation((sx * dx, 0.12, dz)) @ Matrix.Rotation(math.pi / 2, 4, "X")), "stand"))
    return p


def wall_tile(w, h):
    return [(*box(w, 0.25, h), "nj_wall")]


def floor_ring(k):
    r0, r1 = N.FLOOR_R[k], N.FLOOR_R[k + 1]
    n = 96
    vs, fs = [], []
    for i in range(n):
        a = 2 * math.pi * i / n
        vs += [(r0 * math.cos(a), r0 * math.sin(a), 0.0), (r1 * math.cos(a), r1 * math.sin(a), 0.0)]
    for i in range(n):
        j = (i + 1) % n
        fs.append((2 * i, 2 * i + 1, 2 * j + 1, 2 * j))
    return [(vs, fs, "lacquer")]


def shaft_parts(d):
    """Light shafts of one lattice door: 4 narrow slits (the gaps between the lattice) extruded along the travel
    direction of the real sun light, 18 m."""
    y0, y1 = N.DOOR_Y[d]
    z0, z1 = N.DOOR_Z
    L = N.light_travel() * 18.0
    parts = []
    for k in range(4):
        yc = y0 + (y1 - y0) * (k + 0.5) / 4
        w = 0.09 + 0.03 * (k % 2)
        rect = [V((N.DOOR_X, yc - w, z0 + 0.4)), V((N.DOOR_X, yc + w, z0 + 0.4)), V((N.DOOR_X, yc + w, z1 - 0.4)), V((N.DOOR_X, yc - w, z1 - 0.4))]
        vs = [tuple(p) for p in rect] + [tuple(p + L) for p in rect]
        fs = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
        parts.append((vs, fs, "shaft"))
    return parts


def dust_part():
    return [(*box(1.0, 1.0, 1.0), "shaftdust")]


# ----------------------------------------------------------------------------- enso (stone dust, one stroke, thick -> thin)
ENSO_SEG_DEG = 15.0
N_ENSO = 25                     # 375 deg = full circle + 15 deg overshoot


def enso_seg(j, R, theta0):
    """Segment j of the stroke (absolute angles from theta0, CCW), width tapering from 6 cm to 1.2 cm."""
    a0 = theta0 + math.radians(ENSO_SEG_DEG * j)
    a1 = a0 + math.radians(ENSO_SEG_DEG)
    w0 = 0.060 - (0.060 - 0.012) * j / (N_ENSO - 1)
    w1 = 0.060 - (0.060 - 0.012) * min(j + 1, N_ENSO - 1) / (N_ENSO - 1)
    n = 6
    inner, outer = [], []
    for k in range(n + 1):
        u = k / n
        a = a0 + (a1 - a0) * u
        w = w0 + (w1 - w0) * u
        inner.append(polar(R - w / 2, a))
        outer.append(polar(R + w / 2, a))
    vs, fs = ribbon(inner, outer, z=0.0015)
    return [(vs, fs, "stonedust")]
