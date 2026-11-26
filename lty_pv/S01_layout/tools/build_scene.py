"""S01 rain street: white-model scene matched to the approved background plate.

Run:  python3 tools/build_scene.py  [--out 02_blockout/S01_rain_street.blend]
World frame (metres, Z up) comes from the plate camera solve (tools/plate_solve.py):
  origin = ground point under the plate camera, +X along the road (recedes to the right of the plate),
  +Y across the road (away from the plate camera). Road surface z = 0.
Every number below is either measured from the plate (see 01_plate_analysis/solve.json) or a stated
assumption (marked ASSUME).
"""
import bpy, bmesh, math, sys, json, os
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
P = json.load(open(os.path.join(ROOT, 'tools', 'params.json')))

# ---------------------------------------------------------------- helpers
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene; sc.unit_settings.system = 'METRIC'
    return sc

COLL = {}
def coll(name, parent=None):
    if name in COLL: return COLL[name]
    c = bpy.data.collections.new(name); (parent or bpy.context.scene.collection).children.link(c); COLL[name] = c; return c

MATS = {}
def mat(name, rgb, alpha=1.0, rough=0.8, emit=None):
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*rgb, 1); b.inputs['Roughness'].default_value = rough
    if alpha < 1: b.inputs['Alpha'].default_value = alpha
    m.diffuse_color = (*rgb, alpha); MATS[name] = m; return m

def link(obj, c, m=None, idx=0):
    for uc in obj.users_collection: uc.objects.unlink(obj)
    c.objects.link(obj)
    if m is not None and obj.type in ('MESH', 'CURVE'):
        obj.data.materials.clear(); obj.data.materials.append(m)
    obj.pass_index = idx
    return obj

def box(name, c, m, idx, xmin, xmax, ymin, ymax, zmin, zmax, bevel=0.0):
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    o.location = ((xmin + xmax) / 2, (ymin + ymax) / 2, (zmin + zmax) / 2)
    o.scale = (xmax - xmin, ymax - ymin, zmax - zmin)
    if bevel > 0:
        md = o.modifiers.new('bev', 'BEVEL'); md.width = bevel; md.segments = 2; md.affect = 'EDGES'
    return link(o, c, m, idx)

def ellipsoid(name, c, m, idx, loc, rad, rot=(0, 0, 0), seg=24, rings=12):
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1.0); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    o.location = loc; o.scale = rad; o.rotation_euler = Euler(rot)
    return link(o, c, m, idx)

def cylinder(name, c, m, idx, p0, p1, r, seg=16, cap=True):
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0; L = d.length
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=cap, segments=seg, radius1=r, radius2=r, depth=L); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    o.location = (p0 + p1) / 2; o.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
    return link(o, c, m, idx)

def tube(name, c, m, idx, pts, r, closed=False):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = 3
    sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts): sp.points[i].co = (*p, 1)
    sp.use_cyclic_u = closed; cu.use_fill_caps = True
    o = bpy.data.objects.new(name, cu); bpy.context.scene.collection.objects.link(o)
    return link(o, c, m, idx)

def mesh_from(name, c, m, idx, verts, faces, smooth=False):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    if smooth:
        for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    return link(o, c, m, idx)

