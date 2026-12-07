"""XIYIN secondary parts (v4): ears, ahoge, waist-length hair, tail, sleeves / cuffs, sageo cord and beads.

extras(hsegs, hpose, scab_m, hair_ph) -> {object name: world Matrix}
  hsegs:  solved hero segments (rig.solve output, keys without the 'hero_' prefix)
  hpose:  hero pose dict (pose params below)
  scab_m: scabbard world matrix (rig.scab_matrix)
Pose params (all on the body's beat grid unless noted):
  ear_l / ear_r     ear turn in degrees (+ = towards the front / outwards)
  ear_flat          0..1 ears pressed flat backwards
  tail_amp, tail_curl, tail_ph   tail wave amplitude (deg), base curl (deg), phase (rad)
  sleeve            0 = form A (sleeves over the hands) .. 1 = form B (tied above the elbows)
  tasuki            0 = cord looped on the scabbard (A) .. 1 = cord as an X tasuki on the back (B)
  beads             9 or 8 (one bead breaks at global 672)
  mouth_cord        0..1 the free end of the cord is held in the mouth (B13)
  hair_wind         hair lift (secondary motion; hair phase runs on 2s, see hair_phase_2s)
"""
import math
from mathutils import Matrix, Vector
from rig import HERO, frame_from, frame_down
import models

S = HERO.s


# ------------------------------------------------------------------ eyelids (de-AI pass, design doc v2 3.1 / 3.2)
# Lid level = fraction of the dark eye inset hidden by the upper lid, measured from the top of the eye.
# E0 lazy 40-50 %, E7 cold 50-55 % (lower than E0), closed-eye line on the lower 1/5 of the eye (80 %), E6 fully open.
LID_OPEN, LID_E0, LID_E4, LID_E7, LID_CLOSED = 0.15, 0.45, 0.50, 0.53, 0.80
_EYE_X, _EYE_TOP, _EYE_H = 0.039 * S, (0.137 + 0.019) * S, 2 * 0.019 * S     # eye inset ellipsoid (models.py, scaled mesh)
_LID_Y, _LID_Z, _LID_T = 0.106 * S, 0.160 * S, 0.0                          # lid pivot above the eye top; hangs straight in front of the eye (a backward tilt let the eye poke through)
_LID_D, _LID_H = 0.008 * S, 0.04 * S                                         # half depth / height of the lid box mesh


def lid_sigma(level):
    """z scale of the lid box so that its front lower edge sits at `level` of the eye height."""
    bottom = _EYE_TOP - level * _EYE_H
    top = _LID_Z + _LID_D * math.sin(_LID_T)            # front lower corner at sigma = 0
    return max(0.02, (top - bottom) / (_LID_H * math.cos(_LID_T)))


def lid_matrices(head, level):
    """{'hero_lid_l': M, 'hero_lid_r': M} for a lid level (0 = top of the eye, 1 = bottom)."""
    sg = lid_sigma(level)
    return {f"hero_lid_{side}": head @ Matrix.Translation((sx * _EYE_X, _LID_Y, _LID_Z)) @ Matrix.Rotation(_LID_T, 4, "X")
            @ Matrix.Diagonal((1, 1, sg, 1)) for side, sx in (("l", -1), ("r", 1))}


def blink_level(base, k):
    """Lid level for blink drawing k: 'half' = halfway from the current level to closed, 'closed' = closed line, else base."""
    return {"half": 0.5 * (base + LID_CLOSED), "closed": LID_CLOSED}.get(k, base)


def blink_at(f, blinks):
    """Blink drawing ('half' / 'closed' / None) at sample frame f. blinks: [(first frame, beat, kind)];
    'norm' = half, closed, half (3 drawings); 'slow' = half, closed, closed (held one beat), half (design doc v2 3.1)."""
    for f0, beat, kind in blinks:
        seq = ("half", "closed", "half") if kind == "norm" else ("half", "closed", "closed", "half")
        i = (f - f0) // beat
        if 0 <= i < len(seq) and f >= f0:
            return seq[i]
    return None


def _down_frame(d, yhint=(0, 1, 0)):
    return frame_down(d, yhint).to_4x4()


