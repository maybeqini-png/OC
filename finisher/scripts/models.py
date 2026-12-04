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


def hero_defs():
    s = 1.0
    d = {}
    H = "hero"
    HR = "hero_hair"
    DK = "hero_dark"
    d["hero_pelvis"] = [P_(box(0.27, 0.17, 0.17, cz=-0.035, taper=0.92), H),
                        # coat tail flap behind (haori)
                        P_(box(0.30, 0.025, 0.40, cy=-0.10, cz=-0.21, taper=0.8), H),
                        P_(box(0.29, 0.19, 0.05, cz=0.03), H)]
    d["hero_chest"] = [P_(box(0.23, 0.155, 0.20, cz=0.08), H),
                       P_(box(0.33, 0.20, 0.23, cz=0.28, taper=1.04), H),
                       P_(box(0.36, 0.22, 0.05, cy=0.0, cz=0.385), H)]
    head = [P_(cyl(0.045, 0.05, 0.09, axis_down=False), H),
            P_(ellipsoid(0.093, 0.108, 0.122, cy=0.01, cz=0.148), H),

            P_(ellipsoid(0.105, 0.118, 0.115, cy=-0.012, cz=0.165), HR),
            # eyes (darker inset)
            P_(ellipsoid(0.019, 0.008, 0.013, cx=0.038, cy=0.103, cz=0.138, nu=10, nv=6), DK),
            P_(ellipsoid(0.019, 0.008, 0.013, cx=-0.038, cy=0.103, cz=0.138, nu=10, nv=6), DK)]
    # bangs: wedges hanging over the forehead
    for i, x in enumerate((-0.07, -0.035, 0.0, 0.035, 0.07)):
        ln = 0.07 + 0.02 * ((i * 7) % 3)
        bx = box(0.034, 0.02, ln, cz=-ln / 2, taper=1.0)
        bx = ([(v[0] * (1 - 0.6 * (v[2] < -ln / 2 + 0.01)), v[1], v[2]) for v in bx[0]], bx[1])
        m = Matrix.Translation((x, 0.10 - abs(x) * 0.25, 0.235)) @ Matrix.Rotation(math.radians(-14), 4, "X")
        head.append(P_(xform(bx, m), HR))
    d["hero_head"] = head
    # jaw (rotates 2 deg about a hinge for the 'a'/'um' mouth) + dark mouth slit
    d["hero_jaw"] = [P_(ellipsoid(0.066, 0.07, 0.06, cy=0.035, cz=0.078), H)]
    d["hero_mouth"] = [P_(ellipsoid(0.017, 0.006, 0.0028, cy=0.0, cz=0.0, nu=12, nv=6), DK)]
    # hair pieces that move (ponytail chain + side locks)
    d["hero_tail1"] = [P_(box(0.07, 0.05, 0.14, cz=-0.07, taper=1.2), HR)]
    d["hero_tail2"] = [P_(box(0.06, 0.045, 0.13, cz=-0.065, taper=0.9), HR)]
    d["hero_tail3"] = [P_(box(0.05, 0.035, 0.12, cz=-0.06, taper=0.3), HR)]
    d["hero_lock_l"] = [P_(box(0.03, 0.02, 0.14, cz=-0.07, taper=0.4), HR)]
    d["hero_lock_r"] = [P_(box(0.03, 0.02, 0.14, cz=-0.07, taper=0.4), HR)]
    d["hero_lid_l"] = [P_(box(0.046, 0.016, 0.034, cz=-0.017), H)]
    d["hero_lid_r"] = [P_(box(0.046, 0.016, 0.034, cz=-0.017), H)]
    for side in ("l", "r"):
        d[f"hero_{side}_upperarm"] = [P_(ellipsoid(0.058, 0.058, 0.058), H), P_(cyl(0.05, 0.04, 0.27), H)]
        d[f"hero_{side}_forearm"] = [P_(cyl(0.041, 0.032, 0.24), H), P_(cyl(0.046, 0.046, 0.06, cz=-0.17), H)]
        d[f"hero_{side}_hand"] = fist(side, H)
        d[f"hero_{side}_thigh"] = [P_(cyl(0.078, 0.058, 0.38, seg=14), H), P_(ellipsoid(0.06, 0.06, 0.06, cz=-0.38), H)]
        d[f"hero_{side}_shin"] = [P_(cyl(0.056, 0.04, 0.36, seg=14), H)]
        d[f"hero_{side}_foot"] = [P_(box(0.09, 0.23, 0.06, cy=0.05, cz=-0.03, taper=0.85), H)]
    d["hero_l_thumb"] = [P_(box(0.022, 0.021, 0.052, cz=-0.026), H),
                         P_(box(0.020, 0.019, 0.016, cy=0.003, cz=-0.050), H)]      # thumb with a nail-side pad
    d["hero_scabbard"] = [P_(cyl(0.024, 0.02, 0.78, axis_down=False, sx=0.65), H),
                          P_(cyl(0.028, 0.028, 0.03, axis_down=False, sx=0.7), H)]
    # sword (blade separate so it can be measured / lengthened)
    bl = SWORD_BLADE
    blade_v = [(-0.0035, -0.016, 0.0), (0.0035, -0.016, 0.0), (0.0, 0.016, 0.0),
               (-0.0035, -0.014, bl - 0.06), (0.0035, -0.014, bl - 0.06), (0.0, 0.016, bl - 0.06),
               (0.0, 0.0, bl)]
    blade_f = [(0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5), (3, 4, 6), (4, 5, 6), (5, 3, 6), (0, 2, 1)]
    d["sword_blade"] = [((blade_v), blade_f, "sword")]
    # tsuba: round disc with real thickness, own object so it can be measured / masked (wrap-up item 4)
    d["sword_tsuba"] = [P_(cyl(TSUBA_R, TSUBA_R, TSUBA_T, seg=28, axis_down=True), "sword"),
                        P_(cyl(0.021, 0.021, 0.014, seg=16, axis_down=False, sx=0.7), "sword")]     # habaki collar
    d["sword_hilt"] = [P_(cyl(0.017, 0.016, SWORD_HILT, axis_down=True, sx=0.8, cz=-TSUBA_T), "sword"),
                       P_(cyl(0.02, 0.02, 0.02, axis_down=True, cz=-TSUBA_T - SWORD_HILT + 0.01), "sword")]
    return d