# ---------------------------------------------------------------- scene
def build_street(sc):
    S = P['street']; C = coll('SET_street'); G = coll('SET_greenery'); B = coll('SET_buildings')
    m_road = mat('wm_road', (0.42, 0.43, 0.45), rough=0.35)        # darker so the plan reads; wet = lower roughness
    m_line = mat('wm_white_line', (0.92, 0.92, 0.92))
    m_pave = mat('wm_pavement', (0.62, 0.63, 0.64))
    m_wall = mat('wm_wall', (0.72, 0.72, 0.72))
    m_bld = mat('wm_building', (0.80, 0.80, 0.80))
    m_roof = mat('wm_roof', (0.55, 0.56, 0.58))
    m_win = mat('wm_window', (0.35, 0.37, 0.40), rough=0.2)
    m_green = mat('wm_foliage', (0.66, 0.68, 0.66))
    m_trunk = mat('wm_trunk', (0.50, 0.49, 0.48))
    X0, X1 = -40.0, 60.0
    y_lip, y_wl0, y_wl1 = S['near_curb_face_Y'], S['white_line_Y'][0], S['white_line_Y'][1]
    y_fc, y_wall = S['far_curb_face_Y'], S['wall_front_Y']
    hc = S['curb_h']
    # near pavement (camera side), raised by curb height ASSUME 5 cm
    box('near_pavement', C, m_pave, 3, X0, X1, -12.0, y_lip, -0.2, hc)
    box('near_curb_lip', C, m_pave, 3, X0, X1, y_lip - 0.12, y_lip, -0.2, hc + 0.008, bevel=0.01)
    # tile joints on the near pavement: 1.25 m slabs measured from the plate's joints (X=1.80, 3.05; Y=4.04)
    T = S['tile']; x = T['x0']
    while x > X0: x -= T['pitch']
    i = 0
    while x < X1:
        box(f'tile_jx_{i}', C, m_road, 3, x - 0.005, x + 0.005, -12.0, y_lip - 0.12, hc - 0.002, hc + 0.0005); x += T['pitch']; i += 1
    for j, y in enumerate(T['rows_Y']):
        box(f'tile_jy_{j}', C, m_road, 3, X0, X1, y - 0.005, y + 0.005, hc - 0.002, hc + 0.0005)
    # road
    box('road', C, m_road, 1, X0, X1, y_lip, y_fc, -0.3, 0.0)
    box('white_line', C, m_line, 2, X0, X1, y_wl0, y_wl1, 0.0, 0.002)
    # far curb + sidewalk
    box('far_sidewalk', C, m_pave, 3, X0, X1, y_fc, y_wall, -0.2, hc, bevel=0.01)
    # block wall + posts (posts measured from the plate; spacing irregular as painted)
    wh, ph = S['wall_h'], S['post_h']
    box('block_wall', C, m_wall, 4, X0 + 10, X1 - 10, y_wall, y_wall + 0.15, hc, hc + wh)
    for k in range(1, 3):  # course joints (3 courses + cap) for scale
        z = hc + k * (wh - 0.02) / 3
        box(f'wall_joint_{k}', C, m_road, 4, X0 + 10, X1 - 10, y_wall - 0.002, y_wall + 0.002, z - 0.005, z + 0.005)
    xs = S['post_X']
    ext = list(xs)
    while ext[-1] < X1 - 12: ext.append(ext[-1] + 2.4)
    while ext[0] > X0 + 12: ext.insert(0, ext[0] - 2.4)
    for i, x in enumerate(ext):
        box(f'wall_post_{i:02d}', C, m_wall, 5, x - 0.1, x + 0.1, y_wall - 0.05, y_wall + 0.17, hc, hc + ph, bevel=0.01)
    # utility pole (painted short pole with cross-arm)
    px, py = S['pole_XY']
    cylinder('pole', C, m_wall, 9, (px, py, hc), (px, py, hc + S['pole_h']), 0.09)
    box('pole_arm', C, m_wall, 9, px - 0.35, px + 0.35, py - 0.03, py + 0.03, hc + S['pole_h'] - 0.25, hc + S['pole_h'] - 0.2)
    # yard ground behind the wall
    box('yards', B, m_pave, 6, X0 + 10, X1 - 10, y_wall + 0.15, 40, -0.2, 0.08)
    # houses (facade planes from door / window / eave rows; see params.json)
    for h in P['houses']:
        x0, x1, y0, y1, z1 = h['x0'], h['x1'], h['y0'], h['y1'], h['eave_z']
        box(h['name'], B, m_bld, 6, x0, x1, y0, y1, 0.08, z1)
        # hip roof as a scaled pyramid frustum
        rz = h['ridge_z']; ov = 0.45
        v = [(x0 - ov, y0 - ov, z1), (x1 + ov, y0 - ov, z1), (x1 + ov, y1 + ov, z1), (x0 - ov, y1 + ov, z1),
             (x0 + (y1 - y0) / 2, (y0 + y1) / 2, rz), (x1 - (y1 - y0) / 2, (y0 + y1) / 2, rz)]
        f = [(0, 1, 5, 4), (1, 2, 5), (2, 3, 4, 5), (3, 0, 4)]
        mesh_from(h['name'] + '_roof', B, m_roof, 6, v, f)
        for w in h.get('windows', []):  # [x0,x1,z0,z1] on the front facade
            box(h['name'] + '_win', B, m_win, 6, w[0], w[1], y0 - 0.06, y0 + 0.02, w[2], w[3])
        if 'porch' in h:
            pp = h['porch']
            box(h['name'] + '_porch', B, m_bld, 6, pp[0], pp[1], pp[2], y0, 0.08, pp[3])
            box(h['name'] + '_porch_canopy', B, m_roof, 6, pp[0] - 0.25, pp[1] + 0.25, pp[2] - 0.5, y0, pp[3], pp[3] + 0.08)
            box(h['name'] + '_door', B, m_win, 6, pp[0] + 0.25, pp[1] - 0.25, pp[2] - 0.04, pp[2] + 0.02, 0.15, pp[3] - 0.15)
    # hedges behind the wall
    import random; rnd = random.Random(7)
    for hg in P['hedges']:
        x = hg[0]
        while x < hg[1]:
            r = rnd.uniform(0.45, 0.7)
            ellipsoid('hedge', G, m_green, 8, (x, rnd.uniform(12.8, 13.3), hg[2] - r * 0.6), (r, 0.45, r * 0.75), seg=16, rings=8)
            x += r * 1.1
    # trees: trunk + clustered canopy
    for t in P['trees']:
        tx, ty, tr, th = t['x'], t['y'], t['trunk_r'], t['trunk_top']
        cylinder(t['name'] + '_trunk', G, m_trunk, 7, (tx, ty, 0.0), (tx, ty, th), tr, seg=12)
        for b in t['branches']:
            cylinder(t['name'] + '_branch', G, m_trunk, 7, (tx, ty, th * 0.8), b, tr * 0.45, seg=8)
        for cl in t['canopy']:
            cx, cy, cz, cr = cl
            for k in range(6):
                a = rnd.uniform(0, 6.283); rr = cr * rnd.uniform(0.2, 0.55)
                ellipsoid(t['name'] + '_leaf', G, m_green, 7, (cx + rr * math.cos(a), cy + rnd.uniform(-cr, cr) * 0.4, cz + rr * math.sin(a) * 0.5),
                          (cr * rnd.uniform(0.45, 0.7),) * 2 + (cr * rnd.uniform(0.35, 0.5),), seg=16, rings=8)
    # foreground bush, bottom-left of the plate
    for b in P['fg_bush']:
        ellipsoid('fg_bush', G, m_green, 10, b[:3], (b[3], b[3], b[3] * 0.8), seg=16, rings=8)
    # far building beyond house B
    for fb in P['far_buildings']:
        box('far_building', B, m_bld, 6, *fb)

