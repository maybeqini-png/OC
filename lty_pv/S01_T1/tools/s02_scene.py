"""S02 grey model for the T1 cut test: a simple ginkgo street (ground, trunks, canopies, a wall), the SAME camera as S01
(CAM_PLATE: 1.05 m, 37.5 mm, yaw 26.34 deg) and Luo Tianyi at the SAME world spot in pose B without the umbrella, so screen
position, head size and eyeline match across the cut. Warm low sun from screen upper right.
python3 s02_scene.py OUTDIR [--samples 32]
Writes OUTDIR/s02.blend, s02_beauty.png (full frame), char.exr (her only: Combined, IndexOB, Depth).
"""
import sys, os, json, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
outd = os.path.abspath(sys.argv[1]); smp = int(sys.argv[sys.argv.index('--samples') + 1]) if '--samples' in sys.argv else 32
_a = sys.argv; sys.argv = sys.argv[:1]
import t1_scene as T
sys.argv = _a
import bpy
from mathutils import Vector
BS = T.BS; P = T.P
os.makedirs(outd, exist_ok=True)
states = json.load(open(os.path.join(HERE, 'states.json')))['states']
st = dict(states['B']); st['s02'] = True; st['umbrella'] = False
sc = BS.reset(); BS.COLL.clear(); BS.MATS.clear(); T.TM.clear()
w = bpy.data.worlds.new('s02_sky'); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes['Background']; bg.inputs['Color'].default_value = (0.62, 0.66, 0.72, 1); bg.inputs['Strength'].default_value = 0.8
sun = bpy.data.lights.new('sun_warm', 'SUN'); sun.energy = 3.2; sun.angle = math.radians(3); sun.color = (1.0, 0.80, 0.55)
so = bpy.data.objects.new('sun_warm', sun); sc.collection.objects.link(so)
d = Vector((-0.75, 0.35, -0.45)).normalized(); so.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
G = BS.coll('SET_s02')
grey = lambda n, v: BS.mat(n, (v, v, v), rough=0.9)
BS.box('ground', G, grey('g_ground', 0.42), 1, -40, 60, -10, 60, -0.05, 0.0)
BS.box('kerb', G, grey('g_kerb', 0.55), 2, -40, 60, 10.6, 11.2, 0.0, 0.12)
BS.box('wall', G, grey('g_wall', 0.70), 3, -40, 60, 13.0, 13.4, 0.0, 1.5)
leafc = BS.mat('g_canopy', (0.78, 0.74, 0.55), rough=0.9)   # grey model with a ginkgo hint so the season reads
for i, x in enumerate(range(-14, 40, 5)):
    BS.cylinder(f'trunk{i}', G, grey('g_trunk', 0.38), 4, (x, 11.9, 0), (x + 0.1, 11.9, 3.6), 0.2)
    BS.ellipsoid(f'crown{i}a', G, leafc, 5, (x, 11.9, 4.6), (1.7, 1.7, 1.9))
    BS.ellipsoid(f'crown{i}b', G, leafc, 5, (x + 0.8, 11.5, 3.7), (1.1, 1.1, 1.0))
BS.box('far_block', G, grey('g_far', 0.80), 6, -40, 60, 26, 30, 0, 7)
ao = BS.build_mannequin(sc); umb = BS.build_umbrella(sc)
C = BS.coll('CHAR_whitemodel'); T.colour_mannequin(); T.add_costume(ao, C); T.add_eyes(ao, C, st)
T.fix_fists(ao, st); T.pose(ao, umb, st)
for o in BS.COLL['PROP_umbrella'].objects: o.hide_render = True
BS.build_cameras(sc); sc.camera = bpy.data.objects['CAM_PLATE']
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(outd, 's02.blend'))
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1536, 864, 100
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = smp; sc.cycles.use_denoising = True
sc.view_settings.view_transform = 'Standard'; sc.render.film_transparent = False
ims = sc.render.image_settings; ims.file_format = 'PNG'; ims.color_mode = 'RGB'
sc.render.filepath = os.path.join(outd, 's02_beauty.png'); bpy.ops.render.render(write_still=True)
# her alone (same flat T04 look as S01, for the cut overlay and the warm grade in the compositor)
vl = bpy.context.view_layer
for o in G.all_objects: o.hide_render = True
sc.render.film_transparent = True; sc.cycles.samples = 16; sc.cycles.use_denoising = False
vl.use_pass_object_index = True; vl.use_pass_z = True
ims.media_type = 'MULTI_LAYER_IMAGE'; ims.file_format = 'OPEN_EXR_MULTILAYER'; ims.color_depth = '32'
sc.render.filepath = os.path.join(outd, 'char.exr'); bpy.ops.render.render(write_still=True)
print('s02 done', outd)
