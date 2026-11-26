"""Export the posed white-model mannequin + umbrella to FBX (pose baked on frame 1)."""
import bpy, sys
bpy.ops.wm.open_mainfile(filepath=sys.argv[1])
bpy.ops.object.select_all(action='DESELECT')
for c in ('CHAR_whitemodel', 'PROP_umbrella'):
    for o in bpy.data.collections[c].all_objects:
        if o.type in ('ARMATURE', 'MESH', 'CURVE', 'EMPTY'): o.select_set(True)
bpy.context.view_layer.objects.active = bpy.data.objects['LTY_rig']
bpy.ops.export_scene.fbx(filepath=sys.argv[2], use_selection=True, object_types={'ARMATURE', 'MESH', 'EMPTY', 'OTHER'},
                         use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=True, bake_anim_use_all_actions=False,
                         bake_anim_use_nla_strips=False, bake_anim_step=1.0)
print('fbx', sys.argv[2])
