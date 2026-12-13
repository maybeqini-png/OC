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
import naijin
import domain_geo as DG
import timeline as T
import scene
from rig import torus, box, cyl, ellipsoid, merge, xform

GOLD_TAG = {"glow_L": "halo", "glow_R": "halo", "shaftdust": "dust in the light shafts", "kanagu": "metal fittings"}
GRAYS = {
    "hero": 0.80, "hero_hair": 0.50, "hero_dark": 0.27, "sword": 0.82, "hero_cloth": 0.42, "hero_shorts": 0.47,
    "hero_boot": 0.30, "scabbard": 0.24, "cord": 0.55, "bead": 0.74, "enemy_crack": 1.0,
    "enemy": 0.55, "enemy_armor": 0.50, "enemy_dark": 0.22, "axe": 0.45,
    "ground_a": 0.42, "ground_b": 0.48, "ground_c": 0.54, "ground_outer": 0.40, "pillar": 0.58, "wall": 0.50,
    "steps": 0.60, "rubble": 0.45, "dust": 0.60, "stone": 0.50, "ember": 0.95, "glow": 1.0, "mirror": 0.05,
    "torii": 0.40, "wood": 0.44, "roof": 0.28, "forest": 0.17, "lantern": 0.56, "ink": 0.03,
    "halo": 0.78,
    # v4.1 naijin (design doc v2 section 4.2, saturation 0)
    "lacquer": 0.05, "nj_pillar": 0.40, "misu": 0.62, "misu_edge": 0.50, "coffer_frame": 0.28, "coffer_panel": 0.18,
    "lattice": 0.22, "nj_wall": 0.22, "shide": 0.90, "rope": 0.55, "kanagu": 0.70, "shinkyo": 0.55, "stand": 0.30,
    "stonedust": 0.85, "ema_faded": 0.58,
}
EMISSIVE = {"ember": 3.0, "glow": 2.5, "glow_hot": 9.0, "star": 25.0, "point": 40.0}
SUN_ELEV, SUN_AZIM = 12.0, -31.0
DOMAIN_LIGHT_DIR = Vector(naijin.SUN_TO).normalized()   # v4.1: inside the naijin the only lamp is the same sun (through the lattice)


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
    mats["mirror"] = make_mat("mirror", GRAYS["mirror"], metallic=0.0, rough=0.03)   # v4: black lacquer, mirror-like
    mats["mirror"].node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 1.0
    # v4.1: the halo = light of the mirror back (emission colour = its grey; strength 1.0 / 0.0 per half after 420)
    mats["glow_L"] = make_mat("glow_L", GRAYS["halo"], emit=1.0)
    mats["glow_R"] = make_mat("glow_R", GRAYS["halo"], emit=1.0)
    for k_ in ("glow_L", "glow_R"):
        mats[k_].node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (GRAYS["halo"], GRAYS["halo"], GRAYS["halo"], 1)
        mats[k_].node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.55     # v4.1: it is light, see-through
    mats["lacquer"] = make_mat("lacquer", GRAYS["lacquer"], rough=0.03)              # black lacquer floor rings (108-120)
    mats["lacquer"].node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 1.0
    mats["shinkyo"] = make_mat("shinkyo", GRAYS["shinkyo"], metallic=0.8, rough=0.15)
    mats["shaft"] = make_mat("shaft", 0.92, emit=0.6)                                  # sun light shaft volume (0.92, self-lit)
    bs = mats["shaft"].node_tree.nodes["Principled BSDF"]
    bs.inputs["Emission Color"].default_value = (0.92, 0.92, 0.92, 1)
    bs.inputs["Alpha"].default_value = 0.06
    mats["shaftdust"] = make_mat("shaftdust", 0.92, emit=2.0)                          # frozen dust in the shafts
    mats["ink"] = make_mat("ink", GRAYS["ink"], rough=0.9)                           # ink strokes / ink cut line
    mats["paper"] = make_mat("paper", 0.92, emit=0.6)
    mats["chrome"] = make_mat("chrome", 0.95, metallic=1.0, rough=0.0)
    mats["ghost"] = make_mat("ghost", 0.62)
    mats["ghost"].node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.33
    mats["bird"] = make_mat("bird", 0.35)
    mats["bead"] = make_mat("bead", GRAYS["bead"], rough=0.25)
    mats["bead_glint"] = make_mat("bead_glint", 0.9, emit=1.5, rough=0.1)
    mats["enemy_crack"] = make_mat("enemy_crack", 1.0, emit=4.0)          # MUTE's chest crack: white emission (magenta in the art)
    mats["slab_crack"] = make_mat("slab_crack", 0.05)                     # v5.1 B12: groove floor (dark)
    mats["slab_lip"] = make_mat("slab_lip", 0.92, emit=0.8)               # chipped lips catch the light
    mats["slab_chip"] = make_mat("slab_chip", 0.80, emit=0.35)            # square chips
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


