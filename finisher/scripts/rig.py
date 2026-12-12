"""Segmented mannequin: mesh construction, FK/IK solver, pose blending.

Character base frame: origin on the ground under the character, +Y forward, +X right, +Z up.
All segments are rigid, unparented objects; the solver returns a world matrix per segment,
which build.py keys directly (stepped / CONSTANT interpolation).
"""
import math
from mathutils import Matrix, Vector, Quaternion, Euler

D2R = math.pi / 180.0


def V(*a):
    if len(a) == 1:
        return Vector(a[0])
    return Vector(a)


# ----------------------------------------------------------------------------- mesh primitives
# Each primitive returns (verts, faces) in segment-local space.

def box(sx, sy, sz, cx=0.0, cy=0.0, cz=0.0, taper=1.0):
    """Box; 'taper' scales the top (+Z) face in X/Y."""
    hx, hy, hz = sx / 2, sy / 2, sz / 2
    vs = []
    for z, t in ((-hz, 1.0), (hz, taper)):
        for x, y in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)):
            vs.append((cx + x * t, cy + y * t, cz + z))
    fs = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return vs, fs


def cyl(r1, r2, length, seg=12, axis_down=True, cx=0.0, cy=0.0, cz=0.0, sx=1.0, sy=1.0):
    """Tapered cylinder from z=0 (radius r1) to z=-length (radius r2) (or +length). Normals fixed later."""
    sgn = -1.0 if axis_down else 1.0
    vs = []
    for z, r in ((0.0, r1), (sgn * length, r2)):
        for i in range(seg):
            a = 2 * math.pi * i / seg
            vs.append((cx + math.cos(a) * r * sx, cy + math.sin(a) * r * sy, cz + z))
    fs = [(i, (i + 1) % seg, seg + (i + 1) % seg, seg + i) for i in range(seg)]
    fs.append(tuple(range(seg)))
    fs.append(tuple(range(2 * seg - 1, seg - 1, -1)))
    return vs, fs


def ellipsoid(rx, ry, rz, cx=0.0, cy=0.0, cz=0.0, nu=16, nv=10):
    vs = [(cx, cy, cz - rz)]
    for j in range(1, nv):
        th = math.pi * j / nv - math.pi / 2
        for i in range(nu):
            ph = 2 * math.pi * i / nu
            vs.append((cx + rx * math.cos(th) * math.cos(ph), cy + ry * math.cos(th) * math.sin(ph), cz + rz * math.sin(th)))
    vs.append((cx, cy, cz + rz))
    fs = []
    for i in range(nu):
        fs.append((0, 1 + (i + 1) % nu, 1 + i))
    for j in range(nv - 2):
        for i in range(nu):
            a = 1 + j * nu + i
            b = 1 + j * nu + (i + 1) % nu
            fs.append((a, b, b + nu, a + nu))
    top = len(vs) - 1
    base = 1 + (nv - 2) * nu
    for i in range(nu):
        fs.append((base + i, base + (i + 1) % nu, top))
    return vs, fs


def torus(R, r, nu=48, nv=8):
    vs, fs = [], []
    for i in range(nu):
        a = 2 * math.pi * i / nu
        for j in range(nv):
            b = 2 * math.pi * j / nv
            vs.append(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b)))
    for i in range(nu):
        for j in range(nv):
            a = i * nv + j
            b = ((i + 1) % nu) * nv + j
            c = ((i + 1) % nu) * nv + (j + 1) % nv
            d = i * nv + (j + 1) % nv
            fs.append((a, b, c, d))
    return vs, fs


def merge(*parts):
    vs, fs = [], []
    for pv, pf in parts:
        off = len(vs)
        vs.extend(pv)
        fs.extend(tuple(i + off for i in f) for f in pf)
    return vs, fs


def xform(part, m):
    pv, pf = part
    return [tuple(m @ Vector(v)) for v in pv], pf


