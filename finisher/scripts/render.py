"""Render passes from finisher_previs.blend.

python render.py MODE OUTDIR FRAMES [W H SPP]
  MODE: beauty | id | depth | line | char | fx | bg
    char: characters + their ground shadows + ground (plaza floor or domain mirror) + sky/horizon, scene lights kept;
          afterimages, particles, slashes, halo, stars, circle, shide, birds, shards, haze, mote hidden;
          plaza structures (pillars, walls, steps, rubble) made transparent (no shadows either).
    fx:   the FX hidden from 'char' (afterimages excluded), RGBA with transparent background; characters,
          ground and plaza are holdouts so the FX are cut where they pass behind them.
    bg:   the scene without characters (and without FX / afterimages).
  NAME env var (optional): output name pattern, e.g. "{f:04d}_{cut}_{mode}.png" (default "{mode}_{f:04d}.png")
  FRAMES: comma list and ranges, e.g. 0-719 or 12,30,60-70 ; 'all' = 0-719 minus title-card frames
ID colours: hero (1,0,0), enemy (0,1,0), sword (0,0,1), environment/sky black.
Depth: 16-bit PNG, white = near; value = 1 - clamp(view_z / 30 m).
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import common as C

ID_COL = {"hero": (1, 0, 0, 1), "enemy": (0, 1, 0, 1), "sword": (0, 0, 1, 1), "env": (0, 0, 0, 1)}
DEPTH_MAX = 30.0


def parse_frames(s):
    if s == "all":
        return [f for f in range(C.NFRAMES) if f not in C.CARDS]
    out = []
    for part in s.split(","):
        if "-" in part:
            a, b = part.split("-")
            out += list(range(int(a), int(b) + 1))
        elif part:
            out.append(int(part))
    return out


def flat_material(kind):
    m = bpy.data.materials.new("override_" + kind)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    outn = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 1.0
    if kind == "id":
        oi = nt.nodes.new("ShaderNodeObjectInfo")
        nt.links.new(oi.outputs["Color"], em.inputs["Color"])
    elif kind == "depth":
        cdn = nt.nodes.new("ShaderNodeCameraData")
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = 0.0
        mr.inputs["From Max"].default_value = DEPTH_MAX
        mr.inputs["To Min"].default_value = 1.0
        mr.inputs["To Max"].default_value = 0.0
        nt.links.new(cdn.outputs["View Z Depth"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], em.inputs["Color"])
    else:  # line: white base for freestyle
        em.inputs["Color"].default_value = (1, 1, 1, 1)
    nt.links.new(em.outputs["Emission"], outn.inputs["Surface"])
    return m


AFTERIMAGE = ("fx_ghost", "fx_dashghost")
STRUCT_MATS = ("pillar", "wall", "steps", "rubble")


def is_char(ob):
    return ob.get("idgroup", "env") in ("hero", "enemy", "sword")


def is_afterimage(ob):
    return ob.name.startswith(AFTERIMAGE)


def is_fx(ob):
    """Domain / world FX that are composited from Blender layers (afterimages excluded)."""
    if ob.name in ("fx_mirror", "fx_probe") or is_afterimage(ob):
        return False
    return ob.name.startswith("fx_") or ob.name == "origin_mote"


def transparent(mat):
    nt = mat.node_tree
    out = [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"][0]
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    nt.links.new(tr.outputs[0], out.inputs["Surface"])


def setup_layer(mode):
    sc = bpy.context.scene
    sc.cycles.use_denoising = True
    for ob in bpy.data.objects:
        if ob.type != "MESH":
            continue
        if ob.name == "fx_probe" or is_afterimage(ob):
            ob.hide_render = True
        elif mode in ("char", "bg") and is_fx(ob):
            # unseen by camera / reflections / shadows, but emissive FX (halo, mote, circle) still light the characters
            ob.visible_camera = ob.visible_glossy = ob.visible_shadow = ob.visible_transmission = False
            ob.visible_volume_scatter = False
        elif mode == "bg" and is_char(ob):
            ob.hide_render = True
        elif mode == "fx" and not is_fx(ob):
            ob.is_holdout = True
    if mode == "char":
        for m in bpy.data.materials:
            if m.name in STRUCT_MATS and m.use_nodes:
                transparent(m)
    if mode == "fx":
        sc.render.film_transparent = True
        sc.render.image_settings.color_mode = "RGBA"


def setup(mode, w, h, spp):
    sc = bpy.context.scene
    sc.render.resolution_x = w
    sc.render.resolution_y = h
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.color_depth = "8"
    sc.cycles.samples = spp
    sc.render.use_persistent_data = True
    try:
        sc.cycles.threads = 0
    except Exception:
        pass
    if mode == "beauty":
        sc.cycles.use_denoising = True
        return
    if mode in ("char", "fx", "bg"):
        setup_layer(mode)
        return
    # flat passes
    sc.cycles.use_denoising = False
    sc.cycles.samples = spp
    sc.cycles.max_bounces = 0
    sc.render.filter_size = 0.01 if mode in ("id",) else 1.0
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.world = None
    for ob in bpy.data.objects:
        if ob.type == "MESH":
            ob.color = ID_COL[ob.get("idgroup", "env")]
            if ob.name.startswith("fx_"):
                ob.color = ID_COL["env"]
                if mode == "id":
                    ob.hide_render = True     # masks measure characters only (FX are compositing layers)
    vl = sc.view_layers[0]
    vl.material_override = flat_material(mode)
    if mode == "depth":
        sc.render.image_settings.color_mode = "BW"
        sc.render.image_settings.color_depth = "16"
        sc.view_settings.view_transform = "Raw" if "Raw" in [i.identifier for i in sc.view_settings.bl_rna.properties["view_transform"].enum_items] else "Standard"
    if mode == "line":
        w_ = bpy.data.worlds.new("white")
        w_.use_nodes = True
        w_.node_tree.nodes["Background"].inputs["Color"].default_value = (1, 1, 1, 1)
        sc.world = w_
        sc.render.use_freestyle = True
        sc.render.line_thickness_mode = "ABSOLUTE"
        sc.render.line_thickness = 1.2 * w / 960.0
        vl.use_freestyle = True
        fs = vl.freestyle_settings
        ls = fs.linesets[0] if len(fs.linesets) else fs.linesets.new("LineSet")
        ls.select_by_visibility = True
        ls.select_silhouette = True
        ls.select_border = True
        ls.select_crease = True
        if ls.linestyle is None:
            ls.linestyle = bpy.data.linestyles.new("LineStyle")
        ls.linestyle.color = (0, 0, 0)


def main():
    mode, outdir, frames = sys.argv[1], sys.argv[2], parse_frames(sys.argv[3])
    w = int(sys.argv[4]) if len(sys.argv) > 4 else 960
    h = int(sys.argv[5]) if len(sys.argv) > 5 else 540
    spp = int(sys.argv[6]) if len(sys.argv) > 6 else (12 if mode in ("beauty", "char", "fx", "bg") else 1)
    pattern = os.environ.get("NAME", "{mode}_{f:04d}.png")
    bpy.ops.wm.open_mainfile(filepath=os.path.join(C.OUT, "finisher_previs.blend"))
    setup(mode, w, h, spp)
    os.makedirs(outdir, exist_ok=True)
    sc = bpy.context.scene
    t0 = time.time()
    for i, f in enumerate(frames):
        path = os.path.join(outdir, pattern.format(mode=mode, f=f, cut=C.cut_of(f)[0]))
        if os.path.exists(path) and os.environ.get("SKIP_EXISTING"):
            continue
        sc.frame_set(f)
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        if i % 10 == 0:
            print(f"[{mode}] {i + 1}/{len(frames)} f{f} {time.time() - t0:.0f}s", flush=True)
    print("RENDER DONE", mode, len(frames), f"{time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