def _seg(p0, p1, mesh_len, yhint=(0, 0, 1)):
    """Matrix for a cylinder segment meshed from z=0 to z=-mesh_len, stretched to span p0 -> p1."""
    d = p1 - p0
    ln = max(d.length, 1e-6)
    r = frame_down(d, yhint if abs(d.normalized().dot(Vector(yhint).normalized())) < 0.95 else (1, 0, 0)).to_4x4()
    return Matrix.Translation(p0) @ r @ Matrix.Diagonal((1.0, 1.0, ln / mesh_len, 1.0))


def ears_ahoge(head, p):
    out = {}
    flat = p.get("ear_flat", 0.0)
    ika = p.get("ear_ika", 0.0)            # v4.1 ika-mimi: both ears turned out and pressed flat to the sides (fear / pain)
    for side, sx in (("l", -1), ("r", 1)):
        yaw = math.radians(p.get(f"ear_{side}", 0.0) + 70.0 * ika)
        out[f"hero_ear_{side}"] = (head @ Matrix.Translation(Vector((sx * 0.068, -0.008, 0.238)) * S)
                                   @ Matrix.Rotation(sx * (0.30 + 0.95 * ika), 4, "Y") @ Matrix.Rotation(-sx * yaw, 4, "Z")
                                   @ Matrix.Rotation(-1.25 * flat, 4, "X"))
    out["hero_ahoge"] = head @ Matrix.Translation(Vector((0.0, 0.03, 0.262)) * S)
    return out


def hair(head, p, ph):
    """Three sheets (back, left lock, right lock), two segments each; hangs with gravity, sways with the phase."""
    out = {}
    w = p.get("hair_wind", 0.0)
    hl = head.to_3x3().normalized()
    hinv = hl.inverted()
    roots = {"b": Vector((0.0, -0.10, 0.15)), "l": Vector((-0.092, 0.045, 0.14)), "r": Vector((0.092, 0.045, 0.14))}
    for k, (l1, l2, wd, dp) in models.HAIR_SEGS.items():
        sway = math.sin(ph + {"b": 0.0, "l": 1.3, "r": 2.1}[k]) * 0.22 * abs(w)
        lift = (0.35 * w if w < 0 else 0.0)
        down_local = hinv @ Vector((0, 0, -1))                       # world down seen from the head
        head_down = Vector((0, -0.25 if k == "b" else 0.05, -1)).normalized()
        d1 = (down_local * 0.65 + head_down * 0.35).normalized()
        rot1 = _down_frame(d1) @ Matrix.Rotation(-(sway + lift), 4, "X") @ Matrix.Rotation(sway * 0.6, 4, "Y")
        m1 = head @ Matrix.Translation(roots[k] * S) @ rot1
        m2 = m1 @ Matrix.Translation((0, 0, -l1 * S)) @ Matrix.Rotation(-0.6 * sway - 0.08, 4, "X")
        out[f"hero_hair_{k}1"] = m1
        out[f"hero_hair_{k}2"] = m2
    return out


def tail(pel, p):
    """v4.2: the J-shaped tail in its rest shape, rigid to the pelvis (tail42.local_dirs). The baked animation comes from
    tail42.solve (follow-through, freezes, clearance) and overwrites these matrices in build.py. The v4 version rotated
    the root by pi/2 + 0.35 about X, which sent the chain forwards through the pelvis."""
    import tail42
    perf = dict(lift=0.0, amp=0.0, period=72.0, bias=0.0, curl=0.0, puff=1.0, gain=1.0, phase=0.0)
    return tail42.chain(pel, tail42.local_dirs(perf, {}), 1.0)[0]


def sleeves(hsegs, p):
    out = {}
    sl = min(max(p.get("sleeve", 0.0), 0.0), 1.0)
    hide = Matrix.Diagonal((0, 0, 0, 1))
    for side in ("l", "r"):
        fa, ua = hsegs[side + "_forearm"], hsegs[side + "_upperarm"]
        zs = 1.0 - sl
        out[f"hero_{side}_sleeve"] = fa @ Matrix.Diagonal((1.0, 1.0, max(zs, 1e-3), 1.0)) if zs > 0.02 else hide
        out[f"hero_{side}_cuff"] = (ua @ Matrix.Translation((0, 0, -0.215 * S)) @ Matrix.Diagonal((1.0, 1.0, sl, 1.0))
                                    if sl > 0.02 else hide)
    return out


