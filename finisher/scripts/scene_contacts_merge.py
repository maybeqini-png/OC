"""v4.2 (main window, contact scan): merge the per-frame rows of scene_contacts.py into contact runs, classify them and
label each place: designed contact (within its limit) / slash / fixed / hidden, no effect / visible, not fixed.

Rows: ../scene_contacts_F0_F1.json (the current .blend) and ../scene_contacts_before_F0_F1.json (the v4.2a .blend that
the full beauty pass was rendered from, before these fixes). Output: ../scene_contacts.json.

Designed contacts (limit = deepest allowed penetration):
  feet on the ground / steps / floor boards: 7 mm (main window, A: the foot mesh sits a fixed 6.4 mm in; see feet_px)
  B04 feet on the haft 501-509; kojiri taps B03 456 / 470, B04 510-513 (helmet), B16 1038-1041 (haft); kojiri on
  the slab C03-C05 1164-1199 and at rest B08-B09 646-719; B07 the axe meets her head 606-607; B08 her back on the
  pillar 632-646; she sits / lies on the ground B08-B11 646-815 (body, hands, sleeves, hair, cord, beads, tail);
  the bead fragments born on the cord at 672: 5 mm
Slash (main window, B): the blade in MUTE inside a C09 swing (hit - 4 .. end of its hit-stop) and the C11 cut
  1496-1505 (MUTE is the painting on the big ema by then): no depth limit, listed as "slash".
Everything else: limit 0 (no intersection).
"""
import os
import json
import glob

HERE = os.path.dirname(os.path.abspath(__file__))
O = os.path.abspath(os.path.join(HERE, ".."))
FEET = ("hero_l_foot", "hero_r_foot")
FLOOR = ("ground", "env_layer", "nj_floor")
C09 = [(1380, 1384), (1392, 1396), (1404, 1408), (1416, 1420)]


def kind(r):
    """-> (category, limit m) for one row."""
    g, h, o = r["g"], r["her"], r["obj"]
    if h == "sword_blade" and o.startswith("enemy_") and any(a - 4 <= g <= b for a, b in C09):
        return "slash C09", None
    if h == "sword_blade" and (o.startswith("nj_ema") or o.startswith("enemy_")) and 1496 <= g <= 1505:
        return "slash C11 (MUTE is the painting on the big ema)", None
    if h in FEET and o.startswith(FLOOR):
        return "feet on the ground (fixed 6.4 mm foot offset)", 0.007
    if h in FEET and o == "enemy_axe" and 501 <= g <= 509:
        return "B04 feet on the haft", 0.005
    if h == "hero_scabbard":
        if o.startswith(("enemy_r_forearm", "enemy_r_hand")) and 455 <= g <= 457:
            return "B03 kojiri on the wrist", 0.005
        if o.startswith(("enemy_r_shin", "enemy_r_thigh")) and 469 <= g <= 471:
            return "B03 kojiri on the knee", 0.005
        if o.startswith(("enemy_head", "enemy_kuwagata")) and 510 <= g <= 513:
            return "B04 kojiri on the helmet", 0.005
        if o == "enemy_axe" and 1037 <= g <= 1042:
            return "B16 kojiri on the haft", 0.005
        if o.startswith(FLOOR) and (1164 <= g <= 1199 or 646 <= g <= 719):
            return "kojiri on the slab", 0.005
    if 606 <= g <= 607 and o.startswith(("enemy_axe", "enemy_r_hand")) and h.startswith(("hero_head", "hero_hair", "hero_ear", "hero_lid", "hero_ahoge", "hero_jaw")):
        return "B07 the axe meets her head", 0.005
    if 632 <= g <= 646 and o.startswith("env_layer") and h in ("hero_chest", "hero_pelvis"):
        return "B08 her back on the pillar", 0.005
    if 646 <= g <= 815 and o.startswith(FLOOR):
        return "B08-B11 sitting / lying on the ground", 0.005
    if g == 672 and o.startswith("fx_frag") and h.startswith(("hero_cord", "hero_bead")):
        return "B09 the fragments are born on the cord", 0.005
    return "other", 0.0


LABEL = {"fixed": "已改", "hidden, no effect": "看不见，不影响", "designed contact within its limit": "设计接触（限内）",
         "slash (designed, main window B)": "斩击", "visible, not fixed": "看得见，未改"}