def build_world(sc):
    w = bpy.data.worlds.new('overcast'); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes['Background']; bg.inputs['Color'].default_value = (0.78, 0.81, 0.85, 1); bg.inputs['Strength'].default_value = 1.0
    # soft key from upper right/above (storyboard: cool diffuse sky light from upper right and above)
    L = P['light']
    sun = bpy.data.lights.new('sun_soft', 'SUN'); sun.energy = L['sun_energy']; sun.angle = math.radians(L['sun_angle_deg'])
    so = bpy.data.objects.new('sun_soft', sun); sc.collection.objects.link(so)
    so.rotation_euler = Euler((math.radians(L['sun_tilt_deg']), 0, math.radians(L['sun_azimuth_deg'])))
    link(so, coll('LIGHT'))

# ---------------------------------------------------------------- mannequin (white blockout, ADK-style ball-joint doll)
BONES = {  # name: (head, tail, parent)   rest pose, character local frame: front = -Y, her right = -X, feet at z=0
    'root': ((0, 0, 0), (0, 0.1, 0), None),
    'pelvis': ((0, 0, 0.80), (0, 0, 0.95), 'root'),
    'spine': ((0, 0, 0.95), (0, 0, 1.08), 'pelvis'),
    'chest': ((0, 0, 1.08), (0, 0, 1.25), 'spine'),
    'neck': ((0, 0.005, 1.25), (0, 0.005, 1.32), 'chest'),
    'head': ((0, 0.005, 1.32), (0, 0.005, 1.56), 'neck'),
}
for s, sx in (('L', 1), ('R', -1)):
    BONES.update({
        f'shoulder.{s}': ((sx * 0.02, 0.0, 1.225), (sx * 0.145, 0.01, 1.215), 'chest'),
        f'upper_arm.{s}': ((sx * 0.155, 0.01, 1.215), (sx * 0.185, 0.02, 0.955), f'shoulder.{s}'),
        f'forearm.{s}': ((sx * 0.185, 0.02, 0.955), (sx * 0.195, 0.0, 0.73), f'upper_arm.{s}'),
        f'hand.{s}': ((sx * 0.195, 0.0, 0.73), (sx * 0.198, -0.005, 0.63), f'forearm.{s}'),
        f'thigh.{s}': ((sx * 0.075, 0.0, 0.79), (sx * 0.072, -0.01, 0.44), 'pelvis'),
        f'shin.{s}': ((sx * 0.072, -0.01, 0.44), (sx * 0.07, 0.015, 0.075), f'thigh.{s}'),
        f'foot.{s}': ((sx * 0.07, 0.015, 0.075), (sx * 0.075, -0.13, 0.025), f'shin.{s}'),
    })

