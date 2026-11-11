"""3D layout (3DLO) of the LAST SONG arcade, built to scale with Blender's Python module (pip install bpy).

Why: every camera angle of the PV is rendered from this one set, so cabinets, aisle, stage and XIYIN's size
stay in the same place from shot to shot. The renders are layout guides (grey geometry + light state) that the
background art and the character key frames are painted over; they are not final pictures.

usage:  python3 pv4/layout/arcade_layout.py <out_dir> [shot ...]     (no shot = all)
Units are metres. +Y is north (towards the LAST SONG machine), the shutter/entrance is at y = 0.
"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

# ---- the set (single source of truth for every shot) -------------------------------------------------------
ROOM_W, ROOM_D, ROOM_H = 9.0, 16.0, 3.1
AISLE_W = 2.6                      # clear floor between the two cabinet rows
CAB_W, CAB_D, CAB_H = 0.72, 0.85, 1.72
ROW_Y0, ROW_PITCH, ROW_N = 3.6, 1.05, 8
STEP_Y, STEP_H = 12.6, 0.22        # low stage at the north end
BIG_W, BIG_D, BIG_H = 1.7, 0.9, 2.05
XIYIN_H = 1.40                     # floor to top of head; 4.6 heads -> head 0.304 m; ears add ~0.11 m
HEAD = XIYIN_H / 4.6

# name: (camera position, look-at target, lens mm, XIYIN (x, y, facing deg; 0 = facing north) or None, lights on?)
SHOTS = {
    # master: from the entrance looking north down the aisle (matches the style plate)
    "master_dark":  ((0.0, 1.2, 1.55), (0.0, 13.0, 1.1), 28, None, False),
    "master_lit":   ((0.0, 1.2, 1.55), (0.0, 13.0, 1.1), 28, None, True),
    # D1: close 3/4 on XIYIN at the control panel, camera on her right, screen light from frame right
    "d1_token_dark": ((1.35, 12.05, 1.18), (0.05, 12.62, 1.16), 50, (0.0, 12.55, 0), False),
    "d1_token_lit":  ((1.35, 12.05, 1.18), (0.05, 12.62, 1.16), 50, (0.0, 12.55, 0), True),
    # D2: reverse wide from mid-aisle, low, looking north; she turns from the machine towards us
    "d2_turn_start": ((0.35, 6.2, 0.95), (0.0, 12.6, 1.05), 32, (0.0, 12.2, 0), False),
    "d2_turn_end":   ((0.35, 7.0, 0.95), (0.0, 12.6, 1.05), 32, (0.0, 12.0, 180), True),
    # D3: low angle in the aisle, she walks south towards the camera between the lit rows
    "d3_walk_start": ((-0.25, 6.4, 0.55), (0.0, 10.0, 1.0), 24, (0.0, 10.4, 180), True),
    "d3_walk_end":   ((-0.25, 6.4, 0.55), (0.0, 10.0, 1.0), 24, (0.1, 7.9, 180), True),
    # plan view for the direction document
    "plan":          ((0.0, 8.0, 30.0), (0.0, 8.0, 0.0), 0, (0.0, 12.2, 0), True),
}


def mat(name, rgb, emit=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*rgb, 1)
    bsdf.inputs["Roughness"].default_value = 0.65
    if emit:
        bsdf.inputs["Emission Color"].default_value = (*rgb, 1)
        bsdf.inputs["Emission Strength"].default_value = emit
    return m


def box(name, size, loc, m, rot_z=0.0, rot_x=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = size
    o.rotation_euler = (rot_x, 0, rot_z)
    o.data.materials.append(m)
    return o


def cabinet(i, side, lit, M):
    """Upright cabinet facing the aisle. side = -1 (west row) or +1 (east row)."""
    x = side * (AISLE_W / 2 + CAB_D / 2)
    y = ROW_Y0 + i * ROW_PITCH
    rz = math.radians(90 if side < 0 else -90)          # front (+Y local) turned towards the aisle
    box(f"cab{side}_{i}", (CAB_W, CAB_D, CAB_H), (x, y, CAB_H / 2), M["cab"], rz)
    # control shelf sticking into the aisle
    box(f"shelf{side}_{i}", (CAB_W * 0.96, 0.34, 0.07), (x - side * (CAB_D / 2 + 0.12), y, 0.86), M["cab2"], rz)
    # screen, slightly tilted back
    scr = box(f"scr{side}_{i}", (CAB_W * 0.8, 0.02, 0.52), (x - side * (CAB_D / 2 + 0.005), y, 1.28),
              M["screen_on"] if lit else M["screen_off"], rz, math.radians(-10))
    # marquee
    box(f"marq{side}_{i}", (CAB_W * 0.92, 0.03, 0.16), (x - side * (CAB_D / 2 + 0.01), y, 1.62),
        M["marq_on"] if lit else M["screen_off"], rz)
    return scr


def xiyin(x, y, facing_deg, M):
    """Proportion mannequin: 4.6 heads, oversized sweater silhouette, ears, tail. Only for size and placement."""
    root = bpy.data.objects.new("XIYIN", None)
    bpy.context.collection.objects.link(root)
    parts = []

    def add(o):
        parts.append(o)
        return o

    h = HEAD
    bpy.ops.mesh.primitive_uv_sphere_add(radius=h * 0.5, location=(0, 0, XIYIN_H - h * 0.5))
    add(bpy.context.object).data.materials.append(M["skin"])
    # hair mass behind the head down to the hips
    add(box("hair", (h * 1.15, h * 0.45, h * 2.4), (0, -h * 0.28, XIYIN_H - h * 1.5), M["navy"]))
    for sx in (-1, 1):
        bpy.ops.mesh.primitive_cone_add(radius1=h * 0.2, depth=h * 0.36, location=(sx * h * 0.3, 0, XIYIN_H + h * 0.1))
        add(bpy.context.object).data.materials.append(M["navy"])
        # sleeves hang past the hands
        add(box(f"arm{sx}", (h * 0.42, h * 0.42, h * 1.55), (sx * h * 0.82, 0, XIYIN_H - h * 1.95), M["navy"]))
        add(box(f"leg{sx}", (h * 0.3, h * 0.3, h * 1.5), (sx * h * 0.24, 0, h * 1.15), M["skin"]))
        add(box(f"boot{sx}", (h * 0.42, h * 0.62, h * 0.5), (sx * h * 0.24, h * 0.08, h * 0.25), M["black"]))
    add(box("sweater", (h * 1.3, h * 0.75, h * 1.5), (0, 0, XIYIN_H - h * 1.85), M["navy"]))
    add(box("shorts", (h * 1.0, h * 0.6, h * 0.5), (0, 0, XIYIN_H - h * 2.75), M["grey"]))
    add(box("nose", (h * 0.08, h * 0.2, h * 0.08), (0, h * 0.5, XIYIN_H - h * 0.55), M["coral"]))  # shows facing
    add(box("tail", (h * 0.16, h * 0.9, h * 0.16), (0, -h * 0.7, h * 2.0), M["navy"]))
    for o in parts:
        o.parent = root
    root.location = (x, y, STEP_H if y > STEP_Y - 1.0 else 0.0)
    root.rotation_euler = (0, 0, math.radians(facing_deg))
    return root


def build(lit, who):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    M = {
        "floor": mat("floor", (0.42, 0.47, 0.55)), "wall": mat("wall", (0.20, 0.24, 0.36)),
        "cab": mat("cab", (0.13, 0.17, 0.30)), "cab2": mat("cab2", (0.22, 0.27, 0.42)),
        "screen_off": mat("screen_off", (0.03, 0.04, 0.09)),
        "screen_on": mat("screen_on", (0.55, 0.75, 1.0), 6.0), "marq_on": mat("marq_on", (0.95, 0.97, 1.0), 3.0),
        "big_on": mat("big_on", (0.75, 0.88, 1.0), 9.0), "neon": mat("neon", (1.0, 0.96, 0.9), 8.0),
        "coral": mat("coral", (1.0, 0.48, 0.54), 5.0),
        "skin": mat("skin", (0.95, 0.85, 0.80)), "navy": mat("navy", (0.08, 0.11, 0.26)),
        "grey": mat("grey", (0.22, 0.23, 0.27)), "black": mat("black", (0.03, 0.03, 0.05)),
        "tube": mat("tube", (0.8, 0.85, 0.95), 4.0 if lit else 0.0),
    }
    # shell
    box("floor", (ROOM_W, ROOM_D, 0.1), (0, ROOM_D / 2, -0.05), M["floor"])
    box("ceil", (ROOM_W, ROOM_D, 0.1), (0, ROOM_D / 2, ROOM_H + 0.05), M["wall"])
    box("wallN", (ROOM_W, 0.1, ROOM_H), (0, ROOM_D, ROOM_H / 2), M["wall"])
    for sx in (-1, 1):
        box(f"wall{sx}", (0.1, ROOM_D, ROOM_H), (sx * ROOM_W / 2, ROOM_D / 2, ROOM_H / 2), M["wall"])
    # south wall with the half-raised shutter opening (2.4 m wide, 1.3 m clear)
    box("wallS_l", ((ROOM_W - 2.4) / 2, 0.1, ROOM_H), (-(ROOM_W + 2.4) / 4, 0, ROOM_H / 2), M["wall"])
    box("wallS_r", ((ROOM_W - 2.4) / 2, 0.1, ROOM_H), ((ROOM_W + 2.4) / 4, 0, ROOM_H / 2), M["wall"])
    box("shutter", (2.4, 0.06, ROOM_H - 1.3), (0, 0, 1.3 + (ROOM_H - 1.3) / 2), M["cab2"])
    # cabinet rows
    for i in range(ROW_N):
        for side in (-1, 1):
            cabinet(i, side, lit, M)
    # crane game by the entrance (west), change machine (east)
    box("crane", (1.1, 1.1, 1.9), (-2.6, 1.6, 0.95), M["cab2"])
    box("change", (0.7, 0.5, 1.5), (2.9, 1.5, 0.75), M["cab"])
    # stage step + LAST SONG machine + speaker towers + sign
    box("step", (4.2, ROOM_D - STEP_Y, STEP_H), (0, (ROOM_D + STEP_Y) / 2, STEP_H / 2), M["cab2"])
    box("big", (BIG_W, BIG_D, BIG_H), (0, 14.3, STEP_H + BIG_H / 2), M["cab"])
    box("big_scr", (BIG_W * 0.84, 0.02, 0.86), (0, 14.3 - BIG_D / 2 - 0.006, STEP_H + 1.42),
        M["big_on"] if lit else M["screen_off"], 0, math.radians(8))
    box("big_panel", (BIG_W, 0.5, 0.08), (0, 14.3 - BIG_D / 2 - 0.25, STEP_H + 0.9), M["cab2"])
    box("standby", (0.05, 0.02, 0.05), (0.55, 14.3 - BIG_D / 2 - 0.5, STEP_H + 0.88), M["coral"])  # coral LED, always on
    for sx in (-1, 1):
        box(f"spk{sx}", (0.5, 0.5, 1.95), (sx * 1.35, 14.4, STEP_H + 0.975), M["cab"])
    box("sign", (2.6, 0.06, 0.42), (0, ROOM_D - 0.1, 2.65), M["neon"] if lit else M["screen_off"])
    for k in range(4):
        box(f"tube{k}", (1.6, 0.08, 0.05), (0, 3.5 + k * 3.0, ROOM_H - 0.03), M["tube"])
    if who:
        xiyin(*who, M)
    # light: pale streetlight through the shutter is always there; machines add their own (emission) when lit
    bpy.ops.object.light_add(type="AREA", location=(0, -0.6, 1.0), rotation=(math.radians(-80), 0, 0))
    L = bpy.context.object
    L.data.shape, L.data.size, L.data.size_y = "RECTANGLE", 2.4, 1.3
    L.data.energy, L.data.color = 900, (0.82, 0.90, 1.0)
    bpy.ops.object.light_add(type="AREA", location=(0, 8, ROOM_H - 0.2))     # weak fill so the layout stays readable
    F = bpy.context.object
    F.data.size, F.data.energy, F.data.color = 8, (260 if lit else 90), (0.75, 0.82, 1.0)
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.02, 0.03, 0.06, 1)
    sc.world = w
    return sc


def render(name, out_dir, res=(1344, 756), samples=48):
    cam_pos, target, lens, who, lit = SHOTS[name]
    sc = build(lit, who)
    cd = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    cam.location = cam_pos
    if lens == 0:                                   # orthographic plan view, north up; ceiling hidden
        cd.type, cd.ortho_scale = "ORTHO", 17.5
        cam.rotation_euler = (0, 0, 0)
        bpy.data.objects["ceil"].hide_render = True
        for k in range(4):
            bpy.data.objects[f"tube{k}"].hide_render = True
        res = (756, 1344)
    else:
        cd.lens, cd.sensor_width = lens, 36
        d = Vector(target) - Vector(cam_pos)
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.view_settings.view_transform = "Standard"
    sc.render.filepath = str(Path(out_dir) / f"{name}.png")
    bpy.ops.render.render(write_still=True)
    print("rendered", sc.render.filepath)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for n in (sys.argv[2:] or list(SHOTS)):
        render(n, out)