# ----------------------------------------------------------------------------- character definition
class CharDef:
    """Proportions for a segmented mannequin. s = global scale (hero 1.0 -> 1.60 m)."""

    def __init__(self, name, s=1.0, thick=1.0, k=1.0, head_rel=1.0):
        # s: bone scale; k: scale applied to pose targets (pel / feet / hands, authored in 1.60 m units);
        # head_rel: extra uniform scale on the head segment (bigger head = fewer heads tall)
        self.name, self.s, self.t, self.k, self.head_rel = name, s, thick, k, head_rel
        self.hip_off = 0.09 * s * (1 + 0.25 * (thick - 1))
        self.hip_z = -0.04 * s
        self.spine_off = 0.08 * s
        self.neck_off = 0.40 * s
        self.sh_x = 0.19 * s * (1 + 0.3 * (thick - 1))
        self.sh_z = 0.34 * s
        self.upper_arm = 0.27 * s
        self.forearm = 0.24 * s
        self.thigh = 0.38 * s
        self.shin = 0.36 * s
        self.ankle_h = 0.06 * s
        self.foot_fwd = 0.05 * s
        self.stand_pel = (self.thigh + self.shin + self.ankle_h) - self.hip_z  # 0.84*s


HERO_S = 0.852                     # v4: XIYIN 1.40 m (poses were authored for the 1.60 m mannequin)
HERO_HEAD_REL = 1.165              # bigger head -> ~5.5 heads tall
HERO = CharDef("hero", HERO_S, 1.0, k=HERO_S, head_rel=HERO_HEAD_REL)
ENEMY = CharDef("enemy", 1.5, 1.35)

# scabbard frame (pelvis-local) for the hero: mouth position and blade-tip direction
SCAB_MOUTH = Vector((-0.21, 0.15, 0.02))       # v4.1 fix: 4 cm out / 2 cm forward so the koiguchi clears the 1.40 m body's obi (no clipping)
SCAB_DIR = Vector((-0.30, -1.0, -0.50)).normalized()   # angled outward so it clears the left thigh   # from mouth toward the scabbard tip (backward-down)
SWORD_BLADE = 0.75
SWORD_HILT = 0.25
TSUBA_R = 0.048     # tsuba: round disc with real thickness (wrap-up item 4)
TSUBA_T = 0.012
GRIP_R = -0.06      # right-hand grip point along sword local Z (tsuba at 0, blade +Z)
GRIP_L = -0.17


def frame_from(zdir, yhint):
    """Rotation matrix whose local +Z = zdir and local +Y ~ yhint."""
    z = Vector(zdir).normalized()
    y = Vector(yhint)
    y = (y - z * y.dot(z))
    if y.length < 1e-6:
        y = Vector((0, 0, 1)) if abs(z.z) < 0.9 else Vector((0, 1, 0))
        y = (y - z * y.dot(z))
    y.normalize()
    x = y.cross(z)
    m = Matrix((x, y, z)).transposed()
    return m


def frame_down(down_dir, yhint):
    """Rotation whose local -Z points along down_dir (limb segments), +Y ~ yhint."""
    return frame_from(-Vector(down_dir), yhint)


def eul(d):
    return Euler((d[0] * D2R, d[1] * D2R, d[2] * D2R), "XYZ").to_matrix()


def two_bone(a, target, l1, l2, pole):
    """Return (mid joint position, end position actually reached, reach_error)."""
    a = Vector(a)
    t = Vector(target)
    d_vec = t - a
    d = d_vec.length
    maxd = (l1 + l2) * 0.9995
    mind = abs(l1 - l2) * 1.001 + 1e-4
    err = 0.0
    if d > maxd:
        err = d - maxd
        d = maxd
    if d < mind:
        d = mind
    u = d_vec.normalized() if d_vec.length > 1e-8 else Vector((0, 0, -1))
    p = Vector(pole)
    p = p - u * p.dot(u)
    if p.length < 1e-6:
        p = Vector((0, 1, 0)) - u * u.y
    p.normalize()
    cos_a = (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d)
    cos_a = max(-1.0, min(1.0, cos_a))
    sa = math.sqrt(max(0.0, 1 - cos_a * cos_a))
    mid = a + l1 * (cos_a * u + sa * p)
    end = a + u * d
    return mid, end, err


