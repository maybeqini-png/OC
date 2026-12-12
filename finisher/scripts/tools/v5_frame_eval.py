"""v5: per-frame framing numbers from the authored cameras (no render): her projected height / frame height,
screen x of her and MUTE (axis side), camera speed. python tools/v5_frame_eval.py A B [out.json]"""
import bpy  # noqa: F401  (mathutils)
import json
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import act12 as A
import anim
from mathutils import Vector as V

SENSOR = 36.0
ASPECT = 9.0 / 16.0
HER_PTS = ("hero_head", "hero_ear_l", "hero_ear_r", "hero_l_foot", "hero_r_foot", "hero_pelvis", "hero_chest")


def proj(c, p):
    M = anim.cam_matrix(c)
    q = M.inverted() @ V(p)
    if q.z >= -1e-6:
        return None
    k = c["lens"] / SENSOR
    return (q.x / -q.z) * k + c["shift_x"], (q.y / -q.z) * k + c["shift_y"]


def frame(g):
    st = A.char_state(g)[0]
    c = A.camera_state(g)
    pts = [proj(c, st[n].translation) for n in HER_PTS if n in st]
    top = st["hero_head"] @ V((0, 0.0, 0.20))
    pts.append(proj(c, top))
    pts = [p for p in pts if p]
    ys = [p[1] for p in pts]
    h = (max(ys) - min(ys)) / ASPECT if ys else 0.0
    her = proj(c, st["hero_pelvis"].translation)
    mute = proj(c, st["enemy_pelvis"].translation)
    return dict(g=g, her_h=round(h, 3), her_x=round(her[0], 3) if her else None, mute_x=round(mute[0], 3) if mute else None,
                eye=[round(x, 4) for x in c["eye"]], tgt=[round(x, 4) for x in c["target"]], lens=c["lens"])


def main(a, b, out=None):
    rows = [frame(g) for g in range(a, b)]
    for r0, r1 in zip(rows, rows[1:]):
        r1["eye_speed"] = round((V(r1["eye"]) - V(r0["eye"])).length * 24, 3)
        d0 = (V(r0["tgt"]) - V(r0["eye"])).normalized()
        d1 = (V(r1["tgt"]) - V(r1["eye"])).normalized()
        r1["ang_speed"] = round(math.degrees(d0.angle(d1, 0.0)) * 24, 1)
    if out:
        json.dump(rows, open(out, "w"), indent=0)
    for r in rows:
        side = "L" if (r["her_x"] is not None and r["mute_x"] is not None and r["her_x"] < r["mute_x"]) else "R"
        print(r["g"], "h", r["her_h"], "her_x", r["her_x"], "mute_x", r["mute_x"], side, "v", r.get("eye_speed"), "w", r.get("ang_speed"))


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else None)
