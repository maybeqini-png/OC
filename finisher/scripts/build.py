"""Build the whole previs scene from scratch (revision v2) and save finisher_previs.blend.

Run:  python build.py          (PyPI bpy 4.5)
Writes: ../finisher_previs.blend, ../exposure_sheet.csv, ../cameras.json, scripts/_build_meta.json
"""
import os
import sys
import csv
import json
import math
import random

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

import common as C
import models
import anim
from rig import torus, box, cyl, ellipsoid, merge, xform

GRAYS = {
    "hero": 0.75, "hero_hair": 0.62, "hero_dark": 0.30, "sword": 0.82,
    "enemy": 0.55, "enemy_armor": 0.50, "enemy_dark": 0.22, "axe": 0.45,
    "ground_a": 0.42, "ground_b": 0.48, "ground_c": 0.54, "ground_outer": 0.40, "pillar": 0.58, "wall": 0.50,
    "steps": 0.60, "rubble": 0.45, "dust": 0.60, "stone": 0.50, "ember": 0.95, "glow": 1.0, "mirror": 0.62,
}
EMISSIVE = {"ember": 3.0, "glow": 2.5, "glow_hot": 9.0, "star": 25.0, "point": 40.0}
SUN_ELEV, SUN_AZIM = 12.0, -31.0
DOMAIN_LIGHT_DIR = Vector((0.0, 0.94, 0.34)).normalized()   # direction TO the domain key light (behind the halo)


