import bpy, math, sys
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='02_blockout/S01_rain_street.blend')
ao = bpy.data.objects['LTY_rig']; ik = ao.pose.bones['forearm.R'].constraints['IK']; pole = bpy.data.objects['IK_pole_R']
org = ao.location.copy()
for pl in [(-0.32, 0.22, 0.70), (-0.20, 0.15, 0.55), (-0.17, 0.25, 0.70), (-0.22, 0.30, 0.85)]:
    for pa in (60, 90, 120):
        pole.location = org + Vector(pl); ik.pole_angle = math.radians(pa); bpy.context.view_layer.update()
        el = ao.matrix_world.inverted() @ (ao.matrix_world @ ao.pose.bones['forearm.R'].head)
        print(pl, pa, 'elbow local', [round(v, 3) for v in el])
