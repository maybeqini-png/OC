"""De-AI checklist (design doc v2 section 9, v1 section 6): the items a grey-model previs can measure.

measure(S) -> dict, S = the checks module (scene loaded, S.R holds the earlier results).
Lid level = fraction of the dark eye inset hidden by the upper lid (from the top), measured on the geometry.
"""
import os
import csv
import math
import numpy as np
import timeline as T
import xiyin

# expected lid level per cut (design doc v2 3.2 ladder); None = transition / no face, checked separately
LADDER = {"A01": "E0", "A02": "E0", "A03": "E0", "A04": "E0", "A05": "E0", "A06": "E0", "A07": "E0", "B01": "E0",
          "B02": "E0", "B03": "E0", "B04": "E0", "B05": "E0", "B06": "E0", "B08": "E4", "B09": "E4", "B10": "E4",
          "B11": "E4", "B12": "E4", "B13": "E5", "B15": "E6", "B16": "E6", "B17": "E6", "C01": "E6", "C02": "E6",
          "C03": "E6", "C05": "E7", "C06": "E7", "C07": "E7", "C08": "E7", "C09": "E7", "C10": "E7", "C11": "E7",
          "C12": "E7", "C13": "E7", "C14": "E7", "C15": "E0"}
LEVEL = {"E0": xiyin.LID_E0, "E4": xiyin.LID_E4, "E5": xiyin.LID_E0, "E6": xiyin.LID_OPEN, "E7": xiyin.LID_E7}
# cuts where a head turn / gaze shift must come after a blink (acting cuts with E0-E5 lids).
# Exempt: B01 (design: E0, no blink), B03/B04/B16/B17 (action, the head follows the body), B07-B12 (E4),
# B14-C14 (E6 / E7: "no blinks when cold"), cards, C16 (E8 closing).
ACTING = ("A01", "A02", "A03", "A04", "A06", "A07", "B02", "B05", "B13", "C15")
NO_BLINK = ("B01", "B07", "B08", "B09", "B10", "B11", "B12", "B14", "B15", "B16", "B17", "C01", "C02", "C03", "C04",
            "C05", "C06", "C07", "C08", "C09", "C10", "C11", "C12", "C13", "C14")
# gaze shifts with the eyes only (no head turn in the grey model): design doc v2 shot list
GAZE = {186: "A04 gaze rises after the slow blink", 336: "A07 side glance (E2)", 552: "B05 side glance back (E2)"}
TURN_YAW, TURN_PITCH = 5.0, 8.0



def pline_distinct(KLd):
    """Pattern line layers: two groups never give the same image on one frame, and no layer is blank."""
    from PIL import Image
    import itertools
    by = {}
    for fn in sorted(os.listdir(KLd)) if os.path.isdir(KLd) else []:
        if "_pline-" in fn:
            by.setdefault(fn[:4], {})[fn.split("_pline-")[1][:-4]] = np.asarray(Image.open(os.path.join(KLd, fn)).convert("L")) < 128
    dup = [f"{f} {a}={b}" for f, L in by.items() for a, b in itertools.combinations(sorted(L), 2) if (L[a] == L[b]).all()]
    empty = [f"{f} {g}" for f, L in by.items() for g, v in L.items() if not v.any()]
    return dup, empty

def cut_of(g):
    return next(c[0] for c in T.CUTS if c[1] <= g < c[2])


