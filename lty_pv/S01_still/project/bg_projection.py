"""S01 background = the approved empty rain-street plate re-photographed through the 3D blockout.
The plate is projected from its own solved camera (CAM_PLATE) onto the street geometry (and onto the sky by ray
direction) and rendered from CAM_S01. The approved image file is only read, never modified.

python3 bg_projection.py BLOCKOUT.blend PLATE.png OUT_DIR [--fstop F]
writes OUT_DIR/S01_still_scene.blend, OUT_DIR/plate_reprojection_check.png, OUT_DIR/S01_bg_projected.png
"""
import bpy, sys, os, math
blend, plate, out = sys.argv[1], sys.argv[2], sys.argv[3]
fstop = float(sys.argv[sys.argv.index('--fstop') + 1]) if '--fstop' in sys.argv else 0
bpy.ops.wm.open_mainfile(filepath=blend)
sc = bpy.context.scene; vl = bpy.context.view_layer
pc = bpy.data.objects['CAM_PLATE']; lens, sw = pc.data.lens, pc.data.sensor_width
W, H = 1536, 864; sh = sw * H / W; shift = pc.data.shift_y
img = bpy.data.images.load(plate); img.colorspace_settings.name = 'sRGB'

def uv_nodes(nt, vec_socket):
    """camera-space vector -> plate UV (pinhole, horizontal sensor fit, vertical shift)."""
    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(vec_socket, sep.inputs[0])
    nz = nt.nodes.new('ShaderNodeMath'); nz.operation = 'MULTIPLY'; nz.inputs[1].default_value = -1.0; nt.links.new(sep.outputs[2], nz.inputs[0])
    def lin(src, scale, offset):
        d = nt.nodes.new('ShaderNodeMath'); d.operation = 'DIVIDE'; nt.links.new(src, d.inputs[0]); nt.links.new(nz.outputs[0], d.inputs[1])
        m = nt.nodes.new('ShaderNodeMath'); m.operation = 'MULTIPLY_ADD'; nt.links.new(d.outputs[0], m.inputs[0])
        m.inputs[1].default_value = scale; m.inputs[2].default_value = offset; return m.outputs[0]
    u = lin(sep.outputs[0], lens / sw, 0.5)
    v = lin(sep.outputs[1], lens / sh, 0.5 - shift * sw / sh)
    cmb = nt.nodes.new('ShaderNodeCombineXYZ'); nt.links.new(u, cmb.inputs[0]); nt.links.new(v, cmb.inputs[1])
    tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = img; tex.interpolation = 'Cubic'; tex.extension = 'EXTEND'
    nt.links.new(cmb.outputs[0], tex.inputs['Vector']); return tex.outputs['Color']

# surfaces: object-space coordinates of CAM_PLATE == camera space
m = bpy.data.materials.new('proj_plate'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
tc = nt.nodes.new('ShaderNodeTexCoord'); tc.object = pc
em = nt.nodes.new('ShaderNodeEmission'); o = nt.nodes.new('ShaderNodeOutputMaterial')
nt.links.new(uv_nodes(nt, tc.outputs['Object']), em.inputs['Color']); nt.links.new(em.outputs[0], o.inputs['Surface'])
# --- multi-plane cards instead of the detailed blockout (no silhouette smears; standard anime camera-map practice)
def card(name, y, x0, x1, z0, z1, tex_path, alpha):
    me = bpy.data.meshes.new(name); me.from_pydata([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new(name, me); cc = bpy.data.collections.get('PROJ_cards') or bpy.data.collections.new('PROJ_cards')
    if cc.name not in sc.collection.children: sc.collection.children.link(cc)
    cc.objects.link(ob)
    mm = bpy.data.materials.new(name + '_mat'); mm.use_nodes = True; t = mm.node_tree; t.nodes.clear()
    tc2 = t.nodes.new('ShaderNodeTexCoord'); tc2.object = pc
    global img
    keep = img; img = bpy.data.images.load(tex_path); img.colorspace_settings.name = 'sRGB'; img.alpha_mode = 'STRAIGHT'
    col = uv_nodes(t, tc2.outputs['Object']); texnode = col.node; img = keep
    e = t.nodes.new('ShaderNodeEmission'); t.links.new(col, e.inputs['Color'])
    out_ = t.nodes.new('ShaderNodeOutputMaterial')
    if alpha:
        tr = t.nodes.new('ShaderNodeBsdfTransparent'); mx = t.nodes.new('ShaderNodeMixShader')
        t.links.new(texnode.outputs['Alpha'], mx.inputs[0]); t.links.new(tr.outputs[0], mx.inputs[1]); t.links.new(e.outputs[0], mx.inputs[2])
        t.links.new(mx.outputs[0], out_.inputs['Surface'])
    else:
        t.links.new(e.outputs[0], out_.inputs['Surface'])
    me.materials.append(mm); return ob
d = os.path.dirname(plate)
card('card_facade', 18.5, -30, 45, -1.0, 16, os.path.join(d, 'card_facade.png'), False)
card('card_hedge_wall', 12.6, -30, 45, -1.0, 3.0, os.path.join(d, 'card_hedge_wall.png'), True)
for n in ('SET_street', 'SET_greenery', 'SET_buildings'):
    lc = vl.layer_collection.children.get(n)
    if lc: lc.exclude = True
# sky: ray direction rotated into CAM_PLATE space
w = sc.world; wt = w.node_tree; wt.nodes.clear()
tcw = wt.nodes.new('ShaderNodeTexCoord'); rot = wt.nodes.new('ShaderNodeVectorRotate'); rot.rotation_type = 'EULER_XYZ'; rot.invert = True
rot.inputs['Rotation'].default_value = pc.rotation_euler; wt.links.new(tcw.outputs['Generated'], rot.inputs['Vector'])
bg = wt.nodes.new('ShaderNodeBackground'); wo = wt.nodes.new('ShaderNodeOutputWorld')
wt.links.new(uv_nodes(wt, rot.outputs['Vector']), bg.inputs['Color']); wt.links.new(bg.outputs[0], wo.inputs['Surface'])
for l in bpy.data.lights: l.energy = 0
for n in ('CHAR_whitemodel', 'PROP_umbrella', 'HELPERS'):
    lc = vl.layer_collection.children.get(n)
    if lc: lc.exclude = True
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 16; sc.cycles.use_denoising = False
sc.cycles.max_bounces = 0; sc.cycles.transparent_max_bounces = 8; sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'; sc.render.film_transparent = False
def render(cam, path, res):
    sc.camera = bpy.data.objects[cam]; sc.render.resolution_x, sc.render.resolution_y = res; sc.render.resolution_percentage = 100
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)
render('CAM_PLATE', os.path.join(out, 'plate_reprojection_check.png'), (1536, 864))
s01 = bpy.data.objects['CAM_S01']
if fstop > 0:
    s01.data.dof.use_dof = True; s01.data.dof.aperture_fstop = fstop; s01.data.dof.aperture_blades = 0
    head = bpy.data.objects['head'].matrix_world.translation
    s01.data.dof.focus_distance = (head - s01.matrix_world.translation).length
    sc.cycles.samples = 64
render('CAM_S01', os.path.join(out, 'S01_bg_projected.png'), (1920, 1080))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, 'S01_still_scene.blend'))
bpy.ops.file.make_paths_relative(); bpy.ops.wm.save_mainfile()   # textures as //relative paths so the blend opens in any clone
print('projection done', fstop)