def build_mannequin(sc):
    M = P['character']; C = coll('CHAR_whitemodel')
    m_body = mat('wm_char_body', (0.93, 0.93, 0.92), rough=0.6)
    m_hair = mat('wm_char_hair', (0.86, 0.86, 0.88), rough=0.6)
    m_face = mat('wm_char_face', (0.95, 0.94, 0.93), rough=0.6)
    m_cloth = mat('wm_char_cloth', (0.90, 0.90, 0.90), rough=0.7)
    arm = bpy.data.armatures.new('LTY_rig'); ao = bpy.data.objects.new('LTY_rig', arm); C.objects.link(ao)
    bpy.context.view_layer.objects.active = ao; ao.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for n, (h, t, par) in BONES.items():
        b = arm.edit_bones.new(n); b.head = h; b.tail = t
        if par: b.parent = arm.edit_bones[par]; b.use_connect = False
    bpy.ops.object.mode_set(mode='OBJECT')
    parts = []
    def part(o, bone): parts.append((o, bone)); return o
    E = lambda n, loc, rad, idx=20, mm=m_body, rot=(0, 0, 0): ellipsoid(n, C, mm, idx, loc, rad, rot)
    # torso
    part(E('pelvis', (0, 0.005, 0.86), (0.135, 0.095, 0.105)), 'pelvis')
    part(E('abdomen', (0, 0.0, 1.0), (0.105, 0.08, 0.095)), 'spine')
    part(E('chest', (0, 0.0, 1.145), (0.13, 0.09, 0.12)), 'chest')
    part(cylinder('neck', C, m_body, 20, (0, 0.01, 1.235), (0, 0.01, 1.34), 0.038), 'neck')
    part(E('head', (0, 0.01, 1.44), (0.08, 0.098, 0.12)), 'head')
    part(E('face', (0, -0.062, 1.405), (0.062, 0.04, 0.078), 25, m_face), 'head')     # face zone (index 25) for clearance tests
    part(E('nose', (0, -0.1, 1.415), (0.008, 0.012, 0.016), 25, m_face), 'head')
    for s, sx in (('L', 1), ('R', -1)):
        part(E(f'shoulder_ball.{s}', (sx * 0.15, 0.01, 1.215), (0.045, 0.045, 0.045)), f'shoulder.{s}')
        part(cylinder(f'upper_arm.{s}', C, m_body, 20, (sx * 0.157, 0.012, 1.19), (sx * 0.184, 0.02, 0.975), 0.034), f'upper_arm.{s}')
        part(E(f'elbow.{s}', (sx * 0.185, 0.02, 0.955), (0.031, 0.031, 0.031)), f'forearm.{s}')
        part(cylinder(f'forearm.{s}', C, m_body, 20, (sx * 0.186, 0.018, 0.94), (sx * 0.195, 0.0, 0.745), 0.028), f'forearm.{s}')
        if s == 'L': part(E(f'fist.{s}', (sx * 0.197, -0.005, 0.69), (0.03, 0.038, 0.05)), f'hand.{s}')
        part(cylinder(f'thigh.{s}', C, m_body, 20, (sx * 0.075, 0.0, 0.79), (sx * 0.072, -0.01, 0.45), 0.06), f'thigh.{s}')
        part(E(f'knee.{s}', (sx * 0.072, -0.01, 0.44), (0.045, 0.045, 0.045)), f'shin.{s}')
        part(cylinder(f'shin.{s}', C, m_body, 20, (sx * 0.072, -0.008, 0.43), (sx * 0.07, 0.013, 0.09), 0.042), f'shin.{s}')
        part(E(f'shoe.{s}', (sx * 0.072, -0.045, 0.035), (0.045, 0.11, 0.035)), f'foot.{s}')
    # skirt (cone), from T04: waist 0.93 m, hem 0.62 m
    v = []; f = []; n = 32
    for k, (z, rx, ry) in enumerate(((0.935, 0.125, 0.095), (0.62, 0.20, 0.165))):
        for i in range(n):
            a = 2 * math.pi * i / n; v.append((rx * math.cos(a), ry * math.sin(a) + 0.005, z))
    f = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    sk = mesh_from('skirt', C, m_cloth, 24, v, f, smooth=True)
    sk.modifiers.new('solid', 'SOLIDIFY').thickness = 0.01
    part(sk, 'pelvis')
    # ---- hair (index 21), loops (22), headset (23)
    hb = bmesh.new(); bmesh.ops.create_uvsphere(hb, u_segments=32, v_segments=16, radius=1.0)
    for vv in hb.verts: vv.co = Vector((vv.co.x * 0.098, vv.co.y * 0.112 + 0.012, vv.co.z * 0.13 + 1.445))
    kill = [vv for vv in hb.verts if (vv.co.y < -0.035 and vv.co.z < 1.468) or vv.co.z < 1.30 - 0.0 or (vv.co.z < 1.33 and vv.co.y < 0.03)]
    bmesh.ops.delete(hb, geom=kill, context='VERTS')
    me = bpy.data.meshes.new('hair_bob'); hb.to_mesh(me); hb.free()
    for p in me.polygons: p.use_smooth = True
    hair = bpy.data.objects.new('hair_bob', me); sc.collection.objects.link(hair); link(hair, C, m_hair, 21)
    hair.modifiers.new('solid', 'SOLIDIFY').thickness = 0.012
    part(hair, 'head')
    # side locks framing the face
    for s, sx in (('L', 1), ('R', -1)):
        part(E(f'sidelock.{s}', (sx * 0.078, -0.035, 1.37), (0.022, 0.03, 0.075), 21, m_hair), 'head')
    # hair loops (eight-shaped "八字发环"), T04: span ~27 cm wide, ~9 cm above the crown
    for s, sx in (('L', 1), ('R', -1)):
        lb = bmesh.new(); bmesh.ops.create_circle(lb, cap_ends=False, segments=24, radius=1.0)
        pts = [Vector((vv.co.x, 0, vv.co.y)) for vv in lb.verts]; lb.free()
        pts = [Vector((p.x * 0.062, p.y, p.z * 0.04)) for p in pts]
        R = Matrix.Rotation(math.radians(-sx * 28), 3, 'Y') @ Matrix.Rotation(math.radians(15), 3, 'X')
        pts = [tuple(R @ p + Vector((sx * 0.072, 0.02, 1.625))) for p in pts]
        part(tube(f'hair_loop.{s}', C, m_hair, 22, pts, 0.014, closed=True), 'head')
    part(E('hair_flower', (0, 0.0, 1.585), (0.028, 0.022, 0.022), 22, m_hair), 'head')
    # twin tails: from behind the ears down to ~0.38 m (T04)
    for s, sx in (('L', 1), ('R', -1)):
        part(E(f'tail_beads.{s}', (sx * 0.088, 0.045, 1.33), (0.03, 0.03, 0.03), 21, m_hair), 'head')
        pts = [(sx * 0.092, 0.05, 1.31), (sx * 0.12, 0.07, 1.12), (sx * 0.15, 0.08, 0.92), (sx * 0.17, 0.075, 0.70), (sx * 0.18, 0.06, 0.50), (sx * 0.19, 0.05, 0.38)]
        tl = tube(f'twin_tail.{s}', C, m_hair, 21, pts, 0.03); tl.data.bevel_resolution = 4
        part(tl, 'head')
    # headset: ear cups, band, mic boom on her right side (T04 front view)
    for s, sx in (('L', 1), ('R', -1)):
        part(cylinder(f'ear_cup.{s}', C, m_body, 23, (sx * 0.083, 0.006, 1.425), (sx * 0.108, 0.006, 1.425), 0.036), 'head')
    part(cylinder('mic_boom', C, m_body, 23, (-0.095, -0.005, 1.405), (-0.035, -0.105, 1.36), 0.004, seg=8), 'head')
    part(E('mic', (-0.033, -0.108, 1.358), (0.008, 0.008, 0.008), 23), 'head')
    # bone-parent every part, keeping its rest-pose world placement
    bpy.context.view_layer.update()
    for o, bn in parts:
        mw = o.matrix_world.copy()
        o.parent = ao; o.parent_type = 'BONE'; o.parent_bone = bn
        pb = ao.pose.bones[bn]
        o.matrix_parent_inverse = (ao.matrix_world @ pb.matrix @ Matrix.Translation((0, pb.bone.length, 0))).inverted()
        o.matrix_world = mw
    return ao

