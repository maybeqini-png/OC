"""v4.2 (main window, after the first v4.2 report): where do her parts go into scene objects, how deep, and can it be
seen in that frame's camera. Real keyed meshes of the baked .blend, every frame.

python scene_contacts.py F0 F1       -> ../scene_contacts_F0_F1.json (raw rows; run ranges in parallel)
python scene_contacts.py merge       -> ../scene_contacts.json (rows grouped into contact runs, classified, labelled)
SC_BLEND=<file> SC_TAG=before_ python scene_contacts.py F0 F1   scan another .blend (the v4.2a state before the fixes)

Her parts: every visible hero_ / sword_ mesh (body, clothes, sleeves, hair, ears, tail, sword, scabbard, sageo cord, beads).
Scene: MUTE (enemy_: body, armour, axe), the plaza (env_layer: ground, steps, haiden pillars; prop_: lantern, bell, ema),
the bead fragments (fx_frag), the inner sanctuary (nj_: floor boards, pillars, walls, ema, stand, ...).
Per frame and pair whose BVHs overlap: depth = deepest vertex of one mesh behind the other's nearest face (sign from that
face's normal), both ways; the overlapping triangles' centres are tested against the frame's camera (in frame, and the
first surface along the view ray is within 2 cm of the point) -> visible.
"""
import os
import sys
import json
import math

HERE = os.path.dirname(os.path.abspath(__file__))
O = os.path.abspath(os.path.join(HERE, ".."))
SCENE = ("env_layer", "prop_", "enemy_", "fx_frag", "nj_")
HERS = ("hero_", "sword_")
SKIP = ("hero_kojiri_dust",)


