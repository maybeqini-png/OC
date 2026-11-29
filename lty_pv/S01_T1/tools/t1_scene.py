"""S01 T1: build one acting state of the S01 white-model on top of the 11-26 blockout (S01_layout/tools/build_scene.py).

python3 t1_scene.py STATE_JSON OUT.blend [--points OUT.json]
STATE_JSON keys (all optional): hand 'R'|'L', grip_local, apex_local, roll_deg, tilt_deg (umbrella back-tilt about the grip),
head_pitch_add_deg (negative = chin up), eyes 'open'|'half'|'closed', umbrella true|false, s02 true (no umbrella, relaxed arms).
Adds: T04 flat colours (soft overcast two-tone), texture-style eyes that can blink, tie and collar, no waist diamond mark
(owner: the mark does not exist), canopy split into back/front halves about the shaft (plane normal = plate view direction),
water drops on the canopy.
"""
import sys, os, json, math, random
HERE = os.path.dirname(os.path.abspath(__file__))
LAY = os.path.join(HERE, '..', '..', 'S01_layout')
sys.path.insert(0, os.path.join(LAY, 'tools'))
_argv = sys.argv; sys.argv = [sys.argv[0]]
import bpy, bmesh
from mathutils import Vector, Matrix, Euler
import build_scene as BS
sys.argv = _argv
P = BS.P

T04 = {  # sRGB hex sampled from T04 front view by k-means (see README_T1.md); shade = T04 shadow cluster where it exists
    'skin': ('#fbe6dc', '#d9b2a3'), 'hair': ('#c7c4da', '#a9a5bd'), 'shirt': ('#f9eee7', '#ddd0cc'), 'navy': ('#4c5675', '#2d3649'),
    'tie': ('#f8d043', '#d9a933'), 'shoe': ('#7e6157', '#554740'), 'sock': ('#f4f2f2', '#d6d3d8'), 'dark': ('#2d3649', '#1f2533'),
    'cyan': ('#17eae6', '#11b5b8'), 'bead': ('#eef3f7', '#c9d3dc'), 'iris': ('#5fa64e', '#3e7a35'), 'lash': ('#3a3346', '#3a3346'),
    'white_eye': ('#ffffff', '#f0eef2'),
}
def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]

TM = {}
def toon(key):
    """Flat T04 colour; soft overcast two-tone: lit where the normal sees the sky, T04 shade colour facing down. Emission only, no cast shadows."""
    if key in TM: return TM[key]
    m = bpy.data.materials.new('t04_' + key); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); em = nt.nodes.new('ShaderNodeEmission')
    geo = nt.nodes.new('ShaderNodeNewGeometry'); sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.interpolation_type = 'SMOOTHSTEP'
    mr.inputs['From Min'].default_value = -0.55; mr.inputs['From Max'].default_value = -0.05
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'
    a, b = T04[key]; mix.inputs[6].default_value = (*lin(b), 1); mix.inputs[7].default_value = (*lin(a), 1)
    nt.links.new(geo.outputs['Normal'], sep.inputs[0]); nt.links.new(sep.outputs['Z'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], mix.inputs['Factor']); nt.links.new(mix.outputs[2], em.inputs['Color'])
    nt.links.new(em.outputs[0], out.inputs['Surface'])
    m.diffuse_color = (*lin(a), 1); TM[key] = m; return m

def assign(o, key):
    if o.type in ('MESH', 'CURVE'): o.data.materials.clear(); o.data.materials.append(toon(key))

def bone_parent(ao, o, bn):
    bpy.context.view_layer.update(); mw = o.matrix_world.copy(); pb = ao.pose.bones[bn]
    o.parent = ao; o.parent_type = 'BONE'; o.parent_bone = bn
    o.matrix_parent_inverse = (ao.matrix_world @ pb.matrix @ Matrix.Translation((0, pb.bone.length, 0))).inverted()
    o.matrix_world = mw