# ---------------------------------------------------------------- umbrella (transparent vinyl, 8 ribs)
def build_umbrella(sc, name='UMB'):
    U = P['umbrella']; C = coll('PROP_umbrella')
    m_can = mat('wm_canopy_clear', (0.95, 0.97, 1.0), alpha=U['canopy_alpha'], rough=0.15)
    m_rib = mat('wm_rib', (0.55, 0.56, 0.58), rough=0.4)
    m_shaft = mat('wm_shaft', (0.62, 0.63, 0.65), rough=0.3)
    m_hdl = mat('wm_handle', (0.85, 0.86, 0.88), rough=0.3)
    R, D, L, nr = U['rib_radius'], U['canopy_depth'], U['grip_to_apex'], 8
    root = bpy.data.objects.new(name + '_root', None); C.objects.link(root); root.empty_display_size = 0.1
    def zc(r): return -D * (r / R) ** 1.7
    def redge(th):
        g = 2 * math.pi / nr; d = ((th % g) - g / 2)      # 0 at the gore centre, +-g/2 at a rib
        return R * math.cos(g / 2) / math.cos(d) - U['scallop'] * (1 - (abs(d) / (g / 2)) ** 2)
    NT, NR = 96, 18
    verts = [(0, 0, 0)]; faces = []
    for j in range(1, NR + 1):
        t = j / NR
        for i in range(NT):
            th = 2 * math.pi * i / NT; r = t * redge(th)
            verts.append((r * math.cos(th), r * math.sin(th), zc(r)))
    for i in range(NT): faces.append((0, 1 + i, 1 + (i + 1) % NT))
    for j in range(NR - 1):
        a, b = 1 + j * NT, 1 + (j + 1) * NT
        for i in range(NT): faces.append((a + i, a + (i + 1) % NT, b + (i + 1) % NT, b + i))
    can = mesh_from(name + '_canopy', C, m_can, 30, verts, faces, smooth=True)
    objs = [can]
    for k in range(nr):  # ribs
        th = 2 * math.pi * (k + 0.5) / nr
        pts = [(r * math.cos(th), r * math.sin(th), zc(r) - 0.004) for r in [R * i / 12 for i in range(13)]]
        objs.append(tube(f'{name}_rib{k}', C, m_rib, 31, pts, 0.0028))
        objs.append(ellipsoid(f'{name}_tip{k}', C, m_rib, 31, (R * math.cos(th), R * math.sin(th), zc(R) - 0.004), (0.006, 0.006, 0.009)))
        rs = 0.30  # stretcher from runner to rib
        objs.append(tube(f'{name}_stretcher{k}', C, m_rib, 31, [(0, 0, -U['runner_drop']), (rs * math.cos(th), rs * math.sin(th), zc(rs) - 0.006)], 0.0022))
    rim = [(redge(2 * math.pi * i / 192) * math.cos(2 * math.pi * i / 192), redge(2 * math.pi * i / 192) * math.sin(2 * math.pi * i / 192),
            zc(redge(2 * math.pi * i / 192))) for i in range(192)]
    objs.append(tube(name + '_rim', C, m_rib, 31, rim, 0.0022, closed=True))
    objs.append(cylinder(name + '_shaft', C, m_shaft, 32, (0, 0, 0.065), (0, 0, -L + 0.06), 0.0075))
    objs.append(cylinder(name + '_runner', C, m_shaft, 32, (0, 0, -U['runner_drop'] + 0.03), (0, 0, -U['runner_drop'] - 0.03), 0.012))
    objs.append(cylinder(name + '_ferrule', C, m_shaft, 32, (0, 0, 0.0), (0, 0, 0.075), 0.006))
    # J handle: straight grip (hand sits at z=-L) then the hook, opening toward local +X
    hk = [(0, 0, -L + 0.07), (0, 0, -L - 0.07)]
    for i in range(1, 13):
        a = math.pi * i / 12; hk.append((0.042 - 0.042 * math.cos(a), 0, -L - 0.07 - 0.042 * math.sin(a)))
    objs.append(tube(name + '_handle', C, m_hdl, 33, hk, 0.012))
    for o in objs: o.parent = root
    return root

