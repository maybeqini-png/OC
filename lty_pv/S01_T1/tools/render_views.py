"""Top and third-person views of a T1 state blend (layout check). python3 render_views.py STATE.blend OUT_PREFIX"""
import sys
_a = sys.argv; sys.argv = sys.argv[:1]
import bpy
from mathutils import Vector
sys.argv = _a
bpy.ops.wm.open_mainfile(filepath=sys.argv[1]); sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 16; sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 960, 720; sc.view_settings.view_transform = 'Standard'
sc.render.image_settings.file_format = 'PNG'; sc.render.film_transparent = False
def cam(name, loc, tgt, lens=35, ortho=None):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.clip_start = 0.05; cd.clip_end = 300
    if ortho: cd.type = 'ORTHO'; cd.ortho_scale = ortho
    o = bpy.data.objects.new(name, cd); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
for name, loc, tgt, kw in (('top', (1.6, 7.8, 12.0), (1.6, 7.8, 0.0), dict(ortho=2.6)),
                           ('third', (-0.6, 5.2, 2.6), (1.6, 7.8, 1.2), dict(lens=35)),
                           ('side', (4.4, 7.8, 1.5), (1.6, 7.8, 1.45), dict(lens=50))):
    sc.camera = cam('CAM_' + name, loc, tgt, **kw); sc.render.filepath = f'{sys.argv[2]}_{name}.png'
    bpy.ops.render.render(write_still=True); print('wrote', sc.render.filepath)