def colour_mannequin():
    for o in BS.COLL['CHAR_whitemodel'].objects:
        n = o.name
        if n.startswith(('hair_bob', 'sidelock', 'hair_loop', 'twin_tail')): k = 'hair'
        elif n.startswith('tail_beads'): k = 'bead'
        elif n == 'hair_flower': k = 'cyan'
        elif n.startswith(('ear_cup', 'mic')): k = 'dark'
        elif n in ('abdomen', 'chest') or n.startswith('shoulder_ball'): k = 'shirt'
        elif n in ('pelvis', 'skirt'): k = 'navy'
        elif n.startswith('shin'): k = 'sock'
        elif n.startswith('shoe'): k = 'shoe'
        else: k = 'skin'
        assign(o, k)

def add_costume(ao, C):
    # sailor collar band (navy) over the shoulders and a yellow tie knot + blade on the chest front (T04). No waist diamond.
    col = BS.ellipsoid('collar', C, None, 20, (0, 0.012, 1.215), (0.125, 0.085, 0.03)); assign(col, 'navy'); bone_parent(ao, col, 'chest')
    tk = BS.ellipsoid('tie_knot', C, None, 24, (0, -0.088, 1.19), (0.016, 0.012, 0.014)); assign(tk, 'tie'); bone_parent(ao, tk, 'chest')
    tb = BS.ellipsoid('tie_blade', C, None, 24, (0, -0.093, 1.12), (0.022, 0.008, 0.06)); assign(tb, 'tie'); bone_parent(ao, tb, 'chest')

def add_eyes(ao, C, state):
    """Eyes as thin decals on the face ellipsoid (index 27). open: white + iris + upper lash; half: lower half of iris + lash
    lowered; closed: one lash curve. At the plate camera an eye is ~5 px; this is a placeholder for the real drawing."""
    e = state.get('eyes', 'open')
    for sx in (1, -1):
        x = sx * 0.029; z = 1.402; y = -0.062 - 0.040 * math.sqrt(max(0, 1 - (x / 0.062) ** 2 - ((z - 1.405) / 0.078) ** 2)) - 0.002
        parts = []
        if e == 'open':
            parts += [('white_eye', (x, y + 0.0004, z), (0.013, 0.002, 0.013)), ('iris', (x - sx * 0.002, y - 0.0006, z - 0.001), (0.0085, 0.002, 0.0115)),
                      ('lash', (x, y - 0.0012, z + 0.0115), (0.015, 0.002, 0.0028))]
        elif e == 'half':
            parts += [('iris', (x - sx * 0.002, y - 0.0006, z - 0.004), (0.0085, 0.002, 0.0062)), ('lash', (x, y - 0.0012, z + 0.001), (0.015, 0.002, 0.0028))]
        else:
            parts += [('lash', (x, y - 0.0012, z - 0.003), (0.015, 0.002, 0.0022))]
        for k, (key, loc, rad) in enumerate(parts):
            o = BS.ellipsoid(f'eye_{key}_{sx}', C, None, 27, loc, rad, seg=16, rings=8); assign(o, key); bone_parent(ao, o, 'head')