def place_umbrella(root, grip, apex, roll_deg):
    grip, apex = Vector(grip), Vector(apex); ax = (apex - grip).normalized()
    q = ax.to_track_quat('Z', 'Y'); rot = q.to_matrix() @ Matrix.Rotation(math.radians(roll_deg), 3, 'Z')
    L = P['umbrella']['grip_to_apex']
    root.matrix_world = Matrix.Translation(grip + ax * L) @ rot.to_4x4()

# ---------------------------------------------------------------- posing
def char_frame():
    c = P['character']; yaw = math.radians(c['facing_yaw_deg'])
    return Vector(c['feet_XY'] + [0.0]), yaw

def to_world(local, origin, yaw):
    return origin + Matrix.Rotation(yaw, 3, 'Z') @ Vector(local)

def pose_character(ao, umb_root):
    c = P['character']; org, yaw = char_frame()
    ao.location = org; ao.rotation_euler = Euler((0, 0, yaw))
    pb = ao.pose.bones
    for b in pb: b.rotation_mode = 'XYZ'
    for bn, e in c['pose_euler_deg'].items():
        pb[bn].rotation_euler = Euler([math.radians(v) for v in e])
    # umbrella: grip + apex given in her local frame (front -Y, her right -X)
    g = to_world(c['grip_local'], org, yaw); a = to_world(c['apex_local'], org, yaw)
    place_umbrella(umb_root, g, a, c['umbrella_roll_deg'])
    # gripping right hand, built around the handle: wrist sits behind the shaft, fingers wrap the front, thumb on top
    bpy.context.view_layer.update()
    ax = (a - g).normalized()
    back = Matrix.Rotation(yaw, 3, 'Z') @ Vector((-0.30, 1.0, 0.0))           # her rear, slightly to her right
    e1 = (back - ax * back.dot(ax)).normalized()                                  # shaft -> wrist
    lat = Matrix.Rotation(yaw, 3, 'Z') @ Vector((-1.0, 0.0, 0.0))                # her right
    e2 = (lat - ax * lat.dot(ax) - e1 * lat.dot(e1)).normalized()
    m_hand = MATS['wm_char_body']; HC = coll('CHAR_whitemodel'); hand = []
    ring = lambda th, r, h: g + (e1 * math.cos(th) + e2 * math.sin(th)) * r + ax * h
    for k, (h, rr) in enumerate(((0.027, 0.0085), (0.009, 0.0088), (-0.009, 0.0084), (-0.026, 0.0074))):
        pts = [tuple(ring(math.radians(t), 0.025, h)) for t in range(75, 306, 15)]
        hand.append(tube(f'finger_R{k}', HC, m_hand, 26, pts, rr))
        hand.append(ellipsoid(f'knuckle_R{k}', HC, m_hand, 26, tuple(ring(math.radians(72), 0.027, h)), (0.011, 0.011, 0.011)))
    W = g + e1 * 0.072 + e2 * 0.012
    pc = g + e1 * 0.042 + e2 * 0.016
    pm = ellipsoid('palm_R', HC, m_hand, 26, tuple(pc), (0.045, 0.040, 0.016))
    pm.rotation_euler = Matrix((e1, ax, e2)).transposed().to_euler(); hand.append(pm)
    thumb = [g + e1 * 0.05 - e2 * 0.018 + ax * 0.012, ring(math.radians(-55), 0.032, 0.03), ring(math.radians(-110), 0.03, 0.034), ring(math.radians(-150), 0.027, 0.03)]
    hand.append(tube('thumb_R', HC, m_hand, 26, [tuple(t) for t in thumb], 0.0095))
    hand.append(ellipsoid('wrist_R', HC, m_hand, 26, tuple(W), (0.026, 0.026, 0.026)))
    # IK: wrist (not the grip) is the target, elbow pole out to her right/back
    tgt = bpy.data.objects.new('IK_grip_R', None); coll('CHAR_whitemodel').objects.link(tgt); tgt.location = W
    pole = bpy.data.objects.new('IK_pole_R', None); coll('CHAR_whitemodel').objects.link(pole); pole.location = to_world(c['elbow_pole_local'], org, yaw)
    ik = pb['forearm.R'].constraints.new('IK'); ik.target = tgt; ik.pole_target = pole; ik.chain_count = 2; ik.pole_angle = math.radians(c['pole_angle_deg'])
    # hand points along the shaft (fist around it)
    dt = pb['hand.R'].constraints.new('DAMPED_TRACK'); dt.target = umb_root; dt.track_axis = 'TRACK_NEGATIVE_Y'; dt.influence = 0.0
    return g, a

