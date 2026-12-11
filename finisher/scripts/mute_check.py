"""v4.2 (main window, B03 option B): MUTE's arms and axe do not go through MUTE itself or the scene (her: scene_contacts).

python mute_check.py [F0 F1]  (default 444 492)  -> ../mute_check.json
Mesh overlap (BVH) per frame between MUTE's axe / arms / hands and (a) its own head, chest, pelvis, legs, kuwagata, shoulder
plates - joints that touch by construction are left out (a forearm with its upper arm and hand, an upper arm with the
chest and its plate, the hands with the axe they grip), (b) the plaza / haiden meshes and props.
Visible: points where one mesh's edges cross the other's surface (the seam) that the frame's camera sees first (<= 1 cm).
The proxy armour already overlapped in the old B03 raise (v4.2a); "pass" = no visible seam. MC_BLEND / MC_TAG: another
.blend (the v4.2a one) -> mute_check{MC_TAG}.json.
"""
import os
import sys
import json
import bpy
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
O = os.path.abspath(os.path.join(HERE, ".."))
MOVERS = ["enemy_axe", "enemy_r_upperarm", "enemy_l_upperarm", "enemy_r_forearm", "enemy_l_forearm", "enemy_r_hand", "enemy_l_hand"]
BODY = ["enemy_head", "enemy_chest", "enemy_pelvis", "enemy_l_thigh", "enemy_r_thigh", "enemy_l_shin", "enemy_r_shin",
        "enemy_kuwagata", "enemy_plate_l", "enemy_plate_r"]
JOINED = {("enemy_r_upperarm", "enemy_chest"), ("enemy_l_upperarm", "enemy_chest"), ("enemy_r_upperarm", "enemy_plate_r"),
          ("enemy_l_upperarm", "enemy_plate_l")}


def bvh(o):
    m = o.matrix_world
    if abs(m.to_3x3().determinant()) < 1e-12:
        return None
    return BVHTree.FromPolygons([m @ v.co for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons])


def seam_points(oa, ta, tb):
    """points where the edges of mesh A cross the surface of mesh B (the visible line of an interpenetration)"""
    m = oa.matrix_world
    vs = [m @ v.co for v in oa.data.vertices]
    out = []
    for e in oa.data.edges:
        a, b = vs[e.vertices[0]], vs[e.vertices[1]]
        d = b - a
        L = d.length
        if L < 1e-6:
            continue
        r = tb.ray_cast(a, d / L, L)
        if r[0] is not None:
            out.append(r[0])
    return out


def seen(sc, dg, p, names):
    cam = sc.camera.matrix_world.translation
    d = p - cam
    hit, loc, nrm, i, hob, mm = sc.ray_cast(dg, cam, d.normalized(), distance=d.length + 0.05)
    return bool(hit) and hob.name in names and (loc - p).length <= 0.01


def main():
    f0, f1 = (int(sys.argv[-2]), int(sys.argv[-1])) if len(sys.argv) > 2 and sys.argv[-1].isdigit() else (444, 492)
    blend = os.environ.get("MC_BLEND", os.path.join(O, "finisher_previs.blend"))
    tag = os.environ.get("MC_TAG", "")
    bpy.ops.wm.open_mainfile(filepath=blend)
    sc = bpy.context.scene
    ob = bpy.data.objects
    env = [o for o in ob if o.type == "MESH" and o.name.startswith(("env_layer", "prop_"))]
    hits, vis = {}, {}
    for g in range(f0, f1):
        sc.frame_set(g)
        dg = bpy.context.evaluated_depsgraph_get()
        mv = {n: bvh(ob[n]) for n in MOVERS if n in ob}
        bd = {n: bvh(ob[n]) for n in BODY if n in ob}
        ev = {o.name: bvh(o) for o in env}
        for a, ta in mv.items():
            if ta is None:
                continue
            for b, tb in list(bd.items()) + list(ev.items()):
                if tb is None or (a, b) in JOINED:
                    continue
                if ta.overlap(tb):
                    hits.setdefault(f"{a}~{b}", []).append(g)
                    pts = seam_points(ob[a], ta, tb) + seam_points(ob[b], tb, ta)
                    nv = sum(1 for p in pts if seen(sc, dg, p, (a, b)))
                    if nv:
                        vis.setdefault(f"{a}~{b}", {})[g] = nv
    out = {"frames": [f0, f1 - 1], "overlaps": hits, "visible_seam_points": vis,
           "visible_frames": sorted({g for v in vis.values() for g in v}), "pass": not vis}
    json.dump(out, open(os.path.join(O, f"mute_check{tag}.json"), "w"), indent=1)
    print(json.dumps(out))


if __name__ == "__main__":
    main()
