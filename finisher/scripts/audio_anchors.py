"""Measure the animation key frames that sfx_cues.csv anchors to (global frames), from the saved .blend.

python audio_anchors.py   -> ../audio_anchors.json   {anchor: [frames...], ...}
Each anchor is read back from object transforms / visibility (frame_set + matrix_world), not from the authoring code.
"""
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Vector

import timeline as T
import contacts12 as K

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "audio_anchors.json")


def drawings(a, b):
    """Frames in [a, b) where a new hero drawing starts (sample frame == frame)."""
    return [f for f in range(a, b) if T.sample_frame(f) == f]


def foot_steps(S, a, b, min_move=0.04, gap=2):
    """v5: drawings where a foot lands somewhere new (moved >= 4 cm since the previous drawing, sole on the slab).
    With the root travelling on 1s between drawings (tsuke-PAN) a planted foot also slides, so a plant cannot be told
    by 'stays until the next drawing'; the step is the drawing that puts the foot down in a new place."""
    dr = drawings(a, b)
    out = []
    for side in "lr":
        for f0, f1 in zip(dr, dr[1:]):
            p0, p1 = S.M(f"hero_{side}_foot", f0)[:3, 3], S.M(f"hero_{side}_foot", f1)[:3, 3]
            if np.linalg.norm(p1 - p0) >= min_move and S.wv(f"hero_{side}_foot", f1)[:, 2].min() <= 0.02:
                out.append(f1)
    keep = []
    for f in sorted(set(out)):
        if not keep or f - keep[-1] > gap:
            keep.append(f)
    return keep


def foot_plants(S, a, b, ground=None, tol_move=0.004):
    """Frames where a foot arrives and then stays: moved since the previous drawing, same place at the next drawing.
    ground: optional callable(point) -> distance to the support surface (must be <= 1.5 cm at the plant)."""
    out = []
    dr = drawings(a - 6, b + 6)
    for side in ("l", "r"):
        pos = {}
        for f in dr:
            v = S.wv(f"hero_{side}_foot", f)
            pos[f] = v[np.argmin(v[:, 2])]
        for i in range(1, len(dr) - 1):
            f0, f1, f2 = dr[i - 1], dr[i], dr[i + 1]
            if not (a <= f1 < b):
                continue
            moved = np.linalg.norm(pos[f1] - pos[f0]) > tol_move
            stays = np.linalg.norm(pos[f2] - pos[f1]) <= tol_move
            low = pos[f1][2] <= 0.02 if ground is None else ground(pos[f1]) <= 0.015
            if moved and stays and low:
                out.append(f1)
    return sorted(set(out))


def first_change(S, names, a, b, tol=1e-5):
    for f in range(a + 1, b):
        for n in names:
            if np.max(np.abs(S.M(n, f) - S.M(n, f - 1))) > tol:
                return f
    return None


def overlap_first(S, a_names, b_names, a, b):
    for f in range(a, b):
        hit, d = K.mesh_dist(S, a_names, b_names, f)
        if hit or d <= 0.005:
            return f
    return None