# ---------------------------------------------------------------- cameras
def add_cam(name, loc, rot_deg, lens, res, shift=(0, 0), sensor=36.0):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.sensor_width = sensor; cd.sensor_fit = 'HORIZONTAL'
    cd.shift_x, cd.shift_y = shift; cd.clip_start = 0.05; cd.clip_end = 400
    o = bpy.data.objects.new(name, cd); coll('CAMERAS').objects.link(o)
    o.location = loc; o.rotation_euler = Euler([math.radians(v) for v in rot_deg])
    o['res'] = list(res)
    return o

def look_cam(name, loc, target, lens, res, shift=(0, 0)):
    d = Vector(target) - Vector(loc); q = d.to_track_quat('-Z', 'Y')
    o = add_cam(name, loc, (0, 0, 0), lens, res, shift); o.rotation_euler = q.to_euler(); return o

def build_cameras(sc):
    pc = P['plate_camera']
    cam = add_cam('CAM_PLATE', (0, 0, pc['height']), (90 + pc['pitch_deg'], 0, -pc['yaw_deg']), pc['lens_mm'], (1536, 864), (0, pc['shift_y']))
    sc.camera = cam
    for k, v in P['shot_cameras'].items():
        add_cam(k, v['loc'], v['rot_deg'], v['lens_mm'], v['res'], tuple(v.get('shift', (0, 0))), v.get('sensor', 36.0))