def enemy_defs():
    s = ENEMY.s
    t = ENEMY.t
    E = "enemy"
    A = "enemy_armor"
    DK = "enemy_dark"
    d = {}
    d["enemy_pelvis"] = [P_(box(0.29 * s * t, 0.19 * s * t, 0.18 * s, cz=-0.03 * s), E),
                         P_(box(0.36 * s * t, 0.06 * s, 0.30 * s, cy=0.14 * s * t, cz=-0.14 * s, taper=0.9), A),
                         P_(box(0.36 * s * t, 0.06 * s, 0.30 * s, cy=-0.14 * s * t, cz=-0.14 * s, taper=0.9), A),
                         P_(box(0.06 * s, 0.26 * s * t, 0.26 * s, cx=0.21 * s * t, cz=-0.12 * s), A),
                         P_(box(0.06 * s, 0.26 * s * t, 0.26 * s, cx=-0.21 * s * t, cz=-0.12 * s), A),
                         P_(box(0.38 * s * t, 0.25 * s * t, 0.06 * s, cz=0.04 * s), A)]
    d["enemy_chest"] = [P_(box(0.25 * s * t, 0.17 * s * t, 0.20 * s, cz=0.09 * s), E),
                        P_(box(0.36 * s * t, 0.22 * s * t, 0.26 * s, cz=0.28 * s), E),
                        # back plate + gorget stay on the chest
                        P_(box(0.40 * s * t, 0.06 * s, 0.30 * s, cy=-0.13 * s * t, cz=0.25 * s), A),
                        P_(cyl(0.11 * s, 0.13 * s, 0.08 * s, axis_down=False, cz=0.36 * s), A)]
    # breastplate halves (crack apart at f590)
    for side, sx in (("l", -1), ("r", 1)):
        w = 0.21 * s * t
        d[f"enemy_plate_{side}"] = [P_(box(w, 0.07 * s, 0.34 * s, cx=sx * w / 2, cz=0.0, taper=1.0), A),
                                    P_(box(w * 0.9, 0.05 * s, 0.10 * s, cx=sx * w * 0.45, cy=0.02 * s, cz=-0.21 * s), A)]
    d["enemy_head"] = [P_(cyl(0.07 * s, 0.08 * s, 0.10 * s, axis_down=False), E),
                       P_(box(0.25 * s, 0.27 * s, 0.22 * s, cy=0.01 * s, cz=0.145 * s, taper=0.92), A),
                       P_(box(0.27 * s, 0.24 * s, 0.05 * s, cy=0.0, cz=0.075 * s), A),
                       P_(box(0.20 * s, 0.02 * s, 0.025 * s, cy=0.145 * s, cz=0.17 * s), DK),   # visor slit
                       P_(box(0.035 * s, 0.30 * s, 0.06 * s, cy=-0.01 * s, cz=0.25 * s, taper=0.6), A)]  # crest
    for side, sx in (("l", -1), ("r", 1)):
        d[f"enemy_{side}_upperarm"] = [P_(ellipsoid(0.07 * s * t, 0.07 * s * t, 0.07 * s * t), E),
                                       P_(cyl(0.062 * s * t, 0.05 * s * t, ENEMY.upper_arm), E),
                                       # pauldron
                                       P_(box(0.17 * s * t, 0.19 * s * t, 0.13 * s, cx=sx * 0.02 * s, cz=0.0 * s, taper=0.7), A)]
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