# ----------------------------------------------------------------------------- pose helpers
DEFAULTS = {
    "base": (0.0, 0.0, 0.0), "yaw": 0.0, "pitch": 0.0, "roll": 0.0,
    "pel": None, "pel_rot": (0.0, 0.0, 0.0),
    "spine": (0.0, 0.0, 0.0), "head": (0.0, 0.0, 0.0),
    "lf": (-0.11, 0.0, 0.0, 6.0), "rf": (0.11, 0.0, 0.0, -6.0),
    "lf_pitch": 0.0, "rf_pitch": 0.0,
    "rh": (0.25, 0.04, 0.78), "rh_dir": (0.0, 0.5, -0.86), "rh_up": (1.0, 0.0, 0.0),
    "lh": (-0.25, 0.04, 0.78), "lh_dir": (0.0, 0.5, -0.86), "lh_up": (-1.0, 0.0, 0.0),
    "r_pole": (0.5, -0.6, -0.5), "l_pole": (-0.5, -0.6, -0.5),
    "lk_pole": None, "rk_pole": None,
    "blink": 0.0, "thumb": 0.0, "scab_yaw": 0.0, "scab_pitch": 0.0, "scab_off": (0.0, 0.0, 0.0), "lh_scab_z": 0.05, "mouth": 0.0, "hair": 0.0, "hair_wind": 0.0,
    "visible": 1.0,
    # v4 XIYIN secondary parts (xiyin.py)
    "ear_l": 0.0, "ear_r": 0.0, "ear_flat": 0.0, "ear_ika": 0.0, "tail_amp": 10.0, "tail_curl": 35.0, "tail_ph": 0.0,
    "sleeve": 0.0, "tasuki": 0.0, "beads": 9.0, "eye_open": 0.0,
}

VEC_KEYS = ["base", "scab_off", "pel", "pel_rot", "spine", "head", "lf", "rf", "rh", "rh_dir", "rh_up", "lh", "lh_dir", "lh_up",
            "r_pole", "l_pole", "lk_pole", "rk_pole"]
SCALAR_KEYS = ["ear_l", "ear_r", "ear_flat", "ear_ika", "tail_amp", "tail_curl", "tail_ph", "sleeve", "tasuki", "beads", "eye_open",
               "mouth", "scab_yaw", "scab_pitch", "lh_scab_z", "yaw", "pitch", "roll", "lf_pitch", "rf_pitch", "blink", "thumb", "hair", "hair_wind", "visible"]


def P(cd, **kw):
    p = dict(DEFAULTS)
    p["pel"] = (0.0, 0.0, cd.stand_pel / cd.k)      # pose units (scaled by cd.k in solve)
    s = cd.s / cd.k
    # scale default limb placements for the character
    for k in ("lf", "rf"):
        x, y, z, yw = DEFAULTS[k]
        p[k] = (x * s * (1 + 0.25 * (cd.t - 1)), y * s, z, yw)
    for k in ("rh", "lh"):
        x, y, z = DEFAULTS[k]
        p[k] = (x * s * (1 + 0.3 * (cd.t - 1)), y * s, z * s)
    p.update(kw)
    return p


def mix(a, b, t):
    """Blend two pose dicts (t=0 -> a, 1 -> b). Non-numeric/None keys switch at t>=0.5."""
    out = {}
    for k in a:
        va, vb = a[k], b.get(k, a[k])
        if va is None or vb is None:
            out[k] = va if t < 0.5 else vb
        elif isinstance(va, (int, float)):
            out[k] = va + (vb - va) * t
        elif isinstance(va, (tuple, list)):
            out[k] = tuple(x + (y - x) * t for x, y in zip(va, vb))
        else:
            out[k] = va if t < 0.5 else vb
    for k in b:
        if k not in out:
            out[k] = b[k]
    return out


def ease(t, kind="io"):
    t = max(0.0, min(1.0, t))
    if kind == "lin":
        return t
    if kind == "in":
        return t * t
    if kind == "out":
        return 1 - (1 - t) * (1 - t)
    if kind == "out3":
        return 1 - (1 - t) ** 3
    if kind == "in3":
        return t ** 3
    if kind == "step":
        return 0.0 if t < 1 else 1.0
    return t * t * (3 - 2 * t)


def track(keys, f):
    """keys: list of (frame, pose, ease_kind_into_this_key). Returns blended pose at frame f."""
    if f <= keys[0][0]:
        return dict(keys[0][1])
    for (f0, p0, _), (f1, p1, ek) in zip(keys[:-1], keys[1:]):
        if f0 <= f < f1:
            t = (f - f0) / float(f1 - f0)
            return mix(p0, p1, ease(t, ek))
    return dict(keys[-1][1])