def make_mat(name, g, emit=0.0, metallic=0.0, rough=0.65):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (g, g, g, 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    if emit > 0:
        bsdf.inputs["Emission Color"].default_value = (1, 1, 1, 1)
        bsdf.inputs["Emission Strength"].default_value = emit
    m["gray_value"] = g
    m["saturation"] = 0.0
    return m


def all_mats():
    mats = {k: make_mat(k, g) for k, g in GRAYS.items()}
    mats["sword"] = make_mat("sword", GRAYS["sword"], rough=0.3)
    mats["ember"] = make_mat("ember", 0.95, emit=EMISSIVE["ember"])
    mats["glow"] = make_mat("glow", 1.0, emit=EMISSIVE["glow"])
    mats["glow_hot"] = make_mat("glow_hot", 1.0, emit=EMISSIVE["glow_hot"])
    mats["star"] = make_mat("star", 1.0, emit=EMISSIVE["star"])
    mats["point"] = make_mat("point", 1.0, emit=EMISSIVE["point"])
    mats["mirror"] = make_mat("mirror", GRAYS["mirror"], metallic=1.0, rough=0.04)
    mats["glow_L"] = make_mat("glow_L", 1.0, emit=EMISSIVE["glow"])
    mats["glow_R"] = make_mat("glow_R", 1.0, emit=EMISSIVE["glow"])
    mats["paper"] = make_mat("paper", 0.92, emit=0.6)
    mats["haze"] = make_mat("haze", 1.0, emit=1.6)
    mats["chrome"] = make_mat("chrome", 0.95, metallic=1.0, rough=0.0)
    mats["ghost"] = make_mat("ghost", 0.62)
    mats["ghost"].node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.33
    mats["bird"] = make_mat("bird", 0.35)
    return mats


def mesh_obj(name, parts, mats, smooth=True, coll=None):
    vs, fs, mi, keys = [], [], [], []
    for pv, pf, mk in parts:
        if mk not in keys:
            keys.append(mk)
        off = len(vs)
        vs.extend(pv)
        for f in pf:
            fs.append(tuple(i + off for i in f))
            mi.append(keys.index(mk))
    me = bpy.data.meshes.new(name)
    me.from_pydata(vs, [], fs)
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for k in keys:
        me.materials.append(mats[k])
    me.polygons.foreach_set("material_index", mi)
    me.polygons.foreach_set("use_smooth", [smooth] * len(me.polygons))
    ob = bpy.data.objects.new(name, me)
    (coll or bpy.context.scene.collection).objects.link(ob)
    ob["idgroup"] = models.id_group(name)
    return ob


# ----------------------------------------------------------------------------- plaza (split in depth layers)
def band_of(y):
    for i, (a, b) in enumerate(anim.LAYER_BANDS):
        if a <= y < b:
            return i
    return 0 if y < 0 else len(anim.LAYER_BANDS) - 1


def build_env(mats, coll):
    rnd = random.Random(3)
    pieces = [[] for _ in anim.LAYER_BANDS]

    def add(y, part, mk):
        pieces[band_of(y)].append((part[0], part[1], mk))

    y = -20.0
    while y < 20.0:   # flagstones: rows of random-length slabs with 3 cm joints
        h = min(rnd.uniform(0.9, 1.4), 20.0 - y)
        x = -20.0
        while x < 20.0:
            w = min(rnd.uniform(0.8, 2.0), 20.0 - x)
            add(y + h / 2, box(w - 0.03, h - 0.03, 0.08, cx=x + w / 2, cy=y + h / 2, cz=-0.04), rnd.choice(["ground_a", "ground_b", "ground_c"]))
            x += w
        y += h
    for i, (a, b) in enumerate(anim.LAYER_BANDS):   # joint bed + outer terrain, clipped to each band
        ya, yb = max(a, -110.0), min(b, 110.0)
        ia, ib = max(ya, -20.0), min(yb, 20.0)
        if ib > ia:
            pieces[i].append((*box(40.0, ib - ia, 0.02, cy=(ia + ib) / 2, cz=-0.015), "ground_outer"))
            for cx in (-65.0, 65.0):
                pieces[i].append((*box(90.0, ib - ia, 0.1, cx=cx, cy=(ia + ib) / 2, cz=-0.06), "ground_outer"))
        for lo, hi in ((ya, min(yb, -20.0)), (max(ya, 20.0), yb)):
            if hi > lo:
                pieces[i].append((*box(220.0, hi - lo, 0.1, cy=(lo + hi) / 2, cz=-0.06), "ground_outer"))
    for i in range(8):   # 8 pillars on a ring (r = 9 m), several broken
        a = 2 * math.pi * i / 8 + 0.2
        cx, cy = 9.0 * math.cos(a), 9.0 * math.sin(a)
        hgt = [5.8, 3.1, 5.8, 2.2, 4.6, 5.8, 1.4, 3.8][i]
        add(cy, box(1.1, 1.1, 0.35, cx=cx, cy=cy, cz=0.175), "pillar")
        add(cy, cyl(0.40, 0.36, hgt - 0.35, seg=16, axis_down=False, cx=cx, cy=cy, cz=0.35), "pillar")
        if hgt > 5:
            add(cy, box(1.0, 1.0, 0.3, cx=cx, cy=cy, cz=hgt + 0.15), "pillar")
        else:
            add(cy, xform(box(0.6, 0.5, 0.35), Matrix.Translation((cx + 0.1, cy, hgt + 0.1)) @ Matrix.Rotation(0.4, 4, "X")), "pillar")
    for i, hgt in enumerate([3.2, 3.0, 2.6, 2.7, 1.9, 1.4, 1.6, 0.9]):   # broken wall
        add(12.5, box(0.8, 0.6, hgt, cx=-3.0 + i * 0.8, cy=12.5, cz=hgt / 2), "wall")
    for i in range(3):   # three steps
        add(-13.0, xform(box(6.0, 0.4 * (3 - i), 0.18 * (i + 1), cx=11.0, cy=-13.0 + 0.2 * i, cz=0.09 * (i + 1)),
                         Matrix.Rotation(math.radians(-40), 4, "Z")), "steps")
    for i in range(26):   # rubble (kept clear of the action area)
        while True:
            x, y = rnd.uniform(-8, 8), rnd.uniform(-10, 10)
            if not (-2.6 < x < 2.8 and -9.0 < y < 2.8):
                break
        s_ = rnd.uniform(0.15, 0.6)
        add(y, xform(box(s_ * rnd.uniform(0.7, 1.6), s_, s_ * rnd.uniform(0.4, 0.9)),
                     Matrix.Translation((x, y, s_ * 0.2)) @ Matrix.Rotation(rnd.uniform(0, 3), 4, "Z") @ Matrix.Rotation(rnd.uniform(-0.3, 0.3), 4, "X")), "rubble")
    for i in range(14):   # distant ruin silhouettes
        a = 2 * math.pi * i / 14 + 0.1
        r = rnd.uniform(28, 40)
        add(r * math.sin(a), box(rnd.uniform(3, 8), rnd.uniform(2, 5), rnd.uniform(3, 12), cx=r * math.cos(a), cy=r * math.sin(a), cz=2), "wall")
    objs = {}
    for i, parts in enumerate(pieces):
        objs[f"env_layer{i}"] = mesh_obj(f"env_layer{i}", parts, mats, smooth=False, coll=coll)
    return objs


# ----------------------------------------------------------------------------- domain props
def halo_shard(i, side, j):
    R = anim.HALO_R[i]
    r = 0.03 + 0.008 * i
    mk = "glow_L" if side == 0 else "glow_R"
    alpha = anim.halo_split_alpha(i) + (0 if side == 0 else math.pi) + j * math.pi / anim.N_SHARD
    span = math.pi / anim.N_SHARD
    nu, nv = 10, 8
    vs, fs = [], []
    for a_i in range(nu + 1):
        a = alpha + span * a_i / nu
        for j in range(nv):
            b = 2 * math.pi * j / nv
            vs.append(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b)))
    for a_i in range(nu):
        for j in range(nv):
            q = (a_i * nv + j, (a_i + 1) * nv + j, (a_i + 1) * nv + (j + 1) % nv, a_i * nv + (j + 1) % nv)
            fs.append(q)
    parts = [(vs, fs, mk)]
    nb = 8 + 4 * i
    for jb in range(nb):   # beads so the rotation reads
        a = 2 * math.pi * jb / nb + 0.1
        rel = (a - alpha) % (2 * math.pi)
        if rel < span:
            bs = 0.10 + 0.03 * i
            parts.append((*xform(box(bs, bs, bs * 0.6), Matrix.Translation((R * math.cos(a), R * math.sin(a), 0)) @ Matrix.Rotation(a, 4, "Z")), mk))
    return parts