def pose(ao, umb, state):
    c = P['character']; side = state.get('hand', 'R'); sx = 1 if side == 'L' else -1
    org, yaw = BS.char_frame(); Rz = Matrix.Rotation(yaw, 3, 'Z')
    ao.location = org; ao.rotation_euler = Euler((0, 0, yaw)); pb = ao.pose.bones
    for b in pb: b.rotation_mode = 'XYZ'
    eul = {k: list(v) for k, v in c['pose_euler_deg'].items()}
    if side == 'L' or state.get('s02'):         # the free arm hangs like the 11-26 left arm, mirrored to the right
        eul['upper_arm.R'] = [eul['upper_arm.L'][0], 0, -eul['upper_arm.L'][2]]; eul['forearm.R'] = list(eul['forearm.L'])
        if side == 'L' and not state.get('s02'): del eul['upper_arm.L'], eul['forearm.L']
    eul['head'][0] += state.get('head_pitch_add_deg', 0.0)
    for bn, e in eul.items(): pb[bn].rotation_euler = Euler([math.radians(v) for v in e])
    if state.get('s02') or not state.get('umbrella', True):
        return None, None
    gl = state.get('grip_local', c['grip_local']); al = state.get('apex_local', c['apex_local'])
    g = org + Rz @ Vector(gl); a = org + Rz @ Vector(al)
    t = math.radians(state.get('tilt_deg', 0.0))       # back-tilt: rotate the shaft about her lateral axis through the grip
    lat = Rz @ Vector((1, 0, 0)); a = g + Matrix.Rotation(-t, 3, lat) @ (a - g)
    BS.place_umbrella(umb, g, a, state.get('roll_deg', c['umbrella_roll_deg']))
    bpy.context.view_layer.update()
    ax = (a - g).normalized()
    back = Rz @ Vector((sx * 0.30, 1.0, 0.0)); e1 = (back - ax * back.dot(ax)).normalized()
    latv = Rz @ Vector((sx * 1.0, 0.0, 0.0)); e2 = (latv - ax * latv.dot(ax) - e1 * latv.dot(e1)).normalized()
    HC = BS.coll('CHAR_whitemodel'); s = side
    ring = lambda th, r, h: g + (e1 * math.cos(th) + e2 * math.sin(th)) * r + ax * h
    for k, (h, rr) in enumerate(((0.027, 0.0085), (0.009, 0.0088), (-0.009, 0.0084), (-0.026, 0.0074))):
        BS.tube(f'finger_{s}{k}', HC, toon('skin'), 26, [tuple(ring(math.radians(tt), 0.025, h)) for tt in range(75, 306, 15)], rr)
        BS.ellipsoid(f'knuckle_{s}{k}', HC, toon('skin'), 26, tuple(ring(math.radians(72), 0.027, h)), (0.011, 0.011, 0.011))
    W = g + e1 * 0.072 + e2 * 0.012; pc = g + e1 * 0.042 + e2 * 0.016
    pm = BS.ellipsoid(f'palm_{s}', HC, toon('skin'), 26, tuple(pc), (0.045, 0.040, 0.016)); pm.rotation_euler = Matrix((e1, ax, e2)).transposed().to_euler()
    th = [g + e1 * 0.05 - e2 * 0.018 + ax * 0.012, ring(math.radians(-55), 0.032, 0.03), ring(math.radians(-110), 0.03, 0.034), ring(math.radians(-150), 0.027, 0.03)]
    BS.tube(f'thumb_{s}', HC, toon('skin'), 26, [tuple(v) for v in th], 0.0095)
    BS.ellipsoid(f'wrist_{s}', HC, toon('skin'), 26, tuple(W), (0.026, 0.026, 0.026))
    tgt = bpy.data.objects.new('IK_grip', None); HC.objects.link(tgt); tgt.location = W
    pl = list(c['elbow_pole_local']); pl[0] = sx * abs(pl[0])
    pole = bpy.data.objects.new('IK_pole', None); HC.objects.link(pole); pole.location = org + Rz @ Vector(pl)
    ik = pb[f'forearm.{s}'].constraints.new('IK'); ik.target = tgt; ik.pole_target = pole; ik.chain_count = 2
    ik.pole_angle = math.radians(c['pole_angle_deg'] if s == 'R' else 180 - c['pole_angle_deg'])
    return g, a

def fix_fists(ao, state):
    """build_mannequin gives only the hanging left arm a fist; move it to whichever hand is free."""
    side = state.get('hand', 'R'); fl = bpy.data.objects.get('fist.L')
    free = [] if state.get('s02') else (['R'] if side == 'L' else ['L'])
    if state.get('s02'): free = ['L', 'R']
    if fl: bpy.data.objects.remove(fl, do_unlink=True)
    C = BS.coll('CHAR_whitemodel')
    for s in free:
        sx = 1 if s == 'L' else -1
        o = BS.ellipsoid(f'fistX.{s}', C, toon('skin'), 20, (sx * 0.197, -0.005, 0.69), (0.03, 0.038, 0.05)); bone_parent(ao, o, f'hand.{s}')

