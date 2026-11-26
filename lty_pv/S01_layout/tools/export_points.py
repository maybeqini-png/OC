"""Export evaluated world-space vertices of the character/umbrella parts (posed) to JSON for camera fitting and checks."""
import bpy, sys, json
bpy.ops.wm.open_mainfile(filepath=sys.argv[1])
dg = bpy.context.evaluated_depsgraph_get()
groups = {}
def add(g, o):
    ev = o.evaluated_get(dg)
    try: me = ev.to_mesh()
    except Exception: return
    mw = ev.matrix_world
    pts = [tuple(round(c, 4) for c in (mw @ v.co)) for v in me.vertices]
    ev.to_mesh_clear(); groups.setdefault(g, []).extend(pts)
for o in bpy.data.objects:
    if o.type not in ('MESH', 'CURVE'): continue
    n = o.name; pi = o.pass_index
    if pi == 25: add('face', o)
    elif n == 'head': add('head', o)
    elif pi == 21: add('hair', o)
    elif pi == 22: add('loops', o)
    elif pi == 23: add('headset', o)
    elif n == 'UMB_canopy': add('canopy', o)
    elif n == 'UMB_rim': add('rim', o)
    elif n.startswith('UMB_rib') or n.startswith('UMB_tip'): add('ribs', o)
    elif n.startswith('UMB_stretcher') or n == 'UMB_runner': add('stretchers', o)
    elif n in ('UMB_shaft',): add('shaft', o)
    elif n == 'UMB_ferrule': add('ferrule', o)
    elif n == 'UMB_handle': add('handle', o)
    elif n == 'fist.R' or pi == 26: add('fist_R', o)
    elif n.startswith('shoe.'): add('shoes', o)
    elif pi in (20, 24): add('body', o)
json.dump(groups, open(sys.argv[2], 'w'))
print({k: len(v) for k, v in groups.items()})