# ----------------------------------------------------------------------------- cord (sageo) + beads
def _bezier(a, b, c, n):
    return [a * (1 - t) ** 2 + b * 2 * (1 - t) * t + c * t * t for t in (i / (n - 1) for i in range(n))]


def _resample(pts, n):
    acc = [0.0]
    for i in range(1, len(pts)):
        acc.append(acc[-1] + (pts[i] - pts[i - 1]).length)
    tot = acc[-1] or 1e-6
    out = []
    j = 0
    for i in range(n):
        s_ = tot * i / (n - 1)
        while j < len(acc) - 2 and acc[j + 1] < s_:
            j += 1
        seg = max(acc[j + 1] - acc[j], 1e-9)
        out.append(pts[j].lerp(pts[j + 1], (s_ - acc[j]) / seg))
    return out


def cord_shape_A(hsegs, scab_m):
    k = scab_m @ Vector((0.0, -0.021, 0.10))                                     # kurikata, under the scabbard
    o = hsegs["pelvis"] @ (Vector((-0.15, 0.10, 0.035)) * S)                    # tucked in at the left front of the waist
    bottom = (k + o) * 0.5 + Vector((0.0, 0.0, -0.26))
    return _bezier(k, bottom * 2 - (k + o) * 0.5, o, 24)


def cord_shape_hold(hsegs, head):
    mouth = head @ (Vector((0.0, 0.105, 0.075)) * S)
    lh = hsegs["l_hand"].translation
    rh = hsegs["r_hand"].translation
    return _resample([mouth, lh, (lh + rh) * 0.5 + Vector((0, 0, -0.12)), rh], 24)


def cord_shape_wrap(hsegs, head):
    ch = hsegs["chest"]
    mouth = head @ (Vector((0.0, 0.105, 0.075)) * S)
    pts = [mouth, ch @ (Vector((-0.13, 0.05, 0.40)) * S), ch @ (Vector((-0.12, -0.16, 0.30)) * S),
           ch @ (Vector((0.14, -0.15, 0.05)) * S), ch @ (Vector((0.16, 0.0, 0.20)) * S), hsegs["r_hand"].translation]
    return _resample(pts, 24)


def cord_shape_B(hsegs):
    ch = hsegs["chest"]
    back = -0.128
    p = [Vector((-0.12, back + 0.02, 0.40)), Vector((0.13, back, 0.03)),       # left shoulder -> right hip
         Vector((0.17, 0.0, 0.10)), Vector((0.12, back + 0.02, 0.40)),        # round the right side, up to the right shoulder
         Vector((-0.13, back, 0.03))]                                           # right shoulder -> left hip
    return _resample([ch @ (v * S) for v in p], 24)


def _blend(a, b, t):
    return [x.lerp(y, t) for x, y in zip(a, b)]


def cord_points(hsegs, head, scab_m, t):
    A = cord_shape_A(hsegs, scab_m)
    if t <= 0.0:
        return A
    H = cord_shape_hold(hsegs, head)
    W = cord_shape_wrap(hsegs, head)
    B = cord_shape_B(hsegs)
    if t < 0.35:
        return _blend(A, H, t / 0.35)
    if t < 0.70:
        return _blend(H, W, (t - 0.35) / 0.35)
    return _blend(W, B, min(1.0, (t - 0.70) / 0.30))


BEAD_AT_A = [0.38 + 0.028 * i for i in range(models.N_BEAD)]          # arc fraction along the hanging loop (bottom)
BEAD_AT_B = [0.12, 0.16, 0.20, 0.24, 0.72, 0.76, 0.80, 0.84]            # on the two strands of the X