def umbrella_split(umb, rng_seed=7):
    """Mesh copies of the canopy, ribs, rim, stretchers, runner, ferrule and drops, cut by the plane through the shaft whose
    normal is the horizontal plate-view direction: U_BACK (behind the shaft) and U_FRONT. Shaft + J handle stay as objects
    (rendered with her, layer 7)."""
    dg = bpy.context.evaluated_depsgraph_get(); bm = bmesh.new(); mats = []
    apex = umb.matrix_world.translation.copy(); ax = (umb.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()
    C = BS.coll('PROP_umbrella')
    # water drops on the canopy (fixed seed): tiny lenses on the top surface
    U = P['umbrella']; R, D = U['rib_radius'], U['canopy_depth']; rnd = random.Random(rng_seed)
    drops = []
    for i in range(70):
        r = R * math.sqrt(rnd.uniform(0.04, 0.97)); thh = rnd.uniform(0, 2 * math.pi); z = -D * (r / R) ** 1.7 + 0.003
        s = rnd.uniform(0.004, 0.009)
        o = BS.ellipsoid(f'UMB_drop{i}', C, None, 34, (r * math.cos(thh), r * math.sin(thh), z), (s, s, s * 0.45), seg=10, rings=6)
        o.parent = umb; o.matrix_parent_inverse = Matrix.Identity(4); drops.append(o)
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    keep = ('UMB_canopy', 'UMB_rib', 'UMB_tip', 'UMB_stretcher', 'UMB_rim', 'UMB_runner', 'UMB_ferrule', 'UMB_drop')
    kinds = {'UMB_canopy': 0, 'UMB_drop': 2}
    for o in list(C.objects):
        if not o.name.startswith(keep): continue
        if o.type == 'CURVE':   # anime clear umbrella: ribs/rim drawn readable at 7.7 m (rib 9 mm, rim 10 mm, stretcher 6 mm)
            o.data.bevel_depth = 0.010 if o.name.startswith('UMB_rim') else (0.006 if 'stretcher' in o.name else 0.009)
            bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
        ev = o.evaluated_get(dg); me = ev.to_mesh(); me.transform(ev.matrix_world)
        k = 0 if o.name.startswith('UMB_canopy') else (2 if o.name.startswith('UMB_drop') else 1)
        if o.name.startswith('UMB_rim'): k = 3
        tmp = bmesh.new(); tmp.from_mesh(me)
        for f in tmp.faces: f.material_index = k
        me2 = bpy.data.meshes.new('tmp'); tmp.to_mesh(me2); tmp.free(); bm.from_mesh(me2); bpy.data.meshes.remove(me2)
        ev.to_mesh_clear(); o.hide_render = True
    cam = P['plate_camera']; yaw = math.radians(cam['yaw_deg'])
    vdir = Vector((apex.x, apex.y, 0)).normalized()  # plate camera sits at the origin: horizontal view direction to the umbrella
    mid = apex - ax * 0.45
    out = {}
    for name, clear_inner, clear_outer in (('U_FRONT', True, False), ('U_BACK', False, True)):
        b2 = bm.copy()
        bmesh.ops.bisect_plane(b2, geom=b2.verts[:] + b2.edges[:] + b2.faces[:], plane_co=mid, plane_no=vdir, clear_inner=not clear_inner if False else clear_outer, clear_outer=clear_inner)
        me = bpy.data.meshes.new(name); b2.to_mesh(me); b2.free()
        for p in me.polygons: p.use_smooth = True
        o = bpy.data.objects.new(name, me); C.objects.link(o); o.pass_index = 30 if name == 'U_BACK' else 35
        out[name] = o
    bm.free()
    return out

def canopy_materials(objs):
    """0 canopy: milky vinyl film, opacity rises toward grazing angles (Fresnel edge); 1 ribs/stretchers: grey-silver;
    2 drops: bright lens with a darker core; 3 rim: brighter edge highlight."""
    def mk(name, build):
        m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); build(nt); m.blend_method = 'BLEND' if hasattr(m, 'blend_method') else None; return m
    def film(nt):
        o = nt.nodes.new('ShaderNodeOutputMaterial'); tr = nt.nodes.new('ShaderNodeBsdfTransparent'); em = nt.nodes.new('ShaderNodeEmission')
        em.inputs['Color'].default_value = (*lin('#e4edf6'), 1); lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.35
        mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = 0.0; mr.inputs['From Max'].default_value = 1.0
        mr.inputs['To Min'].default_value = 0.20; mr.inputs['To Max'].default_value = 0.75
        mx = nt.nodes.new('ShaderNodeMixShader')
        nt.links.new(lw.outputs['Facing'], mr.inputs['Value']); nt.links.new(mr.outputs['Result'], mx.inputs['Fac'])
        nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(em.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], o.inputs['Surface'])
    def solid(col, a):
        def f(nt):
            o = nt.nodes.new('ShaderNodeOutputMaterial'); tr = nt.nodes.new('ShaderNodeBsdfTransparent'); em = nt.nodes.new('ShaderNodeEmission')
            em.inputs['Color'].default_value = (*lin(col), 1); mx = nt.nodes.new('ShaderNodeMixShader'); mx.inputs['Fac'].default_value = a
            nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(em.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], o.inputs['Surface'])
        return f
    ms = [mk('u_film', film), mk('u_rib', solid('#6f7884', 0.9)), mk('u_drop', solid('#ffffff', 0.9)), mk('u_rim', solid('#f7fbff', 0.95))]
    for o in objs:
        o.data.materials.clear()
        for m in ms: o.data.materials.append(m)