def arc_seg(j):
    th0 = anim.ARC_THETA0 + math.radians(15.0 * j)
    n = 6
    vs, fs = [], []
    for k in range(n + 1):
        a = th0 + math.radians(15.0) * k / n
        vs += [(0.985 * math.cos(a), 0.985 * math.sin(a), 0), (1.0 * math.cos(a), 1.0 * math.sin(a), 0)]
    for k in range(n):
        fs.append((2 * k, 2 * k + 2, 2 * k + 3, 2 * k + 1))
    return [(vs, fs, "glow")]


def shide_parts():
    out = []
    n = 36
    for k in range(n):
        a = 2 * math.pi * k / n
        for s_, (z0, z1, dx) in enumerate(((0.0, 0.10, 0.0), (0.10, 0.20, 0.004), (0.20, 0.30, 0.0))):   # zig-zag paper slip
            vs = [(-0.003 + dx, 0, z0), (0.003 + dx, 0, z0), (0.003 + dx, 0, z1), (-0.003 + dx, 0, z1)]
            m = Matrix.Rotation(a + math.pi / 2, 4, "Z")
            vs = [tuple(Matrix.Translation((math.cos(a), math.sin(a), 0)) @ m @ Vector(v)) for v in vs]
            out.append((vs, [(0, 1, 2, 3)], "paper"))
    return out


def haze_parts():
    n = 40
    L, Wd = 36.0, 0.8
    vs, fs = [], []
    for k in range(n + 1):
        x = -L / 2 + L * k / n
        taper = min(1.0, (L / 2 - abs(x)) / 2.5)
        w = Wd * 0.5 * max(0.15, taper)
        vs += [(x, -w, 0), (x, w, 0)]
    for k in range(n):
        fs.append((2 * k, 2 * k + 2, 2 * k + 3, 2 * k + 1))
    return [(vs, fs, "haze")]


def bird_parts(part):
    if part == "body":
        return [(*box(0.10, 0.30, 0.08, taper=0.6), "bird")]
    sx = -1 if part == "wl" else 1
    return [(*box(0.32, 0.14, 0.006, cx=sx * 0.16), "bird")]


def circle_parts():
    parts = []
    for r_in, r_out in ((0.62, 0.632), (0.30, 0.306)):
        n = 96
        vs, fs = [], []
        for k in range(n):
            a = 2 * math.pi * k / n
            vs += [(r_in * math.cos(a), r_in * math.sin(a), 0), (r_out * math.cos(a), r_out * math.sin(a), 0)]
        for k in range(n):
            k2 = (k + 1) % n
            fs.append((2 * k, 2 * k2, 2 * k2 + 1, 2 * k + 1))
        parts.append((vs, fs, "glow"))
    for k in range(24):
        a = 2 * math.pi * k / 24
        parts.append((*xform(box(0.06, 0.004, 0.0005, cx=0.95), Matrix.Rotation(a, 4, "Z")), "glow"))
    return parts


def seg_dist(p, a, b):
    ab = b - a
    t = 0.0 if ab.length < 1e-9 else max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
    return (p - (a + ab * t)).length


def cut_wedge(apex, apex2):
    """Thin emissive wedge in the plane x=0 whose thickness grows with distance from the camera apex (reads as a 1D line)."""
    ny, nz = 24, 12
    y0, y1, z0, z1 = apex.y + 0.6, 90.0, 0.0, 45.0
    k = 0.0016
    grid = []
    for iy in range(ny + 1):
        for iz in range(nz + 1):
            yy = y0 + (y1 - y0) * (iy / ny) ** 1.6
            zz = z0 + (z1 - z0) * (iz / nz) ** 1.4
            grid.append((yy, zz))
    vs = []
    for yy, zz in grid:
        w = max(0.0008, k * seg_dist(Vector((0, yy, zz)), apex, apex2))
        vs.append((-w, yy, zz))
        vs.append((w, yy, zz))
    idx = lambda iy, iz, s: 2 * (iy * (nz + 1) + iz) + s
    fs = []
    for iy in range(ny):
        for iz in range(nz):
            for s in (0, 1):
                fs.append((idx(iy, iz, s), idx(iy + 1, iz, s), idx(iy + 1, iz + 1, s), idx(iy, iz + 1, s)))
    for iy in range(ny):   # caps bottom / top
        for iz in (0, nz):
            fs.append((idx(iy, iz, 0), idx(iy + 1, iz, 0), idx(iy + 1, iz, 1), idx(iy, iz, 1)))
    for iz in range(nz):   # caps near / far
        for iy in (0, ny):
            fs.append((idx(iy, iz, 0), idx(iy, iz + 1, 0), idx(iy, iz + 1, 1), idx(iy, iz, 1)))
    return [(vs, fs, "glow_hot")]


