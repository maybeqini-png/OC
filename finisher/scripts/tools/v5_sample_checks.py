"""v5 sample (B03-B05, 444-575): the new acceptance items of brief v5 section 9 that can be measured on the sample.

python tools/v5_sample_checks.py MATS_OLD MATS_NEW EVAL_JSON [ID_DIR]
  MATS_*: object matrices of the v4.2b / v5 .blend (dump_mats.py), EVAL_JSON: tools/v5_frame_eval.py output,
  ID_DIR: id renders (hero red) of the anticipation / contact / zanshin frames for the silhouette test.
-> ../v5_sample/v5_sample_checks.json
"""
import bpy  # noqa: F401
import hashlib
import json
import math
import os
import sys
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import act12 as A
import anim
import club_fix
import timeline as T
from rig import solve, HERO
from mathutils import Vector as V

O = os.path.join(HERE, "..", "..")
G0, G1 = int(os.environ.get("V5_A", "444")), int(os.environ.get("V5_B", "576"))
SHOTS_ACT2 = [("B01", 360, 396, "from the east: push in, whip with the edge to the lantern (381), drift"),
              ("B02", 396, 444, "close-up, slow push; the cut on her shoulder drop"),
              ("B06", 576, 600, "helmet close-up, slow push through the silence"),
              ("B07", 600, 624, "her head and shoulders; shake on the hit, frozen hit-stop, follows her out 2f late"),
              ("B08a", 624, 640, "tethered on her flight, then low beside the pillar for the hit"),
              ("B08b", 640, 650, "insert: MUTE carried round by its own blow comes back"),
              ("B08c", 650, 672, "tilts down with her slide and the tail landing, holds and drifts"),
              ("B09", 672, 720, "follows the bead fragment's bounces"),
              ("B12", 816, 852, "top-down; dip + shake on the bite, cracks insert 823-830, drift on the hold"),
              ("B16a", 1008, 1020, "over her shoulder at the full wind-up, pushing in"),
              ("B16a'", 1020, 1028, "insert: her hand closes on the scabbard"),
              ("B16b", 1028, 1056, "side medium on the interception, then up after the axe"),
              ("B17", 1056, 1080, "worm's-eye: the axe spins up (as v4.2b)")]
SHOTS = [("B03a", 444, 462, "kote: slow push-in on her coil, 50 mm from her right-front"),
         ("B03b", 462, 476, "knee: trucks with her hiraki-ashi at knee height"),
         ("B03c", 476, 492, "crane up with MUTE's raised axe while she closes in with tsugi-ashi"),
         ("B04", 492, 540, "one move: low on the dodge, tethered up the haft, held on the tap, ~180 deg round the vault"),
         ("B05", 540, 576, "low, arcs ~15 deg from her right-back towards her side while she holds zanshin")]
CONTACTS = {"kote": (456, 453), "knee": (470, 466), "men": (510, 505), "haft_1038": (1038, 1032)}   # contact, anticipation
SIL = [("kote", 453, 456, 459), ("knee", 466, 470, 473), ("men", 505, 510, 518), ("haft_1038", 1032, 1038, 1050)]
KEYF = [378, 456, 470, 498, 505, 509, 510, 562, 606, 632, 1038, 1040]   # contact / hold frames: her outline against background
BODY = ("hero_pelvis", "hero_chest", "hero_head", "hero_l_hand", "hero_r_hand", "hero_l_foot", "hero_r_foot", "hero_scabbard")
EBODY = ("enemy_pelvis", "enemy_chest", "enemy_head", "enemy_l_hand", "enemy_r_hand", "enemy_r_shin", "enemy_axe")


def mats(path):
    z = np.load(path)
    names = list(z["names"])
    return z["A"], names


def pos(Mx, names, n, g):
    return Mx[g, names.index(n)].reshape(4, 4)[:3, 3]


def kojiri(g):
    return A.char_state(g)[0]["hero_scabbard"] @ V((0, 0, 0.75))


