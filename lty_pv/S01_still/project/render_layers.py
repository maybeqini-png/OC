"""Umbrella + mannequin passes for the S01 composite (rendered at 2x for clean anti-aliased line masks).
python3 render_layers.py BLOCKOUT.blend OUT_DIR"""
import bpy, sys, os
blend, out = sys.argv[1], sys.argv[2]
bpy.ops.wm.open_mainfile(filepath=blend)
sc = bpy.context.scene; vl = bpy.context.view_layer
sc.camera = bpy.data.objects['CAM_S01']
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 3840, 2160, 100
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 1; sc.cycles.use_denoising = False; sc.cycles.filter_width = 0.01
sc.view_settings.view_transform = 'Standard'; sc.render.dither_intensity = 0
sc.render.image_settings.file_format = 'OPEN_EXR'; sc.render.image_settings.color_depth = '32'
sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.0
for l in bpy.data.lights: l.energy = 0
def excl(names, v):
    for n in names:
        lc = vl.layer_collection.children.get(n)
        if lc: lc.exclude = v
def override(kind):
    m = bpy.data.materials.new('ov_' + kind); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    o = nt.nodes.new('ShaderNodeOutputMaterial'); em = nt.nodes.new('ShaderNodeEmission'); cmb = nt.nodes.new('ShaderNodeCombineXYZ')
    if kind == 'id':
        oi = nt.nodes.new('ShaderNodeObjectInfo'); nt.links.new(oi.outputs['Object Index'], cmb.inputs[0])
    elif kind == 'depth':
        cd = nt.nodes.new('ShaderNodeCameraData'); nt.links.new(cd.outputs['View Distance'], cmb.inputs[0])
    else:  # normal (camera space) for canopy shading
        g = nt.nodes.new('ShaderNodeNewGeometry'); vt = nt.nodes.new('ShaderNodeVectorTransform'); vt.vector_type = 'NORMAL'; vt.convert_from = 'WORLD'; vt.convert_to = 'CAMERA'
        nt.links.new(g.outputs['Normal'], vt.inputs[0]); nt.links.new(vt.outputs[0], em.inputs['Color']); cmb = None
    if cmb is not None: nt.links.new(cmb.outputs[0], em.inputs['Color'])
    nt.links.new(em.outputs[0], o.inputs['Surface']); vl.material_override = m
def render(name):
    sc.render.filepath = os.path.join(out, name); bpy.ops.render.render(write_still=True)
excl(['HELPERS', 'SET_street', 'SET_greenery', 'SET_buildings', 'CHAR_whitemodel'], True)
override('id'); render('umb_id.exr'); override('depth'); render('umb_depth.exr'); override('normal'); render('umb_normal.exr')
excl(['CHAR_whitemodel'], False); excl(['PROP_umbrella'], True)
override('id'); render('char_id.exr'); override('depth'); render('char_depth.exr')
print('layers done')
