"""Render one camera of the S01 blockout.
python3 tools/render_view.py BLEND CAMERA OUT.png [--samples N] [--scale 0.5] [--mode beauty|id|depth]
                             [--hide COLL,COLL] [--show COLL,COLL] [--opaque]
beauty : white-model look (Cycles, overcast world + soft sun, denoised)
id     : flat emission = object pass_index/255 in R (exact, 1 sample, box filter) for masks/occlusion tests
depth  : emission = distance to camera / 100 in R (for depth-of-field / generation guides)
--opaque makes the clear umbrella canopy opaque (used by occlusion tests).
"""
import bpy, sys, os
a = sys.argv
blend, cam, out = a[1], a[2], a[3]
opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
bpy.ops.wm.open_mainfile(filepath=blend)
sc = bpy.context.scene; vl = bpy.context.view_layer
sc.camera = bpy.data.objects[cam]
res = sc.camera.get('res', [1920, 1080]); scale = float(opt('--scale', 1.0))
sc.render.resolution_x, sc.render.resolution_y = int(res[0]), int(res[1]); sc.render.resolution_percentage = int(scale * 100)
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'
sc.render.image_settings.file_format = 'PNG'; sc.render.film_transparent = False
mode = opt('--mode', 'beauty')
def set_excl(names, val):
    for n in names:
        lc = vl.layer_collection.children.get(n)
        if lc: lc.exclude = val
set_excl([s for s in opt('--hide', '').split(',') if s], True)
set_excl(['HELPERS'], '--show' not in a or 'HELPERS' not in opt('--show', ''))
if '--opaque' in a:
    m = bpy.data.materials.get('wm_canopy_clear')
    if m: m.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value = 1.0
if mode == 'beauty':
    sc.cycles.samples = int(opt('--samples', 48)); sc.cycles.use_denoising = True
    sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'
    sc.cycles.max_bounces = 6; sc.cycles.transparent_max_bounces = 16
else:
    sc.cycles.samples = 1; sc.cycles.use_denoising = False; sc.cycles.filter_width = 0.01
    sc.view_settings.view_transform = 'Standard'; sc.render.dither_intensity = 0
    sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.0
    m = bpy.data.materials.new('override'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    o = nt.nodes.new('ShaderNodeOutputMaterial'); em = nt.nodes.new('ShaderNodeEmission'); cmb = nt.nodes.new('ShaderNodeCombineXYZ')
    if mode == 'id':
        oi = nt.nodes.new('ShaderNodeObjectInfo'); dv = nt.nodes.new('ShaderNodeMath'); dv.operation = 'DIVIDE'; dv.inputs[1].default_value = 255.0
        nt.links.new(oi.outputs['Object Index'], dv.inputs[0]); nt.links.new(dv.outputs[0], cmb.inputs[0])
    elif mode == 'normal':
        gm = nt.nodes.new('ShaderNodeNewGeometry'); vm = nt.nodes.new('ShaderNodeVectorMath'); vm.operation = 'MULTIPLY_ADD'
        vm.inputs[1].default_value = (0.5, 0.5, 0.5); vm.inputs[2].default_value = (0.5, 0.5, 0.5)
        nt.links.new(gm.outputs['Normal'], vm.inputs[0]); nt.links.remove(nt.links[0]) if False else None
        nt.links.new(vm.outputs[0], em.inputs['Color']); cmb = None
    else:
        cd = nt.nodes.new('ShaderNodeCameraData'); dv = nt.nodes.new('ShaderNodeMath'); dv.operation = 'DIVIDE'; dv.inputs[1].default_value = 100.0
        nt.links.new(cd.outputs['View Distance'], dv.inputs[0]); nt.links.new(dv.outputs[0], cmb.inputs[0])
    if cmb is not None and mode != 'normal': nt.links.new(cmb.outputs[0], em.inputs['Color'])
    nt.links.new(em.outputs[0], o.inputs['Surface'])
    vl.material_override = m
    sc.view_settings.view_transform = 'Raw' if 'Raw' in [i.identifier for i in sc.view_settings.bl_rna.properties['view_transform'].enum_items] else 'Standard'
    sc.render.image_settings.color_depth = '16'
    for l in bpy.data.lights: l.energy = 0
sc.render.filepath = out
bpy.ops.render.render(write_still=True)
print('rendered', cam, mode, out)