def main(m_old, m_new, ev_path, id_dir=None, idframe=None):
    R = {}
    Mo, no = mats(m_old)
    Mn, nn = mats(m_new)
    ev = {r["g"]: r for r in json.load(open(ev_path))}

    # 0 locked frames / audio
    idx = [nn.index(n) for n in no]
    d = np.abs(Mo - Mn[:, idx]).max(axis=2).max(axis=1)
    changed = [int(g) for g in np.nonzero(d > 1e-5)[0]]
    R["locked_frames"] = {"changed_frames": [changed[0], changed[-1]] if changed else [],
                          "changed_outside_444_579": [g for g in changed if g < 444 or g > 579],
                          "pass": all(444 <= g <= 579 for g in changed)}
    if G0 <= 360:           # act 2 run: only act 2 may change, and not its title card (984-1007)
        R["locked_frames"] = {"changed_frames": [changed[0], changed[-1]] if changed else [],
                              "changed_outside_act2_or_in_card": [g for g in changed if g < 360 or g >= 1080 or 984 <= g < 1008],
                              "pass": all(360 <= g < 1080 and not (984 <= g < 1008) for g in changed)}
    base = json.load(open(os.path.join(O, "v5_baseline", "hashes_v42b.json")))["audio"]
    w = wave.open(os.path.join(O, "audio_mix", "previs_mix_75s.wav"))
    a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).reshape(-1, w.getnchannels())
    au = {}
    for k, v in base.items():
        s0, s1 = v["samples"]
        au[k] = hashlib.sha256(a[s0:s1].tobytes()).hexdigest() == v["sha"]
    R["locked_audio"] = dict(au, pass_=all(au.values()))

    # 1 her size, 3 axis side
    size, side = {}, {}
    for sid, a0, b0, why in SHOTS:
        hs = [ev[g]["her_h"] for g in range(a0, b0)]
        low = [(g, ev[g]["her_h"]) for g in range(a0, b0) if ev[g]["her_h"] < 0.40]
        size[sid] = {"min": min(hs), "median": float(np.median(hs)), "below_40pct": low}
        side[sid] = {"her_left_of_mute": sum(ev[g]["her_x"] < ev[g]["mute_x"] for g in range(a0, b0)), "frames": b0 - a0}
    R["her_size_projected"] = size
    shots_all = SHOTS + (SHOTS_ACT2 if G0 <= 360 else [])
    if idframe and os.path.exists(idframe):                 # her visible rows on the 480x270 id renders (the measure)
        idf = {int(k): v for k, v in json.load(open(idframe)).items()}
        R["her_size"] = {sid: {"min": min(idf[g].get("her_h", 0) for g in range(a0, b0) if g in idf),
                               "median": float(np.median([idf[g].get("her_h", 0) for g in range(a0, b0) if g in idf])),
                               "below_40pct": [(g, idf[g].get("her_h", 0)) for g in range(a0, b0) if g in idf and idf[g].get("her_h", 0) < 0.40]}
                         for sid, a0, b0, why in shots_all if any(g in idf for g in range(a0, b0))}
        R["axis_id"] = {sid: "".join("-" if ("her_cx" not in idf[g] or "mute_cx" not in idf[g]) else ("L" if idf[g]["her_cx"] < idf[g]["mute_cx"] else "R")
                                     for g in range(a0, b0) if g in idf) for sid, a0, b0, why in shots_all}
    R["axis"] = side

    # 2 camera motion per shot (authored camera) + jitter of her pelvis on screen between drawings (tsuke-PAN)
    cam = {}
    for sid, a0, b0, why in (SHOTS + (SHOTS_ACT2 if G0 <= 360 else [])):
        if a0 not in ev or (b0 - 1) not in ev:
            continue
        path = sum((V(ev[g]["eye"]) - V(ev[g - 1]["eye"])).length for g in range(a0 + 1, b0))
        angs = [ev[g].get("ang_speed", 0.0) for g in range(a0 + 1, b0)]
        moving = sum((ev[g].get("eye_speed", 0) > 0.05 or ev[g].get("ang_speed", 0) > 2.0) for g in range(a0 + 1, b0))
        # tsuke-PAN: between two drawings her pelvis must glide on screen (no half-step shake): deviation of each
        # held-drawing frame from the midpoint of its neighbours, in frame widths
        def bx(g):          # her screen x without the hit shake and the handheld layer (both intended camera shake)
            return ev[g]["her_x"] - A._shake(g)[0] - anim.handheld(A._cam_t(g), 0.002)[0]
        tracked = sid in ("B03a", "B03b", "B03c", "B04", "B05", "B07", "B08a", "B16b")
        jit = [] if not tracked else [abs(bx(g) - 0.5 * (bx(g - 1) + bx(g + 1))) for g in range(a0 + 1, b0 - 1)
               if T.sample_frame(g - 1) == T.sample_frame(g) == T.sample_frame(g + 1)
               and all(ev[h]["her_x"] is not None for h in (g - 1, g, g + 1))]
        cam[sid] = {"eye_path_m": round(path, 2), "max_turn_deg_s": round(max(angs), 1), "moving_frames_frac": round(moving / (b0 - a0 - 1), 2),
                    "pelvis_jitter_between_drawings_max": round(max(jit), 4) if jit else 0.0, "why": why}
    R["camera"] = cam

    # 4 shake / handheld
    R["shake"] = {str(f): {"amp": v[0], "frames": v[1]} for f, v in A.V5_HITS.items()}
    hh = [anim.handheld(g, 0.002) for g in range(G0, G1)]
    R["handheld"] = {"peak_frac_width": round(max(max(abs(x), abs(y)) for x, y in hh), 4),
                     "rms": round(float(np.sqrt(np.mean([x * x + y * y for x, y in hh]))), 4),
                     "shortest_period_frames": round(2 * math.pi / 1.37, 1), "B10": "not in the sample (unchanged, no handheld)"}

    # 5 reactions (MUTE, 2-6 frames after each hit)
    rf = lambda g: V(pos(Mn, nn, "enemy_r_hand", g))
    pv = lambda g: V(pos(Mn, nn, "enemy_pelvis", g))
    hd = lambda g: Mn[g, nn.index("enemy_head")].reshape(4, 4)[:3, :3]
    def turn(g0, g1):
        r = hd(g0).T @ hd(g1)
        return math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(r) - 1) / 2))))
    R["reactions"] = {"kote_456": {"r_hand_moved_m_by_462": round((rf(462) - rf(456)).length, 3)},
                      "knee_470": {"pelvis_drop_m_by_476": round(pv(470).z - pv(476).z, 3)},
                      "men_510": {"helmet_turn_deg_by_516": round(turn(510, 516), 1)}}

    # 6 stillness: both characters still (3-frame displacement < 5 mm) runs > 6f; nothing moving (camera too) >= 12f
    def still(M, names, keys, g):
        return all(np.linalg.norm(pos(M, names, k, g) - pos(M, names, k, g - 3)) < 0.005 for k in keys if k in names)
    both, none_ = [], []
    run = []
    for g in range(G0 + 3, G1):
        s = still(Mn, nn, BODY, g) and still(Mn, nn, EBODY, g)
        camst = (V(ev[g]["eye"]) - V(ev[g - 3]["eye"])).length < 0.005
        run.append((g, s, s and camst))
    def runs(flag):
        out, cur = [], []
        for g, s, n in run:
            v = s if flag == 0 else n
            if v:
                cur.append(g)
            elif cur:
                out.append((cur[0] - 2, cur[-1])); cur = []
        if cur:
            out.append((cur[0] - 2, cur[-1]))
        return out
    R["stillness"] = {"both_still_runs_over_6f": [r for r in runs(0) if r[1] - r[0] + 1 > 6],
                      "nothing_moves_runs_12f_or_more": [r for r in runs(1) if r[1] - r[0] + 1 >= 12]}

    # 7 tsume: kojiri travel in the last 2 frames before contact / anticipation -> contact
    ts = {}
    for k, (c, an) in CONTACTS.items():
        tot = (kojiri(c) - kojiri(an)).length
        last = (kojiri(c) - kojiri(c - 2)).length
        ts[k] = {"contact": c, "anticipation": an, "total_m": round(tot, 3), "last2_m": round(last, 3),
                 "ratio": round(last / tot, 2) if tot > 1e-6 else None}
    R["tsume"] = ts

    # 9 sound: anchors read back from the .blend vs the contact frames
    an = json.load(open(os.path.join(O, "audio_anchors.json")))
    R["sound_anchors"] = {"scabbard_wrist_contact": an.get("scabbard_wrist_contact"), "scabbard_knee_contact": an.get("scabbard_knee_contact"),
                          "kojiri_helmet_contact": an.get("kojiri_helmet_contact"), "foot_steps_B03": an.get("foot_steps_B03"),
                          "axe_slab_contact_B04": an.get("axe_slab_contact_B04"), "landing_B05": an.get("landing_B05"),
                          "designed": {"kote": 456, "knee": 470, "men": 510}}

    # old: club through her own body
    clip = []
    for g in sorted({T.sample_frame(h) for h in range(G0, G1)}):
        p, sw, mode = A.hero_pose_g(g)
        segs = solve(HERO, p, sw)[0]
        c = club_fix.self_clip(segs)
        if c:
            clip.append((g, c))
    R["club_self_clip"] = {"frames": clip, "pass": not clip}

    # 8 silhouettes (id renders): shape IoU of anticipation / contact / zanshin, each cropped to its box at 64 x 64
    if id_dir and os.path.isdir(id_dir):
        from PIL import Image
        def mask(g):
            im = np.asarray(Image.open(os.path.join(id_dir, f"id_{g:04d}.png")).convert("RGB")).astype(int)
            m = (im[..., 0] > 128) & (im[..., 1] < 100) & (im[..., 2] < 100)
            ys, xs = np.nonzero(m)
            if len(xs) == 0:
                return None
            crop = Image.fromarray((m[ys.min():ys.max() + 1, xs.min():xs.max() + 1] * 255).astype(np.uint8)).resize((64, 64))
            return np.asarray(crop) > 127
        sil = {}
        for k, a0, c, z in SIL:
            ms = {g: mask(g) for g in (a0, c, z)}
            def iou(x, y):
                if ms[x] is None or ms[y] is None:
                    return None
                return round(float((ms[x] & ms[y]).sum() / max(1, (ms[x] | ms[y]).sum())), 2)
            sil[k] = {"antic_contact": iou(a0, c), "contact_zanshin": iou(c, z), "antic_zanshin": iou(a0, z)}
        R["silhouette_iou"] = sil
        sep = {}
        for g in KEYF:                      # her outline pixels: share next to background (not MUTE)
            fp = os.path.join(id_dir, f"id_{g:04d}.png")
            if not os.path.exists(fp):
                continue
            im = np.asarray(Image.open(fp).convert("RGB")).astype(int)
            her = ((im[..., 0] > 128) & (im[..., 1] < 100)) | ((im[..., 2] > 128) & (im[..., 0] < 100) & (im[..., 1] < 100))
            mute = (im[..., 1] > 128) & (im[..., 0] < 100)
            bg = ~her & ~mute
            nb_bg = np.zeros_like(her); nb_mu = np.zeros_like(her)
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nb_bg |= np.roll(np.roll(bg, dy, 0), dx, 1)
                nb_mu |= np.roll(np.roll(mute, dy, 0), dx, 1)
            edge = her & (nb_bg | nb_mu)
            n = int(edge.sum())
            sep[str(g)] = round(float((edge & nb_bg & ~nb_mu).sum()) / max(1, n), 2)
        R["outline_on_background"] = sep
    out = os.path.join(O, "v5_sample", "v5_sample_checks.json")
    json.dump(R, open(out, "w"), indent=1, ensure_ascii=False)
    print(json.dumps(R, indent=1, ensure_ascii=False)[:6000])


if __name__ == "__main__":
    main(*sys.argv[1:])