SHRINE = dict(torii_y=-16.0, haiden_y=6.5, haiden_d=6.0, haiden_w=9.6, floor_z=1.05, stairs_x=0.9, stairs_y0=4.5,
              pillars_x=(-4.6, -2.5, 2.5, 4.6), lanterns=((-2.4, -9.5), (2.4, -9.5), (-2.0, 3.2)), split_lantern=(2.0, 3.2))


def lantern_parts(x, y, part="all"):
    """Stone lantern (ishidoro) ~2.0 m. part: 'all' | 'base' (below the cut at z 1.38) | 'top'."""
    P = []
    if part in ("all", "base"):
        P += [box(0.62, 0.62, 0.20, cx=x, cy=y, cz=0.10), cyl(0.14, 0.12, 0.78, seg=10, axis_down=False, cx=x, cy=y, cz=0.20),
              box(0.56, 0.56, 0.12, cx=x, cy=y, cz=1.04), box(0.42, 0.42, 0.28, cx=x, cy=y, cz=1.24)]
    if part in ("all", "top"):
        P += [box(0.42, 0.42, 0.10, cx=x, cy=y, cz=1.43), box(0.86, 0.86, 0.26, cx=x, cy=y, cz=1.61, taper=0.30),
              ellipsoid(0.08, 0.08, 0.10, cx=x, cy=y, cz=1.82)]
    return [(*p, "lantern") for p in P]