def measure(S):
    R = {}
    sc, objs = S.sc, S.objs
    me = objs["hero_head"].data
    dk = [i for i, m in enumerate(me.materials) if m and "dark" in m.name]
    vid = {v for p in me.polygons if p.material_index in dk for v in p.vertices}
    E = np.array([me.vertices[i].co[:] for i in vid])
    E = E[(E[:, 0] < 0) & (E[:, 1] > 0.05)]                    # left eye inset
    zt, zb = float(E[:, 2].max()), float(E[:, 2].min())
    LVlid = S.LV["hero_lid_l"]
    lid, nyaw, npit, wyaw, wpit, front_gap = [], [], [], [], [], []
    ey_front = float(E[:, 1].max())
    for g in range(T.NFRAMES):
        sc.frame_set(g)
        H = np.array(objs["hero_head"].matrix_world)
        L = np.array(objs["hero_lid_l"].matrix_world)
        Cm = np.array(objs["hero_chest"].matrix_world)
        loc = (np.linalg.inv(H) @ (L @ LVlid.T)).T[:, :3]
        fr = loc[loc[:, 1] > loc[:, 1].mean()]
        lid.append(round(float((zt - fr[:, 2].min()) / (zt - zb)), 4))
        front_gap.append(float(loc[:, 1].max() - ey_front))            # the lid must hang in front of the eye surface
        hr = H[:3, :3] / np.linalg.norm(H[:3, :3], axis=0)
        cr = Cm[:3, :3] / np.linalg.norm(Cm[:3, :3], axis=0)
        rel = cr.T @ hr
        nyaw.append(math.degrees(math.atan2(-rel[0, 1], rel[1, 1])))
        npit.append(math.degrees(math.asin(max(-1.0, min(1.0, rel[2, 1])))))
        f = hr[:, 1]
        wyaw.append(math.degrees(math.atan2(-f[0], f[1])))
        wpit.append(math.degrees(math.asin(max(-1.0, min(1.0, f[2])))))
    N = len(lid)
    closed = xiyin.LID_CLOSED

    # -------- item 1: expression ladder on the lids, never fully open before B14
    rows = {}
    for c in T.CUTS:
        cid, a, b = c[0], c[1], c[2]
        exp = LADDER.get(cid)
        if exp is None:
            continue
        want = LEVEL[exp]
        base = [lid[g] for g in range(a, b) if lid[g] < want + 0.02]       # blink drawings sit above the base level
        bad = [g for g in range(a, b) if abs(lid[g] - want) > 0.01 and lid[g] < want]
        rows[cid] = {"level": exp, "expected": want, "measured_base": round(min(base), 3) if base else None,
                     "pass": not bad and bool(base) and abs(min(base) - want) <= 0.01}
    b07 = [lid[g] for g in range(606, 624)]
    trans = {"B07_squeeze_606_623": {"min": min(b07), "pass": min(b07) >= closed - 0.01},
             "B14_rise_951_963": {"start": lid[950], "end": lid[963], "monotonic": all(lid[g + 1] <= lid[g] + 1e-4 for g in range(948, 983)),
                                  "pass": abs(lid[950] - xiyin.LID_E0) <= 0.01 and abs(lid[963] - xiyin.LID_OPEN) <= 0.01},
             "C04_E6_to_E7": {"start": lid[1152], "end": lid[1199], "pass": abs(lid[1152] - xiyin.LID_OPEN) <= 0.01 and abs(lid[1199] - xiyin.LID_E7) <= 0.01},
             "C16_E8_closes": {"start": lid[1752], "end": lid[1799], "pass": abs(lid[1752] - xiyin.LID_E0) <= 0.01 and abs(lid[1799] - closed) <= 0.01}}
    pre = min(lid[:948])
    trans["lid_in_front_of_eye"] = {"min_gap_m": round(min(front_gap), 4), "pass": min(front_gap) > 0.0}
    import json
    anc = json.load(open(os.path.join(S.O, "audio_anchors.json"))).get("eyes_fully_open", [None])[0]
    f_open = next(g for g in range(948, 1008) if lid[g] <= xiyin.LID_OPEN + 0.005)
    trans["B14_fully_open"] = {"measured_frame": f_open, "heartbeat_anchor": anc, "cue_nominal": 966, "pass": f_open == anc}
    R["item1_expression"] = {"cuts": rows, "transitions": trans, "min_level_before_B14": pre,
                             "max_opening_before_B14": round(1.0 - pre, 3),
                             "never_fully_open_before_B14": pre >= 0.40, "E7_lower_than_E0": xiyin.LID_E7 > xiyin.LID_E0,
                             "pass": all(r["pass"] for r in rows.values()) and all(t["pass"] for t in trans.values()) and pre >= 0.40}

    # -------- item 2: blinks are acting - one before every head turn / gaze shift; closed line on the lower 1/5
    blinks = []
    g = 0
    while g < N:
        if lid[g] >= closed - 0.005 and not (606 <= g < 624) and cut_of(g) != "C16":
            b = g
            while b < N - 1 and lid[b + 1] >= closed - 0.005:
                b += 1
            pre, post = min(lid[max(0, g - 12):g]), min(lid[b + 1:b + 13])        # the lid level around the blink
            a = g
            while a > 0 and lid[a - 1] > pre + 0.005:
                a -= 1
            e = b
            while e < N - 1 and lid[e + 1] > post + 0.005:
                e += 1
            blinks.append({"cut": cut_of(g), "start": a, "closed": [g, b], "end": e, "closed_level": lid[g],
                           "drawings": len({lid[k] for k in range(a, e + 1)}) + (b - g) // 3})
            g = e + 1
        else:
            g += 1
    # head turns: movement runs (gaps up to 4 frames = holds on 3s) whose neck AND world direction both change
    turns = []
    g = 1
    mv = lambda k: abs(nyaw[k] - nyaw[k - 1]) > 0.3 or abs(npit[k] - npit[k - 1]) > 0.3
    while g < N:
        if mv(g) and T.CUTS and g not in {c[1] for c in T.CUTS}:
            a = g
            last = g
            k = g + 1
            while k < N and k - last <= 4 and cut_of(k) == cut_of(a):
                if mv(k):
                    last = k
                k += 1
            dy, dp = nyaw[last] - nyaw[a - 1], npit[last] - npit[a - 1]
            wy, wp = wyaw[last] - wyaw[a - 1], wpit[last] - wpit[a - 1]
            wy = (wy + 180.0) % 360.0 - 180.0
            yaw_turn = abs(dy) >= TURN_YAW and abs(wy) >= TURN_YAW
            pit_turn = abs(dp) >= TURN_PITCH and abs(wp) >= TURN_PITCH and dp * wp > 0
            if yaw_turn or pit_turn:
                # onset = first frame the turning component itself moves (a run can start with a body move, e.g. B05 rising)
                on = [k for k in range(a, last + 1) if (yaw_turn and abs(nyaw[k] - nyaw[a - 1]) > 0.5) or (pit_turn and abs(npit[k] - npit[a - 1]) > 0.5)]
                turns.append({"cut": cut_of(a), "onset": on[0] if on else a, "run": [a, last], "neck_yaw": round(dy, 1), "neck_pitch": round(dp, 1),
                              "world_yaw": round(wy, 1), "world_pitch": round(wp, 1)})
            g = last + 1
        else:
            g += 1
    events = [dict(t, kind="head turn") for t in turns if t["cut"] in ACTING]
    events += [{"cut": cut_of(f), "onset": f, "kind": "gaze shift", "note": n} for f, n in GAZE.items()]
    for ev in events:
        f = ev["onset"]
        prev = [bl for bl in blinks if bl["end"] < f and f - bl["end"] <= 7 and cut_of(bl["start"]) == ev["cut"]]
        ev["blink_before"] = prev[-1]["closed"] if prev else None
        ev["frames_after_blink"] = f - prev[-1]["end"] if prev else None
        ev["pass"] = bool(prev)
    closed_lv = sorted({bl["closed_level"] for bl in blinks})
    forbidden = [bl for bl in blinks if bl["cut"] in NO_BLINK]
    slow = [bl for bl in blinks if bl["cut"] == "A04"]
    slow_ok = bool(slow) and slow[0]["closed"][1] - slow[0]["closed"][0] + 1 >= 6
    bp = os.path.join(S.O, "prompts", "stepB_blinks.csv")
    sheet = sorted((r["cut"], int(r["first_frame"])) for r in csv.DictReader(open(bp, encoding="utf-8"))) if os.path.exists(bp) else []
    scene_b = sorted((x["cut"], x["start"]) for x in blinks)
    R["item2_blinks"] = {"stepB_blinks_csv_matches_scene": sheet == scene_b, "blinks": blinks, "turns_all": turns, "acting_events": events,
                         "closed_line_levels": closed_lv, "closed_line_on_lower_fifth": all(abs(v - 0.80) <= 0.01 for v in closed_lv),
                         "blinks_in_no_blink_cuts": forbidden, "A04_slow_blink_closed_held_frames": (slow[0]["closed"][1] - slow[0]["closed"][0] + 1) if slow else None,
                         "exempt_cuts": "B01 (no blink by design), B03/B04/B16/B17 action, B07-B12 E4, B14-C14 E6/E7 (no blinks when cold), C16 E8",
                         "pass": all(e["pass"] for e in events) and all(abs(v - 0.80) <= 0.01 for v in closed_lv) and not forbidden and slow_ok
                         and sheet == scene_b}

    # -------- item 3: ears / tail lead the body (measured in checks41.ears)
    ea = S.R.get("v41", {}).get("ears", {})
    R["item3_ears_lead"] = {"lead": ea.get("lead"), "pass": ea.get("pass")}

    # -------- item 4: no sliding layers - Step A has no 2D layer transforms; B17 axe is 6 key drawings
    sb = os.path.join(S.O, "prompts", "stepB_drawings.csv")
    b17 = [r for r in csv.DictReader(open(sb, encoding="utf-8"))] if os.path.exists(sb) else []
    b17 = [r for r in b17 if r.get("cut") == "B17"]
    R["item4_no_sliding"] = {"B17_axe_drawings": len(b17), "note": "previs motion is all 3D; post only moves whole frames (shake / push); "
                             "the per-layer rule applies to the Step B composite", "pass": len(b17) >= 6}

    # -------- item 5: rule patterns from Blender line art (line pass for every Step B drawing frame)
    kfl = os.path.join(S.O, "passes", "line")
    have = sorted(os.listdir(kfl)) if os.path.isdir(kfl) else []
    import keyframes as K
    kf = K.drawing_frames()
    missing = [f for f in kf if not any(n.startswith(f"{f:04d}") or n.startswith(f"line_{f:04d}") or f"{f:04d}" in n for n in have)]
    pat = {"lattice doors": "lattice", "coffered ceiling": "coffer_frame", "misu blinds": "misu", "pillar rows": "nj_pillar", "mirror-back halo": "glow_L"}
    used = {k: any(s.material and s.material.name == m for ob in objs if ob.type == "MESH" for s in ob.material_slots) for k, m in pat.items()}
    used["mirror-back halo"] = used["mirror-back halo"] and any(n.startswith("fx_halo") for n in S.LV)
    KLd = os.path.join(S.O, "keyframes_layers")
    pl = {g: sum(1 for fn in os.listdir(KLd) if fn.endswith(f"_pline-{g}.png")) if os.path.isdir(KLd) else 0
          for g in ("lattice", "coffer", "misu", "pillars", "halo")}
    dup, empty = pline_distinct(KLd)
    R["item5_line_art"] = {"line_pass_frames": len(have), "drawing_frames": len(kf), "missing": missing[:20],
                           "pattern_geometry": used, "pattern_line_layers_per_group": pl,
                           "identical_group_layers": dup[:10], "empty_group_layers": empty[:10],
                           "prompt_rule": "由线稿层给出" in txt if (txt := open(os.path.join(S.O, "prompts", "00_总则.md"), encoding="utf-8").read()) else False,
                           "pass": not missing and bool(have) and all(used.values()) and all(pl.values()) and not dup and not empty}

    # -------- item 6: gold only on the halo, dust and metal fittings (Step B colour; previs keeps them as separate masks)
    pr = os.path.join(S.O, "prompts", "00_总则.md")
    txt = open(pr, encoding="utf-8").read() if os.path.exists(pr) else ""
    mats = {m.name for m in S.bpy.data.materials}
    tagged = {m.name: m.get("gold") for m in S.bpy.data.materials if m.get("gold")}
    gold_obs = sorted({ob.name for ob in objs if ob.type == "MESH" for sl in ob.material_slots if sl.material and sl.material.name in tagged})
    R["item6_gold_tags"] = {"tagged_materials": tagged, "objects": len(gold_obs),
                            "object_prefixes": sorted({"_".join(n.split("_")[:2]) for n in gold_obs}),
                            "pass": set(tagged) == {"glow_L", "glow_R", "shaftdust", "kanagu"}}
    R["item6_gold"] = {"prompt_rule": "金色只在光环" in txt, "separate_materials": {k: k in mats for k in ("glow_L", "glow_R", "dust", "shaftdust", "kanagu")},
                       "note": "the grey model has no colour; the rule is enforced in every prompt and checked on the Step B images",
                       "pass": "金色只在光环" in txt and all(k in mats for k in ("glow_L", "glow_R", "dust", "shaftdust", "kanagu"))}

    # -------- items 7 / 8: every sound has a source (sha256, licence), silences below -60 dBFS
    au = S.R.get("audio", {})
    R["item7_sound_sources"] = {"unmatched_rows": au.get("unmatched_rows", []), "pass": au.get("pass") and not au.get("unmatched_rows")}
    sil = au.get("silence", {})
    R["item8_silences"] = {"windows": sil, "C05_covered_by": [k for k in sil if k.startswith("C04_C06")],
                           "pass": bool(sil) and all(v.get("pass") and v.get("peak_dbfs", 0) < -60 for v in sil.values())}

    # -------- v1 section 6 item 8: title cards sit on a sound node
    cues = []
    for d in (os.path.join(S.O, "..", "oc", "finisher", "audio"), "/home/user/oc/finisher/audio"):
        p_ = os.path.join(d, "sfx_cues.csv")
        if os.path.exists(p_):
            cues = list(csv.DictReader(open(p_, encoding="utf-8")))
            break
    cf = sorted({int(float(r[k])) for r in cues for k in ("frame_in", "frame_out") if r.get(k)})     # hard ins and outs are both nodes
    sil_starts = [int(k.split("_")[-2]) for k in S.R.get("audio", {}).get("silence", {})]     # hard cut to digital zero
    cf = sorted(set(cf) | set(sil_starts))
    cards = {c[0]: c[1] for c in T.CUTS if c[5] is None}
    card_rows = {cid: {"first_frame": f0, "nearest_cue": min(cf, key=lambda x: abs(x - f0)) if cf else None} for cid, f0 in cards.items()}
    for v in card_rows.values():
        v["pass"] = v["nearest_cue"] is not None and abs(v["nearest_cue"] - v["first_frame"]) <= 1
    R["v1_item8_cards_on_sound"] = {"cards": card_rows, "pass": all(v["pass"] for v in card_rows.values())}

    R["lid_per_frame"] = lid
    R["pass"] = all(R[k]["pass"] for k in R if k.startswith("item"))
    return R


# ================================================================== brief v1 section 2: the tutorial conclusions
def tutorial(S):
    """Items 1-9 of the main window's tutorial list (brief v1 2: ADK / FRAN-LOCK / 擎苍与爱 / ZeteroGeneouZ / 云途归痕)."""
    import json
    import colorsys
    from PIL import Image
    import keyframes as K
    import seedance_plan as SP
    import camwords
    O, R0 = S.O, S.R
    R = {}
    KL = os.path.join(O, "keyframes_layers")
    kf = K.drawing_frames()
    # 3 neutral grey: every material colour (base and emission) has saturation 0 (rule: <= 0.3)
    sat = {}
    for m in S.bpy.data.materials:
        if not m.use_nodes:
            continue
        for nd in m.node_tree.nodes:
            for key in ("Base Color", "Emission Color", "Color"):
                if key in nd.inputs and hasattr(nd.inputs[key], "default_value") and len(nd.inputs[key].default_value) >= 3:
                    c = nd.inputs[key].default_value
                    sat[f"{m.name}.{key}"] = round(colorsys.rgb_to_hsv(*[max(0.0, min(1.0, x)) for x in c[:3]])[1], 4)
    R["t3_neutral_grey"] = {"max_saturation": max(sat.values()), "colours_checked": len(sat), "pass": max(sat.values()) <= 0.3}
    # 2 the grey model sits in a lit scene (repaint inputs and Seedance references are not flat puppets on a flat ground).
    #   Subject = the hero, except in her POV (B10) or where she is under 1 % of the frame -> the enemy; its shading range
    #   is measured on the char layer (scene lights only). The scene around it is measured on the 1080p keyframe (the full
    #   lit grey scene the repaint starts from): the char layer hides the environment, and inside the naijin domain what is
    #   left there is the domain's dark void by design, so the first version of this check (char-layer background) flagged
    #   those frames; it is kept below as information.
    lit = []
    for f in kf:
        p, q = os.path.join(KL, f"{f:04d}_{cut_of(f)}_char.png"), os.path.join(O, "passes", "id", f"id_{f:04d}.png")
        b = os.path.join(O, "keyframes", f"beauty_{f:04d}.png")
        if not (os.path.exists(p) and os.path.exists(q) and os.path.exists(b)):
            continue
        a = np.asarray(Image.open(p).convert("L")).astype(float) / 255.0
        be = np.asarray(Image.open(b).convert("L")).astype(float) / 255.0
        m = np.asarray(Image.open(q).convert("RGB"))
        if m.shape[:2] != a.shape or be.shape != a.shape:
            continue
        hero = (m[..., 0] > 128) & (m[..., 1] < 100) & (m[..., 2] < 100)
        enemy = (m[..., 1] > 128) & (m[..., 0] < 100) & (m[..., 2] < 100)
        subj, who = (enemy, "enemy") if cut_of(f) == "B10" or hero.mean() < 0.01 else (hero, "hero")
        envm = (m.max(axis=2) < 30)
        if subj.sum() < 500:
            continue
        sv = a[subj]
        lit.append({"frame": f, "subject": who, "subject_shading_p5_p95": round(float(np.percentile(sv, 95) - np.percentile(sv, 5)), 3),
                    "scene_std_keyframe": round(float(be[envm].std()), 3) if envm.any() else None,
                    "char_layer_background_std": round(float(a[envm].std()), 3) if envm.any() else None})
    bad = [x for x in lit if x["subject_shading_p5_p95"] < 0.08 or (x["scene_std_keyframe"] is not None and x["scene_std_keyframe"] < 0.02)]
    lights = [o.name for o in S.bpy.data.objects if o.type == "LIGHT"]
    old_flags = [x["frame"] for x in lit if x["char_layer_background_std"] is not None and x["char_layer_background_std"] < 0.02]
    R["t2_lit_grey_model"] = {"frames_measured": len(lit), "flat_frames": bad[:20], "scene_lights": lights,
                              "min_subject_shading": min((x["subject_shading_p5_p95"] for x in lit), default=None),
                              "min_scene_std_keyframe": min((x["scene_std_keyframe"] for x in lit if x["scene_std_keyframe"] is not None), default=None),
                              "first_version_flags_char_layer_background": old_flags,
                              "note": "char layer lit by the scene lights (cast shadows, sky / domain behind); keyframe = full lit grey scene",
                              "pass": bool(lit) and not bad and bool(lights)}
    # 4 clean version: no guides / text / overlays - every clean frame is the render itself (documented desaturation
    #   in the time stop, black title cards, C11 impact markers replaced by the previous frame)
    cl = R0.get("clean", {})
    R["t4_clean_version"] = {"card_frames_black": cl.get("card_frames_black"), "impact_frames_review_only": cl.get("b07_impact_review_only"),
                             "separate_files": all(os.path.exists(os.path.join(O, n)) for n in ("previs_clean_75s.mp4", "previs_review_75s.mp4")),
                             "pass": bool(cl.get("card_frames_black")) and bool(cl.get("b07_impact_review_only"))
                             and all(os.path.exists(os.path.join(O, n)) for n in ("previs_clean_75s.mp4", "previs_review_75s.mp4"))}
    # 5 puppets with full limb segments; subject >= 10 % of the frame (A01 / B10 / C05 exemptions as before)
    limbs = [f"{c}_{s}_{p}" for c in ("hero", "enemy") for s in ("l", "r") for p in ("upperarm", "forearm", "thigh", "shin", "foot")]
    miss = [n for n in limbs if n not in S.LV]
    R["t5_puppets_coverage"] = {"limb_segments_missing": miss, "coverage_pass": R0.get("coverage", {}).get("pass"),
                                "pass": not miss and bool(R0.get("coverage", {}).get("pass"))}
    # 6 one action per Seedance generation
    rows = list(csv.DictReader(open(os.path.join(O, "seedance_refs.csv")))) if os.path.exists(os.path.join(O, "seedance_refs.csv")) else []
    segs = SP.segments()
    sb = os.path.join(O, "prompts", "stepB_drawings.csv")
    dr = {int(r["frame"]) for r in csv.DictReader(open(sb, encoding="utf-8"))} if os.path.exists(sb) else set()
    R["t6_one_action_per_generation"] = {"generations": len(rows), "planned": len(segs), "video_cuts": len(SP.PLAN),
                                         "split": {k: [s[0] for s in v] for k, v in SP.PLAN.items() if len(v) > 1},
                                         "boundary_drawings_in_list": all(f in dr for f in SP.BOUNDARY_DRAWINGS),
                                         "pass": len(rows) == len(segs) and all(r.get("action") for r in rows) and all(f in dr for f in SP.BOUNDARY_DRAWINGS)}
    # 7 no camera words in the prompts
    cw = json.load(open(os.path.join(O, "camera_words_removed.json"))) if os.path.exists(os.path.join(O, "camera_words_removed.json")) else {}
    now = sum(len(v) for v in camwords.scan(os.path.join(O, "prompts")).values())
    R["t7_no_camera_words"] = {"removed": cw.get("before_total"), "removed_by_word": cw.get("before_by_word"), "left": now, "pass": now == 0 and bool(cw)}
    # 8 beats measured frame by frame and written into the exposure sheet and the QA
    bt = R0.get("beat_tool_clean", {})
    rows_s = list(csv.DictReader(open(os.path.join(O, "exposure_sheet.csv"), encoding="utf-8")))
    have = sum(1 for r in rows_s if r.get("beat_measured"))
    R["t8_measured_beats"] = {"runs_matching": bt.get("runs_matching"), "runs_total": bt.get("runs_total"),
                              "sheet_frames_with_measured_beat": have, "sheet_frames": len(rows_s),
                              "pass": have == len(rows_s) and bt.get("runs_total") is not None}
    # 9 compositing layers for the Step B grade (ADK order is Step B): light/shadow, contact shadow, occlusion (ID),
    #   line art (whole scene + one layer per rule-pattern group), FX, char, bg, depth
    need = {"char": "{f:04d}_{c}_char.png", "fx": "{f:04d}_{c}_fx.png", "bg": "{f:04d}_{c}_bg.png", "shadow": "{f:04d}_{c}_shadow.png",
            "ao": "{f:04d}_{c}_ao.png"}
    missing = {k: [f for f in kf if not os.path.exists(os.path.join(KL, v.format(f=f, c=cut_of(f))))] for k, v in need.items()}
    for k, d in (("id", "id"), ("depth", "depth"), ("line", "line")):
        missing[k] = [f for f in kf if not os.path.exists(os.path.join(O, "passes", d, f"{d}_{f:04d}.png"))]
    pl = {g: sum(1 for fn in os.listdir(KL) if fn.endswith(f"_pline-{g}.png")) if os.path.isdir(KL) else 0
          for g in ("lattice", "coffer", "misu", "pillars", "halo")}
    R["t9_comp_layers"] = {"drawing_frames": len(kf), "missing": {k: v[:10] for k, v in missing.items() if v},
                           "pattern_line_layers": pl, "pass": not any(missing.values()) and all(pl.values())}
    # 1 division of labour: 3D = space / motion / camera / time; 2D = identity, texture, light colour, FX
    R["t1_division"] = {"camera_only_in_previs": R["t7_no_camera_words"]["pass"], "fx_as_layers": not missing.get("fx"),
                        "light_colour_in_prompts_not_previs": R["t3_neutral_grey"]["pass"],
                        "pass": R["t7_no_camera_words"]["pass"] and not missing.get("fx") and R["t3_neutral_grey"]["pass"]}
    R["pass"] = all(v["pass"] for k, v in R.items() if isinstance(v, dict))
    return R