# ----------------------------------------------------------------------------- solver
def base_matrix(p):
    b = Vector(p["base"])
    return Matrix.Translation(b) @ (Matrix.Rotation(p["yaw"] * D2R, 4, "Z") @ Matrix.Rotation(p["pitch"] * D2R, 4, "X")
                                    @ Matrix.Rotation(p["roll"] * D2R, 4, "Y"))


def pelvis_matrix(cd, p):
    return base_matrix(p) @ Matrix.Translation(Vector(p["pel"]) * cd.k) @ eul(p["pel_rot"]).to_4x4()


def scab_matrix(cd, p):
    pm = pelvis_matrix(cd, p)
    d = SCAB_DIR
    pitch = p.get("scab_pitch", 0.0)
    if abs(pitch) > 1e-9:
        # tilt the scabbard further down about the horizontal axis normal to it (pivot = koiguchi)
        ax = d.cross(Vector((0, 0, 1))).normalized()
        d = Matrix.Rotation(-pitch * D2R, 3, ax) @ d
    r = Matrix.Rotation(p.get("scab_yaw", 0.0) * D2R, 3, "Z") @ frame_from(d, (0, 0.3, 1.0))
    return pm @ Matrix.Translation((SCAB_MOUTH + Vector(p.get("scab_off", (0.0, 0.0, 0.0)))) * cd.k) @ r.to_4x4()


def sheathed_sword_matrix(cd, p, k):
    """Sword matrix when sitting in the scabbard, pulled out by k metres (k=0 fully home)."""
    sm = scab_matrix(cd, p)
    return sm @ Matrix.Translation((0, 0, -k))


# v4.2 (main window, A): the foot mesh sits a fixed 6.4 mm under its sole target. Where that comes to >= 2 px at
# 1920 x 1080 (feet_px.json, measured on the unlifted build) the soles are raised, in those cuts only, by as
# much as the foot mesh is in the ground (<= 6.4 mm; plaza top z = 0).
SOLE_LIFT = 0.0064
SOLE_LIFT_CUTS = ("A02", "B03", "B04", "B05", "B08", "B12", "C04", "C09", "C12", "C15")   # v5: B05 (the low camera shows her feet)
SOLE_LIFT_SKIP = ((501, 509),)      # B04 feet on the haft: placed by their own measured depth (act12.feet_on_haft)


def sole_lift(g):
    """Sole lift (m) at global frame g."""
    import timeline as T
    g = int(math.floor(g + 1e-6))
    if any(a <= g <= b for a, b in SOLE_LIFT_SKIP):
        return 0.0
    try:
        return SOLE_LIFT if T.cut_of(g)[0] in SOLE_LIFT_CUTS else 0.0
    except ValueError:
        return 0.0