def build_env(mats, coll):
    """v4: abandoned hilltop shrine at oumagatoki. Same peel bands as the v3 plaza (C05 lifts them into the screens)."""
    rnd = random.Random(3)
    pieces = [[] for _ in anim.LAYER_BANDS]
    Sh = SHRINE

    def add(y, part, mk):
        pieces[band_of(y)].append((part[0], part[1], mk))

    y = -16.0
    while y < Sh["stairs_y0"]:          # sando: two rows of long slabs with 3 cm joints
        h = min(rnd.uniform(0.7, 1.1), Sh["stairs_y0"] - y)
        for x0, x1 in ((-1.5, 0.0), (0.0, 1.5)):
            add(y + h / 2, box(x1 - x0 - 0.03, h - 0.03, 0.08, cx=(x0 + x1) / 2, cy=y + h / 2, cz=-0.04), rnd.choice(["ground_a", "ground_b", "ground_c"]))
        y += h
    for (x0, x1, y0, y1) in ((-5.0, -1.5, 3.5, 6.5), (1.5, 5.0, 3.5, 6.5), (-1.5, -0.9, 4.5, 6.5), (0.9, 1.5, 4.5, 6.5)):
        yy = y0                          # paved forecourt in front of the haiden (B12: the axe bites into a slab)
        while yy < y1 - 1e-6:
            h = min(rnd.uniform(0.6, 0.9), y1 - yy)
            xx = x0
            while xx < x1 - 1e-6:
                w = min(rnd.uniform(0.6, 1.0), x1 - xx)
                add(yy + h / 2, box(w - 0.03, h - 0.03, 0.08, cx=xx + w / 2, cy=yy + h / 2, cz=-0.04), rnd.choice(["ground_a", "ground_b", "ground_c"]))
                xx += w
            yy += h
    for i, (a, b) in enumerate(anim.LAYER_BANDS):   # precinct ground (gravel) + outer terrain, clipped to each band
        ya, yb = max(a, -110.0), min(b, 110.0)
        ia, ib = max(ya, -16.0), min(yb, 16.0)
        if ib > ia:
            pieces[i].append((*box(40.0, ib - ia, 0.02, cy=(ia + ib) / 2, cz=-0.015), "ground_outer"))
            for cx in (-65.0, 65.0):
                pieces[i].append((*box(90.0, ib - ia, 0.1, cx=cx, cy=(ia + ib) / 2, cz=-0.06), "ground_outer"))
        for lo, hi in ((ya, min(yb, -16.0)), (max(ya, 16.0), yb)):
            if hi > lo:
                pieces[i].append((*box(220.0, hi - lo, 0.1, cy=(lo + hi) / 2, cz=-0.06 if lo > 0 else -0.95), "ground_outer"))
    # torii (south entrance) + the stone steps that climb up to it
    ty = Sh["torii_y"]
    for sx in (-1, 1):
        add(ty, cyl(0.21, 0.19, 5.1, seg=14, axis_down=False, cx=sx * 2.05, cy=ty), "torii")
        add(ty, cyl(0.30, 0.30, 0.25, seg=14, axis_down=False, cx=sx * 2.05, cy=ty), "stone")
    add(ty, box(6.4, 0.42, 0.34, cy=ty, cz=5.25, taper=1.06), "torii")
    add(ty, box(5.6, 0.30, 0.22, cy=ty, cz=5.02), "roof")
    add(ty, box(5.0, 0.24, 0.26, cy=ty, cz=4.25), "torii")
    add(ty, box(0.5, 0.12, 0.7, cy=ty - 0.05, cz=4.65), "wood")
    for k in range(6):                   # steps down outside the torii
        z = -0.16 * (k + 1)
        add(ty - 0.3 - 0.45 * k, box(3.4, 0.45, 0.16, cy=ty - 0.3 - 0.45 * k - 0.225, cz=z + 0.08), "steps")
    # stone lanterns (the one that B01 splits is a separate prop)
    for (x, ly) in Sh["lanterns"]:
        for p in lantern_parts(x, ly):
            add(ly, (p[0], p[1]), p[2])
    # haiden (north): pillars on the ground, raised floor, walls, roof; central stairs
    hy, hd, hw, fz = Sh["haiden_y"], Sh["haiden_d"], Sh["haiden_w"], Sh["floor_z"]
    for px in Sh["pillars_x"]:
        for py in (hy, hy + hd / 2, hy + hd):
            add(py, cyl(0.16, 0.16, 3.4, seg=12, axis_down=False, cx=px, cy=py), "wood")
    add(hy + hd / 2, box(hw, hd, 0.15, cy=hy + hd / 2, cz=fz), "wood")
    add(hy + hd, box(hw, 0.18, 2.3, cy=hy + hd, cz=fz + 1.15), "wall")
    for sx in (-1, 1):
        add(hy + hd / 2, box(0.18, hd, 2.3, cx=sx * hw / 2, cy=hy + hd / 2, cz=fz + 1.15), "wall")
    add(hy + 0.5, box(hw - 1.0, 0.1, 1.9, cy=hy + 0.7, cz=fz + 0.95), "wall")          # dark interior screen
    for sx in (-1, 1):                    # gable roof halves (eaves overhang the front by 0.9 m)
        rv = [(-hw / 2 - 0.8, hy - 0.9, 3.4), (hw / 2 + 0.8, hy - 0.9, 3.4), (hw / 2 + 0.8, hy + hd / 2, 6.3), (-hw / 2 - 0.8, hy + hd / 2, 6.3)]
        if sx > 0:
            rv = [(x, hy + hd - (yy - hy) + 0.0, z) for x, yy, z in rv]
        add(hy + hd / 2, (rv + [(x, yy, z + 0.25) for x, yy, z in rv], [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]), "roof")
    nst = 6
    for k in range(nst):                  # central stairs up to the floor
        yy = Sh["stairs_y0"] + (hy - Sh["stairs_y0"]) * (k + 0.5) / nst
        add(yy, box(2 * Sh["stairs_x"], (hy - Sh["stairs_y0"]) / nst, fz * (k + 1) / nst, cy=yy, cz=fz * (k + 1) / nst / 2), "steps")
    # forest silhouette boards all round (jagged tops)
    for i in range(36):
        a = 2 * math.pi * i / 36
        r = rnd.uniform(26, 34)
        cx, cy = r * math.cos(a), r * math.sin(a)
        hgt = rnd.uniform(7, 13)
        m = Matrix.Translation((cx, cy, 0)) @ Matrix.Rotation(a + math.pi / 2, 4, "Z")
        add(cy, xform(box(6.5, 0.2, hgt, cz=hgt / 2, taper=0.55), m), "forest")
    objs = {}
    for i, parts in enumerate(pieces):
        objs[f"env_layer{i}"] = mesh_obj(f"env_layer{i}", parts, mats, smooth=False, coll=coll)
    x, ly = Sh["split_lantern"]
    objs["prop_lantern_base"] = mesh_obj("prop_lantern_base", lantern_parts(0.0, 0.0, "base"), mats, smooth=False, coll=coll)
    # v4.1 haiden front: honzen bell + bell rope (pivot at the eave), faded blank votive ema
    suzu = [(*ellipsoid(0.17, 0.17, 0.15, cz=-0.27), "kanagu"), (*cyl(0.02, 0.02, 0.10, seg=8), "rope"),
            (*cyl(0.05, 0.04, 1.62, seg=10, cz=-0.42), "rope")]
    for k in range(5):
        suzu.append((*cyl(0.052, 0.052, 0.05, seg=10, cz=-0.6 - 0.3 * k), "cord"))
    objs["prop_suzu"] = mesh_obj("prop_suzu", suzu, mats, smooth=True, coll=coll)
    ema = [(*box(1.6, 0.05, 1.1), "ema_faded"), (*box(1.7, 0.08, 0.07, cz=0.585), "wood"), (*box(1.7, 0.08, 0.07, cz=-0.585), "wood"),
           (*box(0.07, 0.08, 1.1, cx=-0.835), "wood"), (*box(0.07, 0.08, 1.1, cx=0.835), "wood")]
    for sx in (-1, 1):
        ema.append((*xform(box(0.95, 0.12, 0.04), Matrix.Translation((sx * 0.42, 0, 0.74)) @ Matrix.Rotation(sx * -0.45, 4, "Y")), "roof"))
    objs["prop_ema_haiden"] = mesh_obj("prop_ema_haiden", ema, mats, smooth=False, coll=coll)
    top = [([(v[0], v[1], v[2] - 1.38) for v in p[0]], p[1], p[2]) for p in lantern_parts(0.0, 0.0, "top")]   # pivot at the cut
    objs["prop_lantern_top"] = mesh_obj("prop_lantern_top", top, mats, smooth=False, coll=coll)
    return objs