def scan(f0, f1):
    import bpy
    import numpy as np
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    from bpy_extras.object_utils import world_to_camera_view
    bpy.ops.wm.open_mainfile(filepath=os.environ.get("SC_BLEND") or os.path.join(O, "finisher_previs.blend"))
    sc = bpy.context.scene
    obs = [o for o in bpy.data.objects if o.type == "MESH"]
    hers = [o for o in obs if o.name.startswith(HERS) and not o.name.startswith(SKIP)]
    scene = [o for o in obs if o.name.startswith(SCENE)]
    occl = [o for o in obs if o.name.startswith(HERS + SCENE) and not o.name.startswith(SKIP)]
    LV = {o.name: np.array([list(v.co) + [1.0] for v in o.data.vertices]) for o in obs}
    PO = {o.name: [tuple(p.vertices) for p in o.data.polygons] for o in obs}
    LC = {n: (v[:, :3].mean(axis=0), float(np.max(np.linalg.norm(v[:, :3] - v[:, :3].mean(axis=0), axis=1)))) for n, v in LV.items() if len(v)}
    # her meshes: vertices + points every <= 2 cm along the edges (a long thin part can pierce a thin slab between vertices)
    SAMP = {}
    for o in hers:
        lv = LV[o.name]
        edges = {(min(a, b), max(a, b)) for poly in PO[o.name] for a, b in zip(poly, poly[1:] + poly[:1])}
        pts = [lv]
        for a, b in edges:
            L = float(np.linalg.norm(lv[a, :3] - lv[b, :3]))
            k = int(L / 0.02)
            if k >= 1:
                t = np.linspace(0, 1, k + 2)[1:-1][:, None]
                pts.append(lv[a] * (1 - t) + lv[b] * t)
        SAMP[o.name] = np.concatenate(pts)
    NJF = [o for o in obs if o.name.startswith("nj_floor")]
    rows = []

    def M(o):
        return np.array(o.matrix_world)

    def vis(o):
        m = M(o)
        return (not o.hide_render) and abs(np.linalg.det(m[:3, :3])) > 1e-9

    def world(o):
        return (LV[o.name] @ M(o).T)[:, :3]

    def bvh_of(o, wv=None):
        wv = world(o) if wv is None else wv
        return BVHTree.FromPolygons([Vector(x) for x in wv], PO[o.name])

    def closed(n):
        from collections import Counter
        c = Counter()
        for poly in PO[n]:
            for k in range(len(poly)):
                e = (poly[k], poly[(k + 1) % len(poly)])
                c[(min(e), max(e))] += 1
        return bool(c) and all(v == 2 for v in c.values())
    CLOSED = {o.name: closed(o.name) for o in obs if o.name in PO}
    DIRS = [Vector((0.31, 0.53, 0.79)).normalized(), Vector((-0.67, 0.21, -0.71)).normalized(), Vector((0.12, -0.93, 0.35)).normalized()]

    def parity_inside(b, x):
        odd = 0
        for d in DIRS:
            cnt, o_ = 0, x.copy()
            for _ in range(40):
                h = b.ray_cast(o_, d, 100.0)
                if h[0] is None:
                    break
                cnt += 1
                o_ = h[0] + d * 1e-5
            odd += cnt % 2
        return odd >= 2

    def depth_in(wv_a, b, closed_b):
        """deepest vertex of A inside B (m) and that point: closed B -> ray parity and behind the nearest face, distance to B's surface;
        open B (the plaza ground, cards) -> behind the nearest face (its normal), within 10 cm"""
        best, at = 0.0, None
        for x in wv_a:
            xv = Vector(x)
            loc, nrm, idx, d = b.find_nearest(xv, 0.5)
            if loc is None:
                continue
            if closed_b:                         # (both tests: merged meshes with coincident faces fool the parity alone)
                if d > best and nrm is not None and (xv - loc).dot(nrm) < 0 and parity_inside(b, xv):
                    best, at = d, x
            elif nrm is not None and d < 0.10 and (xv - loc).dot(nrm) < -1e-6 and d > best:
                best, at = d, x
        return best, at
    static_bvh = {}
    for g in range(f0, f1):
        sc.frame_set(g)
        H = [o for o in hers if vis(o)]
        if not H:
            continue
        hw = {o.name: world(o) for o in H}
        allv = np.concatenate(list(hw.values()))
        c0 = allv.mean(axis=0)
        r0 = float(np.max(np.linalg.norm(allv - c0, axis=1)))
        cand = []
        for o in scene:
            if not vis(o):
                continue
            m = M(o)
            c, r = LC[o.name]
            cw = (m @ np.append(c, 1.0))[:3]
            if np.linalg.norm(cw - c0) <= r0 + r * float(np.max(np.linalg.norm(m[:3, :3], axis=0))) + 0.01:
                cand.append(o)
        frame_rows = []
        # the ground as a half-space: plaza top z = 0; in the inner sanctuary the floor boards' top
        nj = [o for o in NJF if vis(o)]
        gz = max(float(world(o)[:, 2].max()) for o in nj) if nj else 0.0
        for n in hw:
            o = bpy.data.objects[n]
            sp = (SAMP[n] @ M(o).T)[:, :3]
            k = int(np.argmin(sp[:, 2]))
            d = gz - float(sp[k, 2])
            if d > 1e-4:
                frame_rows.append(dict(g=g, her=n, obj="ground_nj" if nj else "ground", depth=round(d, 4),
                                       at=[round(float(x), 3) for x in sp[k]], pts=[sp[k].tolist()], min_z=round(float(sp[k, 2]), 4)))
        hb = {n: BVHTree.FromPolygons([Vector(x) for x in v], PO[n]) for n, v in hw.items()}
        for o in cand:
            key = (o.name, tuple(np.round(M(o).ravel(), 6)))
            if key not in static_bvh:
                wv = world(o)
                static_bvh[key] = (BVHTree.FromPolygons([Vector(x) for x in wv], PO[o.name]), wv)
                if len(static_bvh) > 4000:
                    static_bvh.clear()
                    static_bvh[key] = (BVHTree.FromPolygons([Vector(x) for x in wv], PO[o.name]), wv)
            b, wvb = static_bvh[key]
            for n, a in hb.items():
                pr = a.overlap(b)
                if not pr:
                    continue
                sp = (SAMP[n] @ M(bpy.data.objects[n]).T)[:, :3]
                d1, p1 = depth_in(sp, b, CLOSED.get(o.name, False))
                # scene vertices inside her part (only those near her part)
                near = wvb[np.linalg.norm(wvb - hw[n].mean(axis=0), axis=1) < 0.6]
                d2, p2 = depth_in(near, a, CLOSED.get(n, False)) if len(near) else (0.0, None)
                pts = []
                for i, j in pr[:60]:
                    pts.append(np.mean([hw[n][k] for k in PO[n][i]], axis=0))
                frame_rows.append(dict(g=g, her=n, obj=o.name, depth=round(max(d1, d2), 4),
                                       at=[round(float(x), 3) for x in (p1 if d1 >= d2 else p2)] if (p1 is not None or p2 is not None) else None,
                                       pts=[[round(float(x), 3) for x in p] for p in pts[::max(1, len(pts) // 12)]],
                                       min_z=round(float(hw[n][:, 2].min()), 4)))
        if frame_rows:
            ob = [o for o in occl if vis(o)]
            vs, fs = [], []
            for o in ob:
                wv = hw.get(o.name)
                wv = world(o) if wv is None else wv
                off = len(vs)
                vs.extend(Vector(x) for x in wv)
                fs.extend(tuple(i + off for i in p) for p in PO[o.name])
            occ = BVHTree.FromPolygons(vs, fs)
            cam = sc.camera
            ce = cam.matrix_world.translation
            for r in frame_rows:
                seen = False
                for p in r["pts"]:
                    if r["obj"].startswith("ground"):
                        p = [p[0], p[1], p[2] + r["depth"]]          # where it goes into the ground
                    pv = Vector(p)
                    q = world_to_camera_view(sc, cam, pv)
                    if not (0 <= q.x <= 1 and 0 <= q.y <= 1 and q.z > 0):
                        continue
                    dv = pv - ce
                    hit = occ.ray_cast(ce, dv.normalized(), dv.length + 0.05)
                    if hit[0] is None or hit[3] >= dv.length - 0.02:
                        seen = True
                        break
                r["visible"] = seen
                del r["pts"]
                rows.append(r)
    tag = os.environ.get("SC_TAG", "")
    json.dump(rows, open(os.path.join(O, f"scene_contacts_{tag}{f0}_{f1}.json"), "w"))
    print("done", f0, f1, len(rows))


def feet_px():
    """Main window (A): the planted feet sit 6.4 mm in the ground (fixed offset of the foot mesh). Per cut: what that
    6.4 mm comes to on screen at 1920 x 1080 (the drawing resolution) and at 960 x 540 (the video), largest over the
    cut's frames with a planted foot in frame. Cuts where it is >= 2 px at 1920 have their soles raised by it
    (rig.SOLE_LIFT_CUTS, "lifted_mm"); the px figure stays what the offset would be. -> ../feet_px.json"""
    import bpy
    from mathutils import Vector
    from bpy_extras.object_utils import world_to_camera_view
    import timeline as T
    import rig
    bpy.ops.wm.open_mainfile(filepath=os.path.join(O, "finisher_previs.blend"))
    sc = bpy.context.scene
    feet = [bpy.data.objects[n] for n in ("hero_l_foot", "hero_r_foot")]
    njf = [o for o in bpy.data.objects if o.name.startswith("nj_floor")]
    out = {}
    for cid, a, b, *_ in T.CUTS:
        best = (0.0, None)
        for g in range(a, b):
            sc.frame_set(g)
            vis_nj = [o for o in njf if not o.hide_render and abs(o.matrix_world.to_3x3().determinant()) > 1e-9]
            gz = max((o.matrix_world @ v.co).z for o in vis_nj for v in o.data.vertices) if vis_nj else 0.0
            for f in feet:
                M = f.matrix_world
                if abs(M.to_3x3().determinant()) < 1e-9:
                    continue
                low = min((M @ v.co for v in f.data.vertices), key=lambda q: q.z)
                if low.z - gz > 0.012:
                    continue                       # not planted
                p0 = world_to_camera_view(sc, sc.camera, low)
                p1 = world_to_camera_view(sc, sc.camera, low + Vector((0.0, 0.0, 0.0064)))
                if not (0 <= p0.x <= 1 and 0 <= p0.y <= 1 and p0.z > 0):
                    continue
                px = ((p1.x - p0.x) * 1920) ** 2 + ((p1.y - p0.y) * 1080) ** 2
                px = px ** 0.5
                if px > best[0]:
                    best = (px, g)
        out[cid] = {"px_1920": round(best[0], 2), "px_960": round(best[0] / 2, 2), "frame": best[1],
                    "lifted_mm": round(1000 * rig.SOLE_LIFT, 1) if cid in rig.SOLE_LIFT_CUTS else 0.0}
    json.dump(out, open(os.path.join(O, "feet_px.json"), "w"), indent=1)
    print(json.dumps(out))


if __name__ == "__main__":
    if sys.argv[-1] == "merge":
        import scene_contacts_merge
        scene_contacts_merge.main()
    elif sys.argv[-1] == "feetpx":
        feet_px()
    else:
        scan(int(sys.argv[-2]), int(sys.argv[-1]))