def build(state, out_blend):
    sc = BS.reset(); BS.COLL.clear(); BS.MATS.clear(); TM.clear()
    BS.build_world(sc); BS.build_street(sc)
    ao = BS.build_mannequin(sc); umb = BS.build_umbrella(sc)
    C = BS.coll('CHAR_whitemodel')
    colour_mannequin(); add_costume(ao, C); add_eyes(ao, C, state); fix_fists(ao, state)   # all added in the rest pose, before posing
    g, a = pose(ao, umb, state)
    BS.build_cameras(sc); bpy.context.view_layer.update()
    for o in BS.COLL['PROP_umbrella'].objects:
        if o.name.startswith(('UMB_shaft', 'UMB_handle')): assign(o, 'dark' if 'shaft' in o.name else 'bead')
    if g is None:
        for o in BS.COLL['PROP_umbrella'].objects: o.hide_render = True
    else:
        parts = umbrella_split(umb); canopy_materials(parts.values())
    sc.render.engine = 'CYCLES'
    sc['t1_state'] = json.dumps(state)
    bpy.ops.wm.save_as_mainfile(filepath=out_blend)
    return g, a

if __name__ == '__main__':
    st = json.loads(open(sys.argv[1]).read()) if os.path.exists(sys.argv[1]) else json.loads(sys.argv[1])
    g, a = build(st, os.path.abspath(sys.argv[2]))
    print('built', sys.argv[2], 'grip', g and tuple(round(v, 3) for v in g), 'apex', a and tuple(round(v, 3) for v in a))
    if '--points' in sys.argv:
        dg = bpy.context.evaluated_depsgraph_get(); groups = {}
        for o in bpy.data.objects:
            if o.type not in ('MESH', 'CURVE') or o.hide_render: continue
            n = o.name; pi = o.pass_index
            key = {25: 'face', 27: 'eyes', 21: 'hair', 22: 'loops', 23: 'headset', 26: 'hand'}.get(pi)
            if n == 'head': key = 'head'
            elif n.startswith('shoe'): key = 'shoes'
            elif n.startswith('U_'): key = n
            elif n.startswith('UMB_shaft'): key = 'shaft'
            elif n.startswith('UMB_handle'): key = 'handle'
            elif key is None and pi in (20, 24): key = 'body'
            if key is None: continue
            ev = o.evaluated_get(dg); me = ev.to_mesh(); mw = ev.matrix_world
            groups.setdefault(key, []).extend([tuple(round(c, 4) for c in (mw @ v.co)) for v in me.vertices]); ev.to_mesh_clear()
        json.dump(groups, open(sys.argv[sys.argv.index('--points') + 1], 'w'))
        print({k: len(v) for k, v in groups.items()})