# ---------------------------------------------------------------- helpers (only rendered in the layout views)
def build_helpers(sc):
    Hc = coll('HELPERS'); cols = {'CAM_PLATE': (0.15, 0.35, 0.95), 'CAM_S01': (1.0, 0.45, 0.05), 'CAM_S01_GEMINI_LITERAL': (0.9, 0.1, 0.1)}
    org, yaw = char_frame(); dist = {}
    for name, rgb in cols.items():
        cam = bpy.data.objects.get(name)
        if not cam: continue
        m = mat('hl_' + name, rgb, rough=1.0)
        d = (cam.location - Vector((org.x, org.y, 1.4))).length
        cd = cam.data; w = cd.sensor_width; res = cam.get('res', [1920, 1080]); hgt = w * res[1] / res[0]
        corners = []
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            x = (sx * w / 2 + cd.shift_x * w) / cd.lens * d; y = (sy * hgt / 2 + cd.shift_y * w) / cd.lens * d
            corners.append(cam.matrix_world @ Vector((x, y, -d)))
        for c in corners: tube('frustum_' + name, Hc, m, 90, [tuple(cam.location), tuple(c)], 0.012)
        tube('frustum_rect_' + name, Hc, m, 90, [tuple(c) for c in corners], 0.012, closed=True)
        box('cam_body_' + name, Hc, m, 90, cam.location.x - 0.12, cam.location.x + 0.12, cam.location.y - 0.12, cam.location.y + 0.12, cam.location.z - 0.1, cam.location.z + 0.1)
        cylinder('cam_stand_' + name, Hc, m, 90, (cam.location.x, cam.location.y, 0.0), (cam.location.x, cam.location.y, cam.location.z - 0.1), 0.015)
    # body facing (cyan) and gaze (yellow) arrows on the ground / at eye height
    m1 = mat('hl_facing', (0.1, 0.8, 0.9), rough=1.0); m2 = mat('hl_gaze', (0.95, 0.8, 0.1), rough=1.0)
    f = Matrix.Rotation(yaw, 3, 'Z') @ Vector((0, -1, 0))
    tube('arrow_body_facing', Hc, m1, 91, [tuple(org + Vector((0, 0, 0.02))), tuple(org + f * 1.2 + Vector((0, 0, 0.02)))], 0.02)
    hy = yaw + math.radians(sum(P['character']['pose_euler_deg'][b][1] for b in ('spine', 'chest', 'neck', 'head')))
    g = Matrix.Rotation(hy, 3, 'Z') @ Vector((0, -1, 0)); e = org + Vector((0, 0, 1.39))
    tube('arrow_gaze', Hc, m2, 91, [tuple(e), tuple(e + g * 2.5 + Vector((0, 0, 0.2)))], 0.015)
    # road-direction guide through her feet (parallel to the white line -> same vanishing point)
    tube('guide_road_dir', Hc, m1, 91, [(org.x - 3, org.y, 0.01), (org.x + 6, org.y, 0.01)], 0.008)
    lc = bpy.context.view_layer.layer_collection.children.get('HELPERS')
    if lc: lc.exclude = True
    # layout cameras
    add_cam('CAM_THIRD', (-2.6, 1.2, 3.6), (0, 0, 0), 24, (1920, 1080))
    t = bpy.data.objects['CAM_THIRD']; t.rotation_euler = (Vector((1.9, 5.4, 0.9)) - t.location).to_track_quat('-Z', 'Y').to_euler()
    # pose working view: her right-front, chest height, sees shoulder/elbow/wrist/fingers/handle/shaft together
    fx_, fy_ = P['character']['feet_XY']
    pw = add_cam('CAM_POSE_WORK', (fx_ - 1.25, fy_ - 1.35, 1.25), (0, 0, 0), 40, (1600, 1600))
    pw.rotation_euler = (Vector((fx_ - 0.12, fy_ - 0.05, 1.22)) - pw.location).to_track_quat('-Z', 'Y').to_euler()
    top = add_cam('CAM_TOP', (2.6, 6.2, 30.0), (0, 0, 0), 50, (1600, 1400)); top.data.type = 'ORTHO'; top.data.ortho_scale = 16.0

def main():
    out = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else os.path.join(ROOT, '02_blockout', 'S01_rain_street.blend')
    sc = reset()
    build_world(sc); build_street(sc)
    ao = build_mannequin(sc); umb = build_umbrella(sc)
    g, a = pose_character(ao, umb)
    build_cameras(sc)
    bpy.context.view_layer.update()
    build_helpers(sc)
    sc.render.engine = 'CYCLES'
    bpy.ops.wm.save_as_mainfile(filepath=out)
    print('saved', out, 'grip', tuple(round(v, 3) for v in g), 'apex', tuple(round(v, 3) for v in a))

if __name__ == '__main__':
    main()