def cord_keep_out(pts, pel):
    """v4.2: keep the sageo cord out of the tail root (two spheres around joint 0 and the first segment, pelvis space);
    points inside are pushed out radially. Only frames where the hanging cord swings behind her pelvis change."""
    import tail42
    Pi = pel.inverted()
    c0 = tail42.ROOT
    c1 = tail42.ROOT + Vector((0.0, -0.045, -0.045))
    out = []
    for q in pts:
        ql = Pi @ q
        for c, r in ((c0, 0.068), (c1, 0.062)):
            d = ql - c
            if d.length < r:
                ql = c + (d.normalized() if d.length > 1e-6 else Vector((1.0, 0.0, 0.0))) * r
        out.append(pel @ ql)
    return out


CORD_R = 0.0032


def cord_off_tail(pts, pel):
    """v4.2 B08-B09 (main window): the cord lies on the floor in front of her, where the tail lies too: points near the
    tail's floor path (tail42.SLUMP_REST_LOCAL, pelvis space, puffed radius + bead + 1 cm) are pushed aside in the floor
    plane."""
    import tail42
    Pi = pel.inverted()
    J = [Vector(j) for j in tail42.SLUMP_REST_LOCAL]
    clear = 0.032 * S * 1.5 + models.BEAD_R + 0.010
    out = []
    for q in pts:
        ql = Pi @ q
        if ql.z < J[2].z + 0.03:
            for _ in range(3):
                best = None
                for a, b in zip(J[2:], J[3:]):
                    ab = Vector((b.x - a.x, b.y - a.y, 0.0))
                    t = max(0.0, min(1.0, Vector((ql.x - a.x, ql.y - a.y, 0.0)).dot(ab) / max(ab.length_squared, 1e-9)))
                    c = Vector((a.x, a.y, 0.0)) + ab * t
                    d = Vector((ql.x, ql.y, 0.0)) - c
                    if best is None or d.length < best[0].length:
                        best = (d, c)
                d, c = best
                if d.length >= clear:
                    break
                n = d.normalized() if d.length > 1e-6 else Vector((0.0, 1.0, 0.0))
                ql = Vector((c.x + n.x * clear, c.y + n.y * clear, ql.z))
        out.append(pel @ ql)
    return out


def cord_on_floor(pts, floor_z=0.0):
    """v4.2 (main window): the hanging loop never goes into the ground - points below it lie on it."""
    return [Vector((q.x, q.y, max(q.z, floor_z + CORD_R + 0.001))) for q in pts]


def cord_and_beads(hsegs, head, scab_m, p):
    out = {}
    t = min(max(p.get("tasuki", 0.0), 0.0), 1.0)
    pts = _resample(cord_points(hsegs, head, scab_m, t), models.N_CORD + 1)
    pts = cord_keep_out(pts, hsegs["pelvis"])
    if p.get("tail_floor"):
        pts = cord_off_tail(pts, hsegs["pelvis"])
    pts = cord_on_floor(pts)
    for i in range(models.N_CORD):
        out[f"hero_cord_{i:02d}"] = _seg(pts[i], pts[i + 1], models.CORD_SEG)
    dense = _resample(pts, 200)
    nb = int(p.get("beads", 9))
    for i in range(models.N_BEAD):
        if i >= nb:
            out[f"hero_bead_{i}"] = Matrix.Diagonal((0, 0, 0, 1))
            continue
        fa = BEAD_AT_A[i]
        fb = BEAD_AT_B[min(i, len(BEAD_AT_B) - 1)]
        f = fa + (fb - fa) * t
        bp = dense[min(199, int(f * 199))].copy()
        bp.z = max(bp.z, models.BEAD_R + 0.001)                  # beads rest on the ground, not in it
        out[f"hero_bead_{i}"] = Matrix.Translation(bp)
    return out


def extras(hsegs, hpose, scab_m, hair_ph):
    head = hsegs["head"]
    out = {}
    out.update(ears_ahoge(head, hpose))
    out.update(hair(head, hpose, hair_ph))
    out.update(tail(hsegs["pelvis"], hpose))
    out.update(sleeves(hsegs, hpose))
    out.update(cord_and_beads(hsegs, head, scab_m, hpose))
    return out


def hair_phase_2s(f, s, hpose, running):
    """Hair secondary motion on 2s (v4): phase advances on even frames only, frozen while time is stopped."""
    if running:
        return hpose.get("hair", 0.0) + ((f - f % 2) - s) * 0.10
    return hpose.get("hair", 0.0)