# ----------------------------------------------------------------------------- v4.1 naijin
def build_naijin(objs, mats, coll):
    def mk(nm, parts, smooth=False):
        objs[nm] = mesh_obj(nm, parts, mats, smooth=smooth, coll=coll)
    for name, i, k, x, y, s_ in naijin.pillars():
        mk(name, DG.pillar_drum(s_), True)
    for j, x, y0, y1, layer in naijin.misu_panels():
        for b in range(naijin.N_MISU_BAND):
            mk(f"nj_misu{j:02d}_{b}", DG.misu_band(y0, y1, b))
    for d in range(len(naijin.DOOR_Y)):
        for h in range(2):
            mk(f"nj_door{d}_{h}", DG.door_half(d, h))
    for name, d, sy, sz in naijin.ewalls():
        mk(name, [(*box(0.2, sy, sz), "nj_wall")])
    for name, cx, cz, w, h in naijin.wall_tiles():
        mk(name, DG.wall_tile(w, h))
    cell = DG.ceil_cell()
    for name, *_ in naijin.ceil_cells():
        mk(name, cell)
    for nm in naijin.rope_names():
        mk(nm, DG.rope_seg(), True)
    for nm in naijin.shide_names():
        mk(nm, DG.shide_parts())
    for nm in naijin.nageshi_names():
        mk(nm, DG.nageshi_part())
    mk("nj_ema", DG.ema_parts())
    mk("nj_mirror", DG.mirror_parts(), True)
    mk("nj_stand", DG.stand_parts(), True)
    for k, nm in enumerate(naijin.floor_names()):
        mk(nm, DG.floor_ring(k))
    for d, nm in enumerate(naijin.shaft_names()):
        mk(nm, DG.shaft_parts(d))
        objs[nm].visible_shadow = False
    for nm in naijin.dust_names():
        mk(nm, DG.dust_part())
        objs[nm].visible_shadow = False