def stars_parts():
    """v3: 4 concentric rings of points centred on the hero (object sits at H0) + random scatter = 300 points."""
    rnd = random.Random(5)
    out = []
    pts = []
    for el_deg, n in ((9.0, 52), (20.0, 46), (34.0, 40), (52.0, 30)):
        for k in range(n):
            az = 2 * math.pi * k / n + 0.05 * el_deg
            pts.append((math.radians(el_deg), az, 3.0))
    while len(pts) < 300:
        pts.append((math.radians(rnd.uniform(1.0, 60.0)), rnd.uniform(0, 2 * math.pi), rnd.uniform(1.6, 3.5)))
    R = 1500.0
    for el, az, s in pts:
        p = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el))) * R
        out.append((*xform(box(s, s, s), Matrix.Translation(p)), "star"))
    return out


def mirror_parts():
    """Polar grid (r <= 30 m, displaced like a sea surface) + flat outer annulus to the horizon (3 km)."""
    n = 180
    rings = [0.0] + [30.0 * (k / 100.0) ** 1.15 for k in range(1, 101)] + [3000.0]
    vs = [(0, 0, 0)]
    for r in rings[1:]:
        for k in range(n):
            a = 2 * math.pi * k / n
            vs.append((r * math.cos(a), r * math.sin(a), 0))
    fs = [(0, 1 + k, 1 + (k + 1) % n) for k in range(n)]
    for ri in range(len(rings) - 2):
        o1, o2 = 1 + ri * n, 1 + (ri + 1) * n
        for k in range(n):
            k2 = (k + 1) % n
            fs.append((o1 + k, o2 + k, o2 + k2, o1 + k2))
    return [(vs, fs, "mirror")]


# ----------------------------------------------------------------------------- world + lights
def setup_world_and_lights():
    sc = bpy.context.scene
    w = bpy.data.worlds.new("World")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    out = nt.nodes["World Output"]
    bg = nt.nodes["Background"]
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "NISHITA"
    sky.sun_elevation = math.radians(SUN_ELEV)
    sky.sun_rotation = math.radians(SUN_AZIM + 90)
    sky.sun_disc = False
    sky.dust_density = 2.5
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.22
    bg2 = nt.nodes.new("ShaderNodeBackground")
    bg2.inputs["Color"].default_value = (1, 1, 1, 1)
    bg2.inputs["Strength"].default_value = 0.012
    mixn = nt.nodes.new("ShaderNodeMixShader")
    mixn.name = "DomainMix"
    nt.links.new(bg.outputs[0], mixn.inputs[1])
    nt.links.new(bg2.outputs[0], mixn.inputs[2])
    nt.links.new(mixn.outputs[0], out.inputs["Surface"])
    lights = {}
    for name, color, energy, to_light in (
            ("Sun", (1.0, 0.80, 0.60), 4.2, None), ("DomainLight", (1.0, 1.0, 1.0), 3.2, DOMAIN_LIGHT_DIR)):
        ld = bpy.data.lights.new(name, "SUN")
        ld.energy = energy
        ld.color = color
        ld.angle = math.radians(1.2 if name == "Sun" else 8.0)
        ob = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(ob)
        if to_light is None:
            el, az = math.radians(SUN_ELEV), math.radians(SUN_AZIM)
            to_light = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
        ob.matrix_world = Matrix.Translation(to_light * 30) @ anim_frame_z(to_light).to_4x4()
        if name == "DomainLight":
            ob.visible_glossy = False     # no giant specular disc in the mirror floor
        lights[name] = (ob, to_light)
    return lights, nt


def anim_frame_z(z):
    from rig import frame_from
    return frame_from(z, (0, 0, 1) if abs(z.z) < 0.95 else (0, 1, 0))


# ----------------------------------------------------------------------------- keying
def key_channels(idblock, frames_vals, paths, name):
    act = bpy.data.actions.new(name)
    ad = idblock.animation_data_create()
    ad.action = act
    arr = np.array(frames_vals, dtype=np.float64)
    keep = [0] + [f for f in range(1, len(arr)) if np.max(np.abs(arr[f] - arr[f - 1])) > 1e-7]
    for ci, (path, idx) in enumerate(paths):
        fc = act.fcurve_ensure_for_datablock(idblock, path, index=idx)
        fc.keyframe_points.add(len(keep))
        co = []
        for f in keep:
            co += [float(f), float(arr[f, ci])]
        fc.keyframe_points.foreach_set("co", co)
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT"
        fc.update()
    return len(keep)


TRS = [("location", 0), ("location", 1), ("location", 2), ("rotation_quaternion", 0), ("rotation_quaternion", 1),
       ("rotation_quaternion", 2), ("rotation_quaternion", 3), ("scale", 0), ("scale", 1), ("scale", 2)]


def trs(m):
    loc, rot, scl = m.decompose()
    return [*loc, *rot, *scl]


def split_mesh(ob, W, side, mats_unused=None):
    """Copy ob's mesh and keep the part with world x<0 (side 0) or x>0 (side 1), using world matrix W."""
    me = ob.data.copy()
    bm = bmesh.new()
    bm.from_mesh(me)
    n = Vector((W[0][0], W[0][1], W[0][2]))
    d = W[0][3]
    if n.length < 1e-9:
        bm.free()
        return None
    co = -d * n / n.length_squared
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    res = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co, plane_no=n, clear_outer=(side == 0), clear_inner=(side == 1))
    edges = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
    if edges:
        try:
            bmesh.ops.holes_fill(bm, edges=edges, sides=0)
        except Exception:
            pass
    if len(bm.faces) == 0:
        bm.free()
        return None
    bm.to_mesh(me)
    bm.free()
    nob = bpy.data.objects.new(ob.name + ("_L" if side == 0 else "_R"), me)
    for c_ in ob.users_collection:
        c_.objects.link(nob)
    nob["idgroup"] = ob["idgroup"]
    return nob