def measure(S):
    A = {}
    # A02 / A03 / C15 footsteps (stone), C08 run (wooden floor of the naijin)
    A["foot_contact_A02"] = foot_plants(S, 72, 108)[-1:] or [T.EV["boot_land"]]
    A["foot_contacts_A03"] = foot_plants(S, 108, 168)
    A["foot_contacts_C08"] = foot_plants(S, 1344, 1368, tol_move=0.006)
    A["foot_contacts_C15"] = foot_plants(S, 1680, 1752)
    # A07: head tilt starts
    A["head_tilt_A07"] = [first_change(S, ["hero_head"], 300, 360)]
    # B01: the split-off lantern top lands
    for f in range(T.EV["lantern_split"], 420):
        if S.M("prop_lantern_top", f)[2, 3] <= 0.01:
            A["lantern_top_land"] = [f]
            break
    # B03 / B04 / B16 contacts of the sheathed sword
    A["scabbard_wrist_contact"] = [overlap_first(S, ["hero_scabbard"], ["enemy_r_forearm", "enemy_r_hand"], 450, 462)]
    A["scabbard_knee_contact"] = [overlap_first(S, ["hero_scabbard"], ["enemy_r_thigh", "enemy_r_shin"], 464, 476)]
    A["kojiri_helmet_contact"] = [overlap_first(S, ["hero_scabbard"], ["enemy_head", "enemy_kuwagata"], 510, 520)]
    A["kojiri_haft_contact"] = [overlap_first(S, ["hero_scabbard"], ["enemy_axe"], 1032, 1042)]
    # B04: steps on the haft (foot within 1.5 cm of the axe surface, arriving)
    haft = []
    dr = drawings(494, 514)
    for side in ("l", "r"):
        dist = {}
        for f in dr:
            t = S.bvh("enemy_axe", f)
            dist[f] = min(t.find_nearest(Vector(p))[3] for p in S.wv(f"hero_{side}_foot", f)[::2])
        for f0, f1 in zip(dr, dr[1:]):
            if dist[f1] <= 0.04 and dist[f0] > 0.06:        # arrives on the haft (v5: the boot sole sits ~3 cm off this foot mesh)
                haft.append(f1)
    A["foot_contacts_on_haft"] = sorted(set(haft))[:2]
    # B04: the flip starts (pelvis leaves the tap pose)
    A["flip_start"] = [first_change(S, ["hero_pelvis"], A["kojiri_helmet_contact"][0], 530)]
    # B04/B05 landing: both feet back on the slab after the flip
    for f in range(524, 560):
        if all(S.wv(f"hero_{s}_foot", f)[:, 2].min() <= 0.01 for s in "lr"):
            A["landing_B05"] = [f]
            break
    # B08: slide down the pillar starts (pelvis goes down after the hit)
    z = [(f, S.M("hero_pelvis", f)[2, 3]) for f in range(T.EV["b08_pillar"], 672)]
    A["pillar_slide_start"] = [next(f for (f, zz), (_, zp) in zip(z[1:], z) if zz < zp - 1e-4)]
    # B09: bead 8 disappears = shatter; fragment 0 height minima = bounces
    A["bead_shatter"] = [next(f for f in range(660, 700) if not S.visible("hero_bead_8", f))]
    fz = [(f, S.M("fx_frag_0", f)[2, 3]) for f in range(672, 720)]
    mins = [fz[i][0] for i in range(1, len(fz) - 1) if fz[i][1] < fz[i - 1][1] - 1e-5 and fz[i][1] <= fz[i + 1][1] + 1e-9]
    A["bead_bounce_1"], A["bead_bounce_2"] = [mins[0]], [mins[1] if len(mins) > 1 else mins[0]]
    # v5: B03-B04 footwork (okuri-ashi / tsugi-ashi / hiraki-ashi) and the 498 chop reaching the slab
    A["foot_steps_B03"] = foot_steps(S, 444, 501)
    A["axe_slab_contact_B04"] = [next((f for f in range(488, 501) if S.wv("enemy_axe", f)[:, 2].min() <= 0.01), 498)]
    # B12: the axe blade reaches the slab (+4 applied by the mixer)
    A["axe_slab_contact"] = [next(f for f in range(816, 852) if S.wv("enemy_axe", f)[:, 2].min() <= 0.01)]
    # B13: cord pulls = the three fastest drawings of her hands while tying
    sp = []
    dr = drawings(852, 948)
    for f0, f1 in zip(dr, dr[1:]):
        v = max(np.linalg.norm(S.M(f"hero_{s}_hand", f1)[:3, 3] - S.M(f"hero_{s}_hand", f0)[:3, 3]) for s in "lr")
        sp.append((v, f1))
    top = []
    for v, f in sorted(sp, reverse=True):              # three separate pulls (>= 15 frames apart)
        if all(abs(f - t_) >= 15 for t_ in top):
            top.append(f)
        if len(top) == 3:
            break
    top = sorted(top)
    A["cord_pull_1"], A["cord_pull_2"], A["cord_tie"] = [top[0]], [top[1]], [top[2]]
    # B14: eyes fully open = the lid reaches its smallest scale
    lz = [(f, np.linalg.norm(S.M("hero_lid_l", f)[:3, 2])) for f in range(948, 984)]
    m = min(v for _, v in lz)
    A["eyes_fully_open"] = [next(f for f, v in lz if v <= m + 1e-6)]
    # B17: one whoosh per two axe rotations (spin angle about its long axis)
    ang, prev, acc = [], None, 0.0
    for f in range(T.AXE_KNOCK, T.AXE_LAND + 1):
        x = S.M("enemy_axe", f)[:3, 1]
        if prev is not None:
            c = np.clip(np.dot(x, prev) / (np.linalg.norm(x) * np.linalg.norm(prev)), -1, 1)
            acc += np.degrees(np.arccos(c))
        prev = x
        ang.append((f, acc))
    wh = []
    k = 1
    for f, a in ang:
        if a >= 720.0 * k - 360.0:          # every second turn, first one mid-way through the first two turns
            wh.append(f)
            k += 1
    A["axe_rotation_every_2nd"] = [f for f in wh if 1056 <= f < 1080] or [max((f for f, _ in ang if 1056 <= f < 1080))]
    # C01: MUTE's knee reaches the ground; the axe lands
    kz = [(f, min(S.wv(n, f)[:, 2].min() for n in ("enemy_l_shin", "enemy_r_shin"))) for f in range(1080, 1116)]
    A["knee_contact"] = [next(f for f, z_ in kz if z_ <= 0.03)]
    a0 = S.M("enemy_axe", T.AXE_LAND)[:3, 3]
    A["axe_lands"] = [next(f for f in range(1090, 1120) if np.linalg.norm(S.M("enemy_axe", f)[:3, 3] - a0) < 1e-4)]
    # C04: the mote lands; the enso stroke starts (last still drawing before the kojiri moves)
    A["mote_lands"] = [next(f for f in range(1155, 1176) if S.visible("origin_mote", f) and S.M("origin_mote", f)[2, 3] <= 0.0095)]
    f_move = first_change(S, ["hero_scabbard"], 1166, 1190)
    A["enso_stroke"] = [f_move - 1]
    # C07: koiguchi breaks (blade starts to move relative to the scabbard)
    def rel(f):
        return np.linalg.inv(S.M("hero_scabbard", f)) @ S.M("sword_blade", f)
    A["koiguchi"] = [next(f for f in range(T.FIRST_DRAW - 2, T.FIRST_DRAW + 12) if np.max(np.abs(rel(f) - rel(f - 1))) > 1e-5)]
    # C10: the ema stops behind the pressed enemy
    e_stop = None
    for f in range(1428 + 1, 1488):
        if np.max(np.abs(S.M("nj_ema", f) - S.M("nj_ema", f - 1))) > 1e-6:
            e_stop = f
    A["ema_press"] = [e_stop]
    # C14: tsuba meets koiguchi = the blade reaches home in the scabbard
    home = rel(1679)
    A["tsuba_meets_koiguchi"] = [next(f for f in range(1650, 1680) if np.max(np.abs(rel(f) - home)) < 1e-5)]
    # C15: knees give (pelvis starts going down after 1680); body hits the ground (chest stops falling)
    # after the 420 cut (global 1500) MUTE is the two halves made by build.py (..._L / ..._R)
    pz = [(f, S.M("enemy_pelvis_L", f)[2, 3]) for f in range(1676, 1760)]
    A["knees_give"] = [next(f for (f, z_), (_, zp) in zip(pz[1:], pz) if z_ < zp - 1e-4)]
    cz = [(f, S.M("enemy_chest_L", f)[2, 3]) for f in range(1690, 1760)]
    zmin = min(z_ for _, z_ in cz)
    A["body_hits_ground"] = [next(f for f, z_ in cz if z_ <= zmin + 0.02)]
    # C16: the mote vanishes
    A["mote_vanishes"] = [next(f for f in range(1752, 1800) if not S.visible("origin_mote", f))]
    return {k: [int(x) for x in v if x is not None] for k, v in A.items()}


if __name__ == "__main__":
    bpy.ops.wm.open_mainfile(filepath=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "finisher_previs.blend"))
    A = measure(K.Sampler(bpy))
    # v5: act 3 is locked - its audio is the v4.2b mix sample for sample, so its anchors stay the v4.2b ones
    # (C15's last step 1749 is in that mix; the re-measure drops it)
    base = os.path.join(os.path.dirname(OUT), "v5_baseline", "audio_anchors_v42b.json")
    if os.path.exists(base):
        for k, v in json.load(open(base)).items():
            if v and all(x >= 1080 for x in v):
                A[k] = v
    json.dump(A, open(OUT, "w"), indent=1)
    for k, v in A.items():
        print(f"{k:26s} {v}")
