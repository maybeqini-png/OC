"""Colour-blocked pose guide for the S01 character (flat T04 colours, no umbrella, no street) + character mask.
python3 render_guide.py BLOCKOUT.blend OUT_DIR"""
import bpy, sys, os
blend, out = sys.argv[1], sys.argv[2]
bpy.ops.wm.open_mainfile(filepath=blend)
sc = bpy.context.scene; vl = bpy.context.view_layer
def lin(hexs):
    c = [int(hexs[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c) + (1.0,)
HAIR, SKIN, SHIRT, NAVY, DARK, CYAN, BEAD, SHOE = (lin(h) for h in ('C4C2DC', 'F8E6DC', 'FCEFE8', '4C5778', '2B2F36', '3ED0D8', 'EEF3F6', '805F55'))
rules = [(('hair_bob', 'sidelock', 'twin_tail', 'hair_loop'), HAIR), (('tail_beads',), BEAD), (('hair_flower',), CYAN),
         (('head', 'face', 'nose', 'neck', 'elbow', 'forearm', 'fist', 'finger', 'knuckle', 'palm', 'thumb', 'wrist', 'thigh', 'knee', 'shin'), SKIN),
         (('chest', 'abdomen', 'shoulder_ball', 'upper_arm'), SHIRT), (('pelvis', 'skirt'), NAVY), (('ear_cup', 'mic_boom'), DARK), (('mic',), CYAN), (('shoe',), SHOE)]
for o in bpy.data.collections['CHAR_whitemodel'].all_objects:
    for keys, col in rules:
        if any(o.name.startswith(k) for k in keys): o.color = col; break
for n in ('PROP_umbrella', 'HELPERS', 'SET_street', 'SET_greenery', 'SET_buildings'):
    lc = vl.layer_collection.children.get(n)
    if lc: lc.exclude = True
m = bpy.data.materials.new('flat'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
oi = nt.nodes.new('ShaderNodeObjectInfo'); em = nt.nodes.new('ShaderNodeEmission'); o = nt.nodes.new('ShaderNodeOutputMaterial')
nt.links.new(oi.outputs['Color'], em.inputs['Color']); nt.links.new(em.outputs[0], o.inputs['Surface']); vl.material_override = m
w = sc.world; w.node_tree.nodes['Background'].inputs['Color'].default_value = lin('00B140'); w.node_tree.nodes['Background'].inputs['Strength'].default_value = 1
for l in bpy.data.lights: l.energy = 0
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 16; sc.cycles.use_denoising = False
sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1920, 1080, 100
sc.camera = bpy.data.objects['CAM_S01']; sc.render.image_settings.file_format = 'PNG'
sc.render.filepath = os.path.join(out, 'guide_flat_S01.png'); bpy.ops.render.render(write_still=True)
# shaded white model of the character only (form reference)
vl.material_override = None
for l in bpy.data.lights: l.energy = 1.6
sc.render.filepath = os.path.join(out, 'guide_shaded_S01.png'); sc.cycles.samples = 32; sc.cycles.use_denoising = True
bpy.ops.render.render(write_still=True)
print('guides done')
