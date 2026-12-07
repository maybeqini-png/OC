"""Mesh definitions (segment-local) for hero, enemy, sword, axe, scabbard and props.

Each object definition: name -> dict(parts=[(verts, faces, matkey)], idgroup='hero'|'enemy'|'sword'|'env').
"""
import math
from mathutils import Matrix, Vector
from rig import box, cyl, ellipsoid, torus, xform, HERO, ENEMY, SWORD_BLADE, SWORD_HILT, TSUBA_R, TSUBA_T


def P_(part, mat):
    return (part[0], part[1], mat)


def fist(side, mat):
    """Closed hand around an axis along local Z (the grip point is the origin).

    Back of the hand on -Y, four separated fingers curling to +Y (staggered lengths so the
    knuckle line and finger gaps read in silhouette).  The right hand carries its own thumb;
    the left thumb is a separate object (it pushes the tsuba in C07).
    """
    parts = [P_(box(0.050, 0.026, 0.084, cy=-0.032), mat)]            # back of the hand / palm
    ends = (0.031, 0.036, 0.034, 0.027)                                # index .. little finger tip (+Y)
    for zc, ye in zip((0.0322, 0.0107, -0.0107, -0.0322), ends):
        parts.append(P_(box(0.048, ye + 0.022, 0.0175, cy=(ye - 0.022) / 2, cz=zc), mat))
        parts.append(P_(box(0.020, 0.012, 0.0165, cx=-0.016 if side == "r" else 0.016, cy=ye - 0.004, cz=zc), mat))  # curled tip
    if side == "r":
        parts.append(P_(box(0.020, 0.020, 0.050, cx=0.027, cy=-0.026, cz=0.011), mat))   # thumb along the grip
    return parts


N_TAIL = 7            # tail segments (0.6 m)
TAIL_SEG = 0.10        # per segment, 1.60 m units (x HERO_S -> 0.085 m)
TAIL_STUB = 0.0563     # v4.2 root stub, 1.60 m units (x HERO_S -> 0.048 m: joint 0 to 4 mm off the shorts)
N_CORD = 14            # sageo cord segments (real units)
CORD_SEG = 0.045
N_BEAD = 9
BEAD_R = 0.006         # 12 mm beads
HAIR_SEGS = {"b": (0.22, 0.21, 0.23, 0.045), "l": (0.20, 0.19, 0.065, 0.035), "r": (0.20, 0.19, 0.065, 0.035)}   # len1, len2, width, depth


def _scaled(parts, k):
    return [([(v[0] * k, v[1] * k, v[2] * k) for v in vs], fs, m) for vs, fs, m in parts]