def solve(cd, p, sword=None):
    """Return dict segment_name -> world Matrix, plus 'info'.

    sword: None (no sword), ('hand',) sword follows right hand, ('sheath', k) sword in scabbard
           and the right hand grips it if p['rh_on_hilt'] is truthy.
    """
    s = cd.s
    out = {}
    info = {"reach_err": 0.0}
    B = base_matrix(p)
    Brot = B.to_3x3()
    pel = pelvis_matrix(cd, p)
    out["pelvis"] = pel
    spine = pel @ Matrix.Translation((0, 0, cd.spine_off)) @ eul(p["spine"]).to_4x4()
    out["chest"] = spine
    head = spine @ Matrix.Translation((0, 0, cd.neck_off)) @ eul(p["head"]).to_4x4()
    if cd.head_rel != 1.0:
        head = head @ Matrix.Diagonal((cd.head_rel, cd.head_rel, cd.head_rel, 1.0))
    out["head"] = head

    # ---- sword / hands
    sw_mat = None
    if sword is not None and sword[0] == "sheath":
        sw_mat = sheathed_sword_matrix(cd, p, sword[1])
    if sword is not None and sword[0] == "matrix":
        sw_mat = sword[1]

    def hand_frame(side):
        pos = B @ (Vector(p[side + "h"]) * cd.k)
        d = Brot @ Vector(p[side + "h_dir"])
        u = Brot @ Vector(p[side + "h_up"])
        return pos, frame_from(d, u)

    rpos, rrot = hand_frame("r")
    lpos, lrot = hand_frame("l")
    if sw_mat is not None and p.get("rh_on_hilt", 1) >= 0.5:
        rrot = sw_mat.to_3x3()
        rpos = sw_mat @ Vector((0, 0, GRIP_R))
    if sw_mat is not None and p.get("lh_on_hilt", 0) >= 0.5:
        lrot = sw_mat.to_3x3()
        lpos = sw_mat @ Vector((0, 0, GRIP_L))
    if p.get("lh_on_scab", 0) >= 0.5 and not (sword is not None and sword[0] == "hand" and p.get("lh_on_hilt", 0) >= 0.5):
        sm = scab_matrix(cd, p)
        lrot = sm.to_3x3() @ Matrix.Rotation(math.pi, 3, "Z")
        lpos = sm @ Vector((0, 0, p.get("lh_scab_z", 0.05)))      # grip point along the scabbard from the mouth
    if sword is not None and sword[0] == "hand":
        sw_mat = Matrix.Translation(rpos) @ rrot.to_4x4() @ Matrix.Translation((0, 0, -GRIP_R))
        if p.get("lh_on_hilt", 0) >= 0.5:
            lrot = rrot
            lpos = sw_mat @ Vector((0, 0, GRIP_L))
    out["sword"] = sw_mat

    for side, sx, hpos, hrot, pole in (("r", 1, rpos, rrot, p["r_pole"]), ("l", -1, lpos, lrot, p["l_pole"])):
        sh = spine @ Vector((sx * cd.sh_x, 0, cd.sh_z))
        # wrist sits a little behind the grip point along the forearm direction
        wdir = (hpos - sh)
        wrist = hpos - wdir.normalized() * 0.045 * s if wdir.length > 1e-6 else hpos
        pole_w = Brot @ Vector(pole)
        elbow, wr, err = two_bone(sh, wrist, cd.upper_arm, cd.forearm, pole_w)
        info["reach_err"] = max(info["reach_err"], err)
        info[side + "_arm_err"] = err
        out[side + "_upperarm"] = Matrix.Translation(sh) @ frame_down(elbow - sh, pole_w).to_4x4()
        out[side + "_forearm"] = Matrix.Translation(elbow) @ frame_down(wr - elbow, pole_w).to_4x4()
        out[side + "_hand"] = Matrix.Translation(hpos + (wr - wrist)) @ hrot.to_4x4()
        if side == "r" and sword is not None and sword[0] == "hand" and out.get("sword") is not None:
            out["sword"] = Matrix.Translation(wr - wrist) @ out["sword"]

    # ---- legs (IK to sole targets)
    for side, sx in (("l", -1), ("r", 1)):
        fx, fy, fz, fyaw = p[side + "f"]
        fpitch = p[side + "f_pitch"]
        frot = Brot @ Matrix.Rotation(fyaw * D2R, 3, "Z") @ Matrix.Rotation(fpitch * D2R, 3, "X")
        sole = B @ (Vector((fx, fy, fz)) * cd.k)
        lift = p.get("sole_lift", 0.0)
        if lift:                                        # only a sole on / in the ground, by how far its mesh is in
            lift = min(lift, max(0.0, lift - sole.z))   # (feet in the air, or already above the ground, stay put)
        ankle = sole + frot @ Vector((0, -cd.foot_fwd, cd.ankle_h)) + Vector((0, 0, lift))
        hip = pel @ Vector((sx * cd.hip_off, 0, cd.hip_z))
        kp = p[side + "k_pole"]
        pole_w = (Brot @ Vector(kp)) if kp is not None else (frot @ Vector((0, 1, 0)))
        knee, an, err = two_bone(hip, ankle, cd.thigh, cd.shin, pole_w)
        info[side + "_leg_err"] = err
        out[side + "_thigh"] = Matrix.Translation(hip) @ frame_down(knee - hip, pole_w).to_4x4()
        out[side + "_shin"] = Matrix.Translation(knee) @ frame_down(an - knee, pole_w).to_4x4()
        out[side + "_foot"] = Matrix.Translation(an) @ frot.to_4x4()
    info["hands"] = (rpos, lpos)
    return out, info