# ----------------------------------------------------------------------------- main
def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = C.FPS
    sc.frame_start, sc.frame_end = 0, C.NFRAMES - 1
    mats = all_mats()
    cols = {}
    for n in ("Plaza", "Characters", "FX", "Domain"):
        cols[n] = bpy.data.collections.new(n)
        sc.collection.children.link(cols[n])
    objs = {}
    objs.update(build_env(mats, cols["Plaza"]))
    lights, wnt = setup_world_and_lights()

    defs = {}
    defs.update(models.hero_defs())
    defs.update(models.enemy_defs())
    local_verts = {}
    for name, parts in defs.items():
        ob = mesh_obj(name, parts, mats, smooth=not name.startswith("sword_blade"), coll=cols["Characters"])
        objs[name] = ob
        local_verts[name] = np.array([list(v.co) + [1.0] for v in ob.data.vertices])
    anim.set_local_verts(local_verts)
    anim.init_refs()

    for i in range(len(anim.BIRDS)):
        for part in anim.BIRD_PARTS:
            objs[f"fx_bird{i}_{part}"] = mesh_obj(f"fx_bird{i}_{part}", bird_parts(part), mats, smooth=False, coll=cols["FX"])
    for i, d in enumerate(anim.PARTS):
        mk = {"dust": "dust", "burst": "dust", "falldust": "dust", "ember": "ember", "stone": "stone"}[d["kind"]]
        shape = box(1, 1, 1) if d["kind"] != "stone" else xform(box(1, 0.8, 0.6, taper=0.7), Matrix.Rotation(0.3, 4, "Y"))
        objs[anim.PART_NAMES[i]] = mesh_obj(anim.PART_NAMES[i], [(*shape, mk)], mats, smooth=False, coll=cols["FX"])
    for i in range(len(anim.SLASH_SLOTS)):
        vs, fs = anim.slash_plane_geom(i)
        objs[f"fx_slash{i}"] = mesh_obj(f"fx_slash{i}", [(vs, fs, "glow")], mats, smooth=False, coll=cols["FX"])
    objs["fx_circle"] = mesh_obj("fx_circle", circle_parts(), mats, smooth=False, coll=cols["Domain"])
    objs["origin_mote"] = mesh_obj("origin_mote", [(*ellipsoid(0.008, 0.008, 0.008), "point")], mats, coll=cols["Domain"])
    for j in range(anim.N_ARC):
        objs[f"fx_arc{j:02d}"] = mesh_obj(f"fx_arc{j:02d}", arc_seg(j), mats, smooth=False, coll=cols["Domain"])
    objs["fx_shide"] = mesh_obj("fx_shide", shide_parts(), mats, smooth=False, coll=cols["Domain"])
    objs["fx_probe"] = mesh_obj("fx_probe", [(*ellipsoid(0.02, 0.02, 0.02), "chrome")], mats, coll=cols["Domain"])
    for b_ in range(len(anim.LAYER_BANDS) - 1):
        objs[f"fx_haze{b_}"] = mesh_obj(f"fx_haze{b_}", haze_parts(), mats, smooth=False, coll=cols["Domain"])
    for i in range(len(anim.HALO_R)):
        for side in (0, 1):
            for j in range(anim.N_SHARD):
                nm = f"fx_halo{i}_{side}_s{j}"
                objs[nm] = mesh_obj(nm, halo_shard(i, side, j), mats, coll=cols["Domain"])
    objs["fx_mirror"] = mesh_obj("fx_mirror", mirror_parts(), mats, smooth=False, coll=cols["Domain"])
    # sea-like undulation: displace by a cloud texture whose coordinates follow an empty (frozen from f228)
    wctl = bpy.data.objects.new("fx_wavectrl", None)
    sc.collection.objects.link(wctl)
    objs["fx_wavectrl"] = wctl
    tex = bpy.data.textures.new("sea", "CLOUDS")
    tex.noise_scale = 1.4
    tex.noise_depth = 1
    mo = objs["fx_mirror"]
    vg = mo.vertex_groups.new(name="wave")
    for v in mo.data.vertices:
        r = math.hypot(v.co.x, v.co.y)
        vg.add([v.index], max(0.0, min(1.0, (29.0 - r) / 6.0)), "REPLACE")
    dm = mo.modifiers.new("sea", "DISPLACE")
    dm.texture = tex
    dm.texture_coords = "OBJECT"
    dm.texture_coords_object = wctl
    dm.direction = "Z"
    dm.strength = 0.08
    dm.mid_level = 0.5
    dm.vertex_group = "wave"
    objs["fx_stars"] = mesh_obj("fx_stars", stars_parts(), mats, smooth=False, coll=cols["Domain"])
    objs["fx_cut"] = mesh_obj("fx_cut", cut_wedge(anim.camera_state(C.CUT_F)["eye"], anim.camera_state(479)["eye"]), mats, smooth=False, coll=cols["Domain"])

    # afterimages: merged hero meshes at the slash frames (grey, 33% alpha), frozen in the air
    GHOSTS = {f"fx_ghost{k}": (h, h + 4) for k, (h, _, _) in enumerate(anim.SLASH_SLOTS)}
    GHOSTS.update({f"fx_dashghost{k}": (f0, f0 + 1) for k, f0 in enumerate((267, 269, 271))})
    for gname, (gf, _) in GHOSTS.items():
        gst = anim.char_state(C.sample_frame(gf))[0]
        parts = []
        for oname, ob in list(objs.items()):
            if not (oname.startswith("hero_") or oname.startswith("sword_")) or oname not in gst:
                continue
            M = gst[oname]
            if abs(M.determinant()) < 1e-12:
                continue
            vs = [tuple(M @ v.co) for v in ob.data.vertices]
            fs = [tuple(p.vertices) for p in ob.data.polygons]
            parts.append((vs, fs, "ghost"))
        objs[gname] = mesh_obj(gname, parts, mats, coll=cols["FX"])

    # camera
    cd = bpy.data.cameras.new("Cam")
    cd.sensor_width, cd.sensor_fit = 36.0, "HORIZONTAL"
    cd.clip_start, cd.clip_end = 0.02, 6000
    cam = bpy.data.objects.new("Cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam

    # collapse empty: children get (T R)^-1 as parent inverse, so their basis == rigid world matrix
    col_ob = bpy.data.objects.new("Collapse", None)
    sc.collection.objects.link(col_ob)
    R = anim.collapse_rot().to_4x4()
    TR = Matrix.Translation(anim.COLLAPSE_C) @ R
    col_children = [k for k in objs if k.startswith("enemy_") or k.startswith("fx_p") or k.startswith("fx_slash") or k.startswith("fx_ghost")]
    for k in col_children:
        objs[k].parent = col_ob
        objs[k].matrix_parent_inverse = TR.inverted()

    # ------------------------------------------------------------ evaluate
    cstates = {}
    per = {k: [] for k in objs}
    cam_v, camd_v, col_v, light_v, world_v = [], [], [], [], []
    sheet, meta_rows = [], []
    for f in range(C.NFRAMES):
        sf = C.sample_frame(f)
        if sf not in cstates:
            cstates[sf] = anim.char_state(sf)
        st, meta = cstates[sf]
        env = anim.env_state(f)
        st = dict(st)
        st.update(anim.hair_objects(meta["head"], meta["hero_pose"], anim.hair_phase(f, sf, meta["hero_pose"])))
        for gname, (gf, gon) in GHOSTS.items():
            st[gname] = Matrix.Identity(4) if gon <= f < 594 else Matrix.Diagonal((0, 0, 0, 1))
        for k in objs:
            if k == "fx_wavectrl":
                per[k].append(trs(env["fx_wavectrl"]))
                continue
            m = st.get(k, env.get(k))
            if m is None:
                m = Matrix.Identity(4) if k.startswith("env_") else Matrix.Diagonal((0, 0, 0, 1))
            per[k].append(trs(m))
        c = anim.camera_state(f)
        cam_v.append(trs(anim.cam_matrix(c))[:7])
        camd_v.append([c["lens"], c["shift_x"], c["shift_y"]])
        s = anim.collapse_scale(sf)
        col_v.append(trs(TR @ Matrix.Diagonal((s, 1, 1, 1))))
        dom = anim.domain_factor(f)
        light_v.append(dom)
        cut = C.cut_of(f)
        sheet.append({
            "frame": f, "time_s": f"{f / C.FPS:.4f}", "timecode": f"{f // C.FPS // 60:02d}:{(f // C.FPS) % 60:02d}+{f % C.FPS:02d}",
            "cut": cut[0], "segment": C.SEGMENTS[cut[3]][0], "beat": C.beat_of(f), "sample_frame": sf,
            "time": "RUN" if C.time_running(f) else "STOP",
            "space": "plaza" if dom == 0 else ("domain" if dom == 1 else "transition"),
            "events": ";".join(C.events_of(f)),
            "sound": ";".join(f"{kind}:{txt}" for (sf_, kind, txt) in C.SOUNDS if sf_ == f), "focal_mm": cut[5] if cut[5] else "", "clean_slice": f"clean_seg0{f // 240 + 1}",
        })
        meta_rows.append({"f": f, "sf": sf, "hero_reach_err": meta["hero_info"]["reach_err"],
                          "enemy_reach_err": meta["enemy_info"]["reach_err"],
                          "leg_err": max(meta["hero_info"].get("l_leg_err", 0), meta["hero_info"].get("r_leg_err", 0)),
                          "sword": str(meta["sword"]), "blade_scale": meta["blade_scale"]})

    # ------------------------------------------------------------ cut halves (f420): split every enemy object along x = 0
    f420 = C.CUT_F
    E420 = anim.collapse_matrix(C.sample_frame(f420))
    n_split = 0
    enemy_keys = [k for k in list(objs) if k.startswith("enemy_") or k.startswith("fx_ghost")]
    for k in enemy_keys:
        ob = objs[k]
        B = cstates[C.sample_frame(f420)][0].get(k, Matrix.Identity(4))
        W = E420 @ B
        halves = []
        for side in (0, 1):
            h = split_mesh(ob, W, side)
            if h is None:
                continue
            h.parent = col_ob
            h.matrix_parent_inverse = TR.inverted()
            h.rotation_mode = "QUATERNION"
            vals = []
            for f in range(C.NFRAMES):
                sf = C.sample_frame(f)
                off = anim.cut_offset(sf)
                if off is None or (k.startswith("fx_ghost") and f >= 594):
                    vals.append(trs(Matrix.Diagonal((0, 0, 0, 1))))
                    continue
                Bf = cstates[sf][0][k] if k in cstates[sf][0] else Matrix.Identity(4)
                Elin = anim.collapse_matrix(sf).to_3x3()
                dl = Elin.inverted() @ Vector((-off if side == 0 else off, 0, 0))
                vals.append(trs(Matrix.Translation(dl) @ Bf))
            key_channels(h, vals, TRS, h.name + "_act")
            halves.append(h.name)
            n_split += 1
        # hide the original from the cut on
        for f in range(f420, C.NFRAMES):
            per[k][f] = trs(Matrix.Diagonal((0, 0, 0, 1)))
    print("cut halves", n_split)

    # ------------------------------------------------------------ keys
    nkeys = 0
    for k, ob in objs.items():
        ob.rotation_mode = "QUATERNION"
        nkeys += key_channels(ob, per[k], TRS, k + "_act")
    cam.rotation_mode = "QUATERNION"
    key_channels(cam, cam_v, TRS[:7], "cam_act")
    key_channels(cd, camd_v, [("lens", 0), ("shift_x", 0), ("shift_y", 0)], "camdata_act")
    col_ob.rotation_mode = "QUATERNION"
    key_channels(col_ob, col_v, TRS, "collapse_act")
    key_channels(lights["Sun"][0].data, [[4.2 * (1 - d)] for d in light_v], [("energy", 0)], "sun_energy")
    key_channels(lights["DomainLight"][0].data, [[3.2 * d] for d in light_v], [("energy", 0)], "domain_energy")
    key_channels(wnt, [[d] for d in light_v], [('nodes["DomainMix"].inputs[0].default_value', 0)], "world_mix")
    for side, mk in ((0, "glow_L"), (1, "glow_R")):
        nt = mats[mk].node_tree
        sock = nt.nodes["Principled BSDF"].inputs["Emission Strength"]
        path = sock.path_from_id("default_value")
        vals = [[EMISSIVE["glow"] if f < C.CUT_F else (1.0 if side == 0 else 0.0)] for f in range(C.NFRAMES)]
        key_channels(nt, vals, [(path, 0)], mk + "_emit")
    # optional C10 item: after the collapse the paper world is shaded flat (no specular); also removes
    # front/back-face fighting of the 4.5%-thick sheets. fac: 0 -> 1 over 348-384, back to 0 over 588-599
    def flat_fac(f):
        if f < 348 or f >= 599:
            return 0.0
        if f < 384:
            return anim.ease((f - 348) / 36.0, "io")
        if f < 588:
            return 1.0
        return 1.0 - anim.ease((f - 587) / 12.0, "io")
    for mk in ("enemy", "enemy_armor", "enemy_dark", "axe", "ghost", "dust", "stone", "ember"):
        m = mats[mk]
        nt = m.node_tree
        outn = nt.nodes["Material Output"]
        bsdf = nt.nodes["Principled BSDF"]
        g = m["gray_value"]
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (g, g, g, 1)
        em.inputs["Strength"].default_value = 1.0 if mk != "ember" else 3.0
        flat = em
        if mk == "ghost":
            tr = nt.nodes.new("ShaderNodeBsdfTransparent")
            gm = nt.nodes.new("ShaderNodeMixShader")
            gm.inputs[0].default_value = 0.33
            nt.links.new(tr.outputs[0], gm.inputs[1])
            nt.links.new(em.outputs[0], gm.inputs[2])
            flat = gm
        mx = nt.nodes.new("ShaderNodeMixShader")
        mx.name = "FlatMix"
        nt.links.new(bsdf.outputs[0], mx.inputs[1])
        nt.links.new(flat.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], outn.inputs["Surface"])
        key_channels(nt, [[flat_fac(f)] for f in range(C.NFRAMES)], [('nodes["FlatMix"].inputs[0].default_value', 0)], mk + "_flat")
    print("object key rows", nkeys)

    # ------------------------------------------------------------ render defaults
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 12
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.max_bounces = 4
    sc.render.resolution_x, sc.render.resolution_y = 960, 540
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    sc.render.use_persistent_data = True
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(C.OUT, "finisher_previs.blend"), compress=True)

    # ------------------------------------------------------------ exposure sheet / cameras.json
    with open(os.path.join(C.OUT, "exposure_sheet.csv"), "w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(sheet[0].keys()))
        wr.writeheader()
        wr.writerows(sheet)
    motion = {
        "C01": "slow push-in 0.42 m", "C02": "static", "C04": "rises 0.45 m", "C05": "pull back 7 m + rise 3.5 m, lens 24->30",
        "C06": "static", "C07": "static", "C08": "pan following the dash, whip 16f with overshoot",
        "C09": "continuous 330deg orbit r=3.3 m (no handheld: G2 no shake 108-589)",
        "C10": "180deg orbit r=2.2-3.2 m tracking the leap, settles low behind the paper enemy",
        "C11": "falls on the plane x=0 (cut line stays centred); no shake (G2)",
        "C12": "push-in 5% of distance", "C14": "static; shake from f590 (+-1.2% frame, 10f decay)", "C15": "follows the hero, pull back + rise; small low-frequency shake 600-650 + bump at 630",
        "C16": "static",
    }
    cams = []
    for cut in C.CUTS:
        cid, a, b = cut[0], cut[1], cut[2]
        e = {"cut": cid, "frames": [a, b], "shot": cut[4], "card": cut[5] is None, "camera_motion": motion.get(cid, "")}
        if cut[5] is not None:
            for tag, f in (("start", a), ("end", b - 1)):
                c = anim.camera_state(f)
                eul = anim.cam_matrix(c).to_euler("XYZ")
                e[tag] = {"frame": f, "location_m": [round(x, 4) for x in c["eye"]], "look_at_m": [round(x, 4) for x in c["target"]],
                          "rotation_euler_xyz_deg": [round(math.degrees(x), 3) for x in eul], "focal_mm": round(c["lens"], 2),
                          "sensor_width_mm": 36.0, "shift_xy": [round(c["shift_x"], 5), round(c["shift_y"], 5)]}
        cams.append(e)
    cheats = [
        {"cut": "C11", "cheat": "3D no uso: blade scaled x1.3 along its length (0.75 -> 0.975 m) for 408-479"},
        {"cut": "C01-C02", "cheat": "hero at (0.55,-6.6) facing the enemy with the sword drawn; from C04 she stands at (0,-5) with her BACK to the enemy (yaw 180)"},
        {"cut": "C04-C05", "cheat": "v3: sword stays drawn until the seal (the mote drips from the tip), then is sheathed on 3s during the C05 wide shot (scabbard swung out 75deg)"},
        {"cut": "C06->C07", "cheat": "hero turns from facing the camera (back to enemy) to an iai stance facing the enemy across the cut"},
        {"cut": "C09", "cheat": "hero 'blinks' between 4 slots around the enemy in 2 frames each (no travel in between)"},
        {"cut": "C10-C11", "cheat": "hero hangs in the air; apex base (0,-1.7,1.6), then drops in the 3-frame downstroke"},
        {"cut": "C11->C12", "cheat": "hero lands at (0.25,-1.95) facing +Y but C12 shows her at (0.55,-2.75) facing away (yaw 192)"},
        {"cut": "C11", "cheat": "cut 'line' is a wedge-shaped emissive sheet in x=0 whose thickness grows with distance from the C11 camera path, so it reads as a ~2-3 px line only from that camera"},
        {"cut": "C08", "cheat": "frozen dust is pushed aside by the hero's dash (exception to the time-stop rule)"},
        {"cut": "C10-C14", "cheat": "v3 optional: paper-world materials switch to flat unlit grey 348-384 (and back 588-599) - also hides front/back face fighting of the 4.5%-thick sheets"},
        {"cut": "C12-C14", "cheat": "noto done in the wide zanshin stance (same feet as C12) so the feet do not slide"},
        {"cut": "C16", "cheat": "camera framed on the face from a position unrelated to C15; origin_mote flown from its C04 landing spot to her face during C15"},
    ]
    with open(os.path.join(C.OUT, "cameras.json"), "w", encoding="utf-8") as fh:
        json.dump({"fps": C.FPS, "frames": C.NFRAMES, "units": "metres, Blender Z-up",
                   "lights": {"plaza_sun": {"elevation_deg": SUN_ELEV, "azimuth_deg_from_+X": SUN_AZIM,
                                            "direction_to_light": [round(x, 4) for x in lights["Sun"][1]], "rotation_animated": False,
                                            "energy": "4.2 * (1 - domain)"},
                              "domain_backlight": {"direction_to_light": [round(x, 4) for x in lights["DomainLight"][1]],
                                                   "rotation_animated": False, "energy": "3.2 * domain"}},
                   "collapse": {"centre": [round(x, 4) for x in anim.COLLAPSE_C], "axis": [round(x, 4) for x in anim.COLLAPSE_AXIS],
                                "min_scale": anim.COLLAPSE_MIN},
                   "cut_plane": {"point": [0, 0, 0], "normal": [1, 0, 0]},
                   "cuts": cams, "cheats_3d_no_uso": cheats}, fh, indent=1, ensure_ascii=False)
    with open(os.path.join(C.OUT, "scripts", "_build_meta.json"), "w") as fh:
        json.dump(meta_rows, fh)
    print("BUILD OK")


if __name__ == "__main__":
    main()