def hero_defs():
    """XIYIN proxy (v4). Body parts are authored in 1.60 m units and scaled by HERO_S; the head segment carries an
    extra uniform scale (rig.HERO_HEAD_REL), so head / ears / hair come out larger (~5.45 heads at 1.40 m)."""
    d = {}
    SK, CL, SH, DK, HR, BT = "hero", "hero_cloth", "hero_shorts", "hero_dark", "hero_hair", "hero_boot"
    # pelvis: hips, shorts (flared), oversized sweater hem
    d["hero_pelvis"] = [P_(box(0.27, 0.17, 0.17, cz=-0.035, taper=0.92), SH),
                        P_(box(0.33, 0.215, 0.17, cz=-0.105, taper=0.84), SH),
                        P_(box(0.37, 0.25, 0.11, cz=0.03, taper=1.04), CL)]
    # chest: boxy sweater + sailor collar (back) + tie
    d["hero_chest"] = [P_(box(0.31, 0.21, 0.22, cz=0.09), CL),
                       P_(box(0.36, 0.225, 0.22, cz=0.27, taper=1.03), CL),
                       P_(box(0.37, 0.05, 0.15, cy=-0.105, cz=0.32), DK),
                       P_(box(0.05, 0.02, 0.10, cy=0.115, cz=0.30, taper=0.6), DK)]
    head = [P_(cyl(0.045, 0.05, 0.09, axis_down=False), SK),
            P_(ellipsoid(0.093, 0.105, 0.118, cy=0.012, cz=0.142), SK),
            P_(ellipsoid(0.106, 0.118, 0.112, cy=-0.012, cz=0.165), HR),
            # big anime eyes (dark insets)
            P_(ellipsoid(0.024, 0.008, 0.019, cx=0.039, cy=0.103, cz=0.137, nu=10, nv=6), DK),
            P_(ellipsoid(0.024, 0.008, 0.019, cx=-0.039, cy=0.103, cz=0.137, nu=10, nv=6), DK)]
    for i, x in enumerate((-0.075, -0.04, -0.005, 0.03, 0.065)):      # long bangs between the eyes
        ln = 0.085 + 0.02 * ((i * 7) % 3)
        bx = box(0.036, 0.02, ln, cz=-ln / 2, taper=1.0)
        bx = ([(v[0] * (1 - 0.6 * (v[2] < -ln / 2 + 0.01)), v[1], v[2]) for v in bx[0]], bx[1])
        m = Matrix.Translation((x, 0.10 - abs(x) * 0.25, 0.24)) @ Matrix.Rotation(math.radians(-12), 4, "X")
        head.append(P_(xform(bx, m), HR))
    d["hero_head"] = head
    d["hero_ahoge"] = [P_(xform(box(0.012, 0.03, 0.07, cz=0.035, taper=0.4), Matrix.Rotation(-0.6, 4, "X")), HR),
                       P_(xform(box(0.010, 0.025, 0.05, cz=0.025, taper=0.2), Matrix.Translation((0, -0.04, 0.055)) @ Matrix.Rotation(0.9, 4, "X")), HR)]
    for side in ("l", "r"):                                            # cat ears (pivot at the base)
        d[f"hero_ear_{side}"] = [P_(box(0.075, 0.032, 0.095, cz=0.0475, taper=0.06), HR),
                                 P_(box(0.045, 0.012, 0.06, cy=0.012, cz=0.035, taper=0.08), SK)]
    d["hero_jaw"] = [P_(ellipsoid(0.066, 0.07, 0.06, cy=0.035, cz=0.078), SK)]
    d["hero_mouth"] = [P_(ellipsoid(0.017, 0.006, 0.0028, cy=0.0, cz=0.0, nu=12, nv=6), DK)]
    d["hero_lid_l"] = [P_(box(0.05, 0.016, 0.04, cz=-0.02), SK)]
    d["hero_lid_r"] = [P_(box(0.05, 0.016, 0.04, cz=-0.02), SK)]
    # waist-length straight hair: back sheet + two front locks, two segments each (secondary motion on 2s)
    for k_, (l1, l2, w, dpt) in HAIR_SEGS.items():
        d[f"hero_hair_{k_}1"] = [P_(box(w, dpt, l1, cz=-l1 / 2, taper=1.08), HR)]
        d[f"hero_hair_{k_}2"] = [P_(box(w * 1.08, dpt * 0.9, l2, cz=-l2 / 2, taper=0.55), HR)]
    # tail (v4.2): tapered chain ending in a round cap of the last segment's radius (the v4 tuft ellipsoid read as a
    # ball on a stick); a short root stub (+ ball joint) reaches from joint 0 forward to 4 mm off the shorts
    for i in range(N_TAIL):
        r0 = 0.032 - 0.0015 * i
        parts = [P_(cyl(r0, r0 - 0.0015, TAIL_SEG, seg=10), HR)]
        if i == N_TAIL - 1:
            re = r0 - 0.0015
            parts.append(P_(ellipsoid(re, re, re, cz=-TAIL_SEG), HR))
        d[f"hero_tail_{i}"] = parts
    d["hero_tail_root"] = [P_(cyl(0.027, 0.027, TAIL_STUB, seg=10), HR), P_(ellipsoid(0.032, 0.032, 0.032), HR)]   # thinner than the
    # tail so the thigh, swung far back (B16 lunge), and the cord (B07) pass it
    for side, sx in (("l", -1), ("r", 1)):
        d[f"hero_{side}_upperarm"] = [P_(ellipsoid(0.065, 0.065, 0.065), CL), P_(cyl(0.062, 0.058, 0.27), CL)]
        d[f"hero_{side}_forearm"] = [P_(cyl(0.041, 0.034, 0.24), SK)]
        # wide sleeve (form A: covers the hand; scaled along z towards form B), cuff stripe at the end
        d[f"hero_{side}_sleeve"] = [P_(cyl(0.064, 0.092, 0.34, seg=14), CL), P_(cyl(0.094, 0.095, 0.035, seg=14, cz=-0.32), DK)]
        # sleeve bunched above the elbow (form B)
        d[f"hero_{side}_cuff"] = [P_(cyl(0.085, 0.085, 0.075, seg=14, cz=0.0375), CL), P_(cyl(0.088, 0.088, 0.012, seg=14, cz=0.005), DK)]
        d[f"hero_{side}_hand"] = fist(side, SK)
        d[f"hero_{side}_thigh"] = [P_(cyl(0.078, 0.058, 0.38, seg=14), SK), P_(cyl(0.088, 0.083, 0.10, seg=14, cz=0.0), SH),
                                   P_(ellipsoid(0.06, 0.06, 0.06, cz=-0.38), DK)]
        d[f"hero_{side}_shin"] = [P_(cyl(0.058, 0.042, 0.36, seg=14), DK), P_(cyl(0.061, 0.06, 0.03, seg=14, cz=-0.01), DK)]
        d[f"hero_{side}_foot"] = [P_(box(0.105, 0.25, 0.075, cy=0.05, cz=-0.03, taper=0.88), BT),
                                  P_(cyl(0.062, 0.058, 0.13, seg=12, axis_down=False, cz=0.0), BT)]
    d["hero_l_thumb"] = [P_(box(0.022, 0.021, 0.052, cz=-0.026), SK),
                         P_(box(0.020, 0.019, 0.016, cy=0.003, cz=-0.050), SK)]
    d = {k: _scaled(v, HERO.s) for k, v in d.items()}
    # --- real-size props (not scaled with the body)
    d["hero_scabbard"] = [P_(cyl(0.024, 0.02, 0.78, axis_down=False, sx=0.65), "scabbard"),
                          P_(cyl(0.028, 0.028, 0.03, axis_down=False, sx=0.7), "scabbard"),
                          P_(cyl(0.022, 0.018, 0.03, axis_down=False, sx=0.65, cz=0.75), DK)]       # kojiri cap
    d["hero_kojiri_dust"] = [P_(cyl(0.027, 0.024, 0.055, axis_down=False, sx=0.72), "stonedust")]   # v4.1: B12 stone dust
    for i in range(N_CORD):
        d[f"hero_cord_{i:02d}"] = [P_(cyl(0.0032, 0.0032, CORD_SEG, seg=6), "cord")]
    for i in range(N_BEAD):
        d[f"hero_bead_{i}"] = [P_(ellipsoid(BEAD_R, BEAD_R, BEAD_R, nu=10, nv=6), "bead")]
    bl = SWORD_BLADE
    blade_v = [(-0.0035, -0.016, 0.0), (0.0035, -0.016, 0.0), (0.0, 0.016, 0.0),
               (-0.0035, -0.014, bl - 0.06), (0.0035, -0.014, bl - 0.06), (0.0, 0.016, bl - 0.06),
               (0.0, 0.0, bl)]
    blade_f = [(0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5), (3, 4, 6), (4, 5, 6), (5, 3, 6), (0, 2, 1)]
    d["sword_blade"] = [((blade_v), blade_f, "sword")]
    d["sword_tsuba"] = [P_(cyl(TSUBA_R, TSUBA_R, TSUBA_T, seg=28, axis_down=True), "sword"),
                        P_(cyl(0.021, 0.021, 0.014, seg=16, axis_down=False, sx=0.7), "sword")]
    d["sword_hilt"] = [P_(cyl(0.017, 0.016, SWORD_HILT, axis_down=True, sx=0.8, cz=-TSUBA_T), "sword"),
                       P_(cyl(0.02, 0.02, 0.02, axis_down=True, cz=-TSUBA_T - SWORD_HILT + 0.01), "sword")]
    return d


