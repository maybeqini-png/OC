"""Render the T1 layers of one state blend from the plate camera (1536x864, R01's native size).
python3 t1_render.py STATE.blend OUTDIR [--samples 16] [--cam CAM_PLATE]
Writes (all RGBA, straight colour, film transparent, cropped render border, full-size frame):
  char.exr     her + shaft + J handle (multilayer: Combined, IndexOB, Depth)          -> layer 6/7
  ub.png       back half of the canopy, ribs, drops; her as holdout                  -> layer 2
  uf.png       front half; her as holdout                                            -> layer 8
  mirror.png   everything above, seen in the road (mirror camera z -> -z, image flipped back) -> layer 4
  shadow.png   overcast sky occlusion caught on the road plane (alpha = darkening)   -> layer 5
"""
import sys, os, math
_a = sys.argv; sys.argv = sys.argv[:1]
import bpy
sys.argv = _a
blend, outd = sys.argv[1], sys.argv[2]
opt = lambda k, d=None: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
os.makedirs(outd, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=blend)
sc = bpy.context.scene; vl = bpy.context.view_layer
cam = bpy.data.objects[opt('--cam', 'CAM_PLATE')]; sc.camera = cam
W, H = 1536, 864
sc.render.resolution_x, sc.render.resolution_y = W, H
# full R01 grid; tried 50/40/35% renders to match R01's softness: binary lines turned into stair-steps when upscaled (rejected)
sc.render.resolution_percentage = int(opt('--pct', 100))
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = int(opt('--samples', 16)); sc.cycles.use_denoising = False
sc.cycles.use_adaptive_sampling = False
sc.render.film_transparent = True; sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'
sc.render.dither_intensity = 0.0; sc.cycles.transparent_max_bounces = 32; sc.cycles.max_bounces = 4
sc.render.use_border = True; sc.render.use_crop_to_border = False
def border(x0, x1, y0, y1):  # pixel box, y from the top
    sc.render.border_min_x, sc.render.border_max_x = x0 / W, x1 / W
    sc.render.border_min_y, sc.render.border_max_y = 1 - y1 / H, 1 - y0 / H

CHAR = [o for o in bpy.data.collections['CHAR_whitemodel'].all_objects if o.type in ('MESH', 'CURVE')]
UMB = [o for o in bpy.data.collections['PROP_umbrella'].all_objects if o.type in ('MESH', 'CURVE')]
STICK = [o for o in UMB if o.name.startswith(('UMB_shaft', 'UMB_handle'))]
UB = [o for o in UMB if o.name == 'U_BACK']; UF = [o for o in UMB if o.name == 'U_FRONT']
for n in ('SET_street', 'SET_greenery', 'SET_buildings', 'HELPERS'):
    lc = vl.layer_collection.children.get(n)
    if lc: lc.exclude = True
for l in bpy.data.lights: l.energy = 0.0           # overcast: no sun anywhere in T1 (no hard cast shadows)
def show(objs, holdout=()):
    for o in CHAR + UMB:
        o.hide_render = o not in objs and o not in holdout
        o.is_holdout = o in holdout
        o.visible_camera = True
def go(path, fmt='PNG'):
    ims = sc.render.image_settings
    if fmt == 'OPEN_EXR_MULTILAYER':
        ims.media_type = 'MULTI_LAYER_IMAGE'; ims.file_format = 'OPEN_EXR_MULTILAYER'; ims.color_depth = '32'
    else: ims.media_type = 'IMAGE'; ims.file_format = fmt
    if fmt == 'PNG': ims.color_mode = 'RGBA'; ims.color_depth = '16'
    sc.render.filepath = path; bpy.ops.render.render(write_still=True); print('wrote', path)

# her + shaft + handle with ID and depth
border(120, 640, 180, 760)
vl.use_pass_object_index = True; vl.use_pass_z = True
show(CHAR + STICK); go(os.path.join(outd, 'char.exr'), 'OPEN_EXR_MULTILAYER')
vl.use_pass_object_index = False; vl.use_pass_z = False
if UB:
    show(UB, CHAR + STICK); go(os.path.join(outd, 'ub.png'))
    show(UF, CHAR + STICK); go(os.path.join(outd, 'uf.png'))
# reflection: same orientation, camera mirrored below the road, shift mirrored; the PNG is flipped back in the compositor
z0, sy = cam.location.z, cam.data.shift_y
cam.location.z = -z0; cam.data.shift_y = -sy
border(120, 640, 0, 300)
show(CHAR + STICK + UB + UF); go(os.path.join(outd, 'mirror_raw.png'))
cam.location.z = z0; cam.data.shift_y = sy
# contact / sky-occlusion shadow on a catcher plane (her and the umbrella invisible to camera but occluding the sky)
bpy.ops.mesh.primitive_plane_add(size=12, location=(1.5, 7.9, 0.0)); pl = bpy.context.active_object; pl.is_shadow_catcher = True
pl.hide_render = False
for o in CHAR + UMB:
    o.is_holdout = False; o.hide_render = not (o in CHAR or o in STICK or o in UB or o in UF); o.visible_camera = False
w = sc.world.node_tree.nodes['Background']; w.inputs['Strength'].default_value = 1.0
sc.cycles.samples = int(opt('--shadow-samples', 64)); sc.cycles.use_denoising = True
border(120, 640, 560, 760)
go(os.path.join(outd, 'shadow.png'))