def rng(fr):
    out, s, p = [], None, None
    for f in fr:
        if s is None:
            s = p = f
        elif f == p + 1:
            p = f
        else:
            out.append([s, p])
            s = p = f
    if s is not None:
        out.append([s, p])
    return out


def load(pattern):
    rows = []
    for f in sorted(glob.glob(os.path.join(O, pattern))):
        rows += json.load(open(f))
    return rows


def runs(rows):
    """{(her, obj group, category): {frames, max depth, visible frames, over-limit frames, visible over-limit frames}}"""
    out = {}
    for r in rows:
        cat, lim = kind(r)
        og = r["obj"] if r["obj"].startswith(("ground", "enemy_axe", "nj_ema")) else (
            "MUTE" if r["obj"].startswith("enemy_") else ("plaza (ground / steps / pillars)" if r["obj"].startswith("env_layer") else r["obj"].rstrip("0123456789_")))
        k = (r["her"], og, cat)
        e = out.setdefault(k, {"frames": set(), "depth": 0.0, "vis": set(), "over": set(), "vis_over": set(), "limit": lim})
        e["frames"].add(r["g"])
        e["depth"] = max(e["depth"], r["depth"])
        if r["visible"]:
            e["vis"].add(r["g"])
        if lim is not None and r["depth"] > lim + 1e-9:
            e["over"].add(r["g"])
            if r["visible"]:
                e["vis_over"].add(r["g"])
    return out


def main():
    after = load("scene_contacts_[0-9]*_*.json")
    before = load("scene_contacts_before_*_*.json")
    A, B = runs(after), runs(before)
    places = []
    for k in sorted(set(A) | set(B)):
        a, b = A.get(k), B.get(k)
        cat = k[2]
        row = {"her": k[0], "scene": k[1], "kind": cat,
               "limit_mm": None if (a or b)["limit"] is None else round(1000 * (a or b)["limit"], 1)}
        if b:
            row["before"] = {"frames": rng(sorted(b["frames"])), "max_mm": round(1000 * b["depth"], 1),
                             "over_limit_frames": len(b["over"]), "visible_over_limit_frames": len(b["vis_over"])}
        if a:
            row["now"] = {"frames": rng(sorted(a["frames"])), "max_mm": round(1000 * a["depth"], 1),
                          "over_limit_frames": len(a["over"]), "visible_over_limit_frames": len(a["vis_over"]),
                          "visible_over_limit": rng(sorted(a["vis_over"]))}
        if cat.startswith("slash"):
            row["status"] = "slash (designed, main window B)"
        elif not a or not a["over"]:
            row["status"] = "fixed" if (b and b["over"]) else "designed contact within its limit"
        elif not a["vis_over"]:
            row["status"] = "hidden, no effect"
        else:
            row["status"] = "visible, not fixed"
        places.append(row)
    st = {}
    for p in places:
        p["label"] = LABEL[p["status"]]
        st[p["label"]] = st.get(p["label"], 0) + 1
    feet = json.load(open(os.path.join(O, "feet_px.json"))) if os.path.exists(os.path.join(O, "feet_px.json")) else {}
    out = {"what": "her parts (body, clothes, hair, tail, sword, scabbard, sageo cord, beads) against the scene objects (MUTE "
                   "and its axe, the plaza ground / steps / pillars, props, bead fragments, inner sanctuary), every frame; "
                   "depth both ways on the real keyed meshes; visible = the overlap can be seen in that frame's camera",
           "limits": {"designed contacts": "5 mm", "feet on the ground": "7 mm (fixed 6.4 mm foot offset; main window A)",
                      "slash": "none (main window B)", "everything else": "0"},
           "status_counts": st,
           "visible_not_fixed": [p for p in places if p["status"] == "visible, not fixed"],
           "feet_offset_px_per_cut": feet,
           "places": places}
    json.dump(out, open(os.path.join(O, "scene_contacts.json"), "w"), indent=1, ensure_ascii=False)
    for f in glob.glob(os.path.join(O, "scene_contacts_[0-9]*_*.json")):
        os.remove(f)
    print(json.dumps(st, ensure_ascii=False))
    print(json.dumps(out["visible_not_fixed"], ensure_ascii=False)[:1500])


if __name__ == "__main__":
    main()