def frag_defs():
    """B09: the broken bead (three fragments; fragment 0 stays on the slab)."""
    d = {}
    for i, (a, b, c) in enumerate(((0.0062, 0.0045, 0.004), (0.004, 0.003, 0.0035), (0.0035, 0.003, 0.0025))):
        d[f"fx_frag_{i}"] = [P_(ellipsoid(a, b, c, nu=6, nv=4), "bead_glint")]
    return d


def enemy_defs():
    s = ENEMY.s
    t = ENEMY.t
    E = "enemy"
    A = "enemy_armor"
    DK = "enemy_dark"
    d = {}
    # hips + kusazuri (long tassets all round) + waist cord
    d["enemy_pelvis"] = [P_(box(0.29 * s * t, 0.19 * s * t, 0.18 * s, cz=-0.03 * s), E),
                         P_(box(0.38 * s * t, 0.06 * s, 0.40 * s, cy=0.15 * s * t, cz=-0.20 * s, taper=0.86), A),
                         P_(box(0.38 * s * t, 0.06 * s, 0.40 * s, cy=-0.15 * s * t, cz=-0.20 * s, taper=0.86), A),
                         P_(box(0.06 * s, 0.28 * s * t, 0.36 * s, cx=0.22 * s * t, cz=-0.18 * s, taper=0.86), A),
                         P_(box(0.06 * s, 0.28 * s * t, 0.36 * s, cx=-0.22 * s * t, cz=-0.18 * s, taper=0.86), A),
                         P_(box(0.40 * s * t, 0.27 * s * t, 0.05 * s, cz=0.04 * s), DK)]
    d["enemy_chest"] = [P_(box(0.25 * s * t, 0.17 * s * t, 0.20 * s, cz=0.09 * s), E),
                        P_(box(0.36 * s * t, 0.22 * s * t, 0.26 * s, cz=0.28 * s), E),
                        # back plate + gorget stay on the chest
                        P_(box(0.40 * s * t, 0.06 * s, 0.30 * s, cy=-0.13 * s * t, cz=0.25 * s), A),
                        P_(cyl(0.11 * s, 0.13 * s, 0.08 * s, axis_down=False, cz=0.36 * s), A)]
    # breastplate halves (crack apart at f590); the glowing crack (white emission in the grey model) runs down their seam
    for side, sx in (("l", -1), ("r", 1)):
        w = 0.21 * s * t
        parts = [P_(box(w, 0.07 * s, 0.34 * s, cx=sx * w / 2, cz=0.0, taper=1.0), A),
                 P_(box(w * 0.9, 0.05 * s, 0.10 * s, cx=sx * w * 0.45, cy=0.02 * s, cz=-0.21 * s), A)]
        for j, (x0, z0, x1, z1) in enumerate(((0.004, 0.15, 0.03, 0.08), (0.03, 0.08, 0.008, 0.0), (0.008, 0.0, 0.05, -0.09),
                                              (0.03, 0.08, 0.09, 0.11), (0.008, 0.0, -0.0, -0.06))):
            ax, az, bx_, bz = sx * x0 * s, z0 * s, sx * x1 * s, z1 * s
            ln = math.hypot(bx_ - ax, bz - az)
            ang = math.atan2(bx_ - ax, bz - az)
            seg = xform(box(0.012 * s, 0.01 * s, ln, cz=ln / 2), Matrix.Translation((ax, 0.037 * s, az)) @ Matrix.Rotation(ang, 4, "Y"))
            parts.append(P_(seg, "enemy_crack"))
        d[f"enemy_plate_{side}"] = parts
    # faceless smooth stone head under a kabuto bowl with a flared shikoro and fukigaeshi
    d["enemy_head"] = [P_(cyl(0.07 * s, 0.08 * s, 0.10 * s, axis_down=False), E),
                       P_(ellipsoid(0.10 * s, 0.115 * s, 0.13 * s, cy=0.012 * s, cz=0.135 * s), E),
                       P_(ellipsoid(0.128 * s, 0.138 * s, 0.10 * s, cy=-0.005 * s, cz=0.182 * s), A),
                       P_(box(0.34 * s, 0.30 * s, 0.11 * s, cy=-0.035 * s, cz=0.115 * s, taper=0.72), A),
                       P_(box(0.05 * s, 0.10 * s, 0.09 * s, cx=0.16 * s, cy=0.06 * s, cz=0.17 * s), A),
                       P_(box(0.05 * s, 0.10 * s, 0.09 * s, cx=-0.16 * s, cy=0.06 * s, cz=0.17 * s), A)]
    # kuwagata crest (separate object, follows the head; excluded from the height measure)
    kw = []
    for sx in (-1, 1):
        for j, (ln, ang) in enumerate(((0.16, 0.30), (0.16, 0.12))):
            z0 = 0.235 * s + j * 0.155 * s
            x0 = sx * (0.03 * s + j * 0.155 * s * math.sin(0.30))
            kw.append(P_(xform(box(0.028 * s, 0.012 * s, ln * s, cz=ln * s / 2, taper=0.7 if j else 0.95),
                               Matrix.Translation((x0, 0.11 * s, z0)) @ Matrix.Rotation(sx * ang, 4, "Y")), A))
    kw.append(P_(box(0.07 * s, 0.02 * s, 0.05 * s, cy=0.115 * s, cz=0.235 * s), A))
    d["enemy_kuwagata"] = kw
    for side, sx in (("l", -1), ("r", 1)):
        d[f"enemy_{side}_upperarm"] = [P_(ellipsoid(0.07 * s * t, 0.07 * s * t, 0.07 * s * t), E),
                                       P_(cyl(0.062 * s * t, 0.05 * s * t, ENEMY.upper_arm), E),
                                       # o-sode: big flat shoulder plate hanging on the outside
                                       P_(xform(box(0.05 * s, 0.30 * s * t, 0.34 * s, cz=-0.12 * s, taper=1.12),
                                                Matrix.Translation((sx * 0.115 * s * t, 0.0, 0.02 * s)) @ Matrix.Rotation(sx * 0.18, 4, "Y")), A)]
        d[f"enemy_{side}_forearm"] = [P_(cyl(0.05 * s * t, 0.044 * s * t, ENEMY.forearm), E),
                                      P_(cyl(0.064 * s * t, 0.058 * s * t, 0.16 * s, cz=-0.06 * s), A)]
        d[f"enemy_{side}_hand"] = [P_(box(0.07 * s * t, 0.10 * s * t, 0.10 * s * t), A)]
        d[f"enemy_{side}_thigh"] = [P_(cyl(0.09 * s * t, 0.07 * s * t, ENEMY.thigh, seg=14), E),
                                    P_(ellipsoid(0.07 * s * t, 0.08 * s * t, 0.07 * s * t, cy=0.02 * s, cz=-ENEMY.thigh), A)]
        d[f"enemy_{side}_shin"] = [P_(cyl(0.065 * s * t, 0.05 * s * t, ENEMY.shin, seg=14), E),
                                   P_(box(0.12 * s * t, 0.06 * s, 0.26 * s, cy=0.05 * s * t, cz=-0.16 * s), A)]
        d[f"enemy_{side}_foot"] = [P_(box(0.11 * s * t, 0.23 * s, 0.06 * s, cy=0.05 * s, cz=-0.03 * s, taper=0.9), A)]
    # great axe (haft along local +Z, origin at the grip)
    d["enemy_axe"] = [P_(cyl(0.032, 0.03, 1.75, axis_down=False, cz=-0.45), "axe"),
                      P_(box(0.05, 0.42, 0.50, cy=0.20, cz=1.08, taper=0.8), "axe"),
                      P_(box(0.05, 0.14, 0.18, cy=-0.09, cz=1.10), "axe")]
    return d


def id_group(name):
    if name.startswith("sword_"):
        return "sword"
    if name.startswith("hero_") or name == "fx_smear":
        return "hero"
    if name.startswith("enemy_"):
        return "enemy"
    return "env"