# ----------------------------------------------------------------------------- domain props
def bird_parts(part):
    if part == "body":
        return [(*box(0.10, 0.30, 0.08, taper=0.6), "bird")]
    sx = -1 if part == "wl" else 1
    return [(*box(0.32, 0.14, 0.006, cx=sx * 0.16), "bird")]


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
    return [(vs, fs, "ink")]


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
    sc.frame_start, sc.frame_end = 0, T.NFRAMES - 1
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
    defs.update(models.frag_defs())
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
        objs[f"fx_slash{i}"] = mesh_obj(f"fx_slash{i}", [(vs, fs, "ink")], mats, smooth=False, coll=cols["FX"])
    objs["origin_mote"] = mesh_obj("origin_mote", [(*ellipsoid(0.008, 0.008, 0.008), "point")], mats, coll=cols["Domain"])
    for j in range(anim.N_ARC):                                           # v4.1 enso: one stroke of stone dust
        objs[f"fx_arc{j:02d}"] = mesh_obj(f"fx_arc{j:02d}", DG.enso_seg(j, anim.ENSO_R, anim.ENSO_THETA0), mats, smooth=False, coll=cols["Domain"])
    objs["fx_probe"] = mesh_obj("fx_probe", [(*ellipsoid(0.02, 0.02, 0.02), "chrome")], mats, coll=cols["Domain"])
    import slab_crack                                                     # v5.1 (main window): B12 slab cracks + chips
    for nm, parts in slab_crack.meshes():
        objs[nm] = mesh_obj(nm, parts, mats, smooth=False, coll=cols["FX"])
    if C.V6:
        import act3_fx                                                    # v6: C09 armour chips (T3 / R16)
        for nm, parts in act3_fx.meshes():
            objs[nm] = mesh_obj(nm, parts, mats, smooth=False, coll=cols["FX"])
    for i in range(len(anim.HALO_R)):                                     # v4.1 halo: back of the mirror (naikou kamon)
        for side in (0, 1):
            for j in range(anim.n_shard(i)):
                nm = f"fx_halo{i}_{side}_s{j}"
                parts = DG.halo_shard(i, side, j, anim.HALO_R[i], anim.halo_split_alpha(i), "glow_L" if side == 0 else "glow_R")
                objs[nm] = mesh_obj(nm, parts, mats, smooth=False, coll=cols["Domain"])
    build_naijin(objs, mats, cols["Domain"])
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
    objs["fx_cut"] = mesh_obj("fx_cut", cut_wedge(anim.camera_state(C.CUT_F)["eye"], anim.camera_state(479)["eye"]), mats, smooth=False, coll=cols["Domain"])

    # v4.2 tail: solve the whole film first (follow-through needs past frames, the clearance smoothing future ones)
    import tail42
    from mathutils.bvhtree import BVHTree
    geo = {n: (local_verts[n], [tuple(p.vertices) for p in objs[n].data.polygons]) for n in local_verts
           if n.startswith(tail42.OBSTACLE_PREFIX + tail42.SCENE_PREFIX)}
    for n, ob in objs.items():                       # scene props / inner sanctuary: local mesh from the object
        if n not in geo and ob.type == "MESH" and n.startswith(tail42.SCENE_PREFIX):
            geo[n] = (np.array([list(v.co) + [1.0] for v in ob.data.vertices]), [tuple(p.vertices) for p in ob.data.polygons])
    evs, efs = [], []
    for n, ob in objs.items():
        if n.startswith("env_layer") and ob.type == "MESH":
            off = len(evs)
            evs.extend(tuple(ob.matrix_world @ v.co) for v in ob.data.vertices)
            efs.extend(tuple(i + off for i in p.vertices) for p in ob.data.polygons)
    env_bvh = BVHTree.FromPolygons(evs, efs) if efs else None
    tstates = {}
    zero = Matrix.Diagonal((0, 0, 0, 1))
    for g in range(T.NFRAMES):
        st_, _, env_ = scene.state(g)[:3]
        tstates[g] = {k: v for k, v in st_.items() if k.startswith(("hero_", "sword_"))}
        for n in geo:                                # same rule as the keyed matrices below: absent = hidden
            if n.startswith(tail42.SCENE_PREFIX):
                tstates[g][n] = st_.get(n, env_.get(n, zero))
    TAIL, TINFO = tail42.solve(tstates, geo, env_bvh)
    json.dump({"joints": {g: [list(map(lambda x: round(x, 5), j)) for j in TINFO["joints"][g]] for g in TINFO["joints"]},
               "puff": TINFO["puff"], "need_lift": TINFO["need_lift"], "need_wrap": TINFO["need_wrap"],
               "lift": {g: round(v, 4) for g, v in TINFO["lift"].items()}, "wrap": {g: round(v, 4) for g, v in TINFO["wrap"].items()},
               "env_contact": TINFO["env_contact"], "slump": TINFO["slump"], "free_search": TINFO["free_search"], "back_y": tail42.BACK_Y}, open(os.path.join(C.OUT, "tail_solve.json"), "w"))
    del tstates

    # afterimages: merged hero meshes at the slash frames (grey, 33% alpha), frozen in the air
    GHOSTS = {f"fx_ghost{k}": (h, h + (6 if C.V6 else 4)) for k, (h, _, _) in enumerate(anim.SLASH_SLOTS)}   # v6: after her R14 hold (T2)
    GHOSTS.update({f"fx_dashghost{k}": (f0, f0 + 1) for k, f0 in enumerate((267, 269, 271))})
    for gname, (gf, _) in GHOSTS.items():
        gst = dict(anim.char_state(C.sample_frame(gf))[0])
        gst.update(TAIL[gf + T.OFF])                 # v4.2: the solved tail at that frame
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

    # ------------------------------------------------------------ evaluate (v4: global 1800-frame timeline)
    cstates = scene._FIN
    per = {k: [] for k in objs}
    cam_v, camd_v, col_v, light_v, world_v = [], [], [], [], []
    sheet, meta_rows = [], []
    for g in range(T.NFRAMES):
        st, meta, env, c, f, sf = scene.state(g)
        st = dict(st)
        st.update(TAIL[g])                           # v4.2 tail (tail42.solve)
        if C.V6 and g >= T.OFF:                      # v6: C09 armour chips (act 3 local frames only)
            import act3_fx
            st.update(act3_fx.state(g - T.OFF))
        for gname, (gf, gon) in GHOSTS.items():
            end = 288 if (C.V6 and gname.startswith("fx_dashghost")) else 594      # v6 (T2): C08's dash ghosts leave when C09 starts
            st[gname] = Matrix.Identity(4) if gon <= f < end else Matrix.Diagonal((0, 0, 0, 1))
        for k in objs:
            if k == "fx_wavectrl":
                per[k].append(trs(env["fx_wavectrl"]))
                continue
            m = st.get(k, env.get(k))
            if m is None:
                m = Matrix.Identity(4) if k.startswith("env_") else Matrix.Diagonal((0, 0, 0, 1))
            per[k].append(trs(m))
        cam_v.append(trs(anim.cam_matrix(c))[:7])
        camd_v.append([c["lens"], c["shift_x"], c["shift_y"]])
        s_ = anim.collapse_scale(sf) if g >= T.OFF else 1.0
        col_v.append(trs(TR @ Matrix.Diagonal((s_, 1, 1, 1))))
        dom = anim.domain_factor(f) if g >= T.OFF else 0.0
        light_v.append(dom)
        cut = T.cut_of(g)
        sheet.append({
            "frame": g, "time_s": f"{g / T.FPS:.4f}", "timecode": f"{g // T.FPS // 60:02d}:{(g // T.FPS) % 60:02d}+{g % T.FPS:02d}",
            "cut": cut[0], "act": T.ACTS[cut[3]][0], "beat": "1h" if T.hold_in_1s(g) else T.beat_of(g), "beat_enemy": (T._run(T.ENEMY_BEATS, g)[2] if g < T.OFF else T.beat_of(g)),
            "sample_frame": T.sample_frame(g), "enemy_sample_frame": T.enemy_sample_frame(g),
            "time": "RUN" if T.time_running(g) else "STOP",
            "space": "shrine" if dom == 0 else ("domain" if dom == 1 else "transition"),
            "events": ";".join(T.events_of(g)),
            "sound": ";".join(T.sound_cues(g)), "focal_mm": cut[5] if cut[5] else "",
            "clean_slice": f"clean_act{cut[3]}", "finisher_local_frame": f if g >= T.OFF else "",
            "hold_note": T.hold_in_1s(g) or "",
        })
        meta_rows.append({"f": g, "sf": T.sample_frame(g), "hero_reach_err": meta["hero_info"]["reach_err"],
                          "enemy_reach_err": meta["enemy_info"]["reach_err"],
                          "leg_err": max(meta["hero_info"].get("l_leg_err", 0), meta["hero_info"].get("r_leg_err", 0)),
                          "sword": str(meta["sword"]), "blade_scale": meta["blade_scale"], "scab_mode": meta.get("scab_mode", "")})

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
            for g in range(T.NFRAMES):
                f = g - T.OFF
                if f < 0:
                    vals.append(trs(Matrix.Diagonal((0, 0, 0, 1))))
                    continue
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
            per[k][f + T.OFF] = trs(Matrix.Diagonal((0, 0, 0, 1)))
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
        vals = [[1.0 if g - T.OFF < C.CUT_F else (1.0 if side == 0 else 0.0)] for g in range(T.NFRAMES)]     # v4: 0.35 grey ring
        key_channels(nt, vals, [(path, 0)], mk + "_emit")
    # optional C10 item: after the collapse the paper world is shaded flat (no specular); also removes
    # front/back-face fighting of the 4.5%-thick sheets. fac: 0 -> 1 over 348-384, back to 0 over 588-599
    def flat_fac(f):
        if f < 348 or f >= 599:     # (f < 0 in acts 1-2 -> 0)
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
        key_channels(nt, [[flat_fac(g - T.OFF)] for g in range(T.NFRAMES)], [('nodes["FlatMix"].inputs[0].default_value', 0)], mk + "_flat")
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
    # de-AI pass (design doc v2 9-6): the grey model has no colour, so gold is a tag on the materials that may carry it
    # in Step B - the halo, the dust in the light shafts and the metal fittings (kanagu) - and on nothing else
    for mn, role in GOLD_TAG.items():
        bpy.data.materials[mn]["gold"] = role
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
    motion.update({k: v for k, v in (("A01", "locked"), ("A02", "locked, low"), ("A03", "tracks behind her"), ("A04", "locked on the face"),
                                     ("A06", "tilt up from her to MUTE's head"), ("A07", "locked side two-shot"), ("B01", "locked extreme wide"),
                                     ("B02", "follows the face"), ("B03", "tracks her"), ("B04", "half orbit around MUTE, low angle"),
                                     ("B05", "locked"), ("B06", "follows the helmet"), ("B07", "locked"), ("B08", "locked extreme wide"),
                                     ("B09", "locked macro"), ("B10", "her POV, slow push"), ("B11", "locked macro"), ("B12", "locked top-down"),
                                     ("B13", "follows her chest, looking into the sun"), ("B14", "locked macro on the eye"), ("B16", "locked side"),
                                     ("B17", "tilts up after the axe"))})
    cams = []
    for cut in T.CUTS:
        cid, a, b = cut[0], cut[1], cut[2]
        e = {"cut": cid, "frames": [a, b], "shot": cut[4], "card": cut[5] is None, "camera_motion": motion.get(cid, "")}
        if cut[5] is not None:
            for tag, f in (("start", a), ("end", b - 1)):
                c = scene.camera(f)
                eul = anim.cam_matrix(c).to_euler("XYZ")
                e[tag] = {"frame": f, "location_m": [round(x, 4) for x in c["eye"]], "look_at_m": [round(x, 4) for x in c["target"]],
                          "rotation_euler_xyz_deg": [round(math.degrees(x), 3) for x in eul], "focal_mm": round(c["lens"], 2),
                          "sensor_width_mm": 36.0, "shift_xy": [round(c["shift_x"], 5), round(c["shift_y"], 5)]}
        cams.append(e)
    cheats = [
        {"cut": "C11", "cheat": "3D no uso: blade scaled x1.3 along its length (0.75 -> 0.975 m) for 408-479"},
        {"cut": "C01-C02", "cheat": "hero at (0.55,-6.6) facing the enemy with the sword drawn; from C04 she stands at (0,-5) with her BACK to the enemy (yaw 180)"},
        {"cut": "C04-C05", "cheat": "v4.1: the sheathed sword is held out; the mote drips from the kojiri (75) and lands (84) where the kojiri then rests; the enso is one stroke 96-108 (she pivots 375 deg on her left foot, on 1s); C05: the sheathed sword is hung back on the belt on 3s (scabbard swung out 75 deg)"},
        {"cut": "C06->C07", "cheat": "hero turns from facing the camera (back to enemy) to an iai stance facing the enemy across the cut"},
        {"cut": "C09", "cheat": "hero 'blinks' between 4 slots around the enemy in 2 frames each (no travel in between)"},
        {"cut": "C10-C11", "cheat": "hero hangs in the air; apex base (0,-1.7,1.6), then drops in the 3-frame downstroke"},
        {"cut": "C11->C12", "cheat": "hero lands at (0.25,-1.95) facing +Y but C12 shows her at (0.55,-2.75) facing away (yaw 192)"},
        {"cut": "C11", "cheat": "cut 'line' is a wedge-shaped emissive sheet in x=0 whose thickness grows with distance from the C11 camera path, so it reads as a ~2-3 px line only from that camera"},
        {"cut": "C08", "cheat": "frozen dust is pushed aside by the hero's dash (exception to the time-stop rule)"},
        {"cut": "C10-C14", "cheat": "v3 optional: paper-world materials switch to flat unlit grey 348-384 (and back 588-599) - also hides front/back face fighting of the 4.5%-thick sheets"},
        {"cut": "C12-C14", "cheat": "noto done in the wide zanshin stance (same feet as C12) so the feet do not slide"},
        {"cut": "C16", "cheat": "camera framed on the face from a position unrelated to C15; origin_mote flown from its C04 landing spot to her face during C15"},
        # v4 (global frame numbers)
        {"cut": "A04->A06", "cheat": "v4: she walks ~15 m between A04 (y -13.5) and A06 (y 2.15): ellipsis across title card A05"},
        {"cut": "B09->B10", "cheat": "v4: she is slumped against the pillar in B08/B09 and lies prone in B10 (fall elided at the cut)"},
        {"cut": "B12", "cheat": "v4: her dodge from the axe is elided - in B12 she is already at the frame edge (0.9, 3.4)"},
        {"cut": "B14->B16", "cheat": "v4: both relocate across title card B15 (MUTE to (0, 1.2), she to (0.3, -0.9)) so that C01 starts where the v3 finisher starts"},
        {"cut": "B17", "cheat": "v4: she dashes ~6 m backwards in 24 frames to the C01 start position (small in the extreme wide)"},
        {"cut": "C15", "cheat": "v4: one bead fragment is shown on the slab inside the C15 frame at (0.70, -1.55) (it physically rests at the haiden pillar base, B09)"},
        {"cut": "C10", "cheat": "v4.1: the votive ema comes down from the entrance nageshi (y 2.0) to right behind the collapsing enemy during the collapse window 348-384 (local), so the pressed enemy becomes the warrior picture on it; C10 settle camera on the south side"},
        {"cut": "C04", "cheat": "v4.1: camera raised to a high front three-quarter (35 mm) so the whole enso (r 1.1 m) is on the slab in frame while she draws it"},
        {"cut": "C06", "cheat": "v4.1: worm's-eye camera placed on the line halo knob -> her head (24 mm, 0.10 m above the floor): her head sits exactly on the knob seat"},
        {"cut": "C12", "cheat": "v4.1: camera behind the halo on the line head -> knob, 1.9 m beyond the knob, 85 mm: her head is framed inside the hollow knob seat (head halo)"},
        {"cut": "C09", "cheat": "v4: the 330 deg orbit only advances on non-hit-stop frames (attacker and camera stop together: 301-303, 313-315, 325-327, 337-339 local)"},
        {"cut": "C11", "cheat": "v4: the camera holds through the apex hold (408-417 local) and the 420 hit-stop (421-425 local)"},
        {"cut": "C05-C14", "cheat": "v4.1: the naijin is 18.4 m wide (pillar rows x = +-9.2) and 12 m high so the 16 m mirror-back halo fits inside; the lattice doors are on the east side of the far half (the real sun is south-east, az -31 deg, el 12 deg - a door on the north end wall could not let it in)"},
        {"cut": "C05", "cheat": "v4.1: the flat lacquer rings (108-120 spreading from the enso) stay until 176 while the plaza bands fly off under them; then the rippling lacquer (frozen at 228) is the floor"},
        {"cut": "C01-C06", "cheat": "v4: the sword never leaves the scabbard before C07 (global 1320): the v3 sword-in-hand poses carry the sheathed sword (kojiri = brush)"},
    ]
    with open(os.path.join(C.OUT, "cameras.json"), "w", encoding="utf-8") as fh:
        json.dump({"fps": T.FPS, "frames": T.NFRAMES, "finisher_offset": T.OFF, "units": "metres, Blender Z-up",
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
